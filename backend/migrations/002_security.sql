CREATE OR REPLACE FUNCTION farmchain_append_only() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'append-only record' USING ERRCODE='23000'; END $$;

DROP TRIGGER IF EXISTS farmchain_immutable ON "feedback_status_change";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "feedback_status_change" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "control_case_change";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "control_case_change" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "control_config_version";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "control_config_version" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "service_observation";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "service_observation" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "audit_log";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "audit_log" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "supply_chain_event";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "supply_chain_event" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "lot_status_history";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "lot_status_history" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "batch_edge";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "batch_edge" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "product_recall";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "product_recall" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "recall_lot";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "recall_lot" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "qa_review";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "qa_review" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "qa_check_result";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "qa_check_result" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "cultivation_log_version";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "cultivation_log_version" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "trace_dossier_version";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "trace_dossier_version" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "stock_dispatch";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "stock_dispatch" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "registry_event";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "registry_event" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "lot_incident";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "lot_incident" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "lot_receipt";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "lot_receipt" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "lot_transformation";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "lot_transformation" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "lot_transformation_detail";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "lot_transformation_detail" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "qa_inspection_report";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "qa_inspection_report" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DROP TRIGGER IF EXISTS farmchain_immutable ON "organization_certificate";

CREATE TRIGGER farmchain_immutable BEFORE UPDATE OR DELETE ON "organization_certificate" FOR EACH ROW EXECUTE FUNCTION farmchain_append_only();

DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='farmchain_stock_positive') THEN ALTER TABLE harvest_lot ADD CONSTRAINT farmchain_stock_positive CHECK ((available_kg IS NULL OR available_kg >= 0) AND harvest_quantity > 0) NOT VALID; END IF; END $$;

CREATE OR REPLACE FUNCTION farmchain_outbox_guard() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.payload_hash IS DISTINCT FROM OLD.payload_hash OR NEW.payload_json::text IS DISTINCT FROM OLD.payload_json::text OR NEW.source_id IS DISTINCT FROM OLD.source_id OR NEW.source_type IS DISTINCT FROM OLD.source_type THEN RAISE EXCEPTION 'immutable evidence'; END IF; RETURN NEW; END $$;

DROP TRIGGER IF EXISTS farmchain_immutable_payload ON chain_outbox;

CREATE TRIGGER farmchain_immutable_payload BEFORE UPDATE ON chain_outbox FOR EACH ROW EXECUTE FUNCTION farmchain_outbox_guard();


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
          OR (farmchain_private.has_role('PACKER') AND (l.custodian_org_id=farmchain_private.org_id()
            OR EXISTS(SELECT 1 FROM lot_handover h WHERE h.lot_id=l.lot_id AND h.to_org_id=farmchain_private.org_id())))
          OR (farmchain_private.has_role('QA') AND l.qa_org_id=farmchain_private.org_id())
      ), visible(id) AS (
        SELECT id FROM direct
        UNION SELECT e.parent_id FROM edges e JOIN visible v ON e.child_id=v.id
          WHERE farmchain_private.role_code() IN ('PACKER','QA','ADMIN')
      ), related(id) AS (
        SELECT id FROM visible
        UNION SELECT e.child_id FROM edges e JOIN related v ON e.parent_id=v.id
          WHERE farmchain_private.has_role('QA')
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
    ;

ALTER TABLE "ai_response_cache" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "ai_response_cache" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "ai_response_cache" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "ai_response_cache" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "ai_response_cache" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "ai_response_cache";

CREATE POLICY farmchain_select ON "ai_response_cache" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "ai_response_cache";

CREATE POLICY farmchain_insert ON "ai_response_cache" FOR INSERT TO farmchain_api WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_update ON "ai_response_cache";

CREATE POLICY farmchain_update ON "ai_response_cache" FOR UPDATE TO farmchain_api USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_delete ON "ai_response_cache";

CREATE POLICY farmchain_delete ON "ai_response_cache" FOR DELETE TO farmchain_api USING (true);

GRANT SELECT, INSERT, UPDATE, DELETE ON "ai_response_cache" TO farmchain_api;

ALTER TABLE "ai_usage" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "ai_usage" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "ai_usage" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "ai_usage" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "ai_usage" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "ai_usage";

CREATE POLICY farmchain_select ON "ai_usage" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "ai_usage";

CREATE POLICY farmchain_insert ON "ai_usage" FOR INSERT TO farmchain_api WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_update ON "ai_usage";

CREATE POLICY farmchain_update ON "ai_usage" FOR UPDATE TO farmchain_api USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_delete ON "ai_usage";

CREATE POLICY farmchain_delete ON "ai_usage" FOR DELETE TO farmchain_api USING (true);

GRANT SELECT, INSERT, UPDATE, DELETE ON "ai_usage" TO farmchain_api;

ALTER TABLE "api_rate_bucket" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "api_rate_bucket" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "api_rate_bucket" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "api_rate_bucket" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "api_rate_bucket" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "api_rate_bucket";

CREATE POLICY farmchain_select ON "api_rate_bucket" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "api_rate_bucket";

CREATE POLICY farmchain_insert ON "api_rate_bucket" FOR INSERT TO farmchain_api WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_update ON "api_rate_bucket";

CREATE POLICY farmchain_update ON "api_rate_bucket" FOR UPDATE TO farmchain_api USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_delete ON "api_rate_bucket";

CREATE POLICY farmchain_delete ON "api_rate_bucket" FOR DELETE TO farmchain_api USING (true);

GRANT SELECT, INSERT, UPDATE, DELETE ON "api_rate_bucket" TO farmchain_api;

ALTER TABLE "chain_outbox" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "chain_outbox" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "chain_outbox" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "chain_outbox" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "chain_outbox" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "chain_outbox";

CREATE POLICY farmchain_select ON "chain_outbox" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(entity_id) OR farmchain_private.public_lot(entity_id) OR EXISTS(SELECT 1 FROM registry_event r WHERE r.event_id=chain_outbox.source_id AND farmchain_private.can_area(r.area_id)));

DROP POLICY IF EXISTS farmchain_insert ON "chain_outbox";

CREATE POLICY farmchain_insert ON "chain_outbox" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN'));

DROP POLICY IF EXISTS farmchain_update ON "chain_outbox";

CREATE POLICY farmchain_update ON "chain_outbox" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "chain_outbox";

CREATE POLICY farmchain_delete ON "chain_outbox" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "chain_outbox" TO farmchain_api;

ALTER TABLE "crop_type" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "crop_type" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "crop_type" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "crop_type" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "crop_type" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "crop_type";

CREATE POLICY farmchain_select ON "crop_type" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "crop_type";

CREATE POLICY farmchain_insert ON "crop_type" FOR INSERT TO farmchain_api WITH CHECK ((farmchain_private.role_code()='FARMER' OR farmchain_private.role_code()='ADMIN'));

DROP POLICY IF EXISTS farmchain_update ON "crop_type";

CREATE POLICY farmchain_update ON "crop_type" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "crop_type";

CREATE POLICY farmchain_delete ON "crop_type" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "crop_type" TO farmchain_api;

ALTER TABLE "organization" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "organization" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "organization" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "organization" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "organization" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "organization";

CREATE POLICY farmchain_select ON "organization" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "organization";

CREATE POLICY farmchain_insert ON "organization" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "organization";

CREATE POLICY farmchain_update ON "organization" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR (organization_id=farmchain_private.org_id() AND (farmchain_private.role_code()='FARMER' OR farmchain_private.has_role('PACKER')))) WITH CHECK (farmchain_private.role_code()='ADMIN' OR (organization_id=farmchain_private.org_id() AND (farmchain_private.role_code()='FARMER' OR farmchain_private.has_role('PACKER'))));

DROP POLICY IF EXISTS farmchain_delete ON "organization";

CREATE POLICY farmchain_delete ON "organization" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "organization" TO farmchain_api;

ALTER TABLE "permission" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "permission" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "permission" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "permission" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "permission" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "permission";

CREATE POLICY farmchain_select ON "permission" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "permission";

CREATE POLICY farmchain_insert ON "permission" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "permission";

CREATE POLICY farmchain_update ON "permission" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "permission";

CREATE POLICY farmchain_delete ON "permission" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "permission" TO farmchain_api;

ALTER TABLE "province_boundary" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "province_boundary" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "province_boundary" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "province_boundary" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "province_boundary" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "province_boundary";

CREATE POLICY farmchain_select ON "province_boundary" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "province_boundary";

CREATE POLICY farmchain_insert ON "province_boundary" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "province_boundary";

CREATE POLICY farmchain_update ON "province_boundary" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "province_boundary";

CREATE POLICY farmchain_delete ON "province_boundary" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "province_boundary" TO farmchain_api;

ALTER TABLE "role" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "role" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "role" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "role" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "role" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "role";

CREATE POLICY farmchain_select ON "role" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "role";

CREATE POLICY farmchain_insert ON "role" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "role";

CREATE POLICY farmchain_update ON "role" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "role";

