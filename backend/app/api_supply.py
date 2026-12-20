from __future__ import annotations
from .qr_links import published_qr_url

from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .api_common import (
    current_user,
    require_roles,
    get_scoped_lot,
    uid,
    audit,
    add_event,
    add_history,
    assert_version,
    serialize_lot,
    as_iso,
    idempotent_result,
    save_idempotent,
    scoped_areas,
    serialize_area,
    receipt_for,
    role_code,
)
from .database import get_db, utcnow
from .models import (
    HarvestLot,
    PlantingArea,
    LotHandover,
    LotTransformation,
    LotTransformationDetail,
    LotCultivationLog,
    BatchEdge,
    ProductRecall,
    RecallLot,
    StockDispatch,
    Organization,
    Notification,
    ProvinceBoundary,
    ChainOutbox,
    QRCode,
    TraceDossier,
    TraceDossierVersion,
    QAReview,
    QAInspection,
)
from .workflow import transition, stock, descendants
from .api_business import VersionBody, issue_local_qr
from .packer import (
    PackagingSpec,
    allocate_edges,
    assert_not_blocked,
    commercial_check,
    copy_evidence,
)
from .farming import VN, instant
from .facility import packing_release_reports, can_release_packed_lot
from datetime import datetime, timezone

router = APIRouter()
DB = Annotated[Session, Depends(get_db)]
Staff = Annotated[object, Depends(require_roles("FARMER", "PACKER", "QA", "ADMIN"))]
Packer = Annotated[object, Depends(require_roles("PACKER"))]
QAAdmin = Annotated[object, Depends(require_roles("QA", "ADMIN"))]
Key = Annotated[str | None, Header(alias="Idempotency-Key")]
Kg = Annotated[Decimal, Field(gt=0, le=1_000_000, max_digits=10, decimal_places=3)]


def release_packed_lot(db, lot, user):
    """Publish from received-material QA, without recording a second inspection."""
    if not can_release_packed_lot(db, lot):
        raise HTTPException(409, "Lô chưa đủ điều kiện kế thừa kiểm định đầu vào.")
    report_ids = packing_release_reports(db, lot)
    dossier = db.query(TraceDossier).filter_by(lot_id=lot.lot_id).one()
    version = db.query(TraceDossierVersion).filter_by(dossier_id=dossier.dossier_id).order_by(TraceDossierVersion.version_no.desc()).first()
    reason = "Phát hành thành phẩm sau đóng gói, kế thừa kết quả kiểm định đầu vào đã đạt."
    version = TraceDossierVersion(dossier_version_id=uid("dossier-version"), dossier_id=dossier.dossier_id,
        edited_by_user_id=user.user_id, version_no=version.version_no + 1,
        content_json={**version.content_json, "releaseBasis": "INPUT_QA", "inputReportIds": report_ids},
        change_reason=reason, created_at=utcnow())
    db.add(version)
    db.flush()
    # The evidence schema references a dossier review. Record the release basis
    # explicitly, rather than creating a finished-product inspection or test result.
    review = QAReview(review_id=uid("review"), dossier_version_id=version.dossier_version_id,
        reviewed_by_user_id=user.user_id, decision="INPUT_APPROVAL_INHERITED", reason=reason,
        reviewed_at=utcnow())
    db.add(review)
    for case in db.query(QAInspection).filter_by(lot_id=lot.lot_id, stage="FINISHED").filter(QAInspection.status.in_(["QUEUED", "DRAFT"])):
        case.status = "CANCELLED"
        case.record_version += 1
        case.updated_at = utcnow()
    old = lot.status
    transition(lot, "APPROVED")
    dossier.status = "APPROVED"
    db.flush()
    qr = issue_local_qr(db, lot, review)
    facts = {"inputReportIds": report_ids, "releaseReviewId": review.review_id}
    add_history(db, lot, user, old, lot.status, reason)
    add_event(db, lot, user, "PACKING_RELEASED", "", reason, facts=facts)
    audit(db, user, "PACKING_RELEASED", "HARVEST_LOT", lot.lot_id, reason, new_value=facts)
    add_event(db, lot, user, "QR_ISSUED", "", "Phát hành QR sau đóng gói", facts=facts)
    audit(db, user, "QR_ISSUED", "HARVEST_LOT", lot.lot_id, "Phát hành QR sau đóng gói")
    return qr


