"""Admin control tower: oversight and incident coordination, no QA verdict authority."""
import csv
import io
import os
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update, func
from sqlalchemy.orm import Session
from .database import Base, get_db, utcnow
from .api_common import require_roles, uid, audit, add_event, as_iso, idempotent_result, save_idempotent, api_user, has_role
from .models import (UserAccount, Organization, Role, AuthSession, HarvestLot, AuditLog, QAInspection, QAInspectionReport, PlantingArea, CropSeason,
    AIAlert, AIAnalysisRun, ChainOutbox, CropType, UnitOfMeasure, AgriculturalInput)
from .canonical import normalize
from .control_tower import projection, with_metrics, drill, table_rows, in_period
from .control_policy import policy
from .farming import instant, today
from .settings import settings

router = APIRouter(prefix="/api/admin/control", tags=["Supply chain control tower"])
catalog_router = APIRouter()
DB = Annotated[Session, Depends(get_db)]
Admin = Annotated[UserAccount, Depends(require_roles("ADMIN"))]
Key = Annotated[str | None, Header(alias="Idempotency-Key")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Filters(Strict):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    start: date | None = None
    end: date | None = None
    province: str | None = None
    organization: str | None = None
    crop: str | None = None
    status: str | None = None
    farmer: str | None = None
    season: str | None = None
    q: str = Field(default="", max_length=150)


def data_for(db, user, filters):
    if filters.start and filters.end and filters.start > filters.end:
        raise HTTPException(422, "Khoảng thời gian không hợp lệ.")
    return with_metrics(projection(db, user, **filters.model_dump()))


@router.get("/workspace")
def workspace(db: DB, user: Admin, filters: Annotated[Filters, Query()]):
    return data_for(db, user, filters)


@router.get("/organizations")
def organizations(db: DB, _: Admin):
    return {"items":[{"id":o.organization_id,"name":o.name,"type":o.org_type,"status":o.status,
        "address":o.address,"users":db.query(UserAccount).filter_by(organization_id=o.organization_id).count()} for o in db.query(Organization)],
        "users":[{**api_user(db,u),"organizationId":u.organization_id,"status":u.status} for u in db.query(UserAccount)]}


class UserScopeBody(Strict):
    organization_id: str
    expected_organization_id: str
    reason: str = Field(min_length=5, max_length=2000)


@router.patch("/users/{user_id}/organization")
def user_scope(user_id: str, body: UserScopeBody, db: DB, user: Admin):
    target = db.query(UserAccount).filter_by(user_id=user_id).with_for_update().first()
    org = db.get(Organization, body.organization_id)
    if not target or not org or org.status != "ACTIVE":
        raise HTTPException(422,"Tài khoản hoặc tổ chức không hợp lệ.")
    if user_id == user.user_id:
        raise HTTPException(409,"Không tự thay đổi phạm vi tổ chức đang đăng nhập.")
    if target.organization_id != body.expected_organization_id:
        raise HTTPException(409,"Phạm vi tài khoản đã thay đổi; hãy tải lại.")
    old = target.organization_id
    target.organization_id = org.organization_id
    from .models import UserRoleAssignment
    for grant in db.query(UserRoleAssignment).filter_by(user_id=user_id,status="ACTIVE"):
        grant.status="REVOKED";grant.updated_at=utcnow()
    db.query(AuthSession).filter_by(user_id=user_id).delete(synchronize_session=False)
    audit(db,user,"USER_ORGANIZATION_CHANGED","USER_ACCOUNT",user_id,body.reason,
        old_value={"organizationId":old},new_value={"organizationId":org.organization_id})
    db.commit()
    return {"user":api_user(db,target)}


class OrgBody(Strict):
    status: Literal["ACTIVE","INACTIVE"]
    expected_status: str
    reason: str = Field(min_length=5,max_length=2000)


@router.patch("/organizations/{org_id}")
def org_status(org_id: str, body: OrgBody, db: DB, user: Admin):
    org=db.query(Organization).filter_by(organization_id=org_id).with_for_update().first()
    if not org: raise HTTPException(404,"Không tìm thấy tổ chức.")
    if org_id==user.organization_id and body.status!="ACTIVE": raise HTTPException(409,"Không ngừng tổ chức Admin đang đăng nhập.")
    if org.status != body.expected_status: raise HTTPException(409,"Tổ chức đã thay đổi.")
    old=org.status
    org.status=body.status
    if body.status!="ACTIVE":
        ids=select(UserAccount.user_id).where(UserAccount.organization_id==org_id)
        db.query(AuthSession).filter(AuthSession.user_id.in_(ids)).delete(synchronize_session=False)
    audit(db,user,"ORGANIZATION_STATUS_CHANGED","ORGANIZATION",org_id,body.reason,old_value={"status":old},new_value={"status":body.status})
    db.commit()
    return {"id":org_id,"status":org.status}


class CaseBody(Strict):
    lot_id: str
    owner_org_id: str
    assignee_id: str | None = None
    title: str = Field(min_length=5,max_length=255)
    severity: Literal["LOW","MEDIUM","HIGH","CRITICAL"]
    impact: str = Field(min_length=5,max_length=2000)
    due_at: datetime
    status: Literal["OPEN","INVESTIGATING","WAITING_PARTNER","RESOLVED","CLOSED"] = "OPEN"
    reason: str = Field(min_length=5,max_length=2000)
    expected_version: int = Field(default=0, ge=0)


def case_check(db, body):
    org=db.get(Organization,body.owner_org_id)
    if not db.get(HarvestLot,body.lot_id) or not org or org.status!="ACTIVE": raise HTTPException(422,"Lô hoặc đơn vị phụ trách không hợp lệ.")
    if body.assignee_id:
        u=db.get(UserAccount,body.assignee_id)
        if not u or u.status!="ACTIVE" or u.organization_id!=org.organization_id: raise HTTPException(422,"Người phụ trách phải thuộc đơn vị được giao.")
    if body.due_at.tzinfo is None: raise HTTPException(422,"Thời hạn phải có múi giờ.")


@router.get("/cases")
def cases(db: DB, _: Admin):
    from .workflow import descendants
    rows=[]
    for c in table_rows(db,"control_case"):
        affected=descendants(db,c.lot_id) | {c.lot_id}
        rows.append({**normalize(dict(c)),"affectedLotIds":sorted(affected),"overdue":c.status not in {"RESOLVED","CLOSED"} and instant(c.due_at)<utcnow()})
    return {"items":rows,"history":normalize([dict(r) for r in table_rows(db,"control_case_change")])}


def write_case(db,user,body,case_id,key):
    operation="control-case:"+(case_id or "create")
    previous=idempotent_result(db,user,operation,key)
    if previous: return previous
    case_check(db,body)
    t=Base.metadata.tables["control_case"]
    old=db.execute(select(t).where(t.c.case_id==case_id).with_for_update()).mappings().first() if case_id else None
    if case_id and not old: raise HTTPException(404,"Không tìm thấy vụ việc.")
    if old and old.record_version != body.expected_version: raise HTTPException(409,"Vụ việc đã thay đổi.")
    if old and old.lot_id!=body.lot_id: raise HTTPException(409,"Không thay lô gốc của vụ việc; tạo vụ việc liên quan.")
    if old and old.status=="CLOSED": raise HTTPException(409,"Vụ việc đã đóng; tạo vụ việc mới nếu phát sinh.")
    if not old and (body.expected_version!=0 or body.status!="OPEN"): raise HTTPException(422,"Vụ việc mới phải mở từ phiên bản 0.")
    case_id=case_id or uid("case")
    values=body.model_dump(exclude={"reason","expected_version"})
    values.update(record_version=(old.record_version+1 if old else 1),updated_at=utcnow())
    if old:
        result=db.execute(update(t).where(t.c.case_id==case_id,t.c.record_version==body.expected_version).values(**values))
        if result.rowcount!=1: raise HTTPException(409,"Vụ việc đã thay đổi đồng thời.")
    else: db.execute(t.insert().values(case_id=case_id,created_by=user.user_id,created_at=utcnow(),**values))
    snapshot=normalize({"case_id":case_id,**values})
    db.execute(Base.metadata.tables["control_case_change"].insert().values(change_id=uid("change"),case_id=case_id,actor_id=user.user_id,snapshot_json=snapshot,reason=body.reason,created_at=utcnow()))
    lot=db.get(HarvestLot,body.lot_id)
    add_event(db,lot,user,"CONTROL_CASE_UPDATED" if old else "CONTROL_CASE_OPENED","",body.reason,facts={"caseId":case_id,"status":body.status,"ownerOrgId":body.owner_org_id})
    audit(db,user,"CONTROL_CASE_UPDATED" if old else "CONTROL_CASE_OPENED","CONTROL_CASE",case_id,body.reason,old_value=normalize(dict(old)) if old else None,new_value=snapshot)
    response={"id":case_id,"version":values["record_version"]}
    save_idempotent(db,user,operation,key,case_id,response)
    db.commit()
    return response


@router.post("/cases", status_code=201)
def create_case(body: CaseBody, db: DB, user: Admin, key: Key=None): return write_case(db,user,body,None,key)


@router.put("/cases/{case_id}")
def update_case(case_id: str, body: CaseBody, db: DB, user: Admin, key: Key=None): return write_case(db,user,body,case_id,key)


class PolicyValues(Strict):
    stallHours: int = Field(ge=1,le=8760)
    receiptLossPercent: float = Field(ge=0,le=100)
    processingLossPercent: float = Field(ge=0,le=100)


class PolicyBody(Strict):
    expected_version: int = Field(ge=0)
    values: PolicyValues
    reason: str = Field(min_length=5,max_length=2000)


@router.get("/configuration")
def configuration(db: DB, _: Admin):
    t=Base.metadata.tables["control_config_version"]
    return {"operations":policy(db),"history":normalize([dict(r) for r in db.execute(select(t).where(t.c.config_key=="operations").order_by(t.c.version.desc())).mappings()])}


@router.put("/configuration/operations")
def configure(body: PolicyBody, db: DB, user: Admin, key: Key=None):
    op="control-policy"
    previous=idempotent_result(db,user,op,key)
    if previous: return previous
    current=policy(db)
    if current["version"]!=body.expected_version: raise HTTPException(409,"Cấu hình đã thay đổi.")
    new=body.values.model_dump()
    version=current["version"]+1
    db.execute(Base.metadata.tables["control_config_version"].insert().values(config_key="operations",version=version,payload_json=new,reason=body.reason,actor_id=user.user_id,created_at=utcnow()))
    audit(db,user,"CONTROL_POLICY_VERSIONED","CONTROL_CONFIG","operations",body.reason,old_value=current,new_value={"version":version,"values":new})
    result={"version":version,"values":new}
    save_idempotent(db,user,op,key,"operations",result)
    db.commit()
    return result


@router.get("/ai")
def ai_monitor(db: DB, user: Admin, filters: Annotated[Filters, Query()]):
    data=data_for(db,user,filters)
    alerts=data["alerts"]
    confirmed=sum(a["status"]=="CONFIRMED" for a in alerts)
    dismissed=sum(a["status"]=="DISMISSED" for a in alerts)
    # Only explicit human true/false labels are a valid precision denominator.
    usage=[r for r in table_rows(db,"ai_usage") if in_period(r.created_at,filters.start,filters.end)]
    daily=sum(r.tokens for r in table_rows(db,"ai_usage") if in_period(r.created_at,today(),today()))
    return {"alerts":alerts,"bySeverity":dict(Counter(a["severity"] for a in alerts)),"byRole":dict(Counter(a["role"] or "UNKNOWN" for a in alerts)),
        "evaluation":{"confirmed":confirmed,"dismissed":dismissed,"labeled":confirmed+dismissed,"precision":confirmed/(confirmed+dismissed) if confirmed+dismissed else None},
        "service":{"status":"CONFIGURED_UNCHECKED" if settings.local_ai_url or (settings.gemini_api_key and settings.gemini_model) else "NOT_CONFIGURED",
            "model":settings.local_ai_model if settings.local_ai_url else settings.gemini_model or None,
            "tokensInPeriod":sum(r.tokens for r in usage),"tokensToday":daily,"dailyBudget":settings.ai_daily_tokens,
            "quotaMeaning":"Ngân sách token cục bộ; quota nhà cung cấp không được API này đo."},
        "errors":[{"id":r.run_id,"lotId":r.lot_id,"status":r.status,"at":as_iso(r.completed_at or r.started_at)} for r in db.query(AIAnalysisRun) if r.status in {"FAILED","ERROR"} and r.lot_id in {l["id"] for l in data["lots"]}],"policy":data["policy"]}


class AssignBody(Strict):
    assignee_id: str
    reason: str = Field(min_length=5,max_length=2000)


@router.post("/alerts/{alert_id}/assign")
def assign_alert(alert_id: str, body: AssignBody, db: DB, user: Admin):
    row=db.query(AIAlert).filter_by(alert_id=alert_id).with_for_update().first()
    assigned=db.get(UserAccount,body.assignee_id)
    if not row or not assigned or assigned.status!="ACTIVE": raise HTTPException(422,"Cảnh báo hoặc tài khoản không hợp lệ.")
    lot=db.get(HarvestLot,db.get(AIAnalysisRun,row.run_id).lot_id)
    code=db.get(Role,assigned.role_id).role_code
    if code!="ADMIN" and not (has_role(db,assigned,"QA") and assigned.organization_id==lot.qa_org_id): raise HTTPException(422,"Chỉ phân công Admin hoặc QA có quyền truy cập lô.")
    old=row.assigned_to
    row.assigned_to=assigned.user_id
    audit(db,user,"AI_ALERT_ASSIGNED","AI_ALERT",alert_id,body.reason,old_value={"assignee":old},new_value={"assignee":assigned.user_id})
    db.commit()
    return {"id":alert_id,"assignedTo":assigned.user_id}


@router.get("/blockchain/{event_id}/integrity")
def integrity(event_id: str, db: DB, _: Admin):
    from .blockchain import verify_record
    row=db.get(ChainOutbox,event_id)
    if not row: raise HTTPException(404,"Không tìm thấy sự kiện.")
    return {"eventId":event_id,**verify_record(db,row),"meaning":"Integrity của bằng chứng; không thay thế kết luận chất lượng QA."}


@router.get("/audit")
def audit_records(db: DB, _: Admin, q: str="", role: str|None=None, start:date|None=None, end:date|None=None, offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500)):
    query=db.query(AuditLog)
    if role: query=query.filter(AuditLog.actor_role_snapshot==role)
    names = dict(db.query(UserAccount.user_id, UserAccount.full_name).all())
    lot_codes = dict(db.query(HarvestLot.lot_id, HarvestLot.lot_code).all())
    record_names = {"USER_ACCOUNT": names, "HARVEST_LOT": lot_codes,
                    "QA_INSPECTION": {key: lot_codes.get(lot) for key, lot in db.query(QAInspection.inspection_id, QAInspection.lot_id)},
                    "QA_INSPECTION_REPORT": {key: lot_codes.get(lot) for key, lot in db.query(QAInspectionReport.report_id, QAInspectionReport.lot_id)},
                    "PLANTING_AREA": dict(db.query(PlantingArea.area_id, PlantingArea.area_name).all()),
                    "CROP_SEASON": dict(db.query(CropSeason.season_id, CropSeason.season_name).all())}
    def record_name(row):
        return record_names.get(row.entity_type, {}).get(row.record_id)
    rows=[r for r in query.order_by(AuditLog.created_at.desc()) if in_period(r.created_at,start,end) and q.casefold() in " ".join(str(v or "") for v in [r.actor_user_id,names.get(r.actor_user_id),r.action_type,r.entity_type,r.record_id,record_name(r),r.reason]).casefold()]
    return {"total":len(rows),"items":[{"id":r.audit_id,"actor":r.actor_user_id,"actorName":names.get(r.actor_user_id),"role":r.actor_role_snapshot,"action":r.action_type,"entity":r.entity_type,"recordId":r.record_id,"recordName":record_name(r),"reason":r.reason,"originalReason":r.reason,"outcome":r.outcome,"old":r.old_value_json,"new":r.new_value_json,"createdAt":as_iso(r.created_at)} for r in rows[offset:offset+limit]]}


