CREATE TABLE organization (
	organization_id VARCHAR(64) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	org_type VARCHAR(255) NOT NULL, 
	address TEXT, 
	phone VARCHAR(255), 
	email VARCHAR(191), 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_organization PRIMARY KEY (organization_id)
);

CREATE INDEX ix_organization_created_at ON organization (created_at);

CREATE INDEX ix_organization_status ON organization (status);

CREATE TABLE crop_type (
	crop_type_id VARCHAR(64) NOT NULL, 
	crop_name VARCHAR(255) NOT NULL, 
	variety VARCHAR(255) NOT NULL, 
	description TEXT NOT NULL, 
	status VARCHAR(24) DEFAULT 'ACTIVE' NOT NULL, 
	CONSTRAINT pk_crop_type PRIMARY KEY (crop_type_id), 
	CONSTRAINT uq_crop_type_crop_name UNIQUE (crop_name)
);

CREATE TABLE unit_of_measure (
	uom_id VARCHAR(64) NOT NULL, 
	uom_code VARCHAR(96) NOT NULL, 
	uom_name VARCHAR(255) NOT NULL, 
	dimension VARCHAR(255) NOT NULL, 
	status VARCHAR(24) DEFAULT 'ACTIVE' NOT NULL, 
	CONSTRAINT pk_unit_of_measure PRIMARY KEY (uom_id), 
	CONSTRAINT uq_unit_of_measure_uom_code UNIQUE (uom_code)
);

CREATE TABLE role (
	role_id VARCHAR(64) NOT NULL, 
	role_code VARCHAR(96) NOT NULL, 
	role_name VARCHAR(255) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	CONSTRAINT pk_role PRIMARY KEY (role_id), 
	CONSTRAINT uq_role_role_code UNIQUE (role_code)
);

CREATE INDEX ix_role_status ON role (status);

CREATE TABLE permission (
	permission_id VARCHAR(64) NOT NULL, 
	resource_code VARCHAR(96) NOT NULL, 
	action_code VARCHAR(96) NOT NULL, 
	description TEXT NOT NULL, 
	CONSTRAINT pk_permission PRIMARY KEY (permission_id), 
	CONSTRAINT uq_permission_resource_action UNIQUE (resource_code, action_code)
);

CREATE TABLE smart_contract (
	contract_id VARCHAR(64) NOT NULL, 
	contract_name VARCHAR(255) NOT NULL, 
	description TEXT NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	CONSTRAINT pk_smart_contract PRIMARY KEY (contract_id), 
	CONSTRAINT uq_smart_contract_contract_name UNIQUE (contract_name)
);

CREATE INDEX ix_smart_contract_status ON smart_contract (status);

CREATE TABLE schema_migration (
	version VARCHAR(64) NOT NULL, 
	description VARCHAR(255) NOT NULL, 
	applied_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_schema_migration PRIMARY KEY (version)
);

CREATE TABLE province_boundary (
	code VARCHAR(2) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	geometry_json JSON, 
	source_url VARCHAR(1000), 
	license VARCHAR(255), 
	imported_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_province_boundary PRIMARY KEY (code)
);

CREATE TABLE chain_outbox (
	event_id VARCHAR(64) NOT NULL, 
	entity_id VARCHAR(64) NOT NULL, 
	source_type VARCHAR(64) NOT NULL, 
	source_id VARCHAR(64) NOT NULL, 
	event_type VARCHAR(80) NOT NULL, 
	payload_json JSON NOT NULL, 
	payload_hash VARCHAR(64) NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	attempts INTEGER NOT NULL, 
	chain_id INTEGER, 
	contract_address VARCHAR(42), 
	signer VARCHAR(42), 
	nonce INTEGER, 
	raw_transaction VARCHAR(8000), 
	tx_hash VARCHAR(66), 
	block_number INTEGER, 
	block_hash VARCHAR(66), 
	last_error VARCHAR(255), 
	next_attempt_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	confirmed_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_chain_outbox PRIMARY KEY (event_id), 
	CONSTRAINT uq_chain_outbox_source_type UNIQUE (source_type, source_id, event_type), 
	CONSTRAINT uq_chain_outbox_chain_id UNIQUE (chain_id, signer, nonce)
);

CREATE INDEX ix_chain_outbox_status ON chain_outbox (status);

CREATE INDEX ix_chain_outbox_entity_id ON chain_outbox (entity_id);

CREATE TABLE api_rate_bucket (
	bucket_key VARCHAR(64) NOT NULL, 
	"window" INTEGER NOT NULL, 
	count INTEGER NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_api_rate_bucket PRIMARY KEY (bucket_key, "window")
);

CREATE TABLE ai_response_cache (
	cache_key VARCHAR(64) NOT NULL, 
	response_json JSON NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_ai_response_cache PRIMARY KEY (cache_key)
);

CREATE TABLE ai_usage (
	usage_id VARCHAR(64) NOT NULL, 
	actor_id VARCHAR(64) NOT NULL, 
	tokens INTEGER NOT NULL, 
	provider VARCHAR(24) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_ai_usage PRIMARY KEY (usage_id)
);

CREATE INDEX ix_ai_usage_created_at ON ai_usage (created_at);

CREATE INDEX ix_ai_usage_actor_id ON ai_usage (actor_id);