class InputLot(BaseModel):
    lot_id: str
    quantity_kg: Kg
    expected_version: int = Field(ge=1)
    grade: str | None = Field(default=None, min_length=1, max_length=100)


class OutputLot(BaseModel):
    code: str = Field(min_length=4, max_length=40, pattern=r"^[A-Za-z0-9-]+$")
    quantity_kg: Kg
    packaging: PackagingSpec | None = None


class TransformBody(BaseModel):
    inputs: list[InputLot] = Field(min_length=1, max_length=50)
    outputs: list[OutputLot] = Field(min_length=1, max_length=50)
    loss_kg: Decimal = Field(
        default=Decimal("0"), ge=0, max_digits=10, decimal_places=3
    )
    note: str = Field(min_length=5, max_length=1000)
    output_kind: Literal["RAW", "FINISHED"] = "RAW"
    require_finished_inspection: bool = False
    byproduct_kg: Decimal = Field(
        default=Decimal(0), ge=0, max_digits=10, decimal_places=3
    )
    byproduct_note: str | None = Field(default=None, min_length=5, max_length=1000)


class ReasonBody(VersionBody):
    reason: str = Field(min_length=5, max_length=2000)


class RecallBody(ReasonBody):
    action: Literal["QUARANTINED", "RECALLED"] = "RECALLED"


class DispatchBody(VersionBody):
    quantity_kg: Kg
    recipient_org_id: str
    dispatched_at: datetime | None = None
    note: str | None = Field(default=None, max_length=2000)


class BoundaryBody(BaseModel):
    geometry: dict
    source_url: str = Field(min_length=10, max_length=1000, pattern=r"^https://")
    license: str = Field(min_length=3, max_length=255)


@router.get("/api/lots/{lot_id}")
def lot_detail(lot_id: str, db: DB, user: Staff):
    lot = get_scoped_lot(db, user, lot_id)
    return {
        "lot": serialize_lot(db, lot),
        "availableKg": float(stock(db, lot)),
        "events": [
            {
                "id": r.event_id,
                "type": r.event_type,
                "status": r.status,
                "txHash": r.tx_hash,
            }
            for r in db.query(ChainOutbox)
            .filter_by(entity_id=lot_id)
            .order_by(ChainOutbox.created_at)
        ],
    }


@router.post("/api/lots/{lot_id}/reject-handover")
def reject_handover(
    lot_id: str, body: ReasonBody, db: DB, user: Packer, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "HANDOVER_REJECT", idempotency_key)
    if cached:
        return cached
    lot = get_scoped_lot(db, user, lot_id)
    assert_version(lot, body.expected_version)
    handover = (
        db.query(LotHandover)
        .filter_by(lot_id=lot_id, to_org_id=user.organization_id, status="PENDING")
        .first()
    )
    if lot.status != "HANDOVER_PENDING" or not handover:
        raise HTTPException(409, "Không có yêu cầu bàn giao đang chờ.")
    handover.status = "REJECTED"
    handover.response_note = body.reason
    old = lot.status
    if handover.source_lot_id:
        # Reservation is computed from PENDING/ACCEPTED handovers. Rejecting releases it
        # without granting the receiver write access to the farmer's original lot.
        lot.status = "CANCELLED"
        lot.record_version += 1
        lot.updated_at = utcnow()
    else:
        transition(lot, "CULTIVATING")
    add_history(db, lot, user, old, lot.status, body.reason, handover.handover_id)
    add_event(db, lot, user, "HANDOVER_REJECTED", "", body.reason)
    audit(db, user, "HANDOVER_REJECTED", "HARVEST_LOT", lot_id, body.reason)
    result = {"lot": serialize_lot(db, lot)}
    save_idempotent(db, user, "HANDOVER_REJECT", idempotency_key, lot_id, result)
    db.commit()
    return result


