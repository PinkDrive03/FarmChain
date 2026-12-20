from __future__ import annotations

import io
import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from app.main import app
from app.database import SessionLocal, Base, engine, migrate_database
from app.models import (
    HarvestLot,
    AuthSession,
    StorageConditionRecord,
    ChainOutbox,
    UserAccount,
    CultivationLog,
    CultivationActivity,
    CropSeason,
)
from app.canonical import data_hash
from test_rbac import ACCOUNTS, PASSWORD


def client_for(role=None):
    client = TestClient(app, client=("test-" + uuid.uuid4().hex, 50000))
    if role:
        response = client.post(
            "/api/auth/login", json={"email": ACCOUNTS[role], "password": PASSWORD}
        )
        assert response.status_code == 200, response.text
    return client


def create_received(farmer, packer, quantity=100):
    code = "UP-" + uuid.uuid4().hex[:12].upper()
    response = farmer.post(
        "/api/lots",
        json={
            "code": code,
            "name": "Lô kiểm thử",
            "crop": "Xoài Cát Chu",
            "growing_area_id": "area-cl-02",
            "quantity_kg": quantity,
            "harvest_date": "2026-12-01",
        },
    )
    assert response.status_code == 201, response.text
    lot = response.json()["lot"]
    response = farmer.post(
        f"/api/lots/{lot['id']}/handover", json={"expected_version": lot["version"]}
    )
    assert response.status_code == 200, response.text
    lot = response.json()["lot"]
    response = packer.post(
        f"/api/lots/{lot['id']}/receive",
        json={"expected_version": lot["version"], "received_kg": quantity},
    )
    assert response.status_code == 200, response.text
    from facility_helpers import input_result
    return input_result(packer,response.json()["lot"])


