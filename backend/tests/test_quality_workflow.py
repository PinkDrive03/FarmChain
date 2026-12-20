"""Quality management E2E, synthetic observations/documents only in a temp DB."""

import uuid
from copy import deepcopy
from datetime import timedelta, datetime, time
from sqlalchemy import text
import pytest
from app.database import SessionLocal, utcnow
from app.farming import today, VN
from app.models import (
    QAInspectionReport,
    QAChecklist,
    AIAlert,
    CultivationActivity,
    LotCultivationLog,
    ChainOutbox,
)
from test_upgrade import client_for
from test_farmer_workflow import post
from test_packer_workflow import source, classify, packaging

PDF = b"%PDF-1.4\n% SYNTHETIC QA TEST DOCUMENT ONLY\n1 0 obj<</Type/Catalog>>endobj\n%%EOF"


def prepare(farmer, packer, count=12, outputs=None):
    root, raw = source(farmer, packer, count)
    raw = classify(packer, raw)
    for output in outputs or []:
        output["packaging"]["packaged_at"] = utcnow().isoformat()
    finished = post(
        packer,
        "/api/batches/transform",
        {
            "inputs": [
                {
                    "lot_id": raw["id"],
                    "quantity_kg": count,
                    "expected_version": raw["version"],
                }
            ],
            "outputs": outputs or [packaging(count)],
            "output_kind": "FINISHED",
            "require_finished_inspection": True,
            "note": "Mẻ thử kiểm định thực tế qua API",
        },
    )["lots"]
    submitted = []
    for lot in finished:
        submitted.append(
            post(
                packer,
                f"/api/packer/lots/{lot['id']}/submit-qa",
                {
                    "expected_version": lot["version"],
                    "note": "Đề nghị QA tiếp nhận hồ sơ thử nghiệm",
                    "qa_org_id": "org-enterprise",
                },
                expected=200,
            )["lot"]
        )
    return root, raw, submitted


def current_case(qa, lot_id):
    return next(
        r
        for r in qa.get("/api/qa/workspace").json()["requests"]
        if r["lot"]["id"] == lot_id
    )


def accept(qa, lot_id, checklist=None):
    r = current_case(qa, lot_id)
    return post(
        qa,
        f"/api/qa/requests/{r['id']}/accept",
        {
            "expected_version": r["version"],
            "checklist_id": checklist,
            "reason": "Tiếp nhận kiểm định theo hồ sơ thử nghiệm",
            "priority": "HIGH",
        },
        expected=200,
    )["request"]


def save(qa, case, assessment="PASS", evidence=None):
    work = qa.get("/api/qa/workspace").json()
    check = next(c for c in work["checklists"] if c["id"] == case["checklistId"])
    draft = {
        "samples": [
            {
                "code": "SAMPLE-" + uuid.uuid4().hex[:8],
                "sampled_on": str(today()),
                "results": [
                    {
                        "item_id": i["id"],
                        "actual_value": "12"
                        if i["definition"].get("kind") == "MEASUREMENT"
                        else "Đã đối chiếu dữ liệu tổng hợp trong bộ test",
                        "method": i["definition"].get("method")
                        or "Đối chiếu hồ sơ trong kiểm thử",
                        "threshold": i["definition"].get("threshold") or "",
                        "reference": check["source"] or "Checklist hồ sơ kiểm thử",
                        "assessment": assessment,
                        "comment": "Quan sát tổng hợp thử nghiệm, không phải xét nghiệm an toàn thực phẩm",
                    }
                    for i in check["items"]
                ],
            }
        ],
        "evidence_ids": evidence or [],
        "comment": "Bộ dữ liệu thử nghiệm riêng",
    }
    response = qa.put(
        f"/api/qa/requests/{case['id']}/draft",
        json={"expected_version": case["version"], "draft": draft},
    )
    assert response.status_code == 200, response.text
    return response.json()["request"]


def decide(qa, case, decision="APPROVED", expected=201, key=None, release_hold=False):
    return post(
        qa,
        f"/api/qa/requests/{case['id']}/decisions",
        {
            "expected_version": case["version"],
            "expected_lot_version": case["lot"]["version"],
            "decision": decision,
            "release_hold": release_hold,
            "reason": "Đã đối chiếu kết quả và căn cứ trong dataset thử nghiệm",
        },
        expected=expected,
        key=key,
    )


