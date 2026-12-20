from __future__ import annotations

import secrets
import hashlib
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from .database import get_db, utcnow
from .models import (
    AuthSession,
    AuditLog,
    CropType,
    CropSeason,
    HarvestLot,
    IdempotencyRequest,
    LotHandover,
    LotLossRecord,
    LotReceipt,
    LotStatusHistory,
    Organization,
    Permission,
    PlantingArea,
    Role,
    RolePermission,
    SupplyChainEvent,
    UserAccount,
    UserRoleAssignment,
)
from .settings import settings
from .http_security import request_fingerprint


ROLE_LABELS = {
    "FARMER": "Nông dân / Nông hộ",
    "PACKER": "Cơ sở thu mua & đóng gói",
    "QA": "Cơ sở thu mua & đóng gói",
    "ADMIN": "Quản trị viên",
    "CUSTOMER": "Khách hàng / Người tiêu dùng",
}

STATUS_LABELS = {
    "PACKAGED": "Chưa gửi QA",
    "QA_REVIEWING": "Đang kiểm định",
    "QA_SUPPLEMENT": "Yêu cầu bổ sung",
    "QA_RETEST_PENDING": "Chờ tái kiểm định",
    "CANCELLED": "Đã hủy bàn giao",
    "CULTIVATING": "Chờ bàn giao",
    "HANDOVER_PENDING": "Chờ tiếp nhận",
    "RECEIVED": "Đã tiếp nhận",
    "QA_PENDING": "Chờ QA kiểm duyệt",
    "APPROVED": "Đã phê duyệt",
    "REJECTED": "QA từ chối",
    "QUARANTINED": "CẢNH BÁO: Lô hàng đang bị cách ly",
    "RECALLED": "THU HỒI: Ngừng sử dụng và liên hệ đơn vị cung cấp",
    "CONSUMED": "Đã sử dụng cho lô thành phẩm",
}


def uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:24]}"


def as_number(value: Decimal | float | int | None) -> float | None:
    return float(value) if value is not None else None


def as_iso(value: datetime | date | None) -> str | None:
    return value.isoformat() if value is not None else None


def role_for(db: Session, user: UserAccount) -> Role:
    role = db.get(Role, user.role_id)
    if not role:
        raise HTTPException(403, "Tài khoản chưa được gán vai trò hợp lệ.")
    return role


def org_for(db: Session, user: UserAccount) -> Organization:
    org = db.get(Organization, user.organization_id)
    if not org:
        raise HTTPException(403, "Tổ chức của tài khoản không còn khả dụng.")
    return org


def role_code(db: Session, user: UserAccount) -> str:
    return role_for(db, user).role_code


def roles_for(db: Session, user: UserAccount) -> set[str]:
    primary = role_for(db, user)
    codes = {primary.role_code} if primary.status == "ACTIVE" else set()
    # Extra grants never cross the account's current organization, or elevate to Admin.
    if primary.role_code in {"PACKER", "QA"}:
        codes.update(code for (code,) in db.query(Role.role_code)
            .join(UserRoleAssignment, UserRoleAssignment.role_id == Role.role_id)
            .filter(UserRoleAssignment.user_id == user.user_id,
                    UserRoleAssignment.organization_id == user.organization_id,
                    UserRoleAssignment.status == "ACTIVE", Role.status == "ACTIVE",
                    Role.role_code.in_(["PACKER", "QA"])).all())
    return codes


def has_role(db: Session, user: UserAccount, code: str) -> bool:
    return code in roles_for(db, user)


def capabilities_for(db: Session, user: UserAccount) -> list[str]:
    rows = (
        db.query(Permission.resource_code, Permission.action_code)
        .join(RolePermission, RolePermission.permission_id == Permission.permission_id)
        .join(Role, Role.role_id == RolePermission.role_id)
        .filter(Role.role_code.in_(roles_for(db, user)), Role.status == "ACTIVE")
        .order_by(Permission.resource_code, Permission.action_code)
        .all()
    )
    return sorted({f"{resource}:{action}" for resource, action in rows})


