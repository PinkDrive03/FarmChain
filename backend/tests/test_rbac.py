from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.main import app


PASSWORD = "Demo@123"
ACCOUNTS = {
    "FARMER": "nongho@farmchain.demo",
    "PACKER": "donggoi@farmchain.demo",
    "QA": "qa@farmchain.demo",
    "ADMIN": "admin@farmchain.demo",
    "CUSTOMER": "customer@farmchain.demo",
}


def login(client: TestClient, role: str) -> None:
    response = client.post(
        "/api/auth/login",
        json={"email": ACCOUNTS[role], "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    assert response.json()["user"]["role"] == role


def test_demo_buttons_only_expose_autofill_and_all_five_roles_login():
    with TestClient(app) as client:
        demo = client.get("/api/demo/accounts")
        assert demo.status_code == 200
        accounts = demo.json()["accounts"]
        assert {account["role"] for account in accounts} == set(ACCOUNTS)
        assert all(account["demoPassword"] == PASSWORD for account in accounts)
        assert (
            client.post(
                "/api/auth/demo/login", json={"account_id": "farmer-demo"}
            ).status_code
            == 404
        )

        for role, email in ACCOUNTS.items():
            logged_in = client.post(
                "/api/auth/login", json={"email": email, "password": PASSWORD}
            )
            assert logged_in.status_code == 200
            assert logged_in.json()["user"]["role"] == role
            assert client.get("/api/dashboard").status_code == 200
            assert client.post("/api/auth/logout").status_code == 200
            assert client.get("/api/auth/me").status_code == 401


def test_backend_rbac_blocks_cross_role_mutations():
    with TestClient(app) as farmer:
        login(farmer, "FARMER")
        assert farmer.get("/api/admin/users").status_code == 403
        response = farmer.post(
            "/api/lots/lot-xoai-002/qa-review",
            json={
                "expected_version": 5,
                "decision": "APPROVED",
                "reason": "Không đủ quyền để phê duyệt.",
            },
        )
        assert response.status_code == 403


def test_polygon_area_is_validated_computed_and_role_scoped():
    polygon = {
        "type": "Polygon",
        "coordinates": [
            [
                [105.6350, 10.4600],
                [105.6380, 10.4605],
                [105.6372, 10.4630],
                [105.6344, 10.4622],
                [105.6350, 10.4600],
            ]
        ],
    }
    with TestClient(app) as farmer:
        login(farmer, "FARMER")
        created = farmer.post(
            "/api/farmer/areas",
            json={
                "name": "Vùng Polygon kiểm thử",
                "crop_type_id": "crop-mango-cat-chu",
                "boundary_geojson": polygon,
            },
        )
        assert created.status_code == 201, created.text
        area = created.json()["area"]
        assert area["areaSquareMeters"] > 1_000
        assert (
            area["boundaryGeojson"]["coordinates"][0][0]
            == area["boundaryGeojson"]["coordinates"][0][-1]
        )
        assert any(
            item["id"] == area["id"]
            for item in farmer.get("/api/planting-areas").json()["items"]
        )

        invalid = farmer.post(
            "/api/farmer/areas",
            json={
                "name": "Polygon tự cắt",
                "crop_type_id": "crop-mango-cat-chu",
                "boundary_geojson": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [105.63, 10.46],
                            [105.64, 10.47],
                            [105.64, 10.46],
                            [105.63, 10.47],
                            [105.63, 10.46],
                        ]
                    ],
                },
            },
        )
        assert invalid.status_code == 422

    with TestClient(app) as packer:
        login(packer, "PACKER")
        blocked = packer.patch(
            f"/api/farmer/areas/{area['id']}",
            json={
                "name": "Không được sửa",
                "crop_type_id": "crop-mango-cat-chu",
                "boundary_geojson": polygon,
            },
        )
        assert blocked.status_code == 403

    with TestClient(app) as admin:
        login(admin, "ADMIN")
        response = admin.post(
            "/api/lots",
            json={
                "code": "ADMIN-CANNOT-CREATE",
                "name": "Lô không hợp lệ",
                "crop": "Xoài",
                "growing_area_id": "area-cl-02",
                "quantity_kg": 10,
                "harvest_date": "2026-12-01",
            },
        )
        assert response.status_code == 403


