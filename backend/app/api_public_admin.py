from __future__ import annotations

from .record_labels import original_trace_code

import io
from typing import Annotated, Literal

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from .api_common import (
    api_user,
    as_iso,
    audit,
    require_roles,
    uid,
)
from .database import get_db, utcnow
from .qr_links import published_qr_url
from .models import (
    AuditLog,
    BlockchainEvidence,
    ConsumerFeedback,
    HarvestLot,
    Permission,
    QRCode,
    Role,
    RolePermission,
    UserAccount,
)


router = APIRouter()


class FeedbackBody(BaseModel):
    feedback_type: Literal["QUALITY", "TRACEABILITY", "SAFETY", "OTHER"] = "OTHER"
    description: str = Field(min_length=5, max_length=2000)


class AccountStatusBody(BaseModel):
    status: Literal["ACTIVE", "LOCKED", "DISABLED"]


def trace_payload(db: Session, qr: QRCode) -> dict:
    from .passport import build_passport

    return build_passport(db, qr)


@router.get("/api/public/trace/{code}")
def public_trace(code: str, db: Annotated[Session, Depends(get_db)]):
    qr = (
        db.query(QRCode)
        .filter(
            or_(
                func.upper(QRCode.batch_code) == original_trace_code(code),
                QRCode.qr_id == code,
            )
        )
        .first()
    )
    if not qr:
        lot = (
            db.query(HarvestLot)
            .filter(func.upper(HarvestLot.lot_code) == original_trace_code(code))
            .first()
        )
        if lot:
            raise HTTPException(403, "Lô tồn tại nhưng chưa đủ điều kiện công khai.")
        raise HTTPException(404, "Mã truy xuất không tồn tại.")
    return trace_payload(db, qr)


@router.get("/api/public/trace/{code}/qr.svg")
def public_qr(code: str, db: Annotated[Session, Depends(get_db)]):
    qr = db.query(QRCode).filter(func.upper(QRCode.batch_code) == original_trace_code(code)).first()
    if not qr:
        raise HTTPException(404, "Mã truy xuất không tồn tại.")
    trace_payload(db, qr)
    image = qrcode.make(
        published_qr_url(qr.canonical_uri, qr.batch_code),
        image_factory=qrcode.image.svg.SvgPathFillImage,
        box_size=8,
        border=4,
    )
    output = io.BytesIO()
    image.save(output)
    return Response(
        content=output.getvalue(),
        media_type="image/svg+xml",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/api/public/trace/{code}/feedback", status_code=201)
def create_feedback(
    code: str,
    body: FeedbackBody,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
):
    qr = db.query(QRCode).filter(func.upper(QRCode.batch_code) == original_trace_code(code)).first()
    if not qr:
        raise HTTPException(404, "Mã truy xuất không tồn tại.")
    trace_payload(db, qr)
    feedback = ConsumerFeedback(
        feedback_id=uid("feedback"),
        qr_id=qr.qr_id,
        feedback_type=body.feedback_type,
        description=body.description.strip(),
        status="RECEIVED",
        created_at=utcnow(),
    )
    from .api_customer import register_feedback
    tracking_code = register_feedback(db, feedback, request)
    db.add(feedback)
    source = request.client.host if request.client else "unknown"
    audit(
        db,
        None,
        "FEEDBACK_CREATED",
        "CONSUMER_FEEDBACK",
        feedback.feedback_id,
        f"{body.feedback_type}; {source}",
    )
    db.commit()
    return {"id": feedback.feedback_id, "status": feedback.status, "trackingCode": tracking_code}


@router.get("/api/admin/users")
def admin_users(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[UserAccount, Depends(require_roles("ADMIN"))],
):
    return {
        "items": [
            {
                **api_user(db, user),
                "status": user.status,
                "createdAt": as_iso(user.created_at),
            }
            for user in db.query(UserAccount)
            .order_by(UserAccount.created_at.desc())
            .all()
        ]
    }


@router.patch("/api/admin/users/{user_id}/status")
def admin_user_status(
    user_id: str,
    body: AccountStatusBody,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[UserAccount, Depends(require_roles("ADMIN"))],
):
    user = db.get(UserAccount, user_id)
    if not user:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    if user.user_id == admin.user_id and body.status != "ACTIVE":
        raise HTTPException(409, "Không thể tự khóa tài khoản Admin đang đăng nhập.")
    user.status = body.status
    from .models import AuthSession
    if body.status != "ACTIVE":
        db.query(AuthSession).filter_by(user_id=user_id).delete(synchronize_session=False)
    user.locked_at = utcnow() if body.status == "LOCKED" else None
    audit(
        db,
        admin,
        "ACCOUNT_STATUS_UPDATED",
        "USER_ACCOUNT",
        user.user_id,
        body.status,
    )
    db.commit()
    return {"user": api_user(db, user), "status": user.status}


@router.get("/api/admin/audit-logs")
def admin_audit_logs(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[UserAccount, Depends(require_roles("ADMIN"))],
    limit: int = 100,
):
    rows = (
        db.query(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .limit(min(max(limit, 1), 500))
        .all()
    )
    return {
        "items": [
            {
                "id": row.audit_id,
                "actorId": row.actor_user_id,
                "role": row.actor_role_snapshot,
                "action": row.action_type,
                "entity": row.entity_type,
                "recordId": row.record_id,
                "reason": row.reason,
                "outcome": row.outcome,
                "createdAt": as_iso(row.created_at),
            }
            for row in rows
        ]
    }


@router.get("/api/admin/rbac")
def admin_rbac(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[UserAccount, Depends(require_roles("ADMIN"))],
):
    roles = db.query(Role).order_by(Role.role_code).all()
    result = []
    for role in roles:
        rows = (
            db.query(Permission.resource_code, Permission.action_code)
            .join(
                RolePermission, RolePermission.permission_id == Permission.permission_id
            )
            .filter(RolePermission.role_id == role.role_id)
            .order_by(Permission.resource_code, Permission.action_code)
            .all()
        )
        result.append(
            {
                "id": role.role_id,
                "code": role.role_code,
                "name": role.role_name,
                "permissions": [f"{resource}:{action}" for resource, action in rows],
            }
        )
    return {"roles": result}


@router.get("/api/admin/system-status")
def admin_system_status(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[UserAccount, Depends(require_roles("ADMIN"))],
):
    evidence = (
        db.query(BlockchainEvidence)
        .order_by(BlockchainEvidence.created_at.desc())
        .first()
    )
    from .settings import settings
    from .models import ChainOutbox

    counts = dict(
        db.query(ChainOutbox.status, func.count(ChainOutbox.event_id))
        .group_by(ChainOutbox.status)
        .all()
    )
    return {
        "database": {"engine": db.bind.dialect.name, "status": "CONNECTED"},
        "blockchain": {
            "status": "CONFIGURED_UNCHECKED"
            if settings.rpc_url and settings.contract_address
            else "NOT_CONNECTED",
            "latestLocalHash": evidence.payload_hash if evidence else None,
            "eventsByStatus": counts,
            "chainId": settings.chain_id,
        },
        "ai": {
            "status": "CONFIGURED_UNCHECKED"
            if settings.gemini_api_key or settings.local_ai_url
            else "NOT_CONNECTED"
        },
        "storage": {
            "status": "CONFIGURED_UNCHECKED"
            if settings.supabase_url and settings.supabase_service_key
            else "LOCAL_ONLY"
        },
        "warning": "CONFIGURED_UNCHECKED chỉ có nghĩa đã cấu hình, không thay thế kiểm thử kết nối thực tế.",
    }
