from datetime import timedelta
import io
import uuid

from PIL import Image
from app.farming import today
from app.database import SessionLocal
from app.models import CropSeason, LotCultivationLog, ChainOutbox, HarvestLot, BatchEdge
from test_upgrade import client_for, approve


def post(client, path, body, expected=201, key=None):
    response = client.post(
        path, json=body, headers={"Idempotency-Key": key} if key else {}
    )
    assert response.status_code == expected, response.text
    return response.json()


def setup_season(farmer):
    start = today() - timedelta(days=10)
    area = post(
        farmer,
        "/api/farmer/areas",
        {
            "name": "Vùng workflow " + uuid.uuid4().hex[:8],
            "crop_name": "Đậu xanh",
            "boundary_geojson": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [105, 10],
                        [105.001, 10],
                        [105.001, 10.001],
                        [105, 10.001],
                        [105, 10],
                    ]
                ],
            },
        },
    )["area"]
    body = {
        "area_id": area["id"],
        "name": "Vụ thử nhiều đợt",
        "variety": "ĐX 208",
        "start_date": str(start),
        "actual_area_ha": 1,
        "expected_yield_kg": 100,
        "expected_harvest_date": str(today() + timedelta(days=5)),
    }
    key = uuid.uuid4().hex
    season = post(farmer, "/api/farmer/seasons", body, key=key)["season"]
    assert (
        post(farmer, "/api/farmer/seasons", body, key=key)["season"]["id"]
        == season["id"]
    )
    return area, season


def record(farmer, area, season, kind, data, days=2, task_id=None):
    when = today() - timedelta(days=days)
    return post(
        farmer,
        "/api/farmer/cultivation-logs",
        {
            "area_id": area["id"],
            "season_id": season["id"],
            "log_date": str(when),
            "occurred_at": str(when) + "T08:30:00+07:00",
            "activity_type": kind,
            "activity_detail": "Đã thực hiện công việc tại vùng thử",
            "activity_data": data,
            "task_id": task_id,
        },
    )