@router.post("/api/batches/transform", status_code=201)
def transform(body: TransformBody, db: DB, user: Packer, idempotency_key: Key = None):
    cached = idempotent_result(db, user, "TRANSFORM", idempotency_key)
    if cached:
        return cached
    if len({i.lot_id for i in body.inputs}) != len(body.inputs) or len(
        {o.code.upper() for o in body.outputs}
    ) != len(body.outputs):
        raise HTTPException(422, "Lô đầu vào hoặc mã đầu ra bị trùng.")
    total_in = sum((i.quantity_kg for i in body.inputs), Decimal(0))
    total_out = sum((o.quantity_kg for o in body.outputs), Decimal(0))
    if total_out + body.loss_kg + body.byproduct_kg != total_in:
        raise HTTPException(
            422, "Đầu vào phải bằng thành phẩm/nguyên liệu đầu ra + phụ phẩm + hao hụt."
        )
    if body.byproduct_kg and not body.byproduct_note:
        raise HTTPException(422, "Phụ phẩm cần ghi rõ loại và cách xử lý.")
    # Deterministic lock ordering prevents concurrent transforms/recalls deadlocking.
    parents = {}
    crop_ids = set()
    for item in sorted(body.inputs, key=lambda i: i.lot_id):
        lot = get_scoped_lot(db, user, item.lot_id)
        assert_version(lot, item.expected_version)
        if lot.status != "RECEIVED" or lot.custodian_org_id != user.organization_id:
            raise HTTPException(
                409, "Chỉ tách/gộp nguyên liệu đã tiếp nhận thuộc đơn vị hiện tại."
            )
        assert_not_blocked(db, lot)
        from .facility import assert_input_approved
        assert_input_approved(db, lot)
        if item.quantity_kg > stock(db, lot):
            raise HTTPException(422, "Khối lượng sử dụng vượt tồn kho.")
        parents[item.lot_id] = lot
        crop_ids.add(db.get(PlantingArea, lot.area_id).crop_type_id)
    if len(crop_ids) != 1:
        raise HTTPException(422, "Không được gộp các loại cây trồng khác nhau.")
    # Classification belongs to this transformation, under the same source locks.
    # Compute proposed grades first; persist them only with the whole transaction.
    effective_grades = {}
    for item in body.inputs:
        if item.grade is not None and not item.grade.strip():
            raise HTTPException(422, "Phân hạng nguyên liệu không được để trống.")
        effective_grades[item.lot_id] = (
            item.grade.strip() if item.grade is not None
            else parents[item.lot_id].quality_grade
        )
    grades = {g for g in effective_grades.values() if g}
    if body.output_kind == "FINISHED" and any(
        not g for g in effective_grades.values()
    ):
        raise HTTPException(
            422, "Cần phân loại tất cả lô nguyên liệu trước khi đóng gói thành phẩm."
        )
    if len(grades) > 1:
        raise HTTPException(
            422,
            "Nguyên liệu khác phân hạng phải được phân loại tương thích trước khi gộp.",
        )
    for output in body.outputs:
        if db.query(HarvestLot).filter_by(lot_code=output.code.upper()).first():
            raise HTTPException(409, "Mã lô đầu ra đã tồn tại.")
        if body.output_kind == "FINISHED":
            if (
                not output.packaging
                or output.packaging.unit_net_kg * output.packaging.unit_count
                != output.quantity_kg
            ):
                raise HTTPException(
                    422,
                    "Thành phẩm cần quy cách đầy đủ; khối lượng phải bằng tịnh mỗi đơn vị × số đơn vị.",
                )
            packed = output.packaging.packaged_at
            if packed.astimezone(VN).date() < max(
                p.harvest_date for p in parents.values()
            ):
                raise HTTPException(
                    422, "Ngày đóng gói phải từ ngày thu hoạch của mọi nguồn."
                )
            for parent in parents.values():
                received = receipt_for(db, parent.lot_id)
                if packed < instant(
                    received.received_at if received else parent.created_at
                ).replace(microsecond=0):
                    raise HTTPException(
                        422, "Không đóng gói trước khi nguyên liệu được nhập kho."
                    )
        elif output.packaging:
            raise HTTPException(
                422, "Quy cách đóng gói chỉ dùng cho đầu ra thành phẩm."
            )
    for item in body.inputs:
        parent = parents[item.lot_id]
        grade = effective_grades[item.lot_id]
        if grade != parent.quality_grade:
            before = parent.quality_grade
            parent.quality_grade = grade
            add_event(db, parent, user, "CLASSIFIED", parent.storage_location or "", body.note)
            audit(db, user, "CLASSIFIED", "HARVEST_LOT", parent.lot_id, body.note,
                  old_value={"grade": before}, new_value={"grade": grade})
    now, transformation_id = utcnow(), uid("transform")
    kind = (
        "PACKAGING"
        if body.output_kind == "FINISHED"
        else "MERGE"
        if len(body.inputs) > 1
        else "SPLIT"
    )
    db.add(
        LotTransformation(
            transformation_id=transformation_id,
            performed_by_user_id=user.user_id,
            transformation_type=kind,
            performed_at=now,
            note=body.note,
            loss_kg=body.loss_kg,
            byproduct_kg=body.byproduct_kg,
            byproduct_note=body.byproduct_note,
        )
    )
    db.flush()
    first = next(iter(parents.values()))
    children = []
    contributions = allocate_edges(body.inputs, body.outputs)
    for output, attribution in zip(body.outputs, contributions):
        specification_id = output.packaging.specification_id if output.packaging else None
        if specification_id:
            from .database import Base
            from sqlalchemy import select
            t = Base.metadata.tables["packaging_specification"]
            spec = db.execute(select(t).where(t.c.spec_id == specification_id)).mappings().first()
            if not spec or spec.status != "ACTIVE" or spec.net_kg != output.packaging.unit_net_kg or spec.name != output.packaging.specification:
                raise HTTPException(422, "Quy cách danh mục đã ngừng sử dụng hoặc không khớp khối lượng/tên.")
        child = HarvestLot(
            lot_id=uid("lot"),
            lot_code=output.code.upper(),
            area_id=first.area_id,
            season_id=first.season_id,
            created_by_user_id=user.user_id,
            uom_id=first.uom_id,
            harvest_date=max(p.harvest_date for p in parents.values()),
            harvest_quantity=output.quantity_kg,
            available_kg=output.quantity_kg,
            custodian_org_id=user.organization_id,
            kind="FINISHED" if body.output_kind == "FINISHED" else "DERIVED",
            status="PACKAGED" if body.output_kind == "FINISHED" else "RECEIVED",
            packaging_json=output.packaging.model_dump(mode="json")
            if output.packaging
            else None,
            packaging_spec_id=specification_id,
            storage_location=output.packaging.location
            if output.packaging
            else first.storage_location,
            quality_grade=output.packaging.grade
            if output.packaging
            else first.quality_grade,
            record_version=1,
            created_at=now,
            updated_at=now,
        )
        db.add(child)
        db.flush()
        for item in body.inputs:
            contribution = attribution.get(item.lot_id, Decimal(0))
            if contribution > 0:
                db.add(
                    BatchEdge(
                        edge_id=uid("edge"),
                        transformation_id=transformation_id,
                        parent_id=item.lot_id,
                        child_id=child.lot_id,
                        quantity_kg=contribution,
                    )
                )
        log_ids = {
            r.log_id
            for r in db.query(LotCultivationLog).filter(
                LotCultivationLog.lot_id.in_(parents)
            )
        }
        for log_id in log_ids:
            db.add(LotCultivationLog(lot_id=child.lot_id, log_id=log_id, linked_at=now))
        copy_evidence(db, list(parents), child, user, now)
        if output.packaging:
            dossier = TraceDossier(
                dossier_id=uid("dossier"),
                lot_id=child.lot_id,
                created_by_user_id=user.user_id,
                status="DRAFT",
                created_at=now,
            )
            db.add(dossier)
            db.flush()
            db.add(
                TraceDossierVersion(
                    dossier_version_id=uid("dossier-version"),
                    dossier_id=dossier.dossier_id,
                    edited_by_user_id=user.user_id,
                    version_no=1,
                    content_json={
                        "packaging": child.packaging_json,
                        "requiresFinishedInspection": body.require_finished_inspection,
                        "transformationId": transformation_id,
                        "inputs": [
                            {"lotId": i.lot_id, "kg": str(i.quantity_kg)}
                            for i in body.inputs
                        ],
                        "lossKg": str(body.loss_kg),
                        "byproductKg": str(body.byproduct_kg),
                        "byproductNote": body.byproduct_note,
                    },
                    change_reason=body.note,
                    created_at=now,
                )
            )
        db.add(
            LotTransformationDetail(
                detail_id=uid("td"),
                transformation_id=transformation_id,
                lot_id=child.lot_id,
                uom_id=child.uom_id,
                lot_role="OUTPUT",
                quantity=output.quantity_kg,
            )
        )
        add_event(
            db,
            child,
            user,
            kind,
            "",
            body.note,
            facts={
                "transformationId": transformation_id,
                "inputs": [
                    {
                        "lotId": i.lot_id,
                        "usedKg": str(i.quantity_kg),
                        "attributedKg": str(attribution.get(i.lot_id, 0)),
                    }
                    for i in body.inputs
                ],
                "lossKg": str(body.loss_kg),
                "byproductKg": str(body.byproduct_kg),
                "byproductNote": body.byproduct_note,
                "allocationMethod": "PROPORTIONAL_INTEGER_GRAMS",
            },
        )
        children.append(child)
    for item in body.inputs:
        parent = parents[item.lot_id]
        parent.available_kg = stock(db, parent) - item.quantity_kg
        old = parent.status
        if parent.available_kg == 0:
            transition(parent, "CONSUMED")
        else:
            parent.record_version += 1
            parent.updated_at = now
        db.add(
            LotTransformationDetail(
                detail_id=uid("td"),
                transformation_id=transformation_id,
                lot_id=parent.lot_id,
                uom_id=parent.uom_id,
                lot_role="INPUT",
                quantity=item.quantity_kg,
            )
        )
        add_history(db, parent, user, old, parent.status, body.note)
        add_event(
            db,
            parent,
            user,
            kind + "_INPUT",
            "",
            body.note,
            facts={
                "transformationId": transformation_id,
                "usedKg": str(item.quantity_kg),
            },
        )
    audit(db, user, kind, "LOT_TRANSFORMATION", transformation_id, body.note)
    if body.output_kind == "FINISHED" and not body.require_finished_inspection:
        db.flush()
        for child in children:
            release_packed_lot(db, child, user)
    result = {
        "id": transformation_id,
        "lots": [serialize_lot(db, c) for c in children],
        "lossKg": float(body.loss_kg),
        "byproductKg": float(body.byproduct_kg),
    }
    save_idempotent(db, user, "TRANSFORM", idempotency_key, transformation_id, result)
    db.commit()
    return result