CREATE POLICY farmchain_delete ON "role" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "role" TO farmchain_api;

ALTER TABLE "schema_migration" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "schema_migration" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "schema_migration" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "schema_migration" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "schema_migration" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "schema_migration";

CREATE POLICY farmchain_select ON "schema_migration" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "schema_migration";

CREATE POLICY farmchain_insert ON "schema_migration" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "schema_migration";

CREATE POLICY farmchain_update ON "schema_migration" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "schema_migration";

CREATE POLICY farmchain_delete ON "schema_migration" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "schema_migration" TO farmchain_api;

ALTER TABLE "smart_contract" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "smart_contract" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "smart_contract" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "smart_contract" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "smart_contract" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "smart_contract";

CREATE POLICY farmchain_select ON "smart_contract" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "smart_contract";

CREATE POLICY farmchain_insert ON "smart_contract" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('QA','ADMIN','PACKER'));

DROP POLICY IF EXISTS farmchain_update ON "smart_contract";

CREATE POLICY farmchain_update ON "smart_contract" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "smart_contract";

CREATE POLICY farmchain_delete ON "smart_contract" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "smart_contract" TO farmchain_api;

ALTER TABLE "unit_of_measure" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "unit_of_measure" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "unit_of_measure" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "unit_of_measure" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "unit_of_measure" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "unit_of_measure";

CREATE POLICY farmchain_select ON "unit_of_measure" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "unit_of_measure";

CREATE POLICY farmchain_insert ON "unit_of_measure" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "unit_of_measure";

CREATE POLICY farmchain_update ON "unit_of_measure" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "unit_of_measure";

CREATE POLICY farmchain_delete ON "unit_of_measure" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "unit_of_measure" TO farmchain_api;

ALTER TABLE "facility_unit" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "facility_unit" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "facility_unit" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "facility_unit" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "facility_unit" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "facility_unit";

CREATE POLICY farmchain_select ON "facility_unit" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "facility_unit";

CREATE POLICY farmchain_insert ON "facility_unit" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "facility_unit";

CREATE POLICY farmchain_update ON "facility_unit" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "facility_unit";

CREATE POLICY farmchain_delete ON "facility_unit" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "facility_unit" TO farmchain_api;

ALTER TABLE "planting_area" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "planting_area" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "planting_area" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "planting_area" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "planting_area" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "planting_area";

CREATE POLICY farmchain_select ON "planting_area" FOR SELECT TO farmchain_api USING (farmchain_private.can_area(area_id) OR EXISTS(SELECT 1 FROM harvest_lot l WHERE l.area_id=planting_area.area_id AND farmchain_private.public_lot(l.lot_id)));

DROP POLICY IF EXISTS farmchain_insert ON "planting_area";

CREATE POLICY farmchain_insert ON "planting_area" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.role_code()='FARMER' AND organization_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_update ON "planting_area";

CREATE POLICY farmchain_update ON "planting_area" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR (farmchain_private.role_code()='FARMER' AND organization_id=farmchain_private.org_id())) WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.role_code()='FARMER' AND organization_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_delete ON "planting_area";

CREATE POLICY farmchain_delete ON "planting_area" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "planting_area" TO farmchain_api;

ALTER TABLE "smart_contract_version" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "smart_contract_version" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "smart_contract_version" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "smart_contract_version" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "smart_contract_version" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "smart_contract_version";

CREATE POLICY farmchain_select ON "smart_contract_version" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "smart_contract_version";

CREATE POLICY farmchain_insert ON "smart_contract_version" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('QA','ADMIN','PACKER'));

DROP POLICY IF EXISTS farmchain_update ON "smart_contract_version";

CREATE POLICY farmchain_update ON "smart_contract_version" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "smart_contract_version";

CREATE POLICY farmchain_delete ON "smart_contract_version" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "smart_contract_version" TO farmchain_api;

ALTER TABLE "user_account" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "user_account" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "user_account" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "user_account" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "user_account" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "user_account";

CREATE POLICY farmchain_select ON "user_account" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "user_account";

CREATE POLICY farmchain_insert ON "user_account" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "user_account";

CREATE POLICY farmchain_update ON "user_account" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "user_account";

CREATE POLICY farmchain_delete ON "user_account" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "user_account" TO farmchain_api;

ALTER TABLE "agricultural_input" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "agricultural_input" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "agricultural_input" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "agricultural_input" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "agricultural_input" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "agricultural_input";

CREATE POLICY farmchain_select ON "agricultural_input" FOR SELECT TO farmchain_api USING (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN'));

DROP POLICY IF EXISTS farmchain_insert ON "agricultural_input";

CREATE POLICY farmchain_insert ON "agricultural_input" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "agricultural_input";

CREATE POLICY farmchain_update ON "agricultural_input" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "agricultural_input";

CREATE POLICY farmchain_delete ON "agricultural_input" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "agricultural_input" TO farmchain_api;

ALTER TABLE "audit_log" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "audit_log" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "audit_log" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "audit_log" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "audit_log" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "audit_log";

CREATE POLICY farmchain_select ON "audit_log" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR (farmchain_private.role_code() IN ('FARMER','PACKER','QA') AND EXISTS(SELECT 1 FROM user_account u WHERE u.user_id=audit_log.actor_user_id AND u.organization_id=farmchain_private.org_id())));

DROP POLICY IF EXISTS farmchain_insert ON "audit_log";

CREATE POLICY farmchain_insert ON "audit_log" FOR INSERT TO farmchain_api WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_update ON "audit_log";

CREATE POLICY farmchain_update ON "audit_log" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "audit_log";

CREATE POLICY farmchain_delete ON "audit_log" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "audit_log" TO farmchain_api;

ALTER TABLE "auth_session" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "auth_session" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "auth_session" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "auth_session" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "auth_session" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "auth_session";

CREATE POLICY farmchain_select ON "auth_session" FOR SELECT TO farmchain_api USING (token=nullif(current_setting('farmchain.session_digest',true),''));

DROP POLICY IF EXISTS farmchain_insert ON "auth_session";

CREATE POLICY farmchain_insert ON "auth_session" FOR INSERT TO farmchain_api WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_update ON "auth_session";

CREATE POLICY farmchain_update ON "auth_session" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "auth_session";

CREATE POLICY farmchain_delete ON "auth_session" FOR DELETE TO farmchain_api USING (user_id=farmchain_private.uid() OR farmchain_private.role_code()='ADMIN' OR token=nullif(current_setting('farmchain.session_digest',true),''));

GRANT SELECT, INSERT, UPDATE, DELETE ON "auth_session" TO farmchain_api;

ALTER TABLE "besu_node" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "besu_node" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "besu_node" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "besu_node" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "besu_node" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "besu_node";

CREATE POLICY farmchain_select ON "besu_node" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "besu_node";

CREATE POLICY farmchain_insert ON "besu_node" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "besu_node";

CREATE POLICY farmchain_update ON "besu_node" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "besu_node";

CREATE POLICY farmchain_delete ON "besu_node" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "besu_node" TO farmchain_api;

ALTER TABLE "contract_deployment" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "contract_deployment" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "contract_deployment" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "contract_deployment" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "contract_deployment" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "contract_deployment";

CREATE POLICY farmchain_select ON "contract_deployment" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "contract_deployment";

CREATE POLICY farmchain_insert ON "contract_deployment" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('QA','ADMIN','PACKER'));

DROP POLICY IF EXISTS farmchain_update ON "contract_deployment";

CREATE POLICY farmchain_update ON "contract_deployment" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "contract_deployment";

CREATE POLICY farmchain_delete ON "contract_deployment" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "contract_deployment" TO farmchain_api;

ALTER TABLE "control_config_version" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "control_config_version" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "control_config_version" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "control_config_version" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "control_config_version" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "control_config_version";

CREATE POLICY farmchain_select ON "control_config_version" FOR SELECT TO farmchain_api USING (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN'));

DROP POLICY IF EXISTS farmchain_insert ON "control_config_version";

CREATE POLICY farmchain_insert ON "control_config_version" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "control_config_version";

CREATE POLICY farmchain_update ON "control_config_version" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "control_config_version";

CREATE POLICY farmchain_delete ON "control_config_version" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "control_config_version" TO farmchain_api;

ALTER TABLE "crop_season" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "crop_season" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "crop_season" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "crop_season" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "crop_season" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "crop_season";

CREATE POLICY farmchain_select ON "crop_season" FOR SELECT TO farmchain_api USING (farmchain_private.can_area(area_id) OR EXISTS(SELECT 1 FROM harvest_lot l WHERE l.area_id="crop_season".area_id AND farmchain_private.public_lot(l.lot_id)));

DROP POLICY IF EXISTS farmchain_insert ON "crop_season";

CREATE POLICY farmchain_insert ON "crop_season" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='FARMER' AND farmchain_private.can_area(area_id));

DROP POLICY IF EXISTS farmchain_update ON "crop_season";

CREATE POLICY farmchain_update ON "crop_season" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='FARMER' AND farmchain_private.can_area(area_id)) WITH CHECK (farmchain_private.role_code()='FARMER' AND farmchain_private.can_area(area_id));