def test_farmer_full_workflow_calendar_multiple_harvest_partial_handover_and_customer():
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
        client_for("CUSTOMER") as consumer,
    ):
        area, s = setup_season(farmer)
        with client_for("ADMIN") as admin:
            post(
                admin,
                "/api/admin/checklists",
                {
                    "crop_type_id": area["cropTypeId"],
                    "criteria": ["Đối chiếu nhật ký và nguồn gốc trong bài kiểm thử"],
                },
            )
            post(
                admin,
                "/api/admin/catalogs/products",
                {
                    "crop_type_id": area["cropTypeId"],
                    "name": "Sản phẩm workflow thử nghiệm",
                    "gtin": "09999999999994",
                },
            )
        record(farmer, area, s, "SOWING", {"method": "Gieo hàng", "area_ha": 1}, days=9)
        task = post(
            farmer,
            f"/api/farmer/seasons/{s['id']}/tasks",
            {
                "activity_type": "IRRIGATION",
                "title": "Tưới khu phía Đông",
                "planned_at": str(today() - timedelta(days=2)) + "T08:00:00+07:00",
            },
        )["task"]
        irrigation = record(
            farmer,
            area,
            s,
            "IRRIGATION",
            {"amount": 500, "unit": "lít", "method": "Nhỏ giọt", "area_ha": 1},
            task_id=task["id"],
        )
        record(
            farmer,
            area,
            s,
            "FERTILIZER",
            {
                "product": "Phân hữu cơ",
                "amount": 20,
                "unit": "kg",
                "method": "Bón gốc",
                "area_ha": 1,
            },
        )
        pesticide = record(
            farmer,
            area,
            s,
            "PESTICIDE",
            {
                "product": "Sản phẩm thử",
                "amount": 2,
                "unit": "ml/lít",
                "withdrawal_days": 7,
                "withdrawal_source": "Nhãn sản phẩm thử nghiệm - chỉ kiểm tra phần mềm",
            },
            days=3,
        )
        record(
            farmer,
            area,
            s,
            "PEST_CHECK",
            {
                "pest": "Không phát hiện",
                "severity": "NONE",
                "area_ha": 1,
                "action": "Tiếp tục theo dõi",
            },
        )
        image = io.BytesIO()
        Image.new("RGB", (12, 12)).save(image, format="PNG")
        uploaded = farmer.post(
            f"/api/farmer/activities/{pesticide['activityId']}/files",
            files={"file": ("evidence.png", image.getvalue(), "image/png")},
        )
        assert uploaded.status_code == 201, uploaded.text
        hbody = {
            "harvest_date": str(today() - timedelta(days=1)),
            "quantity": 100,
            "unit": "kg",
            "initial_quality": "Loại 1",
            "notes": "Đợt đầu",
        }
        key = uuid.uuid4().hex
        first = post(farmer, f"/api/farmer/seasons/{s['id']}/harvests", hbody, key=key)[
            "lot"
        ]
        assert (
            post(farmer, f"/api/farmer/seasons/{s['id']}/harvests", hbody, key=key)[
                "lot"
            ]["id"]
            == first["id"]
        )
        second = post(
            farmer, f"/api/farmer/seasons/{s['id']}/harvests", {**hbody, "quantity": 50}
        )["lot"]
        assert first["code"] != second["code"]
        w = farmer.get("/api/farmer/workspace").json()
        snapshot = next(x for x in w["seasons"] if x["id"] == s["id"])
        assert (
            snapshot["status"] == "ACTIVE"
            and snapshot["harvestedKg"] == 150
            and snapshot["harvestCount"] == 2
        )
        assert next(t for t in w["tasks"] if t["id"] == task["id"])["status"] == "DONE"
        assert any(
            i["code"].startswith("PHI:")
            for i in w["insights"]
            if i["seasonId"] == s["id"]
        )
        evidence = next(
            a for a in w["activities"] if a["id"] == pesticide["activityId"]
        )["files"][0]
        assert farmer.get(evidence["url"]).content == image.getvalue()
        assert packer.get("/api/farmer/workspace").status_code == 403
        target = w["packers"][0]["id"]
        body = {
            "expected_version": first["version"],
            "target_org_id": target,
            "quantity_kg": 60,
        }
        key = uuid.uuid4().hex
        transferred = post(
            farmer, f"/api/farmer/lots/{first['id']}/handovers", body, key=key
        )
        assert (
            post(farmer, f"/api/farmer/lots/{first['id']}/handovers", body, key=key)
            == transferred
        )
        child = transferred["lot"]
        assert transferred["remainingKg"] == 40
        over = farmer.post(
            f"/api/farmer/lots/{first['id']}/handovers",
            json={**body, "expected_version": first["version"] + 1, "quantity_kg": 41},
        )
        assert over.status_code == 422
        assert (
            farmer.post(
                f"/api/lots/{first['id']}/handover",
                json={"expected_version": first["version"] + 1},
            ).status_code
            == 409
        )
        assert any(
            l["id"] == child["id"] for l in packer.get("/api/dashboard").json()["lots"]
        )
        rejected = packer.post(
            f"/api/lots/{child['id']}/reject-handover",
            json={
                "expected_version": child["version"],
                "reason": "Cơ sở chưa tiếp nhận được đợt này",
            },
        )
        assert rejected.status_code == 200, rejected.text
        with SessionLocal() as db:
            assert db.query(BatchEdge).filter_by(child_id=child["id"]).count() == 0
        assert (
            packer.post(
                f"/api/lots/{child['id']}/receive",
                json={"expected_version": child["version"] + 1, "received_kg": 60},
            ).status_code
            == 409
        )
        w = farmer.get("/api/farmer/workspace").json()
        root = next(l for l in w["lots"] if l["id"] == first["id"])
        assert root["remainingKg"] == 100 and root["allocatedKg"] == 0
        child = post(
            farmer,
            f"/api/farmer/lots/{root['id']}/handovers",
            {**body, "expected_version": root["version"]},
        )["lot"]
        received = post(
            packer,
            f"/api/lots/{child['id']}/receive",
            {"expected_version": child["version"], "received_kg": 58},
            expected=200,
        )["lot"]
        final = approve(packer, qa, received)
        inherited_files = qa.get(f"/api/lots/{final['id']}/files").json()["items"]
        assert any(f["id"] == uploaded.json()["id"] for f in inherited_files)
        passport = consumer.get("/api/public/trace/" + final["code"])
        assert passport.status_code == 200, passport.text
        public = passport.json()
        assert any(a["activity"] == "IRRIGATION" for a in public["cultivationLogs"])
        assert any(node["id"] == first["id"] for node in public["genealogy"]["nodes"])
        assert any(x["id"] == s["id"] for x in public["growingSeasons"])
        w = farmer.get("/api/farmer/workspace").json()
        root = next(l for l in w["lots"] if l["id"] == first["id"])
        assert root["remainingKg"] == 40 and root["allocatedKg"] == 60
        assert any(i["code"] == "MASS_DISCREPANCY" for i in w["insights"])
        with client_for("FARMER") as fresh_device:
            persisted = fresh_device.get("/api/farmer/workspace").json()
            assert (
                next(l for l in persisted["lots"] if l["id"] == root["id"])[
                    "remainingKg"
                ]
                == 40
            )
            assert any(
                a["id"] == irrigation["activityId"] for a in persisted["activities"]
            )
        with SessionLocal() as db:
            assert db.get(CropSeason, s["id"]).status == "ACTIVE"
            assert (
                db.query(LotCultivationLog).filter_by(lot_id=child["id"]).count() >= 6
            )
            assert db.query(ChainOutbox).filter_by(entity_id=s["id"]).count() >= 1
            assert db.get(HarvestLot, child["id"]).season_id == s["id"]


