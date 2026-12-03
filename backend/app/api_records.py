from __future__ import annotations
from datetime import date, datetime
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .database import get_db, utcnow, SCHEMA_TABLES
from .api_common import (
    current_user,
    require_roles,
    role_code,
    uid,
    audit,
    get_scoped_lot,
    as_iso,
    add_event,
    serialize_area,
    scoped_areas,
)
from .models import (
    Organization,
    PlantingArea,
    HarvestLot,
    CultivationLog,
    CultivationActivity,
    CultivationLogVersion,
    FileAsset,
    QAChecklist,
    QAChecklistItem,
    CropType,
    GS1Product,
    GS1Config,
    HarvestSchedule,
    Notification,
    UserAccount,
)
from .blockchain import enqueue_registry
from sqlalchemy import select, insert
from .models import AgriculturalInput, LotIncident

router = APIRouter()
DB = Annotated[Session, Depends(get_db)]
User = Annotated[object, Depends(current_user)]
Admin = Annotated[object, Depends(require_roles("ADMIN"))]
Staff = Annotated[object, Depends(require_roles("FARMER", "PACKER", "QA", "ADMIN"))]
QA = Annotated[object, Depends(require_roles("QA", "ADMIN"))]


class ProfileBody(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    address: str | None = Field(default=None, max_length=1000)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=191)


