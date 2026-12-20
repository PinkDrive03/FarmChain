"""Packer domain helpers over the existing stock and provenance records."""

from datetime import datetime, date
from decimal import Decimal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .database import utcnow
from .farming import VN, today, instant
from .workflow import descendants, stock
from .models import (
    HarvestLot,
    PlantingArea,
    CropSeason,
    CropType,
    Organization,
    LotHandover,
    LotReceipt,
    LotDocument,
    LotIncident,
    LotTransformationDetail,
    StockDispatch,
    QRCode,
    LotCultivationLog,
)


class PackagingSpec(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, str_strip_whitespace=True
    )
    specification: str = Field(min_length=3, max_length=255)
    specification_id: str | None = None
    unit_net_kg: Decimal = Field(gt=0, le=1000000, max_digits=10, decimal_places=3)
    unit_count: int = Field(gt=0, le=10000000)
    packaged_at: datetime
    handler: str = Field(min_length=2, max_length=255)
    expiry_date: date | None = None
    expiry_basis: str | None = Field(default=None, min_length=3, max_length=1000)
    grade: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=255)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.packaged_at.utcoffset() is None or self.packaged_at > utcnow():
            raise ValueError("Ngày đóng gói cần có múi giờ và không được ở tương lai.")
        if self.expiry_date and (
            not self.expiry_basis
            or self.expiry_date < self.packaged_at.astimezone(VN).date()
        ):
            raise ValueError("Hạn dùng cần nguồn đối chiếu và phải từ ngày đóng gói.")
        return self


def origin_lots(db, lot):
    ids = descendants(db, lot.lot_id, backwards=True)
    if lot.status == "HANDOVER_PENDING":
        h = db.query(LotHandover).filter_by(lot_id=lot.lot_id, status="PENDING").first()
        if h and h.source_lot_id:
            ids.add(h.source_lot_id)
    return db.query(HarvestLot).filter(HarvestLot.lot_id.in_(ids)).all()


def origins_json(db, lot):
    roots = [l for l in origin_lots(db, lot) if l.kind == "HARVEST"]
    if not roots:
        roots = [lot]
    result = []
    for root in roots:
        area = db.get(PlantingArea, root.area_id)
        season = db.get(CropSeason, root.season_id)
        crop = db.get(CropType, area.crop_type_id)
        org = db.get(Organization, area.organization_id)
        result.append(
            {
                "lotId": root.lot_id,
                "lotCode": root.lot_code,
                "farmer": org.name,
                "areaId": area.area_id,
                "area": area.area_name,
                "seasonId": root.season_id,
                "season": season.season_name if season else None,
                "crop": crop.crop_name,
                "harvestDate": str(root.harvest_date),
                "status": root.status,
            }
        )
    return result


def cultivation_log_ids(db, lot):
    # Pending handovers already share the source dossier, before a physical edge
    # is created on receipt. Do not infer logs from unrelated seasons/areas.
    ids = [source.lot_id for source in origin_lots(db, lot)]
    return {link.log_id for link in db.query(LotCultivationLog).filter(LotCultivationLog.lot_id.in_(ids))}


def assert_not_blocked(db, lot):
    if any(p.status in {"RECALLED", "QUARANTINED"} for p in origin_lots(db, lot)):
        raise HTTPException(409, "Lô hoặc nguồn nguyên liệu bị thu hồi/cách ly.")
    spec = lot.packaging_json or {}
    if spec.get("expiry_date") and date.fromisoformat(spec["expiry_date"]) < today():
        raise HTTPException(409, "Lô đã quá hạn sử dụng theo hồ sơ đóng gói.")


def commercial_check(db, lot, require_qr=True):
    if lot.status != "APPROVED":
        raise HTTPException(
            409, "Chỉ lô đủ điều kiện chất lượng mới được phát hành QR hoặc xuất kho."
        )
    assert_not_blocked(db, lot)
    if require_qr:
        qr = db.query(QRCode).filter_by(lot_id=lot.lot_id).first()
        if not qr or not qr.status.startswith("ACTIVE"):
            raise HTTPException(409, "Lô chưa có QR truy xuất đang hoạt động.")


def is_finished(db, lot):
    return (
        lot.kind == "FINISHED"
        or bool(lot.packaging_json)
        or lot.status
        in {
            "QA_PENDING",
            "QA_REVIEWING",
            "QA_SUPPLEMENT",
            "QA_RETEST_PENDING",
            "APPROVED",
            "REJECTED",
        }
    )


def inventory_json(db, lot):
    receipt = (
        db.query(LotReceipt)
        .join(LotHandover)
        .filter(LotHandover.lot_id == lot.lot_id)
        .first()
    )
    initial = receipt.actual_quantity if receipt else lot.harvest_quantity
    uses = sum(
        (
            r.quantity
            for r in db.query(LotTransformationDetail).filter_by(
                lot_id=lot.lot_id, lot_role="INPUT"
            )
        ),
        Decimal(0),
    )
    adjustments = (
        db.query(LotIncident)
        .filter_by(lot_id=lot.lot_id)
        .filter(LotIncident.delta_kg.is_not(None))
        .all()
    )
    dispatches = db.query(StockDispatch).filter_by(lot_id=lot.lot_id).all()
    return {
        "initialKg": float(initial),
        "availableKg": float(stock(db, lot)),
        "usedKg": float(uses),
        "adjustmentKg": float(sum((r.delta_kg for r in adjustments), Decimal(0))),
        "dispatchedKg": float(sum((r.quantity_kg for r in dispatches), Decimal(0))),
        "receivedAt": instant(receipt.received_at).isoformat()
        if receipt
        else instant(lot.created_at).isoformat(),
        "location": lot.storage_location,
        "grade": lot.quality_grade,
        "packaging": lot.packaging_json,
        "inventoryType": "FINISHED" if is_finished(db, lot) else "RAW",
    }


def receipt_loss(receipt, lot):
    """Derive pre-upgrade discrepancies without changing historical receipt rows."""
    if receipt.loss_quantity is not None:
        return receipt.loss_quantity
    expected = receipt.expected_quantity or lot.harvest_quantity
    return max(
        Decimal(0),
        expected - receipt.actual_quantity - (receipt.returned_quantity or 0),
    )


def copy_evidence(db, parent_ids, child, user, now):
    from .api_common import uid

    file_types = {
        row.file_id: row.document_type
        for row in db.query(LotDocument).filter(LotDocument.lot_id.in_(parent_ids))
    }
    for file_id, kind in file_types.items():
        db.add(
            LotDocument(
                document_id=uid("document"),
                lot_id=child.lot_id,
                file_id=file_id,
                uploaded_by_user_id=user.user_id,
                document_type=kind,
                uploaded_at=now,
                is_public=False,
            )
        )


def allocate_edges(inputs, outputs):
    """Integer grams, deterministic proportional attribution, no rounding overdraw."""
    remaining = {i.lot_id: int(i.quantity_kg * 1000) for i in inputs}
    result = []
    for output in outputs:
        grams = int(output.quantity_kg * 1000)
        total = sum(remaining.values())
        shares = {key: min(cap, grams * cap // total) for key, cap in remaining.items()}
        left = grams - sum(shares.values())
        for key in sorted(remaining):
            extra = min(left, remaining[key] - shares[key])
            shares[key] += extra
            left -= extra
        if left:
            raise HTTPException(422, "Không phân bổ được cân bằng khối lượng.")
        result.append(
            {key: Decimal(value) / 1000 for key, value in shares.items() if value}
        )
        for key, value in shares.items():
            remaining[key] -= value
    return result