def test_season_validation_task_states_and_no_invented_ai():
    with client_for("FARMER") as farmer, client_for("PACKER") as packer:
        area, s = setup_season(farmer)
        url = f"/api/farmer/seasons/{s['id']}/harvests"
        assert (
            farmer.post(
                url,
                json={
                    "harvest_date": str(today() - timedelta(days=1)),
                    "quantity": 10,
                    "initial_quality": "Loại 1",
                },
            ).status_code
            == 422
        )
        # Required structured fields cannot be skipped or poisoned with arbitrary values.
        base = {
            "area_id": area["id"],
            "season_id": s["id"],
            "log_date": str(today() - timedelta(days=1)),
            "activity_type": "IRRIGATION",
            "activity_detail": "Nội dung thực tế",
        }
        for invalid in [
            {},
            {"amount": -5},
            {"amount": 1, "unit": "lít", "method": "Tưới", "area_ha": 2},
            {"random": "hallucination"},
        ]:
            assert (
                farmer.post(
                    "/api/farmer/cultivation-logs",
                    json={**base, "activity_data": invalid},
                ).status_code
                == 422
            )
        assert (
            farmer.post(
                "/api/farmer/cultivation-logs",
                json={
                    **base,
                    "activity_type": "PESTICIDE",
                    "activity_data": {
                        "product": "Thuốc thử",
                        "amount": 1,
                        "unit": "ml",
                        "withdrawal_days": 3,
                    },
                },
            ).status_code
            == 422
        )
        t = post(
            farmer,
            f"/api/farmer/seasons/{s['id']}/tasks",
            {
                "activity_type": "FERTILIZER",
                "title": "Bón phân theo kế hoạch",
                "planned_at": str(today() + timedelta(days=1)) + "T09:00:00+07:00",
            },
        )["task"]
        assert (
            farmer.post(
                "/api/farmer/cultivation-logs",
                json={
                    **base,
                    "task_id": t["id"],
                    "activity_data": {
                        "amount": 1,
                        "unit": "lít",
                        "method": "Tưới",
                        "area_ha": 1,
                    },
                },
            ).status_code
            == 409
        )
        assert (
            packer.post(
                f"/api/farmer/tasks/{t['id']}/cancel", json={"expected_version": 1}
            ).status_code
            == 403
        )
        assert (
            farmer.post(
                f"/api/farmer/tasks/{t['id']}/cancel", json={"expected_version": 2}
            ).status_code
            == 409
        )
        assert (
            farmer.post(
                f"/api/farmer/tasks/{t['id']}/cancel", json={"expected_version": 1}
            ).status_code
            == 200
        )
        summary = farmer.post(f"/api/farmer/seasons/{s['id']}/summary", json={})
        assert summary.status_code == 200, summary.text
        assert summary.json()["analysis"]["status"] == "AI_UNAVAILABLE"
        assert summary.json()["analysis"]["answer"] is None
        assert all(
            i["source"] == "RULES" and i["evidence"] for i in summary.json()["rules"]
        )


