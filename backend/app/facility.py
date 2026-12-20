"""Co-located packing/QA permissions and input inspection, on existing quality records."""
from fastapi import HTTPException
from .database import utcnow
from .models import (QAInspection, QAInspectionReport, TraceDossier,
                     TraceDossierVersion, BatchEdge, HarvestLot)


def input_quality(db, lot, seen=None):
    case = (db.query(QAInspection).filter_by(lot_id=lot.lot_id, stage="INPUT")
            .order_by(QAInspection.submitted_at.desc(), QAInspection.inspection_id.desc()).first())
    if case:
        report = (db.query(QAInspectionReport).filter_by(inspection_id=case.inspection_id, stage="INPUT")
                  .order_by(QAInspectionReport.issued_at.desc()).first())
        decision = report.decision if case.status == "ISSUED" and report else "PENDING"
        return {"status":decision,"inspectionId":case.inspection_id,
                "reportId":report.report_id if report else None,"inherited":False}
    # Only transformations inherit inspection; Farmer handover ancestry is not an approval.
    if lot.kind == "DERIVED":
        seen = set(seen or ())
        if lot.lot_id in seen:
            raise HTTPException(409, "Phả hệ nguyên liệu có chu trình không hợp lệ.")
        seen.add(lot.lot_id)
        parents = db.query(HarvestLot).join(BatchEdge, BatchEdge.parent_id == HarvestLot.lot_id).filter(BatchEdge.child_id == lot.lot_id).all()
        if parents:
            states = [input_quality(db, p, seen)["status"] for p in parents]
            state = "APPROVED" if all(s == "APPROVED" for s in states) else "REJECTED" if "REJECTED" in states else "PENDING"
            return {"status":state,"inspectionId":None,"reportId":None,"inherited":True}
    return {"status":"PENDING","inspectionId":None,"reportId":None,"inherited":False}


def assert_input_approved(db, lot):
    if input_quality(db, lot)["status"] != "APPROVED":
        raise HTTPException(409, "Nguyên liệu chưa đạt kiểm định đầu vào; không được chuyển sang đóng gói.")


def packing_release_reports(db, lot):
    """Return the issued input reports supporting a finished lot's release."""
    from .packer import assert_not_blocked

    assert_not_blocked(db, lot)
    parents = db.query(HarvestLot).join(BatchEdge, BatchEdge.parent_id == HarvestLot.lot_id).filter(BatchEdge.child_id == lot.lot_id).all()
    if not lot.packaging_json or lot.kind != "FINISHED" or not parents:
        raise HTTPException(409, "Thành phẩm thiếu hồ sơ đóng gói hoặc nguồn nguyên liệu.")

    def reports_for(source, seen):
        if source.lot_id in seen:
            raise HTTPException(409, "Phả hệ nguyên liệu có chu trình không hợp lệ.")
        assert_not_blocked(db, source)
        quality = input_quality(db, source)
        if quality["status"] != "APPROVED":
            raise HTTPException(409, "Nguồn nguyên liệu chưa đạt kiểm định đầu vào.")
        if quality["reportId"]:
            return {quality["reportId"]}
        origins = db.query(HarvestLot).join(BatchEdge, BatchEdge.parent_id == HarvestLot.lot_id).filter(BatchEdge.child_id == source.lot_id).all()
        return set().union(*(reports_for(parent, seen | {source.lot_id}) for parent in origins))

    reports = set().union(*(reports_for(parent, {lot.lot_id}) for parent in parents))
    if not reports:
        raise HTTPException(409, "Không tìm thấy kết quả kiểm định đầu vào đã ban hành.")
    return sorted(reports)


