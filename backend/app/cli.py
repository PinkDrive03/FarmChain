from __future__ import annotations

import argparse

from sqlalchemy import inspect, text
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .settings import settings

from .database import engine, migrate_database
from .seed import seed_database


PRESERVED_TABLES = {
    "schema_migration",
    "organization",
    "role",
    "permission",
    "role_permission",
    "user_account",
    "crop_type",
    "unit_of_measure",
}


def clear_business_data(confirm_database: str | None) -> None:
    database_name = engine.url.database
    if database_name != "farmchain" or confirm_database != database_name:
        raise SystemExit(
            "Từ chối xóa: cần --confirm-database farmchain và URL phải trỏ đúng database farmchain."
        )
    targets = sorted(set(inspect(engine).get_table_names()) - PRESERVED_TABLES)
    with engine.begin() as connection:
        connection.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        try:
            for table_name in targets:
                connection.execute(text(f"TRUNCATE TABLE `{table_name}`"))
        finally:
            connection.execute(text("SET FOREIGN_KEY_CHECKS=1"))
    print(
        f"Cleared business data from {len(targets)} tables; kept schema, demo accounts and RBAC."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="FarmChain database utilities")
    parser.add_argument(
        "command",
        choices=[
            "migrate",
            "seed",
            "setup",
            "bootstrap",
            "backup",
            "restore",
            "worker",
            "deploy-contract",
            "clear-business",
            "enable-facility-demo",
        ],
    )
    parser.add_argument("--confirm-database")
    parser.add_argument("--file")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    operation_engine = (
        create_engine(settings.migration_database_url, pool_pre_ping=True)
        if settings.migration_database_url
        else engine
    )
    operation_sessions = sessionmaker(operation_engine, expire_on_commit=False)
    if args.command in {"migrate", "setup"}:
        migrate_database(operation_engine)
        print("Đã áp dụng migration FarmChain.")
    if args.command in {"seed", "setup"}:
        with operation_sessions() as db:
            seed_database(db)
        print("Đã seed dữ liệu demo theo cơ chế idempotent.")
    if args.command == "bootstrap":
        from .operations import bootstrap

        with operation_sessions() as db:
            bootstrap(db)
        print(
            "Created initial administrator and base catalogs. No business demo data was inserted."
        )
    if args.command == "enable-facility-demo":
        from .facility import enable_demo_facility
        with operation_sessions() as db:
            enable_demo_facility(db)
            db.commit()
        print("Enabled organization-scoped packing and QA rights for the existing demo facility only.")
    if args.command in {"backup", "restore"}:
        from .operations import backup, restore

        if not args.file:
            raise SystemExit("--file is required")
        (
            backup(operation_engine, args.file)
            if args.command == "backup"
            else restore(operation_engine, args.file)
        )
        print(
            "Backup completed."
            if args.command == "backup"
            else "Restored into empty destination."
        )
    if args.command == "worker":
        from .blockchain import process_outbox

        with operation_sessions() as db:
            results = process_outbox(db, limit=args.limit)
        print(f"Processed {len(results)} blockchain events.")
    if args.command == "deploy-contract":
        from .deploy_contract import deploy

        deploy()
    if args.command == "clear-business":
        raise SystemExit(
            "Destructive clear-business is disabled. Use backup and a separate empty database."
        )


if __name__ == "__main__":
    main()