def approve(packer, qa, lot):
    from facility_helpers import input_result
    view=next(l for l in packer.get('/api/packer/workspace').json()['lots'] if l['id']==lot['id'])
    if view['inputQuality']['status']!='APPROVED':lot=input_result(packer,lot)
    response = packer.post(
        f"/api/lots/{lot['id']}/package",
        json={
            "expected_version": lot["version"],
            "packaged_kg": lot["availableKg"],
            "handler_name": "Nhân viên kiểm thử",
            "qa_org_id": qa.get("/api/auth/me").json()["user"]["organizationId"],
            "steps": "Kiểm tra và đóng gói",
        },
    )
    assert response.status_code == 200, response.text
    lot = response.json()["lot"]
    response = qa.post(
        f"/api/lots/{lot['id']}/qa-review",
        json={
            "expected_version": lot["version"],
            "decision": "APPROVED",
            "reason": "QA xác nhận hồ sơ thử nghiệm đạt yêu cầu.",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["lot"]


def test_split_merge_dispatch_recall_public_passport_and_cross_device():
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
        client_for() as consumer,
    ):
        parent = create_received(farmer, packer)
        response = packer.post(
            "/api/batches/transform",
            headers={"Idempotency-Key": "split-" + parent["id"]},
            json={
                "inputs": [
                    {
                        "lot_id": parent["id"],
                        "expected_version": parent["version"],
                        "quantity_kg": "100.000",
                    }
                ],
                "outputs": [
                    {"code": "S1-" + parent["code"], "quantity_kg": "60.000"},
                    {"code": "S2-" + parent["code"], "quantity_kg": "35.000"},
                ],
                "loss_kg": "5.000",
                "note": "Phân loại có hao hụt cân thực tế.",
            },
        )
        assert response.status_code == 201, response.text
        a, b = response.json()["lots"]
        assert a["availableKg"] + b["availableKg"] == 95
        parent_now = farmer.get("/api/lots/" + parent["id"]).json()["lot"]
        assert parent_now["status"] == "CONSUMED"
        merged = packer.post(
            "/api/batches/transform",
            json={
                "inputs": [
                    {
                        "lot_id": l["id"],
                        "expected_version": l["version"],
                        "quantity_kg": str(l["availableKg"]),
                    }
                    for l in (a, b)
                ],
                "outputs": [{"code": "M-" + parent["code"], "quantity_kg": "94.000"}],
                "loss_kg": "1.000",
                "note": "Gộp hai phần đã phân loại.",
            },
        )
        assert merged.status_code == 201, merged.text
        final = approve(packer, qa, merged.json()["lots"][0])
        issued = packer.post(
            f"/api/lots/{final['id']}/qr", json={"expected_version": final["version"]}
        )
        assert issued.status_code == 200, issued.text
        assert issued.json()["url"].endswith("/trace/" + final["code"])
        passport = consumer.get("/api/public/trace/" + final["code"])
        assert passport.status_code == 200, passport.text
        assert len(passport.json()["genealogy"]["nodes"]) == 4
        assert passport.json()["blockchain"]["integrated"] is False
        assert passport.json()["blockchain"]["status"] == "NOT_ANCHORED"
        assert consumer.get(
            "/api/public/trace/" + final["code"] + "/qr.svg"
        ).content.startswith(b"<?xml")
        bad = packer.post(
            f"/api/lots/{final['id']}/dispatch",
            json={
                "expected_version": final["version"],
                "quantity_kg": "95",
                "recipient_org_id": "org-customer",
            },
        )
        assert bad.status_code == 422
        shipped = packer.post(
            f"/api/lots/{final['id']}/dispatch",
            headers={"Idempotency-Key": "ship-" + final["id"]},
            json={
                "expected_version": final["version"],
                "quantity_kg": "40",
                "recipient_org_id": "org-customer",
            },
        )
        assert shipped.status_code == 201, shipped.text
        assert shipped.json()["lot"]["availableKg"] == 54
        # Recall the original source, including all descendants and dispatched product.
        with client_for("ADMIN") as admin:
            root = admin.get("/api/lots/" + parent["id"]).json()["lot"]
            recalled = admin.post(
                "/api/lots/" + parent["id"] + "/recall",
                json={
                    "expected_version": root["version"],
                    "reason": "Kiểm thử thu hồi toàn bộ phả hệ.",
                    "action": "RECALLED",
                },
            )
            assert recalled.status_code == 200, recalled.text
            assert len(recalled.json()["affectedCodes"]) == 4
            assert len(recalled.json()["dispatches"]) == 1
        again = consumer.get("/api/public/trace/" + final["code"])
        assert again.status_code == 200
        assert again.json()["status"] == "RECALLED"
        assert again.json()["recall"]["active"] is True
        assert "THU HỒI" in again.json()["qa"]["reason"]
        assert (
            packer.post(
                "/api/lots/" + final["id"] + "/dispatch",
                json={
                    "expected_version": shipped.json()["lot"]["version"] + 1,
                    "quantity_kg": "1",
                    "recipient_org_id": "org-customer",
                },
            ).status_code
            == 409
        )
        fallback = consumer.post(
            "/api/public/trace/" + final["code"] + "/assistant",
            json={"question": "Sản phẩm có bị thu hồi không?"},
        )
        assert fallback.status_code == 200, fallback.text
        assert fallback.json()["status"] == "PUBLIC_RECORD_ANSWER"
        assert "THU HỒI" in fallback.json()["answer"]
        assert fallback.json()["references"][0]["value"]["active"]
        assert fallback.json()["source"] == "DATABASE_RETRIEVAL"
        assert packer.get("/api/notifications").json()["items"]
    with client_for("FARMER") as another_device:
        assert (
            another_device.get("/api/lots/" + parent["id"]).json()["lot"]["status"]
            == "RECALLED"
        )


def test_mass_violations_idempotency_and_stale_updates_are_rejected_atomically():
    with client_for("FARMER") as farmer, client_for("PACKER") as packer:
        lot = create_received(farmer, packer, 10)
        body = {
            "inputs": [
                {
                    "lot_id": lot["id"],
                    "quantity_kg": "11",
                    "expected_version": lot["version"],
                }
            ],
            "outputs": [{"code": "BAD-" + lot["code"], "quantity_kg": "11"}],
            "note": "Vượt khối lượng tồn.",
        }
        assert packer.post("/api/batches/transform", json=body).status_code == 422
        assert packer.get("/api/lots/" + lot["id"]).json()["availableKg"] == 10
        key = "pack-" + uuid.uuid4().hex
        payload = {
            "expected_version": lot["version"],
            "packaged_kg": 9,
            "handler_name": "Kiểm thử",
            "steps": "Đóng gói lô kiểm thử",
        }
        first = packer.post(
            "/api/lots/" + lot["id"] + "/package",
            headers={"Idempotency-Key": key},
            json=payload,
        )
        assert first.status_code == 200, first.text
        repeat = packer.post(
            "/api/lots/" + lot["id"] + "/package",
            headers={"Idempotency-Key": key},
            json=payload,
        )
        assert repeat.status_code == 200 and repeat.json() == first.json()
        assert (
            packer.post(
                "/api/lots/" + lot["id"] + "/package",
                headers={"Idempotency-Key": key},
                json={**payload, "packaged_kg": 8},
            ).status_code
            == 409
        )
        assert (
            packer.post("/api/lots/" + lot["id"] + "/package", json=payload).status_code
            == 409
        )
        with SessionLocal() as db:
            assert (
                db.query(StorageConditionRecord).filter_by(lot_id=lot["id"]).count()
                == 0
            )
            assert (
                db.query(ChainOutbox)
                .filter_by(entity_id=lot["id"], event_type="PACKAGED")
                .count()
                == 1
            )


def test_organization_isolation_notifications_and_session_hashing():
    suffix = uuid.uuid4().hex[:8]
    with client_for("ADMIN") as admin:
        org = admin.post(
            "/api/admin/organizations",
            json={"name": "Tổ chức thử nghiệm " + suffix, "org_type": "FARMER_COOP"},
        ).json()["id"]
        result = admin.post(
            "/api/admin/users",
            json={
                "email": suffix + "@isolation.demo",
                "full_name": "Kiểm thử cách ly",
                "password": "TestIsolation@123",
                "organization_id": org,
                "role": "FARMER",
            },
        )
        assert result.status_code == 201, result.text
    with client_for() as outsider:
        assert (
            outsider.post(
                "/api/auth/login",
                json={
                    "email": suffix + "@isolation.demo",
                    "password": "TestIsolation@123",
                },
            ).status_code
            == 200
        )
        assert outsider.get("/api/lots/lot-xoai-004").status_code == 403
        assert outsider.get("/api/dashboard").json()["lots"] == []
        assert outsider.get("/api/notifications").json()["items"] == []
        token = outsider.cookies.get("farmchain_session")
        with SessionLocal() as db:
            assert db.get(AuthSession, token) is None
            import hashlib

            assert (
                db.get(AuthSession, hashlib.sha256(token.encode()).hexdigest())
                is not None
            )
    with client_for("CUSTOMER") as consumer:
        assert consumer.get("/api/lots/lot-xoai-001").status_code == 403
        assert consumer.get("/api/admin/blockchain/events").status_code == 403
        assert consumer.post("/api/lots/lot-xoai-001/risk-analysis").status_code == 403


def test_polygon_rejects_wrong_province_and_ellipsoid_area_survives_refresh():
    polygon = {
        "type": "Polygon",
        "coordinates": [
            [
                [105.0, 10.0],
                [105.001, 10.0],
                [105.001, 10.001],
                [105.0, 10.001],
                [105.0, 10.0],
            ]
        ],
    }
    with client_for("FARMER") as farmer:
        assert len(farmer.get("/api/geo/provinces").json()["items"]) == 34
        body = {
            "name": "Vùng kiểm thử nhỏ",
            "crop_type_id": "crop-mango-cat-chu",
            "boundary_geojson": polygon,
        }
        assert (
            farmer.post(
                "/api/farmer/areas", json={**body, "province_code": "82"}
            ).status_code
            == 422
        )
        created = farmer.post("/api/farmer/areas", json=body)
        assert created.status_code == 201, created.text
        area = created.json()["area"]
        assert 12000 < area["areaSquareMeters"] < 12500
        assert area["provinceCode"] is None
        stored = farmer.get("/api/planting-areas").json()["items"]
        assert (
            next(a for a in stored if a["id"] == area["id"])["boundaryGeojson"]
            == area["boundaryGeojson"]
        )
        # Collinear self-touching/overlapping edges must be rejected.
        invalid = {
            "type": "Polygon",
            "coordinates": [
                [
                    [105, 10],
                    [105.01, 10],
                    [105.005, 10],
                    [105.01, 10.01],
                    [105, 10.01],
                    [105, 10],
                ]
            ],
        }
        assert (
            farmer.post(
                "/api/farmer/areas", json={**body, "boundary_geojson": invalid}
            ).status_code
            == 422
        )


def test_rule_risk_findings_have_database_evidence_and_cannot_self_approve():
    with client_for("FARMER") as farmer, client_for("PACKER") as packer:
        lot = create_received(farmer, packer, 11)
        with SessionLocal() as db:
            log = db.query(CultivationLog).filter_by(area_id="area-cl-02").first()
            activity = (
                db.query(CultivationActivity).filter_by(log_id=log.log_id).first()
            )
            duplicate = CultivationActivity(
                activity_id="dup-" + uuid.uuid4().hex[:20],
                log_id=log.log_id,
                uom_id=activity.uom_id,
                performed_by_user_id=activity.performed_by_user_id,
                activity_type=activity.activity_type,
                activity_detail=activity.activity_detail,
                quantity=activity.quantity,
                performer_name=activity.performer_name,
                activity_at=activity.activity_at,
            )
            db.add(duplicate)
            db.commit()
        response = farmer.post("/api/lots/" + lot["id"] + "/risk-analysis")
        assert response.status_code == 200, response.text
        assert response.json()["source"] == "DETERMINISTIC_RULES"
        duplicates = [
            f for f in response.json()["findings"] if f["type"] == "DUPLICATE_LOG"
        ]
        assert duplicates and len(duplicates[0]["evidence"]["activityIds"]) == 2
        assert response.json()["score"] >= 15
        assert (
            farmer.post(
                "/api/lots/" + lot["id"] + "/qa-review",
                json={
                    "expected_version": lot["version"],
                    "decision": "APPROVED",
                    "reason": "Không được tự duyệt.",
                },
            ).status_code
            == 403
        )


def test_database_optimistic_concurrency_and_append_only_guards():
    with SessionLocal() as first, SessionLocal() as second:
        a = first.get(HarvestLot, "lot-xoai-004")
        b = second.get(HarvestLot, "lot-xoai-004")
        a.record_version += 1
        first.commit()
        b.record_version += 1
        with pytest.raises(StaleDataError):
            second.commit()
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(
                update(Base.metadata.tables["audit_log"]).values(reason="Tampering")
            )
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(
                update(Base.metadata.tables["harvest_lot"])
                .where(Base.metadata.tables["harvest_lot"].c.lot_id == "lot-xoai-004")
                .values(available_kg=-1)
            )


def test_upload_validation_and_private_download_scope():
    image = io.BytesIO()
    Image.new("RGB", (8, 8), "green").save(image, format="PNG")
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for() as public,
    ):
        lot = create_received(farmer, packer, 10)
        rejected = farmer.post(
            "/api/lots/" + lot["id"] + "/files",
            files={"file": ("evil.svg", b"<svg><script/></svg>", "image/svg+xml")},
        )
        assert rejected.status_code == 422, rejected.text
        uploaded = farmer.post(
            "/api/lots/" + lot["id"] + "/files",
            files={"file": ("../../photo.png", image.getvalue(), "image/png")},
        )
        assert uploaded.status_code == 201, uploaded.text
        file_id = uploaded.json()["id"]
        result = farmer.get("/api/lots/" + lot["id"] + "/files/" + file_id)
        assert result.status_code == 200 and result.content == image.getvalue()
        assert (
            public.get("/api/lots/" + lot["id"] + "/files/" + file_id).status_code
            == 401
        )