def test_observations_draft_publication_immutability_and_customer_trace():
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
        client_for() as customer,
    ):
        _, _, lots = prepare(farmer, packer)
        lot = lots[0]
        criterion = post(
            qa,
            "/api/qa/checklists",
            {
                "crop_type_id": "crop-mango-cat-chu",
                "name": "Quy cách bao gói thử nghiệm " + uuid.uuid4().hex[:6],
                "source": "SOP-QA-TEST: tài liệu giả định chỉ trong dataset thử nghiệm, không là chuẩn thực phẩm",
                "criteria": [
                    {
                        "text": "Chiều dài túi thử nghiệm",
                        "kind": "MEASUREMENT",
                        "method": "Đo bằng thước trong test",
                        "threshold": "Tối thiểu 10 theo SOP thử nghiệm",
                        "unit": "cm",
                    },
                    {"text": "Màu sắc", "kind": "DOCUMENT", "method": "Quan sát bằng mắt"},
                ],
            },
        )["checklist"]
        case = accept(qa, lot["id"], criterion["id"])
        # Retiring a test-only standard doesn't change the pinned request or other regressions.
        with SessionLocal() as db:
            db.get(QAChecklist, criterion["id"]).status = "RETIRED"
            db.commit()
        assert (
            qa.post(
                f"/api/qa/requests/{case['id']}/decisions",
                json={
                    "expected_version": case["version"],
                    "expected_lot_version": case["lot"]["version"],
                    "decision": "APPROVED",
                    "reason": "Chưa có kết quả thực tế đầy đủ",
                },
            ).status_code
            == 422
        )
        assert (
            qa.post(
                f"/api/lots/{lot['id']}/qa-review",
                json={
                    "expected_version": case["lot"]["version"],
                    "decision": "APPROVED",
                    "reason": "Thử bỏ qua bản kiểm định chi tiết",
                    "checklist_results": {criterion["items"][0]["id"]: "PASS"},
                },
            ).status_code
            == 409
        )
        file = qa.post(
            f"/api/lots/{lot['id']}/files",
            files={"file": ("synthetic-qa-result.pdf", PDF, "application/pdf")},
            data={"document_type": "QA_TEST_FIXTURE", "is_public": "false"},
        )
        assert file.status_code == 201, file.text
        case = save(qa, case, evidence=[file.json()["id"]])
        assert [r["unit"] for r in case["draft"]["samples"][0]["results"]] == ["cm", ""]
        incorrect_units = deepcopy(case["draft"])
        incorrect_units["samples"][0]["results"][0]["unit"] = "mm"
        mismatch = qa.put(f"/api/qa/requests/{case['id']}/draft", json={
            "expected_version": case["version"], "draft": incorrect_units,
        })
        assert mismatch.status_code == 422 and "C1" in mismatch.json()["detail"] and "cm" in mismatch.json()["detail"]
        # Re-login reads the saved draft rather than relying on local React state.
        with client_for("QA") as fresh:
            saved_case = current_case(fresh, lot["id"])
            assert (
                saved_case["draft"]["samples"][0]["results"][0]["actual_value"] == "12"
            )
        key = uuid.uuid4().hex
        result = decide(qa, case, key=key)
        assert decide(qa, case, key=key) == result
        assert result["lot"]["status"] == "APPROVED"
        report = result["report"]
        assert report["snapshot"]["evidence"][0]["sha256"]
        assert [r["unit"] for r in report["snapshot"]["samples"][0]["results"]] == ["cm", ""]
        assert (
            packer.get(f"/api/lots/{lot['id']}").json()["lot"]["status"] == "APPROVED"
        )
        passport = customer.get("/api/public/trace/" + lot["code"])
        assert passport.status_code == 200 and passport.json()["status"] == "APPROVED"
        assert (
            qa.put(
                f"/api/qa/requests/{case['id']}/draft",
                json={"expected_version": case["version"] + 1, "draft": case["draft"]},
            ).status_code
            == 403
        )
        correction = post(
            qa,
            f"/api/qa/reports/{report['id']}/amendments",
            {
                "reason": "Đính chính mô tả trong biên bản thử nghiệm",
                "correction": "Làm rõ mô tả phương pháp đo trong dataset, giữ nguyên số đo và kết luận.",
            },
        )["report"]
        assert correction["correctsReportId"] == report["id"]
        with SessionLocal() as db:
            assert (
                db.get(QAInspectionReport, report["id"]).snapshot_json["samples"][0][
                    "results"
                ][0]["actual_value"]
                == "12"
            )
            with pytest.raises(Exception):
                db.execute(
                    text(
                        "UPDATE qa_inspection_report SET reason='tampered' WHERE report_id=:id"
                    ),
                    {"id": report["id"]},
                )
                db.commit()
            db.rollback()
            anchor = (
                db.query(ChainOutbox)
                .filter_by(entity_id=lot["id"], event_type="QA_APPROVED")
                .order_by(ChainOutbox.created_at.desc())
                .first()
            )
            assert anchor.payload_json["facts"]["reportId"] == report["id"]


