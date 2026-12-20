from datetime import timedelta
import uuid
from app.database import utcnow, SessionLocal
from app.farming import today
from app.models import HarvestLot, LotIncident, BatchEdge, StockDispatch, Organization
from test_upgrade import client_for
from test_farmer_workflow import post


def source(farmer, packer, qty, received=None, disposition="UNEXPLAINED", inspect_input=True):
    root = post(
        farmer,
        "/api/lots",
        {
            "code": "WMS-" + uuid.uuid4().hex[:12],
            "name": "Lô WMS thử nghiệm",
            "crop": "Xoài Cát Chu",
            "growing_area_id": "area-cl-02",
            "quantity_kg": qty,
            "harvest_date": str(today() - timedelta(days=1)),
        },
    )["lot"]
    target = farmer.get("/api/farmer/workspace").json()["packers"][0]["id"]
    child = post(
        farmer,
        f"/api/farmer/lots/{root['id']}/handovers",
        {
            "expected_version": root["version"],
            "target_org_id": target,
            "quantity_kg": qty,
        },
    )["lot"]
    result = post(
        packer,
        f"/api/lots/{child['id']}/receive",
        {
            "expected_version": child["version"],
            "received_kg": received if received is not None else qty,
            "difference_disposition": disposition,
            "reason": "Đã đối chiếu cân thực tế trong kiểm thử",
            "location": "Nguyên liệu / A01",
        },
        expected=200,
    )["lot"]
    if inspect_input:
        from facility_helpers import input_result
        result=input_result(packer,result)
    return root, result


def test_scope_and_concurrent_material_use():
    from concurrent.futures import ThreadPoolExecutor

    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("ADMIN") as admin,
        client_for() as stranger,
    ):
        _, a = source(farmer, packer, 10)
        org = post(
            admin,
            "/api/admin/organizations",
            {"name": "Cơ sở đóng gói độc lập", "org_type": "PACKER"},
        )
        email = uuid.uuid4().hex + "@test.invalid"
        password = "Synthetic-packer-test-826!"
        post(
            admin,
            "/api/admin/users",
            {
                "email": email,
                "full_name": "Packer khác",
                "password": password,
                "organization_id": org["id"],
                "role": "PACKER",
            },
        )
        post(
            stranger,
            "/api/auth/login",
            {"email": email, "password": password},
            expected=200,
        )
        assert stranger.get("/api/packer/workspace").json()["lots"] == []
        assert stranger.get(f"/api/lots/{a['id']}/workflow-details").status_code == 403
        assert (
            stranger.post(
                f"/api/packer/lots/{a['id']}/stock-adjustments",
                json={
                    "expected_version": a["version"],
                    "delta_kg": -1,
                    "kind": "LOSS",
                    "reason": "Thử sửa tồn của cơ sở khác",
                },
            ).status_code
            == 403
        )
        with SessionLocal() as db:
            db.get(Organization, org["id"]).status = "INACTIVE"
            db.commit()
        with client_for("PACKER") as one, client_for("PACKER") as two:

            def run(client):
                return client.post(
                    "/api/batches/transform",
                    json={
                        "inputs": [
                            {
                                "lot_id": a["id"],
                                "quantity_kg": 7,
                                "expected_version": a["version"],
                            }
                        ],
                        "outputs": [
                            {"code": "NL-" + uuid.uuid4().hex[:12], "quantity_kg": 7}
                        ],
                        "note": "Thử dùng chung nguyên liệu từ hai phiên",
                    },
                )

            with ThreadPoolExecutor(2) as pool:
                responses = list(pool.map(run, [one, two]))
            assert sorted(r.status_code for r in responses) == [201, 409], [
                r.text for r in responses
            ]
        assert packer.get(f"/api/lots/{a['id']}").json()["availableKg"] == 3


