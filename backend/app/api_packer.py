"""Packer WMS projections and commands. Stock stays on harvest_lot; no parallel inventory DB."""

from decimal import Decimal
from .qr_links import published_qr_url
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .api_business import VersionBody
from .api_common import (
    require_roles,
    get_scoped_lot,
    scoped_lots,
    serialize_lot,
    assert_version,
    add_event,
    add_history,
    audit,
    uid,
    as_iso,
    role_code,
    has_role,
    idempotent_result,
    save_idempotent,
    receipt_for,
)
from .database import get_db, utcnow, SCHEMA_TABLES
from .models import (
    HarvestLot,
    LotHandover,
    LotReceipt,
    LotIncident,
    LotTransformation,
    LotTransformationDetail,
    LotCultivationLog,
    CultivationLog,
    CultivationActivity,
    Organization,
    UserAccount,
    Role,
    ChainOutbox,
    StockDispatch,
    QRCode,
    TraceDossier,
    TraceDossierVersion,
    QAReview,
    AuditLog,
    FileAsset,
    CultivationActivityAttachment,
)
from .workflow import stock, transition, choose_qa
from .packer import (
    inventory_json,
    origins_json,
    origin_lots,
    assert_not_blocked,
    commercial_check,
    receipt_loss,
    cultivation_log_ids,
    is_finished,
)
from .cultivation import effective_detail

router = APIRouter(tags=["Packer WMS"])
DB = Annotated[Session, Depends(get_db)]
Packer = Annotated[object, Depends(require_roles("PACKER"))]
Staff = Annotated[object, Depends(require_roles("PACKER", "QA", "ADMIN"))]
Key = Annotated[str | None, Header(alias="Idempotency-Key")]


def findings_for(db, lot):
    from .control_policy import policy
    thresholds = policy(db)
    findings = []

    def warn(code, message, ids):
        findings.append(
            {
                "id": lot.lot_id + ":" + code,
                "lotId": lot.lot_id,
                "code": code,
                "message": message,
                "source": "RULES",
                "method": "packer-rules-v1:policy-" + str(thresholds["version"]),
                "evidence": ids,
            }
        )

    r = receipt_for(db, lot.lot_id)
    if r and receipt_loss(r, lot):
        expected = r.expected_quantity or lot.harvest_quantity
        rate = float(receipt_loss(r, lot) / expected * 100) if expected else 0
        warn(
            "RECEIPT_DIFFERENCE",
            f"Chênh lệch tiếp nhận {rate:.1f}% theo phiếu nhập; " + ("vượt" if rate > thresholds['values']['receiptLossPercent'] else "trong") + f" ngưỡng rà soát {thresholds['values']['receiptLossPercent']}%; cần đối chiếu lý do, chưa kết luận gian lận.",
            [r.receipt_id],
        )
    if (
        lot.status == "RECEIVED"
        and not db.query(LotCultivationLog).filter_by(lot_id=lot.lot_id).first()
    ):
        warn(
            "MISSING_ORIGIN",
            "Nguyên liệu chưa có liên kết nhật ký nguồn gốc.",
            [lot.lot_id],
        )
    for parent in origin_lots(db, lot):
        if parent.status in {"RECALLED", "QUARANTINED"}:
            warn(
                "BLOCKED_SOURCE:" + parent.lot_id,
                "Nguồn nguyên liệu đang bị cách ly hoặc thu hồi.",
                [parent.lot_id],
            )
    details = (
        db.query(LotTransformationDetail)
        .filter_by(lot_id=lot.lot_id, lot_role="OUTPUT")
        .all()
    )
    for d in details:
        transform = db.get(LotTransformation, d.transformation_id)
        total = sum(
            (
                x.quantity
                for x in db.query(LotTransformationDetail).filter_by(
                    transformation_id=d.transformation_id, lot_role="INPUT"
                )
            ),
            Decimal(0),
        )
        if total and transform.loss_kg / total * 100 > Decimal(str(thresholds["values"]["processingLossPercent"])):
            warn(
                "HIGH_LOSS:" + transform.transformation_id,
                f"Hao hụt xử lý vượt ngưỡng rà soát vận hành {thresholds['values']['processingLossPercent']}%; đối chiếu biên bản.",
                [transform.transformation_id],
            )
    if lot.custodian_org_id and lot.status != "HANDOVER_PENDING":
        inv = inventory_json(db, lot)
        if Decimal(str(inv["usedKg"])) > Decimal(str(inv["initialKg"])) + max(
            Decimal(str(inv["adjustmentKg"])), Decimal(0)
        ):
            warn(
                "REUSE_CONFLICT",
                "Tổng nguyên liệu đã dùng vượt hồ sơ nguồn; cần khóa và đối chiếu giao dịch.",
                [lot.lot_id],
            )
    try:
        assert_not_blocked(db, lot)
    except HTTPException as exc:
        if "quá hạn" in str(exc.detail):
            warn("EXPIRED", str(exc.detail), [lot.lot_id])
    return findings


