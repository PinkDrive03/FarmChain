"""Database-level guards; no UPDATE/DELETE of audit or anchored event inputs."""


def install_guards(connection):
    dialect = connection.dialect.name
    immutable = (
        "feedback_status_change",
        "control_case_change",
        "control_config_version",
        "service_observation",
        "audit_log",
        "supply_chain_event",
        "lot_status_history",
        "batch_edge",
        "product_recall",
        "recall_lot",
        "qa_review",
        "qa_check_result",
        "cultivation_log_version",
        "trace_dossier_version",
        "stock_dispatch",
        "registry_event",
        "lot_incident",
        "lot_receipt",
        "lot_transformation",
        "lot_transformation_detail",
        "qa_inspection_report",
        "organization_certificate",
    )
    if dialect == "sqlite":
        for table in immutable:
            for operation in ("UPDATE", "DELETE"):
                connection.exec_driver_sql(
                    f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{operation.lower()} BEFORE {operation} ON {table} BEGIN SELECT RAISE(ABORT, 'append-only record'); END"
                )
        for operation in ("INSERT", "UPDATE"):
            connection.exec_driver_sql(
                f"CREATE TRIGGER IF NOT EXISTS nonnegative_stock_{operation.lower()} BEFORE {operation} ON harvest_lot WHEN NEW.available_kg < 0 OR NEW.harvest_quantity <= 0 BEGIN SELECT RAISE(ABORT, 'invalid stock'); END"
            )
        connection.exec_driver_sql(
            "CREATE TRIGGER IF NOT EXISTS outbox_payload_immutable BEFORE UPDATE ON chain_outbox WHEN NEW.payload_hash <> OLD.payload_hash OR NEW.payload_json <> OLD.payload_json OR NEW.source_id <> OLD.source_id OR NEW.source_type <> OLD.source_type BEGIN SELECT RAISE(ABORT, 'immutable evidence'); END"
        )
    elif dialect == "postgresql":
        connection.exec_driver_sql(
            "CREATE OR REPLACE FUNCTION farmchain_append_only() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'append-only record' USING ERRCODE='23000'; END $$"
        )
        for table in immutable:
            connection.exec_driver_sql(
                f'DROP TRIGGER IF EXISTS farmchain_immutable ON "{table}"'
            )
            connection.exec_driver_sql(
                f'CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "{table}" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only()'
            )
        connection.exec_driver_sql(
            """DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='farmchain_stock_positive') THEN ALTER TABLE harvest_lot ADD CONSTRAINT farmchain_stock_positive CHECK ((available_kg IS NULL OR available_kg >= 0) AND harvest_quantity > 0) NOT VALID; END IF; END $$"""
        )
        connection.exec_driver_sql(
            """CREATE OR REPLACE FUNCTION farmchain_outbox_guard() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.payload_hash IS DISTINCT FROM OLD.payload_hash OR NEW.payload_json::text IS DISTINCT FROM OLD.payload_json::text OR NEW.source_id IS DISTINCT FROM OLD.source_id OR NEW.source_type IS DISTINCT FROM OLD.source_type THEN RAISE EXCEPTION 'immutable evidence'; END IF; RETURN NEW; END $$"""
        )
        connection.exec_driver_sql(
            "DROP TRIGGER IF EXISTS farmchain_immutable_payload ON chain_outbox"
        )
        connection.exec_driver_sql(
            "CREATE TRIGGER farmchain_immutable_payload BEFORE UPDATE ON chain_outbox FOR EACH ROW EXECUTE FUNCTION farmchain_outbox_guard()"
        )
    elif dialect == "mysql":
        existing = {
            r[0]
            for r in connection.exec_driver_sql(
                "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=DATABASE()"
            )
        }
        for table in immutable:
            for operation in ("UPDATE", "DELETE"):
                name = f"fc_immutable_{table}_{operation.lower()}"
                if name not in existing:
                    connection.exec_driver_sql(
                        f"CREATE TRIGGER `{name}` BEFORE {operation} ON `{table}` FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Append-only record'"
                    )
        for operation in ("INSERT", "UPDATE"):
            name = f"fc_stock_{operation.lower()}"
            if name not in existing:
                connection.exec_driver_sql(
                    f"CREATE TRIGGER `{name}` BEFORE {operation} ON harvest_lot FOR EACH ROW BEGIN IF NEW.available_kg < 0 OR NEW.harvest_quantity <= 0 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Invalid stock'; END IF; END"
                )
        if "fc_outbox_payload" not in existing:
            connection.exec_driver_sql(
                "CREATE TRIGGER fc_outbox_payload BEFORE UPDATE ON chain_outbox FOR EACH ROW BEGIN IF NEW.payload_hash <> OLD.payload_hash OR NEW.payload_json <> OLD.payload_json OR NEW.source_id <> OLD.source_id OR NEW.source_type <> OLD.source_type THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Immutable evidence'; END IF; END"
            )


def backfill_scope(connection):
    """Populate new technical scope fields from existing links; never change business statuses."""
    from sqlalchemy import select, update
    from .database import Base

    t = Base.metadata.tables
    lots = t["harvest_lot"]
    areas = t["planting_area"]
    handovers = t["lot_handover"]
    users = t["user_account"]
    roles = t["role"]
    versions = t["trace_dossier_version"]
    dossiers = t["trace_dossier"]
    reviews = t["qa_review"]
    qa_orgs = (
        connection.execute(
            select(users.c.organization_id)
            .join(roles, roles.c.role_id == users.c.role_id)
            .where(roles.c.role_code == "QA", users.c.status == "ACTIVE")
            .distinct()
        )
        .scalars()
        .all()
    )
    for lot in connection.execute(select(lots)).mappings().all():
        values = {}
        if not lot["custodian_org_id"]:
            accepted = connection.execute(
                select(handovers.c.to_org_id)
                .where(
                    handovers.c.lot_id == lot["lot_id"],
                    handovers.c.status == "ACCEPTED",
                )
                .order_by(handovers.c.handed_over_at.desc())
                .limit(1)
            ).scalar()
            values["custodian_org_id"] = (
                accepted
                or connection.execute(
                    select(areas.c.organization_id).where(
                        areas.c.area_id == lot["area_id"]
                    )
                ).scalar()
            )
        if not lot["qa_org_id"] and lot["status"] in {
            "QA_PENDING",
            "APPROVED",
            "REJECTED",
        }:
            assigned = connection.execute(
                select(users.c.organization_id)
                .join(reviews, reviews.c.reviewed_by_user_id == users.c.user_id)
                .join(
                    versions,
                    versions.c.dossier_version_id == reviews.c.dossier_version_id,
                )
                .join(dossiers, dossiers.c.dossier_id == versions.c.dossier_id)
                .where(dossiers.c.lot_id == lot["lot_id"])
                .order_by(reviews.c.reviewed_at.desc())
                .limit(1)
            ).scalar()
            if assigned or len(qa_orgs) == 1:
                values["qa_org_id"] = assigned or qa_orgs[0]
        if values:
            connection.execute(
                update(lots).where(lots.c.lot_id == lot["lot_id"]).values(**values)
            )