def test_security_csrf_limits_and_public_privacy():
    with client_for() as client:
        assert (
            client.post(
                "/api/auth/login",
                headers={"Origin": "https://evil.invalid"},
                json={"email": ACCOUNTS["ADMIN"], "password": PASSWORD},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/auth/login",
                data={"email": ACCOUNTS["ADMIN"], "password": PASSWORD},
            ).status_code
            == 415
        )
        for _ in range(20):
            assert (
                client.post(
                    "/api/auth/login",
                    json={"email": "wrong@example.invalid", "password": "WrongPass123"},
                ).status_code
                == 401
            )
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "wrong@example.invalid", "password": "WrongPass123"},
            ).status_code
            == 429
        )
        public = client.get("/api/public/trace/XOAI-001")
        assert public.status_code == 200
        raw = public.text
        assert (
            PASSWORD not in raw
            and "password_hash" not in raw
            and "0900000001" not in raw
            and ACCOUNTS["FARMER"] not in raw
        )
        assert "Nguyễn Minh" not in raw
        assert public.headers["cache-control"] == "no-store"


def test_canonicalization_and_migrations_are_repeatable():
    assert data_hash({"z": Decimal("1.000"), "a": "a\u0301"}) == data_hash(
        {"a": "á", "z": Decimal("1")}
    )
    migrate_database()
    migrate_database()
    with SessionLocal() as db:
        assert db.query(UserAccount).count() >= 5