def test_supplement_retest_rejection_and_new_result_version():
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
    ):
        _, _, lots = prepare(farmer, packer)
        lot = lots[0]
        case = accept(qa, lot["id"])
        supplement = decide(qa, case, "SUPPLEMENT")
        assert supplement["lot"]["status"] == "QA_SUPPLEMENT"
        request_id = supplement["report"]["snapshot"]["supplementRequestId"]
        post(
            packer,
            f"/api/supplement-requests/{request_id}/responses",
            {"content": "Đã đối chiếu và bổ sung hồ sơ thử nghiệm"},
        )
        lot = post(
            packer,
            f"/api/packer/lots/{lot['id']}/submit-qa",
            {
                "expected_version": supplement["lot"]["version"],
                "note": "Gửi lại hồ sơ sau khi bổ sung",
            },
            expected=200,
        )["lot"]
        case = accept(qa, lot["id"])
        retested = decide(qa, case, "RETEST")
        assert retested["lot"]["status"] == "QA_RETEST_PENDING"
        case = save(qa, accept(qa, lot["id"]), assessment="FAIL")
        assert (
            qa.post(
                f"/api/qa/requests/{case['id']}/decisions",
                json={
                    "expected_version": case["version"],
                    "expected_lot_version": case["lot"]["version"],
                    "decision": "APPROVED",
                    "reason": "Không được duyệt mẫu có tiêu chí bắt buộc FAIL",
                },
            ).status_code
            == 422
        )
        rejected = decide(qa, case, "REJECTED")
        assert rejected["lot"]["status"] == "REJECTED"
        post(
            qa,
            f"/api/qa/lots/{lot['id']}/retest",
            {
                "expected_version": rejected["lot"]["version"],
                "reason": "Lấy mẫu kiểm tra lại theo biên bản thử nghiệm",
            },
        )
        final = decide(qa, save(qa, accept(qa, lot["id"])))
        assert final["lot"]["status"] == "APPROVED"
        detail = qa.get(f"/api/qa/lots/{lot['id']}/dossier").json()
        assert len(detail["reports"]) == 5
        assert any(r["decision"] == "REJECTED" for r in detail["reports"])