DROP POLICY IF EXISTS farmchain_delete ON "crop_season";

CREATE POLICY farmchain_delete ON "crop_season" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "crop_season" TO farmchain_api;

ALTER TABLE "file_asset" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "file_asset" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "file_asset" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "file_asset" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "file_asset" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "file_asset";

CREATE POLICY farmchain_select ON "file_asset" FOR SELECT TO farmchain_api USING (organization_id=farmchain_private.org_id() OR farmchain_private.role_code()='ADMIN' OR EXISTS(SELECT 1 FROM lot_document d WHERE d.file_id=file_asset.file_id));

DROP POLICY IF EXISTS farmchain_insert ON "file_asset";

CREATE POLICY farmchain_insert ON "file_asset" FOR INSERT TO farmchain_api WITH CHECK (organization_id=farmchain_private.org_id() AND farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN'));

DROP POLICY IF EXISTS farmchain_update ON "file_asset";

CREATE POLICY farmchain_update ON "file_asset" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "file_asset";

CREATE POLICY farmchain_delete ON "file_asset" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "file_asset" TO farmchain_api;

ALTER TABLE "gs1_config" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "gs1_config" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "gs1_config" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "gs1_config" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "gs1_config" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "gs1_config";

CREATE POLICY farmchain_select ON "gs1_config" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "gs1_config";

CREATE POLICY farmchain_insert ON "gs1_config" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "gs1_config";

CREATE POLICY farmchain_update ON "gs1_config" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "gs1_config";

CREATE POLICY farmchain_delete ON "gs1_config" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "gs1_config" TO farmchain_api;

ALTER TABLE "gs1_product" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "gs1_product" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "gs1_product" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "gs1_product" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "gs1_product" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "gs1_product";

CREATE POLICY farmchain_select ON "gs1_product" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "gs1_product";

CREATE POLICY farmchain_insert ON "gs1_product" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "gs1_product";

CREATE POLICY farmchain_update ON "gs1_product" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "gs1_product";

CREATE POLICY farmchain_delete ON "gs1_product" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "gs1_product" TO farmchain_api;

ALTER TABLE "idempotency_request" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "idempotency_request" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "idempotency_request" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "idempotency_request" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "idempotency_request" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "idempotency_request";

CREATE POLICY farmchain_select ON "idempotency_request" FOR SELECT TO farmchain_api USING (user_id=farmchain_private.uid());

DROP POLICY IF EXISTS farmchain_insert ON "idempotency_request";

CREATE POLICY farmchain_insert ON "idempotency_request" FOR INSERT TO farmchain_api WITH CHECK (user_id=farmchain_private.uid());

DROP POLICY IF EXISTS farmchain_update ON "idempotency_request";

CREATE POLICY farmchain_update ON "idempotency_request" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "idempotency_request";

CREATE POLICY farmchain_delete ON "idempotency_request" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "idempotency_request" TO farmchain_api;

ALTER TABLE "llm_config" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "llm_config" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "llm_config" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "llm_config" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "llm_config" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "llm_config";

CREATE POLICY farmchain_select ON "llm_config" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "llm_config";

CREATE POLICY farmchain_insert ON "llm_config" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "llm_config";

CREATE POLICY farmchain_update ON "llm_config" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "llm_config";

CREATE POLICY farmchain_delete ON "llm_config" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "llm_config" TO farmchain_api;

ALTER TABLE "lot_transformation" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_transformation" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_transformation" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_transformation" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_transformation" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_transformation";

CREATE POLICY farmchain_select ON "lot_transformation" FOR SELECT TO farmchain_api USING (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN'));

DROP POLICY IF EXISTS farmchain_insert ON "lot_transformation";

CREATE POLICY farmchain_insert ON "lot_transformation" FOR INSERT TO farmchain_api WITH CHECK ((farmchain_private.role_code()='FARMER' OR farmchain_private.has_role('PACKER')));

DROP POLICY IF EXISTS farmchain_update ON "lot_transformation";

CREATE POLICY farmchain_update ON "lot_transformation" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "lot_transformation";

CREATE POLICY farmchain_delete ON "lot_transformation" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_transformation" TO farmchain_api;

ALTER TABLE "packaging_specification" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "packaging_specification" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "packaging_specification" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "packaging_specification" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "packaging_specification" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "packaging_specification";

CREATE POLICY farmchain_select ON "packaging_specification" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "packaging_specification";

CREATE POLICY farmchain_insert ON "packaging_specification" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "packaging_specification";

CREATE POLICY farmchain_update ON "packaging_specification" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "packaging_specification";

CREATE POLICY farmchain_delete ON "packaging_specification" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "packaging_specification" TO farmchain_api;

ALTER TABLE "personnel" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "personnel" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "personnel" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "personnel" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "personnel" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "personnel";

CREATE POLICY farmchain_select ON "personnel" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "personnel";

CREATE POLICY farmchain_insert ON "personnel" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "personnel";

CREATE POLICY farmchain_update ON "personnel" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "personnel";

CREATE POLICY farmchain_delete ON "personnel" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "personnel" TO farmchain_api;

ALTER TABLE "planting_incident" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "planting_incident" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "planting_incident" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "planting_incident" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "planting_incident" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "planting_incident";

CREATE POLICY farmchain_select ON "planting_incident" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "planting_incident";

CREATE POLICY farmchain_insert ON "planting_incident" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "planting_incident";

CREATE POLICY farmchain_update ON "planting_incident" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "planting_incident";

CREATE POLICY farmchain_delete ON "planting_incident" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "planting_incident" TO farmchain_api;

ALTER TABLE "public_field_rule" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "public_field_rule" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "public_field_rule" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "public_field_rule" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "public_field_rule" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "public_field_rule";

CREATE POLICY farmchain_select ON "public_field_rule" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "public_field_rule";

CREATE POLICY farmchain_insert ON "public_field_rule" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "public_field_rule";

CREATE POLICY farmchain_update ON "public_field_rule" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "public_field_rule";

CREATE POLICY farmchain_delete ON "public_field_rule" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "public_field_rule" TO farmchain_api;

ALTER TABLE "qa_checklist" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "qa_checklist" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "qa_checklist" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "qa_checklist" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "qa_checklist" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "qa_checklist";

CREATE POLICY farmchain_select ON "qa_checklist" FOR SELECT TO farmchain_api USING (organization_id IS NULL OR organization_id=farmchain_private.org_id() OR farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "qa_checklist";

CREATE POLICY farmchain_insert ON "qa_checklist" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.has_role('QA') AND organization_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_update ON "qa_checklist";

CREATE POLICY farmchain_update ON "qa_checklist" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR (farmchain_private.has_role('QA') AND organization_id=farmchain_private.org_id())) WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.has_role('QA') AND organization_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_delete ON "qa_checklist";

CREATE POLICY farmchain_delete ON "qa_checklist" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "qa_checklist" TO farmchain_api;

ALTER TABLE "registry_event" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "registry_event" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "registry_event" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "registry_event" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "registry_event" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "registry_event";

CREATE POLICY farmchain_select ON "registry_event" FOR SELECT TO farmchain_api USING (farmchain_private.can_area(area_id));

DROP POLICY IF EXISTS farmchain_insert ON "registry_event";

CREATE POLICY farmchain_insert ON "registry_event" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN') AND farmchain_private.can_area(area_id));

DROP POLICY IF EXISTS farmchain_update ON "registry_event";

CREATE POLICY farmchain_update ON "registry_event" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "registry_event";

CREATE POLICY farmchain_delete ON "registry_event" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "registry_event" TO farmchain_api;

ALTER TABLE "role_permission" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "role_permission" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "role_permission" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "role_permission" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "role_permission" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "role_permission";

CREATE POLICY farmchain_select ON "role_permission" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "role_permission";

CREATE POLICY farmchain_insert ON "role_permission" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "role_permission";

CREATE POLICY farmchain_update ON "role_permission" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "role_permission";

CREATE POLICY farmchain_delete ON "role_permission" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "role_permission" TO farmchain_api;

ALTER TABLE "service_observation" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "service_observation" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "service_observation" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "service_observation" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "service_observation" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "service_observation";

CREATE POLICY farmchain_select ON "service_observation" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "service_observation";

CREATE POLICY farmchain_insert ON "service_observation" FOR INSERT TO farmchain_api WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_update ON "service_observation";

CREATE POLICY farmchain_update ON "service_observation" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "service_observation";

CREATE POLICY farmchain_delete ON "service_observation" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "service_observation" TO farmchain_api;

ALTER TABLE "user_mfa_factor" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "user_mfa_factor" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "user_mfa_factor" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "user_mfa_factor" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "user_mfa_factor" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "user_mfa_factor";

CREATE POLICY farmchain_select ON "user_mfa_factor" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "user_mfa_factor";

CREATE POLICY farmchain_insert ON "user_mfa_factor" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "user_mfa_factor";

CREATE POLICY farmchain_update ON "user_mfa_factor" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "user_mfa_factor";

CREATE POLICY farmchain_delete ON "user_mfa_factor" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "user_mfa_factor" TO farmchain_api;

ALTER TABLE "user_role_assignment" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "user_role_assignment" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "user_role_assignment" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "user_role_assignment" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "user_role_assignment" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "user_role_assignment";

CREATE POLICY farmchain_select ON "user_role_assignment" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR user_id=farmchain_private.uid());

DROP POLICY IF EXISTS farmchain_insert ON "user_role_assignment";

CREATE POLICY farmchain_insert ON "user_role_assignment" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "user_role_assignment";

CREATE POLICY farmchain_update ON "user_role_assignment" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "user_role_assignment";

CREATE POLICY farmchain_delete ON "user_role_assignment" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "user_role_assignment" TO farmchain_api;

ALTER TABLE "besu_node_health" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "besu_node_health" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "besu_node_health" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "besu_node_health" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "besu_node_health" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "besu_node_health";

CREATE POLICY farmchain_select ON "besu_node_health" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "besu_node_health";

CREATE POLICY farmchain_insert ON "besu_node_health" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "besu_node_health";

CREATE POLICY farmchain_update ON "besu_node_health" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "besu_node_health";

CREATE POLICY farmchain_delete ON "besu_node_health" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "besu_node_health" TO farmchain_api;

ALTER TABLE "cultivation_log" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "cultivation_log" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "cultivation_log" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "cultivation_log" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "cultivation_log" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "cultivation_log";

CREATE POLICY farmchain_select ON "cultivation_log" FOR SELECT TO farmchain_api USING (farmchain_private.can_area(area_id) OR EXISTS(SELECT 1 FROM harvest_lot l WHERE l.area_id="cultivation_log".area_id AND farmchain_private.public_lot(l.lot_id)));

DROP POLICY IF EXISTS farmchain_insert ON "cultivation_log";

CREATE POLICY farmchain_insert ON "cultivation_log" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='FARMER' AND farmchain_private.can_area(area_id));