def test_qa_checklist_supplements_and_versioned_corrections():
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
    ):
        lot = create_received(farmer, packer, 14)
        packaged = packer.post(
            "/api/lots/" + lot["id"] + "/package",
            json={
                "expected_version": lot["version"],
                "packaged_kg": 13,
                "handler_name": "Kiểm thử QA",
                "qa_org_id": "org-enterprise",
                "steps": "Phân loại và kiểm tra",
            },
        ).json()["lot"]
        checklist = qa.get("/api/lots/" + lot["id"] + "/checklist").json()
        results = {c["id"]: "PASS" for c in checklist["items"]}
        results[checklist["items"][0]["id"]] = "FAIL"
        rejected = qa.post(
            "/api/lots/" + lot["id"] + "/qa-review",
            json={
                "expected_version": packaged["version"],
                "decision": "APPROVED",
                "reason": "Không được duyệt khi tiêu chí chưa đạt.",
                "checklist_results": results,
            },
        )
        assert rejected.status_code == 422, rejected.text
        request = qa.post(
            "/api/lots/" + lot["id"] + "/supplement-requests",
            json={
                "target_org_id": "org-farmer",
                "content": "Vui lòng đối chiếu lại nhật ký canh tác.",
            },
        )
        assert request.status_code == 201, request.text
        response = farmer.post(
            "/api/supplement-requests/" + request.json()["id"] + "/responses",
            json={"content": "Đã kiểm tra và gửi thông tin bổ sung."},
        )
        assert response.status_code == 201, response.text
        assert (
            qa.get("/api/lots/" + lot["id"] + "/supplement-requests").json()["items"][
                0
            ]["status"]
            == "RESPONDED"
        )
        with SessionLocal() as db:
            log = (
                db.query(CultivationLog)
                .filter_by(area_id="area-cl-02", status="LOCKED")
                .first()
            )
            activity = (
                db.query(CultivationActivity).filter_by(log_id=log.log_id).first()
            )
            log_id, activity_id, original = (
                log.log_id,
                activity.activity_id,
                activity.activity_detail,
            )
        correction = farmer.post(
            "/api/farmer/cultivation-logs/" + log_id + "/corrections",
            json={
                "activity_id": activity_id,
                "activity_detail": "Hiệu chỉnh được kiểm thử có lưu lịch sử.",
                "reason": "Đối chiếu lại sổ canh tác gốc.",
            },
        )
        assert correction.status_code == 201, correction.text
        assert correction.json()["status"] == "PENDING_QA"
        approved = qa.post(
            "/api/qa/log-corrections/" + correction.json()["requestId"] + "/review",
            json={"decision": "APPROVED", "reason": "QA đã đối chiếu bằng chứng."},
        )
        assert approved.status_code == 200, approved.text
        with SessionLocal() as db:
            assert db.get(CultivationActivity, activity_id).activity_detail == original
            from app.cultivation import effective_detail

            assert (
                effective_detail(db, db.get(CultivationActivity, activity_id))
                == "Hiệu chỉnh được kiểm thử có lưu lịch sử."
            )
        results = {c["id"]: "PASS" for c in checklist["items"]}
        accepted = qa.post(
            "/api/lots/" + lot["id"] + "/qa-review",
            json={
                "expected_version": packaged["version"],
                "decision": "APPROVED",
                "reason": "QA đã kiểm tra và xác nhận đầy đủ.",
                "checklist_results": results,
            },
        )
        assert accepted.status_code == 200, accepted.text


