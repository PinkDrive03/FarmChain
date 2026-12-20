from types import SimpleNamespace
from app import qr_links


def test_development_label_uses_hosted_frontend(monkeypatch):
    monkeypatch.setattr(qr_links, "settings", SimpleNamespace(public_base_url="https://example.vercel.app"))
    assert qr_links.published_qr_url("http://localhost:3000/trace/XOAI-001", "XOAI-001") == "https://example.vercel.app/trace/XOAI-001"


def test_existing_public_label_is_preserved(monkeypatch):
    monkeypatch.setattr(qr_links, "settings", SimpleNamespace(public_base_url="https://example.vercel.app"))
    assert qr_links.published_qr_url("https://trace.example.org/trace/BATCH", "BATCH") == "https://trace.example.org/trace/BATCH"


def test_local_development_is_unchanged(monkeypatch):
    monkeypatch.setattr(qr_links, "settings", SimpleNamespace(public_base_url="http://localhost:3000"))
    assert qr_links.published_qr_url("http://localhost:3000/trace/BATCH", "BATCH") == "http://localhost:3000/trace/BATCH"
