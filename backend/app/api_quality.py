"""Quality management over real Packer dossiers and Farmer provenance."""

from typing import Annotated, Literal
from datetime import date
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from .database import get_db, utcnow, SCHEMA_TABLES
from .api_common import (
    require_roles,
    role_code,
    has_role,
    scoped_lots,
    get_scoped_lot,
    assert_version,
    serialize_lot,
    as_iso,
    audit,
    add_event,
    add_history,
    uid,
    idempotent_result,
    save_idempotent,
)
from .api_business import VersionBody, issue_local_qr
from .models import (
    HarvestLot,
    QAInspection,
    QAInspectionReport,
    QAChecklist,
    QAChecklistItem,
    QAReview,
    QACheckResult,
    QARejection,
    TraceDossierVersion,
    UserAccount,
    Role,
    Organization,
    PlantingArea,
    CropSeason,
    CropType,
    BatchEdge,
    LotDocument,
    FileAsset,
    AuditLog,
    AIAnalysisRun,
    AIAlert,
    ProductRecall,
    RecallLot,
    StockDispatch,
)
from .quality import (
    QUEUE_STATES,
    latest_version,
    ensure_inspection,
    get_case,
    checklist_json,
    select_checklist,
    InspectionDraft,
    validate_observations,
    make_report,
    report_json,
    inspection_guard,
)
from .workflow import transition, descendants
from .packer import origin_lots, assert_not_blocked
from .api_packer import lot_projection, details as workflow_details
from .facility import raw_case_valid, ensure_input_inspection

router = APIRouter(tags=["Quality management"])
DB = Annotated[Session, Depends(get_db)]
QA = Annotated[object, Depends(require_roles("QA"))]
Staff = Annotated[object, Depends(require_roles("QA", "ADMIN"))]
Reader = Annotated[object, Depends(require_roles("PACKER", "QA", "ADMIN"))]
Key = Annotated[str | None, Header(alias="Idempotency-Key")]


