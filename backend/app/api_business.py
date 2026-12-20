from __future__ import annotations

from datetime import date
from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel as PydanticBaseModel, Field, ConfigDict
from sqlalchemy import func
from sqlalchemy.orm import Session

from .api_common import (
    add_event,
    add_history,
    assert_version,
    audit,
    current_user,
    get_scoped_lot,
    idempotent_result,
    org_for,
    receipt_for,
    require_roles,
    role_code,
    save_idempotent,
    scoped_areas,
    serialize_area,
    serialize_lot,
    uid,
)
from .database import get_db, utcnow
from .geometry import validate_polygon_geojson, validate_province
from .workflow import transition, stock, choose_qa
from .canonical import data_hash
from .blockchain import enqueue_registry
from .models import (
    BlockchainEvidence,
    AgriculturalInput,
    CultivationActivityInput,
    ContractDeployment,
    SmartContract,
    SmartContractVersion,
    CropSeason,
    CultivationActivity,
    CultivationLog,
    GS1Config,
    GS1Product,
    HarvestLot,
    LotCultivationLog,
    LotHandover,
    LotLossRecord,
    LotProcessingStep,
    LotReceipt,
    Organization,
    PlantingArea,
    QACheckResult,
    QAChecklistItem,
    QARejection,
    QAReview,
    QRCode,
    StorageConditionRecord,
    TraceDossier,
    TraceDossierVersion,
    UnitOfMeasure,
    UserAccount,
    FarmingTask,
    BatchEdge,
    LotTransformationDetail,
)
from .settings import settings
from .crops import resolve_crop
from .farming import (
    today,
    VN,
    validate_season,
    validate_activity,
    season_json,
    allocated,
    season_area,
)


router = APIRouter()


class BaseModel(PydanticBaseModel):
    model_config = ConfigDict(allow_inf_nan=False, str_strip_whitespace=True)


class CreateAreaBody(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    crop_type_id: str | None = None
    crop_name: str | None = Field(default=None, min_length=2, max_length=255)
    boundary_geojson: dict
    province_code: str | None = Field(default=None, pattern=r"^\d{2}$")
    commune: str | None = Field(default=None, max_length=255)


class UpdateAreaBody(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    crop_type_id: str | None = None
    crop_name: str | None = Field(default=None, min_length=2, max_length=255)
    boundary_geojson: dict
    province_code: str | None = Field(default=None, pattern=r"^\d{2}$")
    commune: str | None = Field(default=None, max_length=255)
    expected_version: int | None = Field(default=None, ge=1)


class CreateSeasonBody(BaseModel):
    area_id: str
    name: str = Field(min_length=3, max_length=255)
    start_date: date
    end_date: date | None = None
    variety: str | None = Field(default=None, max_length=255)
    actual_area_ha: Decimal | None = Field(
        default=None, gt=0, max_digits=16, decimal_places=6
    )
    expected_harvest_date: date | None = None
    expected_yield_kg: Decimal | None = Field(
        default=None, gt=0, le=10000000, decimal_places=3
    )
    status: Literal["PLANNED", "ACTIVE"] = "ACTIVE"


class ActivityDetails(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )
    amount: float | None = Field(default=None, gt=0, le=10000000)
    unit: str | None = Field(default=None, min_length=1, max_length=40)
    method: str | None = Field(default=None, min_length=2, max_length=255)
    area_ha: float | None = Field(default=None, gt=0, le=1000000)
    product: str | None = Field(default=None, min_length=2, max_length=255)
    active_ingredient: str | None = Field(default=None, max_length=255)
    withdrawal_days: int | None = Field(default=None, ge=0, le=730)
    withdrawal_source: str | None = Field(default=None, min_length=3, max_length=1000)
    pest: str | None = Field(default=None, min_length=2, max_length=255)
    severity: Literal["NONE", "LOW", "MEDIUM", "HIGH"] | None = None
    action: str | None = Field(default=None, min_length=2, max_length=1000)


class CreateLogBody(BaseModel):
    area_id: str
    season_id: str
    log_date: date
    activity_type: str = Field(min_length=2, max_length=255)
    activity_detail: str = Field(min_length=3, max_length=2000)
    quantity: Decimal | None = Field(
        default=None, ge=0, max_digits=16, decimal_places=3
    )
    uom_id: str | None = None
    performer_name: str | None = Field(default=None, max_length=255)
    input_id: str | None = None
    occurred_at: datetime | None = None
    activity_data: ActivityDetails | None = None
    task_id: str | None = None


class CreateLotBody(BaseModel):
    code: str = Field(min_length=4, max_length=40, pattern=r"^[A-Za-z0-9-]+$")
    name: str = Field(min_length=3, max_length=160)
    crop: str = Field(min_length=2, max_length=80)
    growing_area_id: str
    quantity_kg: Decimal = Field(gt=0, le=1_000_000, max_digits=10, decimal_places=3)
    harvest_date: date
    season_id: str | None = None
    initial_quality: str | None = Field(default=None, max_length=255)
    harvest_notes: str | None = Field(default=None, max_length=2000)
    record_harvest: bool = False
    complete_season: bool = False


class VersionBody(BaseModel):
    expected_version: int = Field(ge=1)


class HandoverBody(VersionBody):
    target_org_id: str | None = None


class ReceiveBody(VersionBody):
    received_kg: Decimal = Field(gt=0, le=1_000_000, max_digits=10, decimal_places=3)
    difference_disposition: Literal["LOSS", "RETURN", "UNEXPLAINED"] = "UNEXPLAINED"
    reason: str | None = Field(default=None, min_length=5, max_length=1000)
    location: str | None = Field(default=None, min_length=1, max_length=255)
    received_at: datetime | None = None


class PackageBody(VersionBody):
    packaged_kg: Decimal = Field(gt=0, le=1_000_000, max_digits=10, decimal_places=3)
    handler_name: str = Field(min_length=2, max_length=120)
    steps: str = Field(min_length=3, max_length=500)
    qa_org_id: str | None = None
    temperature_c: float | None = Field(
        default=None, ge=-80, le=80, allow_inf_nan=False
    )
    humidity_pct: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)


class QAReviewBody(VersionBody):
    decision: Literal["APPROVED", "REJECTED"]
    reason: str = Field(min_length=5, max_length=1000)
    checklist_results: dict[str, Literal["PASS", "FAIL", "NOT_APPLICABLE"]] | None = (
        None
    )


@router.post("/api/farmer/areas", status_code=201)
def create_area(
    body: CreateAreaBody,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(require_roles("FARMER"))],
):
    crop_type_id = resolve_crop(db, body.crop_type_id, body.crop_name)
    boundary, square_meters = validate_polygon_geojson(body.boundary_geojson)
    province = validate_province(db, boundary, body.province_code)
    uom = db.query(UnitOfMeasure).filter_by(uom_code="ha").first()
    area = PlantingArea(
        area_id=uid("area"),
        organization_id=user.organization_id,
        crop_type_id=crop_type_id,
        area_uom_id=uom.uom_id if uom else None,
        area_name=body.name.strip(),
        area_size=square_meters / 10_000,
        boundary_geojson=boundary,
        status="ACTIVE",
        created_at=utcnow(),
        province_code=province,
        commune=body.commune,
        record_version=1,
    )
    db.add(area)
    db.flush()
    enqueue_registry(
        db,
        user,
        area.area_id,
        area.area_id,
        "AREA_REGISTERED",
        {
            "cropTypeId": area.crop_type_id,
            "boundary": boundary,
            "areaM2": square_meters,
            "provinceCode": province,
        },
    )
    audit(db, user, "AREA_CREATED", "PLANTING_AREA", area.area_id, body.name)
    db.commit()
    return {"area": serialize_area(db, area, user)}


