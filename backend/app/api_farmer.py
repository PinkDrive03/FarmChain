"""Farmer workspace projections and contextual commands over the existing trace chain."""

from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile
from pydantic import Field
from sqlalchemy.orm import Session

from .api_common import (
    require_roles,
    get_scoped_lot,
    assert_version,
    audit,
    uid,
    add_event,
    add_history,
    serialize_area,
    serialize_lot,
    idempotent_result,
    save_idempotent,
    as_iso,
)
from .api_business import BaseModel, CreateSeasonBody, CreateLotBody, create_lot
from .database import get_db, utcnow
from .models import (
    CropSeason,
    PlantingArea,
    CultivationLog,
    CultivationActivity,
    HarvestLot,
    LotHandover,
    LotReceipt,
    Organization,
    LotCultivationLog,
    LotTransformation,
    LotTransformationDetail,
    FarmingTask,
    FileAsset,
    CultivationActivityAttachment,
    LotDocument,
    AuditLog,
    UserAccount,
)
from .farming import (
    own_season,
    season_json,
    season_insights,
    validate_season,
    instant,
    VN,
    ACTIVITY_TYPES,
    allocated,
    quantity_text,
    season_area,
    today,
)
from .blockchain import enqueue_registry

router = APIRouter(prefix="/api/farmer", tags=["Farmer workflow"])
DB = Annotated[Session, Depends(get_db)]
Farmer = Annotated[UserAccount, Depends(require_roles("FARMER"))]
Key = Annotated[str | None, Header(alias="Idempotency-Key")]


def activity_json(db, activity, log):
    files = (
        db.query(FileAsset)
        .join(CultivationActivityAttachment)
        .filter(CultivationActivityAttachment.activity_id == activity.activity_id)
        .all()
    )
    return {
        "id": activity.activity_id,
        "logId": log.log_id,
        "seasonId": log.season_id,
        "areaId": log.area_id,
        "type": activity.activity_type,
        "detail": activity.activity_detail,
        "date": str(log.log_date),
        "occurredAt": instant(activity.activity_at).isoformat(),
        "data": activity.activity_data_json or {},
        "locked": log.status == "LOCKED",
        "files": [
            {
                "id": f.file_id,
                "name": f.file_name,
                "url": f"/api/farmer/activities/{activity.activity_id}/files/{f.file_id}",
            }
            for f in files
        ],
    }


def task_json(task):
    return {
        "id": task.task_id,
        "seasonId": task.season_id,
        "type": task.activity_type,
        "title": task.title,
        "plannedAt": instant(task.planned_at).isoformat(),
        "status": task.status,
        "notes": task.notes,
        "completedLogId": task.completed_log_id,
        "version": task.record_version,
    }