def lot_projection(db, lot):
    from .facility import input_quality, can_release_packed_lot
    events = (
        db.query(ChainOutbox)
        .filter_by(entity_id=lot.lot_id)
        .order_by(ChainOutbox.created_at.desc())
        .all()
    )
    h = (
        db.query(LotHandover)
        .filter_by(lot_id=lot.lot_id)
        .order_by(LotHandover.handed_over_at.desc())
        .first()
    )
    receipt = receipt_for(db, lot.lot_id)
    qr = db.query(QRCode).filter_by(lot_id=lot.lot_id).first()
    eligible = False
    reason = "Chưa được QA phê duyệt."
    try:
        commercial_check(db, lot, require_qr=False)
        eligible = True
        reason = "Đủ điều kiện chất lượng; đối chiếu tồn kho khi xuất."
    except HTTPException as exc:
        reason = str(exc.detail)
        if is_finished(db, lot):
            reason = {
                "PACKAGED": "Cần kiểm định thành phẩm trước khi phát hành QR.",
                "QA_PENDING": "Chờ tiếp nhận kiểm định thành phẩm.",
                "QA_REVIEWING": "Kiểm định thành phẩm chưa ban hành kết quả.",
                "QA_SUPPLEMENT": "Cần bổ sung hồ sơ kiểm định thành phẩm.",
                "QA_RETEST_PENDING": "Chờ tái kiểm định thành phẩm.",
                "REJECTED": "Thành phẩm không đạt kiểm định.",
            }.get(lot.status, reason)
    can_release = can_release_packed_lot(db, lot)
    if can_release:
        reason = "Đã đạt kiểm định đầu vào; có thể phát hành QR và xuất kho."
    return {
        **serialize_lot(db, lot),
        **inventory_json(db, lot),
        "origins": origins_json(db, lot),
        "inputQuality": input_quality(db, lot),
        "blockchain": {
            "status": events[0].status if events else "NOT_ANCHORED",
            "confirmed": sum(e.status == "CONFIRMED" for e in events),
            "total": len(events),
        },
        "handover": (
            {
                "id": h.handover_id,
                "sourceLotId": h.source_lot_id,
                "status": h.status,
                "expectedKg": float(h.quantity_kg or lot.harvest_quantity),
                "returnedKg": float(h.returned_kg or 0),
                "sentAt": as_iso(h.handed_over_at),
                "note": h.note,
                "responseNote": h.response_note,
                "farmer": db.get(Organization, h.from_org_id).name,
            }
            if h
            else None
        ),
        "receipt": (
            {
                "id": receipt.receipt_id,
                "receivedKg": float(receipt.actual_quantity),
                "lossKg": float(receipt_loss(receipt, lot)),
                "returnedKg": float(receipt.returned_quantity or 0),
                "reason": receipt.note,
                "date": as_iso(receipt.received_at),
            }
            if receipt
            else None
        ),
        "commercialEligible": eligible,
        "packingReleaseEligible": can_release,
        "commercialReason": reason,
        "qr": (
            {
                "code": qr.batch_code,
                "url": published_qr_url(qr.canonical_uri, qr.batch_code),
                "imageUrl": f"/api/public/trace/{qr.batch_code}/qr.svg",
            }
            if qr
            else None
        ),
    }


