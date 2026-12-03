"""Evidence-linked QA checks; declared withdrawal intervals are never invented."""

from datetime import timedelta
from decimal import Decimal
from .models import (
    LotCultivationLog,
    CultivationActivity,
    LotDocument,
    LotTransformation,
    LotTransformationDetail,
    AIAnalysisRun,
    AIAlert,
)
from .api_common import uid
from .database import utcnow
from .packer import origin_lots
from .farming import instant, VN
from .api_packer import findings_for


def analyze(db, lot, user):
    findings = []

    def flag(code, reason, evidence, action):
        findings.append(
            {"type": code, "reason": reason, "evidence": evidence, "action": action}
        )

    ancestry = origin_lots(db, lot)
    for source in ancestry:
        for item in findings_for(db, source):
            flag(
                item["code"],
                item["message"],
                {"lotId": source.lot_id, "recordIds": item["evidence"]},
                "Đối chiếu hồ sơ và giải trình; quyết định do QA thực hiện.",
            )
        if source.kind != "HARVEST":
            continue
        links = db.query(LotCultivationLog).filter_by(lot_id=source.lot_id).all()
        if not links:
            flag(
                "MISSING_LOGS",
                "Lô thu hoạch chưa liên kết nhật ký canh tác.",
                {"lotId": source.lot_id},
                "Yêu cầu bổ sung nhật ký đúng vùng và mùa vụ.",
            )
        for a in db.query(CultivationActivity).filter(
            CultivationActivity.log_id.in_([l.log_id for l in links])
        ):
            if instant(a.activity_at).astimezone(VN).date() > source.harvest_date:
                flag(
                    "TIME_CONFLICT",
                    "Hoạt động canh tác được khai báo sau ngày thu hoạch của lô nguồn.",
                    {"activityId": a.activity_id, "lotId": source.lot_id},
                    "Kiểm tra thời điểm và liên kết lô thu hoạch.",
                )
            if a.activity_type == "PESTICIDE":
                data = a.activity_data_json or {}
                days, reference = (
                    data.get("withdrawal_days"),
                    data.get("withdrawal_source"),
                )
                if (
                    isinstance(days, (int, float))
                    and not isinstance(days, bool)
                    and 0 <= days <= 3650
                    and reference
                ):
                    release = instant(a.activity_at).astimezone(VN).date() + timedelta(
                        days=days
                    )
                    if source.harvest_date < release:
                        flag(
                            "DECLARED_WITHDRAWAL_INTERVAL",
                            "Thu hoạch sớm hơn mốc cách ly tính theo nhãn/tài liệu người dùng đã khai báo. Nguồn này cần QA xác minh; không phải ngưỡng do AI tạo.",
                            {
                                "activityId": a.activity_id,
                                "lotId": source.lot_id,
                                "declaredDays": days,
                                "source": reference,
                                "earliestDeclaredDate": str(release),
                            },
                            "Xác minh nhãn, hoạt chất và phạm vi áp dụng trước khi kết luận.",
                        )
                else:
                    flag(
                        "WITHDRAWAL_DATA_MISSING",
                        "Chưa đủ dữ liệu nhãn/tài liệu để đối chiếu thời gian cách ly thuốc.",
                        {"activityId": a.activity_id, "lotId": source.lot_id},
                        "Bổ sung nguồn và thời gian cách ly của đúng sản phẩm; không tự ước lượng.",
                    )
    ids = [l.lot_id for l in ancestry]
    if not db.query(LotDocument).filter(LotDocument.lot_id.in_(ids)).first():
        flag(
            "NO_LINKED_DOCUMENT",
            "Hồ sơ chưa có chứng từ/ảnh minh chứng được liên kết.",
            {"lotId": lot.lot_id},
            "Xem yêu cầu hồ sơ của tiêu chuẩn áp dụng và bổ sung tài liệu cần thiết.",
        )
    transforms = (
        db.query(LotTransformation)
        .join(LotTransformationDetail)
        .filter(LotTransformationDetail.lot_id.in_(ids))
        .distinct()
        .all()
    )
    for t in transforms:
        lines = (
            db.query(LotTransformationDetail)
            .filter_by(transformation_id=t.transformation_id)
            .all()
        )
        inputs = sum((x.quantity for x in lines if x.lot_role == "INPUT"), Decimal(0))
        outputs = sum((x.quantity for x in lines if x.lot_role == "OUTPUT"), Decimal(0))
        if inputs != outputs + t.loss_kg + t.byproduct_kg:
            flag(
                "MASS_BALANCE_CONFLICT",
                "Hồ sơ mẻ có đầu vào khác đầu ra + phụ phẩm + hao hụt.",
                {"transformationId": t.transformation_id},
                "Đối chiếu phiếu cân và lịch sử mẻ, không tự sửa chứng từ gốc.",
            )
    run = AIAnalysisRun(
        run_id=uid("analysis"),
        lot_id=lot.lot_id,
        triggered_by_user_id=user.user_id,
        status="COMPLETED_RULES",
        started_at=utcnow(),
        completed_at=utcnow(),
        source_payload_json={
            "method": "qa-rules-v1",
            "lotIds": ids,
            "findingCount": len(findings),
        },
    )
    db.add(run)
    db.flush()
    for f in findings:
        db.add(
            AIAlert(
                alert_id=uid("risk"),
                run_id=run.run_id,
                alert_type=f["type"],
                severity="REVIEW",
                description=f["reason"],
                recommended_action=f["action"],
                status="OPEN",
                created_at=utcnow(),
                evidence_json=f["evidence"],
                method_version="qa-rules-v1",
            )
        )
    return {
        "runId": run.run_id,
        "source": "DETERMINISTIC_RULES",
        "method": "qa-rules-v1",
        "findings": findings,
    }