def csv_cell(value):
    text=str(value if value is not None else "")
    return "'"+text if text.lstrip().startswith(("=","+","-","@")) or text.startswith(("\t","\r")) else text


@router.get("/export")
def export(db: DB, user: Admin, filters: Annotated[Filters, Query()], dataset:Literal["lots","areas","seasons","chain","alerts","audit"]="lots", metric:str|None=None):
    if metric in {"areas","hectares"}: dataset="areas"
    elif metric in {"seasons","chain","alerts"}: dataset=metric
    if dataset=="audit":
        rows=audit_records(db,user,q=filters.q,role=None,start=filters.start,end=filters.end,offset=0,limit=db.query(AuditLog).count())["items"]
    else:
        data=data_for(db,user,filters)
        rows=drill(data,metric) if metric else data[dataset]
    # Fixed allowlist: never export payload secrets, account hashes, signed tx or unrestricted JSON.
    columns={"lots":["id","code","status","quantityKg","farmer","packer","createdAt"],"areas":["id","name","crop","areaHectares","organization","provinceCode"],"seasons":["id","name","areaId","status","startDate"],"chain":["eventId","entityId","type","status","txHash","blockNumber","actorId","createdAt"],"alerts":["id","lotId","severity","type","status","methodVersion","assignedTo"],"audit":["id","actor","role","action","entity","recordId","reason","outcome","createdAt"]}[dataset]
    stream=io.StringIO(); writer=csv.writer(stream);writer.writerow(columns)
    for row in rows: writer.writerow([csv_cell(row.get(c)) for c in columns])
    audit(db,user,"CONTROL_DATA_EXPORTED","EXPORT",dataset,f"{len(rows)} dòng; bộ lọc đã áp dụng")
    db.commit()
    return Response("\ufeff"+stream.getvalue(),media_type="text/csv; charset=utf-8",headers={"Content-Disposition":f'attachment; filename="farmchain-{dataset}.csv"',"Cache-Control":"no-store"})


