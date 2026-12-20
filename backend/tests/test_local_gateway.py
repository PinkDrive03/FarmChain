"""The public tunnel must never be an unauthenticated shortcut to the local API."""
import httpx
import pytest
from fastapi.testclient import TestClient

from app.local_gateway import app


@pytest.fixture
def gateway(monkeypatch):
    monkeypatch.setenv("FARMCHAIN_PROXY_SECRET", "private-test-key-" * 4)
    monkeypatch.setenv("FARMCHAIN_LOCAL_BACKEND", "http://127.0.0.1:8011")
    with TestClient(app) as client:
        yield client


def test_gate_rejects_missing_or_wrong_key(gateway):
    assert gateway.get("/api/health").status_code == 403
    assert gateway.get("/api/health", headers={"x-farmchain-proxy-key": "wrong"}).status_code == 403


def test_forward_preserves_session_csrf_and_idempotency(gateway):
    observed = []

    def upstream(request):
        observed.append(request)
        return httpx.Response(201, stream=httpx.ByteStream(b'{"ok":true}'), headers={"content-type": "application/json", "set-cookie": "farmchain_session=test; HttpOnly; Secure; SameSite=lax; Path=/"})

    original = app.state.client
    app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
    try:
        response = gateway.post("/api/records?limit=1", json={"quantity": 1}, headers={"x-farmchain-proxy-key": "private-test-key-" * 4, "origin": "https://example.vercel.app", "sec-fetch-site": "same-origin", "idempotency-key": "unique", "cookie": "farmchain_session=test"})
        assert response.status_code == 201
        request = observed[0]
        assert str(request.url) == "http://127.0.0.1:8011/api/records?limit=1"
        for name, value in [("origin", "https://example.vercel.app"), ("sec-fetch-site", "same-origin"), ("idempotency-key", "unique"), ("cookie", "farmchain_session=test")]:
            assert request.headers[name] == value
        assert "x-farmchain-proxy-key" not in request.headers
        assert b'"quantity":1' in request.content
        assert "HttpOnly" in response.headers["set-cookie"]
        assert response.headers["cache-control"] == "no-store"
    finally:
        app.state.client = original


def test_non_api_path_and_offline(gateway):
    headers = {"x-farmchain-proxy-key": "private-test-key-" * 4}
    assert gateway.get("/openapi.json", headers=headers).status_code == 404
    def offline(request):
        raise httpx.ConnectError("offline")
    original = app.state.client
    app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(offline))
    try:
        response = gateway.get("/api/health", headers=headers)
        assert response.status_code == 503
        assert "private-test-key" not in response.text
    finally:
        app.state.client = original


def test_fails_closed_without_key(monkeypatch):
    monkeypatch.delenv("FARMCHAIN_PROXY_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="private tunnel key"):
        with TestClient(app):
            pass
