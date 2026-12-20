from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from .database import get_db, utcnow
from .api_common import require_roles, api_user, uid, audit, as_iso, get_scoped_lot
from .models import (
    Organization,
    Role,
    UserAccount,
    UserRoleAssignment,
    AuthSession,
    ChainOutbox,
    PublicFieldRule,
)
from .security import hash_password
from .blockchain import verify_record
from .settings import settings

router = APIRouter()
DB = Annotated[Session, Depends(get_db)]
Admin = Annotated[object, Depends(require_roles("ADMIN"))]


class OrganizationBody(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    org_type: Literal["FARMER_COOP", "PACKER", "ENTERPRISE", "CUSTOMER"]
    address: str | None = Field(default=None, max_length=1000)


class UserBody(BaseModel):
    email: str = Field(
        min_length=5, max_length=191, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    )
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=12, max_length=128)
    organization_id: str
    role: Literal["FARMER", "PACKER", "QA", "ADMIN", "CUSTOMER"]


class RoleBody(BaseModel):
    role: Literal["FARMER", "PACKER", "QA", "ADMIN", "CUSTOMER"]


class FacilityRolesBody(BaseModel):
    extra_roles: list[Literal["PACKER", "QA"]] = Field(max_length=2)
    expected_organization_id: str
    reason: str = Field(min_length=10, max_length=2000)


@router.put("/api/admin/users/{user_id}/facility-roles")
def facility_roles(user_id: str, body: FacilityRolesBody, db: DB, admin: Admin):
    from .api_common import role_code, roles_for
    user = db.query(UserAccount).filter_by(user_id=user_id).with_for_update().first()
    if not user or role_code(db,user) not in {"PACKER","QA"}:
        raise HTTPException(422,"Chỉ gán quyền cơ sở cho tài khoản Packer hoặc QA.")
    if user.organization_id != body.expected_organization_id:
        raise HTTPException(409,"Tổ chức đã thay đổi; hãy tải lại trước khi phân quyền.")
    wanted = set(body.extra_roles) - {role_code(db,user)}
    before = sorted(roles_for(db,user))
    roles = db.query(Role).filter(Role.role_code.in_(["PACKER","QA"]),Role.status=="ACTIVE").all()
    if wanted - {r.role_code for r in roles}:
        raise HTTPException(422,"Nhóm quyền đã ngừng hoạt động.")
    for role in roles:
        row = db.get(UserRoleAssignment,(user.user_id,role.role_id,user.organization_id))
        if not row and role.role_code in wanted:
            row=UserRoleAssignment(user_id=user.user_id,role_id=role.role_id,
                organization_id=user.organization_id,granted_by=admin.user_id,
                status="ACTIVE",created_at=utcnow(),updated_at=utcnow())
            db.add(row)
        elif row:
            row.status="ACTIVE" if role.role_code in wanted else "REVOKED"
            row.updated_at=utcnow()
    db.flush()
    db.query(AuthSession).filter_by(user_id=user_id).delete(synchronize_session=False)
    audit(db,admin,"FACILITY_ROLES_CHANGED","USER_ACCOUNT",user_id,body.reason,
          old_value={"roles":before},new_value={"roles":sorted(roles_for(db,user)),"organizationId":user.organization_id})
    db.commit()
    return {"user":api_user(db,user)}


class PublicRuleBody(BaseModel):
    entity_type: Literal["PLANTING_AREA", "CULTIVATION_ACTIVITY", "QA_REVIEW"]
    field_path: str = Field(min_length=1, max_length=80)
    is_public: bool


@router.get("/api/organizations")
def organizations(
    db: DB,
    _: Annotated[object, Depends(require_roles("FARMER", "PACKER", "QA", "ADMIN"))],
):
    return {
        "items": [
            {"id": o.organization_id, "name": o.name, "type": o.org_type}
            for o in db.query(Organization).filter_by(status="ACTIVE")
        ]
    }


@router.post("/api/admin/organizations", status_code=201)
def create_organization(body: OrganizationBody, db: DB, admin: Admin):
    org = Organization(
        organization_id=uid("org"),
        name=body.name,
        org_type=body.org_type,
        address=body.address,
        email=None,
        phone=None,
        status="ACTIVE",
        created_at=utcnow(),
    )
    db.add(org)
    audit(
        db, admin, "ORGANIZATION_CREATED", "ORGANIZATION", org.organization_id, org.name
    )
    db.commit()
    return {"id": org.organization_id}


@router.post("/api/admin/users", status_code=201)
def create_user(body: UserBody, db: DB, admin: Admin):
    org = db.get(Organization, body.organization_id)
    role = db.query(Role).filter_by(role_code=body.role, status="ACTIVE").first()
    if not org or org.status != "ACTIVE" or not role:
        raise HTTPException(422, "Tổ chức hoặc vai trò không hợp lệ.")
    if (
        db.query(UserAccount)
        .filter(func.lower(UserAccount.email) == body.email.lower())
        .first()
    ):
        raise HTTPException(409, "Email đã tồn tại.")
    user = UserAccount(
        user_id=uid("user"),
        organization_id=org.organization_id,
        role_id=role.role_id,
        email=body.email.lower(),
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        status="ACTIVE",
        created_at=utcnow(),
        password_changed_at=utcnow(),
        expires_at=None,
        locked_at=None,
    )
    db.add(user)
    db.flush()
    audit(db, admin, "USER_CREATED", "USER_ACCOUNT", user.user_id, body.role)
    db.commit()
    return {"user": api_user(db, user)}