class QualityBody(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class InputRequestBody(VersionBody):
    reason: str = Field(min_length=5,max_length=1000)


@router.post("/api/qa/lots/{lot_id}/input-inspection",status_code=201)
def request_input(lot_id:str,body:InputRequestBody,db:DB,
                  user:Annotated[object,Depends(require_roles("PACKER","QA"))],idempotency_key:Key=None):
    cached=idempotent_result(db,user,"INPUT_QA_REQUEST",idempotency_key)
    if cached:return cached
    lot=get_scoped_lot(db,user,lot_id)
    assert_version(lot,body.expected_version)
    existing=db.query(QAInspection).filter_by(lot_id=lot_id,stage="INPUT").first()
    case=ensure_input_inspection(db,lot,user)
    if not existing:
        lot.record_version+=1;lot.updated_at=utcnow()
        audit(db,user,"INPUT_QA_REQUESTED","QA_INSPECTION",case.inspection_id,body.reason)
        add_event(db,lot,user,"INPUT_QA_REQUESTED","",body.reason,facts={"inspectionId":case.inspection_id})
    result={"request":case_json(db,lot,case)}
    save_idempotent(db,user,"INPUT_QA_REQUEST",idempotency_key,case.inspection_id,result)
    db.commit()
    return result


def case_json(db, lot, case=None):
    _, version = latest_version(db, lot)
    person = (
        db.get(UserAccount, case.assigned_to) if case and case.assigned_to else None
    )
    sender = (
        db.get(Organization, lot.custodian_org_id) if lot.custodian_org_id else None
    )
    return {
        "id": case.inspection_id if case else version.dossier_version_id,
        "stage": case.stage if case else "FINISHED",
        "lot": lot_projection(db, lot),
        "version": case.record_version if case else 0,
        "dossierVersionId": case.dossier_version_id
        if case
        else version.dossier_version_id,
        "priority": case.priority if case else "NORMAL",
        "status": case.status if case else "QUEUED",
        "submittedAt": as_iso(case.submitted_at if case else version.created_at),
        "acceptedAt": as_iso(case.accepted_at) if case else None,
        "assignedTo": case.assigned_to if case else None,
        "inspector": person.full_name if person else None,
        "sender": sender.name if sender else "Theo hồ sơ lịch sử",
        "checklistId": case.checklist_id if case else None,
        "retestHoldId": case.hold_recall_id if case else None,
        "draft": case.draft_json if case else None,
    }


def related_ids(db, user):
    direct = scoped_lots(db, user).all()
    ancestors = {i for l in direct for i in descendants(db, l.lot_id, backwards=True)}
    return ancestors | {i for root in ancestors for i in descendants(db, root)}


def trace_lot(db, user, lot_id):
    if lot_id not in related_ids(db, user):
        raise HTTPException(403, "Lô không thuộc chuỗi nguồn gốc được giao QA.")
    lot = db.get(HarvestLot, lot_id)
    if not lot:
        raise HTTPException(404, "Không tìm thấy lô.")
    return lot


@router.get("/api/qa/workspace")
def workspace(db: DB, user: Reader):
    lots = scoped_lots(db, user).all()
    ids = [l.lot_id for l in lots]
    cases = (
        db.query(QAInspection)
        .filter(QAInspection.lot_id.in_(ids))
        .order_by(QAInspection.submitted_at.desc())
        .all()
    )
    requests = []
    for case in cases:
        if case.stage == "INPUT" and case.status in {"QUEUED", "DRAFT"} and (role_code(db,user)=="ADMIN" or case.qa_org_id==user.organization_id):
            lot = next((l for l in lots if l.lot_id == case.lot_id), None)
            if lot and raw_case_valid(case, lot):
                requests.append(case_json(db, lot, case))
    for lot in lots:
        if role_code(db,user)!="ADMIN" and lot.qa_org_id != user.organization_id:
            continue
        if lot.status in QUEUE_STATES | {"QA_SUPPLEMENT", "QUARANTINED"}:
            try:
                _, v = latest_version(db, lot)
                case = next(
                    (c for c in cases if c.dossier_version_id == v.dossier_version_id),
                    None,
                )
                if lot.status == "QUARANTINED" and not (
                    case and case.hold_recall_id and case.status in {"QUEUED", "DRAFT"}
                ):
                    continue
                requests.append(case_json(db, lot, case))
            except HTTPException:
                continue
    users = db.query(UserAccount).filter(UserAccount.status == "ACTIVE")
    checks = db.query(QAChecklist)
    org_users = db.query(UserAccount.user_id)
    if role_code(db, user) != "ADMIN":
        users = users.filter(UserAccount.organization_id == user.organization_id)
        checks = checks.filter(
            or_(
                QAChecklist.organization_id.is_(None),
                QAChecklist.organization_id == user.organization_id,
            )
        )
        org_users = org_users.filter(
            UserAccount.organization_id == user.organization_id
        )
    reports = (
        db.query(QAInspectionReport)
        .filter(
            or_(
                QAInspectionReport.lot_id.in_(ids),
                QAInspectionReport.qa_org_id == user.organization_id,
            )
        )
        .order_by(QAInspectionReport.issued_at.desc())
        .all()
    )
    alerts = (
        db.query(AIAlert, AIAnalysisRun)
        .join(AIAnalysisRun)
        .filter(AIAnalysisRun.lot_id.in_(ids))
        .order_by(AIAlert.created_at.desc())
        .limit(500)
        .all()
    )
    return {
        "requests": requests,
        "lots": [lot_projection(db, l) for l in lots],
        "inspectors": [
            {"id": u.user_id, "name": u.full_name, "organizationId": u.organization_id}
            for u in users if has_role(db, u, "QA")
        ],
        "checklists": [
            checklist_json(db, c)
            for c in checks.order_by(QAChecklist.created_at.desc())
        ],
        "crops": [
            {"id": c.crop_type_id, "name": c.crop_name} for c in db.query(CropType)
        ],
        "reports": [report_json(db, r) for r in reports],
        "alerts": [
            {
                "id": a.alert_id,
                "lotId": run.lot_id,
                "type": a.alert_type,
                "source": "RULES",
                "method": a.method_version,
                "reason": a.description,
                "evidence": a.evidence_json,
                "action": a.recommended_action,
                "status": a.status,
                "reviewedBy": a.reviewed_by,
                "reviewNote": a.review_note,
                "reviewedAt": as_iso(a.reviewed_at),
            }
            for a, run in alerts
        ],
        "history": [
            {
                "id": a.audit_id,
                "action": a.action_type,
                "recordId": a.record_id,
                "reason": a.reason,
                "date": as_iso(a.created_at),
            }
            for a in db.query(AuditLog)
            .filter(AuditLog.actor_user_id.in_(org_users))
            .order_by(AuditLog.created_at.desc())
            .limit(500)
        ],
        "organizationId": user.organization_id,
        "isAdmin": role_code(db, user) == "ADMIN",
        "generatedAt": as_iso(utcnow()),
    }


@router.get("/api/qa/lots/{lot_id}/dossier")
def dossier(lot_id: str, db: DB, user: Reader):
    lot = get_scoped_lot(db, user, lot_id)
    data = workflow_details(lot_id, db, user)
    roots = origin_lots(db, lot)
    areas = {l.area_id: db.get(PlantingArea, l.area_id) for l in roots}
    cases = (
        db.query(QAInspection)
        .filter_by(lot_id=lot_id)
        .order_by(QAInspection.submitted_at.desc())
        .all()
    )
    report_rows = (
        db.query(QAInspectionReport)
        .filter_by(lot_id=lot_id)
        .order_by(QAInspectionReport.issued_at.desc())
        .all()
    )
    return {
        **data,
        "areas": [
            {
                "id": a.area_id,
                "name": a.area_name,
                "provinceCode": a.province_code,
                "geometry": a.boundary_geojson,
                "hectares": float(a.area_size),
            }
            for a in areas.values()
        ],
        "harvests": [
            {
                "id": l.lot_id,
                "code": l.lot_code,
                "kind": l.kind,
                "harvestDate": str(l.harvest_date),
                "kg": float(l.harvest_quantity),
                "seasonId": l.season_id,
                "status": l.status,
            }
            for l in roots
            if l.kind == "HARVEST"
        ],
        "cases": [case_json(db, lot, c) for c in cases if role_code(db,user)=="ADMIN" or c.qa_org_id==user.organization_id],
        "reports": [report_json(db, r) for r in report_rows],
        "legacyReviews": data["reviews"],
    }


@router.get("/api/qa/trace/{lot_id}")
def genealogy(lot_id: str, db: DB, user: Reader):
    root = trace_lot(db, user, lot_id)
    root = (
        db.query(HarvestLot)
        .filter_by(lot_id=lot_id)
        .populate_existing()
        .with_for_update()
        .one()
    )
    up, down = descendants(db, lot_id, backwards=True), descendants(db, lot_id)
    ids = up | down
    lots = db.query(HarvestLot).filter(HarvestLot.lot_id.in_(ids)).all()
    return {
        "rootId": root.lot_id,
        "upstreamIds": sorted(up),
        "downstreamIds": sorted(down),
        "nodes": [
            {
                "id": l.lot_id,
                "code": l.lot_code,
                "kind": l.kind,
                "status": l.status,
                "kg": float(l.harvest_quantity),
                "areaId": l.area_id,
                "area": db.get(PlantingArea, l.area_id).area_name,
                "seasonId": l.season_id,
                "season": db.get(CropSeason, l.season_id).season_name,
                "canInspect": role_code(db, user) == "ADMIN"
                or l.qa_org_id == user.organization_id,
                "version": l.record_version,
            }
            for l in lots
        ],
        "edges": [
            {"from": e.parent_id, "to": e.child_id, "kg": float(e.quantity_kg)}
            for e in db.query(BatchEdge).filter(
                BatchEdge.parent_id.in_(ids), BatchEdge.child_id.in_(ids)
            )
        ],
        "areas": [
            {"id": a.area_id, "name": a.area_name, "geometry": a.boundary_geojson}
            for a in db.query(PlantingArea).filter(
                PlantingArea.area_id.in_({l.area_id for l in lots})
            )
        ],
    }


class AcceptBody(QualityBody):
    expected_version: int = Field(ge=0)
    assignee_id: str | None = None
    checklist_id: str | None = None
    priority: Literal["LOW", "NORMAL", "HIGH", "URGENT"] = "NORMAL"
    reason: str = Field(min_length=5, max_length=1000)


@router.post("/api/qa/requests/{case_id}/accept")
def accept(case_id: str, body: AcceptBody, db: DB, user: Staff):
    existing = db.get(QAInspection, case_id)
    case, lot = get_case(db, user, case_id)
    if (existing.record_version if existing else 0) != body.expected_version:
        raise HTTPException(409, "Yêu cầu đã được xử lý; hãy tải lại.")
    if case.status not in {"QUEUED", "DRAFT"} or (
        lot.status not in QUEUE_STATES
        and not raw_case_valid(case, lot)
        and not (case.hold_recall_id and lot.status == "QUARANTINED")
    ):
        raise HTTPException(
            409, "Yêu cầu không thể tiếp nhận/phân công ở trạng thái này."
        )
    if (
        case.assigned_to
        and case.assigned_to != user.user_id
        and role_code(db, user) != "ADMIN"
    ):
        raise HTTPException(403, "Chỉ người phụ trách hoặc Admin được phân công lại.")
    assignee = db.get(UserAccount, body.assignee_id or user.user_id)
    if (
        not assignee
        or assignee.status != "ACTIVE"
        or not has_role(db, assignee, "QA")
        or assignee.organization_id != case.qa_org_id
    ):
        raise HTTPException(
            422, "Người kiểm định phải là QA đang hoạt động cùng đơn vị được giao."
        )
    if (
        body.checklist_id
        and case.checklist_id
        and case.checklist_id != body.checklist_id
        and case.draft_json
    ):
        raise HTTPException(
            409, "Đã có nháp, không đổi checklist âm thầm. Tạo lượt tái kiểm định mới."
        )
    checklist = select_checklist(db, lot, body.checklist_id or case.checklist_id)
    if not case.checklist_id and checklist.status != "ACTIVE":
        raise HTTPException(
            422, "Lượt kiểm định mới phải chọn checklist đang hoạt động."
        )
    case.assigned_to, case.checklist_id = assignee.user_id, checklist.checklist_id
    case.priority, case.status = body.priority, "DRAFT"
    case.accepted_at = case.accepted_at or utcnow()
    case.record_version += 1
    case.updated_at = utcnow()
    if lot.status != "QA_REVIEWING" and not case.hold_recall_id and case.stage != "INPUT":
        old = lot.status
        transition(lot, "QA_REVIEWING")
        add_history(db, lot, user, old, lot.status, body.reason)
    add_event(
        db,
        lot,
        user,
        "QA_ASSIGNED",
        "",
        body.reason,
        facts={
            "inspectionId": case.inspection_id,
            "assignedTo": assignee.user_id,
            "checklistId": checklist.checklist_id,
            "priority": case.priority,
        },
    )
    audit(db, user, "QA_ASSIGNED", "QA_INSPECTION", case_id, body.reason)
    db.commit()
    return {"request": case_json(db, lot, case)}


class DraftBody(QualityBody):
    expected_version: int = Field(ge=1)
    draft: InspectionDraft


@router.put("/api/qa/requests/{case_id}/draft")
def save_draft(case_id: str, body: DraftBody, db: DB, user: QA):
    case, lot = get_case(db, user, case_id, edit=True)
    assert_version(case, body.expected_version)
    validate_observations(db, case, lot, body.draft)
    case.draft_json = body.draft.model_dump(mode="json")
    case.record_version += 1
    case.updated_at = utcnow()
    audit(
        db,
        user,
        "QA_DRAFT_SAVED",
        "QA_INSPECTION",
        case_id,
        "Lưu nháp; chưa ban hành kết quả",
    )
    db.commit()
    return {"request": case_json(db, lot, case)}


class DecisionBody(QualityBody):
    release_hold: bool = False
    expected_version: int = Field(ge=1)
    expected_lot_version: int = Field(ge=1)
    decision: Literal["APPROVED", "REJECTED", "SUPPLEMENT", "RETEST"]
    reason: str = Field(min_length=10, max_length=2000)


@router.post("/api/qa/requests/{case_id}/decisions", status_code=201)
def decide(
    case_id: str, body: DecisionBody, db: DB, user: QA, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "QA_DECISION", idempotency_key)
    if cached:
        return cached
    case, lot = get_case(db, user, case_id, edit=True)
    assert_version(case, body.expected_version)
    assert_version(lot, body.expected_lot_version)
    inspection_guard(db, case, lot)
    if case.hold_recall_id and body.decision == "APPROVED" and not body.release_hold:
        raise HTTPException(
            422, "Cần xác nhận rõ mở khóa cách ly sau tái kiểm định đạt."
        )
    if body.decision == "APPROVED":
        requests = SCHEMA_TABLES["supplement_request"]
        if db.execute(
            select(requests.c.request_id).where(
                requests.c.lot_id == lot.lot_id, requests.c.status == "OPEN"
            )
        ).first():
            raise HTTPException(
                409, "Còn yêu cầu bổ sung chưa phản hồi; không phê duyệt."
            )
    draft = InspectionDraft.model_validate(case.draft_json or {})
    snapshot = validate_observations(db, case, lot, draft, decision=body.decision)
    snapshot["dossierVersionId"] = case.dossier_version_id
    snapshot["stage"] = case.stage
    if case.stage == "INPUT":
        if body.decision not in {"APPROVED", "REJECTED"} or body.release_hold:
            raise HTTPException(422, "Kiểm định đầu vào cần kết quả đạt hoặc không đạt; dùng lượt tái kiểm định để đánh giá lại.")
        case.status = "ISSUED"
        case.record_version += 1
        case.updated_at = utcnow()
        lot.record_version += 1
        lot.updated_at = utcnow()
        report = make_report(db,user,lot,body.decision,body.reason,snapshot,case=case)
        add_history(db,lot,user,lot.status,lot.status,body.reason)
        add_event(db,lot,user,"INPUT_QA_"+body.decision,"",body.reason,
            facts={"inspectionId":case.inspection_id,"reportId":report.report_id,"inspectionSnapshot":snapshot})
        audit(db,user,"INPUT_QA_"+body.decision,"QA_INSPECTION_REPORT",report.report_id,body.reason)
        result={"lot":serialize_lot(db,lot),"report":report_json(db,report)}
        save_idempotent(db,user,"QA_DECISION",idempotency_key,report.report_id,result)
        db.commit()
        return result
    review_id = None
    old = lot.status
    if body.decision in {"APPROVED", "REJECTED"}:
        review = QAReview(
            review_id=uid("review"),
            dossier_version_id=case.dossier_version_id,
            checklist_id=case.checklist_id,
            reviewed_by_user_id=user.user_id,
            decision=body.decision,
            reason=body.reason,
            reviewed_at=utcnow(),
        )
        db.add(review)
        db.flush()
        review_id = review.review_id
        by_item = {}
        for sample in draft.samples:
            for result in sample.results:
                by_item.setdefault(result.item_id, []).append(
                    {
                        "sampleCode": sample.code,
                        "sampledOn": str(sample.sampled_on),
                        **result.model_dump(mode="json"),
                    }
                )
        for item_id, values in by_item.items():
            verdict = (
                "FAIL"
                if any(v["assessment"] == "FAIL" for v in values)
                else "PASS"
                if all(v["assessment"] == "PASS" for v in values)
                else "NOT_APPLICABLE"
            )
            db.add(
                QACheckResult(
                    result_id=uid("check-result"),
                    review_id=review_id,
                    item_id=item_id,
                    result=verdict,
                    note=body.reason,
                    checked_at=utcnow(),
                    measurement_json={"samples": values},
                )
            )
        dossier_row, _ = latest_version(db, lot)
        dossier_row.status = body.decision
        if case.hold_recall_id and body.decision == "REJECTED":
            lot.record_version += 1
            lot.updated_at = utcnow()
        else:
            if case.hold_recall_id:
                # Explicit release of this reinspection hold, never a recall or ancestor hold.
                lot.status = "QA_REVIEWING"
                snapshot["releasedRecallId"] = case.hold_recall_id
            transition(lot, body.decision)
        if body.decision == "APPROVED":
            from .models import QRCode

            existing_qr = db.query(QRCode).filter_by(lot_id=lot.lot_id).first()
            if existing_qr and not existing_qr.status.startswith("ACTIVE"):
                raise HTTPException(
                    409,
                    "QR đã bị khóa riêng; kết quả tái kiểm định không tự kích hoạt lại QR đó.",
                )
            if not existing_qr:
                issue_local_qr(db, lot, review)
        else:
            db.add(
                QARejection(
                    rejection_id=uid("rejection"),
                    review_id=review_id,
                    violation_detail=body.reason,
                    status="OPEN",
                    created_at=utcnow(),
                )
            )
    elif body.decision == "SUPPLEMENT":
        if not lot.custodian_org_id:
            raise HTTPException(422, "Chưa có cơ sở Packer nhận yêu cầu bổ sung.")
        table = SCHEMA_TABLES["supplement_request"]
        request_id = uid("supplement")
        db.execute(
            table.insert().values(
                request_id=request_id,
                lot_id=lot.lot_id,
                requested_by_user_id=user.user_id,
                target_org_id=lot.custodian_org_id,
                request_content=body.reason,
                status="OPEN",
                created_at=utcnow(),
            )
        )
        snapshot["supplementRequestId"] = request_id
        if not case.hold_recall_id:
            transition(lot, "QA_SUPPLEMENT")
        else:
            lot.record_version += 1
            lot.updated_at = utcnow()
    else:
        new_case = create_retest(
            db, user, lot, body.reason, hold_id=case.hold_recall_id
        )
        snapshot["newInspectionId"] = new_case.inspection_id
    case.status = (
        "DRAFT" if case.hold_recall_id and body.decision == "SUPPLEMENT" else "ISSUED"
    )
    case.record_version += 1
    case.updated_at = utcnow()
    report = make_report(
        db,
        user,
        lot,
        body.decision,
        body.reason,
        snapshot,
        case=case,
        review_id=review_id,
    )
    add_history(db, lot, user, old, lot.status, body.reason)
    add_event(
        db,
        lot,
        user,
        "QA_" + body.decision,
        "",
        body.reason,
        facts={
            "reportId": report.report_id,
            "inspectionId": case.inspection_id,
            "dossierVersionId": case.dossier_version_id,
            "reviewId": review_id,
            "inspectionSnapshot": snapshot,
        },
    )
    audit(
        db,
        user,
        "QA_" + body.decision,
        "QA_INSPECTION_REPORT",
        report.report_id,
        body.reason,
    )
    if body.decision == "APPROVED":
        if case.hold_recall_id:
            add_event(
                db,
                lot,
                user,
                "QUARANTINE_RELEASED",
                "",
                body.reason,
                facts={
                    "reportId": report.report_id,
                    "holdRecallId": case.hold_recall_id,
                },
            )
        add_event(
            db,
            lot,
            user,
            "QR_REVALIDATED" if case.hold_recall_id else "QR_ISSUED",
            "",
            "QR tiếp tục liên kết đúng lô sau kết quả QA",
            facts={"reviewId": review_id, "reportId": report.report_id},
        )
    result = {"lot": serialize_lot(db, lot), "report": report_json(db, report)}
    save_idempotent(db, user, "QA_DECISION", idempotency_key, report.report_id, result)
    db.commit()
    return result


def create_retest(db, user, lot, reason, hold_id=None):
    dossier_row, previous = latest_version(db, lot)
    new = TraceDossierVersion(
        dossier_version_id=uid("dossier-version"),
        dossier_id=dossier_row.dossier_id,
        edited_by_user_id=user.user_id,
        version_no=previous.version_no + 1,
        content_json={
            **previous.content_json,
            "retestReason": reason,
            "previousVersionId": previous.dossier_version_id,
        },
        change_reason=reason,
        created_at=utcnow(),
    )
    db.add(new)
    db.flush()
    dossier_row.status = "PENDING_REVIEW"
    from .packer import is_finished
    input_stage = not is_finished(db, lot) and lot.status == "RECEIVED"
    if not hold_id and not input_stage:
        transition(lot, "QA_RETEST_PENDING")
    case = ensure_inspection(db, lot, new)
    if input_stage:
        case.stage = "INPUT"
        lot.record_version += 1
        lot.updated_at = utcnow()
    case.hold_recall_id = hold_id
    return case


class ReasonBody(VersionBody):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=10, max_length=2000)