DROP POLICY IF EXISTS farmchain_update ON "cultivation_log";

CREATE POLICY farmchain_update ON "cultivation_log" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='FARMER' AND farmchain_private.can_area(area_id)) WITH CHECK (farmchain_private.role_code()='FARMER' AND farmchain_private.can_area(area_id));

DROP POLICY IF EXISTS farmchain_delete ON "cultivation_log";

CREATE POLICY farmchain_delete ON "cultivation_log" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "cultivation_log" TO farmchain_api;

ALTER TABLE "harvest_lot" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "harvest_lot" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "harvest_lot" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "harvest_lot" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "harvest_lot" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "harvest_lot";

CREATE POLICY farmchain_select ON "harvest_lot" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "harvest_lot";

CREATE POLICY farmchain_insert ON "harvest_lot" FOR INSERT TO farmchain_api WITH CHECK ((farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM planting_area a WHERE a.area_id=harvest_lot.area_id AND a.organization_id=farmchain_private.org_id())) OR (farmchain_private.has_role('PACKER') AND custodian_org_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_update ON "harvest_lot";

CREATE POLICY farmchain_update ON "harvest_lot" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM planting_area a WHERE a.area_id=harvest_lot.area_id AND a.organization_id=farmchain_private.org_id())) OR (farmchain_private.has_role('PACKER') AND (custodian_org_id=farmchain_private.org_id() OR EXISTS(SELECT 1 FROM lot_handover h WHERE h.lot_id=harvest_lot.lot_id AND h.to_org_id=farmchain_private.org_id()))) OR (farmchain_private.has_role('QA') AND qa_org_id=farmchain_private.org_id())) WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM planting_area a WHERE a.area_id=harvest_lot.area_id AND a.organization_id=farmchain_private.org_id())) OR (farmchain_private.has_role('PACKER') AND (custodian_org_id=farmchain_private.org_id() OR EXISTS(SELECT 1 FROM lot_handover h WHERE h.lot_id=harvest_lot.lot_id AND h.to_org_id=farmchain_private.org_id()))) OR (farmchain_private.has_role('QA') AND qa_org_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_delete ON "harvest_lot";

CREATE POLICY farmchain_delete ON "harvest_lot" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "harvest_lot" TO farmchain_api;

ALTER TABLE "planting_incident_attachment" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "planting_incident_attachment" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "planting_incident_attachment" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "planting_incident_attachment" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "planting_incident_attachment" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "planting_incident_attachment";

CREATE POLICY farmchain_select ON "planting_incident_attachment" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "planting_incident_attachment";

CREATE POLICY farmchain_insert ON "planting_incident_attachment" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "planting_incident_attachment";

CREATE POLICY farmchain_update ON "planting_incident_attachment" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "planting_incident_attachment";

CREATE POLICY farmchain_delete ON "planting_incident_attachment" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "planting_incident_attachment" TO farmchain_api;

ALTER TABLE "qa_checklist_item" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "qa_checklist_item" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "qa_checklist_item" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "qa_checklist_item" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "qa_checklist_item" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "qa_checklist_item";

CREATE POLICY farmchain_select ON "qa_checklist_item" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM qa_checklist c WHERE c.checklist_id=qa_checklist_item.checklist_id));

DROP POLICY IF EXISTS farmchain_insert ON "qa_checklist_item";

CREATE POLICY farmchain_insert ON "qa_checklist_item" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.has_role('QA') AND EXISTS(SELECT 1 FROM qa_checklist c WHERE c.checklist_id=qa_checklist_item.checklist_id AND c.organization_id=farmchain_private.org_id())));

DROP POLICY IF EXISTS farmchain_update ON "qa_checklist_item";

CREATE POLICY farmchain_update ON "qa_checklist_item" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "qa_checklist_item";

CREATE POLICY farmchain_delete ON "qa_checklist_item" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "qa_checklist_item" TO farmchain_api;

ALTER TABLE "ai_analysis_run" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "ai_analysis_run" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "ai_analysis_run" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "ai_analysis_run" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "ai_analysis_run" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "ai_analysis_run";

CREATE POLICY farmchain_select ON "ai_analysis_run" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "ai_analysis_run";

CREATE POLICY farmchain_insert ON "ai_analysis_run" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "ai_analysis_run";

CREATE POLICY farmchain_update ON "ai_analysis_run" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "ai_analysis_run";

CREATE POLICY farmchain_delete ON "ai_analysis_run" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "ai_analysis_run" TO farmchain_api;

ALTER TABLE "batch_edge" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "batch_edge" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "batch_edge" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "batch_edge" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "batch_edge" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "batch_edge";

CREATE POLICY farmchain_select ON "batch_edge" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(child_id) OR farmchain_private.can_lot(parent_id) OR farmchain_private.public_lot(child_id));

DROP POLICY IF EXISTS farmchain_insert ON "batch_edge";

CREATE POLICY farmchain_insert ON "batch_edge" FOR INSERT TO farmchain_api WITH CHECK ((farmchain_private.has_role('PACKER')) OR (farmchain_private.role_code()='FARMER' AND farmchain_private.can_lot(parent_id) AND farmchain_private.can_lot(child_id)));

DROP POLICY IF EXISTS farmchain_update ON "batch_edge";

CREATE POLICY farmchain_update ON "batch_edge" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "batch_edge";

CREATE POLICY farmchain_delete ON "batch_edge" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "batch_edge" TO farmchain_api;

ALTER TABLE "control_case" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "control_case" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "control_case" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "control_case" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "control_case" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "control_case";

CREATE POLICY farmchain_select ON "control_case" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "control_case";

CREATE POLICY farmchain_insert ON "control_case" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "control_case";

CREATE POLICY farmchain_update ON "control_case" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "control_case";

CREATE POLICY farmchain_delete ON "control_case" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "control_case" TO farmchain_api;

ALTER TABLE "cultivation_activity" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "cultivation_activity" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "cultivation_activity" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "cultivation_activity" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "cultivation_activity" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "cultivation_activity";

CREATE POLICY farmchain_select ON "cultivation_activity" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id=cultivation_activity.log_id));

DROP POLICY IF EXISTS farmchain_insert ON "cultivation_activity";

CREATE POLICY farmchain_insert ON "cultivation_activity" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id=cultivation_activity.log_id AND farmchain_private.can_area(l.area_id)));

DROP POLICY IF EXISTS farmchain_update ON "cultivation_activity";

CREATE POLICY farmchain_update ON "cultivation_activity" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id=cultivation_activity.log_id AND farmchain_private.can_area(l.area_id))) WITH CHECK (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id=cultivation_activity.log_id AND farmchain_private.can_area(l.area_id)));

DROP POLICY IF EXISTS farmchain_delete ON "cultivation_activity";

CREATE POLICY farmchain_delete ON "cultivation_activity" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "cultivation_activity" TO farmchain_api;

ALTER TABLE "cultivation_log_version" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "cultivation_log_version" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "cultivation_log_version" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "cultivation_log_version" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "cultivation_log_version" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "cultivation_log_version";

