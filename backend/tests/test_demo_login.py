from dataclasses import replace
from app import api_auth
from app.database import SessionLocal
from app.models import UserAccount
from app.security import hash_password
from app.settings import Settings
from test_upgrade import client_for


def test_demo_discovery_reuses_hash_checks_but_login_always_verifies(monkeypatch):
    api_auth.demo_password_matches.cache_clear()
    original_verify = api_auth.verify_password
    calls = []
    def counted(password, encoded):
        calls.append(True)
        return original_verify(password, encoded)
    monkeypatch.setattr(api_auth,"verify_password",counted)
    try:
        with client_for() as guest:
            first=guest.get("/api/demo/accounts")
            assert first.status_code==200
            initial=len(calls)
            assert initial==5
            assert guest.get("/api/demo/accounts").json()==first.json()
            assert len(calls)==initial
            assert guest.post("/api/auth/login",json={"email":"customer@farmchain.demo","password":"Incorrect-123!"}).status_code==401
            assert len(calls)==initial+1
            assert guest.post("/api/auth/login",json={"email":"customer@farmchain.demo","password":api_auth.DEMO_PASSWORD}).status_code==200
            assert len(calls)==initial+2
    finally:
        api_auth.demo_password_matches.cache_clear()


def test_cached_password_match_does_not_cache_account_eligibility():
    with client_for() as guest:
        assert any(a["email"]=="customer@farmchain.demo" for a in guest.get("/api/demo/accounts").json()["accounts"])
        with SessionLocal() as db:
            row=db.query(UserAccount).filter_by(email="customer@farmchain.demo").one()
            original=row.status
            row.status="INACTIVE"
            db.commit()
            try:
                assert all(a["email"]!="customer@farmchain.demo" for a in guest.get("/api/demo/accounts").json()["accounts"])
                assert guest.post("/api/auth/login",json={"email":"customer@farmchain.demo","password":api_auth.DEMO_PASSWORD}).status_code==401
            finally:
                row.status=original
                db.commit()


def test_hosted_demo_login_is_opt_in_and_does_not_enable_seed(monkeypatch):
    configured=replace(api_auth.settings, environment="production", demo_mode=True, public_demo_login=False)
    monkeypatch.setattr(api_auth,"settings",configured)
    with client_for() as guest:
        assert guest.get("/api/demo/accounts").status_code==404
        enabled=replace(configured,public_demo_login=True)
        assert not enabled.demo_switcher_enabled  # Production seed remains disabled.
        assert enabled.demo_login_enabled
        monkeypatch.setattr(api_auth,"settings",enabled)
        response=guest.get("/api/demo/accounts")
        assert response.status_code==200,response.text
        assert {a["role"] for a in response.json()["accounts"]}=={"FARMER","PACKER","QA","ADMIN","CUSTOMER"}
        assert all(a["email"].endswith("@farmchain.demo") for a in response.json()["accounts"])
        assert not Settings(environment="production",demo_mode=False,public_demo_login=True).demo_login_enabled


def test_changed_demo_password_is_not_published(monkeypatch):
    monkeypatch.setattr(api_auth,"settings",replace(api_auth.settings,environment="production",demo_mode=True,public_demo_login=True))
    with SessionLocal() as db:
        row=db.query(UserAccount).filter_by(email="customer@farmchain.demo").one()
        original=row.password_hash
        row.password_hash=hash_password("Changed-for-test-only-826!")
        db.commit()
        try:
            with client_for() as guest:
                response=guest.get("/api/demo/accounts")
                assert response.status_code==200
                assert all(a["email"]!="customer@farmchain.demo" for a in response.json()["accounts"])
        finally:
            row.password_hash=original
            db.commit()