@router.get("/api/packer/workspace")
def workspace(db: DB, user: Staff):
    lots = scoped_lots(db, user).order_by(HarvestLot.updated_at.desc()).all()
    org_users = db.query(UserAccount.user_id).filter_by(
        organization_id=user.organization_id
    )
    history = (
        db.query(AuditLog)
        .filter(AuditLog.actor_user_id.in_(org_users))
        .order_by(AuditLog.created_at.desc())
        .limit(500)
        .all()
    )
    own_ids = [l.lot_id for l in lots if l.custodian_org_id == user.organization_id]
    dispatches = (
        db.query(StockDispatch)
        .filter(StockDispatch.lot_id.in_(own_ids))
        .order_by(StockDispatch.created_at.desc())
        .all()
    )
    qa_orgs = [o for o in db.query(Organization).filter_by(status="ACTIVE")
        if any(has_role(db,u,"QA") for u in db.query(UserAccount).filter_by(organization_id=o.organization_id,status="ACTIVE"))]
    if has_role(db,user,"QA") and has_role(db,user,"PACKER"):
        qa_orgs = [o for o in qa_orgs if o.organization_id == user.organization_id]
    return {
        "lots": [
            {
                **lot_projection(db, l),
                "inCustody": l.custodian_org_id == user.organization_id,
            }
            for l in lots
        ],
        "organizationId": user.organization_id,
        "insights": [i for l in lots for i in findings_for(db, l)],
        "qaOrganizations": [{"id": o.organization_id, "name": o.name} for o in qa_orgs],
        "recipients": [
            {"id": o.organization_id, "name": o.name, "type": o.org_type}
            for o in db.query(Organization).filter(
                Organization.status == "ACTIVE",
                Organization.organization_id != user.organization_id,
            )
        ],
        "dispatches": [
            {
                "id": d.dispatch_id,
                "lotId": d.lot_id,
                "code": db.get(HarvestLot, d.lot_id).lot_code,
                "recipient": db.get(Organization, d.recipient_org_id).name,
                "kg": float(d.quantity_kg),
                "unitCount": d.unit_count,
                "date": as_iso(d.dispatched_at or d.created_at),
                "note": d.note,
            }
            for d in dispatches
        ],
        "history": [
            {
                "id": h.audit_id,
                "action": h.action_type,
                "recordId": h.record_id,
                "reason": h.reason,
                "date": as_iso(h.created_at),
            }
            for h in history
        ],
        "historyLimit": 500,
        "generatedAt": utcnow().isoformat(),
    }