CATALOGS={"crops":("crop_type","crop_type_id","crop_name"),"units":("unit_of_measure","uom_id","uom_name"),
    "materials":("agricultural_input","input_id","input_name"),"packaging":("packaging_specification","spec_id","name")}


def reference_count(db, table, column, value):
    count=0
    for t in Base.metadata.tables.values():
        for c in t.columns:
            if any(f.column.table.name==table and f.column.name==column for f in c.foreign_keys):
                count += db.scalar(select(func.count()).select_from(t).where(c==value)) or 0
    return count


@router.get("/catalogs")
def catalogs(db: DB, _: Admin):
    result={}
    for category,(name,pk,label) in CATALOGS.items():
        result[category]=[{"id":r[pk],"name":r[label],"status":r["status"],"references":reference_count(db,name,pk,r[pk]),
            "detail":r.get("variety") or r.get("uom_code") or r.get("input_type") or str(r.get("net_kg") or "")} for r in table_rows(db,name)]
    result["provinces"]=[{"id":r.code,"name":r.name,"status":"AVAILABLE" if r.geometry_json else "BOUNDARY_NOT_IMPORTED","references":db.query(Base.metadata.tables["planting_area"]).filter_by(province_code=r.code).count(),"detail":r.source_url} for r in table_rows(db,"province_boundary")]
    result["criteria"]=[{"id":r.item_id,"name":r.criterion_text,"status":"PINNED_STANDARD","references":reference_count(db,"qa_checklist_item","item_id",r.item_id),"detail":r.test_definition_json} for r in table_rows(db,"qa_checklist_item")]
    from .workflow import TRANSITIONS
    result["statuses"]=[{"id":s,"name":s,"status":"SYSTEM_WORKFLOW","references":db.query(HarvestLot).filter_by(status=s).count(),"detail":sorted(v)} for s,v in TRANSITIONS.items()]
    result["history"]=normalize([dict(r) for r in table_rows(db,"control_config_version") if r.config_key.startswith("catalog:")])
    return result


