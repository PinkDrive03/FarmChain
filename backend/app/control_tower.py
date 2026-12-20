"""Read projections from the same operational ledger used by all supply-chain roles."""
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from sqlalchemy import select
from .database import Base, utcnow
from .api_common import serialize_area, serialize_lot, as_iso
from .models import (PlantingArea, HarvestLot, CropSeason, Organization, UserAccount, Role,
    BatchEdge, LotHandover, ChainOutbox, AIAlert, AIAnalysisRun, QRCode, CropType)
from .farming import instant, VN
from .control_policy import policy


def table_rows(db, name):
    return list(db.execute(select(Base.metadata.tables[name])).mappings())


def in_period(value, start, end):
    if not value:
        return not start and not end
    day = instant(value).astimezone(VN).date() if isinstance(value, datetime) else value
    return (not start or day >= start) and (not end or day <= end)


def projection(db, user, *, start=None, end=None, province=None, organization=None, crop=None,
               status=None, farmer=None, season=None, q=""):
    areas = {a.area_id: a for a in db.query(PlantingArea)}
    lots = {a.lot_id: a for a in db.query(HarvestLot)}
    orgs = {o.organization_id: o for o in db.query(Organization)}
    users = {u.user_id: u for u in db.query(UserAccount)}
    roles = {r.role_id: r.role_code for r in db.query(Role)}
    seasons = list(db.query(CropSeason))
    edges = list(db.query(BatchEdge))
    parents = defaultdict(set)
    for edge in edges:
        parents[edge.child_id].add(edge.parent_id)
    handovers = list(db.query(LotHandover))
    for h in handovers:
        if h.source_lot_id:
            parents[h.lot_id].add(h.source_lot_id)
    def ancestry(lot_id):
        found, pending = set(), [lot_id]
        while pending:
            current = pending.pop()
            if current not in found:
                found.add(current)
                pending.extend(parents[current] - found)
        return found
    def area_match(a):
        return (not province or a.province_code == province) and (not crop or a.crop_type_id == crop)
    def origin_match(l):
        return area_match(areas[l.area_id]) and (not farmer or l.created_by_user_id == farmer) and (not season or l.season_id == season)
    codes = defaultdict(list)
    for qr in db.query(QRCode):
        codes[qr.lot_id].append(qr.batch_code)
    selected, ancestors, eligible = {}, {}, set()
    from .record_labels import original_trace_code
    query = original_trace_code(q.strip()).casefold()
    for l in lots.values():
        family = [lots[i] for i in ancestry(l.lot_id) if i in lots]
        roots = [p for p in family if not parents[p.lot_id]]
        ancestors[l.lot_id] = roots
        involved = {p.custodian_org_id for p in family} | {p.qa_org_id for p in family} | {areas[p.area_id].organization_id for p in family}
        text = " ".join([l.lot_code, l.area_id, *codes[l.lot_id],
            *(orgs[o].name for o in involved if o in orgs),
            *(users[p.created_by_user_id].full_name for p in roots if p.created_by_user_id in users)])
        if (any(origin_match(p) for p in roots) and (not organization or organization in involved)
            and (not status or l.status == status) and in_period(l.created_at, start, end)):
            eligible.add(l.lot_id)
            if not query or query in text.casefold(): selected[l.lot_id] = l
    # Areas/seasons have their own creation/start date semantics, documented in the response.
    visible_areas = [a for a in areas.values() if area_match(a)
        and (not organization or a.organization_id == organization)
        and (not status or a.status == status)
        and (not farmer or any(u.user_id == farmer and u.organization_id == a.organization_id for u in users.values()))
        and (not season or any(s.season_id == season and s.area_id == a.area_id for s in seasons))
        and in_period(a.created_at, start, end)]
    visible_seasons = [s for s in seasons if area_match(areas[s.area_id])
        and (not organization or areas[s.area_id].organization_id == organization)
        and (not farmer or (farmer in users and users[farmer].organization_id == areas[s.area_id].organization_id))
        and (not season or s.season_id == season) and (not status or s.status == status)
        and in_period(s.start_date, start, end)]
    chains = []
    for e in db.query(ChainOutbox).order_by(ChainOutbox.created_at.desc()):
        entity_area = (e.payload_json or {}).get("facts", {}).get("areaId")
        search_event = query and query in " ".join(str(v or "") for v in [e.event_id,e.tx_hash,e.event_type,e.entity_id]).casefold()
        entity_scope = e.entity_id in selected or (search_event and e.entity_id in eligible) or any((not query or search_event) and (e.entity_id in {a.area_id, *(s.season_id for s in visible_seasons if s.area_id == a.area_id)} or entity_area == a.area_id) for a in visible_areas)
        if entity_scope and in_period(e.created_at, start, end):
            chains.append({"eventId":e.event_id,"entityId":e.entity_id,"type":e.event_type,"status":e.status,
                "txHash":e.tx_hash,"blockNumber":e.block_number,"chainId":e.chain_id,
                "actorId":(e.payload_json or {}).get("actorId"),"createdAt":as_iso(e.created_at),
                "confirmedAt":as_iso(e.confirmed_at),"attempts":e.attempts,
                "lastError": "Lỗi xử lý; kiểm tra lại kết nối hoặc integrity." if e.last_error else None})
    runs = {r.run_id:r for r in db.query(AIAnalysisRun)}
    alerts = []
    for a in db.query(AIAlert).order_by(AIAlert.created_at.desc()):
        run = runs.get(a.run_id)
        if run and run.lot_id in selected and in_period(a.created_at, start, end):
            trigger = users.get(run.triggered_by_user_id)
            alerts.append({"id":a.alert_id,"lotId":run.lot_id,"type":a.alert_type,"severity":a.severity,
                "description":a.description,"evidence":a.evidence_json,"action":a.recommended_action,
                "status":a.status,"methodVersion":a.method_version,"source":"RULES" if a.method_version else "UNSPECIFIED",
                "role":roles.get(trigger.role_id) if trigger else None,"assignedTo":a.assigned_to,
                "reviewedBy":a.reviewed_by,"reviewNote":a.review_note,"reviewedAt":as_iso(a.reviewed_at),"createdAt":as_iso(a.created_at)})
    config = policy(db)
    waiting = {"HANDOVER_PENDING","RECEIVED","PACKAGED","QA_PENDING","QA_REVIEWING","QA_SUPPLEMENT","QA_RETEST_PENDING"}
    lot_json = []
    from .facility import input_quality
    from .packer import is_finished
    for l in selected.values():
        origins = ancestors[l.lot_id]
        changed = l.updated_at or l.created_at
        hours = (utcnow()-instant(changed)).total_seconds()/3600
        lot_json.append({**serialize_lot(db,l),"createdAt":as_iso(l.created_at),"updatedAt":as_iso(changed),
            "inputQuality":input_quality(db,l) if not is_finished(db,l) else {"status":"NOT_APPLICABLE"},
            "harvestDate":str(l.harvest_date),"isHarvest":not parents[l.lot_id],
            "originAreaIds":list({p.area_id for p in origins}),"qrCodes":codes[l.lot_id],
            "farmer":", ".join(sorted({users[p.created_by_user_id].full_name for p in origins if p.created_by_user_id in users})),
            "packer":orgs[l.custodian_org_id].name if l.custodian_org_id in orgs else None,
            "stalled":l.status in waiting and hours >= config["values"]["stallHours"],"waitingHours":round(hours,1)})
    area_json=[]
    for a in visible_areas:
        own = [l for l in lot_json if a.area_id in l["originAreaIds"]]
        area_json.append({**serialize_area(db,a,user),"canEdit":False,"organizationId":a.organization_id,
            "harvestLots":[l["id"] for l in own if l["isHarvest"]],
            "harvestKg":sum(l["quantityKg"] for l in own if l["isHarvest"]),
            "alertCount":sum(v["lotId"] in {l["id"] for l in own} and v["status"] in {"OPEN","VERIFY_REQUESTED"} for v in alerts),
            "blockchainStatuses":dict(Counter(c["status"] for c in chains if c["entityId"]==a.area_id or c["entityId"] in {l["id"] for l in own}))})
    crops = {c.crop_type_id:c for c in db.query(CropType)}
    yields=defaultdict(Decimal)
    for l in selected.values():
        if not parents[l.lot_id]:
            yields[areas[l.area_id].crop_type_id] += l.harvest_quantity
    return {"areas":area_json,"seasons":[{"id":s.season_id,"name":s.season_name,"areaId":s.area_id,"status":s.status,"startDate":str(s.start_date)} for s in visible_seasons],
        "lots":lot_json,"chain":chains,"alerts":alerts,
        "production":[{"cropId":i,"crop":crops[i].crop_name,"kg":float(kg)} for i,kg in yields.items()],
        "statusCounts":dict(Counter(l.status for l in selected.values())),"policy":config,
        "filters":{"organizations":[{"id":o.organization_id,"name":o.name,"type":o.org_type,"status":o.status} for o in orgs.values()],
            "crops":[{"id":c.crop_type_id,"name":c.crop_name,"variety":c.variety} for c in crops.values()],
            "farmers":[{"id":u.user_id,"name":u.full_name} for u in users.values() if roles.get(u.role_id)=="FARMER"],
            "seasons":[{"id":s.season_id,"name":s.season_name} for s in seasons]},
        "dateSemantics":"Ngày tạo lô / vùng trồng, ngày bắt đầu mùa vụ, ngày phát sinh sự kiện / cảnh báo; múi giờ Việt Nam. Sản lượng chỉ cộng lô gốc, không cộng lại lô tách/gộp/bàn giao.",
        "measuredAt":as_iso(utcnow())}


