from dataclasses import replace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app import qr_config
from app.database import Base, utcnow
from app.models import Organization, Role, UserAccount, GS1Config, GS1Product, AuditLog


@pytest.fixture
def empty_catalog(monkeypatch):
    engine = create_engine("sqlite://")
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    monkeypatch.setattr(qr_config, "settings", replace(qr_config.settings,
        environment="production", public_base_url="https://farmchain-pi.vercel.app/"))
    with Session(engine) as db:
        db.add(Organization(organization_id="org", name="TEST", org_type="ENTERPRISE", status="ACTIVE", created_at=utcnow()))
        db.add(Role(role_id="role", role_code="ADMIN", role_name="TEST", status="ACTIVE"))
        db.flush()
        actor = UserAccount(user_id="actor", organization_id="org", role_id="role", full_name="TEST", email="test@example.org", password_hash="unused-test-hash", status="ACTIVE", created_at=utcnow())
        db.add(actor); db.commit()
        yield db, actor
    engine.dispose()


def test_missing_gs1_catalog_initializes_real_url_once(empty_catalog):
    db, actor = empty_catalog
    config, base = qr_config.ensure_qr_config(db, actor)
    assert base == "https://farmchain-pi.vercel.app"
    assert config.resolver_domain == base + "/trace"
    assert qr_config.ensure_qr_config(db, actor)[0].config_id == config.config_id
    db.commit()
    assert db.query(GS1Config).count() == 1
    assert db.query(GS1Product).count() == 0  # No fabricated GTIN.
    assert db.query(AuditLog).filter_by(action_type="QR_RESOLVER_INITIALIZED").count() == 1


def test_disabled_config_is_never_reactivated(empty_catalog):
    db, actor = empty_catalog
    config, _ = qr_config.ensure_qr_config(db, actor)
    config.status = "INACTIVE"; db.commit()
    with pytest.raises(HTTPException) as error:
        qr_config.ensure_qr_config(db, actor)
    assert error.value.status_code == 409
    assert db.query(GS1Config).count() == 1 and config.status == "INACTIVE"


def test_configuration_rolls_back_with_business_transaction(empty_catalog):
    db, actor = empty_catalog
    qr_config.ensure_qr_config(db, actor)
    db.flush(); db.rollback()
    assert db.query(GS1Config).count() == 0
    assert db.query(AuditLog).count() == 0


@pytest.mark.parametrize("base", ["", "https://", "http://localhost:3000", "https://user:pass@example.org", "https://example.org/?x=1"])
def test_invalid_public_url_blocks_without_writes(empty_catalog, monkeypatch, base):
    db, actor = empty_catalog
    monkeypatch.setattr(qr_config, "settings", replace(qr_config.settings, public_base_url=base))
    with pytest.raises(HTTPException) as error:
        qr_config.ensure_qr_config(db, actor)
    assert error.value.status_code == 422
    assert db.query(GS1Config).count() == 0