def test_expiry_blocks_commercial_qr_and_dispatch(monkeypatch):
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
    ):
        _, a = source(farmer, packer, 5)
        a = classify(packer, a)
        output = packaging(5)
        output["packaging"].update(
            {
                "expiry_date": str(today() + timedelta(days=1)),
                "expiry_basis": "Nhãn kỹ thuật kiểm thử",
            }
        )
        f = post(
            packer,
            "/api/batches/transform",
            {
                "inputs": [
                    {
                        "lot_id": a["id"],
                        "quantity_kg": 5,
                        "expected_version": a["version"],
                    }
                ],
                "outputs": [output],
                "output_kind": "FINISHED",
                "require_finished_inspection": True,
                "note": "Mẻ kiểm thử điều kiện hạn dùng",
            },
        )["lots"][0]
        f = post(
            packer,
            f"/api/packer/lots/{f['id']}/submit-qa",
            {"expected_version": f["version"], "qa_org_id":"org-enterprise", "note": "Kiểm định lô có hạn dùng"},
            expected=200,
        )["lot"]
        items = qa.get(f"/api/lots/{f['id']}/checklist").json()["items"]
        f = post(
            qa,
            f"/api/lots/{f['id']}/qa-review",
            {
                "expected_version": f["version"],
                "decision": "APPROVED",
                "reason": "Đã đối chiếu đủ tiêu chí thử nghiệm",
                "checklist_results": {i["id"]: "PASS" for i in items},
            },
            expected=200,
        )["lot"]
        monkeypatch.setattr("app.packer.today", lambda: today() + timedelta(days=2))
        work = packer.get("/api/packer/workspace").json()
        projected = next(l for l in work["lots"] if l["id"] == f["id"])
        assert projected["commercialEligible"] is False
        recipient = work["recipients"][0]["id"]
        assert (
            packer.post(
                f"/api/lots/{f['id']}/qr", json={"expected_version": f["version"]}
            ).status_code
            == 409
        )
        assert (
            packer.post(
                f"/api/lots/{f['id']}/dispatch",
                json={
                    "expected_version": f["version"],
                    "quantity_kg": 1,
                    "recipient_org_id": recipient,
                },
            ).status_code
            == 409
        )
        summary = post(packer, "/api/packer/summary", {}, expected=200)
        assert summary["analysis"]["status"] == "AI_UNAVAILABLE"


def packaging(qty):
    return {
        "code": "TP-" + uuid.uuid4().hex[:12],
        "quantity_kg": qty,
        "packaging": {
            "specification": "Túi 1 kg, thùng kiểm thử",
            "unit_net_kg": 1,
            "unit_count": qty,
            "packaged_at": utcnow().isoformat(),
            "handler": "Nhân viên thử nghiệm",
            "grade": "A",
            "location": "TP / B01",
        },
    }