@router.post("/api/qa/lots/{lot_id}/retest", status_code=201)
def retest(
    lot_id: str, body: ReasonBody, db: DB, user: QA, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "QA_RETEST", idempotency_key)
    if cached:
        return cached
    lot = get_scoped_lot(db, user, lot_id)
    assert_version(lot, body.expected_version)
    from .packer import is_finished
    if lot.status == "RECEIVED" and not is_finished(db, lot):
        previous = db.query(QAInspection).filter_by(lot_id=lot_id,stage="INPUT").order_by(QAInspection.submitted_at.desc()).first()
        if not previous or previous.status != "ISSUED" or previous.qa_org_id != user.organization_id:
            raise HTTPException(409, "Cần kết quả đầu vào đã ban hành tại cơ sở trước khi tái kiểm định.")
        if descendants(db,lot_id) != {lot_id} and previous:
            # Changing an approval after consumption needs containment of its descendants.
            raise HTTPException(409, "Nguyên liệu đã có lô dẫn xuất; cần cách ly phạm vi liên quan trước.")
        assert_not_blocked(db,lot)
        case = create_retest(db,user,lot,body.reason)
        audit(db,user,"INPUT_QA_RETEST","QA_INSPECTION",case.inspection_id,body.reason)
        add_event(db,lot,user,"INPUT_QA_RETEST","",body.reason,facts={"inspectionId":case.inspection_id})
        result={"request":case_json(db,lot,case)}
        save_idempotent(db,user,"QA_RETEST",idempotency_key,case.inspection_id,result)
        db.commit()
        return result
    if lot.status not in {"REJECTED", "APPROVED", "QUARANTINED"}:
        raise HTTPException(
            409,
            "Chỉ mở lượt tái kiểm định sau kết quả đã ban hành. Trong hàng đợi, dùng quyết định tái kiểm định.",
        )
    if lot.qa_org_id != user.organization_id:
        raise HTTPException(403,"Chỉ tái kiểm định hồ sơ được giao cho đơn vị hiện tại.")
    old = lot.status
    hold_id = None
    if old == "QUARANTINED":
        previous = (
            db.query(QAInspection)
            .filter_by(lot_id=lot_id)
            .order_by(QAInspection.submitted_at.desc())
            .first()
        )
        if not previous or not previous.hold_recall_id or previous.status != "ISSUED":
            raise HTTPException(
                409,
                "Cách ly không xuất phát từ lượt tái kiểm định đã kết thúc. Không tự mở khóa cách ly/thu hồi khác.",
            )
        inspection_guard(db, previous, lot)
        hold_id = previous.hold_recall_id
    else:
        assert_not_blocked(db, lot)
    if old == "APPROVED":
        if descendants(db, lot_id) != {lot_id}:
            raise HTTPException(
                409,
                "Lô có hậu duệ cần xử lý toàn bộ phạm vi qua Cách ly & thu hồi trước.",
            )
        hold_id = uid("recall")
        db.add(
            ProductRecall(
                recall_id=hold_id,
                root_lot_id=lot_id,
                actor_id=user.user_id,
                reason=body.reason,
                action="QUARANTINED",
                created_at=utcnow(),
            )
        )
        db.flush()
        db.add(RecallLot(recall_id=hold_id, lot_id=lot_id, previous_status=old))
        transition(lot, "QUARANTINED")
        add_event(
            db,
            lot,
            user,
            "QUARANTINED",
            "",
            body.reason,
            facts={"holdRecallId": hold_id, "purpose": "REINSPECTION"},
        )
    case = create_retest(db, user, lot, body.reason, hold_id=hold_id)
    report = make_report(
        db, user, lot, "RETEST", body.reason, {"newInspectionId": case.inspection_id}
    )
    add_history(db, lot, user, old, lot.status, body.reason)
    add_event(
        db,
        lot,
        user,
        "QA_RETEST",
        "",
        body.reason,
        facts={"reportId": report.report_id, "inspectionId": case.inspection_id},
    )
    audit(db, user, "QA_RETEST", "HARVEST_LOT", lot_id, body.reason)
    result = {"request": case_json(db, lot, case)}
    save_idempotent(db, user, "QA_RETEST", idempotency_key, case.inspection_id, result)
    db.commit()
    return result