CREATE POLICY farmchain_select ON "cultivation_log_version" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id="cultivation_log_version".log_id));

DROP POLICY IF EXISTS farmchain_insert ON "cultivation_log_version";

CREATE POLICY farmchain_insert ON "cultivation_log_version" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id="cultivation_log_version".log_id AND farmchain_private.can_area(l.area_id)));

DROP POLICY IF EXISTS farmchain_update ON "cultivation_log_version";

CREATE POLICY farmchain_update ON "cultivation_log_version" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "cultivation_log_version";

CREATE POLICY farmchain_delete ON "cultivation_log_version" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "cultivation_log_version" TO farmchain_api;

ALTER TABLE "farming_task" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "farming_task" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "farming_task" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "farming_task" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "farming_task" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "farming_task";

CREATE POLICY farmchain_select ON "farming_task" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM crop_season s JOIN planting_area a ON a.area_id=s.area_id WHERE s.season_id=farming_task.season_id AND a.organization_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_insert ON "farming_task";

CREATE POLICY farmchain_insert ON "farming_task" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM crop_season s JOIN planting_area a ON a.area_id=s.area_id WHERE s.season_id=farming_task.season_id AND a.organization_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_update ON "farming_task";

CREATE POLICY farmchain_update ON "farming_task" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM crop_season s JOIN planting_area a ON a.area_id=s.area_id WHERE s.season_id=farming_task.season_id AND a.organization_id=farmchain_private.org_id())) WITH CHECK (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM crop_season s JOIN planting_area a ON a.area_id=s.area_id WHERE s.season_id=farming_task.season_id AND a.organization_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_delete ON "farming_task";

CREATE POLICY farmchain_delete ON "farming_task" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "farming_task" TO farmchain_api;

ALTER TABLE "harvest_schedule" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "harvest_schedule" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "harvest_schedule" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "harvest_schedule" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "harvest_schedule" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "harvest_schedule";

CREATE POLICY farmchain_select ON "harvest_schedule" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR producer_org_id=farmchain_private.org_id() OR facility_org_id=farmchain_private.org_id());

DROP POLICY IF EXISTS farmchain_insert ON "harvest_schedule";

CREATE POLICY farmchain_insert ON "harvest_schedule" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='FARMER' AND producer_org_id=farmchain_private.org_id() AND farmchain_private.can_area(area_id));

DROP POLICY IF EXISTS farmchain_update ON "harvest_schedule";

CREATE POLICY farmchain_update ON "harvest_schedule" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR producer_org_id=farmchain_private.org_id()) WITH CHECK (farmchain_private.role_code()='ADMIN' OR producer_org_id=farmchain_private.org_id());

DROP POLICY IF EXISTS farmchain_delete ON "harvest_schedule";

CREATE POLICY farmchain_delete ON "harvest_schedule" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "harvest_schedule" TO farmchain_api;

ALTER TABLE "lot_cultivation_log" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_cultivation_log" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_cultivation_log" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_cultivation_log" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_cultivation_log" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_cultivation_log";

CREATE POLICY farmchain_select ON "lot_cultivation_log" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "lot_cultivation_log";

CREATE POLICY farmchain_insert ON "lot_cultivation_log" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "lot_cultivation_log";

CREATE POLICY farmchain_update ON "lot_cultivation_log" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "lot_cultivation_log";

CREATE POLICY farmchain_delete ON "lot_cultivation_log" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_cultivation_log" TO farmchain_api;

ALTER TABLE "lot_document" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_document" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_document" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_document" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_document" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_document";

CREATE POLICY farmchain_select ON "lot_document" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "lot_document";

CREATE POLICY farmchain_insert ON "lot_document" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "lot_document";

CREATE POLICY farmchain_update ON "lot_document" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "lot_document";

CREATE POLICY farmchain_delete ON "lot_document" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_document" TO farmchain_api;

ALTER TABLE "lot_handover" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_handover" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_handover" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_handover" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_handover" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_handover";

CREATE POLICY farmchain_select ON "lot_handover" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "lot_handover";

CREATE POLICY farmchain_insert ON "lot_handover" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "lot_handover";

CREATE POLICY farmchain_update ON "lot_handover" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "lot_handover";

CREATE POLICY farmchain_delete ON "lot_handover" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_handover" TO farmchain_api;

ALTER TABLE "lot_processing_step" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_processing_step" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_processing_step" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_processing_step" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_processing_step" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_processing_step";

CREATE POLICY farmchain_select ON "lot_processing_step" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "lot_processing_step";

CREATE POLICY farmchain_insert ON "lot_processing_step" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "lot_processing_step";

CREATE POLICY farmchain_update ON "lot_processing_step" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "lot_processing_step";

CREATE POLICY farmchain_delete ON "lot_processing_step" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_processing_step" TO farmchain_api;

ALTER TABLE "lot_transformation_detail" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_transformation_detail" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_transformation_detail" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_transformation_detail" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_transformation_detail" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_transformation_detail";

CREATE POLICY farmchain_select ON "lot_transformation_detail" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "lot_transformation_detail";

CREATE POLICY farmchain_insert ON "lot_transformation_detail" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "lot_transformation_detail";

CREATE POLICY farmchain_update ON "lot_transformation_detail" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "lot_transformation_detail";

CREATE POLICY farmchain_delete ON "lot_transformation_detail" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_transformation_detail" TO farmchain_api;

ALTER TABLE "organization_certificate" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "organization_certificate" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "organization_certificate" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "organization_certificate" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "organization_certificate" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "organization_certificate";

CREATE POLICY farmchain_select ON "organization_certificate" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR is_public OR EXISTS(SELECT 1 FROM user_account u WHERE u.user_id=organization_certificate.uploaded_by_user_id AND u.organization_id=farmchain_private.org_id()) OR (lot_id IS NOT NULL AND farmchain_private.can_lot(lot_id)));

DROP POLICY IF EXISTS farmchain_insert ON "organization_certificate";

CREATE POLICY farmchain_insert ON "organization_certificate" FOR INSERT TO farmchain_api WITH CHECK ((farmchain_private.has_role('QA') OR farmchain_private.role_code()='ADMIN'));

DROP POLICY IF EXISTS farmchain_update ON "organization_certificate";

CREATE POLICY farmchain_update ON "organization_certificate" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "organization_certificate";

CREATE POLICY farmchain_delete ON "organization_certificate" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "organization_certificate" TO farmchain_api;

ALTER TABLE "product_recall" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "product_recall" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "product_recall" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "product_recall" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "product_recall" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "product_recall";

CREATE POLICY farmchain_select ON "product_recall" FOR SELECT TO farmchain_api USING (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN'));

DROP POLICY IF EXISTS farmchain_insert ON "product_recall";

CREATE POLICY farmchain_insert ON "product_recall" FOR INSERT TO farmchain_api WITH CHECK ((farmchain_private.has_role('QA') OR farmchain_private.role_code()='ADMIN'));

DROP POLICY IF EXISTS farmchain_update ON "product_recall";

CREATE POLICY farmchain_update ON "product_recall" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "product_recall";

CREATE POLICY farmchain_delete ON "product_recall" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "product_recall" TO farmchain_api;

ALTER TABLE "stock_dispatch" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "stock_dispatch" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "stock_dispatch" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "stock_dispatch" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "stock_dispatch" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "stock_dispatch";

CREATE POLICY farmchain_select ON "stock_dispatch" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "stock_dispatch";

CREATE POLICY farmchain_insert ON "stock_dispatch" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "stock_dispatch";

CREATE POLICY farmchain_update ON "stock_dispatch" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "stock_dispatch";

CREATE POLICY farmchain_delete ON "stock_dispatch" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "stock_dispatch" TO farmchain_api;

ALTER TABLE "supplement_request" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "supplement_request" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "supplement_request" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "supplement_request" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "supplement_request" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "supplement_request";

CREATE POLICY farmchain_select ON "supplement_request" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "supplement_request";

CREATE POLICY farmchain_insert ON "supplement_request" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "supplement_request";

CREATE POLICY farmchain_update ON "supplement_request" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "supplement_request";

CREATE POLICY farmchain_delete ON "supplement_request" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "supplement_request" TO farmchain_api;

ALTER TABLE "supply_chain_event" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "supply_chain_event" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "supply_chain_event" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "supply_chain_event" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "supply_chain_event" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "supply_chain_event";

CREATE POLICY farmchain_select ON "supply_chain_event" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "supply_chain_event";

CREATE POLICY farmchain_insert ON "supply_chain_event" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "supply_chain_event";

CREATE POLICY farmchain_update ON "supply_chain_event" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "supply_chain_event";

CREATE POLICY farmchain_delete ON "supply_chain_event" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "supply_chain_event" TO farmchain_api;

ALTER TABLE "trace_dossier" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "trace_dossier" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "trace_dossier" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "trace_dossier" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "trace_dossier" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "trace_dossier";

CREATE POLICY farmchain_select ON "trace_dossier" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "trace_dossier";

CREATE POLICY farmchain_insert ON "trace_dossier" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "trace_dossier";

CREATE POLICY farmchain_update ON "trace_dossier" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "trace_dossier";

CREATE POLICY farmchain_delete ON "trace_dossier" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "trace_dossier" TO farmchain_api;

ALTER TABLE "ai_alert" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "ai_alert" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "ai_alert" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "ai_alert" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "ai_alert" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "ai_alert";

CREATE POLICY farmchain_select ON "ai_alert" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM ai_analysis_run r WHERE r.run_id=ai_alert.run_id AND farmchain_private.can_lot(r.lot_id)));

