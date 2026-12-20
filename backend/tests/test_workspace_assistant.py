from test_upgrade import client_for, create_received


def test_feed_requires_staff_and_scopes_role_links():
    with client_for() as guest, client_for("CUSTOMER") as consumer:
        assert guest.get("/api/assistant/workspace").status_code == 401
        assert consumer.get("/api/assistant/workspace").status_code == 403
    pages = {"FARMER": {"mua-vu", "lo-nong-san"}, "PACKER": {"dong-goi", "kho-thanh-pham", "tiep-nhan-dong-goi", "kiem-duyet"}, "QA": {"kiem-duyet", "ho-so-qa"}, "ADMIN": {"giam-sat-chuoi", "cai-dat"}}
    for role, allowed in pages.items():
        with client_for(role) as client:
            response = client.get("/api/assistant/workspace")
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["checkedAt"]
            assert "password" not in response.text and "private_key" not in response.text
            for item in data["items"]:
                assert item["href"].split("?")[0].removeprefix("/dashboard/") in allowed
                assert item["source"] in {"RULES", "WORKFLOW", "UNSPECIFIED"}
                assert item["evidence"]


def test_reminders_are_live_grounded_and_model_independent():
    with client_for("FARMER") as farmer, client_for("PACKER") as packer:
        lot = create_received(farmer, packer, quantity=9)
        response = farmer.post("/api/assistant/workspace", json={"question": "Hôm nay cần làm gì?"})
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["source"] == "DATABASE_RETRIEVAL" and data["status"] == "RETRIEVED"
        assert all(item["evidence"] for item in data["items"])
        assert not any(item["code"] == "HANDOVER_READY" and item["lotId"] == lot["id"] for item in data["items"])
        # A selected lot is authorized before workspace retrieval or external AI.
        denied = packer.post("/api/assistant/workspace", json={"question": "Có bất thường nào?", "lot_id": "unknown-lot"})
        assert denied.status_code in {403, 404}
        english = farmer.post("/api/assistant/workspace", json={"question": "What tasks need attention?", "locale": "en"}, headers={"Accept-Language": "en"})
        assert english.status_code == 200 and english.json()["status"] == "RETRIEVED"


def test_unknown_question_does_not_invent_an_answer_without_a_model():
    with client_for("FARMER") as farmer:
        result = farmer.post("/api/assistant/workspace", json={"question": "Can you predict next year's weather?", "locale": "en"}, headers={"Accept-Language": "en"})
        assert result.status_code == 200, result.text
        data = result.json()
        assert data["status"] == "AI_UNAVAILABLE" and data["answer"] is None
        assert data["data"]["responseLanguage"] == "English"
        assert "fullName" not in data["data"] and "email" not in data["data"]


def test_confirmed_alert_stays_until_resolved():
    with client_for("FARMER") as farmer, client_for("PACKER") as packer, client_for("ADMIN") as admin:
        lot = create_received(farmer, packer, quantity=11)
        # Explicit missing-document fixture; do not depend on earlier tests' alerts.
        from app.database import SessionLocal
        from app.models import LotCultivationLog
        with SessionLocal() as db:
            db.query(LotCultivationLog).filter_by(lot_id=lot['id']).delete()
            db.commit()
        analysis = admin.post(f"/api/lots/{lot['id']}/risk-analysis", json={})
        assert analysis.status_code == 200, analysis.text
        alerts = admin.get(f"/api/lots/{lot['id']}/alerts").json()["items"]
        assert alerts
        alert = alerts[0]
        assert admin.post(f"/api/admin/control/alerts/{alert['id']}/assign",json={'assignee_id':'packer-demo','reason':'Synthetic facility QA assignment'}).status_code==200
        assert admin.post(f"/api/admin/control/alerts/{alert['id']}/assign",json={'assignee_id':'qa-demo','reason':'Foreign QA assignment must be blocked'}).status_code==422
        for status, present in [("CONFIRMED", True), ("RESOLVED", False)]:
            result = admin.patch(f"/api/alerts/{alert['id']}", json={"status": status, "note": "Synthetic test verification against recorded evidence"})
            assert result.status_code == 200, result.text
            items = admin.get("/api/assistant/workspace").json()["items"]
            assert any(item["id"] == alert["id"] for item in items) is present
