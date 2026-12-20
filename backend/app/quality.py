"""QA cases, pinned standards, real observations and immutable issued reports."""

from datetime import date
from fastapi import HTTPException
from sqlalchemy import or_
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from .database import utcnow
from .api_common import uid, role_code, get_scoped_lot, as_iso
from .models import (
    QAInspection,
    QAInspectionReport,
    TraceDossier,
    TraceDossierVersion,
    QAChecklist,
    QAChecklistItem,
    PlantingArea,
    LotDocument,
    FileAsset,
)
from .farming import today
from .packer import origin_lots, is_finished
from .facility import raw_case_valid

QUEUE_STATES = {"QA_PENDING", "QA_REVIEWING", "QA_RETEST_PENDING"}


def latest_version(db, lot):
    dossier = db.query(TraceDossier).filter_by(lot_id=lot.lot_id).first()
    version = (
        db.query(TraceDossierVersion)
        .filter_by(dossier_id=dossier.dossier_id)
        .order_by(TraceDossierVersion.version_no.desc())
        .first()
        if dossier
        else None
    )
    if not version:
        raise HTTPException(409, "Lô chưa có phiên bản hồ sơ kiểm định.")
    return dossier, version


def ensure_inspection(db, lot, version):
    row = (
        db.query(QAInspection)
        .filter_by(dossier_version_id=version.dossier_version_id)
        .first()
    )
    if not row:
        row = QAInspection(
            inspection_id=version.dossier_version_id,
            lot_id=lot.lot_id,
            dossier_version_id=version.dossier_version_id,
            qa_org_id=lot.qa_org_id,
            priority="NORMAL",
            status="QUEUED",
            record_version=1,
            submitted_at=version.created_at,
            updated_at=utcnow(),
        )
        db.add(row)
        db.flush()
    return row


def get_case(db, user, case_id, *, edit=False):
    case = (
        db.query(QAInspection)
        .filter_by(inspection_id=case_id)
        .with_for_update()
        .first()
    )
    if not case:
        # Historical queues are real dossier versions, not fabricated requests.
        v = db.get(TraceDossierVersion, case_id)
        d = db.get(TraceDossier, v.dossier_id) if v else None
        if not d:
            raise HTTPException(404, "Không tìm thấy yêu cầu kiểm định.")
        lot = get_scoped_lot(db, user, d.lot_id)
        if (
            latest_version(db, lot)[1].dossier_version_id != case_id
            or lot.status not in QUEUE_STATES
        ):
            raise HTTPException(409, "Yêu cầu không còn trong hàng đợi hiện tại.")
        case = ensure_inspection(db, lot, v)
    lot = get_scoped_lot(db, user, case.lot_id)
    if role_code(db, user) != "ADMIN" and case.qa_org_id != user.organization_id:
        raise HTTPException(403, "Yêu cầu không thuộc đơn vị QA hiện tại.")
    if edit:
        if case.status != "DRAFT" or case.assigned_to != user.user_id:
            raise HTTPException(
                403, "Chỉ người được phân công được sửa nháp hoặc ban hành."
            )
        if (
            lot.status not in QUEUE_STATES
            and not raw_case_valid(case, lot)
            and not (case.hold_recall_id and lot.status == "QUARANTINED")
        ) or latest_version(db, lot)[1].dossier_version_id != case.dossier_version_id:
            raise HTTPException(
                409, "Hồ sơ đã đổi phiên bản/trạng thái; không sửa bản kiểm định cũ."
            )
    return case, lot


def inspection_guard(db, case, lot):
    """Only a hold created for this reinspection can be released by its result."""
    from .models import ProductRecall
    from .packer import assert_not_blocked

    if not case.hold_recall_id:
        return assert_not_blocked(db, lot)
    hold = db.get(ProductRecall, case.hold_recall_id)
    if (
        not hold
        or hold.root_lot_id != lot.lot_id
        or hold.action != "QUARANTINED"
        or lot.status != "QUARANTINED"
    ):
        raise HTTPException(
            409,
            "Cách ly không thuộc lượt tái kiểm định này hoặc trạng thái đã thay đổi.",
        )
    if any(
        p.lot_id != lot.lot_id and p.status in {"QUARANTINED", "RECALLED"}
        for p in origin_lots(db, lot)
    ):
        raise HTTPException(
            409,
            "Nguồn nguyên liệu còn bị cách ly/thu hồi; kết quả này không được mở khóa.",
        )
    spec = lot.packaging_json or {}
    if spec.get("expiry_date") and date.fromisoformat(spec["expiry_date"]) < today():
        raise HTTPException(409, "Lô đã quá hạn theo hồ sơ đóng gói.")