class AmendmentBody(QualityBody):
    reason: str = Field(min_length=10, max_length=2000)
    correction: str = Field(min_length=10, max_length=4000)


@router.post("/api/qa/reports/{report_id}/amendments", status_code=201)
def amend(
    report_id: str, body: AmendmentBody, db: DB, user: QA, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "QA_AMENDMENT", idempotency_key)
    if cached:
        return cached
    original = db.get(QAInspectionReport, report_id)
    if not original:
        raise HTTPException(404, "Không tìm thấy kết quả.")
    lot = get_scoped_lot(db, user, original.lot_id)
    if original.qa_org_id != user.organization_id:
        raise HTTPException(403, "Không hiệu chỉnh kết quả của đơn vị QA khác.")
    report = make_report(
        db,
        user,
        lot,
        "AMENDMENT",
        body.reason,
        {
            "correction": body.correction,
            "originalDecision": original.decision,
            "meaning": "Bổ sung/đính chính nhận xét, không thay kết luận hoặc số liệu gốc; thay kết luận cần tái kiểm định.",
        },
        corrects=report_id,
        stage=original.stage,
    )
    add_event(
        db,
        lot,
        user,
        "QA_AMENDMENT",
        "",
        body.reason,
        facts={
            "reportId": report.report_id,
            "correctsReportId": report_id,
            "correction": body.correction,
        },
    )
    audit(
        db, user, "QA_AMENDMENT", "QA_INSPECTION_REPORT", report.report_id, body.reason
    )
    result = {"report": report_json(db, report)}
    save_idempotent(db, user, "QA_AMENDMENT", idempotency_key, report.report_id, result)
    db.commit()
    return result


