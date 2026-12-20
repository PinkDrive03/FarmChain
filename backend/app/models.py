from __future__ import annotations

from .database import (
    AUTH_SESSION_TABLE,
    IDEMPOTENCY_REQUEST_TABLE,
    Base,
    SCHEMA_TABLES,
)


class Organization(Base):
    __table__ = SCHEMA_TABLES["organization"]


class Role(Base):
    __table__ = SCHEMA_TABLES["role"]


class Permission(Base):
    __table__ = SCHEMA_TABLES["permission"]


class RolePermission(Base):
    __table__ = SCHEMA_TABLES["role_permission"]


class UserAccount(Base):
    __table__ = SCHEMA_TABLES["user_account"]


class UserRoleAssignment(Base):
    __table__ = Base.metadata.tables["user_role_assignment"]


class AuthSession(Base):
    __table__ = AUTH_SESSION_TABLE


class IdempotencyRequest(Base):
    __table__ = IDEMPOTENCY_REQUEST_TABLE


class Personnel(Base):
    __table__ = SCHEMA_TABLES["personnel"]


class FacilityUnit(Base):
    __table__ = SCHEMA_TABLES["facility_unit"]


class CropType(Base):
    __table__ = SCHEMA_TABLES["crop_type"]


class UnitOfMeasure(Base):
    __table__ = SCHEMA_TABLES["unit_of_measure"]


class PlantingArea(Base):
    __table__ = SCHEMA_TABLES["planting_area"]
    __mapper_args__ = {
        "version_id_col": __table__.c.record_version,
        "version_id_generator": False,
    }


class CropSeason(Base):
    __table__ = SCHEMA_TABLES["crop_season"]
    __mapper_args__ = {
        "version_id_col": __table__.c.record_version,
        "version_id_generator": False,
    }


class FarmingTask(Base):
    __table__ = Base.metadata.tables["farming_task"]
    __mapper_args__ = {
        "version_id_col": __table__.c.record_version,
        "version_id_generator": False,
    }


class CultivationActivityAttachment(Base):
    __table__ = SCHEMA_TABLES["cultivation_activity_attachment"]


class CultivationLog(Base):
    __table__ = SCHEMA_TABLES["cultivation_log"]


class CultivationActivity(Base):
    __table__ = SCHEMA_TABLES["cultivation_activity"]


class CultivationLogVersion(Base):
    __table__ = SCHEMA_TABLES["cultivation_log_version"]


class AgriculturalInput(Base):
    __table__ = SCHEMA_TABLES["agricultural_input"]


class CultivationActivityInput(Base):
    __table__ = SCHEMA_TABLES["cultivation_activity_input"]


class HarvestSchedule(Base):
    __table__ = SCHEMA_TABLES["harvest_schedule"]


class HarvestLot(Base):
    __table__ = SCHEMA_TABLES["harvest_lot"]
    __mapper_args__ = {
        "version_id_col": __table__.c.record_version,
        "version_id_generator": False,
    }


class LotCultivationLog(Base):
    __table__ = SCHEMA_TABLES["lot_cultivation_log"]


class LotHandover(Base):
    __table__ = SCHEMA_TABLES["lot_handover"]


class LotReceipt(Base):
    __table__ = SCHEMA_TABLES["lot_receipt"]


class LotStatusHistory(Base):
    __table__ = SCHEMA_TABLES["lot_status_history"]


class LotProcessingStep(Base):
    __table__ = SCHEMA_TABLES["lot_processing_step"]


class ProcessAssignment(Base):
    __table__ = SCHEMA_TABLES["process_assignment"]


class LotLossRecord(Base):
    __table__ = SCHEMA_TABLES["lot_loss_record"]


class StorageConditionRecord(Base):
    __table__ = SCHEMA_TABLES["storage_condition_record"]


class LotTransformation(Base):
    __table__ = SCHEMA_TABLES["lot_transformation"]


class LotTransformationDetail(Base):
    __table__ = SCHEMA_TABLES["lot_transformation_detail"]


class LotIncident(Base):
    __table__ = SCHEMA_TABLES["lot_incident"]


class FileAsset(Base):
    __table__ = SCHEMA_TABLES["file_asset"]


class FileAssetContent(Base):
    __table__ = Base.metadata.tables["file_asset_content"]


