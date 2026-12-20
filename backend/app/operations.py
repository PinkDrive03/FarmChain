"""Explicit local operations. Backups contain confidential data; never serve them via HTTP."""

import json
import base64
import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Date, DateTime, Numeric, LargeBinary, select, func, MetaData
from .database import Base, utcnow
from .models import (
    Organization,
    Role,
    Permission,
    RolePermission,
    UserAccount,
    UnitOfMeasure,
)
from .security import hash_password
from .provinces import seed_provinces
from .canonical import normalize


def bootstrap(db):
    email = os.getenv("FARMCHAIN_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("FARMCHAIN_ADMIN_PASSWORD", "")
    if "@" not in email or len(password) < 12:
        raise RuntimeError(
            "Set FARMCHAIN_ADMIN_EMAIL and FARMCHAIN_ADMIN_PASSWORD (at least 12 characters)."
        )
    if db.query(UserAccount).count():
        raise RuntimeError(
            "Bootstrap requires an empty account table; existing accounts are not overwritten."
        )
    now = utcnow()
    org = Organization(
        organization_id="org-system",
        name="FarmChain Administration",
        org_type="ENTERPRISE",
        status="ACTIVE",
        created_at=now,
    )
    db.add(org)
    for code in ("FARMER", "PACKER", "QA", "ADMIN", "CUSTOMER"):
        if not db.get(Role, "role-" + code.lower()):
            db.add(
                Role(
                    role_id="role-" + code.lower(),
                    role_code=code,
                    role_name=code,
                    status="ACTIVE",
                )
            )
    db.flush()
    admin = UserAccount(
        user_id="admin-initial",
        organization_id=org.organization_id,
        role_id="role-admin",
        full_name="FarmChain Admin",
        email=email,
        password_hash=hash_password(password),
        status="ACTIVE",
        created_at=now,
        password_changed_at=now,
    )
    db.add(admin)
    db.flush()
    grants = {
        "FARMER": [
            "area:manage",
            "season:manage",
            "log:manage",
            "lot:create",
            "lot:handover",
            "lot:read_own",
        ],
        "PACKER": [
            "lot:read_own",
            "lot:receive",
            "lot:package",
            "inventory:manage",
            "qr:issue",
        ],
        "QA": ["lot:read_own", "qa:review", "qa:approve", "qa:reject", "audit:read"],
        "CUSTOMER": ["trace:read", "feedback:create"],
    }
    codes = set(c for values in grants.values() for c in values) | {
        "user:manage",
        "rbac:manage",
        "catalog:manage",
        "audit:read",
        "system:read",
    }
    grants["ADMIN"] = list(codes)
    for code in sorted(codes):
        resource, action = code.split(":")
        permission_id = "perm-" + code.replace(":", "-").replace("_", "-")
        if not db.get(Permission, permission_id):
            db.add(
                Permission(
                    permission_id=permission_id,
                    resource_code=resource,
                    action_code=action,
                    description=code,
                )
            )
    db.flush()
    for role, permissions in grants.items():
        for code in permissions:
            db.add(
                RolePermission(
                    role_id="role-" + role.lower(),
                    permission_id="perm-" + code.replace(":", "-").replace("_", "-"),
                    granted_by_user_id=admin.user_id,
                    granted_at=now,
                )
            )
    for code, name, dimension in [
        ("kg", "Kilogram", "MASS"),
        ("ha", "Hecta", "AREA"),
        ("g", "Gram", "MASS"),
        ("l", "Lít", "VOLUME"),
    ]:
        if not db.query(UnitOfMeasure).filter_by(uom_code=code).first():
            db.add(
                UnitOfMeasure(
                    uom_id="uom-" + code,
                    uom_code=code,
                    uom_name=name,
                    dimension=dimension,
                )
            )
    seed_provinces(db)
    db.commit()


def backup(engine, path):
    payload = {
        "format": "FARMCHAIN-BACKUP-1",
        "createdAt": utcnow().isoformat(),
        "tables": {},
    }
    actual = MetaData()
    actual.reflect(bind=engine)
    with engine.connect().execution_options(
        isolation_level="SERIALIZABLE"
    ) as connection:
        with connection.begin():
            for table in actual.sorted_tables:
                if table.name == "schema_migration":
                    continue
                payload["tables"][table.name] = [
                    normalize({key: {"$binary": base64.b64encode(value).decode("ascii")} if isinstance(value, (bytes, bytearray, memoryview)) else value for key, value in dict(r).items()})
                    for r in connection.execute(select(table)).mappings()
                ]
    target = Path(path).resolve()
    with target.open("x", encoding="utf-8") as output:
        json.dump(payload, output, ensure_ascii=False, separators=(",", ":"))
    if os.name != "nt":
        target.chmod(0o600)
    return target


def restore(engine, path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("format") != "FARMCHAIN-BACKUP-1":
        raise RuntimeError("Unsupported backup format")
    if not set(payload["tables"]).issubset(
        set(Base.metadata.tables) - {"schema_migration"}
    ):
        raise RuntimeError(
            "Backup contains unknown tables. Restore with the matching application version."
        )
    with engine.begin() as connection:
        for table in Base.metadata.sorted_tables:
            if table.name == "province_boundary":
                from .province_data import is_bundled_province_row

                if all(
                    is_bundled_province_row(row)
                    for row in connection.execute(select(table)).mappings()
                ):
                    continue
            if (
                table.name != "schema_migration"
                and connection.execute(select(func.count()).select_from(table)).scalar()
            ):
                raise RuntimeError(
                    "Restore refused: destination contains business data. Restore to an empty database."
                )
        for table in Base.metadata.sorted_tables:
            if table.name == "schema_migration":
                continue
            rows = payload["tables"].get(table.name, [])
            for row in rows:
                for column in table.columns:
                    value = row.get(column.name)
                    if value is None:
                        continue
                    if isinstance(column.type, LargeBinary):
                        if not isinstance(value, dict) or set(value) != {"$binary"}:
                            raise RuntimeError("Invalid binary backup data")
                        row[column.name] = base64.b64decode(value["$binary"], validate=True)
                    elif isinstance(column.type, DateTime):
                        row[column.name] = datetime.fromisoformat(
                            value.replace("Z", "+00:00")
                        )
                    elif isinstance(column.type, Date):
                        row[column.name] = date.fromisoformat(value)
                    elif isinstance(column.type, Numeric):
                        row[column.name] = Decimal(value)
            if rows:
                if table.name == "province_boundary":
                    for row in rows:
                        existing = connection.execute(
                            select(table.c.code).where(table.c.code == row["code"])
                        ).scalar()
                        if existing:
                            connection.execute(
                                table.update()
                                .where(table.c.code == row["code"])
                                .values(**row)
                            )
                        else:
                            connection.execute(table.insert().values(**row))
                else:
                    connection.execute(table.insert(), rows)
        from .migrations import backfill_scope

        backfill_scope(connection)
        from .province_data import install_bundled_provinces

        install_bundled_provinces(connection)