class CatalogBody(Strict):
    name:str=Field(min_length=2,max_length=255)
    detail:str=Field(default="",max_length=255)
    code:str=Field(default="",max_length=24)
    dimension:Literal["MASS","AREA","VOLUME","COUNT"]="MASS"
    input_type:Literal["FERTILIZER","PESTICIDE","OTHER"]="OTHER"
    net_kg:Decimal|None=Field(default=None,gt=0,le=1000000,max_digits=10,decimal_places=3)
    reason:str=Field(min_length=5,max_length=2000)


def catalog_history(db,user,category,record_id,reason,payload):
    t=Base.metadata.tables["control_config_version"]
    key=f"catalog:{category}:{record_id}"
    version=(db.scalar(select(func.max(t.c.version)).where(t.c.config_key==key)) or 0)+1
    db.execute(t.insert().values(config_key=key,version=version,payload_json=normalize(payload),reason=reason,actor_id=user.user_id,created_at=utcnow()))
    audit(db,user,"CATALOG_VERSIONED",category.upper(),record_id,reason,new_value=normalize(payload))


@router.post("/catalogs/{category}",status_code=201)
def create_catalog(category:str,body:CatalogBody,db:DB,user:Admin,key:Key=None):
    previous=idempotent_result(db,user,"catalog-create:"+category,key)
    if previous:return previous
    if category not in CATALOGS:raise HTTPException(422,"Danh mục này dùng công cụ GIS / checklist / quy trình chuyên biệt để bảo toàn nguồn và tiêu chuẩn.")
    name,pk,label=CATALOGS[category]; t=Base.metadata.tables[name]
    if db.scalar(select(func.count()).select_from(t).where(func.lower(t.c[label])==body.name.lower())):raise HTTPException(409,"Tên danh mục đã tồn tại.")
    record_id=uid("cat");values={pk:record_id,label:body.name,"status":"ACTIVE"}
    if category=="crops":values.update(variety=body.detail or "Chưa khai báo",description="")
    elif category=="units":
        if not body.code or db.scalar(select(func.count()).select_from(t).where(t.c.uom_code==body.code)):raise HTTPException(422,"Mã đơn vị bắt buộc và không được trùng.")
        values.update(uom_code=body.code,dimension=body.dimension)
    elif category=="materials":values.update(input_type=body.input_type,registration_code=body.code or None,updated_by_user_id=user.user_id,updated_at=utcnow())
    else:
        if not body.net_kg:raise HTTPException(422,"Cần khối lượng tịnh của quy cách.")
        values.update(net_kg=body.net_kg,created_by=user.user_id,created_at=utcnow())
    db.execute(t.insert().values(**values))
    catalog_history(db,user,category,record_id,body.reason,values)
    result={"id":record_id}
    save_idempotent(db,user,"catalog-create:"+category,key,record_id,result);db.commit();return result