@router.get("/api/lots/{lot_id}/genealogy")
def genealogy(lot_id: str, db: DB, user: Staff):
    get_scoped_lot(db, user, lot_id, lock=False)
    ids = descendants(db, lot_id) | descendants(db, lot_id, backwards=True)
    # Related records reveal only business provenance, never account/contact data.
    nodes = db.query(HarvestLot).filter(HarvestLot.lot_id.in_(ids)).all()
    edges = (
        db.query(BatchEdge)
        .filter(BatchEdge.parent_id.in_(ids), BatchEdge.child_id.in_(ids))
        .all()
    )
    return {
        "nodes": [
            {"id": n.lot_id, "code": n.lot_code, "status": n.status, "kind": n.kind}
            for n in nodes
        ],
        "edges": [
            {
                "parentId": e.parent_id,
                "childId": e.child_id,
                "quantityKg": float(e.quantity_kg),
            }
            for e in edges
        ],
    }


@router.post("/api/lots/{lot_id}/recall")
def recall(
    lot_id: str, body: RecallBody, db: DB, user: QAAdmin, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "RECALL", idempotency_key)
    if cached:
        return cached
    root = get_scoped_lot(db, user, lot_id)
    assert_version(root, body.expected_version)
    ids = descendants(db, lot_id)
    lots = (
        db.query(HarvestLot)
        .filter(HarvestLot.lot_id.in_(ids))
        .order_by(HarvestLot.lot_id)
        .populate_existing()
        .with_for_update()
        .all()
    )
    if role_code(db, user) != "ADMIN" and any(
        l.qa_org_id != user.organization_id and l.custodian_org_id != user.organization_id for l in lots
    ):
        raise HTTPException(
            403,
            "Chuỗi có lô ngoài quyền QA. Gửi đề xuất cách ly/thu hồi để Admin thực hiện.",
        )
    record = ProductRecall(
        recall_id=uid("recall"),
        root_lot_id=lot_id,
        actor_id=user.user_id,
        reason=body.reason,
        action=body.action,
        created_at=utcnow(),
    )
    db.add(record)
    db.flush()
    affected = []
    for lot in lots:
        if lot.status == "RECALLED" or lot.status == body.action:
            continue
        old = lot.status
        db.add(
            RecallLot(
                recall_id=record.recall_id, lot_id=lot.lot_id, previous_status=old
            )
        )
        transition(lot, body.action)
        add_history(db, lot, user, old, lot.status, body.reason)
        add_event(db, lot, user, body.action, "", body.reason)
        affected.append(lot.lot_code)
    if not affected:
        raise HTTPException(409, "Các lô liên quan đã ở trạng thái yêu cầu.")
    audit(db, user, body.action, "PRODUCT_RECALL", record.recall_id, body.reason)
    dispatches = db.query(StockDispatch).filter(StockDispatch.lot_id.in_(ids)).all()
    result = {
        "id": record.recall_id,
        "affectedCodes": affected,
        "dispatches": [
            {
                "id": d.dispatch_id,
                "lotId": d.lot_id,
                "recipientOrgId": d.recipient_org_id,
                "quantityKg": float(d.quantity_kg),
            }
            for d in dispatches
        ],
    }
    save_idempotent(db, user, "RECALL", idempotency_key, record.recall_id, result)
    db.commit()
    return result