def test_cross_farm_scope_versions_and_closed_season():
    with (
        client_for("FARMER") as farmer,
        client_for("ADMIN") as admin,
        client_for() as other,
    ):
        area, season = setup_season(farmer)
        org = post(
            admin,
            "/api/admin/organizations",
            {"name": "Nông hộ kiểm thử độc lập", "org_type": "FARMER_COOP"},
        )
        email = uuid.uuid4().hex + "@test.invalid"
        password = "Synthetic-test-only-826!"
        post(
            admin,
            "/api/admin/users",
            {
                "email": email,
                "full_name": "Nông hộ độc lập",
                "password": password,
                "organization_id": org["id"],
                "role": "FARMER",
            },
        )
        post(
            other,
            "/api/auth/login",
            {"email": email, "password": password},
            expected=200,
        )
        assert other.get("/api/farmer/workspace").json()["areas"] == []
        assert all(
            h["action"] == "LOGIN"
            for h in other.get("/api/farmer/workspace").json()["history"]
        )
        assert (
            other.post(
                f"/api/farmer/seasons/{season['id']}/summary", json={}
            ).status_code
            == 404
        )
        assert (
            other.post(
                f"/api/farmer/seasons/{season['id']}/tasks",
                json={
                    "activity_type": "IRRIGATION",
                    "title": "Trái phạm vi",
                    "planned_at": str(today()) + "T08:00:00+07:00",
                },
            ).status_code
            == 404
        )
        body = {
            "area_id": area["id"],
            "name": season["name"],
            "start_date": season["startDate"],
            "actual_area_ha": 1,
            "status": "ACTIVE",
            "expected_version": 1,
        }
        response = farmer.patch(f"/api/farmer/seasons/{season['id']}", json=body)
        assert response.status_code == 200, response.text
        assert (
            farmer.patch(f"/api/farmer/seasons/{season['id']}", json=body).status_code
            == 409
        )
        assert (
            other.patch(
                f"/api/farmer/seasons/{season['id']}",
                json={**body, "expected_version": 2},
            ).status_code
            == 404
        )
        assert (
            farmer.patch(
                f"/api/farmer/seasons/{season['id']}",
                json={**body, "status": "COMPLETED", "expected_version": 2},
            ).status_code
            == 422
        )
        record(
            farmer,
            area,
            season,
            "SOWING",
            {"method": "Gieo hàng", "area_ha": 1},
            days=3,
        )
        lot = post(
            farmer,
            f"/api/farmer/seasons/{season['id']}/harvests",
            {
                "harvest_date": str(today() - timedelta(days=1)),
                "quantity": 10,
                "initial_quality": "Chưa phân loại",
            },
        )["lot"]
        assert (
            other.post(
                f"/api/farmer/lots/{lot['id']}/handovers",
                json={
                    "expected_version": lot["version"],
                    "target_org_id": "org-packer",
                    "quantity_kg": 1,
                },
            ).status_code
            == 403
        )
        assert (
            farmer.patch(
                f"/api/farmer/seasons/{season['id']}",
                json={**body, "status": "CANCELLED", "expected_version": 2},
            ).status_code
            == 409
        )

        result = farmer.patch(
            f"/api/farmer/seasons/{season['id']}",
            json={**body, "status": "COMPLETED", "expected_version": 2},
        )
        assert result.status_code == 200, result.text
        assert result.json()["season"]["endDate"] == str(today())
        assert (
            farmer.post(
                f"/api/farmer/seasons/{season['id']}/harvests",
                json={
                    "harvest_date": str(today()),
                    "quantity": 5,
                    "initial_quality": "Loại 1",
                },
            ).status_code
            == 422
        )
        assert (
            farmer.patch(
                f"/api/farmer/seasons/{season['id']}",
                json={**body, "expected_version": 3},
            ).status_code
            == 409
        )


def test_concurrent_partial_allocations_never_overdraw():
    from concurrent.futures import ThreadPoolExecutor

    with client_for("FARMER") as farmer:
        area, s = setup_season(farmer)
        record(farmer, area, s, "SOWING", {"method": "Gieo hàng", "area_ha": 1}, days=3)
        lot = post(
            farmer,
            f"/api/farmer/seasons/{s['id']}/harvests",
            {
                "harvest_date": str(today() - timedelta(days=1)),
                "quantity": 10,
                "initial_quality": "Loại 1",
            },
        )["lot"]
        target = farmer.get("/api/farmer/workspace").json()["packers"][0]["id"]
        with client_for("FARMER") as device_one, client_for("FARMER") as device_two:

            def allocate(client):
                return client.post(
                    f"/api/farmer/lots/{lot['id']}/handovers",
                    json={
                        "expected_version": lot["version"],
                        "target_org_id": target,
                        "quantity_kg": 7,
                    },
                )

            with ThreadPoolExecutor(2) as pool:
                responses = list(pool.map(allocate, [device_one, device_two]))
            assert sorted(r.status_code for r in responses) == [201, 409], [
                r.text for r in responses
            ]
        root = next(
            l
            for l in farmer.get("/api/farmer/workspace").json()["lots"]
            if l["id"] == lot["id"]
        )
        assert root["remainingKg"] == 3 and root["allocatedKg"] == 7