@router.get("/api/lots/{lot_id}/workflow-details")
def details(lot_id: str, db: DB, user: Staff):
    lot = get_scoped_lot(db, user, lot_id, lock=False)
    ancestry = origin_lots(db, lot)
    ids = [l.lot_id for l in ancestry]
    logs = cultivation_log_ids(db, lot)
    activities = (
        db.query(CultivationActivity)
        .filter(CultivationActivity.log_id.in_(logs))
        .order_by(CultivationActivity.activity_at)
        .all()
    )
    receipts = (
        db.query(LotReceipt, LotHandover)
        .join(LotHandover)
        .filter(LotHandover.lot_id.in_(ids))
        .all()
    )
    transforms = (
        db.query(LotTransformation)
        .join(LotTransformationDetail)
        .filter(LotTransformationDetail.lot_id.in_(ids))
        .distinct()
        .all()
    )
    incident_rows = (
        db.query(LotIncident)
        .filter(LotIncident.lot_id.in_(ids))
        .order_by(LotIncident.occurred_at.desc())
        .all()
    )
    dossier = db.query(TraceDossier).filter_by(lot_id=lot_id).first()
    versions = (
        db.query(TraceDossierVersion)
        .filter_by(dossier_id=dossier.dossier_id)
        .order_by(TraceDossierVersion.version_no.desc())
        .all()
        if dossier
        else []
    )
    reviews = (
        db.query(QAReview)
        .filter(
            QAReview.dossier_version_id.in_([v.dossier_version_id for v in versions])
        )
        .order_by(QAReview.reviewed_at.desc())
        .all()
    )
    requests = SCHEMA_TABLES["supplement_request"]
    photos = {}
    for attachment, asset in (db.query(CultivationActivityAttachment, FileAsset)
        .join(FileAsset, FileAsset.file_id == CultivationActivityAttachment.file_id)
        .filter(CultivationActivityAttachment.activity_id.in_([a.activity_id for a in activities]))):
        photos.setdefault(attachment.activity_id, []).append({
            "id": asset.file_id, "name": asset.file_name, "mimeType": asset.mime_type,
            "url": f"/api/lots/{lot_id}/files/{asset.file_id}"})
    from .models import QAInspectionReport
    from .quality import report_json

    return {
        "lot": lot_projection(db, lot),
        "activities": [
            {
                "id": a.activity_id,
                "type": a.activity_type,
                "detail": effective_detail(db, a),
                "data": a.activity_data_json,
                "date": as_iso(a.activity_at),
                "seasonId": db.get(CultivationLog, a.log_id).season_id,
                "files": photos.get(a.activity_id, []),
            }
            for a in activities
        ],
        "receipts": [
            {
                "id": r.receipt_id,
                "code": db.get(HarvestLot, h.lot_id).lot_code,
                "expectedKg": float(
                    r.expected_quantity or db.get(HarvestLot, h.lot_id).harvest_quantity
                ),
                "receivedKg": float(r.actual_quantity),
                "lossKg": float(receipt_loss(r, db.get(HarvestLot, h.lot_id))),
                "returnedKg": float(r.returned_quantity or 0),
                "note": r.note,
                "date": as_iso(r.received_at),
            }
            for r, h in receipts
        ],
        "transformations": [
            {
                "id": t.transformation_id,
                "type": t.transformation_type,
                "note": t.note,
                "lossKg": float(t.loss_kg),
                "byproductKg": float(t.byproduct_kg),
                "byproductNote": t.byproduct_note,
                "date": as_iso(t.performed_at),
                "lines": [
                    {
                        "lotId": d.lot_id,
                        "code": db.get(HarvestLot, d.lot_id).lot_code,
                        "role": d.lot_role,
                        "kg": float(d.quantity),
                    }
                    for d in db.query(LotTransformationDetail).filter_by(
                        transformation_id=t.transformation_id
                    )
                ],
            }
            for t in transforms
        ],
        "adjustments": [
            {
                "id": i.incident_id,
                "type": i.incident_type,
                "deltaKg": float(i.delta_kg) if i.delta_kg is not None else None,
                "beforeKg": float(i.stock_before_kg)
                if i.stock_before_kg is not None
                else None,
                "afterKg": float(i.stock_after_kg)
                if i.stock_after_kg is not None
                else None,
                "reason": i.description,
                "date": as_iso(i.occurred_at),
            }
            for i in incident_rows
        ],
        "versions": [
            {
                "id": v.dossier_version_id,
                "version": v.version_no,
                "reason": v.change_reason,
                "snapshot": v.content_json,
                "date": as_iso(v.created_at),
            }
            for v in versions
        ],
        "reviews": [
            {
                "id": r.review_id,
                "versionId": r.dossier_version_id,
                "decision": r.decision,
                "reason": r.reason,
                "date": as_iso(r.reviewed_at),
            }
            for r in reviews
        ],
        "qualityReports": [
            report_json(db, r)
            for r in db.query(QAInspectionReport)
            .filter_by(lot_id=lot_id)
            .order_by(QAInspectionReport.issued_at.desc())
        ],
        "supplements": [
            dict(row)
            for row in db.execute(
                select(requests).where(requests.c.lot_id == lot_id)
            ).mappings()
        ],
        "blockchain": [
            {
                "id": e.event_id,
                "eventType": e.event_type,
                "status": e.status,
                "txHash": e.tx_hash,
                "error": e.last_error,
            }
            for e in db.query(ChainOutbox)
            .filter(ChainOutbox.entity_id.in_(ids))
            .order_by(ChainOutbox.created_at)
        ],
    }


