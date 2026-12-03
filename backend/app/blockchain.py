from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, text
from web3 import Web3
from web3.exceptions import TransactionNotFound

from .canonical import data_hash, normalize
from .database import utcnow
from .models import ChainOutbox, SupplyChainEvent, HarvestLot, RegistryEvent
import uuid
from .settings import settings

ARTIFACT = Path(__file__).resolve().parents[1] / "blockchain" / "FarmChainEvidence.json"


def event_payload(event):
    return normalize(
        {
            "schema": "FC-C14N-1",
            "eventId": event.event_id,
            "entityId": event.lot_id,
            "eventType": event.event_type,
            "actorId": event.recorded_by_user_id,
            "occurredAt": event.occurred_at,
            "recordedAt": event.recorded_at,
            "location": event.location_label,
            "description": event.description,
            "facts": event.facts_json,
        }
    )


def enqueue_event(db, event):
    payload = event_payload(event)
    db.add(
        ChainOutbox(
            event_id=event.event_id,
            entity_id=event.lot_id,
            source_type="supply_chain_event",
            source_id=event.event_id,
            event_type=event.event_type,
            payload_json=payload,
            payload_hash=data_hash(payload),
            status="PENDING"
            if settings.rpc_url and settings.contract_address
            else "NOT_ANCHORED",
            attempts=0,
            next_attempt_at=utcnow(),
            created_at=utcnow(),
        )
    )


def enqueue_registry(db, user, area_id, entity_id, event_type, facts):
    event_id = "registry-" + uuid.uuid4().hex[:24]
    payload = normalize(
        {
            "schema": "FC-C14N-1",
            "eventId": event_id,
            "entityId": entity_id,
            "actorId": user.user_id,
            "eventType": event_type,
            "occurredAt": utcnow(),
            "facts": facts,
        }
    )
    db.add(
        RegistryEvent(
            event_id=event_id,
            entity_id=entity_id,
            area_id=area_id,
            event_type=event_type,
            actor_id=user.user_id,
            payload_json=payload,
            created_at=utcnow(),
        )
    )
    db.add(
        ChainOutbox(
            event_id=event_id,
            entity_id=entity_id,
            source_type="registry_event",
            source_id=event_id,
            event_type=event_type,
            payload_json=payload,
            payload_hash=data_hash(payload),
            status="PENDING"
            if settings.rpc_url and settings.contract_address
            else "NOT_ANCHORED",
            attempts=0,
            next_attempt_at=utcnow(),
            created_at=utcnow(),
        )
    )


def source_payload(db, row):
    if row.source_type == "registry_event":
        record = db.get(RegistryEvent, row.source_id)
        return record.payload_json if record else None
    event = db.get(SupplyChainEvent, row.source_id)
    return event_payload(event) if event else None


def connection():
    if not settings.rpc_url or not settings.contract_address:
        raise RuntimeError("Blockchain is not configured")
    web3 = Web3(Web3.HTTPProvider(settings.rpc_url, request_kwargs={"timeout": 15}))
    if web3.eth.chain_id != settings.chain_id:
        raise RuntimeError("Wrong blockchain chain ID")
    if (
        settings.environment.lower() in {"production", "prod"}
        and settings.chain_id != 11155111
    ):
        raise RuntimeError("Production demo only permits Sepolia")
    address = Web3.to_checksum_address(settings.contract_address)
    if not web3.eth.get_code(address):
        raise RuntimeError("Contract is not deployed")
    artifact = json.loads(ARTIFACT.read_text(encoding="utf-8"))
    return web3, web3.eth.contract(address=address, abi=artifact["abi"])


def identifiers(row):
    return (
        Web3.keccak(text=row.event_id),
        Web3.keccak(text=row.entity_id),
        Web3.keccak(text=row.event_type),
    )


def verify_record(db, row, web3=None, contract=None):
    payload = source_payload(db, row)
    if (
        payload is None
        or data_hash(payload) != row.payload_hash
        or data_hash(row.payload_json) != row.payload_hash
    ):
        return {
            "status": "VERIFICATION_FAILED",
            "integrated": False,
            "reason": "Dữ liệu nguồn khác hash của sự kiện.",
        }
    if row.source_type == "supply_chain_event" and payload.get("facts"):
        lot = db.get(HarvestLot, row.entity_id)
        facts = payload["facts"]
        valid = (
            lot
            and facts.get("lotCode") == lot.lot_code
            and facts.get("areaId") == lot.area_id
            and facts.get("seasonId") == lot.season_id
            and facts.get("harvestDate") == lot.harvest_date.isoformat()
            and Decimal(facts["harvestKg"]) == lot.harvest_quantity
        )
        if not valid:
            return {
                "status": "VERIFICATION_FAILED",
                "integrated": False,
                "reason": "Thông tin gốc của lô khác sự kiện đã ghi nhận.",
            }
    if row.status != "CONFIRMED":
        return {
            "status": row.status,
            "integrated": False,
            "hash": row.payload_hash,
            "txHash": row.tx_hash,
        }
    try:
        if web3 is None:
            web3, contract = connection()
        if (
            row.chain_id != web3.eth.chain_id
            or row.contract_address.lower() != contract.address.lower()
        ):
            return {
                "status": "VERIFICATION_FAILED",
                "integrated": False,
                "reason": "Sai mạng hoặc contract.",
            }
        stored = contract.functions.getEvidence(identifiers(row)[0]).call()
        receipt = web3.eth.get_transaction_receipt(row.tx_hash)
        block = web3.eth.get_block(receipt.blockNumber)
        valid = (
            bytes(stored[1]).hex() == row.payload_hash
            and int(stored[3]) > 0
            and receipt.status == 1
            and receipt.blockHash == block.hash
            and web3.eth.block_number - receipt.blockNumber + 1
            >= settings.confirmations
        )
        status = "CONFIRMED" if valid else "VERIFICATION_FAILED"
        return {
            "status": status,
            "integrated": valid,
            "hash": row.payload_hash,
            "txHash": row.tx_hash,
            "blockNumber": row.block_number,
            "explorerUrl": f"https://sepolia.etherscan.io/tx/{row.tx_hash}"
            if row.chain_id == 11155111
            else None,
            "meaning": "Kiểm chứng tính toàn vẹn hồ sơ; không xác minh khai báo đúng với thực tế.",
        }
    except Exception:
        return {
            "status": "UNAVAILABLE",
            "integrated": False,
            "reason": "Không thể kiểm tra blockchain hiện tại.",
        }


