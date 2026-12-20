"""Additive schema only. Existing business rows are never cleared or reseeded."""

from sqlalchemy import (
    Table,
    Column,
    String,
    Integer,
    Numeric,
    JSON,
    DateTime,
    Date,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    Index,
)


def extend_schema(metadata, tables):
    # A FarmChain batch URL is scannable without claiming a registered GS1 GTIN.
    tables['qr_code'].c.product_id.nullable=True
    def add(table, *columns):
        for column in columns:
            tables[table].append_column(column)

    Table("user_role_assignment", metadata,
        Column("user_id", String(64), ForeignKey("user_account.user_id"), primary_key=True),
        Column("role_id", String(64), ForeignKey("role.role_id"), primary_key=True),
        Column("organization_id", String(64), ForeignKey("organization.organization_id"), primary_key=True),
        Column("status", String(24), nullable=False, server_default="ACTIVE"),
        Column("granted_by", String(64), ForeignKey("user_account.user_id"), nullable=True),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("updated_at", DateTime(timezone=True), nullable=False))

    add("consumer_feedback",
        Column("tracking_digest", String(64), nullable=True, unique=True),
        Column("submitted_by", String(64), ForeignKey("user_account.user_id"), nullable=True),
        Column("assigned_org_id", String(64), ForeignKey("organization.organization_id"), nullable=True),
        Column("public_response", String(2000), nullable=True),
        Column("record_version", Integer, nullable=False, server_default="1"),
        Column("updated_at", DateTime(timezone=True), nullable=True))
    Table("feedback_status_change", metadata,
        Column("change_id", String(64), primary_key=True),
        Column("feedback_id", String(64), ForeignKey("consumer_feedback.feedback_id"), nullable=False),
        Column("actor_id", String(64), ForeignKey("user_account.user_id"), nullable=False),
        Column("status", String(32), nullable=False),
        Column("public_response", String(2000), nullable=False),
        Column("reason", String(2000), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False))

    for name in ("crop_type", "unit_of_measure"):
        add(name, Column("status", String(24), nullable=False, server_default="ACTIVE"))
    Table(
        "control_case", metadata,
        Column("case_id", String(64), primary_key=True),
        Column("lot_id", String(64), ForeignKey("harvest_lot.lot_id"), nullable=False),
        Column("owner_org_id", String(64), ForeignKey("organization.organization_id"), nullable=False),
        Column("assignee_id", String(64), ForeignKey("user_account.user_id"), nullable=True),
        Column("title", String(255), nullable=False),
        Column("severity", String(24), nullable=False),
        Column("impact", String(2000), nullable=False),
        Column("status", String(24), nullable=False),
        Column("due_at", DateTime(timezone=True), nullable=False),
        Column("record_version", Integer, nullable=False, server_default="1"),
        Column("created_by", String(64), ForeignKey("user_account.user_id"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("updated_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "control_case_change", metadata,
        Column("change_id", String(64), primary_key=True),
        Column("case_id", String(64), ForeignKey("control_case.case_id"), nullable=False),
        Column("actor_id", String(64), ForeignKey("user_account.user_id"), nullable=False),
        Column("snapshot_json", JSON, nullable=False),
        Column("reason", String(2000), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "control_config_version", metadata,
        Column("config_key", String(80), primary_key=True),
        Column("version", Integer, primary_key=True),
        Column("payload_json", JSON, nullable=False),
        Column("reason", String(2000), nullable=False),
        Column("actor_id", String(64), ForeignKey("user_account.user_id"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "packaging_specification", metadata,
        Column("spec_id", String(64), primary_key=True),
        Column("name", String(255), nullable=False),
        Column("net_kg", Numeric(16, 3), nullable=False),
        Column("status", String(24), nullable=False, server_default="ACTIVE"),
        Column("created_by", String(64), ForeignKey("user_account.user_id"), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        CheckConstraint("net_kg > 0", name="spec_net_positive"),
    )
    add("ai_alert", Column("assigned_to", String(64), ForeignKey("user_account.user_id"), nullable=True))
    add("harvest_lot", Column("packaging_spec_id", String(64), ForeignKey("packaging_specification.spec_id"), nullable=True))
    Table("service_observation", metadata,
        Column("observation_id", String(64), primary_key=True),
        Column("service", String(24), nullable=False),
        Column("status", String(40), nullable=False),
        Column("detail", String(1000), nullable=False),
        Column("checked_at", DateTime(timezone=True), nullable=False),
        Column("actor_id", String(64), ForeignKey("user_account.user_id"), nullable=True))

    add(
        "qa_checklist",
        Column(
            "organization_id",
            String(64),
            ForeignKey("organization.organization_id"),
            nullable=True,
        ),
        Column("standard_name", String(255), nullable=True),
        Column("standard_source", String(1000), nullable=True),
    )
    add("qa_checklist_item", Column("test_definition_json", JSON, nullable=True))
    add("qa_check_result", Column("measurement_json", JSON, nullable=True))
    add("ai_alert", Column("reviewed_at", DateTime(timezone=True), nullable=True))
    add(
        "organization_certificate",
        Column("lot_id", String(64), ForeignKey("harvest_lot.lot_id"), nullable=True),
        Column("scope_text", String(2000), nullable=True),
        Column("issued_on", Date, nullable=True),
        Column(
            "certificate_kind", String(32), nullable=False, server_default="EXTERNAL"
        ),
    )
    Table(
        "qa_inspection",
        metadata,
        Column("stage", String(24), nullable=False, server_default="FINISHED"),
        Column("inspection_id", String(64), primary_key=True),
        Column(
            "lot_id",
            String(64),
            ForeignKey("harvest_lot.lot_id"),
            nullable=False,
            index=True,
        ),
        Column(
            "dossier_version_id",
            String(64),
            ForeignKey("trace_dossier_version.dossier_version_id"),
            nullable=False,
            unique=True,
        ),
        Column(
            "qa_org_id",
            String(64),
            ForeignKey("organization.organization_id"),
            nullable=False,
            index=True,
        ),
        Column(
            "assigned_to", String(64), ForeignKey("user_account.user_id"), nullable=True
        ),
        Column(
            "checklist_id",
            String(64),
            ForeignKey("qa_checklist.checklist_id"),
            nullable=True,
        ),
        Column(
            "hold_recall_id",
            String(64),
            ForeignKey("product_recall.recall_id"),
            nullable=True,
        ),
        Column("priority", String(16), nullable=False, server_default="NORMAL"),
        Column("status", String(32), nullable=False, server_default="QUEUED"),
        Column("draft_json", JSON, nullable=True),
        Column("record_version", Integer, nullable=False, server_default="1"),
        Column("submitted_at", DateTime(timezone=True), nullable=False),
        Column("accepted_at", DateTime(timezone=True), nullable=True),
        Column("updated_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "qa_inspection_report",
        metadata,
        Column("stage", String(24), nullable=False, server_default="FINISHED"),
        Column("report_id", String(64), primary_key=True),
        Column(
            "lot_id",
            String(64),
            ForeignKey("harvest_lot.lot_id"),
            nullable=False,
            index=True,
        ),
        Column(
            "inspection_id",
            String(64),
            ForeignKey("qa_inspection.inspection_id"),
            nullable=True,
        ),
        Column(
            "qa_org_id",
            String(64),
            ForeignKey("organization.organization_id"),
            nullable=False,
        ),
        Column(
            "review_id", String(64), ForeignKey("qa_review.review_id"), nullable=True
        ),
        Column(
            "corrects_report_id",
            String(64),
            ForeignKey("qa_inspection_report.report_id"),
            nullable=True,
        ),
        Column("decision", String(32), nullable=False),
        Column("reason", String(2000), nullable=False),
        Column("snapshot_json", JSON, nullable=False),
        Column(
            "issued_by", String(64), ForeignKey("user_account.user_id"), nullable=False
        ),
        Column("issued_at", DateTime(timezone=True), nullable=False),
    )

    add(
        "planting_area",
        Column("province_code", String(2), nullable=True, index=True),
        Column("commune", String(255), nullable=True),
        Column("record_version", Integer, nullable=False, server_default="1"),
    )
    add(
        "harvest_lot",
        Column("storage_location", String(255), nullable=True),
        Column("quality_grade", String(100), nullable=True),
        Column("packaging_json", JSON, nullable=True),
        Column("initial_quality", String(255), nullable=True),
        Column("harvest_notes", String(2000), nullable=True),
        Column(
            "custodian_org_id",
            String(64),
            ForeignKey("organization.organization_id"),
            nullable=True,
            index=True,
        ),
        Column(
            "qa_org_id",
            String(64),
            ForeignKey("organization.organization_id"),
            nullable=True,
            index=True,
        ),
        Column("available_kg", Numeric(16, 3), nullable=True),
        Column("kind", String(16), nullable=False, server_default="HARVEST"),
    )
    add(
        "crop_season",
        Column("variety", String(255), nullable=True),
        Column("actual_area_ha", Numeric(16, 6), nullable=True),
        Column("expected_harvest_date", Date, nullable=True),
        Column("expected_yield_kg", Numeric(16, 3), nullable=True),
        Column("record_version", Integer, nullable=False, server_default="1"),
    )
    add("cultivation_activity", Column("activity_data_json", JSON, nullable=True))
    add(
        "lot_handover",
        Column("returned_kg", Numeric(16, 3), nullable=False, server_default="0"),
        Column("response_note", String(2000), nullable=True),
        Column(
            "source_lot_id",
            String(64),
            ForeignKey("harvest_lot.lot_id"),
            nullable=True,
            index=True,
        ),
        Column("quantity_kg", Numeric(16, 3), nullable=True),
    )
    add(
        "lot_receipt",
        Column("expected_quantity", Numeric(16, 3), nullable=True),
        Column("loss_quantity", Numeric(16, 3), nullable=True),
        Column("returned_quantity", Numeric(16, 3), nullable=True),
        Column("difference_disposition", String(32), nullable=True),
    )
    add(
        "lot_transformation",
        Column("loss_kg", Numeric(16, 3), nullable=False, server_default="0"),
        Column("byproduct_kg", Numeric(16, 3), nullable=False, server_default="0"),
        Column("byproduct_note", String(1000), nullable=True),
    )
    add(
        "lot_incident",
        Column("delta_kg", Numeric(16, 3), nullable=True),
        Column("stock_before_kg", Numeric(16, 3), nullable=True),
        Column("stock_after_kg", Numeric(16, 3), nullable=True),
    )
    Table(
        "farming_task",
        metadata,
        Column("task_id", String(64), primary_key=True),
        Column(
            "season_id",
            String(64),
            ForeignKey("crop_season.season_id"),
            nullable=False,
            index=True,
        ),
        Column(
            "created_by_user_id",
            String(64),
            ForeignKey("user_account.user_id"),
            nullable=False,
        ),
        Column("activity_type", String(40), nullable=False),
        Column("title", String(255), nullable=False),
        Column("planned_at", DateTime(timezone=True), nullable=False, index=True),
        Column("status", String(24), nullable=False),
        Column("notes", String(2000), nullable=True),
        Column(
            "completed_log_id",
            String(64),
            ForeignKey("cultivation_log.log_id"),
            nullable=True,
        ),
        Column("record_version", Integer, nullable=False, server_default="1"),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("updated_at", DateTime(timezone=True), nullable=False),
        CheckConstraint(
            "status IN ('PLANNED','DONE','CANCELLED')", name="farming_task_status"
        ),
    )
    add(
        "notification",
        Column("entity_id", String(64), nullable=True),
        Column("deep_link", String(512), nullable=True),
    )
    add("supply_chain_event", Column("facts_json", JSON, nullable=True))
    add(
        "file_asset",
        Column(
            "organization_id",
            String(64),
            ForeignKey("organization.organization_id"),
            nullable=True,
            index=True,
        ),
    )
    Index("uq_qr_code_lot", tables["qr_code"].c.lot_id, unique=True)
    add(
        "ai_alert",
        Column("risk_score", Integer, nullable=True),
        Column("evidence_json", JSON, nullable=True),
        Column("method_version", String(80), nullable=True),
        Column(
            "reviewed_by", String(64), ForeignKey("user_account.user_id"), nullable=True
        ),
        Column("review_note", String(2000), nullable=True),
    )

    Table(
        "province_boundary",
        metadata,
        Column("code", String(2), primary_key=True),
        Column("name", String(100), nullable=False),
        Column("geometry_json", JSON, nullable=True),
        Column("source_url", String(1000), nullable=True),
        Column("license", String(255), nullable=True),
        Column("imported_at", DateTime(timezone=True), nullable=True),
    )
    Table(
        "batch_edge",
        metadata,
        Column("edge_id", String(64), primary_key=True),
        Column(
            "transformation_id",
            String(64),
            ForeignKey("lot_transformation.transformation_id"),
            nullable=False,
            index=True,
        ),
        Column(
            "parent_id",
            String(64),
            ForeignKey("harvest_lot.lot_id"),
            nullable=False,
            index=True,
        ),
        Column(
            "child_id",
            String(64),
            ForeignKey("harvest_lot.lot_id"),
            nullable=False,
            index=True,
        ),
        Column("quantity_kg", Numeric(16, 3), nullable=False),
        UniqueConstraint("parent_id", "child_id"),
        CheckConstraint("quantity_kg > 0", name="edge_positive"),
        CheckConstraint("parent_id <> child_id", name="edge_no_self"),
    )
    Table(
        "product_recall",
        metadata,
        Column("recall_id", String(64), primary_key=True),
        Column(
            "root_lot_id", String(64), ForeignKey("harvest_lot.lot_id"), nullable=False
        ),
        Column(
            "actor_id", String(64), ForeignKey("user_account.user_id"), nullable=False
        ),
        Column("reason", String(2000), nullable=False),
        Column("action", String(24), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "recall_lot",
        metadata,
        Column(
            "recall_id",
            String(64),
            ForeignKey("product_recall.recall_id"),
            primary_key=True,
        ),
        Column(
            "lot_id", String(64), ForeignKey("harvest_lot.lot_id"), primary_key=True
        ),
        Column("previous_status", String(40), nullable=False),
    )
    Table(
        "stock_dispatch",
        metadata,
        Column("dispatched_at", DateTime(timezone=True), nullable=True),
        Column("note", String(2000), nullable=True),
        Column("unit_count", Integer, nullable=True),
        Column("dispatch_id", String(64), primary_key=True),
        Column(
            "lot_id",
            String(64),
            ForeignKey("harvest_lot.lot_id"),
            nullable=False,
            index=True,
        ),
        Column(
            "actor_id", String(64), ForeignKey("user_account.user_id"), nullable=False
        ),
        Column(
            "recipient_org_id",
            String(64),
            ForeignKey("organization.organization_id"),
            nullable=False,
        ),
        Column("quantity_kg", Numeric(16, 3), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        CheckConstraint("quantity_kg > 0", name="dispatch_positive"),
    )
    Table(
        "chain_outbox",
        metadata,
        Column("event_id", String(64), primary_key=True),
        Column("entity_id", String(64), nullable=False, index=True),
        Column("source_type", String(64), nullable=False),
        Column("source_id", String(64), nullable=False),
        Column("event_type", String(80), nullable=False),
        Column("payload_json", JSON, nullable=False),
        Column("payload_hash", String(64), nullable=False),
        Column("status", String(32), nullable=False, index=True),
        Column("attempts", Integer, nullable=False),
        Column("chain_id", Integer, nullable=True),
        Column("contract_address", String(42), nullable=True),
        Column("signer", String(42), nullable=True),
        Column("nonce", Integer, nullable=True),
        Column("raw_transaction", String(8000), nullable=True),
        Column("tx_hash", String(66), nullable=True),
        Column("block_number", Integer, nullable=True),
        Column("block_hash", String(66), nullable=True),
        Column("last_error", String(255), nullable=True),
        Column("next_attempt_at", DateTime(timezone=True), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
        Column("confirmed_at", DateTime(timezone=True), nullable=True),
        UniqueConstraint("source_type", "source_id", "event_type"),
        UniqueConstraint("chain_id", "signer", "nonce"),
    )
    Table(
        "registry_event",
        metadata,
        Column("event_id", String(64), primary_key=True),
        Column("entity_id", String(64), nullable=False, index=True),
        Column(
            "area_id", String(64), ForeignKey("planting_area.area_id"), nullable=False
        ),
        Column("event_type", String(80), nullable=False),
        Column(
            "actor_id", String(64), ForeignKey("user_account.user_id"), nullable=False
        ),
        Column("payload_json", JSON, nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "api_rate_bucket",
        metadata,
        Column("bucket_key", String(64), primary_key=True),
        Column("window", Integer, primary_key=True),
        Column("count", Integer, nullable=False),
        Column("expires_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "ai_response_cache",
        metadata,
        Column("cache_key", String(64), primary_key=True),
        Column("response_json", JSON, nullable=False),
        Column("expires_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "ai_usage",
        metadata,
        Column("usage_id", String(64), primary_key=True),
        Column("actor_id", String(64), nullable=False, index=True),
        Column("tokens", Integer, nullable=False),
        Column("provider", String(24), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, index=True),
    )
