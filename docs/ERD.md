# ERD từ schema thực tế

```mermaid
erDiagram
  ai_response_cache {
    string cache_key PK
    json response_json
    string expires_at
  }
  ai_usage {
    string usage_id PK
    string actor_id
    number tokens
    string provider
    string created_at
  }
  api_rate_bucket {
    string bucket_key PK
    number window PK
    number count
    string expires_at
  }
  chain_outbox {
    string event_id PK
    string entity_id
    string source_type
    string source_id
    string event_type
    json payload_json
    string payload_hash
    string status
    number attempts
    number chain_id
    string contract_address
    string signer
    number nonce
    string raw_transaction
    string tx_hash
    number block_number
    string block_hash
    string last_error
    string next_attempt_at
    string created_at
    string confirmed_at
  }
  crop_type {
    string crop_type_id PK
    string crop_name
    string variety
    string description
    string status
  }
  organization {
    string organization_id PK
    string name
    string org_type
    string address
    string phone
    string email
    string status
    string created_at
  }
  permission {
    string permission_id PK
    string resource_code
    string action_code
    string description
  }
  province_boundary {
    string code PK
    string name
    json geometry_json
    string source_url
    string license
    string imported_at
  }
  role {
    string role_id PK
    string role_code
    string role_name
    string status
  }
  schema_migration {
    string version PK
    string description
    string applied_at
  }
  smart_contract {
    string contract_id PK
    string contract_name
    string description
    string status
  }
  unit_of_measure {
    string uom_id PK
    string uom_code
    string uom_name
    string dimension
    string status
  }
  facility_unit {
    string unit_id PK
    string organization_id FK
    string unit_name
    string unit_type
    string status
  }
  organization ||--o{ facility_unit : "organization_id"
  planting_area {
    string area_id PK
    string organization_id FK
    string crop_type_id FK
    string area_uom_id FK
    string area_name
    number area_size
    json boundary_geojson
    string status
    string created_at
    string province_code
    string commune
    number record_version
  }
  crop_type ||--o{ planting_area : "crop_type_id"
  unit_of_measure ||--o{ planting_area : "area_uom_id"
  organization ||--o{ planting_area : "organization_id"
  smart_contract_version {
    string contract_version_id PK
    string contract_id FK
    number version_no
    json abi_json
    string bytecode_hash
    string created_at
  }
  smart_contract ||--o{ smart_contract_version : "contract_id"
  user_account {
    string user_id PK
    string organization_id FK
    string role_id FK
    string full_name
    string email
    string password_hash
    string status
    string created_at
    string expires_at
    string password_changed_at
    string locked_at
  }
  organization ||--o{ user_account : "organization_id"
  role ||--o{ user_account : "role_id"
  agricultural_input {
    string input_id PK
    string updated_by_user_id FK
    string input_type
    string input_name
    string registration_code
    string status
    string updated_at
  }
  user_account ||--o{ agricultural_input : "updated_by_user_id"
  audit_log {
    string audit_id PK
    string actor_user_id FK
    string actor_role_snapshot
    string action_type
    string entity_type
    string record_id
    json old_value_json
    json new_value_json
    string reason
    string event_category
    string outcome
    string source_ip
    string created_at
  }
  user_account |o--o{ audit_log : "actor_user_id"
  auth_session {
    string token PK
    string user_id FK
    string expires_at
    string created_at
  }
  user_account ||--o{ auth_session : "user_id"
  besu_node {
    string node_id PK
    string configured_by_user_id FK
    number chain_id
    string node_name
    string rpc_endpoint
    string status
  }
  user_account ||--o{ besu_node : "configured_by_user_id"
  contract_deployment {
    string deployment_id PK
    string contract_version_id FK
    string deployed_by_user_id FK
    number chain_id
    string contract_address
    string deployment_tx_hash
    string status
    string deployed_at
    string retired_at
  }
  smart_contract_version ||--o{ contract_deployment : "contract_version_id"
  user_account ||--o{ contract_deployment : "deployed_by_user_id"
  control_config_version {
    string config_key PK
    number version PK
    json payload_json
    string reason
    string actor_id FK
    string created_at
  }
  user_account ||--o{ control_config_version : "actor_id"
  crop_season {
    string season_id PK
    string area_id FK
    string season_name
    string start_date
    string end_date
    string status
    string variety
    number actual_area_ha
    string expected_harvest_date
    number expected_yield_kg
    number record_version
  }
  planting_area ||--o{ crop_season : "area_id"
  file_asset {
    string file_id PK
    string uploaded_by_user_id FK
    string file_name
    string storage_url
    string mime_type
    number file_size
    string checksum
    string uploaded_at
    string organization_id FK
  }
  user_account |o--o{ file_asset : "uploaded_by_user_id"
  organization |o--o{ file_asset : "organization_id"
  gs1_config {
    string config_id PK
    string configured_by_user_id FK
    string resolver_domain
    string batch_rule
    string status
    string created_at
  }
  user_account ||--o{ gs1_config : "configured_by_user_id"
  gs1_product {
    string product_id PK
    string crop_type_id FK
    string configured_by_user_id FK
    string gtin
    string product_name
    string status
  }
  crop_type ||--o{ gs1_product : "crop_type_id"
  user_account ||--o{ gs1_product : "configured_by_user_id"
  idempotency_request {
    string request_id PK
    string user_id FK
    string operation
    string idempotency_key
    string resource_id
    json response_json
    string request_hash
    string created_at
  }
  user_account ||--o{ idempotency_request : "user_id"
  llm_config {
    string llm_config_id PK
    string configured_by_user_id FK
    string endpoint
    string secret_ref
    string model_name
    number timeout_seconds
    string status
    string created_at
    string last_test_at
    string last_test_status
  }
  user_account ||--o{ llm_config : "configured_by_user_id"
  lot_transformation {
    string transformation_id PK
    string performed_by_user_id FK
    string transformation_type
    string performed_at
    string note
    number loss_kg
    number byproduct_kg
    string byproduct_note
  }
  user_account |o--o{ lot_transformation : "performed_by_user_id"
  packaging_specification {
    string spec_id PK
    string name
    number net_kg
    string status
    string created_by FK
    string created_at
  }
  user_account ||--o{ packaging_specification : "created_by"
  personnel {
    string personnel_id PK
    string organization_id FK
    string user_id FK
    string full_name
    string employee_code
    string status
  }
  user_account |o--o| personnel : "user_id"
  organization ||--o{ personnel : "organization_id"
  planting_incident {
    string incident_id PK
    string area_id FK
    string recorded_by_user_id FK
    string incident_type
    string description
    string yield_impact
    string quality_impact
    string occurred_at
  }
  user_account |o--o{ planting_incident : "recorded_by_user_id"
  planting_area ||--o{ planting_incident : "area_id"
  public_field_rule {
    string rule_id PK
    string updated_by_user_id FK
    string entity_type
    string field_path
    string is_public
    string updated_at
  }
  user_account ||--o{ public_field_rule : "updated_by_user_id"
  qa_checklist {
    string checklist_id PK
    string crop_type_id FK
    string created_by_user_id FK
    number version_no
    string status
    string created_at
    string activated_at
    string organization_id FK
    string standard_name
    string standard_source
  }
  organization |o--o{ qa_checklist : "organization_id"
  crop_type ||--o{ qa_checklist : "crop_type_id"
  user_account ||--o{ qa_checklist : "created_by_user_id"
  registry_event {
    string event_id PK
    string entity_id
    string area_id FK
    string event_type
    string actor_id FK
    json payload_json
    string created_at
  }
  planting_area ||--o{ registry_event : "area_id"
  user_account ||--o{ registry_event : "actor_id"
  role_permission {
    string role_id PK
    string permission_id PK
    string granted_by_user_id FK
    string granted_at
  }
  permission ||--o{ role_permission : "permission_id"
  user_account ||--o{ role_permission : "granted_by_user_id"
  role ||--o{ role_permission : "role_id"
  service_observation {
    string observation_id PK
    string service
    string status
    string detail
    string checked_at
    string actor_id FK
  }
  user_account |o--o{ service_observation : "actor_id"
  user_mfa_factor {
    string factor_id PK
    string user_id FK
    string factor_type
    string secret_ref
    string status
    string confirmed_at
    string created_at
  }
  user_account ||--o{ user_mfa_factor : "user_id"
  user_role_assignment {
    string user_id PK
    string role_id PK
    string organization_id PK
    string status
    string granted_by FK
    string created_at
    string updated_at
  }
  user_account |o--o{ user_role_assignment : "granted_by"
  organization ||--o{ user_role_assignment : "organization_id"
  user_account ||--o{ user_role_assignment : "user_id"
  role ||--o{ user_role_assignment : "role_id"
  besu_node_health {
    string health_id PK
    string node_id FK
    string checked_at
    number block_height
    number peer_count
    string sync_status
    string connection_status
    string error_message
  }
  besu_node ||--o{ besu_node_health : "node_id"
  cultivation_log {
    string log_id PK
    string area_id FK
    string season_id FK
    string created_by_user_id FK
    string copied_from_log_id FK
    string log_date
    string status
    string created_at
    string updated_at
  }
  crop_season |o--o{ cultivation_log : "season_id"
  planting_area ||--o{ cultivation_log : "area_id"
  user_account ||--o{ cultivation_log : "created_by_user_id"
  cultivation_log |o--o{ cultivation_log : "copied_from_log_id"
  harvest_lot {
    string lot_id PK
    string lot_code
    string area_id FK
    string season_id FK
    string created_by_user_id FK
    string uom_id FK
    string harvest_date
    number harvest_quantity
    string status
    string created_at
    number record_version
    string updated_at
    string packaging_spec_id FK
    string storage_location
    string quality_grade
    json packaging_json
    string initial_quality
    string harvest_notes
    string custodian_org_id FK
    string qa_org_id FK
    number available_kg
    string kind
  }
  organization |o--o{ harvest_lot : "custodian_org_id"
  crop_season ||--o{ harvest_lot : "season_id"
  planting_area ||--o{ harvest_lot : "area_id"
  packaging_specification |o--o{ harvest_lot : "packaging_spec_id"
  unit_of_measure |o--o{ harvest_lot : "uom_id"
  organization |o--o{ harvest_lot : "qa_org_id"
  user_account ||--o{ harvest_lot : "created_by_user_id"
  planting_incident_attachment {
    string incident_id PK
    string file_id PK
    string caption
  }
  file_asset ||--o{ planting_incident_attachment : "file_id"
  planting_incident ||--o{ planting_incident_attachment : "incident_id"
  qa_checklist_item {
    string item_id PK
    string checklist_id FK
    string criterion_code
    string criterion_text
    string is_required
    number display_order
    json test_definition_json
  }
  qa_checklist |o--o{ qa_checklist_item : "checklist_id"
  ai_analysis_run {
    string run_id PK
    string lot_id FK
    string triggered_by_user_id FK
    string llm_config_id FK
    string status
    string started_at
    string completed_at
    json source_payload_json
    string error_message
  }
  user_account ||--o{ ai_analysis_run : "triggered_by_user_id"
  llm_config |o--o{ ai_analysis_run : "llm_config_id"
  harvest_lot ||--o{ ai_analysis_run : "lot_id"
  batch_edge {
    string edge_id PK
    string transformation_id FK
    string parent_id FK
    string child_id FK
    number quantity_kg
  }
  harvest_lot ||--o{ batch_edge : "child_id"
  harvest_lot ||--o{ batch_edge : "parent_id"
  lot_transformation ||--o{ batch_edge : "transformation_id"
  control_case {
    string case_id PK
    string lot_id FK
    string owner_org_id FK
    string assignee_id FK
    string title
    string severity
    string impact
    string status
    string due_at
    number record_version
    string created_by FK
    string created_at
    string updated_at
  }
  organization ||--o{ control_case : "owner_org_id"
  user_account ||--o{ control_case : "created_by"
  harvest_lot ||--o{ control_case : "lot_id"
  user_account |o--o{ control_case : "assignee_id"
  cultivation_activity {
    string activity_id PK
    string log_id FK
    string uom_id FK
    string performed_by_user_id FK
    string activity_type
    string activity_detail
    number quantity
    string performer_name
    string activity_at
    json activity_data_json
  }
  unit_of_measure |o--o{ cultivation_activity : "uom_id"
  user_account |o--o{ cultivation_activity : "performed_by_user_id"
  cultivation_log ||--o{ cultivation_activity : "log_id"
  cultivation_log_version {
    string version_id PK
    string log_id FK
    number version_no
    string changed_by_user_id FK
    json snapshot_json
    string change_reason
    string created_at
  }
  cultivation_log ||--o{ cultivation_log_version : "log_id"
  user_account ||--o{ cultivation_log_version : "changed_by_user_id"
  farming_task {
    string task_id PK
    string season_id FK
    string created_by_user_id FK
    string activity_type
    string title
    string planned_at
    string status
    string notes
    string completed_log_id FK
    number record_version
    string created_at
    string updated_at
  }
  cultivation_log |o--o{ farming_task : "completed_log_id"
  user_account ||--o{ farming_task : "created_by_user_id"
  crop_season ||--o{ farming_task : "season_id"
  harvest_schedule {
    string schedule_id PK
    string area_id FK
    string target_lot_id FK
    string producer_org_id FK
    string facility_org_id FK
    string created_by_user_id FK
    string uom_id FK
    string planned_harvest_at
    number estimated_quantity
    string status
    string created_at
  }
  planting_area ||--o{ harvest_schedule : "area_id"
  organization ||--o{ harvest_schedule : "producer_org_id"
  harvest_lot |o--o{ harvest_schedule : "target_lot_id"
  unit_of_measure |o--o{ harvest_schedule : "uom_id"
  user_account ||--o{ harvest_schedule : "created_by_user_id"
  organization ||--o{ harvest_schedule : "facility_org_id"
  lot_cultivation_log {
    string lot_id PK
    string log_id PK
    string linked_at
  }
  cultivation_log ||--o{ lot_cultivation_log : "log_id"
  harvest_lot ||--o{ lot_cultivation_log : "lot_id"
  lot_document {
    string document_id PK
    string lot_id FK
    string file_id FK
    string uploaded_by_user_id FK
    string document_type
    string uploaded_at
    string is_public
  }
  harvest_lot ||--o{ lot_document : "lot_id"
  user_account |o--o{ lot_document : "uploaded_by_user_id"
  file_asset ||--o{ lot_document : "file_id"
  lot_handover {
    string handover_id PK
    string lot_id FK
    string from_org_id FK
    string to_org_id FK
    string handed_by_user_id FK
    string handover_type
    string status
    string handed_over_at
    string note
    number returned_kg
    string response_note
    string source_lot_id FK
    number quantity_kg
  }
  organization ||--o{ lot_handover : "to_org_id"
  harvest_lot |o--o{ lot_handover : "source_lot_id"
  organization ||--o{ lot_handover : "from_org_id"
  harvest_lot ||--o{ lot_handover : "lot_id"
  user_account ||--o{ lot_handover : "handed_by_user_id"
  lot_processing_step {
    string step_id PK
    string lot_id FK
    string recorded_by_user_id FK
    string step_type
    string started_at
    string completed_at
    string details
    string status
  }
  user_account |o--o{ lot_processing_step : "recorded_by_user_id"
  harvest_lot ||--o{ lot_processing_step : "lot_id"
  lot_transformation_detail {
    string detail_id PK
    string transformation_id FK
    string lot_id FK
    string uom_id FK
    string lot_role
    number quantity
  }
  harvest_lot ||--o{ lot_transformation_detail : "lot_id"
  unit_of_measure |o--o{ lot_transformation_detail : "uom_id"
  lot_transformation ||--o{ lot_transformation_detail : "transformation_id"
  organization_certificate {
    string certificate_id PK
    string organization_id FK
    string file_id FK
    string uploaded_by_user_id FK
    string certificate_type
    string certificate_no
    string issuer_name
    string valid_from
    string valid_to
    string is_public
    string lot_id FK
    string scope_text
    string issued_on
    string certificate_kind
  }
  file_asset ||--o{ organization_certificate : "file_id"
  organization ||--o{ organization_certificate : "organization_id"
  user_account |o--o{ organization_certificate : "uploaded_by_user_id"
  harvest_lot |o--o{ organization_certificate : "lot_id"
  product_recall {
    string recall_id PK
    string root_lot_id FK
    string actor_id FK
    string reason
    string action
    string created_at
  }
  harvest_lot ||--o{ product_recall : "root_lot_id"
  user_account ||--o{ product_recall : "actor_id"
  stock_dispatch {
    string dispatched_at
    string note
    number unit_count
    string dispatch_id PK
    string lot_id FK
    string actor_id FK
    string recipient_org_id FK
    number quantity_kg
    string created_at
  }
  harvest_lot ||--o{ stock_dispatch : "lot_id"
  user_account ||--o{ stock_dispatch : "actor_id"
  organization ||--o{ stock_dispatch : "recipient_org_id"
  supplement_request {
    string request_id PK
    string lot_id FK
    string requested_by_user_id FK
    string target_org_id FK
    string target_unit_id FK
    string request_content
    string status
    string created_at
    string due_at
  }
  user_account ||--o{ supplement_request : "requested_by_user_id"
  organization ||--o{ supplement_request : "target_org_id"
  harvest_lot ||--o{ supplement_request : "lot_id"
  facility_unit |o--o{ supplement_request : "target_unit_id"
  supply_chain_event {
    string event_id PK
    string lot_id FK
    string recorded_by_user_id FK
    string event_type
    string location_label
    string occurred_at
    string recorded_at
    string description
    json facts_json
  }
  user_account |o--o{ supply_chain_event : "recorded_by_user_id"
  harvest_lot ||--o{ supply_chain_event : "lot_id"
  trace_dossier {
    string dossier_id PK
    string lot_id FK
    string created_by_user_id FK
    string status
    string created_at
  }
  user_account ||--o{ trace_dossier : "created_by_user_id"
  harvest_lot ||--o| trace_dossier : "lot_id"
  ai_alert {
    string alert_id PK
    string run_id FK
    string alert_type
    string severity
    string description
    string recommended_action
    string status
    string created_at
    string assigned_to FK
    string reviewed_at
    number risk_score
    json evidence_json
    string method_version
    string reviewed_by FK
    string review_note
  }
  user_account |o--o{ ai_alert : "reviewed_by"
  ai_analysis_run ||--o{ ai_alert : "run_id"
  user_account |o--o{ ai_alert : "assigned_to"
  ai_dossier_draft {
    string draft_id PK
    string run_id FK
    number version_no
    json draft_content_json
    string status
    string created_at
  }
  ai_analysis_run ||--o{ ai_dossier_draft : "run_id"
  coa_certificate {
    string coa_id PK
    string document_id FK
    string laboratory_name
    string analysis_type
    string certificate_no
    string issued_at
  }
  lot_document ||--o| coa_certificate : "document_id"
  control_case_change {
    string change_id PK
    string case_id FK
    string actor_id FK
    json snapshot_json
    string reason
    string created_at
  }
  user_account ||--o{ control_case_change : "actor_id"
  control_case ||--o{ control_case_change : "case_id"
  cultivation_activity_attachment {
    string activity_id PK
    string file_id PK
    string caption
    string attached_at
  }
  file_asset ||--o{ cultivation_activity_attachment : "file_id"
  cultivation_activity ||--o{ cultivation_activity_attachment : "activity_id"
  cultivation_activity_input {
    string activity_input_id PK
    string activity_id FK
    string input_id FK
    string uom_id FK
    number quantity
  }
  agricultural_input ||--o{ cultivation_activity_input : "input_id"
  unit_of_measure |o--o{ cultivation_activity_input : "uom_id"
  cultivation_activity ||--o{ cultivation_activity_input : "activity_id"
  log_correction_request {
    string request_id PK
    string log_id FK
    string requested_by_user_id FK
    string reviewed_by_user_id FK
    string resulting_version_id FK
    string reason
    json proposed_changes_json
    string status
    string requested_at
    string reviewed_at
  }
  user_account |o--o{ log_correction_request : "reviewed_by_user_id"
  cultivation_log_version |o--o| log_correction_request : "resulting_version_id"
  cultivation_log ||--o{ log_correction_request : "log_id"
  user_account ||--o{ log_correction_request : "requested_by_user_id"
  lot_incident {
    string incident_id PK
    string lot_id FK
    string step_id FK
    string recorded_by_user_id FK
    string uom_id FK
    string incident_type
    number affected_quantity
    string occurred_at
    string description
    number delta_kg
    number stock_before_kg
    number stock_after_kg
  }
  lot_processing_step |o--o{ lot_incident : "step_id"
  user_account |o--o{ lot_incident : "recorded_by_user_id"
  harvest_lot ||--o{ lot_incident : "lot_id"
  unit_of_measure |o--o{ lot_incident : "uom_id"
  lot_loss_record {
    string loss_id PK
    string lot_id FK
    string step_id FK
    string uom_id FK
    string recorded_by_user_id FK
    number input_quantity
    number output_quantity
    number loss_quantity
    number loss_rate
    string recorded_at
  }
  user_account |o--o{ lot_loss_record : "recorded_by_user_id"
  harvest_lot ||--o{ lot_loss_record : "lot_id"
  lot_processing_step |o--o{ lot_loss_record : "step_id"
  unit_of_measure |o--o{ lot_loss_record : "uom_id"
  lot_receipt {
    string receipt_id PK
    string handover_id FK
    string received_by_user_id FK
    string uom_id FK
    number actual_quantity
    string received_at
    string note
    number expected_quantity
    number loss_quantity
    number returned_quantity
    string difference_disposition
  }
  user_account ||--o{ lot_receipt : "received_by_user_id"
  lot_handover |o--o| lot_receipt : "handover_id"
  unit_of_measure |o--o{ lot_receipt : "uom_id"
  lot_status_history {
    string status_history_id PK
    string lot_id FK
    string handover_id FK
    string changed_by_user_id FK
    string old_status
    string new_status
    string changed_at
    string reason
  }
  lot_handover |o--o{ lot_status_history : "handover_id"
  user_account ||--o{ lot_status_history : "changed_by_user_id"
  harvest_lot ||--o{ lot_status_history : "lot_id"
  process_assignment {
    string assignment_id PK
    string step_id FK
    string personnel_id FK
    string unit_id FK
    string assigned_by_user_id FK
    string assigned_at
    string note
  }
  personnel |o--o{ process_assignment : "personnel_id"
  facility_unit |o--o{ process_assignment : "unit_id"
  user_account ||--o{ process_assignment : "assigned_by_user_id"
  lot_processing_step |o--o{ process_assignment : "step_id"
  recall_lot {
    string recall_id PK
    string lot_id PK
    string previous_status
  }
  harvest_lot ||--o{ recall_lot : "lot_id"
  product_recall ||--o{ recall_lot : "recall_id"
  storage_condition_record {
    string storage_record_id PK
    string lot_id FK
    string step_id FK
    string recorded_by_user_id FK
    number temperature_c
    number humidity_pct
    string measured_at
  }
  harvest_lot ||--o{ storage_condition_record : "lot_id"
  user_account |o--o{ storage_condition_record : "recorded_by_user_id"
  lot_processing_step |o--o{ storage_condition_record : "step_id"
  supplement_response {
    string response_id PK
    string request_id FK
    string responded_by_user_id FK
    string response_content
    string submitted_at
  }
  user_account ||--o{ supplement_response : "responded_by_user_id"
  supplement_request ||--o{ supplement_response : "request_id"
  ai_source_reference {
    string source_ref_id PK
    string draft_id FK
    string source_entity_type
    string source_record_id
    string source_field
    json source_snapshot_json
  }
  ai_dossier_draft |o--o{ ai_source_reference : "draft_id"
  lot_incident_attachment {
    string incident_id PK
    string file_id PK
    string caption
  }
  lot_incident ||--o{ lot_incident_attachment : "incident_id"
  file_asset ||--o{ lot_incident_attachment : "file_id"
  trace_dossier_version {
    string dossier_version_id PK
    string dossier_id FK
    string draft_id FK
    string edited_by_user_id FK
    number version_no
    json content_json
    string change_reason
    string created_at
  }
  ai_dossier_draft |o--o{ trace_dossier_version : "draft_id"
  user_account ||--o{ trace_dossier_version : "edited_by_user_id"
  trace_dossier ||--o{ trace_dossier_version : "dossier_id"
  dossier_translation {
    string translation_id PK
    string dossier_version_id FK
    string language_code
    json translated_content_json
    string updated_at
  }
  trace_dossier_version ||--o{ dossier_translation : "dossier_version_id"
  qa_inspection {
    string stage
    string inspection_id PK
    string lot_id FK
    string dossier_version_id FK
    string qa_org_id FK
    string assigned_to FK
    string checklist_id FK
    string hold_recall_id FK
    string priority
    string status
    json draft_json
    number record_version
    string submitted_at
    string accepted_at
    string updated_at
  }
  harvest_lot ||--o{ qa_inspection : "lot_id"
  qa_checklist |o--o{ qa_inspection : "checklist_id"
  user_account |o--o{ qa_inspection : "assigned_to"
  product_recall |o--o{ qa_inspection : "hold_recall_id"
  organization ||--o{ qa_inspection : "qa_org_id"
  trace_dossier_version ||--o| qa_inspection : "dossier_version_id"
  qa_review {
    string review_id PK
    string dossier_version_id FK
    string checklist_id FK
    string reviewed_by_user_id FK
    string decision
    string reason
    string reviewed_at
  }
  qa_checklist |o--o{ qa_review : "checklist_id"
  trace_dossier_version ||--o{ qa_review : "dossier_version_id"
  user_account |o--o{ qa_review : "reviewed_by_user_id"
  blockchain_evidence {
    string evidence_id PK
    string review_id FK
    string deployment_id FK
    string payload_hash
    string hash_algorithm
    string canonicalization_version
    string idempotency_key
    string status
    string created_at
    string finalized_at
  }
  contract_deployment ||--o{ blockchain_evidence : "deployment_id"
  qa_review ||--o| blockchain_evidence : "review_id"
  qa_check_result {
    string result_id PK
    string review_id FK
    string item_id FK
    string result
    string note
    string checked_at
    json measurement_json
  }
  qa_checklist_item ||--o{ qa_check_result : "item_id"
  qa_review ||--o{ qa_check_result : "review_id"
  qa_inspection_report {
    string stage
    string report_id PK
    string lot_id FK
    string inspection_id FK
    string qa_org_id FK
    string review_id FK
    string corrects_report_id FK
    string decision
    string reason
    json snapshot_json
    string issued_by FK
    string issued_at
  }
  user_account ||--o{ qa_inspection_report : "issued_by"
  organization ||--o{ qa_inspection_report : "qa_org_id"
  qa_inspection |o--o{ qa_inspection_report : "inspection_id"
  qa_inspection_report |o--o{ qa_inspection_report : "corrects_report_id"
  harvest_lot ||--o{ qa_inspection_report : "lot_id"
  qa_review |o--o{ qa_inspection_report : "review_id"
  qa_rejection {
    string rejection_id PK
    string review_id FK
    string minutes_file_id FK
    string violation_detail
    string status
    string created_at
    string closed_at
  }
  file_asset |o--o{ qa_rejection : "minutes_file_id"
  qa_review ||--o| qa_rejection : "review_id"
  blockchain_tx_attempt {
    string attempt_id PK
    string evidence_id FK
    number attempt_no
    string tx_hash
    string status
    string submitted_at
    string confirmed_at
    number block_number
    string error_message
  }
  blockchain_evidence ||--o{ blockchain_tx_attempt : "evidence_id"
  qa_remediation {
    string remediation_id PK
    string rejection_id FK
    string performed_by_user_id FK
    string reviewed_by_user_id FK
    string action_type
    string result_detail
    string status
    string submitted_at
    string reviewed_at
  }
  user_account |o--o{ qa_remediation : "performed_by_user_id"
  qa_rejection ||--o{ qa_remediation : "rejection_id"
  user_account |o--o{ qa_remediation : "reviewed_by_user_id"
  qr_code {
    string qr_id PK
    string lot_id FK
    string product_id FK
    string config_id FK
    string evidence_id FK
    string batch_code
    string canonical_uri
    string status
    string issued_at
  }
  gs1_product |o--o{ qr_code : "product_id"
  harvest_lot ||--o| qr_code : "lot_id"
  gs1_config ||--o{ qr_code : "config_id"
  blockchain_evidence ||--o{ qr_code : "evidence_id"
  verification_status_event {
    string verification_event_id PK
    string evidence_id FK
    string actor_user_id FK
    string new_status
    string reason
    string created_at
  }
  blockchain_evidence ||--o{ verification_status_event : "evidence_id"
  user_account |o--o{ verification_status_event : "actor_user_id"
  consumer_feedback {
    string feedback_id PK
    string qr_id FK
    string feedback_type
    string description
    string status
    string created_at
    string tracking_digest
    string submitted_by FK
    string assigned_org_id FK
    string public_response
    number record_version
    string updated_at
  }
  user_account |o--o{ consumer_feedback : "submitted_by"
  organization |o--o{ consumer_feedback : "assigned_org_id"
  qr_code ||--o{ consumer_feedback : "qr_id"
  lot_alert_subscription {
    string subscription_id PK
    string qr_id FK
    string contact_type
    string contact_value_encrypted
    string consent_version
    string consented_at
    string status
    string unsubscribed_at
  }
  qr_code ||--o{ lot_alert_subscription : "qr_id"
  quality_alert {
    string alert_id PK
    string lot_id FK
    string verification_event_id FK
    string raised_by_user_id FK
    string alert_message
    string severity
    string created_at
  }
  verification_status_event |o--o{ quality_alert : "verification_event_id"
  user_account ||--o{ quality_alert : "raised_by_user_id"
  harvest_lot ||--o{ quality_alert : "lot_id"
  feedback_attachment {
    string feedback_id PK
    string file_id PK
    string attached_at
  }
  consumer_feedback ||--o{ feedback_attachment : "feedback_id"
  file_asset ||--o{ feedback_attachment : "file_id"
  feedback_status_change {
    string change_id PK
    string feedback_id FK
    string actor_id FK
    string status
    string public_response
    string reason
    string created_at
  }
  user_account ||--o{ feedback_status_change : "actor_id"
  consumer_feedback ||--o{ feedback_status_change : "feedback_id"
  notification {
    string notification_id PK
    string recipient_user_id FK
    string schedule_id FK
    string request_id FK
    string rejection_id FK
    string feedback_id FK
    string notification_type
    string title
    string message
    string created_at
    string read_at
    string entity_id
    string deep_link
  }
  qa_rejection |o--o{ notification : "rejection_id"
  harvest_schedule |o--o{ notification : "schedule_id"
  user_account ||--o{ notification : "recipient_user_id"
  supplement_request |o--o{ notification : "request_id"
  consumer_feedback |o--o{ notification : "feedback_id"
  quality_alert_delivery {
    string delivery_id PK
    string alert_id FK
    string subscription_id FK
    string channel
    string status
    number attempt_count
    string sent_at
    string last_error
  }
  lot_alert_subscription ||--o{ quality_alert_delivery : "subscription_id"
  quality_alert ||--o{ quality_alert_delivery : "alert_id"
```