def api_user(
    db: Session, user: UserAccount, *, demo_password: str | None = None
) -> dict:
    role = role_for(db, user)
    org = org_for(db, user)
    result = {
        "id": user.user_id,
        "email": user.email,
        "fullName": user.full_name,
        "role": role.role_code,
        "roleLabel": ROLE_LABELS.get(role.role_code, role.role_name),
        "avatar": "",
        "organization": org.name,
        "organizationId": user.organization_id,
        "roles": sorted(roles_for(db, user)),
        "workspaceRole": "PACKER" if role.role_code in {"PACKER", "QA"} else role.role_code,
    }
    if demo_password is not None:
        result["demoPassword"] = demo_password
    return result


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.session_cookie,
        token,
        httponly=True,
        secure=settings.environment.lower() in {"production", "prod"},
        samesite="lax",
        max_age=settings.session_hours * 3600,
        path="/",
    )


def session_is_expired(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value <= utcnow()


def current_user(
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Cookie(alias=settings.session_cookie)] = None,
) -> UserAccount:
    if not token:
        raise HTTPException(401, "Bạn chưa đăng nhập.")
    auth_session = db.get(AuthSession, hashlib.sha256(token.encode()).hexdigest())
    if not auth_session or session_is_expired(auth_session.expires_at):
        if auth_session:
            db.delete(auth_session)
            db.commit()
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
    user = db.get(UserAccount, auth_session.user_id)
    if not user or user.status != "ACTIVE" or user.locked_at is not None:
        raise HTTPException(401, "Tài khoản đã bị khóa hoặc ngừng hoạt động.")
    if user.expires_at and session_is_expired(user.expires_at):
        raise HTTPException(401, "Tài khoản đã hết hạn.")
    if role_for(db, user).status != "ACTIVE" or org_for(db, user).status != "ACTIVE":
        raise HTTPException(403, "Vai trò hoặc tổ chức đã ngừng hoạt động.")
    return user


def require_roles(*allowed: str):
    def dependency(
        db: Annotated[Session, Depends(get_db)],
        user: Annotated[UserAccount, Depends(current_user)],
    ) -> UserAccount:
        if not roles_for(db, user).intersection(allowed):
            raise HTTPException(403, "Bạn không có quyền thực hiện thao tác này.")
        return user

    return dependency


def audit(
    db: Session,
    user: UserAccount | None,
    action: str,
    entity: str,
    record_id: str,
    reason: str,
    *,
    outcome: str = "SUCCESS",
    old_value: dict | None = None,
    new_value: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            audit_id=uid("audit"),
            actor_user_id=user.user_id if user else None,
            actor_role_snapshot=role_code(db, user) if user else "PUBLIC",
            action_type=action,
            entity_type=entity,
            record_id=record_id,
            old_value_json=old_value,
            new_value_json=new_value,
            reason=reason,
            event_category="BUSINESS" if user else "PUBLIC",
            outcome=outcome,
            source_ip=None,
            created_at=utcnow(),
        )
    )


def add_history(
    db: Session,
    lot: HarvestLot,
    user: UserAccount,
    old: str,
    new: str,
    reason: str,
    handover_id: str | None = None,
) -> None:
    db.add(
        LotStatusHistory(
            status_history_id=uid("status"),
            lot_id=lot.lot_id,
            handover_id=handover_id,
            changed_by_user_id=user.user_id,
            old_status=old,
            new_status=new,
            changed_at=utcnow(),
            reason=reason,
        )
    )


def add_event(
    db: Session,
    lot: HarvestLot,
    user: UserAccount,
    event_type: str,
    location: str,
    description: str,
    *,
    facts: dict | None = None,
) -> None:
    now = utcnow()
    event = SupplyChainEvent(
        event_id=uid("event"),
        lot_id=lot.lot_id,
        recorded_by_user_id=user.user_id,
        event_type=event_type,
        location_label=location,
        occurred_at=now,
        recorded_at=now,
        description=description,
        facts_json={
            "lotCode": lot.lot_code,
            "areaId": lot.area_id,
            "seasonId": lot.season_id,
            "harvestDate": lot.harvest_date.isoformat(),
            "harvestKg": str(lot.harvest_quantity),
            "statusAtEvent": lot.status,
            "availableKgAtEvent": str(lot.available_kg)
            if lot.available_kg is not None
            else None,
            "packaging": lot.packaging_json,
            **(facts or {}),
        },
    )
    db.add(event)
    db.flush()
    from .blockchain import enqueue_event
    from .workflow import notify_lot

    enqueue_event(db, event)
    notify_lot(db, lot, event_type, description)


