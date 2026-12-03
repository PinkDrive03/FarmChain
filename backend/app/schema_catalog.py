from __future__ import annotations

"""Logical FarmChain schema transcribed from the approved relational-schema workbook.

Format per line: table|column:key:reference,...
The database layer infers portable SQL types from column semantics and applies
the declared PK, FK and unique constraints. Keeping the catalogue data-only
makes the complete 75-table design reviewable without duplicating DDL.
"""

SCHEMA_SPEC = r"""organization|organization_id:PK:-,name:-:-,org_type:-:-,address:-:-,phone:-:-,email:-:-,status:-:-,created_at:-:-
user_account|user_id:PK:-,organization_id:FK:organization.organization_id,role_id:FK:role.role_id,full_name:-:-,email:UQ:-,password_hash:-:-,status:-:-,created_at:-:-,expires_at:-:-,password_changed_at:-:-,locked_at:-:-
personnel|personnel_id:PK:-,organization_id:FK:organization.organization_id,user_id:FK?/UQ:user_account.user_id,full_name:-:-,employee_code:-:-,status:-:-
facility_unit|unit_id:PK:-,organization_id:FK:organization.organization_id,unit_name:-:-,unit_type:-:-,status:-:-
crop_type|crop_type_id:PK:-,crop_name:UQ:-,variety:-:-,description:-:-
unit_of_measure|uom_id:PK:-,uom_code:UQ:-,uom_name:-:-,dimension:-:-
planting_area|area_id:PK:-,organization_id:FK:organization.organization_id,crop_type_id:FK:crop_type.crop_type_id,area_uom_id:FK:unit_of_measure.uom_id,area_name:-:-,area_size:-:-,boundary_geojson:-:-,status:-:-,created_at:-:-
crop_season|season_id:PK:-,area_id:FK:planting_area.area_id,season_name:-:-,start_date:-:-,end_date:-:-,status:-:-
cultivation_log|log_id:PK:-,area_id:FK:planting_area.area_id,season_id:FK?:crop_season.season_id,created_by_user_id:FK:user_account.user_id,copied_from_log_id:FK?:cultivation_log.log_id,log_date:-:-,status:-:-,created_at:-:-,updated_at:-:-
cultivation_activity|activity_id:PK:-,log_id:FK:cultivation_log.log_id,uom_id:FK?:unit_of_measure.uom_id,performed_by_user_id:FK?:user_account.user_id,activity_type:-:-,activity_detail:-:-,quantity:-:-,performer_name:-:-,activity_at:-:-
cultivation_log_version|version_id:PK:-,log_id:FK:cultivation_log.log_id,version_no:-:-,changed_by_user_id:FK:user_account.user_id,snapshot_json:-:-,change_reason:-:-,created_at:-:-
log_correction_request|request_id:PK:-,log_id:FK:cultivation_log.log_id,requested_by_user_id:FK:user_account.user_id,reviewed_by_user_id:FK?:user_account.user_id,resulting_version_id:FK?/UQ:cultivation_log_version.version_id,reason:-:-,proposed_changes_json:-:-,status:-:-,requested_at:-:-,reviewed_at:-:-
file_asset|file_id:PK:-,uploaded_by_user_id:FK?:user_account.user_id,file_name:-:-,storage_url:-:-,mime_type:-:-,file_size:-:-,checksum:-:-,uploaded_at:-:-
cultivation_activity_attachment|activity_id:PK/FK:cultivation_activity.activity_id,file_id:PK/FK:file_asset.file_id,caption:-:-,attached_at:-:-
planting_incident|incident_id:PK:-,area_id:FK:planting_area.area_id,recorded_by_user_id:FK:user_account.user_id,incident_type:-:-,description:-:-,yield_impact:-:-,quality_impact:-:-,occurred_at:-:-
planting_incident_attachment|incident_id:PK/FK:planting_incident.incident_id,file_id:PK/FK:file_asset.file_id,caption:-:-
harvest_lot|lot_id:PK:-,lot_code:UQ:-,area_id:FK:planting_area.area_id,season_id:FK:crop_season.season_id,created_by_user_id:FK:user_account.user_id,uom_id:FK:unit_of_measure.uom_id,harvest_date:-:-,harvest_quantity:-:-,status:-:-,created_at:-:-
lot_cultivation_log|lot_id:PK/FK:harvest_lot.lot_id,log_id:PK/FK:cultivation_log.log_id,linked_at:-:-
harvest_schedule|schedule_id:PK:-,area_id:FK:planting_area.area_id,target_lot_id:FK?:harvest_lot.lot_id,producer_org_id:FK:organization.organization_id,facility_org_id:FK:organization.organization_id,created_by_user_id:FK:user_account.user_id,uom_id:FK:unit_of_measure.uom_id,planned_harvest_at:-:-,estimated_quantity:-:-,status:-:-,created_at:-:-
lot_handover|handover_id:PK:-,lot_id:FK:harvest_lot.lot_id,from_org_id:FK:organization.organization_id,to_org_id:FK:organization.organization_id,handed_by_user_id:FK:user_account.user_id,handover_type:-:-,status:-:-,handed_over_at:-:-,note:-:-
lot_receipt|receipt_id:PK:-,handover_id:FK/UQ:lot_handover.handover_id,received_by_user_id:FK:user_account.user_id,uom_id:FK:unit_of_measure.uom_id,actual_quantity:-:-,received_at:-:-,note:-:-
lot_status_history|status_history_id:PK:-,lot_id:FK:harvest_lot.lot_id,handover_id:FK?:lot_handover.handover_id,changed_by_user_id:FK:user_account.user_id,old_status:-:-,new_status:-:-,changed_at:-:-,reason:-:-
lot_processing_step|step_id:PK:-,lot_id:FK:harvest_lot.lot_id,recorded_by_user_id:FK?:user_account.user_id,step_type:-:-,started_at:-:-,completed_at:-:-,details:-:-,status:-:-
process_assignment|assignment_id:PK:-,step_id:FK:lot_processing_step.step_id,personnel_id:FK?:personnel.personnel_id,unit_id:FK?:facility_unit.unit_id,assigned_by_user_id:FK:user_account.user_id,assigned_at:-:-,note:-:-
lot_document|document_id:PK:-,lot_id:FK:harvest_lot.lot_id,file_id:FK:file_asset.file_id,uploaded_by_user_id:FK:user_account.user_id,document_type:-:-,uploaded_at:-:-,is_public:-:-
lot_loss_record|loss_id:PK:-,lot_id:FK:harvest_lot.lot_id,step_id:FK:lot_processing_step.step_id,uom_id:FK:unit_of_measure.uom_id,recorded_by_user_id:FK:user_account.user_id,input_quantity:-:-,output_quantity:-:-,loss_quantity:-:-,loss_rate:-:-,recorded_at:-:-
storage_condition_record|storage_record_id:PK:-,lot_id:FK:harvest_lot.lot_id,step_id:FK:lot_processing_step.step_id,recorded_by_user_id:FK:user_account.user_id,temperature_c:-:-,humidity_pct:-:-,measured_at:-:-
lot_transformation|transformation_id:PK:-,performed_by_user_id:FK:user_account.user_id,transformation_type:-:-,performed_at:-:-,note:-:-
lot_transformation_detail|detail_id:PK:-,transformation_id:FK:lot_transformation.transformation_id,lot_id:FK:harvest_lot.lot_id,uom_id:FK:unit_of_measure.uom_id,lot_role:-:-,quantity:-:-
lot_incident|incident_id:PK:-,lot_id:FK:harvest_lot.lot_id,step_id:FK?:lot_processing_step.step_id,recorded_by_user_id:FK:user_account.user_id,uom_id:FK?:unit_of_measure.uom_id,incident_type:-:-,affected_quantity:-:-,occurred_at:-:-,description:-:-
lot_incident_attachment|incident_id:PK/FK:lot_incident.incident_id,file_id:PK/FK:file_asset.file_id,caption:-:-
ai_analysis_run|run_id:PK:-,lot_id:FK:harvest_lot.lot_id,triggered_by_user_id:FK:user_account.user_id,llm_config_id:FK?:llm_config.llm_config_id,status:-:-,started_at:-:-,completed_at:-:-,source_payload_json:-:-,error_message:-:-
ai_dossier_draft|draft_id:PK:-,run_id:FK:ai_analysis_run.run_id,version_no:-:-,draft_content_json:-:-,status:-:-,created_at:-:-
ai_alert|alert_id:PK:-,run_id:FK:ai_analysis_run.run_id,alert_type:-:-,severity:-:-,description:-:-,recommended_action:-:-,status:-:-,created_at:-:-
ai_source_reference|source_ref_id:PK:-,draft_id:FK:ai_dossier_draft.draft_id,source_entity_type:-:-,source_record_id:-:-,source_field:-:-,source_snapshot_json:-:-
supplement_request|request_id:PK:-,lot_id:FK:harvest_lot.lot_id,requested_by_user_id:FK:user_account.user_id,target_org_id:FK:organization.organization_id,target_unit_id:FK?:facility_unit.unit_id,request_content:-:-,status:-:-,created_at:-:-,due_at:-:-
supplement_response|response_id:PK:-,request_id:FK:supplement_request.request_id,responded_by_user_id:FK:user_account.user_id,response_content:-:-,submitted_at:-:-
notification|notification_id:PK:-,recipient_user_id:FK:user_account.user_id,schedule_id:FK?:harvest_schedule.schedule_id,request_id:FK?:supplement_request.request_id,rejection_id:FK?:qa_rejection.rejection_id,feedback_id:FK?:consumer_feedback.feedback_id,notification_type:-:-,title:-:-,message:-:-,created_at:-:-,read_at:-:-
audit_log|audit_id:PK:-,actor_user_id:FK?:user_account.user_id,actor_role_snapshot:-:-,action_type:-:-,entity_type:-:-,record_id:-:-,old_value_json:-:-,new_value_json:-:-,reason:-:-,event_category:-:-,outcome:-:-,source_ip:-:-,created_at:-:-
trace_dossier|dossier_id:PK:-,lot_id:FK/UQ:harvest_lot.lot_id,created_by_user_id:FK:user_account.user_id,status:-:-,created_at:-:-
trace_dossier_version|dossier_version_id:PK:-,dossier_id:FK:trace_dossier.dossier_id,draft_id:FK?:ai_dossier_draft.draft_id,edited_by_user_id:FK:user_account.user_id,version_no:-:-,content_json:-:-,change_reason:-:-,created_at:-:-
qa_review|review_id:PK:-,dossier_version_id:FK:trace_dossier_version.dossier_version_id,checklist_id:FK?:qa_checklist.checklist_id,reviewed_by_user_id:FK:user_account.user_id,decision:-:-,reason:-:-,reviewed_at:-:-
qr_code|qr_id:PK:-,lot_id:FK:harvest_lot.lot_id,product_id:FK:gs1_product.product_id,config_id:FK:gs1_config.config_id,evidence_id:FK:blockchain_evidence.evidence_id,batch_code:-:-,canonical_uri:UQ:-,status:-:-,issued_at:-:-
blockchain_evidence|evidence_id:PK:-,review_id:FK/UQ:qa_review.review_id,deployment_id:FK:contract_deployment.deployment_id,payload_hash:-:-,hash_algorithm:-:-,canonicalization_version:-:-,idempotency_key:UQ:-,status:-:-,created_at:-:-,finalized_at:-:-
blockchain_tx_attempt|attempt_id:PK:-,evidence_id:FK:blockchain_evidence.evidence_id,attempt_no:-:-,tx_hash:-:-,status:-:-,submitted_at:-:-,confirmed_at:-:-,block_number:-:-,error_message:-:-
qa_rejection|rejection_id:PK:-,review_id:FK/UQ:qa_review.review_id,minutes_file_id:FK?:file_asset.file_id,violation_detail:-:-,status:-:-,created_at:-:-,closed_at:-:-
qa_remediation|remediation_id:PK:-,rejection_id:FK:qa_rejection.rejection_id,performed_by_user_id:FK:user_account.user_id,reviewed_by_user_id:FK?:user_account.user_id,action_type:-:-,result_detail:-:-,status:-:-,submitted_at:-:-,reviewed_at:-:-
qa_checklist|checklist_id:PK:-,crop_type_id:FK:crop_type.crop_type_id,created_by_user_id:FK:user_account.user_id,version_no:-:-,status:-:-,created_at:-:-,activated_at:-:-
qa_checklist_item|item_id:PK:-,checklist_id:FK:qa_checklist.checklist_id,criterion_code:-:-,criterion_text:-:-,is_required:-:-,display_order:-:-
qa_check_result|result_id:PK:-,review_id:FK:qa_review.review_id,item_id:FK:qa_checklist_item.item_id,result:-:-,note:-:-,checked_at:-:-
coa_certificate|coa_id:PK:-,document_id:FK/UQ:lot_document.document_id,laboratory_name:-:-,analysis_type:-:-,certificate_no:-:-,issued_at:-:-
verification_status_event|verification_event_id:PK:-,evidence_id:FK:blockchain_evidence.evidence_id,actor_user_id:FK?:user_account.user_id,new_status:-:-,reason:-:-,created_at:-:-
gs1_product|product_id:PK:-,crop_type_id:FK:crop_type.crop_type_id,configured_by_user_id:FK:user_account.user_id,gtin:UQ:-,product_name:-:-,status:-:-
gs1_config|config_id:PK:-,configured_by_user_id:FK:user_account.user_id,resolver_domain:-:-,batch_rule:-:-,status:-:-,created_at:-:-
organization_certificate|certificate_id:PK:-,organization_id:FK:organization.organization_id,file_id:FK:file_asset.file_id,uploaded_by_user_id:FK:user_account.user_id,certificate_type:-:-,certificate_no:-:-,issuer_name:-:-,valid_from:-:-,valid_to:-:-,is_public:-:-
public_field_rule|rule_id:PK:-,updated_by_user_id:FK:user_account.user_id,entity_type:-:-,field_path:-:-,is_public:-:-,updated_at:-:-
supply_chain_event|event_id:PK:-,lot_id:FK:harvest_lot.lot_id,recorded_by_user_id:FK?:user_account.user_id,event_type:-:-,location_label:-:-,occurred_at:-:-,recorded_at:-:-,description:-:-
dossier_translation|translation_id:PK:-,dossier_version_id:FK:trace_dossier_version.dossier_version_id,language_code:-:-,translated_content_json:-:-,updated_at:-:-
consumer_feedback|feedback_id:PK:-,qr_id:FK:qr_code.qr_id,feedback_type:-:-,description:-:-,status:-:-,created_at:-:-
feedback_attachment|feedback_id:PK/FK:consumer_feedback.feedback_id,file_id:PK/FK:file_asset.file_id,attached_at:-:-
lot_alert_subscription|subscription_id:PK:-,qr_id:FK:qr_code.qr_id,contact_type:-:-,contact_value_encrypted:-:-,consent_version:-:-,consented_at:-:-,status:-:-,unsubscribed_at:-:-
quality_alert|alert_id:PK:-,lot_id:FK:harvest_lot.lot_id,verification_event_id:FK?:verification_status_event.verification_event_id,raised_by_user_id:FK:user_account.user_id,alert_message:-:-,severity:-:-,created_at:-:-
quality_alert_delivery|delivery_id:PK:-,alert_id:FK:quality_alert.alert_id,subscription_id:FK:lot_alert_subscription.subscription_id,channel:-:-,status:-:-,attempt_count:-:-,sent_at:-:-,last_error:-:-
user_mfa_factor|factor_id:PK:-,user_id:FK:user_account.user_id,factor_type:-:-,secret_ref:-:-,status:-:-,confirmed_at:-:-,created_at:-:-
role|role_id:PK:-,role_code:UQ:-,role_name:-:-,status:-:-
permission|permission_id:PK:-,resource_code:-:-,action_code:-:-,description:-:-
role_permission|role_id:PK/FK:role.role_id,permission_id:PK/FK:permission.permission_id,granted_by_user_id:FK:user_account.user_id,granted_at:-:-
agricultural_input|input_id:PK:-,updated_by_user_id:FK:user_account.user_id,input_type:-:-,input_name:-:-,registration_code:-:-,status:-:-,updated_at:-:-
cultivation_activity_input|activity_input_id:PK:-,activity_id:FK:cultivation_activity.activity_id,input_id:FK:agricultural_input.input_id,uom_id:FK?:unit_of_measure.uom_id,quantity:-:-
besu_node|node_id:PK:-,configured_by_user_id:FK:user_account.user_id,chain_id:-:-,node_name:-:-,rpc_endpoint:-:-,status:-:-
besu_node_health|health_id:PK:-,node_id:FK:besu_node.node_id,checked_at:-:-,block_height:-:-,peer_count:-:-,sync_status:-:-,connection_status:-:-,error_message:-:-
llm_config|llm_config_id:PK:-,configured_by_user_id:FK:user_account.user_id,endpoint:-:-,secret_ref:-:-,model_name:-:-,timeout_seconds:-:-,status:-:-,created_at:-:-,last_test_at:-:-,last_test_status:-:-
smart_contract|contract_id:PK:-,contract_name:UQ:-,description:-:-,status:-:-
smart_contract_version|contract_version_id:PK:-,contract_id:FK:smart_contract.contract_id,version_no:-:-,abi_json:-:-,bytecode_hash:-:-,created_at:-:-
contract_deployment|deployment_id:PK:-,contract_version_id:FK:smart_contract_version.contract_version_id,deployed_by_user_id:FK:user_account.user_id,chain_id:-:-,contract_address:-:-,deployment_tx_hash:-:-,status:-:-,deployed_at:-:-,retired_at:-:-"""