def classify(packer, lot, grade="A"):
    r = packer.patch(
        f"/api/packer/lots/{lot['id']}/storage",
        json={
            "expected_version": lot["version"],
            "location": "NL / A01",
            "grade": grade,
            "reason": "Phân loại trước xử lý",
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["lot"]


def test_wms_partial_receipt_many_to_many_packaging_qa_supplement_qr_dispatch_recall():
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
        client_for("ADMIN") as admin,
        client_for() as consumer,
    ):
        root1, a = source(farmer, packer, 100, 80, "RETURN")
        root2, b = source(farmer, packer, 60, 55, "LOSS")
        fw = farmer.get("/api/farmer/workspace").json()
        assert (
            next(l for l in fw["lots"] if l["id"] == root1["id"])["remainingKg"] == 20
        )
        a, b = classify(packer, a), classify(packer, b)
        outputs = [packaging(80), packaging(40)]
        body = {
            "inputs": [
                {
                    "lot_id": a["id"],
                    "quantity_kg": 80,
                    "expected_version": a["version"],
                },
                {
                    "lot_id": b["id"],
                    "quantity_kg": 55,
                    "expected_version": b["version"],
                },
            ],
            "outputs": outputs,
            "loss_kg": 10,
            "byproduct_kg": 5,
            "byproduct_note": "Phụ phẩm phân loại, ghi nhận để xử lý riêng",
            "output_kind": "FINISHED",
            "require_finished_inspection": True,
            "note": "Mẻ thử nhiều nguồn và nhiều thành phẩm",
        }
        key = uuid.uuid4().hex
        result = post(packer, "/api/batches/transform", body, key=key)
        assert post(packer, "/api/batches/transform", body, key=key) == result
        finished = result["lots"][0]
        assert finished["status"] == "PACKAGED" and finished["kind"] == "FINISHED"
        assert (
            packer.patch(
                f"/api/packer/lots/{finished['id']}/storage",
                json={
                    "expected_version": finished["version"],
                    "location": "TP / C02",
                    "grade": "B",
                    "reason": "Không sửa quy cách đã chốt",
                },
            ).status_code
            == 409
        )
        assert packer.get(f"/api/lots/{a['id']}").json()["availableKg"] == 0
        detail = packer.get(f"/api/lots/{finished['id']}/workflow-details")
        assert detail.status_code == 200, detail.text
        assert len(detail.json()["lot"]["origins"]) == 2
        assert detail.json()["activities"] and len(detail.json()["receipts"]) == 2
        assert any(
            t["byproductKg"] == 5 and t["lossKg"] == 10
            for t in detail.json()["transformations"]
        )
        assert (
            packer.post(
                f"/api/lots/{finished['id']}/qr",
                json={"expected_version": finished["version"]},
            ).status_code
            == 409
        )
        work = packer.get("/api/packer/workspace").json()
        target = qa.get("/api/auth/me").json()["user"]["organizationId"]  # Preserve the historical delegated-QA regression.
        recipient = next(o["id"] for o in work["recipients"] if o["type"] == "CUSTOMER")
        assert (
            packer.post(
                f"/api/lots/{finished['id']}/dispatch",
                json={
                    "expected_version": finished["version"],
                    "recipient_org_id": recipient,
                    "quantity_kg": 1,
                },
            ).status_code
            == 409
        )
        finished = post(
            packer,
            f"/api/packer/lots/{finished['id']}/submit-qa",
            {
                "expected_version": finished["version"],
                "qa_org_id": target,
                "note": "Đề nghị kiểm định mẻ thử",
            },
            expected=200,
        )["lot"]
        assert (
            packer.post(
                f"/api/lots/{finished['id']}/qa-review",
                json={
                    "expected_version": finished["version"],
                    "decision": "APPROVED",
                    "reason": "Tự duyệt trái quyền",
                },
            ).status_code
            == 403
        )
        finished = post(
            qa,
            f"/api/qa/lots/{finished['id']}/start-inspection",
            {"expected_version": finished["version"]},
            expected=200,
        )["lot"]
        req = post(
            qa,
            f"/api/lots/{finished['id']}/supplement-requests",
            {
                "target_org_id": work["organizationId"],
                "content": "Đề nghị bổ sung biên bản phân loại kiểm thử",
            },
        )
        finished = packer.get(f"/api/lots/{finished['id']}").json()["lot"]
        assert finished["status"] == "QA_SUPPLEMENT"
        assert (
            packer.post(
                f"/api/packer/lots/{finished['id']}/submit-qa",
                json={
                    "expected_version": finished["version"],
                    "note": "Gửi lại khi chưa trả lời",
                },
            ).status_code
            == 409
        )
        post(
            packer,
            f"/api/supplement-requests/{req['id']}/responses",
            {"content": "Đã đối chiếu biên bản phân loại thử nghiệm"},
        )
        finished = post(
            packer,
            f"/api/packer/lots/{finished['id']}/submit-qa",
            {
                "expected_version": finished["version"],
                "note": "Bổ sung hồ sơ, đề nghị tái kiểm định",
            },
            expected=200,
        )["lot"]
        assert finished["status"] == "QA_RETEST_PENDING"
        checklist = qa.get(f"/api/lots/{finished['id']}/checklist").json()
        assert (
            qa.post(
                f"/api/lots/{finished['id']}/qa-review",
                json={
                    "expected_version": finished["version"],
                    "decision": "APPROVED",
                    "reason": "Chưa có từng tiêu chí",
                },
            ).status_code
            == 422
        )
        finished = post(
            qa,
            f"/api/lots/{finished['id']}/qa-review",
            {
                "expected_version": finished["version"],
                "decision": "APPROVED",
                "reason": "Đã đối chiếu đầy đủ hồ sơ kiểm thử",
                "checklist_results": {i["id"]: "PASS" for i in checklist["items"]},
            },
            expected=200,
        )["lot"]
        qr = post(
            packer,
            f"/api/lots/{finished['id']}/qr",
            {"expected_version": finished["version"]},
            expected=200,
        )
        assert qr["code"] == finished["code"]
        assert consumer.get(qr["imageUrl"]).status_code == 200
        passport = consumer.get("/api/public/trace/" + finished["code"])
        assert passport.status_code == 200, passport.text
        assert len(passport.json()["genealogy"]["nodes"]) == 5
        dbdy = {
            "expected_version": finished["version"],
            "quantity_kg": 3,
            "recipient_org_id": recipient,
            "note": "Xuất kho thử nghiệm",
        }
        key = uuid.uuid4().hex
        dispatched = post(packer, f"/api/lots/{finished['id']}/dispatch", dbdy, key=key)
        assert (
            post(packer, f"/api/lots/{finished['id']}/dispatch", dbdy, key=key)
            == dispatched
        )
        assert dispatched["lot"]["availableKg"] == 77
        assert (
            packer.post(
                f"/api/lots/{finished['id']}/dispatch",
                json={
                    **dbdy,
                    "expected_version": dispatched["lot"]["version"],
                    "quantity_kg": 78,
                },
            ).status_code
            == 422
        )
        root = admin.get(f"/api/lots/{root1['id']}").json()["lot"]
        post(
            admin,
            f"/api/lots/{root1['id']}/recall",
            {
                "expected_version": root["version"],
                "reason": "Thu hồi nguồn trong kiểm thử tích hợp",
                "action": "RECALLED",
            },
            expected=200,
        )
        blocked = packer.get(f"/api/lots/{finished['id']}").json()["lot"]
        assert (
            packer.post(
                f"/api/lots/{finished['id']}/dispatch",
                json={**dbdy, "expected_version": blocked["version"]},
            ).status_code
            == 409
        )
        assert (
            packer.post(
                f"/api/lots/{finished['id']}/qr",
                json={"expected_version": blocked["version"]},
            ).status_code
            == 409
        )
        with SessionLocal() as db:
            assert db.query(BatchEdge).filter_by(child_id=finished["id"]).count() == 2
            assert db.query(StockDispatch).filter_by(lot_id=finished["id"]).count() == 1


def test_inventory_adjustments_mass_validation_expiry_and_duplicates():
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("ADMIN") as admin,
    ):
        _, a = source(farmer, packer, 10)
        assert farmer.get("/api/packer/workspace").status_code == 403
        assert (
            packer.post(
                f"/api/packer/lots/{a['id']}/stock-adjustments",
                json={
                    "expected_version": a["version"],
                    "kind": "LOSS",
                    "delta_kg": -11,
                    "reason": "Ghi giảm vượt tồn để kiểm thử",
                },
            ).status_code
            == 422
        )
        negative = {
            "expected_version": a["version"],
            "kind": "DAMAGE",
            "delta_kg": -2,
            "reason": "Hư hỏng kiểm thử có biên bản",
        }
        key = uuid.uuid4().hex
        adjusted = post(
            packer, f"/api/packer/lots/{a['id']}/stock-adjustments", negative, key=key
        )
        assert (
            post(
                packer,
                f"/api/packer/lots/{a['id']}/stock-adjustments",
                negative,
                key=key,
            )
            == adjusted
        )
        a = adjusted["lot"]
        assert a["availableKg"] == 8
        increase = {
            "expected_version": a["version"],
            "kind": "COUNT_CORRECTION",
            "delta_kg": 1,
            "reason": "Sửa phiếu giảm nhầm theo kiểm kê",
        }
        assert (
            packer.post(
                f"/api/packer/lots/{a['id']}/stock-adjustments", json=increase
            ).status_code
            == 403
        )
        a = post(admin, f"/api/packer/lots/{a['id']}/stock-adjustments", increase)[
            "lot"
        ]
        assert a["availableKg"] == 9
        a = classify(packer, a)
        bad = {
            "inputs": [
                {"lot_id": a["id"], "quantity_kg": 10, "expected_version": a["version"]}
            ],
            "outputs": [packaging(10)],
            "output_kind": "FINISHED",
            "note": "Kiểm thử vượt khả dụng",
        }
        assert packer.post("/api/batches/transform", json=bad).status_code == 422
        bad["inputs"][0]["quantity_kg"] = 9
        bad["outputs"][0] = packaging(8)
        assert packer.post("/api/batches/transform", json=bad).status_code == 422
        bad["loss_kg"] = 1
        bad["outputs"][0]["packaging"]["unit_count"] = 7
        assert packer.post("/api/batches/transform", json=bad).status_code == 422
        bad["outputs"][0]["packaging"]["unit_count"] = 8
        bad["outputs"][0]["packaging"]["expiry_date"] = str(today() + timedelta(days=5))
        assert packer.post("/api/batches/transform", json=bad).status_code == 422
        bad["outputs"][0]["packaging"]["expiry_basis"] = "Nhãn kỹ thuật thử nghiệm"
        result = post(packer, "/api/batches/transform", bad)
        assert result["lots"][0]["status"] == "APPROVED"
        with SessionLocal() as db:
            assert db.query(LotIncident).filter_by(lot_id=a["id"]).count() == 2
            assert db.get(HarvestLot, a["id"]).available_kg == 0