@router.post("/api/lots/{lot_id}/dispatch", status_code=201)
def dispatch(
    lot_id: str, body: DispatchBody, db: DB, user: Packer, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "DISPATCH", idempotency_key)
    if cached:
        return cached
    lot = get_scoped_lot(db, user, lot_id)
    assert_version(lot, body.expected_version)
    if lot.status != "APPROVED" or lot.custodian_org_id != user.organization_id:
        raise HTTPException(
            409, "Chỉ xuất kho lô đủ điều kiện chất lượng thuộc đơn vị hiện tại."
        )
    commercial_check(db, lot)
    recipient = db.get(Organization, body.recipient_org_id)
    if not recipient or recipient.status != "ACTIVE":
        raise HTTPException(422, "Đơn vị nhận không hợp lệ.")
    if recipient.organization_id == user.organization_id:
        raise HTTPException(422, "Đơn vị nhận cần khác cơ sở xuất kho.")
    dispatched_at = body.dispatched_at or utcnow()
    if dispatched_at.utcoffset() is None or dispatched_at > utcnow():
        raise HTTPException(
            422, "Thời điểm xuất kho cần có múi giờ và không ở tương lai."
        )
    spec = lot.packaging_json or {}
    units = None
    if spec:
        if dispatched_at < datetime.fromisoformat(spec["packaged_at"]):
            raise HTTPException(422, "Không xuất kho trước lúc đóng gói.")
        count = body.quantity_kg / Decimal(spec["unit_net_kg"])
        if count != count.to_integral_value():
            raise HTTPException(
                422, "Khối lượng xuất phải tương ứng số đơn vị đóng gói nguyên."
            )
        units = int(count)
    if body.quantity_kg > stock(db, lot):
        raise HTTPException(422, "Không được xuất vượt tồn kho.")
    record = StockDispatch(
        dispatch_id=uid("dispatch"),
        lot_id=lot_id,
        actor_id=user.user_id,
        recipient_org_id=recipient.organization_id,
        quantity_kg=body.quantity_kg,
        created_at=utcnow(),
        dispatched_at=dispatched_at.astimezone(timezone.utc),
        note=body.note,
        unit_count=units,
    )
    db.add(record)
    lot.available_kg = stock(db, lot) - body.quantity_kg
    lot.record_version += 1
    lot.updated_at = utcnow()
    add_event(
        db,
        lot,
        user,
        "DISPATCHED",
        recipient.name,
        f"Xuất kho {body.quantity_kg} kg",
        facts={
            "dispatchId": record.dispatch_id,
            "recipientOrgId": recipient.organization_id,
            "quantityKg": str(body.quantity_kg),
            "unitCount": units,
            "dispatchedAt": dispatched_at.isoformat(),
        },
    )
    audit(db, user, "DISPATCHED", "HARVEST_LOT", lot_id, str(body.quantity_kg))
    result = {"id": record.dispatch_id, "lot": serialize_lot(db, lot)}
    save_idempotent(db, user, "DISPATCH", idempotency_key, record.dispatch_id, result)
    db.commit()
    return result