class LotDocument(Base):
    __table__ = SCHEMA_TABLES["lot_document"]


class COACertificate(Base):
    __table__ = SCHEMA_TABLES["coa_certificate"]


class TraceDossier(Base):
    __table__ = SCHEMA_TABLES["trace_dossier"]


class TraceDossierVersion(Base):
    __table__ = SCHEMA_TABLES["trace_dossier_version"]


class QAReview(Base):
    __table__ = SCHEMA_TABLES["qa_review"]


class QAInspection(Base):
    __table__ = Base.metadata.tables["qa_inspection"]
    __mapper_args__ = {
        "version_id_col": __table__.c.record_version,
        "version_id_generator": False,
    }


class QAInspectionReport(Base):
    __table__ = Base.metadata.tables["qa_inspection_report"]


class QARejection(Base):
    __table__ = SCHEMA_TABLES["qa_rejection"]


class QARemediation(Base):
    __table__ = SCHEMA_TABLES["qa_remediation"]


class QAChecklist(Base):
    __table__ = SCHEMA_TABLES["qa_checklist"]


class QAChecklistItem(Base):
    __table__ = SCHEMA_TABLES["qa_checklist_item"]


class QACheckResult(Base):
    __table__ = SCHEMA_TABLES["qa_check_result"]


class GS1Product(Base):
    __table__ = SCHEMA_TABLES["gs1_product"]


class GS1Config(Base):
    __table__ = SCHEMA_TABLES["gs1_config"]


class QRCode(Base):
    __table__ = SCHEMA_TABLES["qr_code"]


class PublicFieldRule(Base):
    __table__ = SCHEMA_TABLES["public_field_rule"]


class SupplyChainEvent(Base):
    __table__ = SCHEMA_TABLES["supply_chain_event"]


class ConsumerFeedback(Base):
    __table__ = SCHEMA_TABLES["consumer_feedback"]


class Notification(Base):
    __table__ = SCHEMA_TABLES["notification"]


class QualityAlert(Base):
    __table__ = SCHEMA_TABLES["quality_alert"]


class LotAlertSubscription(Base):
    __table__ = SCHEMA_TABLES["lot_alert_subscription"]


class AuditLog(Base):
    __table__ = SCHEMA_TABLES["audit_log"]


class AIAnalysisRun(Base):
    __table__ = SCHEMA_TABLES["ai_analysis_run"]


class AIDossierDraft(Base):
    __table__ = SCHEMA_TABLES["ai_dossier_draft"]


class AIAlert(Base):
    __table__ = SCHEMA_TABLES["ai_alert"]


class BlockchainEvidence(Base):
    __table__ = SCHEMA_TABLES["blockchain_evidence"]


class BlockchainTxAttempt(Base):
    __table__ = SCHEMA_TABLES["blockchain_tx_attempt"]


class VerificationStatusEvent(Base):
    __table__ = SCHEMA_TABLES["verification_status_event"]


class BesuNode(Base):
    __table__ = SCHEMA_TABLES["besu_node"]


class BesuNodeHealth(Base):
    __table__ = SCHEMA_TABLES["besu_node_health"]


class LLMConfig(Base):
    __table__ = SCHEMA_TABLES["llm_config"]


class SmartContract(Base):
    __table__ = SCHEMA_TABLES["smart_contract"]


class SmartContractVersion(Base):
    __table__ = SCHEMA_TABLES["smart_contract_version"]


class ContractDeployment(Base):
    __table__ = SCHEMA_TABLES["contract_deployment"]


class ProvinceBoundary(Base):
    __table__ = Base.metadata.tables["province_boundary"]


class BatchEdge(Base):
    __table__ = Base.metadata.tables["batch_edge"]


class ProductRecall(Base):
    __table__ = Base.metadata.tables["product_recall"]


class RecallLot(Base):
    __table__ = Base.metadata.tables["recall_lot"]


class StockDispatch(Base):
    __table__ = Base.metadata.tables["stock_dispatch"]


class ChainOutbox(Base):
    __table__ = Base.metadata.tables["chain_outbox"]


class RegistryEvent(Base):
    __table__ = Base.metadata.tables["registry_event"]


class AIResponseCache(Base):
    __table__ = Base.metadata.tables["ai_response_cache"]


class AIUsage(Base):
    __table__ = Base.metadata.tables["ai_usage"]