def test_genealogy_proposal_admin_quarantine_recall_preserves_customer_qr():
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
        client_for("ADMIN") as admin,
        client_for() as customer,
    ):
        root, raw, lots = prepare(farmer, packer, 12, [packaging(7), packaging(5)])
        lot = lots[0]
        issued = decide(qa, save(qa, accept(qa, lot["id"])))
        graph = qa.get(f"/api/qa/trace/{raw['id']}")
        assert graph.status_code == 200, graph.text
        assert set(l["id"] for l in lots).issubset(graph.json()["downstreamIds"])
        root_version = next(
            n["version"]
            for n in qa.get(f"/api/qa/trace/{root['id']}").json()["nodes"]
            if n["id"] == root["id"]
        )
        body = {
            "expected_version": root_version,
            "action": "QUARANTINED",
            "mode": "EXECUTE",
            "reason": "Sự cố nguồn thử nghiệm ảnh hưởng nhiều lô thành phẩm",
        }
        assert (
            qa.post(f"/api/qa/trace/{root['id']}/containment", json=body).status_code
            == 403
        )
        proposal = post(
            qa, f"/api/qa/trace/{root['id']}/containment", {**body, "mode": "PROPOSE"}
        )
        assert (
            customer.get("/api/public/trace/" + lot["code"]).json()["recall"]["active"]
            is False
        )
        post(
            admin,
            f"/api/qa/trace/{root['id']}/containment",
            {**body, "proposal_id": proposal["report"]["id"]},
        )
        public = customer.get("/api/public/trace/" + lot["code"])
        assert (
            public.status_code == 200
            and public.json()["recall"]["status"] == "QUARANTINED"
        )
        blocked = packer.get(f"/api/lots/{lot['id']}").json()["lot"]
        assert (
            packer.post(
                f"/api/lots/{lot['id']}/qr",
                json={"expected_version": blocked["version"]},
            ).status_code
            == 409
        )
        root_version = admin.get(f"/api/lots/{root['id']}").json()["lot"]["version"]
        post(
            admin,
            f"/api/qa/trace/{root['id']}/containment",
            {**body, "expected_version": root_version, "action": "RECALLED"},
        )
        assert (
            customer.get("/api/public/trace/" + lot["code"]).json()["recall"]["status"]
            == "RECALLED"
        )
        assert (
            farmer.get(f"/api/lots/{root['id']}").json()["lot"]["status"] == "RECALLED"
        )
        assert issued["report"]["id"] in [
            r["id"]
            for r in qa.get(f"/api/qa/lots/{lot['id']}/dossier").json()["reports"]
        ]


def test_certificate_real_document_rules_and_ai_withdrawal_evidence():
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
    ):
        root, _, lots = prepare(farmer, packer)
        lot = lots[0]
        upload = qa.post(
            f"/api/lots/{lot['id']}/files",
            files={
                "file": ("synthetic-external-certificate.pdf", PDF, "application/pdf")
            },
            data={"document_type": "EXTERNAL_CERTIFICATE_TEST", "is_public": "false"},
        )
        assert upload.status_code == 201, upload.text
        certificate = post(
            qa,
            "/api/qa/external-certificates",
            {
                "lot_id": lot["id"],
                "file_id": upload.json()["id"],
                "number": "SYNTHETIC-" + uuid.uuid4().hex[:8],
                "type": "Chứng nhận thử nghiệm không có giá trị thực",
                "issuer": "Tổ chức giả định trong dataset test",
                "scope": "Chỉ dùng kiểm thử API, không phải VietGAP/GlobalG.A.P.",
                "issued_on": str(today()),
                "valid_from": str(today()),
                "valid_to": str(today() + timedelta(days=30)),
            },
        )
        assert (
            qa.get(f"/api/qa/certificates/{certificate['id']}/file").status_code == 200
        )
        # Legacy contradictory record injection; never write this into the configured MySQL.
        with SessionLocal() as db:
            log = db.query(LotCultivationLog).filter_by(lot_id=root["id"]).first()
            db.add(
                CultivationActivity(
                    activity_id="withdrawal-test-" + uuid.uuid4().hex[:10],
                    log_id=log.log_id,
                    activity_type="PESTICIDE",
                    activity_detail="SYNTHETIC LEGACY WITHDRAWAL DATA",
                    activity_at=datetime.combine(
                        today() - timedelta(days=2), time(0, 30), tzinfo=VN
                    ),
                    activity_data_json={
                        "withdrawal_days": 7,
                        "withdrawal_source": "Nhãn giả định trong dataset thử nghiệm",
                    },
                )
            )
            db.commit()
        analysis = post(qa, f"/api/qa/lots/{lot['id']}/risk-analysis", {}, expected=200)
        alert = next(
            f
            for f in analysis["findings"]
            if f["type"] == "DECLARED_WITHDRAWAL_INTERVAL"
        )
        assert (
            alert["evidence"]["declaredDays"] == 7 and alert["evidence"]["activityId"]
        )
        assert alert["evidence"]["earliestDeclaredDate"] == str(
            today() + timedelta(days=5)
        )
        workspace = qa.get("/api/qa/workspace").json()
        stored = next(
            a
            for a in workspace["alerts"]
            if a["lotId"] == lot["id"] and a["type"] == "DECLARED_WITHDRAWAL_INTERVAL"
        )
        r = qa.patch(
            f"/api/alerts/{stored['id']}",
            json={
                "status": "VERIFY_REQUESTED",
                "note": "Cần kiểm tra nhãn gốc, không kết luận an toàn từ dữ liệu khai báo",
            },
        )
        assert r.status_code == 200, r.text
        with SessionLocal() as db:
            assert db.get(AIAlert, stored["id"]).reviewed_at
        summary = post(qa, f"/api/qa/lots/{lot['id']}/summary", {}, expected=200)
        assert summary["analysis"]["status"] == "AI_UNAVAILABLE"


