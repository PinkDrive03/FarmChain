from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from .api_auth import router as auth_router, warm_demo_password_checks
from .api_business import router as business_router
from .api_public_admin import router as public_admin_router
from .database import migrate_database, engine, SessionLocal
from sqlalchemy import text
from .settings import settings
from .api_supply import router as supply_router
from .api_ai import router as ai_router
from .http_security import security_middleware
from .api_files import router as files_router
from .api_admin import router as admin_router
from .api_stream import router as stream_router
from .api_records import router as records_router
from .api_farmer import router as farmer_router
from .api_packer import router as packer_router
from .api_quality import router as quality_router
from .api_control import router as control_router, catalog_router
from .api_customer import router as customer_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.environment.lower() in {
        "production",
        "prod",
    } and settings.database_url.startswith("sqlite"):
        raise RuntimeError(
            "Production requires persistent PostgreSQL or MySQL; SQLite cannot run on ephemeral hosting."
        )
    if (
        settings.environment.lower() in {"production", "prod"}
        and engine.dialect.name == "postgresql"
    ):
        with engine.connect() as connection:
            privileges = connection.execute(
                text(
                    "SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user"
                )
            ).one()
            if privileges.rolsuper or privileges.rolbypassrls:
                raise RuntimeError(
                    "Use the restricted farmchain_api database role in production, never the migration owner."
                )
    if settings.auto_migrate:
        migrate_database()
    if settings.demo_login_enabled:
        with SessionLocal() as db:
            warm_demo_password_checks(db)
    yield


app = FastAPI(
    title="FarmChain API",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url="/api/redoc",
)
app.middleware("http")(security_middleware)
@app.middleware("http")
async def language_context(request: Request, call_next):
    from .request_locale import request_locale
    token=request_locale.set("en" if request.headers.get("accept-language", "vi").lower().startswith("en") else "vi")
    try:
        return await call_next(request)
    finally:
        request_locale.reset(token)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Idempotency-Key"],
)
app.include_router(auth_router)
app.include_router(business_router)
app.include_router(public_admin_router)
app.include_router(supply_router)
app.include_router(ai_router)
app.include_router(files_router)
app.include_router(admin_router)
app.include_router(stream_router)
app.include_router(records_router)
app.include_router(farmer_router)
app.include_router(packer_router)
app.include_router(quality_router)
app.include_router(control_router)
app.include_router(catalog_router)
app.include_router(customer_router)


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_: Request, __: IntegrityError):
    return JSONResponse(
        status_code=409,
        content={"detail": "Dữ liệu vi phạm ràng buộc duy nhất hoặc khóa ngoại."},
    )


@app.exception_handler(StaleDataError)
async def concurrent_update_handler(_: Request, __: StaleDataError):
    return JSONResponse(
        status_code=409,
        content={"detail": "Dữ liệu đã thay đổi đồng thời. Vui lòng tải lại."},
    )