@router.patch("/api/admin/users/{user_id}/role")
def update_role(user_id: str, body: RoleBody, db: DB, admin: Admin):
    user = db.query(UserAccount).filter_by(user_id=user_id).with_for_update().first()
    if not user:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    if user.user_id == admin.user_id:
        raise HTTPException(409, "Không thể tự thay đổi vai trò Admin đang đăng nhập.")
    role = db.query(Role).filter_by(role_code=body.role, status="ACTIVE").first()
    if not role:
        raise HTTPException(422, "Vai trò không hợp lệ.")
    user.role_id = role.role_id
    for grant in db.query(UserRoleAssignment).filter_by(user_id=user_id,status="ACTIVE"):
        grant.status="REVOKED";grant.updated_at=utcnow()
    db.query(AuthSession).filter_by(user_id=user_id).delete(synchronize_session=False)
    audit(db, admin, "ROLE_CHANGED", "USER_ACCOUNT", user_id, body.role)
    db.commit()
    return {"user": api_user(db, user)}


@router.put("/api/admin/public-field-rules")
def public_rules(body: PublicRuleBody, db: DB, admin: Admin):
    allowed = {
        "PLANTING_AREA": {"boundary_geojson"},
        "CULTIVATION_ACTIVITY": {"activity_type", "activity_detail"},
        "QA_REVIEW": {"reason"},
    }
    if body.field_path not in allowed[body.entity_type]:
        raise HTTPException(422, "Trường không nằm trong danh mục được phép công khai.")
    row = (
        db.query(PublicFieldRule)
        .filter_by(entity_type=body.entity_type, field_path=body.field_path)
        .first()
    )
    if not row:
        row = PublicFieldRule(
            rule_id=uid("rule"),
            entity_type=body.entity_type,
            field_path=body.field_path,
        )
        db.add(row)
    row.is_public, row.updated_by_user_id, row.updated_at = (
        body.is_public,
        admin.user_id,
        utcnow(),
    )
    audit(
        db,
        admin,
        "PUBLIC_RULE_UPDATED",
        "PUBLIC_FIELD_RULE",
        row.rule_id,
        str(body.is_public),
    )
    db.commit()
    return {"id": row.rule_id, "isPublic": row.is_public}


@router.get("/api/admin/blockchain/events")
def chain_events(
    db: DB, _: Admin, status: str | None = None, limit: int = Query(100, ge=1, le=500)
):
    query = db.query(ChainOutbox)
    if status:
        query = query.filter_by(status=status)
    return {
        "configured": bool(settings.rpc_url and settings.contract_address),
        "items": [
            {
                "eventId": e.event_id,
                "entityId": e.entity_id,
                "type": e.event_type,
                "status": e.status,
                "hash": e.payload_hash,
                "txHash": e.tx_hash,
                "blockNumber": e.block_number,
                "attempts": e.attempts,
                "lastError": e.last_error,
                "createdAt": as_iso(e.created_at),
            }
            for e in query.order_by(ChainOutbox.created_at.desc()).limit(limit)
        ],
    }


@router.get("/api/lots/{lot_id}/verify-integrity")
def verify(
    lot_id: str,
    db: DB,
    user: Annotated[object, Depends(require_roles("FARMER", "PACKER", "QA", "ADMIN"))],
):
    get_scoped_lot(db, user, lot_id)
    rows = (
        db.query(ChainOutbox)
        .filter_by(entity_id=lot_id)
        .order_by(ChainOutbox.created_at)
        .all()
    )
    return {
        "events": [{"eventId": r.event_id, **verify_record(db, r)} for r in rows],
        "meaning": "Kiểm chứng tính toàn vẹn của sự kiện được ghi nhận, không xác minh tính trung thực ngoài thực tế.",
    }


@router.post("/api/admin/blockchain/events/{event_id}/retry")
def retry_event(event_id: str, db: DB, admin: Admin):
    row = db.query(ChainOutbox).filter_by(event_id=event_id).with_for_update().first()
    if not row:
        raise HTTPException(404, "Không tìm thấy sự kiện.")
    if row.status not in {"PENDING", "TRANSACTION_FAILED", "NOT_ANCHORED"}:
        raise HTTPException(
            409, "Không được retry bằng chứng đã xác nhận hoặc có lỗi toàn vẹn."
        )
    row.attempts = 0
    row.next_attempt_at = utcnow()
    row.status = (
        "PENDING" if settings.rpc_url and settings.contract_address else "NOT_ANCHORED"
    )
    audit(
        db,
        admin,
        "BLOCKCHAIN_RETRY_REQUESTED",
        "CHAIN_OUTBOX",
        event_id,
        "Giữ nguyên payload và transaction đã ký nếu có.",
    )
    db.commit()
    return {"eventId": event_id, "status": row.status}