def assert_version(lot: HarvestLot, expected: int) -> None:
    if lot.record_version != expected:
        raise HTTPException(
            409, "Dữ liệu đã được người khác cập nhật. Vui lòng tải lại."
        )


def scoped_lots(db: Session, user: UserAccount):
    role = role_code(db, user)
    query = db.query(HarvestLot)
    if role == "FARMER":
        query = query.join(
            PlantingArea, PlantingArea.area_id == HarvestLot.area_id
        ).filter(PlantingArea.organization_id == user.organization_id)
    elif roles_for(db, user).intersection({"PACKER", "QA"}):
        from sqlalchemy import or_

        pending = db.query(LotHandover.lot_id).filter(
            LotHandover.to_org_id == user.organization_id,
            or_(
                LotHandover.status == "PENDING", LotHandover.source_lot_id.is_not(None)
            ),
        )
        grants = roles_for(db, user)
        scopes = []
        if "PACKER" in grants:
            scopes.extend([HarvestLot.custodian_org_id == user.organization_id,
                           HarvestLot.lot_id.in_(pending)])
        if "QA" in grants:
            scopes.append(HarvestLot.qa_org_id == user.organization_id)
        query = query.filter(or_(*scopes))
    elif role == "CUSTOMER":
        from .models import QRCode

        query = query.filter(
            HarvestLot.status.in_(["APPROVED", "RECALLED", "QUARANTINED"]),
            HarvestLot.lot_id.in_(
                db.query(QRCode.lot_id).filter(QRCode.status.like("ACTIVE%"))
            ),
        )
    return query.distinct().order_by(HarvestLot.updated_at.desc())


def scoped_areas(db: Session, user: UserAccount):
    role = role_code(db, user)
    query = db.query(PlantingArea)
    if role == "FARMER":
        query = query.filter(PlantingArea.organization_id == user.organization_id)
    elif role in {"PACKER", "QA", "CUSTOMER"}:
        query = query.filter(
            PlantingArea.area_id.in_(
                scoped_lots(db, user).with_entities(HarvestLot.area_id).order_by(None)
            )
        )
    return query.distinct().order_by(PlantingArea.created_at.desc())


def serialize_area(db: Session, area: PlantingArea, user: UserAccount) -> dict:
    crop = db.get(CropType, area.crop_type_id)
    organization = db.get(Organization, area.organization_id)
    role = role_code(db, user)
    seasons = (
        db.query(CropSeason)
        .filter(CropSeason.area_id == area.area_id)
        .order_by(CropSeason.start_date.desc())
        .all()
    )
    hectares = as_number(area.area_size) or 0
    boundary = area.boundary_geojson
    if role == "CUSTOMER":
        from .models import PublicFieldRule

        rules = (
            db.query(PublicFieldRule)
            .filter_by(entity_type="PLANTING_AREA", field_path="boundary_geojson")
            .all()
        )
        if not rules or not all(r.is_public for r in rules):
            boundary = None
        seasons = []
    return {
        "id": area.area_id,
        "code": area.area_id,
        "name": area.area_name,
        "cropTypeId": area.crop_type_id,
        "crop": crop.crop_name if crop else "Nông sản",
        "areaHectares": hectares,
        "areaSquareMeters": hectares * 10_000,
        "boundaryGeojson": boundary,
        "provinceCode": area.province_code,
        "commune": area.commune,
        "version": area.record_version,
        "status": area.status,
        "organization": organization.name if organization else "Không xác định",
        "canEdit": role == "ADMIN"
        or (role == "FARMER" and area.organization_id == user.organization_id),
        "showOnCultivationMap": not seasons or any(s.status in {"ACTIVE","PLANNED"} for s in seasons),
        "seasons": [
            {
                "id": season.season_id,
                "name": season.season_name,
                "startDate": as_iso(season.start_date),
                "endDate": as_iso(season.end_date),
                "status": season.status,
            }
            for season in seasons
        ],
    }


