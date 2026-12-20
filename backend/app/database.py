from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    inspect,
    insert,
    select,
    false,
)
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool
from sqlalchemy.schema import CreateColumn, AddConstraint
from fastapi import Request
import hashlib

from .schema_catalog import SCHEMA_SPEC
from .settings import settings


NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


OPTIONAL_FIELDS = {
    "address",
    "phone",
    "email",
    "expires_at",
    "password_changed_at",
    "locked_at",
    "boundary_geojson",
    "end_date",
    "copied_from_log_id",
    "uom_id",
    "performed_by_user_id",
    "quantity",
    "performer_name",
    "reviewed_by_user_id",
    "resulting_version_id",
    "uploaded_by_user_id",
    "caption",
    "yield_impact",
    "quality_impact",
    "target_lot_id",
    "note",
    "handover_id",
    "completed_at",
    "details",
    "personnel_id",
    "unit_id",
    "step_id",
    "affected_quantity",
    "llm_config_id",
    "completed_at",
    "error_message",
    "target_unit_id",
    "due_at",
    "read_at",
    "actor_user_id",
    "old_value_json",
    "new_value_json",
    "reason",
    "source_ip",
    "draft_id",
    "checklist_id",
    "minutes_file_id",
    "closed_at",
    "reviewed_by_user_id",
    "reviewed_at",
    "activated_at",
    "note",
    "confirmed_at",
    "valid_from",
    "valid_to",
    "recorded_by_user_id",
    "verification_event_id",
    "actor_user_id",
    "unsubscribed_at",
    "sent_at",
    "last_error",
    "confirmed_at",
    "last_test_at",
    "last_test_status",
    "retired_at",
    "tx_hash",
    "block_number",
    "submitted_at",
    "confirmed_at",
    "contract_address",
    "deployment_tx_hash",
    "deployed_at",
    "finalized_at",
}