def test_rejected_handover_returns_to_farmer_and_cannot_be_received():
    with client_for("FARMER") as farmer, client_for("PACKER") as packer:
        code = "REJECT-" + uuid.uuid4().hex[:8]
        lot = farmer.post(
            "/api/lots",
            json={
                "code": code,
                "name": "Lô từ chối bàn giao",
                "crop": "Xoài",
                "growing_area_id": "area-cl-02",
                "quantity_kg": 5,
                "harvest_date": "2026-12-01",
            },
        ).json()["lot"]
        lot = farmer.post(
            "/api/lots/" + lot["id"] + "/handover",
            json={"expected_version": lot["version"]},
        ).json()["lot"]
        result = packer.post(
            "/api/lots/" + lot["id"] + "/reject-handover",
            json={
                "expected_version": lot["version"],
                "reason": "Cơ sở chưa có năng lực tiếp nhận.",
            },
        )
        assert result.status_code == 200, result.text
        assert (
            farmer.get("/api/lots/" + lot["id"]).json()["lot"]["status"]
            == "CULTIVATING"
        )
        assert (
            packer.post(
                "/api/lots/" + lot["id"] + "/receive",
                json={"expected_version": lot["version"] + 1, "received_kg": 5},
            ).status_code
            == 403
        )


def test_ai_provider_quota_failure_returns_honest_unavailable(monkeypatch):
    import asyncio
    import httpx
    import app.ai as ai
    from types import SimpleNamespace

    original_client = httpx.AsyncClient
    monkeypatch.setattr(
        ai,
        "settings",
        SimpleNamespace(
            gemini_api_key="synthetic-test-key",
            gemini_model="test-model",
            local_ai_url="",
            ai_daily_tokens=20000,
        ),
    )
    transport = httpx.MockTransport(
        lambda request: httpx.Response(429, json={"error": "test quota exhausted"})
    )
    monkeypatch.setattr(
        ai.httpx,
        "AsyncClient",
        lambda **kwargs: original_client(transport=transport, **kwargs),
    )
    with SessionLocal() as db:
        answer = asyncio.run(
            ai.assist(
                db,
                "Ngày thu hoạch là ngày nào?",
                {
                    "harvestDate": "2026-12-01",
                    "references": [{"id": "test-source", "type": "test-record"}],
                },
                "test-ai-quota-" + uuid.uuid4().hex,
            )
        )
    assert (
        answer["status"] == "AI_UNAVAILABLE"
        and answer["source"] == "DATABASE_RETRIEVAL"
        and answer["answer"] is None
    )


