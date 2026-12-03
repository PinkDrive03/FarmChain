"""Season-level domain rules. All quantities are canonical kg/ha; no generated farm data."""

from datetime import timezone, timedelta
from decimal import Decimal, ROUND_DOWN
from statistics import median

from fastapi import HTTPException
from .database import utcnow
from .models import (
    CropSeason,
    PlantingArea,
    CultivationLog,
    CultivationActivity,
    HarvestLot,
    LotHandover,
    FarmingTask,
    CropType,
)

VN = timezone(timedelta(hours=7))
ACTIVITY_TYPES = {
    "SOWING",
    "IRRIGATION",
    "FERTILIZER",
    "PESTICIDE",
    "PEST_CHECK",
    "WEEDING",
    "CARE",
    "HARVEST",
    "OTHER",
}


def today():
    return utcnow().astimezone(VN).date()


def quantity_text(value):
    return format(Decimal(str(value)).normalize(), "f").replace(".", ",")


def season_area(value):
    return Decimal(str(value)).quantize(Decimal("0.000001"), rounding=ROUND_DOWN)


def instant(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def own_season(db, user, season_id, lock=False):
    query = (
        db.query(CropSeason)
        .join(PlantingArea)
        .filter(
            CropSeason.season_id == season_id,
            PlantingArea.organization_id == user.organization_id,
        )
    )
    season = query.with_for_update().first() if lock else query.first()
    if not season:
        raise HTTPException(404, "Không tìm thấy mùa vụ trong đơn vị của bạn.")
    return season


def validate_season(body, area):
    if body.end_date and body.end_date < body.start_date:
        raise HTTPException(422, "Ngày kết thúc phải sau ngày bắt đầu.")
    if body.expected_harvest_date and body.expected_harvest_date < body.start_date:
        raise HTTPException(422, "Ngày thu hoạch dự kiến phải từ ngày bắt đầu mùa vụ.")
    if body.actual_area_ha is not None and body.actual_area_ha > Decimal(
        str(area.area_size)
    ):
        raise HTTPException(
            422, "Diện tích canh tác không được vượt diện tích vùng trồng."
        )
    if body.status == "ACTIVE" and body.start_date > today():
        raise HTTPException(422, "Mùa vụ tương lai cần có trạng thái Dự kiến.")


def validate_activity(body, season):
    if season.status != "ACTIVE":
        raise HTTPException(409, "Chỉ ghi canh tác cho mùa vụ đang hoạt động.")
    if body.occurred_at:
        if body.occurred_at.utcoffset() is None:
            raise HTTPException(422, "Ngày giờ cần có múi giờ.")
        if (
            body.occurred_at.astimezone(VN).date() != body.log_date
            or body.occurred_at > utcnow()
        ):
            raise HTTPException(
                422, "Ngày giờ không khớp ngày nhật ký hoặc nằm ở tương lai."
            )
    data = (
        body.activity_data.model_dump(exclude_none=True) if body.activity_data else None
    )
    if data is None:  # legacy API clients keep their existing generic records
        return
    if body.activity_type not in ACTIVITY_TYPES - {"HARVEST"}:
        raise HTTPException(
            422, "Loại hoạt động không hợp lệ; thu hoạch cần tạo lô từ mùa vụ."
        )
    required = {
        "IRRIGATION": ["amount", "unit", "method", "area_ha"],
        "FERTILIZER": ["product", "amount", "unit", "method", "area_ha"],
        "PESTICIDE": ["product", "amount", "unit"],
        "PEST_CHECK": ["pest", "severity", "area_ha", "action"],
        "SOWING": ["method", "area_ha"],
        "WEEDING": ["method", "area_ha"],
        "CARE": ["method"],
        "OTHER": [],
    }
    for key in required[body.activity_type]:
        if data.get(key) is None or data.get(key) == "":
            raise HTTPException(422, f"Hoạt động thiếu trường bắt buộc: {key}.")
    if data.get("area_ha") and data["area_ha"] > float(
        season.actual_area_ha or db_area_size(season)
    ):
        raise HTTPException(422, "Diện tích thực hiện vượt diện tích mùa vụ.")
    if data.get("withdrawal_days") is not None and not data.get("withdrawal_source"):
        raise HTTPException(
            422, "Cần nguồn nhãn thuốc/tài liệu sản phẩm cho thời gian cách ly."
        )


def db_area_size(season):
    from sqlalchemy.orm import object_session

    return object_session(season).get(PlantingArea, season.area_id).area_size


def allocated(db, lot):
    rows = (
        db.query(LotHandover)
        .filter(
            LotHandover.source_lot_id == lot.lot_id,
            LotHandover.status.in_(["PENDING", "ACCEPTED"]),
        )
        .all()
    )
    # Legacy whole-lot handovers also reserve the original lot.
    legacy = (
        db.query(LotHandover)
        .filter(
            LotHandover.lot_id == lot.lot_id,
            LotHandover.source_lot_id.is_(None),
            LotHandover.status.in_(["PENDING", "ACCEPTED"]),
        )
        .first()
    )
    return (
        lot.harvest_quantity
        if legacy
        else sum((r.quantity_kg - (r.returned_kg or 0) for r in rows), Decimal(0))
    )


def season_json(db, season):
    area = db.get(PlantingArea, season.area_id)
    crop = db.get(CropType, area.crop_type_id)
    lots = (
        db.query(HarvestLot).filter_by(season_id=season.season_id, kind="HARVEST").all()
    )
    return {
        "id": season.season_id,
        "areaId": area.area_id,
        "area": area.area_name,
        "crop": crop.crop_name if crop else "",
        "name": season.season_name,
        "variety": season.variety,
        "actualAreaHa": float(season.actual_area_ha or season_area(area.area_size)),
        "startDate": season.start_date.isoformat(),
        "endDate": str(season.end_date) if season.end_date else None,
        "expectedHarvestDate": str(season.expected_harvest_date)
        if season.expected_harvest_date
        else None,
        "expectedYieldKg": float(season.expected_yield_kg)
        if season.expected_yield_kg is not None
        else None,
        "harvestedKg": float(sum((r.harvest_quantity for r in lots), Decimal(0))),
        "harvestCount": len(lots),
        "status": season.status,
        "version": season.record_version,
    }


def season_insights(db, season):
    """Explainable rules; never presented as model predictions or agronomy advice."""
    result = []

    def warn(code, message, evidence):
        result.append(
            {
                "id": f"{season.season_id}:{code}",
                "seasonId": season.season_id,
                "areaId": season.area_id,
                "code": code,
                "message": message,
                "evidence": evidence,
                "source": "RULES",
                "method": "farming-rules-v1",
            }
        )

    logs = db.query(CultivationLog).filter_by(season_id=season.season_id).all()
    acts = (
        db.query(CultivationActivity)
        .join(CultivationLog)
        .filter(CultivationLog.season_id == season.season_id)
        .all()
    )
    if season.status == "ACTIVE" and not logs:
        warn(
            "MISSING_LOG",
            "Mùa vụ đang hoạt động nhưng chưa có nhật ký. Hãy ghi hoạt động đã thực hiện.",
            [season.season_id],
        )
    elif season.status == "ACTIVE" and not any(
        a.activity_type == "SOWING" for a in acts
    ):
        warn(
            "MISSING_SOWING",
            "Chưa có ghi nhận gieo trồng. Kiểm tra và bổ sung nếu đã thực hiện.",
            [season.season_id],
        )
    if (
        season.status == "ACTIVE"
        and logs
        and (today() - max(l.log_date for l in logs)).days >= 14
    ):
        warn(
            "STALE_LOG",
            "Đã hơn 14 ngày chưa có nhật ký; kiểm tra tính đầy đủ của hồ sơ.",
            [max(logs, key=lambda l: l.log_date).log_id],
        )
    overdue = (
        db.query(FarmingTask)
        .filter_by(season_id=season.season_id, status="PLANNED")
        .filter(FarmingTask.planned_at < utcnow())
        .all()
    )
    if overdue and season.status == "ACTIVE":
        warn(
            "OVERDUE_TASK",
            f"Có {len(overdue)} công việc đã quá giờ theo lịch bạn thiết lập.",
            [t.task_id for t in overdue],
        )
    if (
        season.expected_harvest_date
        and season.expected_harvest_date < today()
        and season.status == "ACTIVE"
    ):
        warn(
            "HARVEST_PLAN",
            "Đã qua ngày thu hoạch dự kiến. Kiểm tra tiến độ hoặc cập nhật kế hoạch.",
            [season.season_id],
        )
    lots = (
        db.query(HarvestLot).filter_by(season_id=season.season_id, kind="HARVEST").all()
    )
    for a in acts:
        if a.activity_type != "PESTICIDE":
            continue
        data = a.activity_data_json or {}
        if data.get("withdrawal_days") is None or not data.get("withdrawal_source"):
            warn(
                "PHI_UNKNOWN:" + a.activity_id,
                "Chưa đủ thông tin sản phẩm để kiểm tra cách ly thuốc. Không kết luận an toàn thu hoạch.",
                [a.activity_id],
            )
            continue
        safe_date = instant(a.activity_at).astimezone(VN).date() + timedelta(
            days=data["withdrawal_days"]
        )
        early = [
            l.lot_id
            for l in lots
            if instant(a.activity_at).astimezone(VN).date()
            <= l.harvest_date
            < safe_date
        ]
        if early:
            warn(
                "PHI:" + a.activity_id,
                f"Có lô thu hoạch trước mốc cách ly {safe_date}. Nguồn do người ghi cung cấp: {data['withdrawal_source']}",
                [a.activity_id, *early],
            )
    # Compare completed seasons of the same area only; multiple rounds are summed, never counted as independent seasons.
    history = (
        db.query(CropSeason)
        .filter(
            CropSeason.area_id == season.area_id,
            CropSeason.status == "COMPLETED",
            CropSeason.season_id != season.season_id,
        )
        .all()
    )
    densities = []
    for old in history:
        old_lots = (
            db.query(HarvestLot)
            .filter_by(season_id=old.season_id, kind="HARVEST")
            .all()
        )
        if old_lots:
            densities.append(
                float(sum(l.harvest_quantity for l in old_lots))
                / float(old.actual_area_ha or db_area_size(old))
            )
    if len(densities) >= 5 and lots and season.status == "COMPLETED":
        density = float(sum(l.harvest_quantity for l in lots)) / float(
            season.actual_area_ha or db_area_size(season)
        )
        center = median(densities)
        if center > 0 and abs(density - center) > max(
            3 * median(abs(x - center) for x in densities), center * 0.5
        ):
            warn(
                "YIELD_OUTLIER",
                f"Năng suất {density:.1f} kg/ha lệch trên ngưỡng thống kê so với {len(densities)} mùa vụ hoàn tất (trung vị {center:.1f} kg/ha). Cần kiểm tra, chưa kết luận nguyên nhân.",
                [s.season_id for s in history],
            )
    return result