DROP POLICY IF EXISTS farmchain_insert ON "ai_alert";

CREATE POLICY farmchain_insert ON "ai_alert" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN'));

DROP POLICY IF EXISTS farmchain_update ON "ai_alert";

CREATE POLICY farmchain_update ON "ai_alert" FOR UPDATE TO farmchain_api USING ((farmchain_private.has_role('QA') OR farmchain_private.role_code()='ADMIN')) WITH CHECK ((farmchain_private.has_role('QA') OR farmchain_private.role_code()='ADMIN'));

DROP POLICY IF EXISTS farmchain_delete ON "ai_alert";

CREATE POLICY farmchain_delete ON "ai_alert" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "ai_alert" TO farmchain_api;

ALTER TABLE "ai_dossier_draft" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "ai_dossier_draft" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "ai_dossier_draft" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "ai_dossier_draft" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "ai_dossier_draft" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "ai_dossier_draft";

CREATE POLICY farmchain_select ON "ai_dossier_draft" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "ai_dossier_draft";

CREATE POLICY farmchain_insert ON "ai_dossier_draft" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "ai_dossier_draft";

CREATE POLICY farmchain_update ON "ai_dossier_draft" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "ai_dossier_draft";

CREATE POLICY farmchain_delete ON "ai_dossier_draft" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "ai_dossier_draft" TO farmchain_api;

ALTER TABLE "coa_certificate" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "coa_certificate" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "coa_certificate" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "coa_certificate" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "coa_certificate" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "coa_certificate";

CREATE POLICY farmchain_select ON "coa_certificate" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "coa_certificate";

CREATE POLICY farmchain_insert ON "coa_certificate" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "coa_certificate";

CREATE POLICY farmchain_update ON "coa_certificate" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "coa_certificate";

CREATE POLICY farmchain_delete ON "coa_certificate" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "coa_certificate" TO farmchain_api;

ALTER TABLE "control_case_change" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "control_case_change" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "control_case_change" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "control_case_change" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "control_case_change" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "control_case_change";

CREATE POLICY farmchain_select ON "control_case_change" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "control_case_change";

CREATE POLICY farmchain_insert ON "control_case_change" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "control_case_change";

CREATE POLICY farmchain_update ON "control_case_change" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "control_case_change";

CREATE POLICY farmchain_delete ON "control_case_change" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "control_case_change" TO farmchain_api;

ALTER TABLE "cultivation_activity_attachment" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "cultivation_activity_attachment" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "cultivation_activity_attachment" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "cultivation_activity_attachment" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "cultivation_activity_attachment" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "cultivation_activity_attachment";

CREATE POLICY farmchain_select ON "cultivation_activity_attachment" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM cultivation_activity a WHERE a.activity_id=cultivation_activity_attachment.activity_id));

DROP POLICY IF EXISTS farmchain_insert ON "cultivation_activity_attachment";

CREATE POLICY farmchain_insert ON "cultivation_activity_attachment" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM cultivation_activity a WHERE a.activity_id=cultivation_activity_attachment.activity_id));

DROP POLICY IF EXISTS farmchain_update ON "cultivation_activity_attachment";

CREATE POLICY farmchain_update ON "cultivation_activity_attachment" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "cultivation_activity_attachment";

CREATE POLICY farmchain_delete ON "cultivation_activity_attachment" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "cultivation_activity_attachment" TO farmchain_api;

ALTER TABLE "cultivation_activity_input" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "cultivation_activity_input" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "cultivation_activity_input" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "cultivation_activity_input" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "cultivation_activity_input" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "cultivation_activity_input";

CREATE POLICY farmchain_select ON "cultivation_activity_input" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM cultivation_activity a WHERE a.activity_id=cultivation_activity_input.activity_id));

DROP POLICY IF EXISTS farmchain_insert ON "cultivation_activity_input";

CREATE POLICY farmchain_insert ON "cultivation_activity_input" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM cultivation_activity a WHERE a.activity_id=cultivation_activity_input.activity_id));

DROP POLICY IF EXISTS farmchain_update ON "cultivation_activity_input";

CREATE POLICY farmchain_update ON "cultivation_activity_input" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "cultivation_activity_input";

CREATE POLICY farmchain_delete ON "cultivation_activity_input" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "cultivation_activity_input" TO farmchain_api;

ALTER TABLE "log_correction_request" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "log_correction_request" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "log_correction_request" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "log_correction_request" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "log_correction_request" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "log_correction_request";

CREATE POLICY farmchain_select ON "log_correction_request" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id="log_correction_request".log_id));

DROP POLICY IF EXISTS farmchain_insert ON "log_correction_request";

CREATE POLICY farmchain_insert ON "log_correction_request" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='FARMER' AND EXISTS(SELECT 1 FROM cultivation_log l WHERE l.log_id="log_correction_request".log_id AND farmchain_private.can_area(l.area_id)));

DROP POLICY IF EXISTS farmchain_update ON "log_correction_request";

CREATE POLICY farmchain_update ON "log_correction_request" FOR UPDATE TO farmchain_api USING ((farmchain_private.has_role('QA') OR farmchain_private.role_code()='ADMIN')) WITH CHECK ((farmchain_private.has_role('QA') OR farmchain_private.role_code()='ADMIN'));

DROP POLICY IF EXISTS farmchain_delete ON "log_correction_request";

CREATE POLICY farmchain_delete ON "log_correction_request" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "log_correction_request" TO farmchain_api;

ALTER TABLE "lot_incident" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_incident" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_incident" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_incident" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_incident" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_incident";

CREATE POLICY farmchain_select ON "lot_incident" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "lot_incident";

CREATE POLICY farmchain_insert ON "lot_incident" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "lot_incident";

CREATE POLICY farmchain_update ON "lot_incident" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "lot_incident";

CREATE POLICY farmchain_delete ON "lot_incident" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_incident" TO farmchain_api;

ALTER TABLE "lot_loss_record" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_loss_record" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_loss_record" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_loss_record" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_loss_record" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_loss_record";

CREATE POLICY farmchain_select ON "lot_loss_record" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "lot_loss_record";

CREATE POLICY farmchain_insert ON "lot_loss_record" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "lot_loss_record";

CREATE POLICY farmchain_update ON "lot_loss_record" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "lot_loss_record";

CREATE POLICY farmchain_delete ON "lot_loss_record" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_loss_record" TO farmchain_api;

ALTER TABLE "lot_receipt" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_receipt" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_receipt" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_receipt" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_receipt" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_receipt";

CREATE POLICY farmchain_select ON "lot_receipt" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM lot_handover h WHERE h.handover_id=lot_receipt.handover_id AND (farmchain_private.can_lot(h.lot_id) OR farmchain_private.public_lot(h.lot_id))));

DROP POLICY IF EXISTS farmchain_insert ON "lot_receipt";

CREATE POLICY farmchain_insert ON "lot_receipt" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.has_role('PACKER'));

DROP POLICY IF EXISTS farmchain_update ON "lot_receipt";

CREATE POLICY farmchain_update ON "lot_receipt" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "lot_receipt";

CREATE POLICY farmchain_delete ON "lot_receipt" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_receipt" TO farmchain_api;

ALTER TABLE "lot_status_history" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_status_history" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_status_history" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_status_history" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_status_history" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_status_history";

CREATE POLICY farmchain_select ON "lot_status_history" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "lot_status_history";

CREATE POLICY farmchain_insert ON "lot_status_history" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "lot_status_history";

CREATE POLICY farmchain_update ON "lot_status_history" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "lot_status_history";

CREATE POLICY farmchain_delete ON "lot_status_history" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_status_history" TO farmchain_api;

ALTER TABLE "process_assignment" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "process_assignment" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "process_assignment" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "process_assignment" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "process_assignment" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "process_assignment";

CREATE POLICY farmchain_select ON "process_assignment" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "process_assignment";

CREATE POLICY farmchain_insert ON "process_assignment" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "process_assignment";

CREATE POLICY farmchain_update ON "process_assignment" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "process_assignment";

CREATE POLICY farmchain_delete ON "process_assignment" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "process_assignment" TO farmchain_api;

ALTER TABLE "recall_lot" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "recall_lot" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "recall_lot" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "recall_lot" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "recall_lot" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "recall_lot";

CREATE POLICY farmchain_select ON "recall_lot" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "recall_lot";

CREATE POLICY farmchain_insert ON "recall_lot" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "recall_lot";

CREATE POLICY farmchain_update ON "recall_lot" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "recall_lot";