def test_manual_backup_restore_preserves_records_and_refuses_nonempty_destination(
    tmp_path,
):
    from app.operations import backup, restore
    from sqlalchemy import create_engine

    location = tmp_path / "snapshot.json"
    backup(engine, location)
    target = create_engine("sqlite:///" + (tmp_path / "restored.db").as_posix())
    try:
        migrate_database(target)
        restore(target, location)
        with target.connect() as connection:
            assert connection.execute(
                select(Base.metadata.tables["user_account"].c.user_id)
            ).all()
        with pytest.raises(RuntimeError, match="destination contains business data"):
            restore(target, location)
    finally:
        target.dispose()


def test_material_usage_schedules_and_notification_stream():
    with (
        client_for("ADMIN") as admin,
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
    ):
        material = admin.post(
            "/api/admin/catalogs/materials",
            json={
                "type": "FERTILIZER",
                "name": "Vật tư tổng hợp kiểm thử " + uuid.uuid4().hex[:6],
                "registration_code": "TEST-ONLY",
            },
        )
        assert material.status_code == 201, material.text
        with SessionLocal() as db:
            season = (
                db.query(CropSeason)
                .filter_by(area_id="area-cl-02", status="ACTIVE")
                .first()
            )
            season_id = season.season_id
        catalogs = farmer.get("/api/catalogs").json()
        kg = next(u["id"] for u in catalogs["units"] if u["code"] == "kg")
        log = farmer.post(
            "/api/farmer/cultivation-logs",
            json={
                "area_id": "area-cl-02",
                "season_id": season_id,
                "log_date": "2026-11-30",
                "activity_type": "FERTILIZATION",
                "activity_detail": "Nhật ký thử có vật tư thật trong database.",
                "quantity": 1,
                "uom_id": kg,
                "input_id": material.json()["id"],
            },
        )
        assert log.status_code == 201, log.text
        with SessionLocal() as db:
            from app.models import CultivationActivityInput

            assert (
                db.query(CultivationActivityInput)
                .filter_by(activity_id=log.json()["activityId"])
                .count()
                == 1
            )
        schedule = farmer.post(
            "/api/farmer/harvest-schedules",
            json={
                "area_id": "area-cl-02",
                "target_org_id": "org-packer",
                "planned_harvest_at": "2026-12-03T01:00:00Z",
                "estimated_kg": 100,
            },
        )
        assert schedule.status_code == 201, schedule.text
        assert any(
            x["id"] == schedule.json()["id"]
            for x in packer.get("/api/harvest-schedules").json()["items"]
        )
        stream = packer.get("/api/notifications/stream?seconds=1")
        assert stream.status_code == 200 and "event: notification" in stream.text