@router.get("/workspace")
def workspace(db: DB, user: Farmer):
    areas = (
        db.query(PlantingArea)
        .filter_by(organization_id=user.organization_id)
        .order_by(PlantingArea.created_at.desc())
        .all()
    )
    ids = [a.area_id for a in areas]
    seasons = (
        db.query(CropSeason)
        .filter(CropSeason.area_id.in_(ids))
        .order_by(CropSeason.start_date.desc())
        .all()
    )
    lots = (
        db.query(HarvestLot)
        .filter(HarvestLot.area_id.in_(ids), HarvestLot.kind == "HARVEST")
        .order_by(HarvestLot.created_at.desc())
        .all()
    )
    activities = (
        db.query(CultivationActivity, CultivationLog)
        .join(CultivationLog)
        .filter(CultivationLog.area_id.in_(ids))
        .order_by(CultivationActivity.activity_at.desc())
        .all()
    )
    handovers = (
        db.query(LotHandover)
        .filter(LotHandover.from_org_id == user.organization_id)
        .order_by(LotHandover.handed_over_at.desc())
        .all()
    )
    serialized_handovers = []
    findings = [f for season in seasons for f in season_insights(db, season)]
    recent_requests = {}
    for h in handovers:
        transfer = db.get(HarvestLot, h.lot_id)
        receipt = db.query(LotReceipt).filter_by(handover_id=h.handover_id).first()
        qty = h.quantity_kg if h.quantity_kg is not None else transfer.harvest_quantity
        signature = (h.source_lot_id or h.lot_id, h.to_org_id, str(qty))
        previous = recent_requests.get(signature)
        if h.status in {"PENDING", "ACCEPTED"}:
            if (
                previous
                and abs((h.handed_over_at - previous.handed_over_at).total_seconds())
                < 60
            ):
                findings.append(
                    {
                        "id": "duplicate:" + h.handover_id,
                        "seasonId": transfer.season_id,
                        "areaId": transfer.area_id,
                        "code": "POSSIBLE_DUPLICATE",
                        "source": "RULES",
                        "method": "farming-rules-v1",
                        "message": "Hai yêu cầu bàn giao cùng lô, cơ sở và khối lượng trong 60 giây. Hãy đối chiếu xem có nhập trùng.",
                        "evidence": [h.handover_id, previous.handover_id],
                    }
                )
            recent_requests[signature] = h
        serialized_handovers.append(
            {
                "id": h.handover_id,
                "sourceLotId": h.source_lot_id or h.lot_id,
                "lotId": h.lot_id,
                "code": transfer.lot_code,
                "packer": db.get(Organization, h.to_org_id).name,
                "quantityKg": float(qty),
                "receivedKg": float(receipt.actual_quantity) if receipt else None,
                "returnedKg": float(h.returned_kg or 0),
                "status": h.status,
                "lotStatus": transfer.status,
                "date": as_iso(h.handed_over_at),
                "note": h.note
                + (" · Phản hồi: " + h.response_note if h.response_note else ""),
            }
        )
        if receipt and receipt.actual_quantity != qty - (h.returned_kg or 0):
            findings.append(
                {
                    "id": "handover:" + h.handover_id,
                    "seasonId": transfer.season_id,
                    "areaId": transfer.area_id,
                    "code": "MASS_DISCREPANCY",
                    "source": "RULES",
                    "method": "farming-rules-v1",
                    "message": f"{transfer.lot_code}: bàn giao {quantity_text(qty)} kg, thực nhận {quantity_text(receipt.actual_quantity)} kg. Cần đối chiếu chênh lệch.",
                    "evidence": [h.handover_id, receipt.receipt_id],
                }
            )
    task_rows = (
        db.query(FarmingTask)
        .filter(FarmingTask.season_id.in_([s.season_id for s in seasons]))
        .order_by(FarmingTask.planned_at)
        .all()
    )
    actors = db.query(UserAccount.user_id).filter_by(
        organization_id=user.organization_id
    )
    history = (
        db.query(AuditLog)
        .filter(AuditLog.actor_user_id.in_(actors))
        .order_by(AuditLog.created_at.desc())
        .limit(500)
        .all()
    )
    return {
        "areas": [serialize_area(db, a, user) for a in areas],
        "seasons": [season_json(db, s) for s in seasons],
        "activities": [activity_json(db, a, l) for a, l in activities],
        "lots": [
            {
                **serialize_lot(db, l),
                "seasonId": l.season_id,
                "areaId": l.area_id,
                "originalKg": float(l.harvest_quantity),
                "allocatedKg": float(allocated(db, l)),
                "remainingKg": float(l.harvest_quantity - allocated(db, l)),
                "quality": l.initial_quality,
                "notes": l.harvest_notes,
            }
            for l in lots
        ],
        "handovers": serialized_handovers,
        "packers": [
            {"id": o.organization_id, "name": o.name}
            for o in db.query(Organization)
            .filter_by(org_type="PACKER", status="ACTIVE")
            .all()
        ],
        "tasks": [task_json(t) for t in task_rows],
        "insights": findings,
        "history": [
            {
                "id": a.audit_id,
                "action": a.action_type,
                "entity": a.entity_type,
                "recordId": a.record_id,
                "reason": a.reason,
                "occurredAt": as_iso(a.created_at),
            }
            for a in history
        ],
        "historyLimit": 500,
        "generatedAt": utcnow().isoformat(),
    }


class UpdateSeasonBody(CreateSeasonBody):
    status: Literal["PLANNED", "ACTIVE", "COMPLETED", "CANCELLED"]
    expected_version: int = Field(ge=1)