class CropBody(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    variety: str = Field(min_length=2, max_length=255)


class ProductBody(BaseModel):
    crop_type_id: str
    name: str = Field(min_length=3, max_length=255)
    gtin: str = Field(pattern=r"^\d{8,14}$")


class ChecklistBody(BaseModel):
    crop_type_id: str
    criteria: list[str] = Field(min_length=1, max_length=50)


class CorrectionBody(BaseModel):
    activity_id: str | None = None
    activity_detail: str = Field(min_length=3, max_length=2000)
    reason: str = Field(min_length=5, max_length=1000)


class SupplementBody(BaseModel):
    target_org_id: str
    content: str = Field(min_length=5, max_length=2000)


class ResponseBody(BaseModel):
    content: str = Field(min_length=5, max_length=2000)


class CorrectionReviewBody(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    reason: str = Field(min_length=5, max_length=1000)


class CertificateBody(BaseModel):
    file_id: str
    organization_id: str
    type: str = Field(min_length=2, max_length=255)
    number: str = Field(min_length=2, max_length=96)
    issuer: str = Field(min_length=3, max_length=255)
    valid_from: date
    valid_to: date
    is_public: bool = False


class MaterialBody(BaseModel):
    type: Literal["FERTILIZER", "PESTICIDE", "IRRIGATION", "OTHER"]
    name: str = Field(min_length=3, max_length=255)
    registration_code: str = Field(min_length=2, max_length=96)


class ScheduleBody(BaseModel):
    area_id: str
    target_org_id: str
    planned_harvest_at: datetime
    estimated_kg: float = Field(gt=0, le=1_000_000, allow_inf_nan=False)


class IncidentBody(BaseModel):
    type: Literal["QUALITY", "DAMAGE", "LOSS", "CONTAMINATION", "OTHER"]
    description: str = Field(min_length=5, max_length=2000)
    affected_kg: float | None = Field(
        default=None, ge=0, le=1_000_000, allow_inf_nan=False
    )


@router.get("/api/organization/profile")
def profile(db: DB, user: Staff):
    org = db.get(Organization, user.organization_id)
    return {
        "id": org.organization_id,
        "name": org.name,
        "address": org.address,
        "phone": org.phone,
        "email": org.email,
        "type": org.org_type,
    }


@router.patch("/api/organization/profile")
def update_profile(
    body: ProfileBody,
    db: DB,
    user: Annotated[object, Depends(require_roles("FARMER", "PACKER", "ADMIN"))],
):
    org = db.get(Organization, user.organization_id)
    org.name, org.address, org.phone, org.email = (
        body.name,
        body.address,
        body.phone,
        body.email,
    )
    audit(
        db,
        user,
        "ORGANIZATION_PROFILE_CHANGED",
        "ORGANIZATION",
        org.organization_id,
        "Cập nhật thông tin tổ chức",
    )
    db.commit()
    return {"id": org.organization_id}


@router.get("/api/planting-areas/{area_id}")
def area_detail(area_id: str, db: DB, user: Staff):
    area = scoped_areas(db, user).filter(PlantingArea.area_id == area_id).first()
    if not area:
        raise HTTPException(404, "Vùng trồng không thuộc phạm vi được cấp quyền.")
    lots = db.query(HarvestLot).filter_by(area_id=area_id).all()
    return {
        "area": serialize_area(db, area, user),
        "lots": [
            {
                "id": l.lot_id,
                "code": l.lot_code,
                "status": l.status,
                "harvestKg": str(l.harvest_quantity),
            }
            for l in lots
        ],
        "actualYieldKg": sum(
            float(l.harvest_quantity) for l in lots if l.kind == "HARVEST"
        ),
    }


@router.post("/api/admin/catalogs/crops", status_code=201)
def create_crop(body: CropBody, db: DB, admin: Admin):
    crop = CropType(
        crop_type_id=uid("crop"),
        crop_name=body.name,
        variety=body.variety,
        description="",
    )
    db.add(crop)
    audit(db, admin, "CROP_CREATED", "CROP_TYPE", crop.crop_type_id, body.name)
    db.commit()
    return {"id": crop.crop_type_id}


@router.post("/api/admin/catalogs/products", status_code=201)
def create_product(body: ProductBody, db: DB, admin: Admin):
    if not db.get(CropType, body.crop_type_id):
        raise HTTPException(422, "Cây trồng không tồn tại.")
    if len(body.gtin) not in {8, 12, 13, 14}:
        raise HTTPException(422, "GTIN phải dài 8, 12, 13 hoặc 14 chữ số.")
    digits = [int(x) for x in body.gtin]
    if (
        10
        - sum(n * (3 if i % 2 == 0 else 1) for i, n in enumerate(reversed(digits[:-1])))
        % 10
    ) % 10 != digits[-1]:
        raise HTTPException(422, "Chữ số kiểm tra GTIN không hợp lệ.")
    product = GS1Product(
        product_id=uid("product"),
        crop_type_id=body.crop_type_id,
        configured_by_user_id=admin.user_id,
        gtin=body.gtin,
        product_name=body.name,
        status="ACTIVE",
    )
    db.add(product)
    if not db.query(GS1Config).filter_by(status="ACTIVE").first():
        from .settings import settings

        db.add(
            GS1Config(
                config_id=uid("gs1"),
                configured_by_user_id=admin.user_id,
                resolver_domain=settings.public_base_url + "/trace",
                batch_rule="LOT_CODE",
                status="ACTIVE",
                created_at=utcnow(),
            )
        )
    audit(db, admin, "PRODUCT_CREATED", "GS1_PRODUCT", product.product_id, body.name)
    db.commit()
    return {"id": product.product_id}


@router.post("/api/admin/checklists", status_code=201)
def create_checklist(body: ChecklistBody, db: DB, admin: Admin):
    if not db.get(CropType, body.crop_type_id):
        raise HTTPException(422, "Cây trồng không tồn tại.")
    if any(not 3 <= len(c.strip()) <= 1000 for c in body.criteria):
        raise HTTPException(422, "Tiêu chí cần dài 3–1000 ký tự.")
    previous = (
        db.query(QAChecklist)
        .filter_by(crop_type_id=body.crop_type_id, organization_id=None)
        .order_by(QAChecklist.version_no.desc())
        .with_for_update()
        .all()
    )
    for checklist in previous:
        if checklist.status == "ACTIVE":
            checklist.status = "RETIRED"
    row = QAChecklist(
        checklist_id=uid("checklist"),
        crop_type_id=body.crop_type_id,
        created_by_user_id=admin.user_id,
        version_no=previous[0].version_no + 1 if previous else 1,
        status="ACTIVE",
        created_at=utcnow(),
        activated_at=utcnow(),
    )
    db.add(row)
    db.flush()
    for index, text in enumerate(body.criteria):
        db.add(
            QAChecklistItem(
                item_id=uid("criterion"),
                checklist_id=row.checklist_id,
                criterion_code=f"C{index + 1}",
                criterion_text=text.strip(),
                is_required=True,
                display_order=index,
            )
        )
    audit(
        db,
        admin,
        "CHECKLIST_CREATED",
        "QA_CHECKLIST",
        row.checklist_id,
        "Tạo phiên bản checklist",
    )
    db.commit()
    return {"id": row.checklist_id}


@router.get("/api/lots/{lot_id}/checklist")
def checklist_for_lot(lot_id: str, db: DB, user: QA):
    lot = get_scoped_lot(db, user, lot_id)
    from .quality import select_checklist
    from .models import QAInspection

    case = db.query(QAInspection).filter_by(lot_id=lot_id, status="DRAFT").first()
    checklist = select_checklist(db, lot, case.checklist_id if case else None)
    if not checklist:
        raise HTTPException(404, "Chưa có checklist cho cây trồng.")
    return {
        "id": checklist.checklist_id,
        "version": checklist.version_no,
        "items": [
            {
                "id": i.item_id,
                "code": i.criterion_code,
                "text": i.criterion_text,
                "required": i.is_required,
            }
            for i in db.query(QAChecklistItem)
            .filter_by(checklist_id=checklist.checklist_id)
            .order_by(QAChecklistItem.display_order)
        ],
    }


@router.post("/api/farmer/cultivation-logs/{log_id}/corrections", status_code=201)
def correct_log(
    log_id: str,
    body: CorrectionBody,
    db: DB,
    user: Annotated[object, Depends(require_roles("FARMER"))],
):
    log = db.query(CultivationLog).filter_by(log_id=log_id).with_for_update().first()
    area = db.get(PlantingArea, log.area_id) if log else None
    if not area or area.organization_id != user.organization_id:
        raise HTTPException(404, "Nhật ký không thuộc nông hộ.")
    # Corrections are immutable versions. The original activity/event is never overwritten.
    activities = db.query(CultivationActivity).filter_by(log_id=log_id).all()
    target = (
        next((a for a in activities if a.activity_id == body.activity_id), None)
        if body.activity_id
        else (activities[0] if len(activities) == 1 else None)
    )
    if not target:
        raise HTTPException(422, "Cần chỉ định activity_id hợp lệ trong nhật ký.")
    versions = (
        db.query(CultivationLogVersion)
        .filter_by(log_id=log_id)
        .order_by(CultivationLogVersion.version_no.desc())
        .all()
    )
    version = CultivationLogVersion(
        version_id=uid("log-version"),
        log_id=log_id,
        version_no=versions[0].version_no + 1 if versions else 1,
        changed_by_user_id=user.user_id,
        snapshot_json={
            "activityId": target.activity_id,
            "proposedActivityDetail": body.activity_detail,
            "originalLogId": log_id,
            "status": "PENDING_QA" if log.status == "LOCKED" else "RECORDED_CORRECTION",
        },
        change_reason=body.reason,
        created_at=utcnow(),
    )
    db.add(version)
    db.flush()
    request_id = None
    if log.status == "LOCKED":
        request_id = uid("log-correction")
        table = SCHEMA_TABLES["log_correction_request"]
        db.execute(
            insert(table).values(
                request_id=request_id,
                log_id=log_id,
                requested_by_user_id=user.user_id,
                reviewed_by_user_id=None,
                resulting_version_id=version.version_id,
                reason=body.reason,
                proposed_changes_json=version.snapshot_json,
                status="PENDING",
                requested_at=utcnow(),
                reviewed_at=None,
            )
        )
    enqueue_registry(
        db,
        user,
        area.area_id,
        log_id,
        "CULTIVATION_CORRECTION",
        {
            "versionId": version.version_id,
            "version": version.version_no,
            "changes": version.snapshot_json,
            "reason": body.reason,
        },
    )
    audit(db, user, "LOG_CORRECTION_RECORDED", "CULTIVATION_LOG", log_id, body.reason)
    db.commit()
    return {
        "id": version.version_id,
        "requestId": request_id,
        "version": version.version_no,
        "status": version.snapshot_json["status"],
    }


@router.post("/api/qa/log-corrections/{request_id}/review")
def review_correction(request_id: str, body: CorrectionReviewBody, db: DB, user: QA):
    table = SCHEMA_TABLES["log_correction_request"]
    record = (
        db.execute(
            select(table).where(table.c.request_id == request_id).with_for_update()
        )
        .mappings()
        .first()
    )
    if not record:
        raise HTTPException(404, "Không tìm thấy yêu cầu hiệu chỉnh.")
    log = db.get(CultivationLog, record["log_id"])
    area = scoped_areas(db, user).filter(PlantingArea.area_id == log.area_id).first()
    if not area:
        raise HTTPException(403, "Nhật ký không thuộc phạm vi QA được giao.")
    if record["status"] != "PENDING":
        raise HTTPException(409, "Yêu cầu đã được xử lý.")
    db.execute(
        table.update()
        .where(table.c.request_id == request_id)
        .values(
            status=body.decision, reviewed_by_user_id=user.user_id, reviewed_at=utcnow()
        )
    )
    enqueue_registry(
        db,
        user,
        area.area_id,
        log.log_id,
        "CULTIVATION_CORRECTION_" + body.decision,
        {
            "requestId": request_id,
            "versionId": record["resulting_version_id"],
            "reason": body.reason,
        },
    )
    audit(
        db,
        user,
        "LOG_CORRECTION_" + body.decision,
        "LOG_CORRECTION_REQUEST",
        request_id,
        body.reason,
    )
    db.commit()
    return {"id": request_id, "status": body.decision}


@router.post("/api/lots/{lot_id}/supplement-requests", status_code=201)
def supplement(lot_id: str, body: SupplementBody, db: DB, user: QA):
    lot = get_scoped_lot(db, user, lot_id)
    from .models import QAInspection

    case = db.query(QAInspection).filter_by(lot_id=lot_id, status="DRAFT").first()
    if case and case.assigned_to != user.user_id and role_code(db, user) != "ADMIN":
        raise HTTPException(
            403, "Chỉ người phụ trách hồ sơ hoặc Admin được yêu cầu bổ sung."
        )
    if lot.kind == "FINISHED":
        if lot.status not in {"QA_PENDING", "QA_REVIEWING", "QA_RETEST_PENDING"}:
            raise HTTPException(
                409, "Chỉ yêu cầu bổ sung khi đang kiểm định thành phẩm."
            )
        from .workflow import transition

        old = lot.status
        transition(lot, "QA_SUPPLEMENT")
        from .api_common import add_history

        add_history(db, lot, user, old, lot.status, body.content)
    area = db.get(PlantingArea, lot.area_id)
    if body.target_org_id not in {area.organization_id, lot.custodian_org_id}:
        raise HTTPException(422, "Tổ chức nhận không liên quan đến lô.")
    table = SCHEMA_TABLES["supplement_request"]
    request_id = uid("supplement")
    db.execute(
        insert(table).values(
            request_id=request_id,
            lot_id=lot_id,
            requested_by_user_id=user.user_id,
            target_org_id=body.target_org_id,
            target_unit_id=None,
            request_content=body.content,
            status="OPEN",
            created_at=utcnow(),
            due_at=None,
        )
    )
    add_event(db, lot, user, "SUPPLEMENT_REQUESTED", "", "QA yêu cầu bổ sung hồ sơ")
    audit(
        db, user, "SUPPLEMENT_REQUESTED", "SUPPLEMENT_REQUEST", request_id, body.content
    )
    db.commit()
    return {"id": request_id, "status": "OPEN"}


@router.get("/api/lots/{lot_id}/supplement-requests")
def supplements(lot_id: str, db: DB, user: Staff):
    get_scoped_lot(db, user, lot_id)
    table = SCHEMA_TABLES["supplement_request"]
    return {
        "items": [
            dict(r)
            for r in db.execute(
                select(table).where(table.c.lot_id == lot_id)
            ).mappings()
        ]
    }


@router.post("/api/supplement-requests/{request_id}/responses", status_code=201)
def supplement_response(request_id: str, body: ResponseBody, db: DB, user: Staff):
    table = SCHEMA_TABLES["supplement_request"]
    response_table = SCHEMA_TABLES["supplement_response"]
    record = (
        db.execute(
            select(table).where(table.c.request_id == request_id).with_for_update()
        )
        .mappings()
        .first()
    )
    if not record or record["target_org_id"] != user.organization_id:
        raise HTTPException(404, "Không có yêu cầu thuộc tổ chức hiện tại.")
    if record["status"] != "OPEN":
        raise HTTPException(409, "Yêu cầu đã được phản hồi.")
    response_id = uid("response")
    db.execute(
        insert(response_table).values(
            response_id=response_id,
            request_id=request_id,
            responded_by_user_id=user.user_id,
            response_content=body.content,
            submitted_at=utcnow(),
        )
    )
    db.execute(
        table.update()
        .where(table.c.request_id == request_id)
        .values(status="RESPONDED")
    )
    lot = get_scoped_lot(db, user, record["lot_id"])
    add_event(db, lot, user, "SUPPLEMENT_RESPONDED", "", "Đã phản hồi yêu cầu bổ sung")
    audit(
        db,
        user,
        "SUPPLEMENT_RESPONDED",
        "SUPPLEMENT_REQUEST",
        request_id,
        "Đã bổ sung hồ sơ",
    )
    db.commit()
    return {"id": response_id}


@router.post("/api/qa/certificates", status_code=201)
def certificate(body: CertificateBody, db: DB, user: QA):
    file = db.get(FileAsset, body.file_id)
    if not file or not db.get(Organization, body.organization_id):
        raise HTTPException(422, "File hoặc tổ chức không tồn tại.")
    if role_code(db, user) != "ADMIN" and file.organization_id != user.organization_id:
        raise HTTPException(403, "Không được dùng file của tổ chức khác.")
    if body.valid_to < body.valid_from:
        raise HTTPException(422, "Thời hạn chứng nhận không hợp lệ.")
    table = SCHEMA_TABLES["organization_certificate"]
    certificate_id = uid("certificate")
    db.execute(
        insert(table).values(
            certificate_id=certificate_id,
            organization_id=body.organization_id,
            file_id=body.file_id,
            uploaded_by_user_id=user.user_id,
            certificate_type=body.type,
            certificate_no=body.number,
            issuer_name=body.issuer,
            valid_from=body.valid_from,
            valid_to=body.valid_to,
            is_public=body.is_public,
        )
    )
    audit(
        db,
        user,
        "CERTIFICATE_RECORDED",
        "ORGANIZATION_CERTIFICATE",
        certificate_id,
        "Ghi nhận chứng nhận do QA/Admin cung cấp; không do AI cấp.",
    )
    db.commit()
    return {"id": certificate_id}


@router.get("/api/catalogs/materials")
def materials(db: DB, _: Staff):
    return {
        "items": [
            {
                "id": m.input_id,
                "type": m.input_type,
                "name": m.input_name,
                "registrationCode": m.registration_code,
            }
            for m in db.query(AgriculturalInput).filter_by(status="ACTIVE")
        ]
    }


@router.post("/api/admin/catalogs/materials", status_code=201)
def create_material(body: MaterialBody, db: DB, admin: Admin):
    row = AgriculturalInput(
        input_id=uid("material"),
        updated_by_user_id=admin.user_id,
        input_type=body.type,
        input_name=body.name,
        registration_code=body.registration_code,
        status="ACTIVE",
        updated_at=utcnow(),
    )
    db.add(row)
    audit(db, admin, "MATERIAL_CREATED", "AGRICULTURAL_INPUT", row.input_id, body.name)
    db.commit()
    return {"id": row.input_id}


@router.post("/api/farmer/harvest-schedules", status_code=201)
def create_schedule(
    body: ScheduleBody,
    db: DB,
    user: Annotated[object, Depends(require_roles("FARMER"))],
):
    area = db.get(PlantingArea, body.area_id)
    target = db.get(Organization, body.target_org_id)
    if not area or area.organization_id != user.organization_id:
        raise HTTPException(404, "Vùng trồng không thuộc tổ chức.")
    if not target or target.status != "ACTIVE" or target.org_type != "PACKER":
        raise HTTPException(422, "Đơn vị tiếp nhận không hợp lệ.")
    from .models import UnitOfMeasure

    unit = db.query(UnitOfMeasure).filter_by(uom_code="kg").one()
    row = HarvestSchedule(
        schedule_id=uid("schedule"),
        area_id=area.area_id,
        target_lot_id=None,
        producer_org_id=user.organization_id,
        facility_org_id=target.organization_id,
        created_by_user_id=user.user_id,
        uom_id=unit.uom_id,
        planned_harvest_at=body.planned_harvest_at,
        estimated_quantity=body.estimated_kg,
        status="PLANNED",
        created_at=utcnow(),
    )
    db.add(row)
    db.flush()
    for recipient in db.query(UserAccount).filter_by(
        organization_id=target.organization_id, status="ACTIVE"
    ):
        db.add(
            Notification(
                notification_id=uid("notify"),
                recipient_user_id=recipient.user_id,
                schedule_id=row.schedule_id,
                notification_type="HARVEST_SCHEDULED",
                title="Lịch thu hoạch mới",
                message=area.area_name,
                created_at=utcnow(),
                deep_link="/dashboard",
                entity_id=row.schedule_id,
            )
        )
    audit(
        db,
        user,
        "HARVEST_SCHEDULE_CREATED",
        "HARVEST_SCHEDULE",
        row.schedule_id,
        "Lập lịch thu hoạch",
    )
    db.commit()
    return {"id": row.schedule_id}


@router.get("/api/harvest-schedules")
def schedules(db: DB, user: Staff):
    query = db.query(HarvestSchedule)
    if role_code(db, user) != "ADMIN":
        from sqlalchemy import or_

        query = query.filter(
            or_(
                HarvestSchedule.producer_org_id == user.organization_id,
                HarvestSchedule.facility_org_id == user.organization_id,
            )
        )
    return {
        "items": [
            {
                "id": r.schedule_id,
                "areaId": r.area_id,
                "plannedAt": as_iso(r.planned_harvest_at),
                "estimatedKg": float(r.estimated_quantity),
                "status": r.status,
            }
            for r in query.order_by(HarvestSchedule.created_at.desc()).limit(200)
        ]
    }


@router.post("/api/lots/{lot_id}/incidents", status_code=201)
def incident(lot_id: str, body: IncidentBody, db: DB, user: Staff):
    lot = get_scoped_lot(db, user, lot_id)
    if body.affected_kg is not None and body.affected_kg > float(lot.harvest_quantity):
        raise HTTPException(422, "Khối lượng ảnh hưởng vượt khối lượng lô.")
    row = LotIncident(
        incident_id=uid("incident"),
        lot_id=lot_id,
        step_id=None,
        recorded_by_user_id=user.user_id,
        uom_id=lot.uom_id,
        incident_type=body.type,
        affected_quantity=body.affected_kg,
        occurred_at=utcnow(),
        description=body.description,
    )
    db.add(row)
    add_event(db, lot, user, "INCIDENT_REPORTED", "", "Đã ghi nhận sự cố cần xác minh")
    audit(
        db, user, "INCIDENT_REPORTED", "LOT_INCIDENT", row.incident_id, body.description
    )
    db.commit()
    return {"id": row.incident_id}