def test_harvest_cannot_skip_season_logs():
    polygon = {
        "type": "Polygon",
        "coordinates": [
            [
                [105.01, 10.01],
                [105.011, 10.01],
                [105.011, 10.011],
                [105.01, 10.011],
                [105.01, 10.01],
            ]
        ],
    }
    with client_for("FARMER") as farmer:
        area = farmer.post(
            "/api/farmer/areas",
            json={
                "name": "Vùng thử chưa có nhật ký",
                "crop_type_id": "crop-mango-cat-chu",
                "boundary_geojson": polygon,
            },
        ).json()["area"]
        season = farmer.post(
            "/api/farmer/seasons",
            json={
                "area_id": area["id"],
                "name": "Mùa vụ kiểm thử",
                "start_date": "2026-11-01",
            },
        )
        assert season.status_code == 201, season.text
        result = farmer.post(
            "/api/lots",
            json={
                "code": "NOLOG-" + uuid.uuid4().hex[:8],
                "name": "Lô thiếu nhật ký",
                "crop": "Xoài",
                "growing_area_id": area["id"],
                "quantity_kg": 10,
                "harvest_date": "2026-12-01",
            },
        )
        assert result.status_code == 422 and "nhật ký" in result.json()["detail"]
        with SessionLocal() as db:
            assert db.query(HarvestLot).filter_by(area_id=area["id"]).count() == 0