def test_full_farmer_packer_qa_customer_admin_workflow_and_persistence():
    code = f"E2E-{uuid.uuid4().hex[:8].upper()}"

    with TestClient(app) as farmer:
        login(farmer, "FARMER")
        created = farmer.post(
            "/api/lots",
            headers={"Idempotency-Key": f"create-{code}"},
            json={
                "code": code,
                "name": "Xoài Cát Chu kiểm thử xuyên vai trò",
                "crop": "Xoài Cát Chu",
                "growing_area_id": "area-cl-02",
                "quantity_kg": 125,
                "harvest_date": "2026-12-01",
            },
        )
        assert created.status_code == 201, created.text
        lot = created.json()["lot"]
        handed_over = farmer.post(
            f"/api/lots/{lot['id']}/handover",
            headers={"Idempotency-Key": f"handover-{code}"},
            json={"expected_version": lot["version"]},
        )
        assert handed_over.status_code == 200, handed_over.text
        lot = handed_over.json()["lot"]
        assert lot["status"] == "HANDOVER_PENDING"

    with TestClient(app) as packer:
        login(packer, "PACKER")
        dashboard = packer.get("/api/dashboard").json()
        visible = next(item for item in dashboard["lots"] if item["code"] == code)
        received = packer.post(
            f"/api/lots/{visible['id']}/receive",
            headers={"Idempotency-Key": f"receive-{code}"},
            json={"expected_version": visible["version"], "received_kg": 123},
        )
        assert received.status_code == 200, received.text
        lot = received.json()["lot"]
        assert lot["status"] == "RECEIVED"
        from facility_helpers import input_result
        lot=input_result(packer,lot)
        packaged = packer.post(
            f"/api/lots/{lot['id']}/package",
            headers={"Idempotency-Key": f"package-{code}"},
            json={
                "expected_version": lot["version"],
                "packaged_kg": 118,
                "handler_name": "Trần Hoài An",
                "qa_org_id": "org-enterprise",
                "steps": "Phân loại, làm sạch và đóng thùng",
            },
        )
        assert packaged.status_code == 200, packaged.text
        lot = packaged.json()["lot"]
        assert lot["status"] == "QA_PENDING"

    with TestClient(app) as qa:
        login(qa, "QA")
        dashboard = qa.get("/api/dashboard").json()
        visible = next(item for item in dashboard["lots"] if item["code"] == code)
        approved = qa.post(
            f"/api/lots/{visible['id']}/qa-review",
            headers={"Idempotency-Key": f"qa-{code}"},
            json={
                "expected_version": visible["version"],
                "decision": "APPROVED",
                "reason": "Hồ sơ liên kết đầy đủ và các tiêu chí đều đạt.",
            },
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["lot"]["status"] == "APPROVED"

    with TestClient(app) as public:
        trace = public.get(f"/api/public/trace/{code}")
        assert trace.status_code == 200, trace.text
        assert trace.json()["packagedKg"] == 118
        assert trace.json()["blockchain"]["integrated"] is False
        assert public.get(f"/api/public/trace/{code}/qr.svg").status_code == 200
        feedback = public.post(
            f"/api/public/trace/{code}/feedback",
            json={
                "feedback_type": "TRACEABILITY",
                "description": "Thông tin truy xuất rõ ràng và đầy đủ.",
            },
        )
        assert feedback.status_code == 201

    with TestClient(app) as customer:
        login(customer, "CUSTOMER")
        lots = customer.get("/api/dashboard").json()["lots"]
        assert any(item["code"] == code for item in lots)

    with TestClient(app) as admin:
        login(admin, "ADMIN")
        logs = admin.get("/api/admin/audit-logs?limit=500").json()["items"]
        actions = {item["action"] for item in logs if item["recordId"]}
        assert {
            "LOT_CREATED",
            "LOT_HANDOVER",
            "LOT_RECEIVED",
            "PACKAGING_COMPLETED",
            "QA_APPROVED",
        } <= actions
        assert admin.get("/api/admin/rbac").status_code == 200
        system = admin.get("/api/admin/system-status").json()
        assert system["database"]["status"] == "CONNECTED"
        assert system["blockchain"]["status"] == "NOT_CONNECTED"


def test_public_trace_handles_missing_and_non_public_products():
    with TestClient(app) as client:
        assert client.get("/api/public/trace/DOES-NOT-EXIST").status_code == 404
        assert client.get("/api/public/trace/XOAI-004").status_code == 403
        approved = client.get("/api/public/trace/XOAI-001")
        assert approved.status_code == 200
        assert approved.json()["blockchain"]["integrated"] is False