class MetadataBody(VersionBody):
    location: str = Field(min_length=1, max_length=255)
    grade: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=5, max_length=1000)


def own_stock(db, user, lot_id):
    lot = get_scoped_lot(db, user, lot_id)
    if lot.custodian_org_id != user.organization_id and role_code(db, user) != "ADMIN":
        raise HTTPException(403, "Chỉ thao tác tồn kho thuộc cơ sở hiện tại.")
    if lot.status == "HANDOVER_PENDING":
        raise HTTPException(409, "Chưa xác nhận tiếp nhận, chưa có tồn kho.")
    return lot


@router.patch("/api/packer/lots/{lot_id}/storage")
def metadata(lot_id: str, body: MetadataBody, db: DB, user: Packer):
    lot = own_stock(db, user, lot_id)
    assert_version(lot, body.expected_version)
    if lot.status != "RECEIVED":
        raise HTTPException(
            409,
            "Chỉ phân loại/cập nhật vị trí nguyên liệu đã tiếp nhận. Quy cách thành phẩm được chốt khi tạo mẻ.",
        )
    assert_not_blocked(db, lot)
    before = {"location": lot.storage_location, "grade": lot.quality_grade}
    lot.storage_location, lot.quality_grade = body.location, body.grade
    lot.record_version += 1
    lot.updated_at = utcnow()
    add_event(db, lot, user, "CLASSIFIED", body.location, body.reason)
    audit(
        db,
        user,
        "CLASSIFIED",
        "HARVEST_LOT",
        lot_id,
        body.reason,
        old_value=before,
        new_value={"location": body.location, "grade": body.grade},
    )
    db.commit()
    return {"lot": serialize_lot(db, lot)}


class AdjustmentBody(VersionBody):
    kind: Literal["DAMAGE", "LOSS", "COUNT_CORRECTION"]
    delta_kg: Decimal = Field(max_digits=10, decimal_places=3, ge=-1000000, le=1000000)
    reason: str = Field(min_length=10, max_length=2000)


