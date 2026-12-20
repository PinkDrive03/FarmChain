"""Inline grading is part of the existing atomic transformation, not a new ledger."""
import uuid
from app.database import utcnow
from test_upgrade import client_for
from test_packer_workflow import source, packaging


def test_inline_classification_atomic_retry_and_compatibility():
    with client_for("FARMER") as farmer, client_for("PACKER") as packer:
        _, raw = source(farmer, packer, 10)
        output = packaging(10)
        body = {"inputs": [{"lot_id": raw["id"], "quantity_kg": 10, "expected_version": raw["version"]}],
                "outputs": [output], "output_kind": "FINISHED", "note": "Phân loại cùng mẻ thử nghiệm, không phải kết quả QA"}
        # Old clients must still classify first if no inline grade was provided.
        r = packer.post("/api/batches/transform", json=body)
        assert r.status_code == 422
        body["inputs"][0]["grade"] = "  TEST-A  "
        # Fail late, after classification has been staged, and verify complete rollback.
        output["packaging"]["specification_id"] = "missing-test-specification"
        r = packer.post("/api/batches/transform", json=body)
        assert r.status_code == 422, r.text
        current = next(l for l in packer.get("/api/packer/workspace").json()["lots"] if l["id"] == raw["id"])
        assert current["grade"] is None and current["availableKg"] == 10 and current["version"] == raw["version"]
        del output["packaging"]["specification_id"]
        output["packaging"]["packaged_at"] = utcnow().isoformat()
        key = str(uuid.uuid4())
        r = packer.post("/api/batches/transform", json=body, headers={"Idempotency-Key": key})
        assert r.status_code == 201, r.text
        created = r.json()
        retry = packer.post("/api/batches/transform", json=body, headers={"Idempotency-Key": key})
        assert retry.status_code == 201 and retry.json() == created
        current = next(l for l in packer.get("/api/packer/workspace").json()["lots"] if l["id"] == raw["id"])
        assert current["grade"] == "TEST-A" and current["availableKg"] == 0
        assert created["lots"][0]["status"] == "APPROVED"
        # Stale/new-key reuse cannot consume the same raw stock again.
        assert packer.post("/api/batches/transform", json=body, headers={"Idempotency-Key": str(uuid.uuid4())}).status_code == 409