@router.post("/api/lots/{lot_id}/qr")
def issue_qr(lot_id: str, body: VersionBody, db: DB, user: Packer):
    lot = get_scoped_lot(db, user, lot_id)
    assert_version(lot, body.expected_version)
    if lot.custodian_org_id != user.organization_id:
        raise HTTPException(403, "Chỉ cơ sở đang giữ lô được phát hành QR.")
    if lot.status in {"PACKAGED", "QA_PENDING", "QA_REVIEWING"}:
        release_packed_lot(db, lot, user)
        db.flush()
    commercial_check(db, lot, require_qr=False)
    if lot.status != "APPROVED":
        raise HTTPException(409, "Lô chưa được QA phê duyệt.")
    qr = db.query(QRCode).filter_by(lot_id=lot_id).first()
    if not qr:
        dossier = db.query(TraceDossier).filter_by(lot_id=lot_id).one()
        version = (
            db.query(TraceDossierVersion)
            .filter_by(dossier_id=dossier.dossier_id)
            .order_by(TraceDossierVersion.version_no.desc())
            .first()
        )
        review = (
            db.query(QAReview)
            .filter(QAReview.dossier_version_id == version.dossier_version_id,
                QAReview.decision.in_(["APPROVED", "INPUT_APPROVAL_INHERITED"]))
            .first()
        )
        if not review:
            raise HTTPException(409, "Hồ sơ chưa có kết quả QA đạt.")
        qr = issue_local_qr(db, lot, review)
        add_event(db, lot, user, "QR_ISSUED", "", "Phát hành hồ sơ truy xuất")
    db.commit()
    return {
        "code": qr.batch_code,
        "url": published_qr_url(qr.canonical_uri, qr.batch_code),
        "imageUrl": f"/api/public/trace/{qr.batch_code}/qr.svg",
    }