class CatalogStatus(Strict):
    status:Literal["ACTIVE","INACTIVE"]
    expected_status:str
    reason:str=Field(min_length=5,max_length=2000)


@router.patch("/catalogs/{category}/{record_id}")
def catalog_status(category:str,record_id:str,body:CatalogStatus,db:DB,user:Admin):
    if category not in CATALOGS:raise HTTPException(422,"Danh mục này có quy trình quản lý phiên bản chuyên biệt.")
    name,pk,_=CATALOGS[category];t=Base.metadata.tables[name]
    row=db.execute(select(t).where(t.c[pk]==record_id).with_for_update()).mappings().first()
    if not row:raise HTTPException(404,"Không tìm thấy mục.")
    if row.status!=body.expected_status:raise HTTPException(409,"Danh mục đã thay đổi.")
    # Canonical conversion units are required by operational records, not user-deletable.
    if category=="units" and row.uom_code in {"kg","ha"} and body.status!="ACTIVE":raise HTTPException(409,"Đơn vị chuẩn kg/ha được quy trình hệ thống sử dụng.")
    db.execute(update(t).where(t.c[pk]==record_id,t.c.status==body.expected_status).values(status=body.status))
    catalog_history(db,user,category,record_id,body.reason,{"oldStatus":row.status,"status":body.status,"references":reference_count(db,name,pk,record_id)})
    db.commit();return {"id":record_id,"status":body.status}


