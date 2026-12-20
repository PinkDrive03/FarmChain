"""Actual Solidity bytecode, signed transactions and JSON-RPC receipts on a local EVM."""

import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import time
from datetime import timedelta
from decimal import Decimal

import pytest
from eth_account import Account
from web3 import Web3

from app.blockchain import ARTIFACT, process_outbox, verify_record
from app.database import SessionLocal, utcnow
from app.models import ChainOutbox
from test_upgrade import client_for, create_received


@pytest.fixture(scope="module")
def local_chain():
    node = shutil.which("node")
    directory = Path(__file__).resolve().parents[1] / "blockchain"
    assert node and (directory / "node_modules/ganache").exists(), (
        "Install backend/blockchain dependencies before the blockchain tests."
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    key = Account.create().key
    process = subprocess.Popen(
        [node, str(directory / "local.cjs")],
        cwd=directory,
        env={
            **os.environ,
            "FARMCHAIN_LOCAL_CHAIN_PORT": str(port),
            "FARMCHAIN_LOCAL_TEST_KEY": Web3.to_hex(key),
        },
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    web3 = Web3(
        Web3.HTTPProvider(f"http://127.0.0.1:{port}", request_kwargs={"timeout": 2})
    )
    try:
        for _ in range(100):
            if process.poll() is not None:
                pytest.fail("Local EVM exited before startup")
            if web3.is_connected():
                break
            time.sleep(0.1)
        assert web3.is_connected(), "Local EVM did not start"
        artifact = json.loads(ARTIFACT.read_text(encoding="utf-8"))
        account = Account.from_key(key)
        factory = web3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
        transaction = factory.constructor().build_transaction(
            {
                "from": account.address,
                "nonce": 0,
                "chainId": 31337,
                "gas": 1500000,
                "gasPrice": web3.eth.gas_price,
            }
        )
        signed = account.sign_transaction(transaction)
        tx = web3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = web3.eth.wait_for_transaction_receipt(tx, timeout=10)
        assert receipt.status == 1
        yield (
            web3,
            web3.eth.contract(address=receipt.contractAddress, abi=artifact["abi"]),
            key,
        )
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def test_signed_outbox_confirmation_reconciliation_and_live_verification(local_chain):
    web3, contract, key = local_chain
    with client_for("FARMER") as farmer, client_for("PACKER") as packer:
        lot = create_received(farmer, packer, 25)
    with SessionLocal() as db:
        # Isolate exactly this workflow; the worker normally processes the shared backlog.
        for row in db.query(ChainOutbox).filter(ChainOutbox.entity_id != lot["id"]):
            row.next_attempt_at = utcnow() + timedelta(hours=1)
        db.commit()
        ids = process_outbox(db, limit=5, web3=web3, contract=contract, private_key=key)
        rows = db.query(ChainOutbox).filter_by(entity_id=lot["id"]).all()
        assert len(rows) == 5 and len(ids) == 5
        assert {r.event_type for r in rows} >= {"INPUT_QA_APPROVED", "QA_ASSIGNED"}
        for row in rows:
            assert row.status == "CONFIRMED", row.last_error
            assert row.tx_hash.startswith("0x") and row.block_number > 0
            assert web3.eth.get_transaction_receipt(row.tx_hash).status == 1
            assert verify_record(db, row, web3, contract)["status"] == "CONFIRMED"
        old_tx = rows[0].tx_hash
        rows[0].status = "PENDING"
        rows[0].next_attempt_at = utcnow()
        db.commit()
        process_outbox(db, limit=1, web3=web3, contract=contract, private_key=key)
        assert rows[0].status == "CONFIRMED" and rows[0].tx_hash == old_tx
        # Verification also recomputes the persisted payload, not just its saved hash.
        from copy import copy

        detached = copy(rows[0])
        detached.payload_hash = "0" * 64
        assert (
            verify_record(db, detached, web3, contract)["status"]
            == "VERIFICATION_FAILED"
        )


def test_contract_rejects_unauthorized_writers_and_mutated_commitments(local_chain):
    web3, contract, key = local_chain
    account = Account.from_key(key)
    event_id = Web3.keccak(text="immutability-test")
    entity_id = Web3.keccak(text="lot-test")
    hash1 = Web3.keccak(text="first")
    kind = Web3.keccak(text="HARVESTED")

    def send(hash_value, signer):
        tx = contract.functions.anchor(
            event_id, entity_id, hash_value, kind
        ).build_transaction(
            {
                "from": signer.address,
                "nonce": web3.eth.get_transaction_count(signer.address),
                "chainId": 31337,
                "gas": 200000,
                "gasPrice": web3.eth.gas_price,
            }
        )
        return web3.eth.wait_for_transaction_receipt(
            web3.eth.send_raw_transaction(signer.sign_transaction(tx).raw_transaction),
            timeout=10,
        )

    assert send(hash1, account).status == 1
    assert send(hash1, account).status == 1
    assert send(Web3.keccak(text="changed"), account).status == 0
    outsider = Account.create()
    # Fund a separate random local test wallet, without persisting/exposing its key.
    tx = {
        "from": account.address,
        "to": outsider.address,
        "value": 10**18,
        "gas": 21000,
        "gasPrice": web3.eth.gas_price,
        "chainId": 31337,
        "nonce": web3.eth.get_transaction_count(account.address),
    }
    web3.eth.wait_for_transaction_receipt(
        web3.eth.send_raw_transaction(account.sign_transaction(tx).raw_transaction),
        timeout=10,
    )
    assert send(hash1, outsider).status == 0


def test_packer_packaging_and_qa_events_anchor_real_mass_balance(local_chain):
    from test_packer_workflow import source, classify, packaging
    from test_farmer_workflow import post

    web3, contract, key = local_chain
    with client_for("FARMER") as farmer, client_for("PACKER") as packer:
        root, raw = source(farmer, packer, 20, 18, "RETURN")
        raw = classify(packer, raw)
        finished = post(
            packer,
            "/api/batches/transform",
            {
                "inputs": [
                    {
                        "lot_id": raw["id"],
                        "quantity_kg": 15,
                        "expected_version": raw["version"],
                    }
                ],
                "outputs": [packaging(12)],
                "output_kind": "FINISHED",
                "loss_kg": 2,
                "byproduct_kg": 1,
                "byproduct_note": "Phụ phẩm thử nghiệm để xử lý riêng",
                "require_finished_inspection": True,
                "note": "Kiểm thử bằng chứng cân bằng khối lượng trên EVM local",
            },
        )["lots"][0]
        post(
            packer,
            f"/api/packer/lots/{finished['id']}/submit-qa",
            {
                "expected_version": finished["version"],
                "note": "Gửi QA kiểm tra bằng chứng mẻ xử lý",
            },
            expected=200,
        )
    ids = {root["id"], raw["id"], finished["id"]}
    with SessionLocal() as db:
        for row in db.query(ChainOutbox).filter(~ChainOutbox.entity_id.in_(ids)):
            row.next_attempt_at = utcnow() + timedelta(hours=1)
        db.commit()
        process_outbox(db, limit=30, web3=web3, contract=contract, private_key=key)
        rows = db.query(ChainOutbox).filter(ChainOutbox.entity_id.in_(ids)).all()
        types = {row.event_type: row for row in rows}
        receipt = types["RECEIVED"].payload_json["facts"]
        assert (
            Decimal(receipt["receivedKg"]) == 18 and Decimal(receipt["returnedKg"]) == 2
        )
        packed = types["PACKAGING"].payload_json["facts"]
        assert packed["inputs"][0]["usedKg"] == "15"
        assert packed["lossKg"] == "2" and packed["byproductKg"] == "1"
        assert types["QA_SUBMITTED"].payload_json["facts"]["dossierVersionId"]
        for row in rows:
            assert row.status == "CONFIRMED", row.last_error
            assert web3.eth.get_transaction_receipt(row.tx_hash).status == 1
            assert verify_record(db, row, web3, contract)["status"] == "CONFIRMED"


def test_quality_report_and_amendment_commitments_on_evm(local_chain):
    from test_quality_workflow import prepare, accept, save, decide
    from test_farmer_workflow import post

    web3, contract, key = local_chain
    with (
        client_for("FARMER") as farmer,
        client_for("PACKER") as packer,
        client_for("QA") as qa,
    ):
        _, _, lots = prepare(farmer, packer)
        lot = lots[0]
        report = decide(qa, save(qa, accept(qa, lot["id"])))["report"]
        amendment = post(
            qa,
            f"/api/qa/reports/{report['id']}/amendments",
            {
                "reason": "Đính chính nhận xét theo biên bản test EVM",
                "correction": "Ghi rõ nhận xét thuộc dataset thử nghiệm, không là kết quả xét nghiệm an toàn.",
            },
        )["report"]
    with SessionLocal() as db:
        for row in db.query(ChainOutbox).filter(ChainOutbox.entity_id != lot["id"]):
            row.next_attempt_at = utcnow() + timedelta(hours=1)
        db.commit()
        process_outbox(db, limit=30, web3=web3, contract=contract, private_key=key)
        rows = db.query(ChainOutbox).filter_by(entity_id=lot["id"]).all()
        approved = next(r for r in rows if r.event_type == "QA_APPROVED")
        corrected = next(r for r in rows if r.event_type == "QA_AMENDMENT")
        assert approved.payload_json["facts"]["reportId"] == report["id"]
        assert approved.payload_json["facts"]["inspectionSnapshot"]["samples"][0][
            "results"
        ][0]["actual_value"]
        assert corrected.payload_json["facts"]["correctsReportId"] == report["id"]
        assert corrected.payload_json["facts"]["reportId"] == amendment["id"]
        for row in rows:
            assert row.status == "CONFIRMED", row.last_error
            assert verify_record(db, row, web3, contract)["status"] == "CONFIRMED"