@router.patch("/seasons/{season_id}")
def update_season(season_id: str, body: UpdateSeasonBody, db: DB, user: Farmer):
    season = own_season(db, user, season_id, lock=True)
    assert_version(season, body.expected_version)
    previous_snapshot = season_json(db, season)
    if season.area_id != body.area_id:
        raise HTTPException(422, "Không chuyển mùa vụ sang vùng trồng khác.")
    allowed = {
        "PLANNED": {"PLANNED", "ACTIVE", "CANCELLED"},
        "ACTIVE": {"ACTIVE", "COMPLETED", "CANCELLED"},
    }
    if body.status not in allowed.get(season.status, set()):
        raise HTTPException(409, "Mùa vụ đã đóng hoặc chuyển trạng thái không hợp lệ.")
    validate_season(body, db.get(PlantingArea, season.area_id))
    lots = db.query(HarvestLot).filter_by(season_id=season_id, kind="HARVEST").all()
    if body.status == "CANCELLED" and lots:
        raise HTTPException(
            409, "Mùa vụ đã thu hoạch không được hủy. Hãy hoàn tất mùa vụ."
        )
    if body.status == "COMPLETED" and not lots:
        raise HTTPException(422, "Cần ghi nhận thu hoạch trước khi hoàn tất mùa vụ.")
    dates = [
        l.log_date for l in db.query(CultivationLog).filter_by(season_id=season_id)
    ] + [l.harvest_date for l in lots]
    if body.status == "COMPLETED" and body.end_date and body.end_date > today():
        raise HTTPException(422, "Ngày hoàn tất mùa vụ không được nằm ở tương lai.")
    if any(d < body.start_date or (body.end_date and d > body.end_date) for d in dates):
        raise HTTPException(
            422, "Khoảng thời gian mới không chứa toàn bộ nhật ký và lô thu hoạch."
        )
    season.season_name, season.variety = body.name, body.variety
    season.start_date, season.end_date = body.start_date, body.end_date
    if body.status == "COMPLETED" and not season.end_date:
        season.end_date = today()
    season.actual_area_ha = body.actual_area_ha or season_area(
        db.get(PlantingArea, season.area_id).area_size
    )
    season.expected_harvest_date, season.expected_yield_kg = (
        body.expected_harvest_date,
        body.expected_yield_kg,
    )
    season.status = body.status
    season.record_version += 1
    if body.status in {"COMPLETED", "CANCELLED"}:
        for task in db.query(FarmingTask).filter_by(
            season_id=season_id, status="PLANNED"
        ):
            task.status, task.updated_at = "CANCELLED", utcnow()
            task.record_version += 1
    enqueue_registry(
        db, user, season.area_id, season_id, "SEASON_UPDATED", season_json(db, season)
    )
    audit(
        db,
        user,
        "SEASON_UPDATED",
        "CROP_SEASON",
        season_id,
        body.status,
        old_value=previous_snapshot,
        new_value=season_json(db, season),
    )
    db.commit()
    return {"season": season_json(db, season)}


class HarvestBody(BaseModel):
    harvest_date: date
    quantity: Decimal = Field(gt=0, le=1000000, max_digits=10, decimal_places=3)
    unit: Literal["kg", "t"] = "kg"
    initial_quality: str = Field(min_length=2, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)


@router.post("/seasons/{season_id}/harvests", status_code=201)
def harvest(
    season_id: str, body: HarvestBody, db: DB, user: Farmer, idempotency_key: Key = None
):
    season = own_season(db, user, season_id, lock=True)
    area = db.get(PlantingArea, season.area_id)
    return create_lot(
        CreateLotBody(
            code="FC-"
            + body.harvest_date.strftime("%Y%m%d")
            + "-"
            + uid("h").split("-", 1)[1][:12].upper(),
            name=season.season_name,
            crop="Nông sản",
            growing_area_id=area.area_id,
            season_id=season_id,
            quantity_kg=body.quantity * (1000 if body.unit == "t" else 1),
            harvest_date=body.harvest_date,
            initial_quality=body.initial_quality,
            harvest_notes=body.notes,
            record_harvest=True,
        ),
        db,
        user,
        idempotency_key,
    )


class TaskBody(BaseModel):
    activity_type: str = Field(max_length=40)
    title: str = Field(min_length=3, max_length=255)
    planned_at: datetime
    notes: str | None = Field(default=None, max_length=2000)