@router.get("/api/notifications")
def notifications(
    db: DB,
    user: Annotated[object, Depends(current_user)],
    after: str | None = None,
    limit: int = Query(100, ge=1, le=200),
):
    query = db.query(Notification).filter_by(recipient_user_id=user.user_id)
    if after:
        cursor = db.get(Notification, after)
        if not cursor or cursor.recipient_user_id != user.user_id:
            raise HTTPException(404, "Cursor không hợp lệ.")
        from sqlalchemy import or_, and_

        query = query.filter(
            or_(
                Notification.created_at > cursor.created_at,
                and_(
                    Notification.created_at == cursor.created_at,
                    Notification.notification_id > after,
                ),
            )
        )
    rows = (
        query.order_by(Notification.created_at, Notification.notification_id)
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": r.notification_id,
                "type": r.notification_type,
                "title": r.title,
                "message": r.message,
                "entityId": r.entity_id,
                "deepLink": r.deep_link,
                "createdAt": as_iso(r.created_at),
                "readAt": as_iso(r.read_at),
            }
            for r in rows
        ],
        "cursor": rows[-1].notification_id if rows else after,
    }


@router.post("/api/notifications/{notification_id}/read")
def read_notification(
    notification_id: str, db: DB, user: Annotated[object, Depends(current_user)]
):
    row = (
        db.query(Notification)
        .filter_by(notification_id=notification_id, recipient_user_id=user.user_id)
        .first()
    )
    if not row:
        raise HTTPException(404, "Không tìm thấy thông báo.")
    row.read_at = row.read_at or utcnow()
    db.commit()
    return {"id": row.notification_id, "readAt": as_iso(row.read_at)}