@router.post("/api/packer/lots/{lot_id}/stock-adjustments", status_code=201)
def adjust(
    lot_id: str,
    body: AdjustmentBody,
    db: DB,
    user: Annotated[object, Depends(require_roles("PACKER", "ADMIN"))],
    idempotency_key: Key = None,
):
    cached = idempotent_result(db, user, "STOCK_ADJUSTMENT", idempotency_key)
    if cached:
        return cached
    lot = own_stock(db, user, lot_id)
    assert_version(lot, body.expected_version)
    if lot.status not in {"RECEIVED", "PACKAGED", "APPROVED"}:
        raise HTTPException(
            409, "Tồn kho đang khóa theo trạng thái kiểm định/cách ly/thu hồi."
        )
    assert_not_blocked(db, lot)
    before = stock(db, lot)
    after = before + body.delta_kg
    if not body.delta_kg or after < 0:
        raise HTTPException(422, "Điều chỉnh phải khác 0 và không làm tồn kho âm.")
    if body.kind in {"DAMAGE", "LOSS"} and body.delta_kg >= 0:
        raise HTTPException(422, "Hư hỏng/hao hụt chỉ được giảm tồn.")
    if body.delta_kg > 0:
        if role_code(db, user) != "ADMIN" or lot.status not in {"RECEIVED", "PACKAGED"}:
            raise HTTPException(
                403, "Tăng tồn sau kiểm kê cần Admin, trước khi gửi QA."
            )
        inv = inventory_json(db, lot)
        capacity = (
            Decimal(str(inv["initialKg"]))
            - Decimal(str(inv["usedKg"]))
            - Decimal(str(inv["dispatchedKg"]))
        )
        if after > capacity:
            raise HTTPException(
                422,
                "Tăng tồn vượt lượng nguồn gốc chưa sử dụng; cần phiếu nhập thực tế.",
            )
    incident = LotIncident(
        incident_id=uid("incident"),
        lot_id=lot_id,
        recorded_by_user_id=user.user_id,
        uom_id=lot.uom_id,
        incident_type=body.kind,
        affected_quantity=abs(body.delta_kg),
        occurred_at=utcnow(),
        description=body.reason,
        delta_kg=body.delta_kg,
        stock_before_kg=before,
        stock_after_kg=after,
    )
    db.add(incident)
    lot.available_kg = after
    lot.record_version += 1
    lot.updated_at = utcnow()
    add_event(
        db,
        lot,
        user,
        "STOCK_ADJUSTED",
        lot.storage_location or "",
        body.reason,
        facts={
            "incidentId": incident.incident_id,
            "beforeKg": str(before),
            "deltaKg": str(body.delta_kg),
            "afterKg": str(after),
            "kind": body.kind,
        },
    )
    audit(
        db,
        user,
        "STOCK_ADJUSTED",
        "HARVEST_LOT",
        lot_id,
        body.reason,
        old_value={"kg": str(before)},
        new_value={"kg": str(after), "deltaKg": str(body.delta_kg), "type": body.kind},
    )
    result = {"id": incident.incident_id, "lot": serialize_lot(db, lot)}
    save_idempotent(
        db, user, "STOCK_ADJUSTMENT", idempotency_key, incident.incident_id, result
    )
    db.commit()
    return result


class SubmitBody(VersionBody):
    qa_org_id: str | None = None
    note: str = Field(min_length=5, max_length=2000)


@router.post("/api/packer/lots/{lot_id}/submit-qa")
def submit_qa(
    lot_id: str, body: SubmitBody, db: DB, user: Packer, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "SUBMIT_QA", idempotency_key)
    if cached:
        return cached
    lot = own_stock(db, user, lot_id)
    assert_version(lot, body.expected_version)
    if lot.kind != "FINISHED" or lot.status not in {
        "PACKAGED",
        "QA_SUPPLEMENT",
        "REJECTED",
    }:
        raise HTTPException(
            409,
            "Chỉ gửi thành phẩm chưa gửi, cần bổ sung hoặc không đạt để tái kiểm định.",
        )
    assert_not_blocked(db, lot)
    requests = SCHEMA_TABLES["supplement_request"]
    if (
        lot.status == "QA_SUPPLEMENT"
        and db.execute(
            select(requests.c.request_id).where(
                requests.c.lot_id == lot_id, requests.c.status == "OPEN"
            )
        ).first()
    ):
        raise HTTPException(
            409, "Cần phản hồi đầy đủ yêu cầu bổ sung trước khi gửi lại QA."
        )
    dossier = db.query(TraceDossier).filter_by(lot_id=lot_id).one()
    latest = (
        db.query(TraceDossierVersion)
        .filter_by(dossier_id=dossier.dossier_id)
        .order_by(TraceDossierVersion.version_no.desc())
        .first()
    )
    old = lot.status
    if has_role(db,user,"QA"):
        # Existing explicitly delegated inspections remain supported; new UI defaults locally.
        lot.qa_org_id = choose_qa(db,body.qa_org_id or lot.qa_org_id or user.organization_id)
    else:
        lot.qa_org_id = choose_qa(db, body.qa_org_id or lot.qa_org_id)
    new = TraceDossierVersion(
        dossier_version_id=uid("dossier-version"),
        dossier_id=dossier.dossier_id,
        edited_by_user_id=user.user_id,
        version_no=latest.version_no + 1,
        content_json={
            **latest.content_json,
            "submissionNote": body.note,
            "availableKg": str(stock(db, lot)),
            "submittedAt": utcnow().isoformat(),
        },
        change_reason=body.note,
        created_at=utcnow(),
    )
    db.add(new)
    db.flush()
    from .quality import ensure_inspection

    ensure_inspection(db, lot, new)
    dossier.status = "PENDING_REVIEW"
    transition(lot, "QA_PENDING" if old == "PACKAGED" else "QA_RETEST_PENDING")
    add_history(db, lot, user, old, lot.status, body.note)
    add_event(
        db,
        lot,
        user,
        "QA_SUBMITTED",
        "",
        body.note,
        facts={
            "dossierVersionId": new.dossier_version_id,
            "qaOrganizationId": lot.qa_org_id,
        },
    )
    audit(db, user, "QA_SUBMITTED", "HARVEST_LOT", lot_id, body.note)
    result = {"lot": serialize_lot(db, lot), "versionId": new.dossier_version_id}
    save_idempotent(db, user, "SUBMIT_QA", idempotency_key, lot_id, result)
    db.commit()
    return result


