from __future__ import annotations

from datetime import timedelta
from functools import lru_cache
import hashlib
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from .api_common import (
    api_user,
    as_iso,
    audit,
    capabilities_for,
    current_user,
    new_token,
    role_code,
    scoped_areas,
    scoped_lots,
    serialize_area,
    serialize_lot,
    set_session_cookie,
    session_is_expired,
    role_for,
    org_for,
)
from .database import get_db, utcnow, Base
from .models import (
    AuthSession,
    AuditLog,
    CropType,
    CultivationActivity,
    CultivationLog,
    Role,
    UnitOfMeasure,
    UserAccount,
)
from .security import verify_password
from .seed import DEMO_PASSWORD
from .preset_accounts import PRESET_PROFILES, matches_preset_identity
from .settings import settings
from .cultivation import effective_detail


router = APIRouter()


class LoginBody(BaseModel):
    email: str = Field(min_length=5, max_length=191)
    password: str = Field(min_length=8, max_length=128)


@lru_cache(maxsize=128)
def demo_password_matches(encoded: str) -> bool:
    # Discovery only: the hash is the cache key, so a password change invalidates it.
    # Real login always verifies the submitted password independently below.
    return verify_password(DEMO_PASSWORD, encoded)


def warm_demo_password_checks(db: Session) -> None:
    if not settings.demo_login_enabled:
        return
    users = db.query(UserAccount).filter(
        UserAccount.user_id.in_(PRESET_PROFILES),
        UserAccount.status == "ACTIVE",
    ).all()
    for user in users:
        if matches_preset_identity(user):
            demo_password_matches(user.password_hash)


@router.get("/api/health")
def health(db: Annotated[Session, Depends(get_db)]):
    db.query(func.count(UserAccount.user_id)).scalar()
    return {
        "status": "ok",
        "database": db.bind.dialect.name,
        "schemaTables": len(Base.metadata.tables),
        **({"testDatabase":db.bind.url.database} if settings.environment=="test" and (db.bind.url.database or '').startswith('farmchain_test_trace_') else {}),
    }


@router.get("/api/demo/accounts")
def demo_accounts(db: Annotated[Session, Depends(get_db)]):
    if not settings.demo_login_enabled:
        raise HTTPException(404, "Tài khoản truy cập nhanh không khả dụng.")
    users = (
        db.query(UserAccount)
        .join(Role, Role.role_id == UserAccount.role_id)
        .filter(
            UserAccount.user_id.in_(PRESET_PROFILES),
            UserAccount.status == "ACTIVE",
        )
        .order_by(Role.role_code)
        .all()
    )
    return {
        "accounts": [
            api_user(db, user, demo_password=DEMO_PASSWORD)
            for user in users
            if matches_preset_identity(user)
            and user.locked_at is None
            and (user.expires_at is None or not session_is_expired(user.expires_at))
            and role_for(db, user).status == "ACTIVE"
            and org_for(db, user).status == "ACTIVE"
            and demo_password_matches(user.password_hash)
        ]
    }


@router.post("/api/auth/login")
def login(
    body: LoginBody,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
):
    user = (
        db.query(UserAccount)
        .filter(func.lower(UserAccount.email) == body.email.strip().lower())
        .first()
    )
    # Former addresses still resolve the same existing account after a profile update.
    if user is None:
        requested = body.email.strip().lower()
        preset_id = next((key for key, profile in PRESET_PROFILES.items() if profile[2] == requested), None)
        if preset_id:
            candidate = db.get(UserAccount, preset_id)
            if candidate and matches_preset_identity(candidate):
                user = candidate
    if (
        not user
        or user.status != "ACTIVE"
        or user.locked_at is not None
        or (user.expires_at is not None and session_is_expired(user.expires_at))
        or not verify_password(body.password, user.password_hash)
    ):
        raise HTTPException(401, "Email hoặc mật khẩu không đúng.")
    if role_for(db, user).status != "ACTIVE" or org_for(db, user).status != "ACTIVE":
        raise HTTPException(403, "Vai trò hoặc tổ chức đã ngừng hoạt động.")
    token = new_token()
    db.add(
        AuthSession(
            token=hashlib.sha256(token.encode()).hexdigest(),
            user_id=user.user_id,
            expires_at=utcnow() + timedelta(hours=settings.session_hours),
            created_at=utcnow(),
        )
    )
    audit(db, user, "LOGIN", "USER_ACCOUNT", user.user_id, "Đăng nhập thành công")
    db.commit()
    set_session_cookie(response, token)
    return {"user": api_user(db, user)}