def process_outbox(db, *, limit=20, web3=None, contract=None, private_key=None):
    """Explicit worker; never a serverless background task. Signed bytes saved before broadcast.
    Retries replay the same signed transaction. Reverted receipts get a fresh nonce.
    """
    if web3 is None:
        web3, contract = connection()
    key = private_key or settings.private_key
    if not key:
        raise RuntimeError("Blockchain writer key is not configured")
    account = web3.eth.account.from_key(key)
    if contract.functions.owner().call().lower() != account.address.lower():
        raise RuntimeError("Wallet is not the authorized contract writer")
    processed = []
    for _ in range(min(max(limit, 1), 100)):
        if db.bind.dialect.name == "postgresql":
            if not db.execute(
                text("SELECT pg_try_advisory_xact_lock(82930412)")
            ).scalar():
                db.rollback()
                break
        row = (
            db.query(ChainOutbox)
            .filter(
                ChainOutbox.status.in_(
                    ["PENDING", "NOT_ANCHORED", "TRANSACTION_FAILED"]
                ),
                ChainOutbox.next_attempt_at <= utcnow(),
                ChainOutbox.attempts < 8,
            )
            .order_by(ChainOutbox.created_at)
            .with_for_update(skip_locked=True)
            .first()
        )
        if not row:
            db.rollback()
            break
        try:
            payload = source_payload(db, row)
            if payload is None or data_hash(payload) != row.payload_hash:
                row.status = "VERIFICATION_FAILED"
                db.commit()
                processed.append(row.event_id)
                continue
            onchain = contract.functions.getEvidence(identifiers(row)[0]).call()
            if int(onchain[3]) > 0 and bytes(onchain[1]).hex() != row.payload_hash:
                row.status = "VERIFICATION_FAILED"
                db.commit()
                processed.append(row.event_id)
                continue
            if not row.raw_transaction:
                greatest = (
                    db.query(func.max(ChainOutbox.nonce))
                    .filter_by(chain_id=web3.eth.chain_id, signer=account.address)
                    .scalar()
                )
                nonce = max(
                    web3.eth.get_transaction_count(account.address, "pending"),
                    (greatest + 1) if greatest is not None else 0,
                )
                transaction = contract.functions.anchor(
                    *identifiers(row)[:2],
                    bytes.fromhex(row.payload_hash),
                    identifiers(row)[2],
                ).build_transaction(
                    {
                        "from": account.address,
                        "nonce": nonce,
                        "chainId": web3.eth.chain_id,
                        "gas": 180000,
                        "gasPrice": web3.eth.gas_price,
                    }
                )
                signed = account.sign_transaction(transaction)
                row.raw_transaction = Web3.to_hex(signed.raw_transaction)
                row.tx_hash = Web3.to_hex(signed.hash)
                row.nonce, row.signer = nonce, account.address
                row.chain_id, row.contract_address = web3.eth.chain_id, contract.address
            row.status = "PENDING"
            row.attempts += 1
            row.next_attempt_at = utcnow() + timedelta(
                seconds=min(3600, 15 * 2**row.attempts)
            )
            db.commit()
            try:
                receipt = web3.eth.get_transaction_receipt(row.tx_hash)
            except TransactionNotFound:
                try:
                    web3.eth.send_raw_transaction(
                        bytes.fromhex(row.raw_transaction[2:])
                    )
                except Exception:
                    # Already-known or transport failure: reconcile by the persisted hash next time.
                    pass
                try:
                    receipt = web3.eth.get_transaction_receipt(row.tx_hash)
                except TransactionNotFound:
                    receipt = None
            if receipt is not None:
                if receipt.status != 1:
                    row.status, row.last_error = (
                        "TRANSACTION_FAILED",
                        "Transaction reverted",
                    )
                    row.raw_transaction = None
                elif (
                    web3.eth.block_number - receipt.blockNumber + 1
                    >= settings.confirmations
                ):
                    stored = contract.functions.getEvidence(identifiers(row)[0]).call()
                    row.status = (
                        "CONFIRMED"
                        if bytes(stored[1]).hex() == row.payload_hash
                        else "VERIFICATION_FAILED"
                    )
                    row.block_number, row.block_hash = (
                        receipt.blockNumber,
                        Web3.to_hex(receipt.blockHash),
                    )
                    row.confirmed_at, row.last_error = utcnow(), None
            db.commit()
        except Exception as exc:
            db.rollback()
            row = db.get(ChainOutbox, row.event_id)
            row.status = "TRANSACTION_FAILED"
            row.attempts += 1
            row.last_error = type(exc).__name__  # Never leak RPC URLs or key material.
            row.next_attempt_at = utcnow() + timedelta(
                seconds=min(3600, 30 * 2 ** min(row.attempts, 7))
            )
            db.commit()
        processed.append(row.event_id)
    return processed