@router.post("/api/qa/lots/{lot_id}/start-inspection")
def start_inspection(
    lot_id: str,
    body: VersionBody,
    db: DB,
    user: Annotated[object, Depends(require_roles("QA"))],
):
    lot = get_scoped_lot(db, user, lot_id)
    assert_version(lot, body.expected_version)
    if lot.status not in {"QA_PENDING", "QA_RETEST_PENDING"}:
        raise HTTPException(409, "Lô không trong hàng đợi kiểm định.")
    if lot.qa_org_id != user.organization_id:
        raise HTTPException(403,"Hồ sơ không thuộc đơn vị kiểm định hiện tại.")
    assert_not_blocked(db, lot)
    old = lot.status
    transition(lot, "QA_REVIEWING")
    add_history(db, lot, user, old, lot.status, "QA bắt đầu kiểm định")
    add_event(db, lot, user, "QA_STARTED", "", "QA bắt đầu kiểm định hồ sơ")
    audit(db, user, "QA_STARTED", "HARVEST_LOT", lot_id, "Bắt đầu kiểm định")
    db.commit()
    return {"lot": serialize_lot(db, lot)}


@router.post("/api/packer/summary")
async def summary(db: DB, user: Packer):
    from .ai import assist

    lots = (
        scoped_lots(db, user)
        .filter(HarvestLot.custodian_org_id == user.organization_id)
        .order_by(HarvestLot.created_at)
        .limit(100)
        .all()
    )
    facts = [
        {
            "id": l.lot_id,
            "status": l.status,
            "availableKg": float(stock(db, l)),
            "harvestDate": str(l.harvest_date),
            "receivedAt": inventory_json(db, l)["receivedAt"],
            "expiryDate": (l.packaging_json or {}).get("expiry_date"),
            "ruleCodes": [f["code"] for f in findings_for(db, l)],
        }
        for l in lots
    ]
    result = await assist(
        db,
        "Tổng hợp tồn kho, lô cần xử lý trước theo ngày nhập/hạn dùng đã khai báo, và các sai lệch cần đối chiếu. Không tự kết luận chất lượng hoặc tạo cảnh báo ngoài căn cứ.",
        {
            "lots": facts,
            "references": [{"id": l.lot_id, "type": "HARVEST_LOT"} for l in lots],
        },
        user.user_id,
    )
    audit(
        db,
        user,
        "PACKER_SUMMARY_REQUESTED",
        "ORGANIZATION",
        user.organization_id,
        "Tổng hợp kho",
        new_value={"analysis": result, "facts": facts},
    )
    db.commit()
    return {"analysis": result, "scopeLimit": 100}