def checklist_json(db, row):
    return {
        "id": row.checklist_id,
        "cropTypeId": row.crop_type_id,
        "version": row.version_no,
        "standard": row.standard_name or "Checklist hồ sơ hiện có",
        "source": row.standard_source,
        "organizationId": row.organization_id,
        "status": row.status,
        "items": [
            {
                "id": i.item_id,
                "code": i.criterion_code,
                "text": i.criterion_text,
                "required": i.is_required,
                "definition": i.test_definition_json or {"kind": "DOCUMENT"},
            }
            for i in db.query(QAChecklistItem)
            .filter_by(checklist_id=row.checklist_id)
            .order_by(QAChecklistItem.display_order)
        ],
    }


def select_checklist(db, lot, checklist_id=None):
    crop_id = db.get(PlantingArea, lot.area_id).crop_type_id
    q = db.query(QAChecklist).filter(
        QAChecklist.crop_type_id == crop_id,
        or_(
            QAChecklist.organization_id.is_(None),
            QAChecklist.organization_id == lot.qa_org_id,
        ),
    )
    if checklist_id:
        row = q.filter_by(checklist_id=checklist_id).first()
    else:
        row = (
            q.filter_by(status="ACTIVE")
            .order_by(
                QAChecklist.organization_id.is_not(None).desc(),
                QAChecklist.created_at.desc(),
            )
            .first()
        )
    if not row:
        raise HTTPException(422, "Chưa có checklist phù hợp loại cây và đơn vị QA.")
    return row


class ResultObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    item_id: str
    actual_value: str = Field(default="", max_length=1000)
    method: str = Field(default="", max_length=1000)
    threshold: str = Field(default="", max_length=1000)
    unit: str = Field(default="", max_length=100)
    reference: str = Field(default="", max_length=1000)
    assessment: Literal["UNASSESSED", "PASS", "FAIL", "NOT_APPLICABLE"] = "UNASSESSED"
    comment: str = Field(default="", max_length=2000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=30)


class SampleObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    code: str = Field(default="", max_length=96)
    sampled_on: date | None = None
    results: list[ResultObservation] = Field(default_factory=list, max_length=100)


class InspectionDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    samples: list[SampleObservation] = Field(default_factory=list, max_length=30)
    comment: str = Field(default="", max_length=4000)
    evidence_ids: list[str] = Field(default_factory=list, max_length=50)


def validate_observations(db, case, lot, draft, *, decision=None):
    c = checklist_json(db, select_checklist(db, lot, case.checklist_id))
    items = {i["id"]: i for i in c["items"]}
    sources = origin_lots(db, lot)
    harvest = max(l.harvest_date for l in sources)
    codes = [s.code for s in draft.samples if s.code]
    if len(codes) != len(set(codes)):
        raise HTTPException(422, "Mã mẫu bị trùng trong hồ sơ.")
    evidence = set(draft.evidence_ids)
    for sample in draft.samples:
        if sample.sampled_on and not harvest <= sample.sampled_on <= today():
            raise HTTPException(
                422, "Ngày lấy mẫu phải từ ngày thu hoạch và không ở tương lai."
            )
        result_ids = [r.item_id for r in sample.results]
        if len(result_ids) != len(set(result_ids)) or set(result_ids) - set(items):
            raise HTTPException(
                422, "Chỉ tiêu trùng hoặc không thuộc checklist đã chọn."
            )
        for r in sample.results:
            item = items[r.item_id]
            unit = (item["definition"].get("unit") or "").strip()
            if unit and r.unit and r.unit != unit:
                raise HTTPException(
                    422, f"Chỉ tiêu {item['code']} · {item['text']} dùng đơn vị {unit} theo checklist."
                )
            r.unit = unit
            evidence.update(r.evidence_ids)
    allowed = {
        r.file_id
        for r in db.query(LotDocument).filter(
            LotDocument.lot_id.in_([l.lot_id for l in sources])
        )
    }
    if evidence - allowed:
        raise HTTPException(
            403, "Minh chứng phải là file đã liên kết với lô hoặc nguồn gốc được phép."
        )
    if decision in {"APPROVED", "REJECTED"}:
        if not draft.samples:
            raise HTTPException(
                422, "Cần ghi mẫu và kết quả thực tế trước khi ban hành."
            )
        for sample in draft.samples:
            if not sample.code or not sample.sampled_on:
                raise HTTPException(422, "Mỗi mẫu cần mã mẫu và ngày lấy mẫu.")
            mapped = {r.item_id: r for r in sample.results}
            if any(i["required"] and k not in mapped for k, i in items.items()):
                raise HTTPException(422, "Cần đánh giá đầy đủ các chỉ tiêu bắt buộc.")
            for r in sample.results:
                item = items[r.item_id]
                definition = item["definition"]
                if r.assessment == "NOT_APPLICABLE":
                    if item["required"] or len(r.comment) < 5:
                        raise HTTPException(
                            422,
                            "Không áp dụng chỉ dành cho tiêu chí tùy chọn và cần lý do.",
                        )
                    continue
                if r.assessment == "UNASSESSED" or not r.actual_value or not r.method:
                    raise HTTPException(
                        422,
                        "Kết quả cần giá trị thực tế, phương pháp và đánh giá của người kiểm định.",
                    )
                if (
                    item["required"]
                    and decision == "APPROVED"
                    and r.assessment != "PASS"
                ):
                    raise HTTPException(
                        422, "Không phê duyệt khi chỉ tiêu bắt buộc chưa đạt."
                    )
                if (
                    definition.get("threshold")
                    and r.threshold != definition["threshold"]
                ):
                    raise HTTPException(
                        422,
                        "Ngưỡng phải khớp checklist được chốt; không sửa ngưỡng trong kết quả.",
                    )
                if definition.get("kind") == "MEASUREMENT" and not (
                    r.threshold
                    and r.unit
                    and (r.reference or c["source"])
                    and (r.evidence_ids or draft.evidence_ids)
                ):
                    raise HTTPException(
                        422,
                        "Chỉ tiêu đo cần ngưỡng, đơn vị, nguồn tiêu chuẩn và tài liệu kết quả thực.",
                    )
    proof = [
        {"id": f.file_id, "sha256": f.checksum}
        for f in db.query(FileAsset).filter(FileAsset.file_id.in_(evidence))
    ]
    return {**draft.model_dump(mode="json"), "checklist": c, "evidence": proof}