@router.get("/api/planting-areas")
def list_planting_areas(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(current_user)],
):
    return {
        "items": [
            serialize_area(db, area, user) for area in scoped_areas(db, user).all()
        ]
    }


@router.patch("/api/farmer/areas/{area_id}")
def update_area(
    area_id: str,
    body: UpdateAreaBody,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(require_roles("FARMER", "ADMIN"))],
):
    area = db.query(PlantingArea).filter_by(area_id=area_id).with_for_update().first()
    if not area:
        raise HTTPException(404, "Không tìm thấy vùng trồng.")
    if role_code(db, user) == "FARMER" and area.organization_id != user.organization_id:
        raise HTTPException(403, "Bạn không có quyền chỉnh sửa vùng trồng này.")
    crop_type_id = resolve_crop(db, body.crop_type_id, body.crop_name)
    boundary, square_meters = validate_polygon_geojson(body.boundary_geojson)
    if (
        body.expected_version is not None
        and body.expected_version != area.record_version
    ):
        raise HTTPException(409, "Vùng trồng đã được cập nhật. Vui lòng tải lại.")
    # Historical origins must remain stable; amendments need a new area/version.
    if (
        db.query(HarvestLot).filter_by(area_id=area_id).first()
        and boundary != area.boundary_geojson
    ) or (
        db.query(CropSeason).filter_by(area_id=area_id).first()
        and crop_type_id != area.crop_type_id
    ):
        raise HTTPException(
            409,
            "Vùng trồng đã có lô thu hoạch; hãy tạo vùng mới để bảo toàn lịch sử nguồn gốc.",
        )
    area.province_code = validate_province(
        db, boundary, body.province_code or area.province_code
    )
    area.commune = body.commune if body.commune is not None else area.commune
    area.record_version += 1
    area.area_name = body.name.strip()
    area.crop_type_id = crop_type_id
    area.boundary_geojson = boundary
    area.area_size = square_meters / 10_000
    enqueue_registry(
        db,
        user,
        area.area_id,
        area.area_id,
        "AREA_AMENDED",
        {
            "version": area.record_version,
            "cropTypeId": area.crop_type_id,
            "boundary": boundary,
            "areaM2": square_meters,
        },
    )
    audit(db, user, "AREA_UPDATED", "PLANTING_AREA", area.area_id, area.area_name)
    db.commit()
    return {"area": serialize_area(db, area, user)}


