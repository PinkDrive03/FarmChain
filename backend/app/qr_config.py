"""Initialize URL-only trace labels independently of the optional GS1 catalog."""
from hashlib import sha256
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from .api_common import audit
from .database import utcnow
from .models import GS1Config
from .settings import settings


def trace_base_url():
    base = settings.public_base_url.strip().rstrip("/")
    try:
        parsed = urlsplit(base)
        valid = (parsed.scheme in {"http", "https"} and parsed.hostname
                 and not parsed.username and not parsed.password
                 and not parsed.query and not parsed.fragment)
        if settings.environment == "production":
            valid = valid and parsed.scheme == "https" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
    except ValueError:
        valid = False
    if not valid:
        raise HTTPException(422, "Chưa cấu hình URL truy xuất công khai hợp lệ. Liên hệ quản trị hệ thống.")
    return base


def ensure_qr_config(db, actor):
    base = trace_base_url()
    config = db.query(GS1Config).filter_by(status="ACTIVE").first()
    if config:
        return config, base
    # Never reactivate a configuration intentionally disabled by an administrator.
    if db.query(GS1Config).first():
        raise HTTPException(409, "Cấu hình phát hành QR đã ngừng hoạt động. Liên hệ quản trị hệ thống.")
    resolver = base + "/trace"
    config_id = "gs1-url-" + sha256(resolver.encode()).hexdigest()[:40]
    config = GS1Config(
        config_id=config_id, configured_by_user_id=actor.user_id,
        resolver_domain=resolver, batch_rule="LOT_CODE", status="ACTIVE", created_at=utcnow(),
    )
    # Python sqlite's legacy mode does not BEGIN for SELECT. Without an outer
    # transaction a released savepoint would persist despite a later rollback.
    if db.get_bind().dialect.name == "sqlite":
        connection = db.connection()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN")
    try:
        # Concurrent approvals share a resolver; a duplicate only rolls back this
        # savepoint, never the inspection or the enclosing business transaction.
        with db.begin_nested():
            db.add(config)
            db.flush()
    except IntegrityError:
        config = db.query(GS1Config).filter_by(config_id=config_id, status="ACTIVE").with_for_update().first()
        if not config:
            raise
    else:
        audit(db, actor, "QR_RESOLVER_INITIALIZED", "GS1_CONFIG", config_id,
              "Initialize trace URL from deployment settings; no GS1 product or quality result created.",
              new_value={"resolverDomain": resolver, "batchRule": "LOT_CODE", "source": "FARMCHAIN_PUBLIC_BASE_URL"})
    return config, base