def get_scoped_lot(db: Session, user: UserAccount, lot_id: str, *, lock: bool = True) -> HarvestLot:
    lot = db.get(HarvestLot, lot_id)
    if not lot:
        raise HTTPException(404, "Không tìm thấy lô nông sản.")
    allowed = scoped_lots(db, user).filter(HarvestLot.lot_id == lot_id).first()
    if not allowed:
        raise HTTPException(403, "Bạn không có quyền truy cập lô này.")
    query = (
        db.query(HarvestLot)
        .filter_by(lot_id=lot_id)
        .populate_existing()
    )
    return (query.with_for_update() if lock else query).one()


def receipt_for(db: Session, lot_id: str) -> LotReceipt | None:
    return (
        db.query(LotReceipt)
        .join(LotHandover, LotHandover.handover_id == LotReceipt.handover_id)
        .filter(LotHandover.lot_id == lot_id)
        .order_by(LotReceipt.received_at.desc())
        .first()
    )


def loss_for(db: Session, lot_id: str) -> LotLossRecord | None:
    return (
        db.query(LotLossRecord)
        .filter_by(lot_id=lot_id)
        .order_by(LotLossRecord.recorded_at.desc())
        .first()
    )


def serialize_lot(db: Session, lot: HarvestLot) -> dict:
    area = db.get(PlantingArea, lot.area_id)
    crop = db.get(CropType, area.crop_type_id) if area else None
    receipt = receipt_for(db, lot.lot_id)
    loss = loss_for(db, lot.lot_id)
    crop_name = crop.crop_name if crop else "Nông sản"
    return {
        "id": lot.lot_id,
        "code": lot.lot_code,
        "name": f"{crop_name} · {lot.lot_code}",
        "crop": crop_name,
        "cropTypeId": crop.crop_type_id if crop else None,
        "area": area.area_name if area else "Không xác định",
        "quantityKg": as_number(lot.harvest_quantity),
        "availableKg": as_number(lot.available_kg),
        "kind": lot.kind,
        "custodianOrgId": lot.custodian_org_id,
        "qaOrgId": lot.qa_org_id,
        "packaging": lot.packaging_json,
        "location": lot.storage_location,
        "grade": lot.quality_grade,
        "receivedKg": as_number(receipt.actual_quantity) if receipt else None,
        "packagedKg": as_number(loss.output_quantity) if loss else None,
        "harvestDate": lot.harvest_date.isoformat(),
        "status": lot.status,
        "statusLabel": STATUS_LABELS.get(lot.status, lot.status),
        "version": lot.record_version,
        "updatedAt": as_iso(lot.updated_at),
    }


def idempotent_result(
    db: Session,
    user: UserAccount,
    operation: str,
    key: str | None,
) -> dict | None:
    if not key:
        return None
    row = (
        db.query(IdempotencyRequest)
        .filter_by(user_id=user.user_id, operation=operation, idempotency_key=key)
        .first()
    )
    if row:
        if row.request_hash != request_fingerprint.get():
            raise HTTPException(
                409, "Idempotency-Key đã được dùng cho một yêu cầu khác."
            )
    return row.response_json if row else None


def save_idempotent(
    db: Session,
    user: UserAccount,
    operation: str,
    key: str | None,
    resource_id: str,
    response_json: dict,
) -> None:
    if key:
        db.add(
            IdempotencyRequest(
                request_id=uid("request"),
                user_id=user.user_id,
                operation=operation,
                idempotency_key=key,
                resource_id=resource_id,
                response_json=response_json,
                request_hash=request_fingerprint.get(),
                created_at=utcnow(),
            )
        )


def new_token() -> str:
    return secrets.token_urlsafe(48)
