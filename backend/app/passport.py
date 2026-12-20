"""One allowlisted public projection reused by QR, customer AI and downloads."""

from fastapi import HTTPException
from .qr_links import published_qr_url
from .api_common import as_iso, as_number, STATUS_LABELS, loss_for
from .models import (
    HarvestLot,
    PlantingArea,
    CropType,
    CropSeason,
    CultivationLog,
    Organization,
    GS1Product,
    LotCultivationLog,
    CultivationActivity,
    SupplyChainEvent,
    PublicFieldRule,
    QAReview,
    TraceDossier,
    TraceDossierVersion,
    ChainOutbox,
    BatchEdge,
    LotDocument,
    FileAsset,
    CultivationActivityAttachment,
)
from .workflow import descendants
from .blockchain import verify_record
from .database import SCHEMA_TABLES, utcnow
from sqlalchemy import select, or_
from .cultivation import effective_detail
from .provinces import PROVINCES
from .farming import today

TITLES = {
    "QA_ASSIGNED": "Tiếp nhận và phân công kiểm định",
    "QA_SUPPLEMENT": "Yêu cầu bổ sung hồ sơ",
    "QA_RETEST": "Yêu cầu tái kiểm định",
    "QA_AMENDMENT": "Đính chính báo cáo kiểm định",
    "QA_CONTAINMENT_PROPOSED": "Đề xuất cách ly hoặc thu hồi",
    "QA_CERTIFICATE_RECORDED": "Ghi nhận tài liệu chứng nhận bên ngoài",
    "QA_ALERT_REVIEWED": "Xác minh cảnh báo",
    "QUARANTINE_RELEASED": "Mở khóa cách ly sau tái kiểm định đạt",
    "QR_REVALIDATED": "Cập nhật hiệu lực truy xuất sau tái kiểm định",
    "HARVESTED": "Thu hoạch",
    "HANDOVER": "Yêu cầu bàn giao",
    "RECEIVED": "Tiếp nhận",
    "PACKAGED": "Hoàn tất đóng gói",
    "PACKAGING": "Tạo lô thành phẩm",
    "PACKING_RELEASED": "Phát hành thành phẩm sau kiểm định đầu vào",
    "CLASSIFIED": "Phân loại nguyên liệu",
    "QA_SUBMITTED": "Gửi hồ sơ kiểm định",
    "QA_STARTED": "Bắt đầu kiểm định",
    "INPUT_QA_APPROVED": "Kiểm định đầu vào đạt",
    "INPUT_QA_REJECTED": "Kiểm định đầu vào không đạt",
    "INPUT_QA_RETEST": "Tái kiểm định đầu vào",
    "QA_APPROVED": "QA phê duyệt",
    "QA_REJECTED": "QA từ chối",
    "SPLIT": "Tách lô",
    "MERGE": "Gộp lô",
    "QR_ISSUED": "Phát hành QR",
    "DISPATCHED": "Xuất kho",
    "RECALLED": "THU HỒI SẢN PHẨM",
    "QUARANTINED": "CÁCH LY SẢN PHẨM",
}