class ContainmentBody(ReasonBody):
    action: Literal["QUARANTINED", "RECALLED"]
    mode: Literal["PROPOSE", "EXECUTE"] = "PROPOSE"
    proposal_id: str | None = None


@router.post("/api/qa/trace/{lot_id}/containment", status_code=201)
def contain(
    lot_id: str, body: ContainmentBody, db: DB, user: Staff, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "QA_CONTAINMENT", idempotency_key)
    if cached:
        return cached
    root = trace_lot(db, user, lot_id)
    assert_version(root, body.expected_version)
    affected_ids = descendants(db, lot_id)
    if body.mode == "EXECUTE":
        affected = (
            db.query(HarvestLot).filter(HarvestLot.lot_id.in_(affected_ids)).all()
        )
        if role_code(db, user) != "ADMIN" and any(
            l.qa_org_id != user.organization_id and l.custodian_org_id != user.organization_id for l in affected
        ):
            raise HTTPException(
                403,
                "Chuỗi có lô ngoài quyền quyết định của QA này. Gửi đề xuất để Admin thực hiện.",
            )
        if body.proposal_id:
            p = db.get(QAInspectionReport, body.proposal_id)
            if not p or p.lot_id != lot_id or p.decision != "PROPOSE_" + body.action:
                raise HTTPException(422, "Đề xuất không khớp lô và hành động.")
    report = make_report(
        db,
        user,
        root,
        ("PROPOSE_" if body.mode == "PROPOSE" else "") + body.action,
        body.reason,
        {
            "affectedLotIds": sorted(affected_ids),
            "proposalId": body.proposal_id,
            "mode": body.mode,
            "action": body.action,
        },
    )
    if body.mode == "EXECUTE":
        now = utcnow()
        record = ProductRecall(
            recall_id=uid("recall"),
            root_lot_id=lot_id,
            actor_id=user.user_id,
            reason=body.reason,
            action=body.action,
            created_at=now,
        )
        db.add(record)
        db.flush()
        changed = []
        for lot in (
            db.query(HarvestLot)
            .filter(HarvestLot.lot_id.in_(affected_ids))
            .order_by(HarvestLot.lot_id)
            .with_for_update()
        ):
            if lot.status in {body.action, "RECALLED"}:
                continue
            old = lot.status
            db.add(
                RecallLot(
                    recall_id=record.recall_id, lot_id=lot.lot_id, previous_status=old
                )
            )
            transition(lot, body.action)
            add_history(db, lot, user, old, lot.status, body.reason)
            add_event(
                db,
                lot,
                user,
                body.action,
                "",
                body.reason,
                facts={"reportId": report.report_id, "recallId": record.recall_id},
            )
            changed.append(lot.lot_id)
        if not changed:
            raise HTTPException(409, "Tất cả lô liên quan đã ở trạng thái yêu cầu.")
    else:
        add_event(
            db,
            root,
            user,
            "QA_CONTAINMENT_PROPOSED",
            "",
            body.reason,
            facts={
                "reportId": report.report_id,
                "action": body.action,
                "affectedLotIds": sorted(affected_ids),
            },
        )
    audit(
        db, user, report.decision, "QA_INSPECTION_REPORT", report.report_id, body.reason
    )
    result = {
        "report": report_json(db, report),
        "affectedLotIds": sorted(affected_ids),
        "dispatches": [
            {
                "lotId": d.lot_id,
                "recipient": db.get(Organization, d.recipient_org_id).name,
                "kg": float(d.quantity_kg),
            }
            for d in db.query(StockDispatch).filter(
                StockDispatch.lot_id.in_(affected_ids)
            )
        ],
    }
    save_idempotent(
        db, user, "QA_CONTAINMENT", idempotency_key, report.report_id, result
    )
    db.commit()
    return result


