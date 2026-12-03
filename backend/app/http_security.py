from __future__ import annotations

import hashlib
import time
from contextvars import ContextVar
from datetime import timedelta

from fastapi import HTTPException, Request
from sqlalchemy import delete, select

from .database import Base, SessionLocal, utcnow
from .settings import settings
from starlette.concurrency import run_in_threadpool

request_fingerprint = ContextVar("farmchain_request_hash", default=None)


def consume_limit(identity: str, scope: str, limit: int, seconds: int = 60):
    """Atomic, shared across processes and serverless instances; no in-memory quota."""
    table = Base.metadata.tables["api_rate_bucket"]
    now = utcnow()
    window = int(time.time()) // seconds
    key = hashlib.sha256(f"{scope}:{identity}".encode()).hexdigest()
    with SessionLocal.begin() as db:
        dialect = db.bind.dialect.name
        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        elif dialect == "mysql":
            from sqlalchemy.dialects.mysql import insert
        else:
            from sqlalchemy.dialects.sqlite import insert
        statement = insert(table).values(
            bucket_key=key,
            window=window,
            count=1,
            expires_at=now + timedelta(seconds=seconds * 2),
        )
        if dialect == "mysql":
            statement = statement.on_duplicate_key_update(count=table.c.count + 1)
        else:
            statement = statement.on_conflict_do_update(
                index_elements=["bucket_key", "window"],
                set_={"count": table.c.count + 1},
            )
        db.execute(statement)
        count = db.execute(
            select(table.c.count).where(
                table.c.bucket_key == key, table.c.window == window
            )
        ).scalar_one()
        db.execute(delete(table).where(table.c.expires_at < now))
    if count > limit:
        raise HTTPException(
            429,
            "Quá nhiều yêu cầu. Vui lòng thử lại sau.",
            headers={"Retry-After": str(seconds)},
        )


async def security_middleware(request: Request, call_next):
    from fastapi.responses import JSONResponse

    mutable = request.method in {"POST", "PATCH", "PUT", "DELETE"}
    if mutable:
        origin = request.headers.get("origin")
        if (origin and origin not in settings.allowed_origins) or request.headers.get(
            "sec-fetch-site"
        ) == "cross-site":
            return JSONResponse(
                {"detail": "Nguồn yêu cầu không được phép."}, status_code=403
            )
        try:
            length = int(request.headers.get("content-length", "0") or 0)
        except ValueError:
            return JSONResponse(
                {"detail": "Content-Length không hợp lệ."}, status_code=400
            )
        if length < 0 or length > (settings.max_upload_mb + 1) * 1024 * 1024:
            return JSONResponse(
                {"detail": "Nội dung vượt dung lượng cho phép."}, status_code=413
            )
        if (
            not request.url.path.endswith("/files")
            and request.headers.get("content-length", "0") != "0"
        ):
            if (
                request.headers.get("content-type", "").split(";")[0]
                != "application/json"
            ):
                return JSONResponse(
                    {"detail": "Yêu cầu phải dùng application/json."}, status_code=415
                )
    key = request.headers.get("idempotency-key")
    if key and not 1 <= len(key) <= 96:
        return JSONResponse(
            {"detail": "Idempotency-Key phải dài 1–96 ký tự."}, status_code=422
        )
    try:
        if (
            request.url.path.startswith("/api/public/")
            or request.url.path == "/api/auth/login"
            or request.url.path == "/api/geo/search"
        ):
            identity = request.client.host if request.client else "unknown"
            scope = (
                "login"
                if request.url.path.endswith("/login")
                else ("geo" if request.url.path.endswith("/search") else "public")
            )
            await run_in_threadpool(
                consume_limit,
                identity,
                scope,
                {"login": 20, "geo": 30, "public": 120}[scope],
            )
        body = (
            await request.body()
            if mutable
            and request.headers.get("content-type", "").startswith("application/json")
            else b""
        )
        if len(body) > 512_000:
            return JSONResponse(
                {"detail": "JSON vượt giới hạn 500 KB."}, status_code=413
            )
        digest = hashlib.sha256(
            request.method.encode() + request.url.path.encode() + body
        ).hexdigest()
        token = request_fingerprint.set(digest)
        try:
            response = await call_next(request)
        finally:
            request_fingerprint.reset(token)
    except HTTPException as exc:
        return JSONResponse(
            {"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    if settings.environment.lower() in {"production", "prod"}:
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
    return response