CREATE POLICY farmchain_delete ON "recall_lot" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "recall_lot" TO farmchain_api;

ALTER TABLE "storage_condition_record" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "storage_condition_record" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "storage_condition_record" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "storage_condition_record" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "storage_condition_record" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "storage_condition_record";

CREATE POLICY farmchain_select ON "storage_condition_record" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "storage_condition_record";

CREATE POLICY farmchain_insert ON "storage_condition_record" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "storage_condition_record";

CREATE POLICY farmchain_update ON "storage_condition_record" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "storage_condition_record";

CREATE POLICY farmchain_delete ON "storage_condition_record" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "storage_condition_record" TO farmchain_api;

ALTER TABLE "supplement_response" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "supplement_response" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "supplement_response" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "supplement_response" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "supplement_response" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "supplement_response";

CREATE POLICY farmchain_select ON "supplement_response" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM supplement_request r WHERE r.request_id=supplement_response.request_id));

DROP POLICY IF EXISTS farmchain_insert ON "supplement_response";

CREATE POLICY farmchain_insert ON "supplement_response" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN') AND EXISTS(SELECT 1 FROM supplement_request r WHERE r.request_id=supplement_response.request_id AND r.target_org_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_update ON "supplement_response";

CREATE POLICY farmchain_update ON "supplement_response" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "supplement_response";

CREATE POLICY farmchain_delete ON "supplement_response" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "supplement_response" TO farmchain_api;

ALTER TABLE "ai_source_reference" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "ai_source_reference" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "ai_source_reference" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "ai_source_reference" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "ai_source_reference" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "ai_source_reference";

CREATE POLICY farmchain_select ON "ai_source_reference" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "ai_source_reference";

CREATE POLICY farmchain_insert ON "ai_source_reference" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "ai_source_reference";

CREATE POLICY farmchain_update ON "ai_source_reference" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "ai_source_reference";

CREATE POLICY farmchain_delete ON "ai_source_reference" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "ai_source_reference" TO farmchain_api;

ALTER TABLE "lot_incident_attachment" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_incident_attachment" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_incident_attachment" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_incident_attachment" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_incident_attachment" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_incident_attachment";

CREATE POLICY farmchain_select ON "lot_incident_attachment" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "lot_incident_attachment";

CREATE POLICY farmchain_insert ON "lot_incident_attachment" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "lot_incident_attachment";

CREATE POLICY farmchain_update ON "lot_incident_attachment" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "lot_incident_attachment";

CREATE POLICY farmchain_delete ON "lot_incident_attachment" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_incident_attachment" TO farmchain_api;

ALTER TABLE "trace_dossier_version" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "trace_dossier_version" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "trace_dossier_version" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "trace_dossier_version" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "trace_dossier_version" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "trace_dossier_version";

CREATE POLICY farmchain_select ON "trace_dossier_version" FOR SELECT TO farmchain_api USING (EXISTS(SELECT 1 FROM trace_dossier d WHERE d.dossier_id=trace_dossier_version.dossier_id));

DROP POLICY IF EXISTS farmchain_insert ON "trace_dossier_version";

CREATE POLICY farmchain_insert ON "trace_dossier_version" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('PACKER','QA') AND EXISTS(SELECT 1 FROM trace_dossier d WHERE d.dossier_id=trace_dossier_version.dossier_id AND farmchain_private.can_lot(d.lot_id)));

DROP POLICY IF EXISTS farmchain_update ON "trace_dossier_version";

CREATE POLICY farmchain_update ON "trace_dossier_version" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "trace_dossier_version";

CREATE POLICY farmchain_delete ON "trace_dossier_version" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "trace_dossier_version" TO farmchain_api;

ALTER TABLE "dossier_translation" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "dossier_translation" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "dossier_translation" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "dossier_translation" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "dossier_translation" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "dossier_translation";

CREATE POLICY farmchain_select ON "dossier_translation" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "dossier_translation";

CREATE POLICY farmchain_insert ON "dossier_translation" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "dossier_translation";

CREATE POLICY farmchain_update ON "dossier_translation" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "dossier_translation";

CREATE POLICY farmchain_delete ON "dossier_translation" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "dossier_translation" TO farmchain_api;

ALTER TABLE "qa_inspection" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "qa_inspection" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "qa_inspection" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "qa_inspection" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "qa_inspection" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "qa_inspection";

CREATE POLICY farmchain_select ON "qa_inspection" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR (qa_org_id=farmchain_private.org_id() AND farmchain_private.has_role('QA')) OR (farmchain_private.has_role('PACKER') AND farmchain_private.can_lot(lot_id)));

DROP POLICY IF EXISTS farmchain_insert ON "qa_inspection";

CREATE POLICY farmchain_insert ON "qa_inspection" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.role_code() IN ('PACKER','QA') AND farmchain_private.can_lot(lot_id)));

DROP POLICY IF EXISTS farmchain_update ON "qa_inspection";

CREATE POLICY farmchain_update ON "qa_inspection" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR (qa_org_id=farmchain_private.org_id() AND farmchain_private.has_role('QA'))) WITH CHECK (farmchain_private.role_code()='ADMIN' OR (qa_org_id=farmchain_private.org_id() AND farmchain_private.has_role('QA')));

DROP POLICY IF EXISTS farmchain_delete ON "qa_inspection";

CREATE POLICY farmchain_delete ON "qa_inspection" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "qa_inspection" TO farmchain_api;

ALTER TABLE "qa_review" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "qa_review" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "qa_review" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "qa_review" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "qa_review" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "qa_review";

CREATE POLICY farmchain_select ON "qa_review" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "qa_review";

CREATE POLICY farmchain_insert ON "qa_review" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('QA','ADMIN','PACKER'));

DROP POLICY IF EXISTS farmchain_update ON "qa_review";

CREATE POLICY farmchain_update ON "qa_review" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "qa_review";

CREATE POLICY farmchain_delete ON "qa_review" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "qa_review" TO farmchain_api;

ALTER TABLE "blockchain_evidence" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "blockchain_evidence" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "blockchain_evidence" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "blockchain_evidence" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "blockchain_evidence" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "blockchain_evidence";

CREATE POLICY farmchain_select ON "blockchain_evidence" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "blockchain_evidence";

CREATE POLICY farmchain_insert ON "blockchain_evidence" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('QA','ADMIN','PACKER'));

DROP POLICY IF EXISTS farmchain_update ON "blockchain_evidence";

CREATE POLICY farmchain_update ON "blockchain_evidence" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "blockchain_evidence";

CREATE POLICY farmchain_delete ON "blockchain_evidence" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "blockchain_evidence" TO farmchain_api;

ALTER TABLE "qa_check_result" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "qa_check_result" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "qa_check_result" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "qa_check_result" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "qa_check_result" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "qa_check_result";

CREATE POLICY farmchain_select ON "qa_check_result" FOR SELECT TO farmchain_api USING (true);

DROP POLICY IF EXISTS farmchain_insert ON "qa_check_result";

CREATE POLICY farmchain_insert ON "qa_check_result" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('QA','ADMIN','PACKER'));

DROP POLICY IF EXISTS farmchain_update ON "qa_check_result";

CREATE POLICY farmchain_update ON "qa_check_result" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "qa_check_result";

CREATE POLICY farmchain_delete ON "qa_check_result" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "qa_check_result" TO farmchain_api;

ALTER TABLE "qa_inspection_report" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "qa_inspection_report" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "qa_inspection_report" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "qa_inspection_report" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "qa_inspection_report" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "qa_inspection_report";

CREATE POLICY farmchain_select ON "qa_inspection_report" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR qa_org_id=farmchain_private.org_id() OR farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "qa_inspection_report";

CREATE POLICY farmchain_insert ON "qa_inspection_report" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.has_role('QA') AND qa_org_id=farmchain_private.org_id() AND farmchain_private.can_lot(lot_id)));

DROP POLICY IF EXISTS farmchain_update ON "qa_inspection_report";

CREATE POLICY farmchain_update ON "qa_inspection_report" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "qa_inspection_report";

CREATE POLICY farmchain_delete ON "qa_inspection_report" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "qa_inspection_report" TO farmchain_api;

ALTER TABLE "qa_rejection" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "qa_rejection" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "qa_rejection" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "qa_rejection" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "qa_rejection" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "qa_rejection";

CREATE POLICY farmchain_select ON "qa_rejection" FOR SELECT TO farmchain_api USING (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN'));

DROP POLICY IF EXISTS farmchain_insert ON "qa_rejection";

CREATE POLICY farmchain_insert ON "qa_rejection" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.has_role('QA'));

DROP POLICY IF EXISTS farmchain_update ON "qa_rejection";

CREATE POLICY farmchain_update ON "qa_rejection" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "qa_rejection";

CREATE POLICY farmchain_delete ON "qa_rejection" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "qa_rejection" TO farmchain_api;

ALTER TABLE "blockchain_tx_attempt" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "blockchain_tx_attempt" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "blockchain_tx_attempt" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "blockchain_tx_attempt" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "blockchain_tx_attempt" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "blockchain_tx_attempt";