def build_passport(db, qr):
    lot = db.get(HarvestLot, qr.lot_id)
    if (
        not lot
        or lot.status not in {"APPROVED", "QUARANTINED", "RECALLED"}
        or not qr.status.startswith("ACTIVE")
    ):
        raise HTTPException(403, "Sản phẩm chưa đủ điều kiện công khai thông tin.")
    rules = db.query(PublicFieldRule).all()

    def allowed(entity, field):
        exact = [r for r in rules if r.entity_type == entity and r.field_path == field]
        wildcard = [r for r in rules if r.entity_type == entity and r.field_path == "*"]
        values = exact or wildcard
        return bool(values) and all(r.is_public for r in values)

    source_ids = descendants(db, lot.lot_id, backwards=True)
    source_lots = db.query(HarvestLot).filter(HarvestLot.lot_id.in_(source_ids)).all()
    area_ids = {n.area_id for n in source_lots}
    areas = db.query(PlantingArea).filter(PlantingArea.area_id.in_(area_ids)).all()
    area = db.get(PlantingArea, lot.area_id)
    crop = db.get(CropType, area.crop_type_id) if area else None
    org = db.get(Organization, area.organization_id) if area else None
    product = db.get(GS1Product, qr.product_id) if qr.product_id else None
    if not area or not crop or not org or (qr.product_id and not product):
        raise HTTPException(409, "Hồ sơ thiếu dữ liệu nguồn bắt buộc.")
    loss = loss_for(db, lot.lot_id)
    log_ids = {
        link.log_id
        for link in db.query(LotCultivationLog).filter(
            LotCultivationLog.lot_id.in_(source_ids)
        )
    }
    activities = (
        db.query(CultivationActivity)
        .filter(CultivationActivity.log_id.in_(log_ids))
        .order_by(CultivationActivity.activity_at)
        .all()
    )
    events = (
        db.query(SupplyChainEvent)
        .filter(SupplyChainEvent.lot_id.in_(source_ids))
        .order_by(SupplyChainEvent.occurred_at, SupplyChainEvent.event_id)
        .all()
    )
    # Resolve only organizations of actors involved; never load/expose account names.
    from .models import UserAccount

    actor_ids = {e.recorded_by_user_id for e in events if e.recorded_by_user_id}
    actors = dict(
        db.query(UserAccount.user_id, Organization.name)
        .join(Organization, Organization.organization_id == UserAccount.organization_id)
        .filter(UserAccount.user_id.in_(actor_ids))
        .all()
    )
    dossier = db.query(TraceDossier).filter_by(lot_id=lot.lot_id).first()
    version = (
        db.query(TraceDossierVersion)
        .filter_by(dossier_id=dossier.dossier_id)
        .order_by(TraceDossierVersion.version_no.desc())
        .first()
        if dossier
        else None
    )
    review = (
        db.query(QAReview)
        .filter_by(dossier_version_id=version.dossier_version_id)
        .order_by(QAReview.reviewed_at.desc())
        .first()
        if version
        else None
    )
    anchors = (
        db.query(ChainOutbox)
        .filter(ChainOutbox.entity_id.in_(source_ids))
        .order_by(ChainOutbox.created_at)
        .all()
    )
    # No network request per event: latest anchor is checked live; all event states remain visible.
    latest = next((r for r in reversed(anchors) if r.entity_id == lot.lot_id), None)
    blockchain = (
        verify_record(db, latest)
        if latest
        else {"status": "NOT_ANCHORED", "integrated": False, "hash": None}
    )
    blockchain["label"] = (
        "Đã kiểm chứng bằng chứng sự kiện trên Blockchain. Tính toàn vẹn không chứng minh khai báo đúng với thực tế."
        if blockchain.get("integrated")
        else f"Blockchain: {blockchain['status']}. Chưa xác nhận tính toàn vẹn toàn bộ hồ sơ trên chain."
    )
    blockchain["events"] = [
        {
            "eventId": r.event_id,
            "type": r.event_type,
            "status": r.status,
            "hash": r.payload_hash,
            "txHash": r.tx_hash,
            "blockNumber": r.block_number,
            "chainId": r.chain_id,
            "occurredAt": as_iso(r.created_at),
        }
        for r in anchors
    ]
    blockchain["scope"] = "Sự kiện gần nhất của lô; không phải kết luận an toàn hay bảo đảm mọi khai báo đúng thực tế."
    cert = SCHEMA_TABLES["organization_certificate"]
    certificates = (
        db.execute(
            select(cert).where(
                or_(
                    cert.c.lot_id.in_(source_ids),
                    (
                        cert.c.lot_id.is_(None)
                        & cert.c.organization_id.in_(
                            [a.organization_id for a in areas] + [lot.custodian_org_id]
                        )
                    ),
                ),
                cert.c.is_public.is_(True),
            )
        )
        .mappings()
        .all()
    )
    warning = (
        STATUS_LABELS[lot.status] if lot.status in {"RECALLED", "QUARANTINED"} else None
    )
    documents = (
        db.query(FileAsset, LotDocument)
        .join(LotDocument, LotDocument.file_id == FileAsset.file_id)
        .filter(LotDocument.lot_id.in_(source_ids), LotDocument.is_public.is_(True))
        .all()
    )
    documents = list({f.file_id: (f, d) for f, d in documents}.values())
    activity_files = {}
    if activities:
        for f, attachment in (db.query(FileAsset, CultivationActivityAttachment)
            .join(CultivationActivityAttachment, CultivationActivityAttachment.file_id == FileAsset.file_id)
            .filter(CultivationActivityAttachment.activity_id.in_([a.activity_id for a in activities]),
                    CultivationActivityAttachment.is_public.is_(True))):
            activity_files.setdefault(attachment.activity_id, []).append({
                "id": f.file_id, "mimeType": f.mime_type,
                "url": f"/api/public/trace/{lot.lot_code}/files/{f.file_id}"})
    edges = (
        db.query(BatchEdge)
        .filter(BatchEdge.parent_id.in_(source_ids), BatchEdge.child_id.in_(source_ids))
        .all()
    )
    return {
        "passportVersion": "1",
        "checkedAt": as_iso(utcnow()),
        "code": lot.lot_code,
        "name": product.product_name if product else crop.crop_name,
        "crop": crop.crop_name,
        "status": lot.status,
        "statusLabel": STATUS_LABELS.get(lot.status, lot.status),
        "quantityKg": as_number(lot.harvest_quantity),
        "packagedKg": as_number(lot.harvest_quantity)
        if lot.kind == "FINISHED"
        else as_number(loss.output_quantity)
        if loss
        else None,
        "harvestDate": lot.harvest_date.isoformat(),
        "packagedAt": (lot.packaging_json or {}).get("packaged_at")
        or next(
            (
                as_iso(e.occurred_at)
                for e in reversed(events)
                if e.lot_id == lot.lot_id and e.event_type == "PACKAGED"
            ),
            None,
        ),
        "packaging": (
            {
                k: lot.packaging_json.get(k)
                for k in [
                    "specification",
                    "unit_net_kg",
                    "unit_count",
                    "packaged_at",
                    "expiry_date",
                    "grade",
                ]
            }
            if lot.packaging_json
            else None
        ),
        "documents": [
            {
                "id": f.file_id,
                "type": d.document_type,
                "mimeType": f.mime_type,
                "url": f"/api/public/trace/{lot.lot_code}/files/{f.file_id}",
            }
            for f, d in documents
        ],
        "organization": org.name,
        "packingFacility": {"name":db.get(Organization,lot.custodian_org_id).name} if lot.custodian_org_id and db.get(Organization,lot.custodian_org_id) else None,
        "grading": {
            "finished":lot.quality_grade or (lot.packaging_json or {}).get("grade"),
            "sources":[{"code":n.lot_code,"areaId":n.area_id,"grade":n.initial_quality} for n in source_lots if n.kind=="HARVEST"],
        },
        "growingArea": {
            "code": area.area_id,
            "name": area.area_name,
            "areaHectares": as_number(area.area_size),
        },
        "growingSeasons": [
            {
                "id": s.season_id,
                "areaId": s.area_id,
                "name": s.season_name,
                "startDate": as_iso(s.start_date),
                "endDate": as_iso(s.end_date),
            }
            for s in db.query(CropSeason).filter(
                CropSeason.season_id.in_({n.season_id for n in source_lots})
            )
            if allowed("CULTIVATION_ACTIVITY", "activity_type")
        ],
        "growingAreas": [
            {
                "code": a.area_id,
                "name": a.area_name,
                "provinceCode": a.province_code,
                "province": PROVINCES.get(a.province_code),
                "crop": db.get(CropType, a.crop_type_id).crop_name,
                "organization": db.get(Organization, a.organization_id).name,
                "areaHectares": as_number(a.area_size),
                "boundaryGeojson": a.boundary_geojson
                if allowed("PLANTING_AREA", "boundary_geojson")
                else None,
            }
            for a in areas
        ],
        "cultivationLogs": [
            {
                "id": a.activity_id,
                "seasonId": db.get(CultivationLog, a.log_id).season_id,
                "activity": a.activity_type,
                "detail": effective_detail(db, a)
                if allowed("CULTIVATION_ACTIVITY", "activity_detail")
                else "",
                "data":{k:v for k,v in (a.activity_data_json or {}).items() if k in {"product","amount","unit","method","area_ha"}} if allowed("CULTIVATION_ACTIVITY","activity_detail") else {},
                "occurredAt": as_iso(a.activity_at),
                "actor": db.get(Organization, db.get(PlantingArea, db.get(CultivationLog, a.log_id).area_id).organization_id).name,
                "files": activity_files.get(a.activity_id, []),
            }
            for a in activities
            if allowed("CULTIVATION_ACTIVITY", "activity_type")
        ],
        "timeline": [
            {
                "id": e.event_id,
                "lotId": e.lot_id,
                "type": e.event_type,
                "title": TITLES.get(e.event_type, "Cập nhật hồ sơ"),
                "actor": actors.get(e.recorded_by_user_id, "FarmChain"),
                "occurredAt": as_iso(e.occurred_at),
                "verificationStatus": next((r.status for r in anchors if r.event_id == e.event_id), "NOT_ANCHORED"),
            }
            for e in events if e.event_type in TITLES
        ],
        "qa": {
            "reason": warning
            or (review.reason if review and allowed("QA_REVIEW", "reason") else None),
            "reviewedAt": as_iso(review.reviewed_at) if review else None,
            "decision": review.decision if review else None,
        },
        "certificates": [
            {
                "number": c["certificate_no"],
                "issuer": c["issuer_name"],
                "type": c["certificate_type"],
                "kind": c["certificate_kind"],
                "scope": c["scope_text"],
                "issuedOn": as_iso(c["issued_on"]),
                "validFrom": as_iso(c["valid_from"]),
                "validTo": as_iso(c["valid_to"]),
                "isCurrentlyValid": (
                    not c["valid_from"] or c["valid_from"] <= today()
                )
                and (not c["valid_to"] or c["valid_to"] >= today()),
            }
            for c in certificates
        ],
        "genealogy": {
            "nodes": [
                {
                    "id": n.lot_id,
                    "code": n.lot_code,
                    "areaId": n.area_id,
                    "harvestDate": as_iso(n.harvest_date),
                    "status": n.status,
                    "isHarvest": n.kind == "HARVEST" or not any(e.child_id == n.lot_id for e in edges),
                }
                for n in source_lots
            ],
            "edges": [
                {
                    "parentId": e.parent_id,
                    "childId": e.child_id,
                    "quantityKg": float(e.quantity_kg),
                }
                for e in edges
            ],
        },
        "blockchain": blockchain,
        "recall": {"active": bool(warning), "status": lot.status, "message": warning},
        "privacy": "Thông tin công khai theo danh mục trường được cấp quyền; không công khai tài khoản và thông tin liên hệ.",
        "isDemo": lot.created_by_user_id.endswith("-demo"),
        "qrUrl": f"/api/public/trace/{lot.lot_code}/qr.svg",
        "traceUrl": published_qr_url(qr.canonical_uri, qr.batch_code),
    }