@router.post("/api/auth/logout")
def logout(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Cookie(alias=settings.session_cookie)] = None,
):
    if token:
        auth_session = db.get(AuthSession, hashlib.sha256(token.encode()).hexdigest())
        if auth_session:
            db.delete(auth_session)
            db.commit()
    response.delete_cookie(settings.session_cookie, path="/")
    return {"ok": True}


@router.get("/api/auth/me")
def me(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(current_user)],
):
    return {"user": api_user(db, user), "capabilities": capabilities_for(db, user)}


@router.get("/api/dashboard")
def dashboard(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[UserAccount, Depends(current_user)],
):
    role = role_code(db, user)
    lots = scoped_lots(db, user).all()
    serialized = [serialize_lot(db, lot) for lot in lots]
    if role == "CUSTOMER":
        for item in serialized:
            item["availableKg"] = None
            item["receivedKg"] = None
    areas = scoped_areas(db, user).all()
    growing_areas = [serialize_area(db, area, user) for area in areas]
    cultivation_logs: list[dict] = []
    if role != "CUSTOMER":
        area_ids = [area.area_id for area in areas]
        rows = (
            db.query(CultivationActivity, CultivationLog)
            .join(CultivationLog, CultivationLog.log_id == CultivationActivity.log_id)
            .filter(CultivationLog.area_id.in_(area_ids or ["-"]))
            .order_by(CultivationActivity.activity_at.desc())
            .limit(50)
            .all()
        )
        cultivation_logs = [
            {
                "id": activity.activity_id,
                "areaId": log.area_id,
                "activity": activity.activity_type,
                "detail": effective_detail(db, activity),
                "occurredAt": as_iso(activity.activity_at),
                "locked": log.status == "LOCKED",
            }
            for activity, log in rows
        ]

    audit_query = db.query(AuditLog).order_by(AuditLog.created_at.desc())
    if role != "ADMIN":
        audit_query = audit_query.filter(AuditLog.actor_user_id == user.user_id)
    activities = [
        {
            "id": row.audit_id,
            "title": row.action_type,
            "action": row.reason or row.entity_type,
            "time": as_iso(row.created_at),
        }
        for row in audit_query.limit(12).all()
    ]
    pending = sum(
        1
        for lot in serialized
        if lot["status"]
        in {
            "HANDOVER_PENDING",
            "QA_PENDING",
            "QA_REVIEWING",
            "QA_SUPPLEMENT",
            "QA_RETEST_PENDING",
        }
    )
    approved = sum(1 for lot in serialized if lot["status"] == "APPROVED")
    total_kg = sum(float(lot["quantityKg"] or 0) for lot in serialized)
    stats = [
        {
            "label": "Lô trong phạm vi",
            "value": str(len(serialized)),
            "unit": "lô",
            "hint": "Dữ liệu database theo quyền",
            "tone": "emerald",
        },
        {
            "label": "Đang chờ xử lý",
            "value": str(pending),
            "unit": "lô",
            "hint": "Theo trạng thái nghiệp vụ",
            "tone": "amber",
        },
        {
            "label": "Đã phê duyệt",
            "value": str(approved),
            "unit": "lô",
            "hint": "Đủ điều kiện công khai",
            "tone": "lime",
        },
        {
            "label": "Khối lượng",
            "value": f"{total_kg:,.0f}",
            "unit": "kg",
            "hint": "Tổng khối lượng thu hoạch",
            "tone": "teal",
        },
    ]
    return {
        "user": api_user(db, user),
        "capabilities": capabilities_for(db, user),
        "demoSwitcher": settings.demo_login_enabled,
        "stats": stats,
        "lots": serialized,
        "activities": activities,
        "growingAreas": growing_areas,
        "cultivationLogs": cultivation_logs,
        "serverTime": as_iso(utcnow()),
    }


@router.get("/api/catalogs")
def catalogs(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[UserAccount, Depends(current_user)],
):
    return {
        "cropTypes": [
            {"id": row.crop_type_id, "name": row.crop_name, "variety": row.variety}
            for row in db.query(CropType).filter_by(status="ACTIVE").order_by(CropType.crop_name).all()
        ],
        "units": [
            {"id": row.uom_id, "code": row.uom_code, "name": row.uom_name}
            for row in db.query(UnitOfMeasure).filter_by(status="ACTIVE").order_by(UnitOfMeasure.uom_code).all()
        ],
    }