class CriterionBody(QualityBody):
    text: str = Field(min_length=3, max_length=255)
    required: bool = True
    kind: Literal["DOCUMENT", "MEASUREMENT"] = "DOCUMENT"
    method: str = Field(default="", max_length=1000)
    threshold: str = Field(default="", max_length=1000)
    unit: str = Field(default="", max_length=100)
    reference: str = Field(default="", max_length=1000)


class StandardBody(QualityBody):
    crop_type_id: str
    name: str = Field(min_length=3, max_length=255)
    source: str = Field(min_length=5, max_length=1000)
    criteria: list[CriterionBody] = Field(min_length=1, max_length=50)


@router.post("/api/qa/checklists", status_code=201)
def create_standard(
    body: StandardBody, db: DB, user: Staff, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "QA_STANDARD", idempotency_key)
    if cached:
        return cached
    crop = (
        db.query(CropType)
        .filter_by(crop_type_id=body.crop_type_id)
        .with_for_update()
        .first()
    )
    if not crop:
        raise HTTPException(422, "Loại nông sản không tồn tại.")
    if any(
        c.kind == "MEASUREMENT" and not (c.method and c.threshold and c.unit)
        for c in body.criteria
    ):
        raise HTTPException(
            422,
            "Chỉ tiêu đo cần phương pháp, ngưỡng và đơn vị do người có quyền khai báo theo nguồn.",
        )
    previous = (
        db.query(QAChecklist)
        .filter_by(
            crop_type_id=body.crop_type_id,
            organization_id=user.organization_id,
            standard_name=body.name,
        )
        .order_by(QAChecklist.version_no.desc())
        .all()
    )
    for c in previous:
        if c.status == "ACTIVE":
            c.status = "RETIRED"
    row = QAChecklist(
        checklist_id=uid("checklist"),
        crop_type_id=body.crop_type_id,
        created_by_user_id=user.user_id,
        organization_id=user.organization_id,
        standard_name=body.name,
        standard_source=body.source,
        version_no=previous[0].version_no + 1 if previous else 1,
        status="ACTIVE",
        created_at=utcnow(),
        activated_at=utcnow(),
    )
    db.add(row)
    db.flush()
    for index, c in enumerate(body.criteria):
        db.add(
            QAChecklistItem(
                item_id=uid("criterion"),
                checklist_id=row.checklist_id,
                criterion_code=f"C{index + 1}",
                criterion_text=c.text,
                is_required=c.required,
                display_order=index,
                test_definition_json=c.model_dump(exclude={"text", "required"}),
            )
        )
    audit(
        db, user, "QA_STANDARD_CREATED", "QA_CHECKLIST", row.checklist_id, body.source
    )
    db.flush()
    result = {"checklist": checklist_json(db, row)}
    save_idempotent(db, user, "QA_STANDARD", idempotency_key, row.checklist_id, result)
    db.commit()
    return result


