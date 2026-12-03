from __future__ import annotations

from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import or_
from .api_common import uid
from .database import utcnow
from .models import (
    PlantingArea,
    LotHandover,
    LotReceipt,
    LotLossRecord,
    Notification,
    UserAccount,
    Role,
    BatchEdge,
    Organization,
)

TRANSITIONS = {
    "CULTIVATING": {"HANDOVER_PENDING", "QUARANTINED", "RECALLED"},
    "HANDOVER_PENDING": {"RECEIVED", "CULTIVATING", "QUARANTINED", "RECALLED"},
    "RECEIVED": {"QA_PENDING", "CONSUMED", "QUARANTINED", "RECALLED"},
    "PACKAGED": {"QA_PENDING", "QUARANTINED", "RECALLED"},
    "QA_PENDING": {
        "QA_RETEST_PENDING",
        "QA_REVIEWING",
        "QA_SUPPLEMENT",
        "APPROVED",
        "REJECTED",
        "QUARANTINED",
        "RECALLED",
    },
    "QA_REVIEWING": {
        "QA_RETEST_PENDING",
        "QA_SUPPLEMENT",
        "APPROVED",
        "REJECTED",
        "QUARANTINED",
        "RECALLED",
    },
    "QA_SUPPLEMENT": {"QA_RETEST_PENDING", "QUARANTINED", "RECALLED"},
    "QA_RETEST_PENDING": {
        "QA_REVIEWING",
        "QA_SUPPLEMENT",
        "APPROVED",
        "REJECTED",
        "QUARANTINED",
        "RECALLED",
    },
    "APPROVED": {"QUARANTINED", "RECALLED"},
    "REJECTED": {"QA_RETEST_PENDING", "QUARANTINED", "RECALLED"},
    "CONSUMED": {"QUARANTINED", "RECALLED"},
    "QUARANTINED": {"RECALLED"},
    "RECALLED": set(),
}


def transition(lot, target):
    if target not in TRANSITIONS.get(lot.status, set()):
        raise HTTPException(409, f"Không thể chuyển {lot.status} → {target}.")
    lot.status = target
    lot.record_version += 1
    lot.updated_at = utcnow()


def stock(db, lot):
    if lot.available_kg is not None:
        return Decimal(lot.available_kg)
    loss = (
        db.query(LotLossRecord)
        .filter_by(lot_id=lot.lot_id)
        .order_by(LotLossRecord.recorded_at.desc())
        .first()
    )
    receipt = (
        db.query(LotReceipt)
        .join(LotHandover, LotHandover.handover_id == LotReceipt.handover_id)
        .filter(LotHandover.lot_id == lot.lot_id)
        .first()
    )
    return Decimal(
        loss.output_quantity if loss else receipt.actual_quantity if receipt else 0
    )


def descendants(db, root, *, backwards=False):
    seen, frontier = {root}, {root}
    while frontier:
        source, target = (
            (BatchEdge.child_id, BatchEdge.parent_id)
            if backwards
            else (BatchEdge.parent_id, BatchEdge.child_id)
        )
        found = {row[0] for row in db.query(target).filter(source.in_(frontier)).all()}
        frontier = found - seen
        seen |= frontier
        if len(seen) > 10000:
            raise HTTPException(422, "Phả hệ quá lớn, cần thu hẹp phạm vi truy vấn.")
    return seen


def notify_lot(db, lot, event_type, message):
    area = db.get(PlantingArea, lot.area_id)
    orgs = {area.organization_id} if area else set()
    orgs.update(x for x in (lot.custodian_org_id, lot.qa_org_id) if x)
    orgs.update(
        x[0]
        for x in db.query(LotHandover.to_org_id)
        .filter_by(lot_id=lot.lot_id, status="PENDING")
        .all()
    )
    users = (
        db.query(UserAccount)
        .join(Role, Role.role_id == UserAccount.role_id)
        .filter(
            UserAccount.status == "ACTIVE",
            or_(UserAccount.organization_id.in_(orgs), Role.role_code == "ADMIN"),
        )
        .all()
    )
    for user in users:
        db.add(
            Notification(
                notification_id=uid("notify"),
                recipient_user_id=user.user_id,
                schedule_id=None,
                request_id=None,
                rejection_id=None,
                feedback_id=None,
                notification_type=event_type,
                title=f"{lot.lot_code}: {event_type}",
                message=message,
                created_at=utcnow(),
                read_at=None,
                entity_id=lot.lot_id,
                deep_link=f"/dashboard?lot={lot.lot_id}",
            )
        )


def choose_qa(db, organization_id=None):
    query = (
        db.query(Organization)
        .join(UserAccount, UserAccount.organization_id == Organization.organization_id)
        .join(Role, Role.role_id == UserAccount.role_id)
        .filter(
            Role.role_code == "QA",
            Organization.status == "ACTIVE",
            UserAccount.status == "ACTIVE",
        )
    )
    if organization_id:
        query = query.filter(Organization.organization_id == organization_id)
    options = query.distinct().all()
    if len(options) != 1:
        raise HTTPException(422, "Cần chỉ định chính xác tổ chức QA tiếp nhận hồ sơ.")
    return options[0].organization_id