TEXT_HINTS = (
    "description",
    "detail",
    "content",
    "message",
    "reason",
    "note",
    "address",
    "snapshot",
    "payload",
    "error",
    "abi_json",
    "bytecode",
    "geojson",
)
NUMERIC_HINTS = (
    "quantity",
    "area_size",
    "temperature",
    "humidity",
    "loss_rate",
    "file_size",
    "block_height",
    "peer_count",
    "attempt_count",
    "timeout_seconds",
    "block_number",
)
INTEGER_FIELDS = {
    "version_no",
    "display_order",
    "attempt_no",
    "attempt_count",
    "file_size",
    "block_number",
    "block_height",
    "peer_count",
    "chain_id",
    "timeout_seconds",
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def infer_type(name: str):
    if name == "area_size":
        return Numeric(18, 8)
    if name.endswith("_at") or name in {
        "created_at",
        "updated_at",
        "performed_at",
        "occurred_at",
        "measured_at",
    }:
        return DateTime(timezone=True)
    if name.endswith("_date") or name in {"valid_from", "valid_to"}:
        return Date()
    if name.startswith("is_"):
        return Boolean()
    if name in INTEGER_FIELDS or name.endswith("_count"):
        return Integer()
    if any(hint in name for hint in NUMERIC_HINTS) or name.endswith(
        ("_pct", "_rate", "_size")
    ):
        return Numeric(16, 3)
    if name.endswith("_json") or name == "boundary_geojson":
        return JSON()
    if name.endswith("_id"):
        return String(64)
    if any(hint in name for hint in TEXT_HINTS):
        return Text()
    if "hash" in name:
        return String(191)
    if name in {
        "password_hash",
        "canonical_uri",
        "storage_url",
        "rpc_endpoint",
        "endpoint",
        "secret_ref",
        "contact_value_encrypted",
    }:
        return String(512)
    if name.endswith("_code") or name in {
        "gtin",
        "certificate_no",
        "registration_code",
    }:
        return String(96)
    if name in {"email"}:
        return String(191)
    return String(255)


def parse_catalog() -> dict[str, list[tuple[str, str, str]]]:
    catalog: dict[str, list[tuple[str, str, str]]] = {}
    for raw_line in SCHEMA_SPEC.splitlines():
        table_name, raw_columns = raw_line.split("|", 1)
        columns = []
        for raw_column in raw_columns.split(","):
            name, key, reference = raw_column.split(":", 2)
            columns.append((name, key, reference))
        catalog[table_name] = columns
    return catalog


CATALOG = parse_catalog()


def build_schema_tables() -> dict[str, Table]:
    tables: dict[str, Table] = {}
    for table_name, specs in CATALOG.items():
        columns = []
        table_args = []
        for name, key, reference in specs:
            kwargs: dict[str, object] = {
                "primary_key": "PK" in key,
                "nullable": "PK" not in key and ("?" in key or name in OPTIONAL_FIELDS),
            }
            if "UQ" in key:
                kwargs["unique"] = True
            if "FK" in key and reference != "-":
                columns.append(
                    Column(
                        name,
                        infer_type(name),
                        ForeignKey(reference, ondelete="RESTRICT"),
                        index="PK" not in key,
                        **kwargs,
                    )
                )
            else:
                if name in {"status", "created_at", "updated_at"}:
                    kwargs["index"] = True
                columns.append(Column(name, infer_type(name), **kwargs))

        if table_name == "permission":
            table_args.append(
                UniqueConstraint(
                    "resource_code", "action_code", name="uq_permission_resource_action"
                )
            )
        if table_name == "qa_check_result":
            table_args.append(
                UniqueConstraint(
                    "review_id", "item_id", name="uq_qa_check_result_review_item"
                )
            )
        if table_name == "dossier_translation":
            table_args.append(
                UniqueConstraint(
                    "dossier_version_id",
                    "language_code",
                    name="uq_dossier_translation_version_lang",
                )
            )

        tables[table_name] = Table(
            table_name,
            Base.metadata,
            *columns,
            *table_args,
            mysql_engine="InnoDB",
            mysql_charset="utf8mb4",
            mysql_collate="utf8mb4_unicode_ci",
        )
    return tables


SCHEMA_TABLES = build_schema_tables()

# Image bytes live with their metadata in the same transaction/database.
from sqlalchemy.dialects.mysql import LONGBLOB
FILE_CONTENT_TABLE = Table(
    "file_asset_content", Base.metadata,
    Column("file_id", String(64), ForeignKey("file_asset.file_id", ondelete="CASCADE"), primary_key=True),
    Column("content", LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=False),
    mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci",
)
SCHEMA_TABLES["cultivation_activity_attachment"].append_column(
    Column("is_public", Boolean(), nullable=False, default=False, server_default=false())
)

# Technical concurrency columns required by NFR-010/NFR-012. They extend the
# logical workbook without changing any documented key or relationship.
SCHEMA_TABLES["harvest_lot"].append_column(
    Column("record_version", Integer(), nullable=False, default=1)
)
SCHEMA_TABLES["harvest_lot"].append_column(
    Column(
        "updated_at",
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        index=True,
    )
)

AUTH_SESSION_TABLE = Table(
    "auth_session",
    Base.metadata,
    Column("token", String(96), primary_key=True),
    Column(
        "user_id",
        String(64),
        ForeignKey("user_account.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("expires_at", DateTime(timezone=True), nullable=False, index=True),
    Column("created_at", DateTime(timezone=True), nullable=False, default=utcnow),
    mysql_engine="InnoDB",
    mysql_charset="utf8mb4",
    mysql_collate="utf8mb4_unicode_ci",
)

IDEMPOTENCY_REQUEST_TABLE = Table(
    "idempotency_request",
    Base.metadata,
    Column("request_id", String(64), primary_key=True),
    Column(
        "user_id",
        String(64),
        ForeignKey("user_account.user_id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("operation", String(80), nullable=False),
    Column("idempotency_key", String(96), nullable=False),
    Column("resource_id", String(64), nullable=False),
    Column("response_json", JSON(), nullable=False),
    Column("request_hash", String(64), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False, default=utcnow),
    UniqueConstraint(
        "user_id",
        "operation",
        "idempotency_key",
        name="uq_idempotency_user_operation_key",
    ),
    mysql_engine="InnoDB",
    mysql_charset="utf8mb4",
    mysql_collate="utf8mb4_unicode_ci",
)

SCHEMA_MIGRATION_TABLE = Table(
    "schema_migration",
    Base.metadata,
    Column("version", String(64), primary_key=True),
    Column("description", String(255), nullable=False),
    Column("applied_at", DateTime(timezone=True), nullable=False, default=utcnow),
    mysql_engine="InnoDB",
    mysql_charset="utf8mb4",
    mysql_collate="utf8mb4_unicode_ci",
)


def ensure_mysql_database(database_url: str) -> None:
    url = make_url(database_url)
    if not url.drivername.startswith("mysql"):
        return
    database = url.database
    if not database or not re.fullmatch(r"[A-Za-z0-9_]+", database):
        raise RuntimeError(
            "FARMCHAIN_DATABASE_URL phải chứa tên database MySQL hợp lệ."
        )
    server_url = URL.create(
        drivername=url.drivername,
        username=url.username,
        password=url.password,
        host=url.host,
        port=url.port,
        query=url.query,
    )
    bootstrap_engine = create_engine(server_url, pool_pre_ping=True)
    try:
        with bootstrap_engine.begin() as connection:
            connection.exec_driver_sql(
                f"CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        bootstrap_engine.dispose()


from .extensions import extend_schema

extend_schema(Base.metadata, SCHEMA_TABLES)

connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)
if settings.database_url.startswith("postgresql"):
    connect_args = {"prepare_threshold": None}
engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
    **(
        {"poolclass": NullPool}
        if settings.database_url.startswith("postgresql")
        else {}
    ),
)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def sqlite_pragmas(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")


SessionLocal = sessionmaker(
    bind=engine, autoflush=False, expire_on_commit=False, future=True
)


@event.listens_for(Session, "after_begin")
def postgres_request_context(session, transaction, connection):
    if connection.dialect.name == "postgresql":
        from sqlalchemy import text

        connection.execute(
            text("SELECT set_config('farmchain.session_digest', :digest, true)"),
            {"digest": session.info.get("session_digest", "")},
        )


def migrate_database(target_engine=None) -> None:
    target_engine = target_engine or engine
    Base.metadata.create_all(target_engine)
    from .qr_schema import migrate_optional_qr_product
    migrate_optional_qr_product(target_engine)
    # create_all never upgrades existing tables: apply additive columns explicitly.
    with target_engine.begin() as connection:
        if target_engine.dialect.name == "postgresql":
            connection.exec_driver_sql("SELECT pg_advisory_xact_lock(82930411)")
        for table in Base.metadata.sorted_tables:
            existing = {c["name"] for c in inspect(connection).get_columns(table.name)}
            for column in table.columns:
                if column.name not in existing:
                    ddl = str(
                        CreateColumn(column).compile(dialect=target_engine.dialect)
                    )
                    quoted = target_engine.dialect.identifier_preparer.quote(table.name)
                    connection.exec_driver_sql(f"ALTER TABLE {quoted} ADD COLUMN {ddl}")
            for index in table.indexes:
                index.create(connection, checkfirst=True)
            if target_engine.dialect.name in {"mysql", "postgresql"}:
                existing_fks = {
                    (tuple(fk["constrained_columns"]), fk["referred_table"])
                    for fk in inspect(connection).get_foreign_keys(table.name)
                }
                for constraint in table.foreign_key_constraints:
                    signature = (
                        tuple(c.name for c in constraint.columns),
                        constraint.referred_table.name,
                    )
                    if signature not in existing_fks:
                        connection.execute(AddConstraint(constraint))
        area_size = next(
            c
            for c in inspect(connection).get_columns("planting_area")
            if c["name"] == "area_size"
        )
        if getattr(area_size["type"], "scale", 8) < 8:
            if target_engine.dialect.name == "postgresql":
                connection.exec_driver_sql(
                    "ALTER TABLE planting_area ALTER COLUMN area_size TYPE NUMERIC(18,8)"
                )
            elif target_engine.dialect.name == "mysql":
                connection.exec_driver_sql(
                    "ALTER TABLE planting_area MODIFY COLUMN area_size NUMERIC(18,8) NOT NULL"
                )
        exists = connection.execute(
            select(SCHEMA_MIGRATION_TABLE.c.version).where(
                SCHEMA_MIGRATION_TABLE.c.version == "001_full_relational_schema"
            )
        ).first()
        if not exists:
            connection.execute(
                insert(SCHEMA_MIGRATION_TABLE).values(
                    version="001_full_relational_schema",
                    description="75-table FarmChain relational schema plus auth and idempotency support",
                    applied_at=utcnow(),
                )
            )
        if not connection.execute(
            select(SCHEMA_MIGRATION_TABLE.c.version).where(
                SCHEMA_MIGRATION_TABLE.c.version == "002_supply_chain_upgrade"
            )
        ).first():
            connection.execute(
                insert(SCHEMA_MIGRATION_TABLE).values(
                    version="002_supply_chain_upgrade",
                    description="Additive GIS, genealogy, inventory, recall, outbox, AI and request fingerprint",
                    applied_at=utcnow(),
                )
            )
        from .migrations import install_guards, backfill_scope
        from .province_data import install_bundled_provinces

        install_bundled_provinces(connection)

        if not connection.execute(
            select(SCHEMA_MIGRATION_TABLE.c.version).where(
                SCHEMA_MIGRATION_TABLE.c.version == "003_legacy_scope"
            )
        ).first():
            backfill_scope(connection)
            connection.execute(
                insert(SCHEMA_MIGRATION_TABLE).values(
                    version="003_legacy_scope",
                    description="Derive access scope from existing organization and handover links",
                    applied_at=utcnow(),
                )
            )
        if not connection.execute(select(SCHEMA_MIGRATION_TABLE.c.version).where(
                SCHEMA_MIGRATION_TABLE.c.version == "004_facility_integration")).first():
            connection.execute(insert(SCHEMA_MIGRATION_TABLE).values(
                version="004_facility_integration",
                description="Organization-scoped additional facility roles and input/finished QA stages; no historical business rows rewritten",
                applied_at=utcnow()))
        install_guards(connection)
        if not connection.execute(select(SCHEMA_MIGRATION_TABLE.c.version).where(SCHEMA_MIGRATION_TABLE.c.version=="005_batch_qr")).first():
            connection.execute(insert(SCHEMA_MIGRATION_TABLE).values(version="005_batch_qr",description="Optional GS1 product reference for real FarmChain batch URL QR; preserve all QR records",applied_at=utcnow()))
        if target_engine.dialect.name == "postgresql":
            from .rls import install_rls

            install_rls(connection)
        if not connection.execute(select(SCHEMA_MIGRATION_TABLE.c.version).where(SCHEMA_MIGRATION_TABLE.c.version=="006_evidence_storage")).first():
            connection.execute(insert(SCHEMA_MIGRATION_TABLE).values(version="006_evidence_storage",description="Transactional file bytes and explicit cultivation photo publication; existing attachments remain private",applied_at=utcnow()))


def get_db(request: Request) -> Iterator[Session]:
    db = SessionLocal()
    token = request.cookies.get(settings.session_cookie, "")
    db.info["session_digest"] = (
        hashlib.sha256(token.encode()).hexdigest() if token else ""
    )
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