CREATE POLICY farmchain_select ON "blockchain_tx_attempt" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "blockchain_tx_attempt";

CREATE POLICY farmchain_insert ON "blockchain_tx_attempt" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "blockchain_tx_attempt";

CREATE POLICY farmchain_update ON "blockchain_tx_attempt" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "blockchain_tx_attempt";

CREATE POLICY farmchain_delete ON "blockchain_tx_attempt" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "blockchain_tx_attempt" TO farmchain_api;

ALTER TABLE "qa_remediation" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "qa_remediation" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "qa_remediation" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "qa_remediation" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "qa_remediation" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "qa_remediation";

CREATE POLICY farmchain_select ON "qa_remediation" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "qa_remediation";

CREATE POLICY farmchain_insert ON "qa_remediation" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "qa_remediation";

CREATE POLICY farmchain_update ON "qa_remediation" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "qa_remediation";

CREATE POLICY farmchain_delete ON "qa_remediation" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "qa_remediation" TO farmchain_api;

ALTER TABLE "qr_code" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "qr_code" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "qr_code" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "qr_code" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "qr_code" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "qr_code";

CREATE POLICY farmchain_select ON "qr_code" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "qr_code";

CREATE POLICY farmchain_insert ON "qr_code" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "qr_code";

CREATE POLICY farmchain_update ON "qr_code" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "qr_code";

CREATE POLICY farmchain_delete ON "qr_code" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "qr_code" TO farmchain_api;

ALTER TABLE "verification_status_event" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "verification_status_event" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "verification_status_event" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "verification_status_event" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "verification_status_event" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "verification_status_event";

CREATE POLICY farmchain_select ON "verification_status_event" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "verification_status_event";

CREATE POLICY farmchain_insert ON "verification_status_event" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "verification_status_event";

CREATE POLICY farmchain_update ON "verification_status_event" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "verification_status_event";

CREATE POLICY farmchain_delete ON "verification_status_event" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "verification_status_event" TO farmchain_api;

ALTER TABLE "consumer_feedback" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "consumer_feedback" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "consumer_feedback" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "consumer_feedback" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "consumer_feedback" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "consumer_feedback";

CREATE POLICY farmchain_select ON "consumer_feedback" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR submitted_by=farmchain_private.uid() OR (farmchain_private.has_role('QA') AND assigned_org_id=farmchain_private.org_id()) OR tracking_digest=nullif(current_setting('farmchain.feedback_digest',true),''));

DROP POLICY IF EXISTS farmchain_insert ON "consumer_feedback";

CREATE POLICY farmchain_insert ON "consumer_feedback" FOR INSERT TO farmchain_api WITH CHECK (true);

DROP POLICY IF EXISTS farmchain_update ON "consumer_feedback";

CREATE POLICY farmchain_update ON "consumer_feedback" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR (farmchain_private.has_role('QA') AND assigned_org_id=farmchain_private.org_id())) WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.has_role('QA') AND assigned_org_id=farmchain_private.org_id()));

DROP POLICY IF EXISTS farmchain_delete ON "consumer_feedback";

CREATE POLICY farmchain_delete ON "consumer_feedback" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "consumer_feedback" TO farmchain_api;

ALTER TABLE "lot_alert_subscription" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "lot_alert_subscription" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "lot_alert_subscription" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "lot_alert_subscription" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "lot_alert_subscription" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "lot_alert_subscription";

CREATE POLICY farmchain_select ON "lot_alert_subscription" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "lot_alert_subscription";

CREATE POLICY farmchain_insert ON "lot_alert_subscription" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "lot_alert_subscription";

CREATE POLICY farmchain_update ON "lot_alert_subscription" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "lot_alert_subscription";

CREATE POLICY farmchain_delete ON "lot_alert_subscription" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "lot_alert_subscription" TO farmchain_api;

ALTER TABLE "quality_alert" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "quality_alert" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "quality_alert" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "quality_alert" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "quality_alert" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "quality_alert";

CREATE POLICY farmchain_select ON "quality_alert" FOR SELECT TO farmchain_api USING (farmchain_private.can_lot(lot_id) OR farmchain_private.public_lot(lot_id));

DROP POLICY IF EXISTS farmchain_insert ON "quality_alert";

CREATE POLICY farmchain_insert ON "quality_alert" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_update ON "quality_alert";

CREATE POLICY farmchain_update ON "quality_alert" FOR UPDATE TO farmchain_api USING (farmchain_private.can_lot(lot_id)) WITH CHECK (farmchain_private.can_lot(lot_id));

DROP POLICY IF EXISTS farmchain_delete ON "quality_alert";

CREATE POLICY farmchain_delete ON "quality_alert" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "quality_alert" TO farmchain_api;

ALTER TABLE "feedback_attachment" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "feedback_attachment" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "feedback_attachment" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "feedback_attachment" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "feedback_attachment" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "feedback_attachment";

CREATE POLICY farmchain_select ON "feedback_attachment" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "feedback_attachment";

CREATE POLICY farmchain_insert ON "feedback_attachment" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "feedback_attachment";

CREATE POLICY farmchain_update ON "feedback_attachment" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "feedback_attachment";

CREATE POLICY farmchain_delete ON "feedback_attachment" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "feedback_attachment" TO farmchain_api;

ALTER TABLE "feedback_status_change" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "feedback_status_change" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "feedback_status_change" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "feedback_status_change" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "feedback_status_change" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "feedback_status_change";

CREATE POLICY farmchain_select ON "feedback_status_change" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN' OR EXISTS(SELECT 1 FROM consumer_feedback f WHERE f.feedback_id=feedback_status_change.feedback_id AND (f.submitted_by=farmchain_private.uid() OR (farmchain_private.has_role('QA') AND f.assigned_org_id=farmchain_private.org_id()))));

DROP POLICY IF EXISTS farmchain_insert ON "feedback_status_change";

CREATE POLICY farmchain_insert ON "feedback_status_change" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN' OR (farmchain_private.has_role('QA') AND EXISTS(SELECT 1 FROM consumer_feedback f WHERE f.feedback_id=feedback_status_change.feedback_id AND f.assigned_org_id=farmchain_private.org_id())));

DROP POLICY IF EXISTS farmchain_update ON "feedback_status_change";

CREATE POLICY farmchain_update ON "feedback_status_change" FOR UPDATE TO farmchain_api USING (false) WITH CHECK (false);

DROP POLICY IF EXISTS farmchain_delete ON "feedback_status_change";

CREATE POLICY farmchain_delete ON "feedback_status_change" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "feedback_status_change" TO farmchain_api;

ALTER TABLE "notification" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "notification" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "notification" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "notification" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "notification" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "notification";

CREATE POLICY farmchain_select ON "notification" FOR SELECT TO farmchain_api USING (recipient_user_id=farmchain_private.uid());

DROP POLICY IF EXISTS farmchain_insert ON "notification";

CREATE POLICY farmchain_insert ON "notification" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code() IN ('FARMER','PACKER','QA','ADMIN') OR (notification_type='CONSUMER_FEEDBACK' AND feedback_id=nullif(current_setting('farmchain.feedback_new_id',true),'')));

DROP POLICY IF EXISTS farmchain_update ON "notification";

CREATE POLICY farmchain_update ON "notification" FOR UPDATE TO farmchain_api USING (recipient_user_id=farmchain_private.uid()) WITH CHECK (recipient_user_id=farmchain_private.uid());

DROP POLICY IF EXISTS farmchain_delete ON "notification";

CREATE POLICY farmchain_delete ON "notification" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "notification" TO farmchain_api;

ALTER TABLE "quality_alert_delivery" ENABLE ROW LEVEL SECURITY;

ALTER TABLE "quality_alert_delivery" FORCE ROW LEVEL SECURITY;

REVOKE ALL ON "quality_alert_delivery" FROM PUBLIC;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON "quality_alert_delivery" FROM anon; END IF; END $$;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON "quality_alert_delivery" FROM authenticated; END IF; END $$;

DROP POLICY IF EXISTS farmchain_select ON "quality_alert_delivery";

CREATE POLICY farmchain_select ON "quality_alert_delivery" FOR SELECT TO farmchain_api USING (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_insert ON "quality_alert_delivery";

CREATE POLICY farmchain_insert ON "quality_alert_delivery" FOR INSERT TO farmchain_api WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_update ON "quality_alert_delivery";

CREATE POLICY farmchain_update ON "quality_alert_delivery" FOR UPDATE TO farmchain_api USING (farmchain_private.role_code()='ADMIN') WITH CHECK (farmchain_private.role_code()='ADMIN');

DROP POLICY IF EXISTS farmchain_delete ON "quality_alert_delivery";

CREATE POLICY farmchain_delete ON "quality_alert_delivery" FOR DELETE TO farmchain_api USING (false);

GRANT SELECT, INSERT, UPDATE, DELETE ON "quality_alert_delivery" TO farmchain_api;