@router.post("/seasons/{season_id}/tasks", status_code=201)
def create_task(
    season_id: str, body: TaskBody, db: DB, user: Farmer, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "FARM_TASK", idempotency_key)
    if cached:
        return cached
    season = own_season(db, user, season_id, lock=True)
    if season.status not in {"PLANNED", "ACTIVE"}:
        raise HTTPException(409, "Mùa vụ đã đóng.")
    if body.activity_type not in ACTIVITY_TYPES - {"HARVEST"}:
        raise HTTPException(
            422,
            "Loại công việc không hợp lệ. Lịch giao thu hoạch sử dụng lịch thu hoạch hiện có.",
        )
    if (
        body.planned_at.utcoffset() is None
        or body.planned_at.astimezone(VN).date() < season.start_date
        or (season.end_date and body.planned_at.astimezone(VN).date() > season.end_date)
    ):
        raise HTTPException(
            422, "Ngày giờ công việc phải có múi giờ và nằm trong mùa vụ."
        )
    task = FarmingTask(
        task_id=uid("task"),
        season_id=season_id,
        created_by_user_id=user.user_id,
        activity_type=body.activity_type,
        title=body.title,
        planned_at=body.planned_at.astimezone(timezone.utc),
        status="PLANNED",
        notes=body.notes,
        record_version=1,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(task)
    db.flush()
    result = {"task": task_json(task)}
    enqueue_registry(
        db, user, season.area_id, task.task_id, "FARM_TASK_PLANNED", result
    )
    audit(db, user, "FARM_TASK_PLANNED", "FARMING_TASK", task.task_id, task.title)
    save_idempotent(db, user, "FARM_TASK", idempotency_key, task.task_id, result)
    db.commit()
    return result


class CancelTaskBody(BaseModel):
    expected_version: int = Field(ge=1)


@router.post("/tasks/{task_id}/cancel")
def cancel_task(task_id: str, body: CancelTaskBody, db: DB, user: Farmer):
    task = db.query(FarmingTask).filter_by(task_id=task_id).with_for_update().first()
    if not task:
        raise HTTPException(404, "Không tìm thấy công việc.")
    season = own_season(db, user, task.season_id)
    assert_version(task, body.expected_version)
    if task.status != "PLANNED":
        raise HTTPException(409, "Chỉ hủy công việc đang lên lịch.")
    task.status, task.updated_at = "CANCELLED", utcnow()
    task.record_version += 1
    enqueue_registry(
        db, user, season.area_id, task.task_id, "FARM_TASK_CANCELLED", task_json(task)
    )
    audit(db, user, "FARM_TASK_CANCELLED", "FARMING_TASK", task.task_id, task.title)
    db.commit()
    return {"task": task_json(task)}


class AllocateBody(BaseModel):
    expected_version: int = Field(ge=1)
    target_org_id: str
    quantity_kg: Decimal = Field(gt=0, le=1000000, max_digits=10, decimal_places=3)
    note: str = Field(default="Bàn giao thu hoạch", min_length=3, max_length=1000)


@router.post("/lots/{lot_id}/handovers", status_code=201)
def allocate(
    lot_id: str, body: AllocateBody, db: DB, user: Farmer, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "FARM_ALLOCATE", idempotency_key)
    if cached:
        return cached
    parent = get_scoped_lot(db, user, lot_id)  # row lock + optimistic version
    assert_version(parent, body.expected_version)
    if parent.kind != "HARVEST" or parent.status != "CULTIVATING":
        raise HTTPException(409, "Chỉ phân bổ lô thu hoạch gốc còn tại nông hộ.")
    remaining = parent.harvest_quantity - allocated(db, parent)
    if body.quantity_kg > remaining:
        raise HTTPException(
            422, f"Bàn giao vượt khối lượng còn lại ({remaining:g} kg)."
        )
    target = (
        db.query(Organization)
        .filter_by(
            organization_id=body.target_org_id, org_type="PACKER", status="ACTIVE"
        )
        .first()
    )
    if not target:
        raise HTTPException(422, "Cơ sở tiếp nhận không hợp lệ.")
    logs = (
        db.query(CultivationLog)
        .join(LotCultivationLog)
        .filter(LotCultivationLog.lot_id == lot_id)
        .all()
    )
    if not logs:
        raise HTTPException(422, "Lô chưa có nhật ký nguồn gốc.")
    now = utcnow()
    child = HarvestLot(
        lot_id=uid("lot"),
        lot_code="BG-" + uid("bg").split("-", 1)[1][:16].upper(),
        area_id=parent.area_id,
        season_id=parent.season_id,
        created_by_user_id=user.user_id,
        uom_id=parent.uom_id,
        harvest_date=parent.harvest_date,
        harvest_quantity=body.quantity_kg,
        status="HANDOVER_PENDING",
        kind="TRANSFER",
        available_kg=0,
        record_version=1,
        custodian_org_id=user.organization_id,
        initial_quality=parent.initial_quality,
        created_at=now,
        updated_at=now,
    )
    db.add(child)
    db.flush()
    h = LotHandover(
        handover_id=uid("handover"),
        lot_id=child.lot_id,
        source_lot_id=lot_id,
        quantity_kg=body.quantity_kg,
        from_org_id=user.organization_id,
        to_org_id=target.organization_id,
        handed_by_user_id=user.user_id,
        handover_type="FARMER_TO_PACKER",
        status="PENDING",
        handed_over_at=now,
        note=body.note,
    )
    db.add(h)
    transform = LotTransformation(
        transformation_id=uid("transform"),
        performed_by_user_id=user.user_id,
        transformation_type="FARMER_ALLOCATION",
        performed_at=now,
        note=body.note,
    )
    db.add(transform)
    db.flush()
    # A request reserves stock, but is not yet a physical genealogy edge.
    # The receiver records the edge atomically on acceptance. Rejected requests
    # therefore never inflate the immutable material-flow graph.
    for row, direction in [(parent, "INPUT"), (child, "OUTPUT")]:
        db.add(
            LotTransformationDetail(
                detail_id=uid("td"),
                transformation_id=transform.transformation_id,
                lot_id=row.lot_id,
                uom_id=row.uom_id,
                lot_role=direction,
                quantity=body.quantity_kg,
            )
        )
    for log in logs:
        log.status = "LOCKED"
        db.add(LotCultivationLog(lot_id=child.lot_id, log_id=log.log_id, linked_at=now))
    evidence = {
        doc.file_id: doc.document_type
        for doc in db.query(LotDocument).filter_by(lot_id=parent.lot_id)
    }
    for attachment in (
        db.query(CultivationActivityAttachment)
        .join(CultivationActivity)
        .filter(CultivationActivity.log_id.in_([l.log_id for l in logs]))
    ):
        evidence[attachment.file_id] = "CULTIVATION_EVIDENCE"
    for file_id, document_type in evidence.items():
        db.add(
            LotDocument(
                document_id=uid("document"),
                lot_id=child.lot_id,
                file_id=file_id,
                uploaded_by_user_id=user.user_id,
                document_type=document_type,
                uploaded_at=now,
                is_public=False,
            )
        )
    parent.record_version += 1
    parent.updated_at = now
    add_history(
        db, child, user, "CULTIVATING", "HANDOVER_PENDING", body.note, h.handover_id
    )
    add_event(
        db,
        parent,
        user,
        "HARVEST_ALLOCATED",
        target.name,
        f"Phân bổ {body.quantity_kg:g} kg; {child.lot_code}",
    )
    add_event(db, child, user, "HANDOVER", target.name, body.note)
    audit(
        db,
        user,
        "FARMER_PARTIAL_HANDOVER",
        "HARVEST_LOT",
        lot_id,
        f"{h.handover_id}: {body.quantity_kg:g} kg",
    )
    result = {
        "lot": serialize_lot(db, child),
        "handoverId": h.handover_id,
        "sourceLotId": lot_id,
        "remainingKg": float(remaining - body.quantity_kg),
    }
    save_idempotent(db, user, "FARM_ALLOCATE", idempotency_key, child.lot_id, result)
    db.commit()
    return result


@router.post("/seasons/{season_id}/summary")
async def summary(season_id: str, db: DB, user: Farmer):
    from .ai import assist

    season = own_season(db, user, season_id)
    snapshot = season_json(db, season)
    findings = season_insights(db, season)
    # Only whitelisted numbers/statuses/IDs go to the configured model, never arbitrary notes/product names.
    projection = {
        k: snapshot[k]
        for k in [
            "id",
            "status",
            "actualAreaHa",
            "harvestedKg",
            "harvestCount",
            "expectedYieldKg",
            "startDate",
            "expectedHarvestDate",
        ]
    }
    context = {
        "season": projection,
        "ruleCodes": [f["code"] for f in findings],
        "references": [{"type": "CROP_SEASON", "id": season_id}],
    }
    activities = (
        db.query(CultivationActivity)
        .join(CultivationLog)
        .filter(CultivationLog.season_id == season_id)
        .all()
    )
    context["activityCounts"] = {
        kind: sum(a.activity_type == kind for a in activities)
        for kind in sorted(ACTIVITY_TYPES)
    }
    context["taskCounts"] = {
        state: db.query(FarmingTask)
        .filter_by(season_id=season_id, status=state)
        .count()
        for state in ["PLANNED", "DONE", "CANCELLED"]
    }
    result = await assist(
        db,
        "Tổng hợp tình trạng mùa vụ từ dữ liệu đã có. Phân biệt kế hoạch, thực tế và cảnh báo theo quy tắc. Không tự đưa lịch chăm sóc hoặc kết luận an toàn thuốc.",
        context,
        user.user_id,
    )
    audit(
        db,
        user,
        "SEASON_SUMMARY_REQUESTED",
        "CROP_SEASON",
        season_id,
        "Tổng hợp dữ liệu mùa vụ",
        new_value={"analysis": result, "snapshot": snapshot, "rules": findings},
    )
    db.commit()
    return {"analysis": result, "rules": findings, "snapshot": snapshot}


def own_activity(db, user, activity_id):
    row = (
        db.query(CultivationActivity, CultivationLog)
        .join(CultivationLog)
        .join(PlantingArea)
        .filter(
            CultivationActivity.activity_id == activity_id,
            PlantingArea.organization_id == user.organization_id,
        )
        .first()
    )
    if not row:
        raise HTTPException(404, "Không tìm thấy hoạt động.")
    return row


@router.post("/activities/{activity_id}/files", status_code=201)
async def activity_upload(
    activity_id: str, db: DB, user: Farmer, file: UploadFile = File(...)
):
    from .api_files import validate_file, store_file
    from .settings import settings

    activity, log = own_activity(db, user, activity_id)
    if log.status == "LOCKED":
        raise HTTPException(
            409, "Nhật ký đã khóa sau bàn giao; dùng yêu cầu bổ sung chứng từ theo lô."
        )
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if not data or len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "Ảnh rỗng hoặc vượt giới hạn dung lượng.")
    mime = validate_file(data, file.content_type)
    if not mime.startswith("image/"):
        raise HTTPException(422, "Minh chứng hoạt động cần là ảnh JPEG/PNG/WebP.")
    file_id = uid("file")
    location = await store_file(file_id, data, mime)
    row = FileAsset(
        file_id=file_id,
        uploaded_by_user_id=user.user_id,
        organization_id=user.organization_id,
        file_name=Path((file.filename or "evidence").replace("\\", "/")).name[:200],
        storage_url=location,
        mime_type=mime,
        file_size=len(data),
        checksum=hashlib.sha256(data).hexdigest(),
        uploaded_at=utcnow(),
    )
    db.add(row)
    db.flush()
    db.add(
        CultivationActivityAttachment(
            activity_id=activity_id,
            file_id=file_id,
            caption="Minh chứng canh tác",
            attached_at=utcnow(),
        )
    )
    enqueue_registry(
        db,
        user,
        log.area_id,
        file_id,
        "CULTIVATION_EVIDENCE_ATTACHED",
        {"activityId": activity_id, "checksum": row.checksum},
    )
    audit(
        db,
        user,
        "CULTIVATION_EVIDENCE_ATTACHED",
        "CULTIVATION_ACTIVITY",
        activity_id,
        file_id,
    )
    db.commit()
    return {"id": file_id}


@router.get("/activities/{activity_id}/files/{file_id}")
async def activity_file(activity_id: str, file_id: str, db: DB, user: Farmer):
    from .api_files import serve_file

    own_activity(db, user, activity_id)
    if not db.get(CultivationActivityAttachment, (activity_id, file_id)):
        raise HTTPException(404, "Không tìm thấy ảnh minh chứng.")
    return await serve_file(db.get(FileAsset, file_id))