@catalog_router.get("/api/catalogs/packaging-specifications")
def packaging_catalog(db:DB,_:Annotated[object,Depends(require_roles("PACKER","QA","ADMIN"))]):
    return {"items":[{"id":r.spec_id,"name":r.name,"netKg":float(r.net_kg)} for r in table_rows(db,"packaging_specification") if r.status=="ACTIVE"]}


@router.get("/health")
def health(db:DB,_:Admin):
    from sqlalchemy import text
    db.execute(text("SELECT 1"))
    outbox=table_rows(db,"chain_outbox")
    observations=table_rows(db,"service_observation")
    latest={}
    for row in sorted(observations,key=lambda r:instant(r.checked_at)):
        latest[row.service]={"status":row.status,"checkedAt":as_iso(row.checked_at),"detail":row.detail}
    return {"database":{"status":"CONNECTED","engine":db.bind.dialect.name,"checkedAt":as_iso(utcnow())},
        "storage":{"status":"LOCAL_DIRECTORY_ACCESSIBLE" if settings.upload_dir.is_dir() and os.access(settings.upload_dir,os.R_OK|os.W_OK) else "LOCAL_DIRECTORY_UNAVAILABLE","remoteStatus":"CONFIGURED_UNCHECKED" if settings.supabase_url and settings.supabase_service_key else "NOT_CONFIGURED"},
        "api":{"status":"RESPONDING","checkedAt":as_iso(utcnow())},"observations":latest,
        "blockchain":{"status":"CONFIGURED_UNCHECKED" if settings.rpc_url and settings.contract_address else "NOT_CONFIGURED","chainId":settings.chain_id,"network":"MAINNET" if settings.chain_id==1 else "TESTNET" if settings.chain_id in {11155111,17000,31337,1337} else "UNCLASSIFIED","eventsByStatus":dict(Counter(r.status for r in outbox))},
        "ai":{"status":"CONFIGURED_UNCHECKED" if settings.local_ai_url or (settings.gemini_api_key and settings.gemini_model) else "NOT_CONFIGURED","model":settings.local_ai_model if settings.local_ai_url else settings.gemini_model or None},
        "jobs":{"status":"NO_HEARTBEAT_IN_ARCHITECTURE","latestAttemptAt":max((as_iso(r.next_attempt_at) for r in outbox if r.attempts),default=None),"failed":sum(r.status=="TRANSACTION_FAILED" for r in outbox),"meaning":"Thời điểm retry được lên lịch, không phải heartbeat hay bằng chứng worker đang chạy."}}