def make_report(
    db,
    user,
    lot,
    decision,
    reason,
    snapshot,
    *,
    case=None,
    review_id=None,
    corrects=None,
    stage=None,
):
    row = QAInspectionReport(
        report_id=uid("qa-report"),
        lot_id=lot.lot_id,
        inspection_id=case.inspection_id if case else None,
        qa_org_id=lot.qa_org_id or user.organization_id,
        review_id=review_id,
        corrects_report_id=corrects,
        decision=decision,
        reason=reason,
        snapshot_json=snapshot,
        issued_by=user.user_id,
        issued_at=utcnow(),
        stage=stage or (case.stage if case else "FINISHED" if is_finished(db,lot) else "INPUT"),
    )
    db.add(row)
    db.flush()
    return row


def report_json(db, report):
    from .models import UserAccount

    actor = db.get(UserAccount, report.issued_by)
    return {
        "id": report.report_id,
        "stage": report.stage,
        "lotId": report.lot_id,
        "inspectionId": report.inspection_id,
        "decision": report.decision,
        "reason": report.reason,
        "snapshot": report.snapshot_json,
        "issuedBy": actor.full_name if actor else report.issued_by,
        "issuedAt": as_iso(report.issued_at),
        "correctsReportId": report.corrects_report_id,
        "reviewId": report.review_id,
    }


def guard_compat_review(db, version_id):
    case = db.query(QAInspection).filter_by(dossier_version_id=version_id).first()
    if case and case.status == "DRAFT":
        raise HTTPException(
            409,
            "Đã tiếp nhận vào quy trình kiểm định chi tiết. Ban hành từ bản nháp của người được phân công.",
        )
    return case


def record_compat_review(db, lot, user, version, review, checklist, results):
    """Preserve the old API as declared document review, never invent lab values."""
    case = ensure_inspection(db, lot, version)
    case.status, case.assigned_to = "ISSUED_COMPAT", user.user_id
    case.accepted_at, case.updated_at = utcnow(), utcnow()
    case.checklist_id = checklist.checklist_id
    case.record_version += 1
    report = make_report(
        db,
        user,
        lot,
        review.decision,
        review.reason,
        {
            "mode": "COMPAT_DOCUMENT_REVIEW",
            "dossierVersionId": version.dossier_version_id,
            "checklist": checklist_json(db, checklist),
            "declaredChecklistResults": results,
            "samples": [],
            "meaning": "Đánh giá hồ sơ qua API tương thích; không có số đo hay xét nghiệm được khai báo.",
        },
        case=case,
        review_id=review.review_id,
    )
    return report