def can_release_packed_lot(db, lot):
    if lot.kind != "FINISHED" or lot.status not in {"PACKAGED", "QA_PENDING", "QA_REVIEWING"}:
        return False
    dossier = db.query(TraceDossier).filter_by(lot_id=lot.lot_id).first()
    if not dossier:
        return False
    version = db.query(TraceDossierVersion).filter_by(dossier_id=dossier.dossier_id).order_by(TraceDossierVersion.version_no.desc()).first()
    if not version or (version.content_json or {}).get("requiresFinishedInspection"):
        return False
    cases = db.query(QAInspection).filter_by(lot_id=lot.lot_id, stage="FINISHED").all()
    if any(case.hold_recall_id or case.status not in {"QUEUED", "DRAFT"} or any((case.draft_json or {}).values()) for case in cases):
        return False
    if db.query(QAInspectionReport).filter_by(lot_id=lot.lot_id, stage="FINISHED").first():
        return False
    try:
        packing_release_reports(db, lot)
    except HTTPException:
        return False
    return True


def ensure_input_inspection(db, lot, user):
    from .api_common import uid
    from .packer import is_finished
    if lot.custodian_org_id != user.organization_id:
        raise HTTPException(403, "Chỉ kiểm định đầu vào thuộc cơ sở hiện tại.")
    if lot.status != "RECEIVED" or is_finished(db, lot):
        raise HTTPException(409, "Kiểm định đầu vào chỉ áp dụng nguyên liệu đã tiếp nhận.")
    existing = (db.query(QAInspection).filter_by(lot_id=lot.lot_id, stage="INPUT")
                .order_by(QAInspection.submitted_at.desc()).first())
    if existing:
        return existing
    dossier = db.query(TraceDossier).filter_by(lot_id=lot.lot_id).first()
    if not dossier:
        dossier = TraceDossier(dossier_id=uid("dossier"),lot_id=lot.lot_id,
            created_by_user_id=user.user_id,status="DRAFT",created_at=utcnow())
        db.add(dossier);db.flush()
    previous = db.query(TraceDossierVersion).filter_by(dossier_id=dossier.dossier_id).order_by(TraceDossierVersion.version_no.desc()).first()
    version = TraceDossierVersion(dossier_version_id=uid("input-version"),dossier_id=dossier.dossier_id,
        edited_by_user_id=user.user_id,version_no=previous.version_no+1 if previous else 1,
        content_json={"stage":"INPUT","lotId":lot.lot_id,"receivedKg":str(lot.available_kg)},
        change_reason="Hồ sơ kiểm định đầu vào sau tiếp nhận",created_at=utcnow())
    db.add(version);db.flush()
    lot.qa_org_id = user.organization_id
    case = QAInspection(inspection_id=version.dossier_version_id,lot_id=lot.lot_id,
        dossier_version_id=version.dossier_version_id,qa_org_id=user.organization_id,stage="INPUT",
        priority="NORMAL",status="QUEUED",record_version=1,submitted_at=utcnow(),updated_at=utcnow())
    db.add(case);db.flush()
    return case


def raw_case_valid(case, lot):
    return case.stage == "INPUT" and lot.status == "RECEIVED" and lot.custodian_org_id == case.qa_org_id


def enable_demo_facility(db):
    """Explicit opt-in: add QA only to the existing demonstration packing account."""
    from .models import UserAccount, Role, UserRoleAssignment
    from .api_common import audit
    from .settings import settings
    if not settings.demo_login_enabled:
        raise RuntimeError("Demo login must be explicitly enabled.")
    user=db.get(UserAccount,"packer-demo")
    role=db.query(Role).filter_by(role_code="QA",status="ACTIVE").first()
    if not user or user.email!="donggoi@farmchain.demo" or user.organization_id!="org-packer" or not role:
        raise RuntimeError("Existing demo facility identity does not match; no rights changed.")
    grant=db.get(UserRoleAssignment,(user.user_id,role.role_id,user.organization_id))
    if not grant:
        actor=db.get(UserAccount,"admin-demo")
        db.add(UserRoleAssignment(user_id=user.user_id,role_id=role.role_id,
            organization_id=user.organization_id,status="ACTIVE",granted_by=actor.user_id if actor else None,
            created_at=utcnow(),updated_at=utcnow()))
        audit(db,actor,"FACILITY_ROLES_CHANGED","USER_ACCOUNT",user.user_id,
            "Tích hợp cơ sở demo Packer và QA theo yêu cầu 05/12/2026",
            new_value={"roles":["PACKER","QA"],"organizationId":user.organization_id})
    db.flush()