@router.post("/health/probe")
async def probe(db:DB,user:Admin):
    import httpx
    results=[]
    async with httpx.AsyncClient(timeout=5,follow_redirects=False) as client:
        for service,url,headers in [
            ("AI",settings.local_ai_url.rstrip("/")+"/api/tags" if settings.local_ai_url else (f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}" if settings.gemini_api_key and settings.gemini_model else None),{} if settings.local_ai_url else {"x-goog-api-key":settings.gemini_api_key}),
            ("STORAGE",settings.supabase_url+"/storage/v1/bucket/"+settings.storage_bucket if settings.supabase_url and settings.supabase_service_key else None,{"Authorization":"Bearer "+settings.supabase_service_key,"apikey":settings.supabase_service_key})]:
            status="NOT_CONFIGURED";detail="Chưa cấu hình dịch vụ."
            if url:
                try:
                    response=await client.get(url,headers=headers)
                    status="CONNECTED" if response.is_success else "HTTP_ERROR"
                    detail=f"HTTP {response.status_code}; kiểm tra tại thời điểm này."
                except httpx.HTTPError:status="UNREACHABLE";detail="Không kết nối được trong thời hạn 5 giây."
            results.append((service,status,detail))
        status="NOT_CONFIGURED";detail="Chưa cấu hình RPC và contract."
        if settings.rpc_url and settings.contract_address:
            try:
                response=await client.post(settings.rpc_url,json={"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]})
                response.raise_for_status();actual=int(response.json()["result"],16)
                status="CONNECTED" if actual==settings.chain_id else "CHAIN_MISMATCH"
                detail=f"RPC chain ID {actual}; cấu hình {settings.chain_id}. Chưa xác minh contract bằng probe này."
            except (httpx.HTTPError,KeyError,ValueError,TypeError):status="UNREACHABLE";detail="RPC không trả chain ID hợp lệ."
        results.append(("BLOCKCHAIN",status,detail))
    for service,status,detail in results:
        db.execute(Base.metadata.tables["service_observation"].insert().values(observation_id=uid("probe"),service=service,status=status,detail=detail,checked_at=utcnow(),actor_id=user.user_id))
    audit(db,user,"SYSTEM_SERVICES_PROBED","SYSTEM","health","Kiểm tra dịch vụ thực tế; không lưu URL, key hoặc nội dung phản hồi.")
    db.commit();return {"items":[{"service":s,"status":v,"detail":d} for s,v,d in results]}