def test_assignment_draft_scope_stale_updates_and_role_permissions():
    from app.models import Organization

    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
        client_for("ADMIN") as admin,
        client_for() as second,
        client_for() as outsider,
    ):
        _, _, lots = prepare(farmer, packer)
        lot = lots[0]
        case = accept(qa, lot["id"])
        work = qa.get("/api/qa/workspace").json()
        org = post(
            admin,
            "/api/admin/organizations",
            {"name": "QA tổ chức độc lập thử nghiệm", "org_type": "ENTERPRISE"},
        )
        password = "Synthetic-QA-Test-902!"
        created = []
        for client, organization in [
            (second, work["organizationId"]),
            (outsider, org["id"]),
        ]:
            email = uuid.uuid4().hex + "@qa-test.invalid"
            user = post(
                admin,
                "/api/admin/users",
                {
                    "email": email,
                    "full_name": "Người kiểm định thử nghiệm",
                    "password": password,
                    "organization_id": organization,
                    "role": "QA",
                },
            )
            created.append(user["user"]["id"])
            post(
                client,
                "/api/auth/login",
                {"email": email, "password": password},
                expected=200,
            )
        assert outsider.get("/api/qa/workspace").json()["requests"] == []
        assert outsider.get(f"/api/qa/lots/{lot['id']}/dossier").status_code == 403
        assert packer.get("/api/qa/workspace").status_code == 200
        assert packer.post(f"/api/qa/requests/{case['id']}/accept",json={"expected_version":case["version"],"reason":"Cannot inspect externally assigned dossier"}).status_code == 403
        assert farmer.get("/api/qa/workspace").status_code == 403
        assert (
            second.put(
                f"/api/qa/requests/{case['id']}/draft",
                json={"expected_version": case["version"], "draft": {"samples": []}},
            ).status_code
            == 403
        )
        body = {
            "expected_version": case["version"],
            "assignee_id": created[0],
            "checklist_id": case["checklistId"],
            "reason": "Phân công lại người kiểm định trong cùng đơn vị",
        }
        assert (
            second.post(f"/api/qa/requests/{case['id']}/accept", json=body).status_code
            == 403
        )
        reassigned = post(
            qa, f"/api/qa/requests/{case['id']}/accept", body, expected=200
        )["request"]
        assert reassigned["assignedTo"] == created[0]
        assert (
            qa.put(
                f"/api/qa/requests/{case['id']}/draft",
                json={
                    "expected_version": reassigned["version"],
                    "draft": {"samples": []},
                },
            ).status_code
            == 403
        )
        assert (
            second.put(
                f"/api/qa/requests/{case['id']}/draft",
                json={"expected_version": case["version"], "draft": {"samples": []}},
            ).status_code
            == 409
        )
        saved = save(second, reassigned)
        assert decide(second, saved)["lot"]["status"] == "APPROVED"
        with SessionLocal() as db:
            db.get(Organization, org["id"]).status = "INACTIVE"
            db.commit()


