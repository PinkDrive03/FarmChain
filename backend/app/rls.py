"""Server-only SQL role with DB-enforced row isolation. Browser roles get no table grants.

The SECURITY DEFINER functions are owned by the trusted migration role, never by
farmchain_api. They use a fixed search_path and derive identity from a hashed session.
"""

from .database import Base
import re


def facility_role_sql(expression):
    role = "farmchain_private.role_code()"
    for code in ("PACKER","QA"):
        expression=expression.replace(f"{role}='{code}'",f"farmchain_private.has_role('{code}')")
    def expand(match):
        codes=re.findall(r"'([A-Z]+)'",match.group(1))
        # Both facility primary roles already pass these broad staff predicates.
        if {"PACKER","QA"}.issubset(codes):return match.group(0)
        return "("+" OR ".join(f"farmchain_private.has_role('{code}')" if code in {"PACKER","QA"} else f"{role}='{code}'" for code in codes)+")"
    return re.sub(r"farmchain_private\.role_code\(\) IN \(([^)]+)\)",expand,expression)


def install_rls(connection):
    connection.exec_driver_sql(facility_role_sql("""
    DO $$ BEGIN
      IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='farmchain_api') THEN
        CREATE ROLE farmchain_api NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
      END IF;
    END $$;
    CREATE SCHEMA IF NOT EXISTS farmchain_private;
    REVOKE ALL ON SCHEMA farmchain_private FROM PUBLIC;
    GRANT USAGE ON SCHEMA public, farmchain_private TO farmchain_api;
    REVOKE CREATE ON SCHEMA public FROM farmchain_api;
    CREATE OR REPLACE FUNCTION farmchain_private.uid() RETURNS text
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=public,pg_temp AS $$
      SELECT u.user_id FROM auth_session s JOIN user_account u ON u.user_id=s.user_id
      JOIN role r ON r.role_id=u.role_id JOIN organization o ON o.organization_id=u.organization_id
      WHERE s.token=nullif(current_setting('farmchain.session_digest',true),'')
        AND s.expires_at>now() AND u.status='ACTIVE' AND u.locked_at IS NULL
        AND (u.expires_at IS NULL OR u.expires_at>now()) AND r.status='ACTIVE' AND o.status='ACTIVE'
    $$;
    CREATE OR REPLACE FUNCTION farmchain_private.role_code() RETURNS text
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=public,pg_temp AS $$
      SELECT r.role_code FROM user_account u JOIN role r ON r.role_id=u.role_id
      WHERE u.user_id=farmchain_private.uid()
    $$;
    CREATE OR REPLACE FUNCTION farmchain_private.org_id() RETURNS text
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=public,pg_temp AS $$
      SELECT organization_id FROM user_account WHERE user_id=farmchain_private.uid()
    $$;
    CREATE OR REPLACE FUNCTION farmchain_private.has_role(code text) RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=public,pg_temp AS $$
      SELECT farmchain_private.role_code()=$1 OR (
        farmchain_private.role_code() IN ('PACKER','QA') AND $1 IN ('PACKER','QA') AND EXISTS(
          SELECT 1 FROM user_role_assignment g JOIN role r ON r.role_id=g.role_id
          WHERE g.user_id=farmchain_private.uid() AND g.organization_id=farmchain_private.org_id()
            AND g.status='ACTIVE' AND r.status='ACTIVE' AND r.role_code=$1))
    $$;
    CREATE OR REPLACE FUNCTION farmchain_private.public_lot(id text) RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=public,pg_temp AS $$
      WITH RECURSIVE visible(id) AS (
        SELECT l.lot_id FROM harvest_lot l JOIN qr_code q ON q.lot_id=l.lot_id
        WHERE l.status IN ('APPROVED','RECALLED','QUARANTINED') AND q.status LIKE 'ACTIVE%'
        UNION SELECT e.parent_id FROM batch_edge e JOIN visible v ON e.child_id=v.id
      ) SELECT EXISTS(SELECT 1 FROM visible WHERE visible.id=$1)
    $$;
    CREATE OR REPLACE FUNCTION farmchain_private.can_lot(id text) RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=public,pg_temp AS $$
      WITH RECURSIVE edges(parent_id,child_id) AS (
        SELECT parent_id,child_id FROM batch_edge
        UNION SELECT source_lot_id,lot_id FROM lot_handover WHERE source_lot_id IS NOT NULL
      ), direct(id) AS (
        SELECT l.lot_id FROM harvest_lot l JOIN planting_area a ON a.area_id=l.area_id WHERE
          farmchain_private.role_code()='ADMIN'
          OR (farmchain_private.role_code()='FARMER' AND a.organization_id=farmchain_private.org_id())
          OR (farmchain_private.role_code()='PACKER' AND (l.custodian_org_id=farmchain_private.org_id()
            OR EXISTS(SELECT 1 FROM lot_handover h WHERE h.lot_id=l.lot_id AND h.to_org_id=farmchain_private.org_id())))
          OR (farmchain_private.role_code()='QA' AND l.qa_org_id=farmchain_private.org_id())
      ), visible(id) AS (
        SELECT id FROM direct
        UNION SELECT e.parent_id FROM edges e JOIN visible v ON e.child_id=v.id
          WHERE farmchain_private.role_code() IN ('PACKER','QA','ADMIN')
      ), related(id) AS (
        SELECT id FROM visible
        UNION SELECT e.child_id FROM edges e JOIN related v ON e.parent_id=v.id
          WHERE farmchain_private.role_code()='QA'
      ) SELECT EXISTS(SELECT 1 FROM related WHERE related.id=$1)
    $$;
    CREATE OR REPLACE FUNCTION farmchain_private.can_area(id text) RETURNS boolean
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=public,pg_temp AS $$
      SELECT EXISTS(SELECT 1 FROM planting_area a WHERE a.area_id=$1 AND
        (farmchain_private.role_code()='ADMIN' OR (farmchain_private.role_code()='FARMER' AND a.organization_id=farmchain_private.org_id())))
        OR EXISTS(SELECT 1 FROM harvest_lot l WHERE l.area_id=$1 AND farmchain_private.can_lot(l.lot_id))
    $$;
    REVOKE ALL ON ALL FUNCTIONS IN SCHEMA farmchain_private FROM PUBLIC;
    GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA farmchain_private TO farmchain_api;
    """))
    role = "farmchain_private.role_code()"
    uid = "farmchain_private.uid()"
    org = "farmchain_private.org_id()"
    admin = f"{role}='ADMIN'"
    staff = f"{role} IN ('FARMER','PACKER','QA','ADMIN')"
    catalogs = {
        "role",
        "permission",
        "role_permission",
        "crop_type",
        "unit_of_measure",
        "province_boundary",
        "public_field_rule",
        "gs1_product",
        "gs1_config",
        "qa_checklist",
        "qa_checklist_item",
        "organization_certificate",
        "packaging_specification",
    }
    # All policies apply only to a private SQL role; no JWT/browser role can use them.
    for table in Base.metadata.sorted_tables:
        name = table.name
        qname = f'"{name}"'
        connection.exec_driver_sql(f"ALTER TABLE {qname} ENABLE ROW LEVEL SECURITY")
        connection.exec_driver_sql(f"ALTER TABLE {qname} FORCE ROW LEVEL SECURITY")
        connection.exec_driver_sql(f"REVOKE ALL ON {qname} FROM PUBLIC")
        for browser_role in ("anon", "authenticated"):
            connection.exec_driver_sql(
                f"DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='{browser_role}') THEN REVOKE ALL ON {qname} FROM {browser_role}; END IF; END $$"
            )
        read, insert, update, delete = admin, admin, admin, "false"
        if name in {"control_config_version", "control_case_change", "service_observation"}:
            update = "false"
        if name == "control_config_version":
            read = staff
        if name == "service_observation":
            insert = "true"
        if name == "user_role_assignment":
            read=f"{admin} OR user_id={uid}"
            insert=update=admin
        elif name in catalogs:
            read, insert, update = "true", admin, admin
            if name == "crop_type":
                insert = f"{role} IN ('FARMER','ADMIN')"
            if name == "organization_certificate":
                insert = f"{role} IN ('QA','ADMIN')"
                update = "false"
                read = f"{admin} OR is_public OR EXISTS(SELECT 1 FROM user_account u WHERE u.user_id=organization_certificate.uploaded_by_user_id AND u.organization_id={org}) OR (lot_id IS NOT NULL AND farmchain_private.can_lot(lot_id))"
            if name == "qa_checklist":
                read = f"organization_id IS NULL OR organization_id={org} OR {admin}"
                insert = update = f"{admin} OR ({role}='QA' AND organization_id={org})"
            if name == "qa_checklist_item":
                read = "EXISTS(SELECT 1 FROM qa_checklist c WHERE c.checklist_id=qa_checklist_item.checklist_id)"
                insert = f"{admin} OR ({role}='QA' AND EXISTS(SELECT 1 FROM qa_checklist c WHERE c.checklist_id=qa_checklist_item.checklist_id AND c.organization_id={org}))"
                update = "false"
        elif name in {"organization", "user_account"}:
            # Login and attribution need server-side lookup, never directly exposed by public API.
            read, insert, update = "true", admin, admin
            if name == "organization":
                update = f"{admin} OR (organization_id={org} AND {role} IN ('FARMER','PACKER'))"
        elif name == "auth_session":
            read = "token=nullif(current_setting('farmchain.session_digest',true),'')"
            insert, update, delete = (
                "true",
                "false",
                f"user_id={uid} OR {admin} OR {read}",
            )
        elif name == "harvest_lot":
            read = "farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id)"
            farmer_owner = f"EXISTS(SELECT 1 FROM planting_area a WHERE a.area_id=harvest_lot.area_id AND a.organization_id={org})"
            insert = f"({role}='FARMER' AND {farmer_owner}) OR ({role}='PACKER' AND custodian_org_id={org})"
            update = f"{admin} OR ({role}='FARMER' AND {farmer_owner}) OR ({role}='PACKER' AND (custodian_org_id={org} OR EXISTS(SELECT 1 FROM lot_handover h WHERE h.lot_id=harvest_lot.lot_id AND h.to_org_id={org}))) OR ({role}='QA' AND qa_org_id={org})"
        elif name == "planting_area":
            read = "farmchain_private.can_area(area_id) OR EXISTS(SELECT 1 FROM harvest_lot l WHERE l.area_id=planting_area.area_id AND farmchain_private.public_lot(l.lot_id))"
            insert = update = f"{admin} OR ({role}='FARMER' AND organization_id={org})"
        elif name in {"crop_season", "cultivation_log"}:
            read = (
                "farmchain_private.can_area(area_id) OR EXISTS(SELECT 1 FROM harvest_lot l WHERE l.area_id="
                + qname
                + ".area_id AND farmchain_private.public_lot(l.lot_id))"
            )
            insert = update = f"{role}='FARMER' AND farmchain_private.can_area(area_id)"
        elif name == "qa_inspection":
            read = f"{admin} OR (qa_org_id={org} AND {role}='QA') OR ({role}='PACKER' AND farmchain_private.can_lot(lot_id))"
            insert = f"{admin} OR ({role} IN ('PACKER','QA') AND farmchain_private.can_lot(lot_id))"
            update = f"{admin} OR (qa_org_id={org} AND {role}='QA')"
        elif name == "qa_inspection_report":
            read = f"{admin} OR qa_org_id={org} OR farmchain_private.can_lot(lot_id)"
            insert = f"{admin} OR ({role}='QA' AND qa_org_id={org} AND farmchain_private.can_lot(lot_id))"
            update = "false"
        elif "lot_id" in table.c:
            read = "farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id)"
            insert = update = "farmchain_private.can_lot(lot_id)"
        elif name == "notification":
            read = update = f"recipient_user_id={uid}"
            insert = f"{staff} OR (notification_type='CONSUMER_FEEDBACK' AND feedback_id=nullif(current_setting('farmchain.feedback_new_id',true),''))"
        elif name == "idempotency_request":
            read = insert = f"user_id={uid}"
        elif name == "audit_log":
            read, insert, update = (
                f"{admin} OR ({role} IN ('FARMER','PACKER','QA') AND EXISTS(SELECT 1 FROM user_account u WHERE u.user_id=audit_log.actor_user_id AND u.organization_id={org}))",
                "true",
                "false",
            )
        elif name == "lot_receipt":
            read = "EXISTS(SELECT 1 FROM lot_handover h WHERE h.handover_id=lot_receipt.handover_id AND (farmchain_private.can_lot(h.lot_id) OR farmchain_private.public_lot(h.lot_id)))"
            insert = f"{role}='PACKER'"
            update = "false"
        elif name == "cultivation_activity":
            read = "EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id=cultivation_activity.log_id)"
            insert = update = (
                f"{role}='FARMER' AND EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id=cultivation_activity.log_id AND farmchain_private.can_area(l.area_id))"
            )
        elif name == "farming_task":
            read = insert = update = (
                f"{role}='FARMER' AND EXISTS(SELECT 1 FROM crop_season s JOIN planting_area a ON a.area_id=s.area_id WHERE s.season_id=farming_task.season_id AND a.organization_id={org})"
            )
        elif name == "cultivation_activity_attachment":
            read = "EXISTS(SELECT 1 FROM cultivation_activity a WHERE a.activity_id=cultivation_activity_attachment.activity_id)"
            insert = f"{role}='FARMER' AND EXISTS(SELECT 1 FROM cultivation_activity a WHERE a.activity_id=cultivation_activity_attachment.activity_id)"
            update = "false"
        elif name in {"cultivation_log_version", "log_correction_request"}:
            read = (
                "EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id="
                + qname
                + ".log_id)"
            )
            insert = (
                f"{role}='FARMER' AND EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id="
                + qname
                + ".log_id AND farmchain_private.can_area(l.area_id))"
            )
            update = (
                f"{role} IN ('QA','ADMIN')"
                if name == "log_correction_request"
                else "false"
            )
        elif name == "supplement_response":
            read = "EXISTS(SELECT 1 FROM supplement_request r WHERE r.request_id=supplement_response.request_id)"
            insert = f"{staff} AND EXISTS(SELECT 1 FROM supplement_request r WHERE r.request_id=supplement_response.request_id AND r.target_org_id={org})"
            update = "false"
        elif name == "trace_dossier_version":
            read = "EXISTS(SELECT 1 FROM trace_dossier d WHERE d.dossier_id=trace_dossier_version.dossier_id)"
            insert = f"{role} IN ('PACKER','QA') AND EXISTS(SELECT 1 FROM trace_dossier d WHERE d.dossier_id=trace_dossier_version.dossier_id AND farmchain_private.can_lot(d.lot_id))"
            update = "false"
        elif name in {
            "qa_review",
            "qa_check_result",
            "blockchain_evidence",
            "contract_deployment",
            "smart_contract",
            "smart_contract_version",
        }:
            read = "true"
            insert = f"{role} IN ('QA','ADMIN','PACKER')"
            update = "false"
        elif name == "chain_outbox":
            read = "farmchain_private.can_lot(entity_id) OR farmchain_private.public_lot(entity_id) OR EXISTS(SELECT 1 FROM registry_event r WHERE r.event_id=chain_outbox.source_id AND farmchain_private.can_area(r.area_id))"
            insert = staff
            update = admin
        elif name == "registry_event":
            read = "farmchain_private.can_area(area_id)"
            insert = f"{staff} AND farmchain_private.can_area(area_id)"
            update = "false"
        elif name == "harvest_schedule":
            read = f"{admin} OR producer_org_id={org} OR facility_org_id={org}"
            insert = f"{role}='FARMER' AND producer_org_id={org} AND farmchain_private.can_area(area_id)"
            update = f"{admin} OR producer_org_id={org}"
        elif name == "agricultural_input":
            read = staff
            insert = update = admin
        elif name == "cultivation_activity_input":
            read = "EXISTS(SELECT 1 FROM cultivation_activity a WHERE a.activity_id=cultivation_activity_input.activity_id)"
            insert = f"{role}='FARMER' AND EXISTS(SELECT 1 FROM cultivation_activity a WHERE a.activity_id=cultivation_activity_input.activity_id)"
            update = "false"
        elif name == "batch_edge":
            read = "farmchain_private.can_lot(child_id) OR farmchain_private.can_lot(parent_id) OR farmchain_private.public_lot(child_id)"
            insert = f"({role}='PACKER') OR ({role}='FARMER' AND farmchain_private.can_lot(parent_id) AND farmchain_private.can_lot(child_id))"
            update = "false"
        elif name in {"lot_transformation", "lot_transformation_detail"}:
            read = staff
            insert = f"{role} IN ('FARMER','PACKER')"
            update = "false"
        elif name in {"product_recall", "recall_lot"}:
            read = staff
            insert = f"{role} IN ('QA','ADMIN')"
            update = "false"
        elif name == "consumer_feedback":
            read = f"{admin} OR submitted_by={uid} OR ({role}='QA' AND assigned_org_id={org}) OR tracking_digest=nullif(current_setting('farmchain.feedback_digest',true),'')"
            insert = "true"
            update = f"{admin} OR ({role}='QA' AND assigned_org_id={org})"
        elif name == "feedback_status_change":
            read = f"{admin} OR EXISTS(SELECT 1 FROM consumer_feedback f WHERE f.feedback_id=feedback_status_change.feedback_id AND (f.submitted_by={uid} OR ({role}='QA' AND f.assigned_org_id={org})))"
            insert = f"{admin} OR ({role}='QA' AND EXISTS(SELECT 1 FROM consumer_feedback f WHERE f.feedback_id=feedback_status_change.feedback_id AND f.assigned_org_id={org}))"
            update = "false"
        elif name == "file_asset":
            read = f"organization_id={org} OR {admin} OR EXISTS(SELECT 1 FROM lot_document d WHERE d.file_id=file_asset.file_id) OR EXISTS(SELECT 1 FROM cultivation_activity_attachment a WHERE a.file_id=file_asset.file_id AND a.is_public)"
            insert = f"organization_id={org} AND {staff}"
            update = "false"
        elif name == "file_asset_content":
            read = "EXISTS(SELECT 1 FROM file_asset f WHERE f.file_id=file_asset_content.file_id)"
            insert = f"{staff} AND EXISTS(SELECT 1 FROM file_asset f WHERE f.file_id=file_asset_content.file_id AND f.organization_id={org})"
            update = delete = "false"
        elif name in {"ai_response_cache", "ai_usage", "api_rate_bucket"}:
            read = insert = update = delete = "true"
        elif name == "ai_alert":
            read = "EXISTS(SELECT 1 FROM ai_analysis_run r WHERE r.run_id=ai_alert.run_id AND farmchain_private.can_lot(r.lot_id))"
            insert = staff
            update = f"{role} IN ('QA','ADMIN')"
        elif name == "qa_rejection":
            read = staff
            insert = f"{role}='QA'"
            update = "false"
        for operation, expression in [
            ("SELECT", read),
            ("INSERT", insert),
            ("UPDATE", update),
            ("DELETE", delete),
        ]:
            expression=facility_role_sql(expression)
            policy = "farmchain_" + operation.lower()
            connection.exec_driver_sql(f"DROP POLICY IF EXISTS {policy} ON {qname}")
            clause = (
                f"WITH CHECK ({expression})"
                if operation == "INSERT"
                else f"USING ({expression})"
            )
            if operation == "UPDATE":
                clause += f" WITH CHECK ({expression})"
            connection.exec_driver_sql(
                f"CREATE POLICY {policy} ON {qname} FOR {operation} TO farmchain_api {clause}"
            )
        connection.exec_driver_sql(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON {qname} TO farmchain_api"
        )