@router.get("/api/geo/search")
async def search_geography(
    q: Annotated[str, Query(min_length=3, max_length=160)],
    _: Annotated[UserAccount, Depends(current_user)],
):
    try:
        async with httpx.AsyncClient(
            timeout=8,
            headers={"User-Agent": "FarmChain-local/1.0 (local-development)"},
        ) as client:
            response = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": q, "format": "jsonv2", "limit": 5, "countrycodes": "vn"},
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            502, "Dịch vụ tìm kiếm địa lý tạm thời không khả dụng."
        ) from exc
    return {
        "items": [
            {
                "id": str(item.get("place_id", "")),
                "name": item.get("display_name", ""),
                "longitude": float(item["lon"]),
                "latitude": float(item["lat"]),
                "boundingBox": [float(value) for value in item.get("boundingbox", [])],
            }
            for item in response.json()
            if item.get("lon") and item.get("lat")
        ]
    }


@router.post("/api/farmer/seasons", status_code=201)
def create_season(
    body: CreateSeasonBody,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(require_roles("FARMER"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    cached = idempotent_result(db, user, "SEASON_CREATE", idempotency_key)
    if cached:
        return cached
    area = db.get(PlantingArea, body.area_id)
    if not area or area.organization_id != user.organization_id:
        raise HTTPException(404, "Không tìm thấy vùng trồng trong phạm vi của bạn.")
    validate_season(body, area)
    season = CropSeason(
        season_id=uid("season"),
        area_id=area.area_id,
        season_name=body.name.strip(),
        start_date=body.start_date,
        end_date=body.end_date,
        status=body.status,
        variety=body.variety,
        actual_area_ha=body.actual_area_ha or season_area(area.area_size),
        expected_harvest_date=body.expected_harvest_date,
        expected_yield_kg=body.expected_yield_kg,
        record_version=1,
    )
    db.add(season)
    db.flush()
    enqueue_registry(
        db,
        user,
        area.area_id,
        season.season_id,
        "SEASON_CREATED",
        season_json(db, season),
    )
    audit(db, user, "SEASON_CREATED", "CROP_SEASON", season.season_id, body.name)
    result = {"id": season.season_id, "season": season_json(db, season)}
    save_idempotent(
        db, user, "SEASON_CREATE", idempotency_key, season.season_id, result
    )
    db.commit()
    return result


@router.post("/api/farmer/cultivation-logs", status_code=201)
def create_cultivation_log(
    body: CreateLogBody,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(require_roles("FARMER"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    cached = idempotent_result(db, user, "CULTIVATION_CREATE", idempotency_key)
    if cached:
        return cached
    area = db.get(PlantingArea, body.area_id)
    season = db.get(CropSeason, body.season_id)
    if (
        not area
        or area.organization_id != user.organization_id
        or not season
        or season.area_id != area.area_id
    ):
        raise HTTPException(404, "Vùng trồng hoặc mùa vụ không hợp lệ.")
    validate_activity(body, season)
    task = None
    if body.task_id:
        task = (
            db.query(FarmingTask)
            .filter_by(task_id=body.task_id, season_id=season.season_id)
            .with_for_update()
            .first()
        )
        if (
            not task
            or task.status != "PLANNED"
            or task.activity_type != body.activity_type
        ):
            raise HTTPException(
                409,
                "Công việc không thuộc mùa vụ, đã hoàn tất hoặc không khớp loại hoạt động.",
            )
    if body.uom_id and not db.get(UnitOfMeasure, body.uom_id):
        raise HTTPException(422, "Đơn vị đo không tồn tại.")
    material = db.get(AgriculturalInput, body.input_id) if body.input_id else None
    if body.input_id and (
        not material
        or material.status != "ACTIVE"
        or body.quantity is None
        or body.quantity <= 0
        or not body.uom_id
    ):
        raise HTTPException(
            422, "Vật tư phải đang hoạt động, có số lượng dương và đơn vị đo."
        )
    if (
        body.log_date < season.start_date
        or (season.end_date and body.log_date > season.end_date)
        or body.log_date > today()
    ):
        raise HTTPException(422, "Ngày nhật ký phải thuộc mùa vụ và không ở tương lai.")
    now = utcnow()
    log = CultivationLog(
        log_id=uid("log"),
        area_id=area.area_id,
        season_id=season.season_id,
        created_by_user_id=user.user_id,
        copied_from_log_id=None,
        log_date=body.log_date,
        status="DRAFT",
        created_at=now,
        updated_at=now,
    )
    db.add(log)
    db.flush()
    activity = CultivationActivity(
        activity_id=uid("activity"),
        log_id=log.log_id,
        uom_id=body.uom_id,
        performed_by_user_id=user.user_id,
        activity_type=body.activity_type.strip(),
        activity_detail=body.activity_detail.strip(),
        quantity=body.quantity,
        performer_name=body.performer_name or user.full_name,
        activity_at=datetime.combine(
            body.log_date, datetime.min.time(), tzinfo=VN
        ).astimezone(timezone.utc)
        if not body.occurred_at
        else body.occurred_at.astimezone(timezone.utc),
        activity_data_json=body.activity_data.model_dump(mode="json", exclude_none=True)
        if body.activity_data
        else None,
    )
    db.add(activity)
    db.flush()
    if task:
        task.status, task.completed_log_id = "DONE", log.log_id
        task.record_version += 1
        task.updated_at = now
    if material:
        db.add(
            CultivationActivityInput(
                activity_input_id=uid("input-use"),
                activity_id=activity.activity_id,
                input_id=material.input_id,
                uom_id=body.uom_id,
                quantity=body.quantity,
            )
        )
    enqueue_registry(
        db,
        user,
        area.area_id,
        log.log_id,
        "CULTIVATION_RECORDED",
        {
            "seasonId": season.season_id,
            "logDate": log.log_date,
            "activityType": activity.activity_type,
            "detail": activity.activity_detail,
            "quantity": activity.quantity,
            "activityData": activity.activity_data_json,
            "occurredAt": activity.activity_at,
            "taskId": body.task_id,
        },
    )
    audit(
        db,
        user,
        "CULTIVATION_LOG_CREATED",
        "CULTIVATION_LOG",
        log.log_id,
        body.activity_type,
    )
    result = {"id": log.log_id, "activityId": activity.activity_id}
    save_idempotent(db, user, "CULTIVATION_CREATE", idempotency_key, log.log_id, result)
    db.commit()
    return result


@router.post("/api/lots", status_code=201)
def create_lot(
    body: CreateLotBody,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(require_roles("FARMER"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    cached = idempotent_result(db, user, "LOT_CREATE", idempotency_key)
    if cached:
        return cached
    area = db.get(PlantingArea, body.growing_area_id)
    if not area or area.organization_id != user.organization_id:
        raise HTTPException(403, "Vùng trồng không thuộc phạm vi tài khoản.")
    if (
        db.query(HarvestLot)
        .filter(func.upper(HarvestLot.lot_code) == body.code.upper())
        .first()
    ):
        raise HTTPException(409, "Mã lô đã tồn tại.")
    season = (
        db.query(CropSeason)
        .filter_by(area_id=area.area_id, status="ACTIVE")
        .order_by(CropSeason.start_date.desc())
        .with_for_update()
        .first()
    )
    if body.season_id:
        season = (
            db.query(CropSeason)
            .filter_by(season_id=body.season_id, area_id=area.area_id, status="ACTIVE")
            .with_for_update()
            .first()
        )
    if not season:
        raise HTTPException(422, "Vùng trồng chưa có mùa vụ đang hoạt động.")
    if (
        body.harvest_date < season.start_date
        or (season.end_date and body.harvest_date > season.end_date)
        or body.harvest_date > today()
    ):
        raise HTTPException(
            422, "Ngày thu hoạch phải thuộc mùa vụ và không ở tương lai."
        )
    uom = db.query(UnitOfMeasure).filter_by(uom_code="kg").first()
    if body.complete_season and (
        db.query(CultivationLog).filter(CultivationLog.season_id==season.season_id,CultivationLog.log_date>body.harvest_date).first()
        or db.query(HarvestLot).filter(HarvestLot.season_id==season.season_id,HarvestLot.harvest_date>body.harvest_date).first()
    ):
        raise HTTPException(422,"Ngày thu hoạch cuối phải từ ngày nhật ký và thu hoạch gần nhất.")
    now = utcnow()
    lot = HarvestLot(
        lot_id=uid("lot"),
        lot_code=body.code.upper(),
        area_id=area.area_id,
        season_id=season.season_id,
        created_by_user_id=user.user_id,
        uom_id=uom.uom_id if uom else None,
        harvest_date=body.harvest_date,
        harvest_quantity=body.quantity_kg,
        status="CULTIVATING",
        created_at=now,
        record_version=1,
        updated_at=now,
        custodian_org_id=user.organization_id,
        available_kg=0,
        kind="HARVEST",
        initial_quality=body.initial_quality,
        harvest_notes=body.harvest_notes,
    )
    db.add(lot)
    db.flush()
    logs = (
        db.query(CultivationLog)
        .filter_by(area_id=area.area_id, season_id=season.season_id)
        .filter(CultivationLog.log_date <= body.harvest_date)
        .all()
    )
    if not logs:
        raise HTTPException(
            422,
            "Cần ít nhất một nhật ký canh tác hợp lệ trong mùa vụ trước khi tạo lô thu hoạch.",
        )
    if body.record_harvest:
        log = CultivationLog(
            log_id=uid("log"),
            area_id=area.area_id,
            season_id=season.season_id,
            created_by_user_id=user.user_id,
            log_date=body.harvest_date,
            status="DRAFT",
            created_at=now,
            updated_at=now,
        )
        db.add(log)
        db.flush()
        db.add(
            CultivationActivity(
                activity_id=uid("activity"),
                log_id=log.log_id,
                performed_by_user_id=user.user_id,
                activity_type="HARVEST",
                activity_detail=body.harvest_notes
                or "Ghi nhận thu hoạch " + lot.lot_code,
                quantity=body.quantity_kg,
                uom_id=lot.uom_id,
                performer_name=user.full_name,
                activity_at=datetime.combine(
                    body.harvest_date, datetime.min.time(), tzinfo=VN
                ).astimezone(timezone.utc),
                activity_data_json={
                    "lotId": lot.lot_id,
                    "quality": body.initial_quality,
                    "amount": float(body.quantity_kg),
                    "unit": "kg",
                },
            )
        )
        logs.append(log)
        enqueue_registry(
            db,
            user,
            area.area_id,
            log.log_id,
            "CULTIVATION_RECORDED",
            {"seasonId": season.season_id, "type": "HARVEST", "lotId": lot.lot_id},
        )
    for log in logs:
        db.add(LotCultivationLog(lot_id=lot.lot_id, log_id=log.log_id, linked_at=now))
    add_event(
        db,
        lot,
        user,
        "HARVESTED",
        area.area_name,
        f"Thu hoạch {body.quantity_kg:g} kg; {body.name}",
    )
    audit(db, user, "LOT_CREATED", "HARVEST_LOT", lot.lot_id, body.name)
    if body.complete_season:
        before=season_json(db,season)
        season.status="COMPLETED"
        season.end_date=body.harvest_date
        season.record_version+=1
        for task in db.query(FarmingTask).filter_by(season_id=season.season_id,status="PLANNED"):
            task.status="CANCELLED";task.updated_at=now;task.record_version+=1
        enqueue_registry(db,user,area.area_id,season.season_id,"SEASON_COMPLETED",season_json(db,season))
        audit(db,user,"SEASON_COMPLETED","CROP_SEASON",season.season_id,"Hoàn tất sau đợt thu hoạch cuối",old_value=before,new_value=season_json(db,season))
    result = {"lot": serialize_lot(db, lot)}
    save_idempotent(db, user, "LOT_CREATE", idempotency_key, lot.lot_id, result)
    db.commit()
    return result


@router.post("/api/lots/{lot_id}/handover")
def handover_lot(
    lot_id: str,
    body: HandoverBody,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(require_roles("FARMER"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    cached = idempotent_result(db, user, "LOT_HANDOVER", idempotency_key)
    if cached:
        return cached
    lot = get_scoped_lot(db, user, lot_id)
    assert_version(lot, body.expected_version)
    if lot.status != "CULTIVATING":
        raise HTTPException(409, "Chỉ lô đang canh tác mới được bàn giao.")
    if lot.kind != "HARVEST" or allocated(db, lot) > 0:
        raise HTTPException(
            409, "Lô đã phân bổ bàn giao; hãy sử dụng luồng bàn giao từng phần."
        )
    targets = db.query(Organization).filter_by(org_type="PACKER", status="ACTIVE")
    if body.target_org_id:
        targets = targets.filter_by(organization_id=body.target_org_id)
    options = targets.all()
    if len(options) != 1:
        raise HTTPException(422, "Cần chỉ định cơ sở tiếp nhận cụ thể.")
    target = options[0]
    for log in (
        db.query(CultivationLog)
        .join(LotCultivationLog, LotCultivationLog.log_id == CultivationLog.log_id)
        .filter(LotCultivationLog.lot_id == lot_id)
    ):
        log.status = "LOCKED"
    now = utcnow()
    record = LotHandover(
        handover_id=uid("handover"),
        lot_id=lot.lot_id,
        from_org_id=user.organization_id,
        to_org_id=target.organization_id,
        handed_by_user_id=user.user_id,
        handover_type="FARMER_TO_PACKER",
        status="PENDING",
        handed_over_at=now,
        note="Bàn giao trực tuyến qua FarmChain",
    )
    db.add(record)
    db.flush()
    old = lot.status
    transition(lot, "HANDOVER_PENDING")
    add_history(
        db,
        lot,
        user,
        old,
        lot.status,
        "Nông hộ gửi yêu cầu bàn giao",
        record.handover_id,
    )
    add_event(
        db,
        lot,
        user,
        "HANDOVER",
        target.name,
        "Đã gửi yêu cầu bàn giao cho cơ sở đóng gói",
    )
    audit(db, user, "LOT_HANDOVER", "HARVEST_LOT", lot.lot_id, target.name)
    result = {"lot": serialize_lot(db, lot)}
    save_idempotent(db, user, "LOT_HANDOVER", idempotency_key, lot.lot_id, result)
    db.commit()
    return result


@router.post("/api/lots/{lot_id}/receive")
def receive_lot(
    lot_id: str,
    body: ReceiveBody,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(require_roles("PACKER"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    cached = idempotent_result(db, user, "LOT_RECEIVE", idempotency_key)
    if cached:
        return cached
    lot = get_scoped_lot(db, user, lot_id)
    assert_version(lot, body.expected_version)
    handover = (
        db.query(LotHandover)
        .filter_by(lot_id=lot.lot_id, to_org_id=user.organization_id, status="PENDING")
        .order_by(LotHandover.handed_over_at.desc())
        .first()
    )
    if lot.status != "HANDOVER_PENDING" or not handover:
        raise HTTPException(409, "Lô không có yêu cầu bàn giao đang chờ tiếp nhận.")
    from .packer import assert_not_blocked

    assert_not_blocked(db, lot)
    if Decimal(str(body.received_kg)) > lot.harvest_quantity:
        raise HTTPException(
            422, "Khối lượng thực nhận không được vượt khối lượng thu hoạch."
        )
    now = utcnow()
    received_at = body.received_at or now
    if (
        received_at.utcoffset() is None
        or received_at > now
        or received_at.astimezone(VN).date() < lot.harvest_date
    ):
        raise HTTPException(
            422,
            "Ngày giờ tiếp nhận phải có múi giờ, từ ngày thu hoạch và không ở tương lai.",
        )
    # Existing MySQL receipt columns have second precision. Truncate explicitly so
    # MySQL never rounds a freshly received lot into the next (future) second.
    received_at=received_at.replace(microsecond=0)
    difference = lot.harvest_quantity - body.received_kg
    if difference and body.difference_disposition != "UNEXPLAINED" and not body.reason:
        raise HTTPException(
            422, "Cần lý do đối chiếu hao hụt hoặc phần không tiếp nhận."
        )
    if (
        difference
        and body.difference_disposition == "RETURN"
        and not handover.source_lot_id
    ):
        raise HTTPException(
            409,
            "Bàn giao cũ nguyên lô không hỗ trợ trả một phần; cần yêu cầu phân bổ từ Farmer.",
        )
    returned = difference if body.difference_disposition == "RETURN" else Decimal(0)
    uom = db.query(UnitOfMeasure).filter_by(uom_code="kg").first()
    receipt = LotReceipt(
        receipt_id=uid("receipt"),
        handover_id=handover.handover_id,
        received_by_user_id=user.user_id,
        uom_id=uom.uom_id if uom else None,
        actual_quantity=body.received_kg,
        received_at=received_at.astimezone(timezone.utc),
        note=body.reason or "Đã đối chiếu mã lô và xác nhận thực nhận",
        expected_quantity=lot.harvest_quantity,
        loss_quantity=difference - returned,
        returned_quantity=returned,
        difference_disposition=body.difference_disposition if difference else "NONE",
    )
    db.add(receipt)
    handover.status = "ACCEPTED"
    handover.returned_kg = returned
    handover.response_note = body.reason
    if handover.source_lot_id:
        allocation = (
            db.query(LotTransformationDetail)
            .filter_by(lot_id=lot.lot_id, lot_role="OUTPUT")
            .first()
        )
        if not allocation:
            raise HTTPException(409, "Yêu cầu bàn giao thiếu hồ sơ phân bổ nguồn gốc.")
        db.add(
            BatchEdge(
                edge_id=uid("edge"),
                transformation_id=allocation.transformation_id,
                parent_id=handover.source_lot_id,
                child_id=lot.lot_id,
                quantity_kg=handover.quantity_kg - returned,
            )
        )
    old = lot.status
    transition(lot, "RECEIVED")
    lot.available_kg = Decimal(str(body.received_kg))
    lot.custodian_org_id = user.organization_id
    lot.storage_location = body.location
    add_history(
        db,
        lot,
        user,
        old,
        lot.status,
        f"Tiếp nhận thực tế {body.received_kg:g} kg",
        handover.handover_id,
    )
    add_event(
        db,
        lot,
        user,
        "RECEIVED",
        org_for(db, user).name,
        f"Tiếp nhận thực tế {body.received_kg:g} kg",
        facts={
            "receiptId": receipt.receipt_id,
            "expectedKg": str(lot.harvest_quantity),
            "receivedKg": str(body.received_kg),
            "lossKg": str(difference - returned),
            "returnedKg": str(returned),
            "disposition": receipt.difference_disposition,
            "receivedAt": received_at.isoformat(),
            "location": body.location,
        },
    )
    audit(
        db, user, "LOT_RECEIVED", "HARVEST_LOT", lot.lot_id, f"{body.received_kg:g} kg"
    )
    from .facility import ensure_input_inspection
    ensure_input_inspection(db, lot, user)
    db.flush()
    result = {"lot": serialize_lot(db, lot)}
    save_idempotent(db, user, "LOT_RECEIVE", idempotency_key, lot.lot_id, result)
    db.commit()
    return result


@router.post("/api/lots/{lot_id}/package")
def package_lot(
    lot_id: str,
    body: PackageBody,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(require_roles("PACKER"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    cached = idempotent_result(db, user, "LOT_PACKAGE", idempotency_key)
    if cached:
        return cached
    lot = get_scoped_lot(db, user, lot_id)
    assert_version(lot, body.expected_version)
    receipt = receipt_for(db, lot.lot_id)
    if lot.status != "RECEIVED" or (not receipt and lot.kind != "DERIVED"):
        raise HTTPException(409, "Lô phải được tiếp nhận trước khi đóng gói.")
    from .facility import assert_input_approved
    assert_input_approved(db, lot)
    from .packer import assert_not_blocked

    assert_not_blocked(db, lot)
    if Decimal(str(body.packaged_kg)) > stock(db, lot):
        raise HTTPException(
            422, "Khối lượng đóng gói không được vượt khối lượng thực nhận."
        )
    now = utcnow()
    step = LotProcessingStep(
        step_id=uid("step"),
        lot_id=lot.lot_id,
        recorded_by_user_id=user.user_id,
        step_type="PACKAGING",
        started_at=now,
        completed_at=now,
        details=f"{body.steps}; phụ trách: {body.handler_name}",
        status="COMPLETED",
    )
    db.add(step)
    db.flush()
    input_quantity = stock(db, lot)
    packaged_quantity = Decimal(str(body.packaged_kg))
    loss_quantity = input_quantity - packaged_quantity
    uom = db.query(UnitOfMeasure).filter_by(uom_code="kg").first()
    db.add(
        LotLossRecord(
            loss_id=uid("loss"),
            lot_id=lot.lot_id,
            step_id=step.step_id,
            uom_id=uom.uom_id if uom else None,
            recorded_by_user_id=user.user_id,
            input_quantity=input_quantity,
            output_quantity=packaged_quantity,
            loss_quantity=loss_quantity,
            loss_rate=(loss_quantity / input_quantity * 100),
            recorded_at=now,
        )
    )
    if body.temperature_c is not None and body.humidity_pct is not None:
        db.add(
            StorageConditionRecord(
                storage_record_id=uid("storage"),
                lot_id=lot.lot_id,
                step_id=step.step_id,
                recorded_by_user_id=user.user_id,
                temperature_c=body.temperature_c,
                humidity_pct=body.humidity_pct,
                measured_at=now,
            )
        )
    dossier = db.query(TraceDossier).filter_by(lot_id=lot.lot_id).first()
    if not dossier:
        dossier = TraceDossier(dossier_id=uid("dossier"),lot_id=lot.lot_id,
            created_by_user_id=user.user_id,status="PENDING_REVIEW",created_at=now)
        db.add(dossier);db.flush()
    dossier.status = "PENDING_REVIEW"
    previous_version = db.query(TraceDossierVersion).filter_by(dossier_id=dossier.dossier_id).order_by(TraceDossierVersion.version_no.desc()).first()
    db.add(
        TraceDossierVersion(
            dossier_version_id=uid("dossier-version"),
            dossier_id=dossier.dossier_id,
            draft_id=None,
            edited_by_user_id=user.user_id,
            version_no=previous_version.version_no+1 if previous_version else 1,
            content_json={
                "lotId": lot.lot_id,
                "packagedKg": float(body.packaged_kg),
                "steps": body.steps,
            },
            change_reason="Cơ sở đóng gói gửi hồ sơ QA",
            created_at=now,
        )
    )
    old = lot.status
    transition(lot, "QA_PENDING")
    lot.qa_org_id = choose_qa(db, body.qa_org_id or lot.qa_org_id)
    lot.available_kg = Decimal(str(body.packaged_kg))
    add_history(db, lot, user, old, lot.status, "Hoàn tất đóng gói và gửi QA")
    add_event(
        db,
        lot,
        user,
        "PACKAGED",
        org_for(db, user).name,
        f"Hoàn tất đóng gói {body.packaged_kg:g} kg",
    )
    audit(db, user, "PACKAGING_COMPLETED", "HARVEST_LOT", lot.lot_id, body.steps)
    db.flush()
    result = {"lot": serialize_lot(db, lot), "dossierId": dossier.dossier_id}
    save_idempotent(db, user, "LOT_PACKAGE", idempotency_key, lot.lot_id, result)
    db.commit()
    return result


def issue_local_qr(
    db: Session,
    lot: HarvestLot,
    review: QAReview,
) -> QRCode:
    area = db.get(PlantingArea, lot.area_id)
    product = (
        db.query(GS1Product)
        .filter_by(crop_type_id=area.crop_type_id, status="ACTIVE")
        .first()
        if area
        else None
    )
    if not area:
        raise HTTPException(422, "Lô thiếu vùng trồng nguồn gốc. Cần kiểm tra hồ sơ trước khi phát hành QR.")
    if not product and db.query(GS1Product).filter_by(crop_type_id=area.crop_type_id).first():
        raise HTTPException(409,"Danh mục sản phẩm đã ngừng phát hành QR.")
    from .qr_config import ensure_qr_config
    config, public_base = ensure_qr_config(db, db.get(UserAccount, review.reviewed_by_user_id))
    deployment_id = "deployment-unconfigured"
    if not db.get(SmartContract, "contract-evidence"):
        db.add(
            SmartContract(
                contract_id="contract-evidence",
                contract_name="FarmChainEvidence",
                description="Hash commitment registry",
                status="NOT_DEPLOYED",
            )
        )
        db.flush()
        db.add(
            SmartContractVersion(
                contract_version_id="contract-evidence-v1",
                contract_id="contract-evidence",
                version_no=1,
                abi_json={},
                bytecode_hash="not-deployed",
                created_at=utcnow(),
            )
        )
        db.flush()
    if not db.get(ContractDeployment, deployment_id):
        db.add(
            ContractDeployment(
                deployment_id=deployment_id,
                contract_version_id="contract-evidence-v1",
                deployed_by_user_id=review.reviewed_by_user_id,
                chain_id=settings.chain_id,
                contract_address=None,
                deployment_tx_hash=None,
                status="NOT_DEPLOYED",
                deployed_at=None,
                retired_at=None,
            )
        )
        db.flush()
    payload_hash = data_hash(
        {
            "reviewId": review.review_id,
            "lotId": lot.lot_id,
            "decision": review.decision,
            "reason": review.reason,
            "reviewedAt": review.reviewed_at,
        }
    )
    evidence = BlockchainEvidence(
        evidence_id=uid("evidence"),
        review_id=review.review_id,
        deployment_id=deployment_id,
        payload_hash=payload_hash,
        hash_algorithm="SHA-256",
        canonicalization_version="FC-C14N-1",
        idempotency_key=f"qa-{review.review_id}",
        status="NOT_ANCHORED",
        created_at=utcnow(),
        finalized_at=None,
    )
    db.add(evidence)
    db.flush()
    qr = QRCode(
        qr_id=uid("qr"),
        lot_id=lot.lot_id,
        product_id=product.product_id if product else None,
        config_id=config.config_id,
        evidence_id=evidence.evidence_id,
        batch_code=lot.lot_code,
        canonical_uri=f"{public_base}/trace/{lot.lot_code}",
        status="ACTIVE_UNANCHORED",
        issued_at=utcnow(),
    )
    db.add(qr)
    return qr


@router.post("/api/lots/{lot_id}/qa-review")
def qa_review(
    lot_id: str,
    body: QAReviewBody,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(require_roles("QA"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    cached = idempotent_result(db, user, "QA_REVIEW", idempotency_key)
    if cached:
        return cached
    lot = get_scoped_lot(db, user, lot_id)
    assert_version(lot, body.expected_version)
    if lot.status not in {"QA_PENDING", "QA_REVIEWING", "QA_RETEST_PENDING"}:
        raise HTTPException(409, "Chỉ hồ sơ đang chờ QA mới được đánh giá.")
    if lot.qa_org_id != user.organization_id:
        raise HTTPException(403,"Hồ sơ không được giao kiểm định cho cơ sở hiện tại.")
    from .packer import assert_not_blocked

    assert_not_blocked(db, lot)
    if lot.kind == "FINISHED" and not body.checklist_results:
        raise HTTPException(
            422, "Lô thành phẩm cần QA đánh giá từng tiêu chí checklist."
        )
    dossier = (
        db.query(TraceDossier)
        .filter_by(lot_id=lot.lot_id)
        .order_by(TraceDossier.created_at.desc())
        .first()
    )
    version = (
        db.query(TraceDossierVersion)
        .filter_by(dossier_id=dossier.dossier_id)
        .order_by(TraceDossierVersion.version_no.desc())
        .first()
        if dossier
        else None
    )
    from .quality import select_checklist

    checklist = select_checklist(db, lot)
    if not dossier or not version or not checklist:
        raise HTTPException(422, "Hồ sơ hoặc checklist QA chưa đầy đủ.")
    from .quality import guard_compat_review, record_compat_review

    guard_compat_review(db, version.dossier_version_id)
    if any(
        (i.test_definition_json or {}).get("kind") == "MEASUREMENT"
        for i in db.query(QAChecklistItem).filter_by(
            checklist_id=checklist.checklist_id
        )
    ):
        raise HTTPException(
            409,
            "Checklist có chỉ tiêu đo. Cần tiếp nhận và ghi kết quả chi tiết, không dùng API đánh giá hồ sơ cũ.",
        )
    items = (
        db.query(QAChecklistItem).filter_by(checklist_id=checklist.checklist_id).all()
    )
    if body.checklist_results is not None:
        if set(body.checklist_results) != {item.item_id for item in items}:
            raise HTTPException(
                422, "Kết quả phải bao gồm đúng các tiêu chí của checklist."
            )
        if body.decision == "APPROVED" and any(
            item.is_required and body.checklist_results[item.item_id] != "PASS"
            for item in items
        ):
            raise HTTPException(
                422, "Không được phê duyệt khi tiêu chí bắt buộc chưa đạt."
            )
    review = QAReview(
        review_id=uid("review"),
        dossier_version_id=version.dossier_version_id,
        checklist_id=checklist.checklist_id,
        reviewed_by_user_id=user.user_id,
        decision=body.decision,
        reason=body.reason.strip(),
        reviewed_at=utcnow(),
    )
    db.add(review)
    db.flush()
    items = (
        db.query(QAChecklistItem).filter_by(checklist_id=checklist.checklist_id).all()
    )
    for item in items:
        # Existing UI submits a human aggregate decision, not per-item measurements.
        result = (
            body.checklist_results[item.item_id]
            if body.checklist_results
            else "NOT_ASSESSED"
        )
        db.add(
            QACheckResult(
                result_id=uid("check-result"),
                review_id=review.review_id,
                item_id=item.item_id,
                result=result,
                note=body.reason.strip(),
                checked_at=utcnow(),
            )
        )
    old = lot.status
    transition(lot, body.decision)
    dossier.status = body.decision
    if body.decision == "REJECTED":
        db.add(
            QARejection(
                rejection_id=uid("rejection"),
                review_id=review.review_id,
                minutes_file_id=None,
                violation_detail=body.reason.strip(),
                status="OPEN",
                created_at=utcnow(),
                closed_at=None,
            )
        )
    else:
        issue_local_qr(db, lot, review)
    record_compat_review(
        db, lot, user, version, review, checklist, body.checklist_results
    )
    add_history(db, lot, user, old, lot.status, body.reason)
    add_event(
        db,
        lot,
        user,
        f"QA_{body.decision}",
        org_for(db, user).name,
        body.reason,
    )
    audit(db, user, f"QA_{body.decision}", "HARVEST_LOT", lot.lot_id, body.reason)
    if body.decision == "APPROVED":
        add_event(
            db,
            lot,
            user,
            "QR_ISSUED",
            org_for(db, user).name,
            "Phát hành QR sau quyết định phê duyệt của QA",
        )
    db.flush()
    result = {"lot": serialize_lot(db, lot)}
    save_idempotent(db, user, "QA_REVIEW", idempotency_key, lot.lot_id, result)
    db.commit()
    return result