@router.get("/api/geo/provinces")
def provinces(
    db: DB,
    _: Annotated[object, Depends(current_user)],
    q: str = Query("", max_length=100),
):
    from .provinces import PROVINCES, SOURCE

    records = {r.code: r for r in db.query(ProvinceBoundary)}
    return {
        "source": SOURCE,
        "items": [
            {
                "code": code,
                "name": name,
                "boundaryAvailable": bool(
                    records.get(code) and records[code].geometry_json
                ),
            }
            for code, name in PROVINCES.items()
            if q.casefold() in name.casefold()
        ],
    }


@router.get("/api/geo/provinces/{code}")
def province_detail(code: str, db: DB, _: Annotated[object, Depends(current_user)]):
    row = db.get(ProvinceBoundary, code)
    if not row:
        raise HTTPException(404, "Không tìm thấy tỉnh.")
    bounds = None
    if row.geometry_json:
        from shapely.geometry import shape

        bounds = list(shape(row.geometry_json).bounds)
    return {
        "code": row.code,
        "name": row.name,
        "geometry": row.geometry_json,
        "bounds": bounds,
        "source": row.source_url,
        "license": row.license,
        "referenceOnly": bool(row.source_url and "geoboundaries.org" in row.source_url),
        "attribution": "geoBoundaries / Wikimedia contributors"
        if row.source_url and "geoboundaries.org" in row.source_url
        else None,
        "status": "AVAILABLE" if bounds else "BOUNDARY_NOT_IMPORTED",
    }


@router.put("/api/admin/geo/provinces/{code}")
def import_boundary(
    code: str,
    body: BoundaryBody,
    db: DB,
    admin: Annotated[object, Depends(require_roles("ADMIN"))],
):
    from .provinces import PROVINCES
    from shapely.geometry import shape

    if code not in PROVINCES:
        raise HTTPException(422, "Mã tỉnh không hợp lệ.")
    try:
        polygon = shape(body.geometry)
        if (
            polygon.geom_type not in {"Polygon", "MultiPolygon"}
            or polygon.is_empty
            or not polygon.is_valid
        ):
            raise ValueError("Invalid boundary")
        minx, miny, maxx, maxy = polygon.bounds
        if not (100 <= minx < maxx <= 118 and 6 <= miny < maxy <= 25):
            raise ValueError("Outside Vietnam bounds")
    except Exception as exc:
        raise HTTPException(422, "Ranh giới tỉnh không hợp lệ trong WGS84.") from exc
    row = db.get(ProvinceBoundary, code)
    if not row:
        row = ProvinceBoundary(code=code, name=PROVINCES[code])
        db.add(row)
    row.geometry_json, row.source_url, row.license, row.imported_at = (
        body.geometry,
        body.source_url,
        body.license,
        utcnow(),
    )
    audit(
        db,
        admin,
        "PROVINCE_BOUNDARY_IMPORTED",
        "PROVINCE",
        code,
        body.source_url + "; " + body.license,
    )
    db.commit()
    return {"code": code, "bounds": list(polygon.bounds)}


@router.get("/api/geo/areas")
def geo_areas(
    db: DB,
    user: Staff,
    province_code: str | None = None,
    crop_type_id: str | None = None,
):
    query = scoped_areas(db, user)
    if province_code:
        query = query.filter(PlantingArea.province_code == province_code)
    if crop_type_id:
        query = query.filter(PlantingArea.crop_type_id == crop_type_id)
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": a.area_id,
                "geometry": a.boundary_geojson,
                "properties": serialize_area(db, a, user),
            }
            for a in query.limit(2000)
        ],
    }