CREATE TABLE user_account (
	user_id VARCHAR(64) NOT NULL, 
	organization_id VARCHAR(64) NOT NULL, 
	role_id VARCHAR(64) NOT NULL, 
	full_name VARCHAR(255) NOT NULL, 
	email VARCHAR(191), 
	password_hash VARCHAR(191) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE, 
	password_changed_at TIMESTAMP WITH TIME ZONE, 
	locked_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_user_account PRIMARY KEY (user_id), 
	CONSTRAINT fk_user_account_organization_id_organization FOREIGN KEY(organization_id) REFERENCES organization (organization_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_user_account_role_id_role FOREIGN KEY(role_id) REFERENCES role (role_id) ON DELETE RESTRICT, 
	CONSTRAINT uq_user_account_email UNIQUE (email)
);

CREATE INDEX ix_user_account_organization_id ON user_account (organization_id);

CREATE INDEX ix_user_account_created_at ON user_account (created_at);

CREATE INDEX ix_user_account_role_id ON user_account (role_id);

CREATE INDEX ix_user_account_status ON user_account (status);

CREATE TABLE facility_unit (
	unit_id VARCHAR(64) NOT NULL, 
	organization_id VARCHAR(64) NOT NULL, 
	unit_name VARCHAR(255) NOT NULL, 
	unit_type VARCHAR(255) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	CONSTRAINT pk_facility_unit PRIMARY KEY (unit_id), 
	CONSTRAINT fk_facility_unit_organization_id_organization FOREIGN KEY(organization_id) REFERENCES organization (organization_id) ON DELETE RESTRICT
);

CREATE INDEX ix_facility_unit_status ON facility_unit (status);

CREATE INDEX ix_facility_unit_organization_id ON facility_unit (organization_id);

CREATE TABLE planting_area (
	area_id VARCHAR(64) NOT NULL, 
	organization_id VARCHAR(64) NOT NULL, 
	crop_type_id VARCHAR(64) NOT NULL, 
	area_uom_id VARCHAR(64) NOT NULL, 
	area_name VARCHAR(255) NOT NULL, 
	area_size NUMERIC(18, 8) NOT NULL, 
	boundary_geojson JSON, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	province_code VARCHAR(2), 
	commune VARCHAR(255), 
	record_version INTEGER DEFAULT '1' NOT NULL, 
	CONSTRAINT pk_planting_area PRIMARY KEY (area_id), 
	CONSTRAINT fk_planting_area_organization_id_organization FOREIGN KEY(organization_id) REFERENCES organization (organization_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_planting_area_crop_type_id_crop_type FOREIGN KEY(crop_type_id) REFERENCES crop_type (crop_type_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_planting_area_area_uom_id_unit_of_measure FOREIGN KEY(area_uom_id) REFERENCES unit_of_measure (uom_id) ON DELETE RESTRICT
);

CREATE INDEX ix_planting_area_province_code ON planting_area (province_code);

CREATE INDEX ix_planting_area_crop_type_id ON planting_area (crop_type_id);

CREATE INDEX ix_planting_area_created_at ON planting_area (created_at);

CREATE INDEX ix_planting_area_area_uom_id ON planting_area (area_uom_id);

CREATE INDEX ix_planting_area_status ON planting_area (status);

CREATE INDEX ix_planting_area_organization_id ON planting_area (organization_id);

CREATE TABLE smart_contract_version (
	contract_version_id VARCHAR(64) NOT NULL, 
	contract_id VARCHAR(64) NOT NULL, 
	version_no INTEGER NOT NULL, 
	abi_json JSON NOT NULL, 
	bytecode_hash TEXT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_smart_contract_version PRIMARY KEY (contract_version_id), 
	CONSTRAINT fk_smart_contract_version_contract_id_smart_contract FOREIGN KEY(contract_id) REFERENCES smart_contract (contract_id) ON DELETE RESTRICT
);

CREATE INDEX ix_smart_contract_version_contract_id ON smart_contract_version (contract_id);

CREATE INDEX ix_smart_contract_version_created_at ON smart_contract_version (created_at);

CREATE TABLE personnel (
	personnel_id VARCHAR(64) NOT NULL, 
	organization_id VARCHAR(64) NOT NULL, 
	user_id VARCHAR(64), 
	full_name VARCHAR(255) NOT NULL, 
	employee_code VARCHAR(96) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	CONSTRAINT pk_personnel PRIMARY KEY (personnel_id), 
	CONSTRAINT fk_personnel_organization_id_organization FOREIGN KEY(organization_id) REFERENCES organization (organization_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_personnel_user_id_user_account FOREIGN KEY(user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX ix_personnel_user_id ON personnel (user_id);

CREATE INDEX ix_personnel_organization_id ON personnel (organization_id);

CREATE INDEX ix_personnel_status ON personnel (status);

CREATE TABLE crop_season (
	season_id VARCHAR(64) NOT NULL, 
	area_id VARCHAR(64) NOT NULL, 
	season_name VARCHAR(255) NOT NULL, 
	start_date DATE NOT NULL, 
	end_date DATE, 
	status VARCHAR(255) NOT NULL, 
	variety VARCHAR(255), 
	actual_area_ha NUMERIC(16, 6), 
	expected_harvest_date DATE, 
	expected_yield_kg NUMERIC(16, 3), 
	record_version INTEGER DEFAULT '1' NOT NULL, 
	CONSTRAINT pk_crop_season PRIMARY KEY (season_id), 
	CONSTRAINT fk_crop_season_area_id_planting_area FOREIGN KEY(area_id) REFERENCES planting_area (area_id) ON DELETE RESTRICT
);

CREATE INDEX ix_crop_season_area_id ON crop_season (area_id);

CREATE INDEX ix_crop_season_status ON crop_season (status);

CREATE TABLE file_asset (
	file_id VARCHAR(64) NOT NULL, 
	uploaded_by_user_id VARCHAR(64), 
	file_name VARCHAR(255) NOT NULL, 
	storage_url VARCHAR(512) NOT NULL, 
	mime_type VARCHAR(255) NOT NULL, 
	file_size INTEGER NOT NULL, 
	checksum VARCHAR(255) NOT NULL, 
	uploaded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	organization_id VARCHAR(64), 
	CONSTRAINT pk_file_asset PRIMARY KEY (file_id), 
	CONSTRAINT fk_file_asset_uploaded_by_user_id_user_account FOREIGN KEY(uploaded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_file_asset_organization_id_organization FOREIGN KEY(organization_id) REFERENCES organization (organization_id)
);

CREATE INDEX ix_file_asset_organization_id ON file_asset (organization_id);

CREATE INDEX ix_file_asset_uploaded_by_user_id ON file_asset (uploaded_by_user_id);

CREATE TABLE planting_incident (
	incident_id VARCHAR(64) NOT NULL, 
	area_id VARCHAR(64) NOT NULL, 
	recorded_by_user_id VARCHAR(64), 
	incident_type VARCHAR(255) NOT NULL, 
	description TEXT NOT NULL, 
	yield_impact VARCHAR(255), 
	quality_impact VARCHAR(255), 
	occurred_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_planting_incident PRIMARY KEY (incident_id), 
	CONSTRAINT fk_planting_incident_area_id_planting_area FOREIGN KEY(area_id) REFERENCES planting_area (area_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_planting_incident_recorded_by_user_id_user_account FOREIGN KEY(recorded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_planting_incident_area_id ON planting_incident (area_id);

CREATE INDEX ix_planting_incident_recorded_by_user_id ON planting_incident (recorded_by_user_id);

CREATE TABLE lot_transformation (
	transformation_id VARCHAR(64) NOT NULL, 
	performed_by_user_id VARCHAR(64), 
	transformation_type VARCHAR(255) NOT NULL, 
	performed_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	note TEXT, 
	loss_kg NUMERIC(16, 3) DEFAULT '0' NOT NULL, 
	byproduct_kg NUMERIC(16, 3) DEFAULT '0' NOT NULL, 
	byproduct_note VARCHAR(1000), 
	CONSTRAINT pk_lot_transformation PRIMARY KEY (transformation_id), 
	CONSTRAINT fk_lot_transformation_performed_by_user_id_user_account FOREIGN KEY(performed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lot_transformation_performed_by_user_id ON lot_transformation (performed_by_user_id);

CREATE TABLE audit_log (
	audit_id VARCHAR(64) NOT NULL, 
	actor_user_id VARCHAR(64), 
	actor_role_snapshot TEXT NOT NULL, 
	action_type VARCHAR(255) NOT NULL, 
	entity_type VARCHAR(255) NOT NULL, 
	record_id VARCHAR(64) NOT NULL, 
	old_value_json JSON, 
	new_value_json JSON, 
	reason TEXT, 
	event_category VARCHAR(255) NOT NULL, 
	outcome VARCHAR(255) NOT NULL, 
	source_ip VARCHAR(255), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_audit_log PRIMARY KEY (audit_id), 
	CONSTRAINT fk_audit_log_actor_user_id_user_account FOREIGN KEY(actor_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_audit_log_created_at ON audit_log (created_at);

CREATE INDEX ix_audit_log_actor_user_id ON audit_log (actor_user_id);

CREATE TABLE qa_checklist (
	checklist_id VARCHAR(64) NOT NULL, 
	crop_type_id VARCHAR(64) NOT NULL, 
	created_by_user_id VARCHAR(64) NOT NULL, 
	version_no INTEGER NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	activated_at TIMESTAMP WITH TIME ZONE, 
	organization_id VARCHAR(64), 
	standard_name VARCHAR(255), 
	standard_source VARCHAR(1000), 
	CONSTRAINT pk_qa_checklist PRIMARY KEY (checklist_id), 
	CONSTRAINT fk_qa_checklist_crop_type_id_crop_type FOREIGN KEY(crop_type_id) REFERENCES crop_type (crop_type_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qa_checklist_created_by_user_id_user_account FOREIGN KEY(created_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qa_checklist_organization_id_organization FOREIGN KEY(organization_id) REFERENCES organization (organization_id)
);

CREATE INDEX ix_qa_checklist_crop_type_id ON qa_checklist (crop_type_id);

CREATE INDEX ix_qa_checklist_status ON qa_checklist (status);

CREATE INDEX ix_qa_checklist_created_by_user_id ON qa_checklist (created_by_user_id);

CREATE INDEX ix_qa_checklist_created_at ON qa_checklist (created_at);

CREATE TABLE gs1_product (
	product_id VARCHAR(64) NOT NULL, 
	crop_type_id VARCHAR(64) NOT NULL, 
	configured_by_user_id VARCHAR(64) NOT NULL, 
	gtin VARCHAR(96) NOT NULL, 
	product_name VARCHAR(255) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	CONSTRAINT pk_gs1_product PRIMARY KEY (product_id), 
	CONSTRAINT fk_gs1_product_crop_type_id_crop_type FOREIGN KEY(crop_type_id) REFERENCES crop_type (crop_type_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_gs1_product_configured_by_user_id_user_account FOREIGN KEY(configured_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT uq_gs1_product_gtin UNIQUE (gtin)
);

CREATE INDEX ix_gs1_product_crop_type_id ON gs1_product (crop_type_id);

CREATE INDEX ix_gs1_product_configured_by_user_id ON gs1_product (configured_by_user_id);

CREATE INDEX ix_gs1_product_status ON gs1_product (status);

CREATE TABLE gs1_config (
	config_id VARCHAR(64) NOT NULL, 
	configured_by_user_id VARCHAR(64) NOT NULL, 
	resolver_domain VARCHAR(255) NOT NULL, 
	batch_rule VARCHAR(255) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_gs1_config PRIMARY KEY (config_id), 
	CONSTRAINT fk_gs1_config_configured_by_user_id_user_account FOREIGN KEY(configured_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_gs1_config_configured_by_user_id ON gs1_config (configured_by_user_id);

CREATE INDEX ix_gs1_config_status ON gs1_config (status);

CREATE INDEX ix_gs1_config_created_at ON gs1_config (created_at);

CREATE TABLE public_field_rule (
	rule_id VARCHAR(64) NOT NULL, 
	updated_by_user_id VARCHAR(64) NOT NULL, 
	entity_type VARCHAR(255) NOT NULL, 
	field_path VARCHAR(255) NOT NULL, 
	is_public BOOLEAN NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_public_field_rule PRIMARY KEY (rule_id), 
	CONSTRAINT fk_public_field_rule_updated_by_user_id_user_account FOREIGN KEY(updated_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_public_field_rule_updated_at ON public_field_rule (updated_at);

CREATE INDEX ix_public_field_rule_updated_by_user_id ON public_field_rule (updated_by_user_id);

CREATE TABLE user_mfa_factor (
	factor_id VARCHAR(64) NOT NULL, 
	user_id VARCHAR(64) NOT NULL, 
	factor_type VARCHAR(255) NOT NULL, 
	secret_ref VARCHAR(512) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	confirmed_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_user_mfa_factor PRIMARY KEY (factor_id), 
	CONSTRAINT fk_user_mfa_factor_user_id_user_account FOREIGN KEY(user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_user_mfa_factor_user_id ON user_mfa_factor (user_id);

CREATE INDEX ix_user_mfa_factor_status ON user_mfa_factor (status);

CREATE INDEX ix_user_mfa_factor_created_at ON user_mfa_factor (created_at);

CREATE TABLE role_permission (
	role_id VARCHAR(64) NOT NULL, 
	permission_id VARCHAR(64) NOT NULL, 
	granted_by_user_id VARCHAR(64) NOT NULL, 
	granted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_role_permission PRIMARY KEY (role_id, permission_id), 
	CONSTRAINT fk_role_permission_role_id_role FOREIGN KEY(role_id) REFERENCES role (role_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_role_permission_permission_id_permission FOREIGN KEY(permission_id) REFERENCES permission (permission_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_role_permission_granted_by_user_id_user_account FOREIGN KEY(granted_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_role_permission_granted_by_user_id ON role_permission (granted_by_user_id);

CREATE TABLE agricultural_input (
	input_id VARCHAR(64) NOT NULL, 
	updated_by_user_id VARCHAR(64) NOT NULL, 
	input_type VARCHAR(255) NOT NULL, 
	input_name VARCHAR(255) NOT NULL, 
	registration_code VARCHAR(96) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_agricultural_input PRIMARY KEY (input_id), 
	CONSTRAINT fk_agricultural_input_updated_by_user_id_user_account FOREIGN KEY(updated_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_agricultural_input_updated_at ON agricultural_input (updated_at);

CREATE INDEX ix_agricultural_input_updated_by_user_id ON agricultural_input (updated_by_user_id);

CREATE INDEX ix_agricultural_input_status ON agricultural_input (status);

CREATE TABLE besu_node (
	node_id VARCHAR(64) NOT NULL, 
	configured_by_user_id VARCHAR(64) NOT NULL, 
	chain_id INTEGER NOT NULL, 
	node_name VARCHAR(255) NOT NULL, 
	rpc_endpoint VARCHAR(512) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	CONSTRAINT pk_besu_node PRIMARY KEY (node_id), 
	CONSTRAINT fk_besu_node_configured_by_user_id_user_account FOREIGN KEY(configured_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_besu_node_status ON besu_node (status);

CREATE INDEX ix_besu_node_configured_by_user_id ON besu_node (configured_by_user_id);

CREATE TABLE llm_config (
	llm_config_id VARCHAR(64) NOT NULL, 
	configured_by_user_id VARCHAR(64) NOT NULL, 
	endpoint VARCHAR(512) NOT NULL, 
	secret_ref VARCHAR(512) NOT NULL, 
	model_name VARCHAR(255) NOT NULL, 
	timeout_seconds INTEGER NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	last_test_at TIMESTAMP WITH TIME ZONE, 
	last_test_status VARCHAR(255), 
	CONSTRAINT pk_llm_config PRIMARY KEY (llm_config_id), 
	CONSTRAINT fk_llm_config_configured_by_user_id_user_account FOREIGN KEY(configured_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_llm_config_configured_by_user_id ON llm_config (configured_by_user_id);

CREATE INDEX ix_llm_config_created_at ON llm_config (created_at);

CREATE INDEX ix_llm_config_status ON llm_config (status);

CREATE TABLE contract_deployment (
	deployment_id VARCHAR(64) NOT NULL, 
	contract_version_id VARCHAR(64) NOT NULL, 
	deployed_by_user_id VARCHAR(64) NOT NULL, 
	chain_id INTEGER NOT NULL, 
	contract_address TEXT, 
	deployment_tx_hash VARCHAR(191), 
	status VARCHAR(255) NOT NULL, 
	deployed_at TIMESTAMP WITH TIME ZONE, 
	retired_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_contract_deployment PRIMARY KEY (deployment_id), 
	CONSTRAINT fk_contract_deployment_contract_version_id_smart_contra_c7d4 FOREIGN KEY(contract_version_id) REFERENCES smart_contract_version (contract_version_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_contract_deployment_deployed_by_user_id_user_account FOREIGN KEY(deployed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_contract_deployment_deployed_by_user_id ON contract_deployment (deployed_by_user_id);

CREATE INDEX ix_contract_deployment_status ON contract_deployment (status);

CREATE INDEX ix_contract_deployment_contract_version_id ON contract_deployment (contract_version_id);

CREATE TABLE auth_session (
	token VARCHAR(96) NOT NULL, 
	user_id VARCHAR(64) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_auth_session PRIMARY KEY (token), 
	CONSTRAINT fk_auth_session_user_id_user_account FOREIGN KEY(user_id) REFERENCES user_account (user_id) ON DELETE CASCADE
);

CREATE INDEX ix_auth_session_user_id ON auth_session (user_id);

CREATE INDEX ix_auth_session_expires_at ON auth_session (expires_at);

CREATE TABLE idempotency_request (
	request_id VARCHAR(64) NOT NULL, 
	user_id VARCHAR(64) NOT NULL, 
	operation VARCHAR(80) NOT NULL, 
	idempotency_key VARCHAR(96) NOT NULL, 
	resource_id VARCHAR(64) NOT NULL, 
	response_json JSON NOT NULL, 
	request_hash VARCHAR(64), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_idempotency_request PRIMARY KEY (request_id), 
	CONSTRAINT uq_idempotency_user_operation_key UNIQUE (user_id, operation, idempotency_key), 
	CONSTRAINT fk_idempotency_request_user_id_user_account FOREIGN KEY(user_id) REFERENCES user_account (user_id) ON DELETE CASCADE
);

CREATE TABLE control_config_version (
	config_key VARCHAR(80) NOT NULL, 
	version INTEGER NOT NULL, 
	payload_json JSON NOT NULL, 
	reason VARCHAR(2000) NOT NULL, 
	actor_id VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_control_config_version PRIMARY KEY (config_key, version), 
	CONSTRAINT fk_control_config_version_actor_id_user_account FOREIGN KEY(actor_id) REFERENCES user_account (user_id)
);

CREATE TABLE packaging_specification (
	spec_id VARCHAR(64) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	net_kg NUMERIC(16, 3) NOT NULL, 
	status VARCHAR(24) DEFAULT 'ACTIVE' NOT NULL, 
	created_by VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_packaging_specification PRIMARY KEY (spec_id), 
	CONSTRAINT ck_packaging_specification_spec_net_positive CHECK (net_kg > 0), 
	CONSTRAINT fk_packaging_specification_created_by_user_account FOREIGN KEY(created_by) REFERENCES user_account (user_id)
);

CREATE TABLE service_observation (
	observation_id VARCHAR(64) NOT NULL, 
	service VARCHAR(24) NOT NULL, 
	status VARCHAR(40) NOT NULL, 
	detail VARCHAR(1000) NOT NULL, 
	checked_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	actor_id VARCHAR(64), 
	CONSTRAINT pk_service_observation PRIMARY KEY (observation_id), 
	CONSTRAINT fk_service_observation_actor_id_user_account FOREIGN KEY(actor_id) REFERENCES user_account (user_id)
);

CREATE TABLE registry_event (
	event_id VARCHAR(64) NOT NULL, 
	entity_id VARCHAR(64) NOT NULL, 
	area_id VARCHAR(64) NOT NULL, 
	event_type VARCHAR(80) NOT NULL, 
	actor_id VARCHAR(64) NOT NULL, 
	payload_json JSON NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_registry_event PRIMARY KEY (event_id), 
	CONSTRAINT fk_registry_event_area_id_planting_area FOREIGN KEY(area_id) REFERENCES planting_area (area_id), 
	CONSTRAINT fk_registry_event_actor_id_user_account FOREIGN KEY(actor_id) REFERENCES user_account (user_id)
);

CREATE INDEX ix_registry_event_entity_id ON registry_event (entity_id);

CREATE TABLE cultivation_log (
	log_id VARCHAR(64) NOT NULL, 
	area_id VARCHAR(64) NOT NULL, 
	season_id VARCHAR(64), 
	created_by_user_id VARCHAR(64) NOT NULL, 
	copied_from_log_id VARCHAR(64), 
	log_date DATE NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_cultivation_log PRIMARY KEY (log_id), 
	CONSTRAINT fk_cultivation_log_area_id_planting_area FOREIGN KEY(area_id) REFERENCES planting_area (area_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_cultivation_log_season_id_crop_season FOREIGN KEY(season_id) REFERENCES crop_season (season_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_cultivation_log_created_by_user_id_user_account FOREIGN KEY(created_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_cultivation_log_copied_from_log_id_cultivation_log FOREIGN KEY(copied_from_log_id) REFERENCES cultivation_log (log_id) ON DELETE RESTRICT
);

CREATE INDEX ix_cultivation_log_area_id ON cultivation_log (area_id);

CREATE INDEX ix_cultivation_log_season_id ON cultivation_log (season_id);

CREATE INDEX ix_cultivation_log_updated_at ON cultivation_log (updated_at);

CREATE INDEX ix_cultivation_log_copied_from_log_id ON cultivation_log (copied_from_log_id);

CREATE INDEX ix_cultivation_log_created_by_user_id ON cultivation_log (created_by_user_id);

CREATE INDEX ix_cultivation_log_status ON cultivation_log (status);

CREATE INDEX ix_cultivation_log_created_at ON cultivation_log (created_at);

CREATE TABLE planting_incident_attachment (
	incident_id VARCHAR(64) NOT NULL, 
	file_id VARCHAR(64) NOT NULL, 
	caption VARCHAR(255), 
	CONSTRAINT pk_planting_incident_attachment PRIMARY KEY (incident_id, file_id), 
	CONSTRAINT fk_planting_incident_attachment_incident_id_planting_incident FOREIGN KEY(incident_id) REFERENCES planting_incident (incident_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_planting_incident_attachment_file_id_file_asset FOREIGN KEY(file_id) REFERENCES file_asset (file_id) ON DELETE RESTRICT
);

CREATE TABLE harvest_lot (
	lot_id VARCHAR(64) NOT NULL, 
	lot_code VARCHAR(96) NOT NULL, 
	area_id VARCHAR(64) NOT NULL, 
	season_id VARCHAR(64) NOT NULL, 
	created_by_user_id VARCHAR(64) NOT NULL, 
	uom_id VARCHAR(64), 
	harvest_date DATE NOT NULL, 
	harvest_quantity NUMERIC(16, 3) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	record_version INTEGER NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	packaging_spec_id VARCHAR(64), 
	storage_location VARCHAR(255), 
	quality_grade VARCHAR(100), 
	packaging_json JSON, 
	initial_quality VARCHAR(255), 
	harvest_notes VARCHAR(2000), 
	custodian_org_id VARCHAR(64), 
	qa_org_id VARCHAR(64), 
	available_kg NUMERIC(16, 3), 
	kind VARCHAR(16) DEFAULT 'HARVEST' NOT NULL, 
	CONSTRAINT pk_harvest_lot PRIMARY KEY (lot_id), 
	CONSTRAINT uq_harvest_lot_lot_code UNIQUE (lot_code), 
	CONSTRAINT fk_harvest_lot_area_id_planting_area FOREIGN KEY(area_id) REFERENCES planting_area (area_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_harvest_lot_season_id_crop_season FOREIGN KEY(season_id) REFERENCES crop_season (season_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_harvest_lot_created_by_user_id_user_account FOREIGN KEY(created_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_harvest_lot_uom_id_unit_of_measure FOREIGN KEY(uom_id) REFERENCES unit_of_measure (uom_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_harvest_lot_packaging_spec_id_packaging_specification FOREIGN KEY(packaging_spec_id) REFERENCES packaging_specification (spec_id), 
	CONSTRAINT fk_harvest_lot_custodian_org_id_organization FOREIGN KEY(custodian_org_id) REFERENCES organization (organization_id), 
	CONSTRAINT fk_harvest_lot_qa_org_id_organization FOREIGN KEY(qa_org_id) REFERENCES organization (organization_id)
);

CREATE INDEX ix_harvest_lot_area_id ON harvest_lot (area_id);

CREATE INDEX ix_harvest_lot_created_at ON harvest_lot (created_at);

CREATE INDEX ix_harvest_lot_qa_org_id ON harvest_lot (qa_org_id);

CREATE INDEX ix_harvest_lot_custodian_org_id ON harvest_lot (custodian_org_id);

CREATE INDEX ix_harvest_lot_uom_id ON harvest_lot (uom_id);

CREATE INDEX ix_harvest_lot_status ON harvest_lot (status);

CREATE INDEX ix_harvest_lot_updated_at ON harvest_lot (updated_at);

CREATE INDEX ix_harvest_lot_created_by_user_id ON harvest_lot (created_by_user_id);

CREATE INDEX ix_harvest_lot_season_id ON harvest_lot (season_id);

CREATE TABLE qa_checklist_item (
	item_id VARCHAR(64) NOT NULL, 
	checklist_id VARCHAR(64), 
	criterion_code VARCHAR(96) NOT NULL, 
	criterion_text VARCHAR(255) NOT NULL, 
	is_required BOOLEAN NOT NULL, 
	display_order INTEGER NOT NULL, 
	test_definition_json JSON, 
	CONSTRAINT pk_qa_checklist_item PRIMARY KEY (item_id), 
	CONSTRAINT fk_qa_checklist_item_checklist_id_qa_checklist FOREIGN KEY(checklist_id) REFERENCES qa_checklist (checklist_id) ON DELETE RESTRICT
);

CREATE INDEX ix_qa_checklist_item_checklist_id ON qa_checklist_item (checklist_id);

CREATE TABLE besu_node_health (
	health_id VARCHAR(64) NOT NULL, 
	node_id VARCHAR(64) NOT NULL, 
	checked_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	block_height INTEGER NOT NULL, 
	peer_count INTEGER NOT NULL, 
	sync_status VARCHAR(255) NOT NULL, 
	connection_status VARCHAR(255) NOT NULL, 
	error_message TEXT, 
	CONSTRAINT pk_besu_node_health PRIMARY KEY (health_id), 
	CONSTRAINT fk_besu_node_health_node_id_besu_node FOREIGN KEY(node_id) REFERENCES besu_node (node_id) ON DELETE RESTRICT
);

CREATE INDEX ix_besu_node_health_node_id ON besu_node_health (node_id);

CREATE TABLE cultivation_activity (
	activity_id VARCHAR(64) NOT NULL, 
	log_id VARCHAR(64) NOT NULL, 
	uom_id VARCHAR(64), 
	performed_by_user_id VARCHAR(64), 
	activity_type VARCHAR(255) NOT NULL, 
	activity_detail TEXT NOT NULL, 
	quantity NUMERIC(16, 3), 
	performer_name VARCHAR(255), 
	activity_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	activity_data_json JSON, 
	CONSTRAINT pk_cultivation_activity PRIMARY KEY (activity_id), 
	CONSTRAINT fk_cultivation_activity_log_id_cultivation_log FOREIGN KEY(log_id) REFERENCES cultivation_log (log_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_cultivation_activity_uom_id_unit_of_measure FOREIGN KEY(uom_id) REFERENCES unit_of_measure (uom_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_cultivation_activity_performed_by_user_id_user_account FOREIGN KEY(performed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_cultivation_activity_log_id ON cultivation_activity (log_id);

CREATE INDEX ix_cultivation_activity_uom_id ON cultivation_activity (uom_id);

CREATE INDEX ix_cultivation_activity_performed_by_user_id ON cultivation_activity (performed_by_user_id);

CREATE TABLE cultivation_log_version (
	version_id VARCHAR(64) NOT NULL, 
	log_id VARCHAR(64) NOT NULL, 
	version_no INTEGER NOT NULL, 
	changed_by_user_id VARCHAR(64) NOT NULL, 
	snapshot_json JSON NOT NULL, 
	change_reason TEXT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_cultivation_log_version PRIMARY KEY (version_id), 
	CONSTRAINT fk_cultivation_log_version_log_id_cultivation_log FOREIGN KEY(log_id) REFERENCES cultivation_log (log_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_cultivation_log_version_changed_by_user_id_user_account FOREIGN KEY(changed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_cultivation_log_version_changed_by_user_id ON cultivation_log_version (changed_by_user_id);

CREATE INDEX ix_cultivation_log_version_created_at ON cultivation_log_version (created_at);

CREATE INDEX ix_cultivation_log_version_log_id ON cultivation_log_version (log_id);

CREATE TABLE lot_cultivation_log (
	lot_id VARCHAR(64) NOT NULL, 
	log_id VARCHAR(64) NOT NULL, 
	linked_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_lot_cultivation_log PRIMARY KEY (lot_id, log_id), 
	CONSTRAINT fk_lot_cultivation_log_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_cultivation_log_log_id_cultivation_log FOREIGN KEY(log_id) REFERENCES cultivation_log (log_id) ON DELETE RESTRICT
);

CREATE TABLE harvest_schedule (
	schedule_id VARCHAR(64) NOT NULL, 
	area_id VARCHAR(64) NOT NULL, 
	target_lot_id VARCHAR(64), 
	producer_org_id VARCHAR(64) NOT NULL, 
	facility_org_id VARCHAR(64) NOT NULL, 
	created_by_user_id VARCHAR(64) NOT NULL, 
	uom_id VARCHAR(64), 
	planned_harvest_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	estimated_quantity NUMERIC(16, 3) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_harvest_schedule PRIMARY KEY (schedule_id), 
	CONSTRAINT fk_harvest_schedule_area_id_planting_area FOREIGN KEY(area_id) REFERENCES planting_area (area_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_harvest_schedule_target_lot_id_harvest_lot FOREIGN KEY(target_lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_harvest_schedule_producer_org_id_organization FOREIGN KEY(producer_org_id) REFERENCES organization (organization_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_harvest_schedule_facility_org_id_organization FOREIGN KEY(facility_org_id) REFERENCES organization (organization_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_harvest_schedule_created_by_user_id_user_account FOREIGN KEY(created_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_harvest_schedule_uom_id_unit_of_measure FOREIGN KEY(uom_id) REFERENCES unit_of_measure (uom_id) ON DELETE RESTRICT
);

CREATE INDEX ix_harvest_schedule_producer_org_id ON harvest_schedule (producer_org_id);

CREATE INDEX ix_harvest_schedule_facility_org_id ON harvest_schedule (facility_org_id);

CREATE INDEX ix_harvest_schedule_created_at ON harvest_schedule (created_at);

CREATE INDEX ix_harvest_schedule_area_id ON harvest_schedule (area_id);

CREATE INDEX ix_harvest_schedule_target_lot_id ON harvest_schedule (target_lot_id);

CREATE INDEX ix_harvest_schedule_status ON harvest_schedule (status);

CREATE INDEX ix_harvest_schedule_uom_id ON harvest_schedule (uom_id);

CREATE INDEX ix_harvest_schedule_created_by_user_id ON harvest_schedule (created_by_user_id);

CREATE TABLE lot_handover (
	handover_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	from_org_id VARCHAR(64) NOT NULL, 
	to_org_id VARCHAR(64) NOT NULL, 
	handed_by_user_id VARCHAR(64) NOT NULL, 
	handover_type VARCHAR(255) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	handed_over_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	note TEXT, 
	returned_kg NUMERIC(16, 3) DEFAULT '0' NOT NULL, 
	response_note VARCHAR(2000), 
	source_lot_id VARCHAR(64), 
	quantity_kg NUMERIC(16, 3), 
	CONSTRAINT pk_lot_handover PRIMARY KEY (handover_id), 
	CONSTRAINT fk_lot_handover_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_handover_from_org_id_organization FOREIGN KEY(from_org_id) REFERENCES organization (organization_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_handover_to_org_id_organization FOREIGN KEY(to_org_id) REFERENCES organization (organization_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_handover_handed_by_user_id_user_account FOREIGN KEY(handed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_handover_source_lot_id_harvest_lot FOREIGN KEY(source_lot_id) REFERENCES harvest_lot (lot_id)
);

CREATE INDEX ix_lot_handover_status ON lot_handover (status);

CREATE INDEX ix_lot_handover_handed_by_user_id ON lot_handover (handed_by_user_id);

CREATE INDEX ix_lot_handover_to_org_id ON lot_handover (to_org_id);

CREATE INDEX ix_lot_handover_source_lot_id ON lot_handover (source_lot_id);

CREATE INDEX ix_lot_handover_from_org_id ON lot_handover (from_org_id);

CREATE INDEX ix_lot_handover_lot_id ON lot_handover (lot_id);

CREATE TABLE lot_processing_step (
	step_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	recorded_by_user_id VARCHAR(64), 
	step_type VARCHAR(255) NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	details TEXT, 
	status VARCHAR(255) NOT NULL, 
	CONSTRAINT pk_lot_processing_step PRIMARY KEY (step_id), 
	CONSTRAINT fk_lot_processing_step_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_processing_step_recorded_by_user_id_user_account FOREIGN KEY(recorded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lot_processing_step_status ON lot_processing_step (status);

CREATE INDEX ix_lot_processing_step_lot_id ON lot_processing_step (lot_id);

CREATE INDEX ix_lot_processing_step_recorded_by_user_id ON lot_processing_step (recorded_by_user_id);

CREATE TABLE lot_document (
	document_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	file_id VARCHAR(64) NOT NULL, 
	uploaded_by_user_id VARCHAR(64), 
	document_type VARCHAR(255) NOT NULL, 
	uploaded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	is_public BOOLEAN NOT NULL, 
	CONSTRAINT pk_lot_document PRIMARY KEY (document_id), 
	CONSTRAINT fk_lot_document_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_document_file_id_file_asset FOREIGN KEY(file_id) REFERENCES file_asset (file_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_document_uploaded_by_user_id_user_account FOREIGN KEY(uploaded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lot_document_uploaded_by_user_id ON lot_document (uploaded_by_user_id);

CREATE INDEX ix_lot_document_lot_id ON lot_document (lot_id);

CREATE INDEX ix_lot_document_file_id ON lot_document (file_id);

CREATE TABLE lot_transformation_detail (
	detail_id VARCHAR(64) NOT NULL, 
	transformation_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	uom_id VARCHAR(64), 
	lot_role VARCHAR(255) NOT NULL, 
	quantity NUMERIC(16, 3), 
	CONSTRAINT pk_lot_transformation_detail PRIMARY KEY (detail_id), 
	CONSTRAINT fk_lot_transformation_detail_transformation_id_lot_tran_516b FOREIGN KEY(transformation_id) REFERENCES lot_transformation (transformation_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_transformation_detail_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_transformation_detail_uom_id_unit_of_measure FOREIGN KEY(uom_id) REFERENCES unit_of_measure (uom_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lot_transformation_detail_uom_id ON lot_transformation_detail (uom_id);

CREATE INDEX ix_lot_transformation_detail_transformation_id ON lot_transformation_detail (transformation_id);

CREATE INDEX ix_lot_transformation_detail_lot_id ON lot_transformation_detail (lot_id);

CREATE TABLE ai_analysis_run (
	run_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	triggered_by_user_id VARCHAR(64) NOT NULL, 
	llm_config_id VARCHAR(64), 
	status VARCHAR(255) NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	source_payload_json JSON NOT NULL, 
	error_message TEXT, 
	CONSTRAINT pk_ai_analysis_run PRIMARY KEY (run_id), 
	CONSTRAINT fk_ai_analysis_run_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_ai_analysis_run_triggered_by_user_id_user_account FOREIGN KEY(triggered_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_ai_analysis_run_llm_config_id_llm_config FOREIGN KEY(llm_config_id) REFERENCES llm_config (llm_config_id) ON DELETE RESTRICT
);

CREATE INDEX ix_ai_analysis_run_triggered_by_user_id ON ai_analysis_run (triggered_by_user_id);

CREATE INDEX ix_ai_analysis_run_status ON ai_analysis_run (status);

CREATE INDEX ix_ai_analysis_run_llm_config_id ON ai_analysis_run (llm_config_id);

CREATE INDEX ix_ai_analysis_run_lot_id ON ai_analysis_run (lot_id);

CREATE TABLE supplement_request (
	request_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	requested_by_user_id VARCHAR(64) NOT NULL, 
	target_org_id VARCHAR(64) NOT NULL, 
	target_unit_id VARCHAR(64), 
	request_content TEXT NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	due_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_supplement_request PRIMARY KEY (request_id), 
	CONSTRAINT fk_supplement_request_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_supplement_request_requested_by_user_id_user_account FOREIGN KEY(requested_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_supplement_request_target_org_id_organization FOREIGN KEY(target_org_id) REFERENCES organization (organization_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_supplement_request_target_unit_id_facility_unit FOREIGN KEY(target_unit_id) REFERENCES facility_unit (unit_id) ON DELETE RESTRICT
);

CREATE INDEX ix_supplement_request_target_unit_id ON supplement_request (target_unit_id);

CREATE INDEX ix_supplement_request_target_org_id ON supplement_request (target_org_id);

CREATE INDEX ix_supplement_request_created_at ON supplement_request (created_at);

CREATE INDEX ix_supplement_request_lot_id ON supplement_request (lot_id);

CREATE INDEX ix_supplement_request_requested_by_user_id ON supplement_request (requested_by_user_id);

CREATE INDEX ix_supplement_request_status ON supplement_request (status);

CREATE TABLE trace_dossier (
	dossier_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	created_by_user_id VARCHAR(64) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_trace_dossier PRIMARY KEY (dossier_id), 
	CONSTRAINT fk_trace_dossier_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_trace_dossier_created_by_user_id_user_account FOREIGN KEY(created_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_trace_dossier_created_at ON trace_dossier (created_at);

CREATE UNIQUE INDEX ix_trace_dossier_lot_id ON trace_dossier (lot_id);

CREATE INDEX ix_trace_dossier_status ON trace_dossier (status);

CREATE INDEX ix_trace_dossier_created_by_user_id ON trace_dossier (created_by_user_id);

CREATE TABLE organization_certificate (
	certificate_id VARCHAR(64) NOT NULL, 
	organization_id VARCHAR(64) NOT NULL, 
	file_id VARCHAR(64) NOT NULL, 
	uploaded_by_user_id VARCHAR(64), 
	certificate_type VARCHAR(255) NOT NULL, 
	certificate_no VARCHAR(96) NOT NULL, 
	issuer_name VARCHAR(255) NOT NULL, 
	valid_from DATE, 
	valid_to DATE, 
	is_public BOOLEAN NOT NULL, 
	lot_id VARCHAR(64), 
	scope_text VARCHAR(2000), 
	issued_on DATE, 
	certificate_kind VARCHAR(32) DEFAULT 'EXTERNAL' NOT NULL, 
	CONSTRAINT pk_organization_certificate PRIMARY KEY (certificate_id), 
	CONSTRAINT fk_organization_certificate_organization_id_organization FOREIGN KEY(organization_id) REFERENCES organization (organization_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_organization_certificate_file_id_file_asset FOREIGN KEY(file_id) REFERENCES file_asset (file_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_organization_certificate_uploaded_by_user_id_user_account FOREIGN KEY(uploaded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_organization_certificate_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id)
);

CREATE INDEX ix_organization_certificate_organization_id ON organization_certificate (organization_id);

CREATE INDEX ix_organization_certificate_file_id ON organization_certificate (file_id);

CREATE INDEX ix_organization_certificate_uploaded_by_user_id ON organization_certificate (uploaded_by_user_id);

CREATE TABLE supply_chain_event (
	event_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	recorded_by_user_id VARCHAR(64), 
	event_type VARCHAR(255) NOT NULL, 
	location_label VARCHAR(255) NOT NULL, 
	occurred_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	recorded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	description TEXT NOT NULL, 
	facts_json JSON, 
	CONSTRAINT pk_supply_chain_event PRIMARY KEY (event_id), 
	CONSTRAINT fk_supply_chain_event_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_supply_chain_event_recorded_by_user_id_user_account FOREIGN KEY(recorded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_supply_chain_event_lot_id ON supply_chain_event (lot_id);

CREATE INDEX ix_supply_chain_event_recorded_by_user_id ON supply_chain_event (recorded_by_user_id);

CREATE TABLE control_case (
	case_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	owner_org_id VARCHAR(64) NOT NULL, 
	assignee_id VARCHAR(64), 
	title VARCHAR(255) NOT NULL, 
	severity VARCHAR(24) NOT NULL, 
	impact VARCHAR(2000) NOT NULL, 
	status VARCHAR(24) NOT NULL, 
	due_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	record_version INTEGER DEFAULT '1' NOT NULL, 
	created_by VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_control_case PRIMARY KEY (case_id), 
	CONSTRAINT fk_control_case_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id), 
	CONSTRAINT fk_control_case_owner_org_id_organization FOREIGN KEY(owner_org_id) REFERENCES organization (organization_id), 
	CONSTRAINT fk_control_case_assignee_id_user_account FOREIGN KEY(assignee_id) REFERENCES user_account (user_id), 
	CONSTRAINT fk_control_case_created_by_user_account FOREIGN KEY(created_by) REFERENCES user_account (user_id)
);

CREATE TABLE farming_task (
	task_id VARCHAR(64) NOT NULL, 
	season_id VARCHAR(64) NOT NULL, 
	created_by_user_id VARCHAR(64) NOT NULL, 
	activity_type VARCHAR(40) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	planned_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	status VARCHAR(24) NOT NULL, 
	notes VARCHAR(2000), 
	completed_log_id VARCHAR(64), 
	record_version INTEGER DEFAULT '1' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_farming_task PRIMARY KEY (task_id), 
	CONSTRAINT ck_farming_task_farming_task_status CHECK (status IN ('PLANNED','DONE','CANCELLED')), 
	CONSTRAINT fk_farming_task_season_id_crop_season FOREIGN KEY(season_id) REFERENCES crop_season (season_id), 
	CONSTRAINT fk_farming_task_created_by_user_id_user_account FOREIGN KEY(created_by_user_id) REFERENCES user_account (user_id), 
	CONSTRAINT fk_farming_task_completed_log_id_cultivation_log FOREIGN KEY(completed_log_id) REFERENCES cultivation_log (log_id)
);

CREATE INDEX ix_farming_task_season_id ON farming_task (season_id);

CREATE INDEX ix_farming_task_planned_at ON farming_task (planned_at);

CREATE TABLE batch_edge (
	edge_id VARCHAR(64) NOT NULL, 
	transformation_id VARCHAR(64) NOT NULL, 
	parent_id VARCHAR(64) NOT NULL, 
	child_id VARCHAR(64) NOT NULL, 
	quantity_kg NUMERIC(16, 3) NOT NULL, 
	CONSTRAINT pk_batch_edge PRIMARY KEY (edge_id), 
	CONSTRAINT uq_batch_edge_parent_id UNIQUE (parent_id, child_id), 
	CONSTRAINT ck_batch_edge_edge_positive CHECK (quantity_kg > 0), 
	CONSTRAINT ck_batch_edge_edge_no_self CHECK (parent_id <> child_id), 
	CONSTRAINT fk_batch_edge_transformation_id_lot_transformation FOREIGN KEY(transformation_id) REFERENCES lot_transformation (transformation_id), 
	CONSTRAINT fk_batch_edge_parent_id_harvest_lot FOREIGN KEY(parent_id) REFERENCES harvest_lot (lot_id), 
	CONSTRAINT fk_batch_edge_child_id_harvest_lot FOREIGN KEY(child_id) REFERENCES harvest_lot (lot_id)
);

CREATE INDEX ix_batch_edge_transformation_id ON batch_edge (transformation_id);

CREATE INDEX ix_batch_edge_parent_id ON batch_edge (parent_id);

CREATE INDEX ix_batch_edge_child_id ON batch_edge (child_id);

CREATE TABLE product_recall (
	recall_id VARCHAR(64) NOT NULL, 
	root_lot_id VARCHAR(64) NOT NULL, 
	actor_id VARCHAR(64) NOT NULL, 
	reason VARCHAR(2000) NOT NULL, 
	action VARCHAR(24) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_product_recall PRIMARY KEY (recall_id), 
	CONSTRAINT fk_product_recall_root_lot_id_harvest_lot FOREIGN KEY(root_lot_id) REFERENCES harvest_lot (lot_id), 
	CONSTRAINT fk_product_recall_actor_id_user_account FOREIGN KEY(actor_id) REFERENCES user_account (user_id)
);

CREATE TABLE stock_dispatch (
	dispatched_at TIMESTAMP WITH TIME ZONE, 
	note VARCHAR(2000), 
	unit_count INTEGER, 
	dispatch_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	actor_id VARCHAR(64) NOT NULL, 
	recipient_org_id VARCHAR(64) NOT NULL, 
	quantity_kg NUMERIC(16, 3) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_stock_dispatch PRIMARY KEY (dispatch_id), 
	CONSTRAINT ck_stock_dispatch_dispatch_positive CHECK (quantity_kg > 0), 
	CONSTRAINT fk_stock_dispatch_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id), 
	CONSTRAINT fk_stock_dispatch_actor_id_user_account FOREIGN KEY(actor_id) REFERENCES user_account (user_id), 
	CONSTRAINT fk_stock_dispatch_recipient_org_id_organization FOREIGN KEY(recipient_org_id) REFERENCES organization (organization_id)
);

CREATE INDEX ix_stock_dispatch_lot_id ON stock_dispatch (lot_id);

CREATE TABLE log_correction_request (
	request_id VARCHAR(64) NOT NULL, 
	log_id VARCHAR(64) NOT NULL, 
	requested_by_user_id VARCHAR(64) NOT NULL, 
	reviewed_by_user_id VARCHAR(64), 
	resulting_version_id VARCHAR(64), 
	reason TEXT, 
	proposed_changes_json JSON NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	requested_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	reviewed_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_log_correction_request PRIMARY KEY (request_id), 
	CONSTRAINT fk_log_correction_request_log_id_cultivation_log FOREIGN KEY(log_id) REFERENCES cultivation_log (log_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_log_correction_request_requested_by_user_id_user_account FOREIGN KEY(requested_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_log_correction_request_reviewed_by_user_id_user_account FOREIGN KEY(reviewed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_log_correction_request_resulting_version_id_cultivat_4281 FOREIGN KEY(resulting_version_id) REFERENCES cultivation_log_version (version_id) ON DELETE RESTRICT
);

CREATE INDEX ix_log_correction_request_status ON log_correction_request (status);

CREATE UNIQUE INDEX ix_log_correction_request_resulting_version_id ON log_correction_request (resulting_version_id);

CREATE INDEX ix_log_correction_request_reviewed_by_user_id ON log_correction_request (reviewed_by_user_id);

CREATE INDEX ix_log_correction_request_requested_by_user_id ON log_correction_request (requested_by_user_id);

CREATE INDEX ix_log_correction_request_log_id ON log_correction_request (log_id);

CREATE TABLE cultivation_activity_attachment (
	activity_id VARCHAR(64) NOT NULL, 
	file_id VARCHAR(64) NOT NULL, 
	caption VARCHAR(255), 
	attached_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_cultivation_activity_attachment PRIMARY KEY (activity_id, file_id), 
	CONSTRAINT fk_cultivation_activity_attachment_activity_id_cultivat_b92e FOREIGN KEY(activity_id) REFERENCES cultivation_activity (activity_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_cultivation_activity_attachment_file_id_file_asset FOREIGN KEY(file_id) REFERENCES file_asset (file_id) ON DELETE RESTRICT
);

CREATE TABLE lot_receipt (
	receipt_id VARCHAR(64) NOT NULL, 
	handover_id VARCHAR(64), 
	received_by_user_id VARCHAR(64) NOT NULL, 
	uom_id VARCHAR(64), 
	actual_quantity NUMERIC(16, 3) NOT NULL, 
	received_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	note TEXT, 
	expected_quantity NUMERIC(16, 3), 
	loss_quantity NUMERIC(16, 3), 
	returned_quantity NUMERIC(16, 3), 
	difference_disposition VARCHAR(32), 
	CONSTRAINT pk_lot_receipt PRIMARY KEY (receipt_id), 
	CONSTRAINT fk_lot_receipt_handover_id_lot_handover FOREIGN KEY(handover_id) REFERENCES lot_handover (handover_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_receipt_received_by_user_id_user_account FOREIGN KEY(received_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_receipt_uom_id_unit_of_measure FOREIGN KEY(uom_id) REFERENCES unit_of_measure (uom_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lot_receipt_uom_id ON lot_receipt (uom_id);

CREATE UNIQUE INDEX ix_lot_receipt_handover_id ON lot_receipt (handover_id);

CREATE INDEX ix_lot_receipt_received_by_user_id ON lot_receipt (received_by_user_id);

CREATE TABLE lot_status_history (
	status_history_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	handover_id VARCHAR(64), 
	changed_by_user_id VARCHAR(64) NOT NULL, 
	old_status VARCHAR(255) NOT NULL, 
	new_status VARCHAR(255) NOT NULL, 
	changed_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	reason TEXT, 
	CONSTRAINT pk_lot_status_history PRIMARY KEY (status_history_id), 
	CONSTRAINT fk_lot_status_history_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_status_history_handover_id_lot_handover FOREIGN KEY(handover_id) REFERENCES lot_handover (handover_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_status_history_changed_by_user_id_user_account FOREIGN KEY(changed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lot_status_history_lot_id ON lot_status_history (lot_id);

CREATE INDEX ix_lot_status_history_handover_id ON lot_status_history (handover_id);

CREATE INDEX ix_lot_status_history_changed_by_user_id ON lot_status_history (changed_by_user_id);

CREATE TABLE process_assignment (
	assignment_id VARCHAR(64) NOT NULL, 
	step_id VARCHAR(64), 
	personnel_id VARCHAR(64), 
	unit_id VARCHAR(64), 
	assigned_by_user_id VARCHAR(64) NOT NULL, 
	assigned_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	note TEXT, 
	CONSTRAINT pk_process_assignment PRIMARY KEY (assignment_id), 
	CONSTRAINT fk_process_assignment_step_id_lot_processing_step FOREIGN KEY(step_id) REFERENCES lot_processing_step (step_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_process_assignment_personnel_id_personnel FOREIGN KEY(personnel_id) REFERENCES personnel (personnel_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_process_assignment_unit_id_facility_unit FOREIGN KEY(unit_id) REFERENCES facility_unit (unit_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_process_assignment_assigned_by_user_id_user_account FOREIGN KEY(assigned_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_process_assignment_personnel_id ON process_assignment (personnel_id);

CREATE INDEX ix_process_assignment_assigned_by_user_id ON process_assignment (assigned_by_user_id);

CREATE INDEX ix_process_assignment_unit_id ON process_assignment (unit_id);

CREATE INDEX ix_process_assignment_step_id ON process_assignment (step_id);

CREATE TABLE lot_loss_record (
	loss_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	step_id VARCHAR(64), 
	uom_id VARCHAR(64), 
	recorded_by_user_id VARCHAR(64), 
	input_quantity NUMERIC(16, 3) NOT NULL, 
	output_quantity NUMERIC(16, 3) NOT NULL, 
	loss_quantity NUMERIC(16, 3) NOT NULL, 
	loss_rate NUMERIC(16, 3) NOT NULL, 
	recorded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_lot_loss_record PRIMARY KEY (loss_id), 
	CONSTRAINT fk_lot_loss_record_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_loss_record_step_id_lot_processing_step FOREIGN KEY(step_id) REFERENCES lot_processing_step (step_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_loss_record_uom_id_unit_of_measure FOREIGN KEY(uom_id) REFERENCES unit_of_measure (uom_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_loss_record_recorded_by_user_id_user_account FOREIGN KEY(recorded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lot_loss_record_uom_id ON lot_loss_record (uom_id);

CREATE INDEX ix_lot_loss_record_lot_id ON lot_loss_record (lot_id);

CREATE INDEX ix_lot_loss_record_recorded_by_user_id ON lot_loss_record (recorded_by_user_id);

CREATE INDEX ix_lot_loss_record_step_id ON lot_loss_record (step_id);

CREATE TABLE storage_condition_record (
	storage_record_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	step_id VARCHAR(64), 
	recorded_by_user_id VARCHAR(64), 
	temperature_c NUMERIC(16, 3) NOT NULL, 
	humidity_pct NUMERIC(16, 3) NOT NULL, 
	measured_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_storage_condition_record PRIMARY KEY (storage_record_id), 
	CONSTRAINT fk_storage_condition_record_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_storage_condition_record_step_id_lot_processing_step FOREIGN KEY(step_id) REFERENCES lot_processing_step (step_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_storage_condition_record_recorded_by_user_id_user_account FOREIGN KEY(recorded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_storage_condition_record_step_id ON storage_condition_record (step_id);

CREATE INDEX ix_storage_condition_record_recorded_by_user_id ON storage_condition_record (recorded_by_user_id);

CREATE INDEX ix_storage_condition_record_lot_id ON storage_condition_record (lot_id);

CREATE TABLE lot_incident (
	incident_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	step_id VARCHAR(64), 
	recorded_by_user_id VARCHAR(64), 
	uom_id VARCHAR(64), 
	incident_type VARCHAR(255) NOT NULL, 
	affected_quantity NUMERIC(16, 3), 
	occurred_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	description TEXT NOT NULL, 
	delta_kg NUMERIC(16, 3), 
	stock_before_kg NUMERIC(16, 3), 
	stock_after_kg NUMERIC(16, 3), 
	CONSTRAINT pk_lot_incident PRIMARY KEY (incident_id), 
	CONSTRAINT fk_lot_incident_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_incident_step_id_lot_processing_step FOREIGN KEY(step_id) REFERENCES lot_processing_step (step_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_incident_recorded_by_user_id_user_account FOREIGN KEY(recorded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_incident_uom_id_unit_of_measure FOREIGN KEY(uom_id) REFERENCES unit_of_measure (uom_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lot_incident_step_id ON lot_incident (step_id);

CREATE INDEX ix_lot_incident_uom_id ON lot_incident (uom_id);

CREATE INDEX ix_lot_incident_recorded_by_user_id ON lot_incident (recorded_by_user_id);

CREATE INDEX ix_lot_incident_lot_id ON lot_incident (lot_id);

CREATE TABLE ai_dossier_draft (
	draft_id VARCHAR(64) NOT NULL, 
	run_id VARCHAR(64) NOT NULL, 
	version_no INTEGER NOT NULL, 
	draft_content_json JSON NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_ai_dossier_draft PRIMARY KEY (draft_id), 
	CONSTRAINT fk_ai_dossier_draft_run_id_ai_analysis_run FOREIGN KEY(run_id) REFERENCES ai_analysis_run (run_id) ON DELETE RESTRICT
);

CREATE INDEX ix_ai_dossier_draft_run_id ON ai_dossier_draft (run_id);

CREATE INDEX ix_ai_dossier_draft_status ON ai_dossier_draft (status);

CREATE INDEX ix_ai_dossier_draft_created_at ON ai_dossier_draft (created_at);

CREATE TABLE ai_alert (
	alert_id VARCHAR(64) NOT NULL, 
	run_id VARCHAR(64) NOT NULL, 
	alert_type VARCHAR(255) NOT NULL, 
	severity VARCHAR(255) NOT NULL, 
	description TEXT NOT NULL, 
	recommended_action VARCHAR(255) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	assigned_to VARCHAR(64), 
	reviewed_at TIMESTAMP WITH TIME ZONE, 
	risk_score INTEGER, 
	evidence_json JSON, 
	method_version VARCHAR(80), 
	reviewed_by VARCHAR(64), 
	review_note VARCHAR(2000), 
	CONSTRAINT pk_ai_alert PRIMARY KEY (alert_id), 
	CONSTRAINT fk_ai_alert_run_id_ai_analysis_run FOREIGN KEY(run_id) REFERENCES ai_analysis_run (run_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_ai_alert_assigned_to_user_account FOREIGN KEY(assigned_to) REFERENCES user_account (user_id), 
	CONSTRAINT fk_ai_alert_reviewed_by_user_account FOREIGN KEY(reviewed_by) REFERENCES user_account (user_id)
);

CREATE INDEX ix_ai_alert_status ON ai_alert (status);

CREATE INDEX ix_ai_alert_created_at ON ai_alert (created_at);

CREATE INDEX ix_ai_alert_run_id ON ai_alert (run_id);

CREATE TABLE supplement_response (
	response_id VARCHAR(64) NOT NULL, 
	request_id VARCHAR(64) NOT NULL, 
	responded_by_user_id VARCHAR(64) NOT NULL, 
	response_content TEXT NOT NULL, 
	submitted_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_supplement_response PRIMARY KEY (response_id), 
	CONSTRAINT fk_supplement_response_request_id_supplement_request FOREIGN KEY(request_id) REFERENCES supplement_request (request_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_supplement_response_responded_by_user_id_user_account FOREIGN KEY(responded_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_supplement_response_request_id ON supplement_response (request_id);

CREATE INDEX ix_supplement_response_responded_by_user_id ON supplement_response (responded_by_user_id);

CREATE TABLE coa_certificate (
	coa_id VARCHAR(64) NOT NULL, 
	document_id VARCHAR(64) NOT NULL, 
	laboratory_name VARCHAR(255) NOT NULL, 
	analysis_type VARCHAR(255) NOT NULL, 
	certificate_no VARCHAR(96) NOT NULL, 
	issued_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_coa_certificate PRIMARY KEY (coa_id), 
	CONSTRAINT fk_coa_certificate_document_id_lot_document FOREIGN KEY(document_id) REFERENCES lot_document (document_id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX ix_coa_certificate_document_id ON coa_certificate (document_id);

CREATE TABLE cultivation_activity_input (
	activity_input_id VARCHAR(64) NOT NULL, 
	activity_id VARCHAR(64) NOT NULL, 
	input_id VARCHAR(64) NOT NULL, 
	uom_id VARCHAR(64), 
	quantity NUMERIC(16, 3), 
	CONSTRAINT pk_cultivation_activity_input PRIMARY KEY (activity_input_id), 
	CONSTRAINT fk_cultivation_activity_input_activity_id_cultivation_activity FOREIGN KEY(activity_id) REFERENCES cultivation_activity (activity_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_cultivation_activity_input_input_id_agricultural_input FOREIGN KEY(input_id) REFERENCES agricultural_input (input_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_cultivation_activity_input_uom_id_unit_of_measure FOREIGN KEY(uom_id) REFERENCES unit_of_measure (uom_id) ON DELETE RESTRICT
);

CREATE INDEX ix_cultivation_activity_input_input_id ON cultivation_activity_input (input_id);

CREATE INDEX ix_cultivation_activity_input_uom_id ON cultivation_activity_input (uom_id);

CREATE INDEX ix_cultivation_activity_input_activity_id ON cultivation_activity_input (activity_id);

CREATE TABLE control_case_change (
	change_id VARCHAR(64) NOT NULL, 
	case_id VARCHAR(64) NOT NULL, 
	actor_id VARCHAR(64) NOT NULL, 
	snapshot_json JSON NOT NULL, 
	reason VARCHAR(2000) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_control_case_change PRIMARY KEY (change_id), 
	CONSTRAINT fk_control_case_change_case_id_control_case FOREIGN KEY(case_id) REFERENCES control_case (case_id), 
	CONSTRAINT fk_control_case_change_actor_id_user_account FOREIGN KEY(actor_id) REFERENCES user_account (user_id)
);

CREATE TABLE recall_lot (
	recall_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	previous_status VARCHAR(40) NOT NULL, 
	CONSTRAINT pk_recall_lot PRIMARY KEY (recall_id, lot_id), 
	CONSTRAINT fk_recall_lot_recall_id_product_recall FOREIGN KEY(recall_id) REFERENCES product_recall (recall_id), 
	CONSTRAINT fk_recall_lot_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id)
);

CREATE TABLE lot_incident_attachment (
	incident_id VARCHAR(64) NOT NULL, 
	file_id VARCHAR(64) NOT NULL, 
	caption VARCHAR(255), 
	CONSTRAINT pk_lot_incident_attachment PRIMARY KEY (incident_id, file_id), 
	CONSTRAINT fk_lot_incident_attachment_incident_id_lot_incident FOREIGN KEY(incident_id) REFERENCES lot_incident (incident_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_lot_incident_attachment_file_id_file_asset FOREIGN KEY(file_id) REFERENCES file_asset (file_id) ON DELETE RESTRICT
);

CREATE TABLE ai_source_reference (
	source_ref_id VARCHAR(64) NOT NULL, 
	draft_id VARCHAR(64), 
	source_entity_type VARCHAR(255) NOT NULL, 
	source_record_id VARCHAR(64) NOT NULL, 
	source_field VARCHAR(255) NOT NULL, 
	source_snapshot_json JSON NOT NULL, 
	CONSTRAINT pk_ai_source_reference PRIMARY KEY (source_ref_id), 
	CONSTRAINT fk_ai_source_reference_draft_id_ai_dossier_draft FOREIGN KEY(draft_id) REFERENCES ai_dossier_draft (draft_id) ON DELETE RESTRICT
);

CREATE INDEX ix_ai_source_reference_draft_id ON ai_source_reference (draft_id);

CREATE TABLE trace_dossier_version (
	dossier_version_id VARCHAR(64) NOT NULL, 
	dossier_id VARCHAR(64) NOT NULL, 
	draft_id VARCHAR(64), 
	edited_by_user_id VARCHAR(64) NOT NULL, 
	version_no INTEGER NOT NULL, 
	content_json JSON NOT NULL, 
	change_reason TEXT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_trace_dossier_version PRIMARY KEY (dossier_version_id), 
	CONSTRAINT fk_trace_dossier_version_dossier_id_trace_dossier FOREIGN KEY(dossier_id) REFERENCES trace_dossier (dossier_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_trace_dossier_version_draft_id_ai_dossier_draft FOREIGN KEY(draft_id) REFERENCES ai_dossier_draft (draft_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_trace_dossier_version_edited_by_user_id_user_account FOREIGN KEY(edited_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_trace_dossier_version_created_at ON trace_dossier_version (created_at);

CREATE INDEX ix_trace_dossier_version_edited_by_user_id ON trace_dossier_version (edited_by_user_id);

CREATE INDEX ix_trace_dossier_version_dossier_id ON trace_dossier_version (dossier_id);

CREATE INDEX ix_trace_dossier_version_draft_id ON trace_dossier_version (draft_id);

CREATE TABLE qa_review (
	review_id VARCHAR(64) NOT NULL, 
	dossier_version_id VARCHAR(64) NOT NULL, 
	checklist_id VARCHAR(64), 
	reviewed_by_user_id VARCHAR(64), 
	decision VARCHAR(255) NOT NULL, 
	reason TEXT, 
	reviewed_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_qa_review PRIMARY KEY (review_id), 
	CONSTRAINT fk_qa_review_dossier_version_id_trace_dossier_version FOREIGN KEY(dossier_version_id) REFERENCES trace_dossier_version (dossier_version_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qa_review_checklist_id_qa_checklist FOREIGN KEY(checklist_id) REFERENCES qa_checklist (checklist_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qa_review_reviewed_by_user_id_user_account FOREIGN KEY(reviewed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_qa_review_dossier_version_id ON qa_review (dossier_version_id);

CREATE INDEX ix_qa_review_checklist_id ON qa_review (checklist_id);

CREATE INDEX ix_qa_review_reviewed_by_user_id ON qa_review (reviewed_by_user_id);

CREATE TABLE dossier_translation (
	translation_id VARCHAR(64) NOT NULL, 
	dossier_version_id VARCHAR(64) NOT NULL, 
	language_code VARCHAR(96) NOT NULL, 
	translated_content_json JSON NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_dossier_translation PRIMARY KEY (translation_id), 
	CONSTRAINT uq_dossier_translation_version_lang UNIQUE (dossier_version_id, language_code), 
	CONSTRAINT fk_dossier_translation_dossier_version_id_trace_dossier_version FOREIGN KEY(dossier_version_id) REFERENCES trace_dossier_version (dossier_version_id) ON DELETE RESTRICT
);

CREATE INDEX ix_dossier_translation_dossier_version_id ON dossier_translation (dossier_version_id);

CREATE INDEX ix_dossier_translation_updated_at ON dossier_translation (updated_at);

CREATE TABLE qa_inspection (
	inspection_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	dossier_version_id VARCHAR(64) NOT NULL, 
	qa_org_id VARCHAR(64) NOT NULL, 
	assigned_to VARCHAR(64), 
	checklist_id VARCHAR(64), 
	hold_recall_id VARCHAR(64), 
	priority VARCHAR(16) DEFAULT 'NORMAL' NOT NULL, 
	status VARCHAR(32) DEFAULT 'QUEUED' NOT NULL, 
	draft_json JSON, 
	record_version INTEGER DEFAULT '1' NOT NULL, 
	submitted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	accepted_at TIMESTAMP WITH TIME ZONE, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_qa_inspection PRIMARY KEY (inspection_id), 
	CONSTRAINT fk_qa_inspection_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id), 
	CONSTRAINT uq_qa_inspection_dossier_version_id UNIQUE (dossier_version_id), 
	CONSTRAINT fk_qa_inspection_dossier_version_id_trace_dossier_version FOREIGN KEY(dossier_version_id) REFERENCES trace_dossier_version (dossier_version_id), 
	CONSTRAINT fk_qa_inspection_qa_org_id_organization FOREIGN KEY(qa_org_id) REFERENCES organization (organization_id), 
	CONSTRAINT fk_qa_inspection_assigned_to_user_account FOREIGN KEY(assigned_to) REFERENCES user_account (user_id), 
	CONSTRAINT fk_qa_inspection_checklist_id_qa_checklist FOREIGN KEY(checklist_id) REFERENCES qa_checklist (checklist_id), 
	CONSTRAINT fk_qa_inspection_hold_recall_id_product_recall FOREIGN KEY(hold_recall_id) REFERENCES product_recall (recall_id)
);

CREATE INDEX ix_qa_inspection_qa_org_id ON qa_inspection (qa_org_id);

CREATE INDEX ix_qa_inspection_lot_id ON qa_inspection (lot_id);

CREATE TABLE blockchain_evidence (
	evidence_id VARCHAR(64) NOT NULL, 
	review_id VARCHAR(64) NOT NULL, 
	deployment_id VARCHAR(64) NOT NULL, 
	payload_hash TEXT NOT NULL, 
	hash_algorithm VARCHAR(191) NOT NULL, 
	canonicalization_version VARCHAR(255) NOT NULL, 
	idempotency_key VARCHAR(255) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finalized_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_blockchain_evidence PRIMARY KEY (evidence_id), 
	CONSTRAINT fk_blockchain_evidence_review_id_qa_review FOREIGN KEY(review_id) REFERENCES qa_review (review_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_blockchain_evidence_deployment_id_contract_deployment FOREIGN KEY(deployment_id) REFERENCES contract_deployment (deployment_id) ON DELETE RESTRICT, 
	CONSTRAINT uq_blockchain_evidence_idempotency_key UNIQUE (idempotency_key)
);

CREATE INDEX ix_blockchain_evidence_status ON blockchain_evidence (status);

CREATE UNIQUE INDEX ix_blockchain_evidence_review_id ON blockchain_evidence (review_id);

CREATE INDEX ix_blockchain_evidence_created_at ON blockchain_evidence (created_at);

CREATE INDEX ix_blockchain_evidence_deployment_id ON blockchain_evidence (deployment_id);

CREATE TABLE qa_rejection (
	rejection_id VARCHAR(64) NOT NULL, 
	review_id VARCHAR(64) NOT NULL, 
	minutes_file_id VARCHAR(64), 
	violation_detail TEXT NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	closed_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_qa_rejection PRIMARY KEY (rejection_id), 
	CONSTRAINT fk_qa_rejection_review_id_qa_review FOREIGN KEY(review_id) REFERENCES qa_review (review_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qa_rejection_minutes_file_id_file_asset FOREIGN KEY(minutes_file_id) REFERENCES file_asset (file_id) ON DELETE RESTRICT
);

CREATE INDEX ix_qa_rejection_status ON qa_rejection (status);

CREATE UNIQUE INDEX ix_qa_rejection_review_id ON qa_rejection (review_id);

CREATE INDEX ix_qa_rejection_minutes_file_id ON qa_rejection (minutes_file_id);

CREATE INDEX ix_qa_rejection_created_at ON qa_rejection (created_at);

CREATE TABLE qa_check_result (
	result_id VARCHAR(64) NOT NULL, 
	review_id VARCHAR(64) NOT NULL, 
	item_id VARCHAR(64) NOT NULL, 
	result VARCHAR(255) NOT NULL, 
	note TEXT, 
	checked_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	measurement_json JSON, 
	CONSTRAINT pk_qa_check_result PRIMARY KEY (result_id), 
	CONSTRAINT uq_qa_check_result_review_item UNIQUE (review_id, item_id), 
	CONSTRAINT fk_qa_check_result_review_id_qa_review FOREIGN KEY(review_id) REFERENCES qa_review (review_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qa_check_result_item_id_qa_checklist_item FOREIGN KEY(item_id) REFERENCES qa_checklist_item (item_id) ON DELETE RESTRICT
);

CREATE INDEX ix_qa_check_result_review_id ON qa_check_result (review_id);

CREATE INDEX ix_qa_check_result_item_id ON qa_check_result (item_id);

CREATE TABLE qa_inspection_report (
	report_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	inspection_id VARCHAR(64), 
	qa_org_id VARCHAR(64) NOT NULL, 
	review_id VARCHAR(64), 
	corrects_report_id VARCHAR(64), 
	decision VARCHAR(32) NOT NULL, 
	reason VARCHAR(2000) NOT NULL, 
	snapshot_json JSON NOT NULL, 
	issued_by VARCHAR(64) NOT NULL, 
	issued_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_qa_inspection_report PRIMARY KEY (report_id), 
	CONSTRAINT fk_qa_inspection_report_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id), 
	CONSTRAINT fk_qa_inspection_report_inspection_id_qa_inspection FOREIGN KEY(inspection_id) REFERENCES qa_inspection (inspection_id), 
	CONSTRAINT fk_qa_inspection_report_qa_org_id_organization FOREIGN KEY(qa_org_id) REFERENCES organization (organization_id), 
	CONSTRAINT fk_qa_inspection_report_review_id_qa_review FOREIGN KEY(review_id) REFERENCES qa_review (review_id), 
	CONSTRAINT fk_qa_inspection_report_corrects_report_id_qa_inspection_report FOREIGN KEY(corrects_report_id) REFERENCES qa_inspection_report (report_id), 
	CONSTRAINT fk_qa_inspection_report_issued_by_user_account FOREIGN KEY(issued_by) REFERENCES user_account (user_id)
);

CREATE INDEX ix_qa_inspection_report_lot_id ON qa_inspection_report (lot_id);

CREATE TABLE qr_code (
	qr_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	product_id VARCHAR(64) NOT NULL, 
	config_id VARCHAR(64) NOT NULL, 
	evidence_id VARCHAR(64) NOT NULL, 
	batch_code VARCHAR(96) NOT NULL, 
	canonical_uri VARCHAR(512) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	issued_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_qr_code PRIMARY KEY (qr_id), 
	CONSTRAINT fk_qr_code_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qr_code_product_id_gs1_product FOREIGN KEY(product_id) REFERENCES gs1_product (product_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qr_code_config_id_gs1_config FOREIGN KEY(config_id) REFERENCES gs1_config (config_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qr_code_evidence_id_blockchain_evidence FOREIGN KEY(evidence_id) REFERENCES blockchain_evidence (evidence_id) ON DELETE RESTRICT, 
	CONSTRAINT uq_qr_code_canonical_uri UNIQUE (canonical_uri)
);

CREATE INDEX ix_qr_code_lot_id ON qr_code (lot_id);

CREATE INDEX ix_qr_code_product_id ON qr_code (product_id);

CREATE UNIQUE INDEX uq_qr_code_lot ON qr_code (lot_id);

CREATE INDEX ix_qr_code_status ON qr_code (status);

CREATE INDEX ix_qr_code_evidence_id ON qr_code (evidence_id);

CREATE INDEX ix_qr_code_config_id ON qr_code (config_id);

CREATE TABLE blockchain_tx_attempt (
	attempt_id VARCHAR(64) NOT NULL, 
	evidence_id VARCHAR(64) NOT NULL, 
	attempt_no INTEGER NOT NULL, 
	tx_hash VARCHAR(191), 
	status VARCHAR(255) NOT NULL, 
	submitted_at TIMESTAMP WITH TIME ZONE, 
	confirmed_at TIMESTAMP WITH TIME ZONE, 
	block_number INTEGER, 
	error_message TEXT, 
	CONSTRAINT pk_blockchain_tx_attempt PRIMARY KEY (attempt_id), 
	CONSTRAINT fk_blockchain_tx_attempt_evidence_id_blockchain_evidence FOREIGN KEY(evidence_id) REFERENCES blockchain_evidence (evidence_id) ON DELETE RESTRICT
);

CREATE INDEX ix_blockchain_tx_attempt_evidence_id ON blockchain_tx_attempt (evidence_id);

CREATE INDEX ix_blockchain_tx_attempt_status ON blockchain_tx_attempt (status);

CREATE TABLE qa_remediation (
	remediation_id VARCHAR(64) NOT NULL, 
	rejection_id VARCHAR(64) NOT NULL, 
	performed_by_user_id VARCHAR(64), 
	reviewed_by_user_id VARCHAR(64), 
	action_type VARCHAR(255) NOT NULL, 
	result_detail TEXT NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	submitted_at TIMESTAMP WITH TIME ZONE, 
	reviewed_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_qa_remediation PRIMARY KEY (remediation_id), 
	CONSTRAINT fk_qa_remediation_rejection_id_qa_rejection FOREIGN KEY(rejection_id) REFERENCES qa_rejection (rejection_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qa_remediation_performed_by_user_id_user_account FOREIGN KEY(performed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_qa_remediation_reviewed_by_user_id_user_account FOREIGN KEY(reviewed_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_qa_remediation_status ON qa_remediation (status);

CREATE INDEX ix_qa_remediation_rejection_id ON qa_remediation (rejection_id);

CREATE INDEX ix_qa_remediation_performed_by_user_id ON qa_remediation (performed_by_user_id);

CREATE INDEX ix_qa_remediation_reviewed_by_user_id ON qa_remediation (reviewed_by_user_id);

CREATE TABLE verification_status_event (
	verification_event_id VARCHAR(64) NOT NULL, 
	evidence_id VARCHAR(64) NOT NULL, 
	actor_user_id VARCHAR(64), 
	new_status VARCHAR(255) NOT NULL, 
	reason TEXT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_verification_status_event PRIMARY KEY (verification_event_id), 
	CONSTRAINT fk_verification_status_event_evidence_id_blockchain_evidence FOREIGN KEY(evidence_id) REFERENCES blockchain_evidence (evidence_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_verification_status_event_actor_user_id_user_account FOREIGN KEY(actor_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_verification_status_event_created_at ON verification_status_event (created_at);

CREATE INDEX ix_verification_status_event_evidence_id ON verification_status_event (evidence_id);

CREATE INDEX ix_verification_status_event_actor_user_id ON verification_status_event (actor_user_id);

CREATE TABLE consumer_feedback (
	feedback_id VARCHAR(64) NOT NULL, 
	qr_id VARCHAR(64) NOT NULL, 
	feedback_type VARCHAR(255) NOT NULL, 
	description TEXT NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	tracking_digest VARCHAR(64), 
	submitted_by VARCHAR(64), 
	assigned_org_id VARCHAR(64), 
	public_response VARCHAR(2000), 
	record_version INTEGER DEFAULT '1' NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_consumer_feedback PRIMARY KEY (feedback_id), 
	CONSTRAINT fk_consumer_feedback_qr_id_qr_code FOREIGN KEY(qr_id) REFERENCES qr_code (qr_id) ON DELETE RESTRICT, 
	CONSTRAINT uq_consumer_feedback_tracking_digest UNIQUE (tracking_digest), 
	CONSTRAINT fk_consumer_feedback_submitted_by_user_account FOREIGN KEY(submitted_by) REFERENCES user_account (user_id), 
	CONSTRAINT fk_consumer_feedback_assigned_org_id_organization FOREIGN KEY(assigned_org_id) REFERENCES organization (organization_id)
);

CREATE INDEX ix_consumer_feedback_status ON consumer_feedback (status);

CREATE INDEX ix_consumer_feedback_created_at ON consumer_feedback (created_at);

CREATE INDEX ix_consumer_feedback_qr_id ON consumer_feedback (qr_id);

CREATE TABLE lot_alert_subscription (
	subscription_id VARCHAR(64) NOT NULL, 
	qr_id VARCHAR(64) NOT NULL, 
	contact_type VARCHAR(255) NOT NULL, 
	contact_value_encrypted VARCHAR(512) NOT NULL, 
	consent_version VARCHAR(255) NOT NULL, 
	consented_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	unsubscribed_at TIMESTAMP WITH TIME ZONE, 
	CONSTRAINT pk_lot_alert_subscription PRIMARY KEY (subscription_id), 
	CONSTRAINT fk_lot_alert_subscription_qr_id_qr_code FOREIGN KEY(qr_id) REFERENCES qr_code (qr_id) ON DELETE RESTRICT
);

CREATE INDEX ix_lot_alert_subscription_qr_id ON lot_alert_subscription (qr_id);

CREATE INDEX ix_lot_alert_subscription_status ON lot_alert_subscription (status);

CREATE TABLE quality_alert (
	alert_id VARCHAR(64) NOT NULL, 
	lot_id VARCHAR(64) NOT NULL, 
	verification_event_id VARCHAR(64), 
	raised_by_user_id VARCHAR(64) NOT NULL, 
	alert_message TEXT NOT NULL, 
	severity VARCHAR(255) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_quality_alert PRIMARY KEY (alert_id), 
	CONSTRAINT fk_quality_alert_lot_id_harvest_lot FOREIGN KEY(lot_id) REFERENCES harvest_lot (lot_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_quality_alert_verification_event_id_verification_sta_4ed0 FOREIGN KEY(verification_event_id) REFERENCES verification_status_event (verification_event_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_quality_alert_raised_by_user_id_user_account FOREIGN KEY(raised_by_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT
);

CREATE INDEX ix_quality_alert_created_at ON quality_alert (created_at);

CREATE INDEX ix_quality_alert_lot_id ON quality_alert (lot_id);

CREATE INDEX ix_quality_alert_raised_by_user_id ON quality_alert (raised_by_user_id);

CREATE INDEX ix_quality_alert_verification_event_id ON quality_alert (verification_event_id);

CREATE TABLE notification (
	notification_id VARCHAR(64) NOT NULL, 
	recipient_user_id VARCHAR(64) NOT NULL, 
	schedule_id VARCHAR(64), 
	request_id VARCHAR(64), 
	rejection_id VARCHAR(64), 
	feedback_id VARCHAR(64), 
	notification_type VARCHAR(255) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	message TEXT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	read_at TIMESTAMP WITH TIME ZONE, 
	entity_id VARCHAR(64), 
	deep_link VARCHAR(512), 
	CONSTRAINT pk_notification PRIMARY KEY (notification_id), 
	CONSTRAINT fk_notification_recipient_user_id_user_account FOREIGN KEY(recipient_user_id) REFERENCES user_account (user_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_notification_schedule_id_harvest_schedule FOREIGN KEY(schedule_id) REFERENCES harvest_schedule (schedule_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_notification_request_id_supplement_request FOREIGN KEY(request_id) REFERENCES supplement_request (request_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_notification_rejection_id_qa_rejection FOREIGN KEY(rejection_id) REFERENCES qa_rejection (rejection_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_notification_feedback_id_consumer_feedback FOREIGN KEY(feedback_id) REFERENCES consumer_feedback (feedback_id) ON DELETE RESTRICT
);

CREATE INDEX ix_notification_rejection_id ON notification (rejection_id);

CREATE INDEX ix_notification_request_id ON notification (request_id);

CREATE INDEX ix_notification_recipient_user_id ON notification (recipient_user_id);

CREATE INDEX ix_notification_schedule_id ON notification (schedule_id);

CREATE INDEX ix_notification_created_at ON notification (created_at);

CREATE INDEX ix_notification_feedback_id ON notification (feedback_id);

CREATE TABLE feedback_attachment (
	feedback_id VARCHAR(64) NOT NULL, 
	file_id VARCHAR(64) NOT NULL, 
	attached_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_feedback_attachment PRIMARY KEY (feedback_id, file_id), 
	CONSTRAINT fk_feedback_attachment_feedback_id_consumer_feedback FOREIGN KEY(feedback_id) REFERENCES consumer_feedback (feedback_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_feedback_attachment_file_id_file_asset FOREIGN KEY(file_id) REFERENCES file_asset (file_id) ON DELETE RESTRICT
);

CREATE TABLE quality_alert_delivery (
	delivery_id VARCHAR(64) NOT NULL, 
	alert_id VARCHAR(64) NOT NULL, 
	subscription_id VARCHAR(64) NOT NULL, 
	channel VARCHAR(255) NOT NULL, 
	status VARCHAR(255) NOT NULL, 
	attempt_count INTEGER NOT NULL, 
	sent_at TIMESTAMP WITH TIME ZONE, 
	last_error TEXT, 
	CONSTRAINT pk_quality_alert_delivery PRIMARY KEY (delivery_id), 
	CONSTRAINT fk_quality_alert_delivery_alert_id_quality_alert FOREIGN KEY(alert_id) REFERENCES quality_alert (alert_id) ON DELETE RESTRICT, 
	CONSTRAINT fk_quality_alert_delivery_subscription_id_lot_alert_sub_1f7e FOREIGN KEY(subscription_id) REFERENCES lot_alert_subscription (subscription_id) ON DELETE RESTRICT
);

CREATE INDEX ix_quality_alert_delivery_status ON quality_alert_delivery (status);

CREATE INDEX ix_quality_alert_delivery_alert_id ON quality_alert_delivery (alert_id);

CREATE INDEX ix_quality_alert_delivery_subscription_id ON quality_alert_delivery (subscription_id);

CREATE TABLE feedback_status_change (
	change_id VARCHAR(64) NOT NULL, 
	feedback_id VARCHAR(64) NOT NULL, 
	actor_id VARCHAR(64) NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	public_response VARCHAR(2000) NOT NULL, 
	reason VARCHAR(2000) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	CONSTRAINT pk_feedback_status_change PRIMARY KEY (change_id), 
	CONSTRAINT fk_feedback_status_change_feedback_id_consumer_feedback FOREIGN KEY(feedback_id) REFERENCES consumer_feedback (feedback_id), 
	CONSTRAINT fk_feedback_status_change_actor_id_user_account FOREIGN KEY(actor_id) REFERENCES user_account (user_id)
);