METRICS = {
    "areas":("Vùng trồng hoạt động","vung-trong"),"hectares":("Diện tích hoạt động (ha)","vung-trong"),
    "seasons":("Mùa vụ","giam-sat-chuoi"),"harvest":("Lô thu hoạch","giam-sat-chuoi"),
    "receiving":("Chờ tiếp nhận","giam-sat-chuoi"),"packaging":("Nguyên liệu chờ đóng gói","giam-sat-chuoi"),
    "qa":("Chờ / đang QA","giam-sat-chuoi"),"approved":("Lô đạt","giam-sat-chuoi"),
    "rejected":("Lô không đạt","chat-luong-thu-hoi"),"quarantine":("Lô cách ly","chat-luong-thu-hoi"),
    "recall":("Lô thu hồi","chat-luong-thu-hoi"),"chain":("Blockchain chưa xác nhận","blockchain-explorer"),
    "alerts":("Cảnh báo chưa xử lý","ai-monitoring"),"stalled":("Lô đình trệ","giam-sat-chuoi")}


def drill(data, metric):
    if metric in {"areas","hectares"}:
        return [a for a in data["areas"] if a["status"]=="ACTIVE"]
    if metric=="seasons": return data["seasons"]
    if metric=="chain": return [c for c in data["chain"] if c["status"]!="CONFIRMED"]
    if metric=="alerts": return [a for a in data["alerts"] if a["status"] in {"OPEN","VERIFY_REQUESTED"}]
    predicates={"harvest":lambda l:l["isHarvest"],"receiving":lambda l:l["status"]=="HANDOVER_PENDING",
        "packaging":lambda l:l["status"]=="RECEIVED" and l.get("inputQuality",{}).get("status")=="APPROVED",
        "qa":lambda l:l["status"] in {"QA_PENDING","QA_REVIEWING","QA_SUPPLEMENT","QA_RETEST_PENDING"} or l["status"]=="RECEIVED" and l.get("inputQuality",{}).get("status")=="PENDING",
        "rejected":lambda l:l["status"]=="REJECTED" or l["status"]=="RECEIVED" and l.get("inputQuality",{}).get("status")=="REJECTED",
        "stalled":lambda l:l["stalled"],**{k:lambda l,s=s:l["status"]==s for k,s in [("approved","APPROVED"),("quarantine","QUARANTINED"),("recall","RECALLED")]}}
    return [l for l in data["lots"] if metric not in predicates or predicates[metric](l)]


def with_metrics(data):
    data["metrics"]=[{"key":k,"label":label,"page":page,"count":len(drill(data,k)),
        "value":round(sum(a["areaHectares"] for a in drill(data,k)),6) if k=="hectares" else len(drill(data,k))} for k,(label,page) in METRICS.items()]
    return data