def test_approved_retest_keeps_qr_and_stock_on_hold_until_explicit_new_approval():
    from app.models import QRCode

    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
        client_for("ADMIN") as admin,
        client_for() as customer,
    ):
        root, _, lots = prepare(farmer, packer)
        lot = lots[0]
        first = decide(qa, save(qa, accept(qa, lot["id"])))
        with SessionLocal() as db:
            original_qr = db.query(QRCode).filter_by(lot_id=lot["id"]).one().qr_id
        post(
            qa,
            f"/api/qa/lots/{lot['id']}/retest",
            {
                "expected_version": first["lot"]["version"],
                "reason": "Tái kiểm định sau phê duyệt để xác minh lại mẫu thử nghiệm",
            },
        )
        public = customer.get("/api/public/trace/" + lot["code"])
        assert (
            public.status_code == 200
            and public.json()["recall"]["status"] == "QUARANTINED"
        )
        failed = decide(
            qa, save(qa, accept(qa, lot["id"]), assessment="FAIL"), "REJECTED"
        )
        assert failed["lot"]["status"] == "QUARANTINED"
        post(
            qa,
            f"/api/qa/lots/{lot['id']}/retest",
            {
                "expected_version": failed["lot"]["version"],
                "reason": "Lấy mẫu khác và kiểm định lại trong trạng thái cách ly",
            },
        )
        case = save(qa, accept(qa, lot["id"]))
        supplemented = decide(qa, case, "SUPPLEMENT")
        assert supplemented["lot"]["status"] == "QUARANTINED"
        case = current_case(qa, lot["id"])
        blocked = qa.post(
            f"/api/qa/requests/{case['id']}/decisions",
            json={
                "expected_version": case["version"],
                "expected_lot_version": case["lot"]["version"],
                "decision": "APPROVED",
                "release_hold": True,
                "reason": "Chưa được phê duyệt khi hồ sơ bổ sung chưa được trả lời",
            },
        )
        assert blocked.status_code == 409
        request_id = supplemented["report"]["snapshot"]["supplementRequestId"]
        post(
            packer,
            f"/api/supplement-requests/{request_id}/responses",
            {"content": "Bổ sung biên bản kiểm thử trong khi vẫn cách ly lô"},
        )
        assert (
            qa.post(
                f"/api/qa/requests/{case['id']}/decisions",
                json={
                    "expected_version": case["version"],
                    "expected_lot_version": case["lot"]["version"],
                    "decision": "APPROVED",
                    "reason": "Cần xác nhận rõ thao tác mở khóa cách ly sau kiểm định",
                },
            ).status_code
            == 422
        )
        released = decide(qa, case, release_hold=True)
        assert released["lot"]["status"] == "APPROVED"
        assert released["report"]["snapshot"]["releasedRecallId"]
        assert (
            customer.get("/api/public/trace/" + lot["code"]).json()["recall"]["active"]
            is False
        )
        with SessionLocal() as db:
            assert (
                db.query(QRCode).filter_by(lot_id=lot["id"]).one().qr_id == original_qr
            )
        # A subsequent source recall cannot be undone by a passing inspection.
        post(
            qa,
            f"/api/qa/lots/{lot['id']}/retest",
            {
                "expected_version": released["lot"]["version"],
                "reason": "Lượt kiểm định để thử chặn mở khóa nguồn đã bị thu hồi",
            },
        )
        case = save(qa, accept(qa, lot["id"]))
        root_version = admin.get(f"/api/lots/{root['id']}").json()["lot"]["version"]
        post(
            admin,
            f"/api/lots/{root['id']}/recall",
            {
                "expected_version": root_version,
                "action": "RECALLED",
                "reason": "Thu hồi nguồn trong kiểm thử bảo vệ tái kiểm định",
            },
            expected=200,
        )
        assert qa.post(
            f"/api/qa/requests/{case['id']}/decisions",
            json={
                "expected_version": case["version"],
                "expected_lot_version": case["lot"]["version"],
                "decision": "APPROVED",
                "release_hold": True,
                "reason": "Không được mở khóa kết quả khi nguồn đã bị thu hồi",
            },
        ).status_code in {403, 409}
        assert (
            customer.get("/api/public/trace/" + lot["code"]).json()["recall"]["status"]
            == "RECALLED"
        )