@router.get("/api/qa/certificates")
def certificates(db: DB, user: Reader):
    table = SCHEMA_TABLES["organization_certificate"]
    ids = [l.lot_id for l in scoped_lots(db, user)]
    users = db.query(UserAccount.user_id).filter_by(
        organization_id=user.organization_id
    )
    query = select(table)
    if role_code(db, user) != "ADMIN":
        query = query.where(
            or_(table.c.lot_id.in_(ids), table.c.uploaded_by_user_id.in_(users))
        )
    return {
        "items": [
            {
                **dict(r),
                "fileName": db.get(FileAsset, r.file_id).file_name,
                "organization": db.get(Organization, r.organization_id).name,
            }
            for r in db.execute(query).mappings()
        ]
    }


class ExternalCertificateBody(QualityBody):
    lot_id: str
    file_id: str
    number: str = Field(min_length=2, max_length=96)
    type: str = Field(min_length=3, max_length=255)
    issuer: str = Field(min_length=3, max_length=255)
    scope: str = Field(min_length=5, max_length=2000)
    issued_on: date
    valid_from: date
    valid_to: date


@router.post("/api/qa/external-certificates", status_code=201)
def record_certificate(
    body: ExternalCertificateBody, db: DB, user: QA, idempotency_key: Key = None
):
    cached = idempotent_result(db, user, "QA_CERTIFICATE", idempotency_key)
    if cached:
        return cached
    lot = get_scoped_lot(db, user, body.lot_id)
    file = db.get(FileAsset, body.file_id)
    if (
        not file
        or file.organization_id != user.organization_id
        or not db.query(LotDocument)
        .filter_by(lot_id=body.lot_id, file_id=body.file_id)
        .first()
    ):
        raise HTTPException(
            403, "Cần tải tài liệu chứng nhận thực vào đúng hồ sơ lô của đơn vị QA."
        )
    from .farming import today

    if body.issued_on > today() or body.valid_to < body.valid_from:
        raise HTTPException(422, "Ngày cấp hoặc thời hạn chứng nhận không hợp lệ.")
    table = SCHEMA_TABLES["organization_certificate"]
    if db.execute(
        select(table.c.certificate_id).where(
            table.c.certificate_no == body.number,
            table.c.issuer_name == body.issuer,
            table.c.lot_id == body.lot_id,
        )
    ).first():
        raise HTTPException(409, "Chứng nhận này đã được ghi nhận cho lô.")
    certificate_id = uid("certificate")
    db.execute(
        table.insert().values(
            certificate_id=certificate_id,
            organization_id=lot.custodian_org_id,
            lot_id=lot.lot_id,
            uploaded_by_user_id=user.user_id,
            file_id=body.file_id,
            certificate_type=body.type,
            certificate_no=body.number,
            issuer_name=body.issuer,
            scope_text=body.scope,
            issued_on=body.issued_on,
            valid_from=body.valid_from,
            valid_to=body.valid_to,
            certificate_kind="EXTERNAL",
            is_public=False,
        )
    )
    add_event(
        db,
        lot,
        user,
        "QA_CERTIFICATE_RECORDED",
        "",
        "Ghi nhận tài liệu chứng nhận bên ngoài; không cấp chứng nhận thay tổ chức phát hành.",
        facts={
            "certificateId": certificate_id,
            "fileChecksum": file.checksum,
            "kind": "EXTERNAL",
        },
    )
    audit(
        db,
        user,
        "QA_CERTIFICATE_RECORDED",
        "ORGANIZATION_CERTIFICATE",
        certificate_id,
        body.scope,
    )
    result = {"id": certificate_id}
    save_idempotent(db, user, "QA_CERTIFICATE", idempotency_key, certificate_id, result)
    db.commit()
    return result


@router.get("/api/qa/certificates/{certificate_id}/file")
async def certificate_file(certificate_id: str, db: DB, user: Reader):
    row = next(
        (
            c
            for c in certificates(db, user)["items"]
            if c["certificate_id"] == certificate_id
        ),
        None,
    )
    if not row:
        raise HTTPException(404, "Không tìm thấy chứng nhận trong phạm vi hiện tại.")
    from .api_files import serve_file

    return await serve_file(db.get(FileAsset, row["file_id"]), db)


@router.post("/api/qa/lots/{lot_id}/risk-analysis")
def qa_risks(lot_id: str, db: DB, user: Reader):
    from .http_security import consume_limit
    from .quality_risk import analyze

    consume_limit(user.user_id, "qa_risk_analysis", 10)
    result = analyze(db, get_scoped_lot(db, user, lot_id), user)
    audit(
        db,
        user,
        "QA_RISK_ANALYZED",
        "HARVEST_LOT",
        lot_id,
        "Đối chiếu theo qa-rules-v1; không phải kết luận an toàn",
    )
    db.commit()
    return result


@router.post("/api/qa/lots/{lot_id}/summary")
async def qa_summary(lot_id: str, db: DB, user: Reader):
    from .ai import assist

    lot = get_scoped_lot(db, user, lot_id)
    data = workflow_details(lot_id, db, user)
    facts = {
        "lotId": lot_id,
        "status": lot.status,
        "sources": [
            {"id": s["lotId"], "harvestDate": s["harvestDate"], "crop": s["crop"]}
            for s in data["lot"]["origins"]
        ],
        "activities": [
            {"id": a["id"], "type": a["type"], "date": a["date"]}
            for a in data["activities"][:100]
        ],
        "receipts": [
            {
                k: r[k]
                for k in [
                    "id",
                    "expectedKg",
                    "receivedKg",
                    "lossKg",
                    "returnedKg",
                    "date",
                ]
            }
            for r in data["receipts"]
        ],
        "processing": [
            {k: t[k] for k in ["id", "type", "lossKg", "byproductKg", "date", "lines"]}
            for t in data["transformations"]
        ],
        "references": [{"id": lot_id, "type": "HARVEST_LOT"}]
        + [{"id": a["id"], "type": a["type"]} for a in data["activities"][:100]],
    }
    result = await assist(
        db,
        "Tóm tắt hồ sơ nguồn, nhật ký, tiếp nhận và đóng gói; giải thích thiếu dữ liệu/mâu thuẫn cần kiểm tra thêm. Chỉ dùng căn cứ cung cấp, không tự đặt ngưỡng an toàn, không kết luận chất lượng hay cấp chứng nhận.",
        facts,
        user.user_id,
    )
    audit(
        db,
        user,
        "QA_SUMMARY_REQUESTED",
        "HARVEST_LOT",
        lot_id,
        "Tổng hợp tư vấn; không thay người kiểm định",
    )
    db.commit()
    return {"analysis": result}
