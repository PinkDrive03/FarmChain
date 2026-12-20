from __future__ import annotations

import hashlib
from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from .models import (
    AgriculturalInput,
    AuditLog,
    BesuNode,
    BlockchainEvidence,
    ConsumerFeedback,
    ContractDeployment,
    CropSeason,
    CropType,
    CultivationActivity,
    CultivationActivityInput,
    CultivationLog,
    GS1Config,
    GS1Product,
    HarvestLot,
    LLMConfig,
    LotCultivationLog,
    LotHandover,
    LotLossRecord,
    LotProcessingStep,
    LotReceipt,
    Organization,
    Permission,
    PlantingArea,
    PublicFieldRule,
    QACheckResult,
    QAChecklist,
    QAChecklistItem,
    QARejection,
    QAReview,
    QRCode,
    Role,
    RolePermission,
    SmartContract,
    SmartContractVersion,
    StorageConditionRecord,
    SupplyChainEvent,
    TraceDossier,
    TraceDossierVersion,
    UnitOfMeasure,
    UserAccount,
)
from .security import hash_password


DEMO_PASSWORD = "Demo@123"


def dt(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return (
        parsed.replace(tzinfo=timezone.utc)
        if parsed.tzinfo is None
        else parsed.astimezone(timezone.utc)
    )


def ensure(db: Session, model, primary_key: str, **values):
    item = db.get(model, primary_key)
    if item is None:
        item = model(**values)
        db.add(item)
    return item


def seed_database(db: Session) -> None:
    from .settings import settings

    if not settings.demo_switcher_enabled:
        raise RuntimeError(
            "Demo seed is disabled outside an explicit non-production demo environment."
        )
    from .provinces import seed_provinces

    seed_provinces(db)
    now = dt("2026-11-30T08:00:00")

    organizations = [
        (
            "org-farmer",
            "HTX Xoài Cao Lãnh",
            "FARMER_COOP",
            "Cao Lãnh, Đồng Tháp",
            "0900000001",
            "nongho@farmchain.demo",
        ),
        (
            "org-packer",
            "Cơ sở Đóng gói Mekong",
            "PACKER",
            "Sa Đéc, Đồng Tháp",
            "0900000002",
            "donggoi@farmchain.demo",
        ),
        (
            "org-enterprise",
            "FarmChain Quality",
            "ENTERPRISE",
            "TP. Hồ Chí Minh",
            "0900000003",
            "qa@farmchain.demo",
        ),
        (
            "org-customer",
            "Khách hàng FarmChain",
            "CUSTOMER",
            None,
            None,
            "customer@farmchain.demo",
        ),
    ]
    for org_id, name, org_type, address, phone, email in organizations:
        ensure(
            db,
            Organization,
            org_id,
            organization_id=org_id,
            name=name,
            org_type=org_type,
            address=address,
            phone=phone,
            email=email,
            status="ACTIVE",
            created_at=now,
        )

    roles = [
        ("role-farmer", "FARMER", "Nông dân / Nông hộ"),
        ("role-packer", "PACKER", "Cơ sở thu mua / Đóng gói"),
        ("role-qa", "QA", "Nhân viên kiểm soát chất lượng"),
        ("role-admin", "ADMIN", "Quản trị viên"),
        ("role-customer", "CUSTOMER", "Khách hàng / Người tiêu dùng"),
    ]
    for role_id, code, name in roles:
        ensure(
            db,
            Role,
            role_id,
            role_id=role_id,
            role_code=code,
            role_name=name,
            status="ACTIVE",
        )

    users = [
        (
            "farmer-demo",
            "org-farmer",
            "role-farmer",
            "Nguyễn Minh",
            "nongho@farmchain.demo",
        ),
        (
            "packer-demo",
            "org-packer",
            "role-packer",
            "Trần Hoài An",
            "donggoi@farmchain.demo",
        ),
        ("qa-demo", "org-enterprise", "role-qa", "Lê Thu Hà", "qa@farmchain.demo"),
        (
            "admin-demo",
            "org-enterprise",
            "role-admin",
            "Phạm Quốc Bảo",
            "admin@farmchain.demo",
        ),
        (
            "customer-demo",
            "org-customer",
            "role-customer",
            "Khách hàng Demo",
            "customer@farmchain.demo",
        ),
    ]
    for user_id, organization_id, role_id, full_name, email in users:
        ensure(
            db,
            UserAccount,
            user_id,
            user_id=user_id,
            organization_id=organization_id,
            role_id=role_id,
            full_name=full_name,
            email=email,
            password_hash=hash_password(DEMO_PASSWORD),
            status="ACTIVE",
            created_at=now,
            expires_at=None,
            password_changed_at=now,
            locked_at=None,
        )
    db.flush()

    permission_definitions = {
        "area:manage": "Quản lý vùng trồng",
        "season:manage": "Quản lý mùa vụ",
        "log:manage": "Quản lý nhật ký canh tác",
        "lot:create": "Tạo lô nông sản",
        "lot:handover": "Bàn giao lô",
        "lot:read_own": "Xem lô thuộc phạm vi",
        "lot:receive": "Tiếp nhận lô",
        "lot:package": "Sơ chế và đóng gói",
        "inventory:manage": "Quản lý tồn kho",
        "qa:review": "Kiểm định hồ sơ",
        "qa:approve": "Phê duyệt hồ sơ",
        "qa:reject": "Từ chối và yêu cầu khắc phục",
        "qr:issue": "Phát hành mã QR",
        "trace:read": "Xem truy xuất công khai",
        "feedback:create": "Gửi phản hồi",
        "user:manage": "Quản lý tài khoản",
        "rbac:manage": "Quản lý phân quyền",
        "catalog:manage": "Quản lý danh mục",
        "audit:read": "Xem nhật ký hệ thống",
        "report:read": "Xem và xuất báo cáo",
        "system:read": "Giám sát tích hợp hệ thống",
    }
    from .facility import enable_demo_facility
    enable_demo_facility(db)
    permission_ids: dict[str, str] = {}
    for code, description in permission_definitions.items():
        resource, action = code.split(":", 1)
        permission_id = f"perm-{resource}-{action}".replace("_", "-")
        permission_ids[code] = permission_id
        ensure(
            db,
            Permission,
            permission_id,
            permission_id=permission_id,
            resource_code=resource,
            action_code=action,
            description=description,
        )
    db.flush()

    grants = {
        "role-farmer": [
            "area:manage",
            "season:manage",
            "log:manage",
            "lot:create",
            "lot:handover",
            "lot:read_own",
        ],
        "role-packer": [
            "lot:read_own",
            "lot:receive",
            "lot:package",
            "inventory:manage",
        ],
        "role-qa": [
            "lot:read_own",
            "qa:review",
            "qa:approve",
            "qa:reject",
            "qr:issue",
            "audit:read",
        ],
        "role-admin": list(permission_definitions),
        "role-customer": ["trace:read", "feedback:create"],
    }
    for role_id, codes in grants.items():
        for code in codes:
            exists = (
                db.query(RolePermission)
                .filter_by(role_id=role_id, permission_id=permission_ids[code])
                .first()
            )
            if not exists:
                db.add(
                    RolePermission(
                        role_id=role_id,
                        permission_id=permission_ids[code],
                        granted_by_user_id="admin-demo",
                        granted_at=now,
                    )
                )
    db.flush()

    ensure(
        db,
        CropType,
        "crop-mango-cat-chu",
        crop_type_id="crop-mango-cat-chu",
        crop_name="Xoài Cát Chu",
        variety="Cát Chu",
        description="Giống xoài chủ lực của vùng Cao Lãnh.",
    )
    ensure(
        db,
        UnitOfMeasure,
        "uom-kg",
        uom_id="uom-kg",
        uom_code="kg",
        uom_name="Kilôgam",
        dimension="MASS",
    )
    ensure(
        db,
        UnitOfMeasure,
        "uom-ha",
        uom_id="uom-ha",
        uom_code="ha",
        uom_name="Hecta",
        dimension="AREA",
    )
    db.flush()
    ensure(
        db,
        PlantingArea,
        "area-cl-02",
        area_id="area-cl-02",
        organization_id="org-farmer",
        crop_type_id="crop-mango-cat-chu",
        area_uom_id="uom-ha",
        area_name="Cao Lãnh – Vùng 02",
        area_size=2.7,
        boundary_geojson={
            "type": "Polygon",
            "coordinates": [
                [
                    [105.63, 10.46],
                    [105.64, 10.46],
                    [105.64, 10.47],
                    [105.63, 10.47],
                    [105.63, 10.46],
                ]
            ],
        },
        status="ACTIVE",
        created_at=dt("2026-02-01T01:00:00"),
    )
    db.flush()
    ensure(
        db,
        CropSeason,
        "season-2026-mango",
        season_id="season-2026-mango",
        area_id="area-cl-02",
        season_name="Vụ xoài 2026",
        start_date=date(2026, 2, 16),
        end_date=date(2026, 12, 20),
        status="ACTIVE",
    )
    db.flush()

    logs = [
        ("log-001", date(2026, 10, 12), "LOCKED"),
        ("log-002", date(2026, 10, 20), "LOCKED"),
        ("log-003", date(2026, 10, 28), "DRAFT"),
    ]
    for log_id, log_date, status in logs:
        ensure(
            db,
            CultivationLog,
            log_id,
            log_id=log_id,
            area_id="area-cl-02",
            season_id="season-2026-mango",
            created_by_user_id="farmer-demo",
            copied_from_log_id=None,
            log_date=log_date,
            status=status,
            created_at=dt(f"{log_date.isoformat()}T01:00:00"),
            updated_at=dt(f"{log_date.isoformat()}T01:00:00"),
        )
    db.flush()
    activities = [
        (
            "activity-001",
            "log-001",
            "Tưới nước",
            "Tưới nhỏ giọt 45 phút",
            45,
            "uom-kg",
            "2026-10-12T01:15:00",
        ),
        (
            "activity-002",
            "log-002",
            "Bón phân hữu cơ",
            "Phân hữu cơ vi sinh 180 kg/ha",
            180,
            "uom-kg",
            "2026-10-20T02:00:00",
        ),
        (
            "activity-003",
            "log-003",
            "Kiểm tra sâu bệnh",
            "Không phát hiện bất thường",
            None,
            None,
            "2026-10-28T00:30:00",
        ),
    ]
    for activity_id, log_id, activity_type, detail, quantity, uom_id, at in activities:
        ensure(
            db,
            CultivationActivity,
            activity_id,
            activity_id=activity_id,
            log_id=log_id,
            uom_id=uom_id,
            performed_by_user_id="farmer-demo",
            activity_type=activity_type,
            activity_detail=detail,
            quantity=quantity,
            performer_name="Nguyễn Minh",
            activity_at=dt(at),
        )
    db.flush()
    ensure(
        db,
        AgriculturalInput,
        "input-organic-001",
        input_id="input-organic-001",
        updated_by_user_id="admin-demo",
        input_type="FERTILIZER",
        input_name="Phân hữu cơ vi sinh",
        registration_code="PB-HC-001",
        status="ACTIVE",
        updated_at=now,
    )
    db.flush()
    ensure(
        db,
        CultivationActivityInput,
        "activity-input-001",
        activity_input_id="activity-input-001",
        activity_id="activity-002",
        input_id="input-organic-001",
        uom_id="uom-kg",
        quantity=180,
    )
    db.flush()

    lot_specs = [
        ("lot-xoai-001", "XOAI-001", date(2026, 11, 2), 500, "APPROVED", 6),
        ("lot-xoai-002", "XOAI-002", date(2026, 11, 6), 320, "QA_PENDING", 5),
        ("lot-xoai-003", "XOAI-003", date(2026, 11, 8), 410, "HANDOVER_PENDING", 2),
        ("lot-xoai-004", "XOAI-004", date(2026, 11, 15), 280, "CULTIVATING", 1),
        ("lot-xoai-005", "XOAI-005", date(2026, 11, 18), 260, "REJECTED", 6),
    ]
    for lot_id, code, harvest_date, quantity, status, version in lot_specs:
        ensure(
            db,
            HarvestLot,
            lot_id,
            lot_id=lot_id,
            lot_code=code,
            area_id="area-cl-02",
            season_id="season-2026-mango",
            created_by_user_id="farmer-demo",
            uom_id="uom-kg",
            harvest_date=harvest_date,
            harvest_quantity=quantity,
            status=status,
            created_at=dt(f"{harvest_date.isoformat()}T00:30:00"),
            record_version=version,
            updated_at=dt(f"{harvest_date.isoformat()}T08:30:00"),
        )
        db.flush()
        if (
            not db.query(LotCultivationLog)
            .filter_by(lot_id=lot_id, log_id="log-001")
            .first()
        ):
            db.add(
                LotCultivationLog(
                    lot_id=lot_id,
                    log_id="log-001",
                    linked_at=dt(f"{harvest_date.isoformat()}T00:31:00"),
                )
            )
    db.flush()

    handovers = [
        ("handover-001", "lot-xoai-001", "ACCEPTED", "2026-11-02T03:00:00"),
        ("handover-002", "lot-xoai-002", "ACCEPTED", "2026-11-06T03:20:00"),
        ("handover-003", "lot-xoai-003", "PENDING", "2026-11-08T02:00:00"),
        ("handover-005", "lot-xoai-005", "ACCEPTED", "2026-11-18T03:00:00"),
    ]
    for handover_id, lot_id, status, handed_at in handovers:
        ensure(
            db,
            LotHandover,
            handover_id,
            handover_id=handover_id,
            lot_id=lot_id,
            from_org_id="org-farmer",
            to_org_id="org-packer",
            handed_by_user_id="farmer-demo",
            handover_type="FARMER_TO_PACKER",
            status=status,
            handed_over_at=dt(handed_at),
            note="Bàn giao theo quy trình FarmChain",
        )
    db.flush()
    receipts = [
        ("receipt-001", "handover-001", 498, "2026-11-02T04:05:00"),
        ("receipt-002", "handover-002", 318, "2026-11-06T04:00:00"),
        ("receipt-005", "handover-005", 258, "2026-11-18T04:00:00"),
    ]
    for receipt_id, handover_id, actual, received_at in receipts:
        ensure(
            db,
            LotReceipt,
            receipt_id,
            receipt_id=receipt_id,
            handover_id=handover_id,
            received_by_user_id="packer-demo",
            uom_id="uom-kg",
            actual_quantity=actual,
            received_at=dt(received_at),
            note="Đã kiểm đếm và xác nhận thực nhận",
        )
    db.flush()

    processing = [
        (
            "step-001",
            "lot-xoai-001",
            "PACKAGING",
            "2026-11-02T05:00:00",
            "2026-11-02T08:30:00",
            "COMPLETED",
        ),
        (
            "step-002",
            "lot-xoai-002",
            "PACKAGING",
            "2026-11-06T05:00:00",
            "2026-11-07T03:10:00",
            "COMPLETED",
        ),
        (
            "step-005",
            "lot-xoai-005",
            "PACKAGING",
            "2026-11-18T05:00:00",
            "2026-11-18T08:00:00",
            "COMPLETED",
        ),
    ]
    for step_id, lot_id, step_type, started_at, completed_at, status in processing:
        ensure(
            db,
            LotProcessingStep,
            step_id,
            step_id=step_id,
            lot_id=lot_id,
            recorded_by_user_id="packer-demo",
            step_type=step_type,
            started_at=dt(started_at),
            completed_at=dt(completed_at),
            details="Phân loại, làm sạch, đóng thùng",
            status=status,
        )
    db.flush()
    losses = [
        ("loss-001", "lot-xoai-001", "step-001", 498, 475),
        ("loss-002", "lot-xoai-002", "step-002", 318, 303),
        ("loss-005", "lot-xoai-005", "step-005", 258, 242),
    ]
    for loss_id, lot_id, step_id, input_quantity, output_quantity in losses:
        loss_quantity = input_quantity - output_quantity
        ensure(
            db,
            LotLossRecord,
            loss_id,
            loss_id=loss_id,
            lot_id=lot_id,
            step_id=step_id,
            uom_id="uom-kg",
            recorded_by_user_id="packer-demo",
            input_quantity=input_quantity,
            output_quantity=output_quantity,
            loss_quantity=loss_quantity,
            loss_rate=round(loss_quantity / input_quantity * 100, 3),
            recorded_at=now,
        )
    ensure(
        db,
        StorageConditionRecord,
        "storage-001",
        storage_record_id="storage-001",
        lot_id="lot-xoai-001",
        step_id="step-001",
        recorded_by_user_id="packer-demo",
        temperature_c=12.5,
        humidity_pct=78,
        measured_at=dt("2026-11-02T06:00:00"),
    )
    db.flush()

    checklist = ensure(
        db,
        QAChecklist,
        "checklist-mango-v1",
        checklist_id="checklist-mango-v1",
        crop_type_id="crop-mango-cat-chu",
        created_by_user_id="qa-demo",
        version_no=1,
        status="ACTIVE",
        created_at=dt("2026-10-01T01:00:00"),
        activated_at=dt("2026-10-01T02:00:00"),
    )
    db.flush()
    checklist_items = [
        (
            "check-item-origin",
            "ORIGIN",
            "Có đủ vùng trồng, mùa vụ và nhật ký canh tác",
            True,
            1,
        ),
        (
            "check-item-weight",
            "WEIGHT",
            "Khối lượng giao nhận và hao hụt hợp lý",
            True,
            2,
        ),
        (
            "check-item-quality",
            "QUALITY",
            "Không có sự cố chất lượng nghiêm trọng",
            True,
            3,
        ),
    ]
    for item_id, code, text, required, order in checklist_items:
        ensure(
            db,
            QAChecklistItem,
            item_id,
            item_id=item_id,
            checklist_id=checklist.checklist_id,
            criterion_code=code,
            criterion_text=text,
            is_required=required,
            display_order=order,
        )
    db.flush()

    dossier_specs = [
        ("dossier-001", "dossier-version-001", "lot-xoai-001", "APPROVED", 1),
        ("dossier-002", "dossier-version-002", "lot-xoai-002", "PENDING_REVIEW", 1),
        ("dossier-005", "dossier-version-005", "lot-xoai-005", "REJECTED", 1),
    ]
    for dossier_id, version_id, lot_id, status, version_no in dossier_specs:
        ensure(
            db,
            TraceDossier,
            dossier_id,
            dossier_id=dossier_id,
            lot_id=lot_id,
            created_by_user_id="packer-demo",
            status=status,
            created_at=now,
        )
        db.flush()
        ensure(
            db,
            TraceDossierVersion,
            version_id,
            dossier_version_id=version_id,
            dossier_id=dossier_id,
            draft_id=None,
            edited_by_user_id="packer-demo",
            version_no=version_no,
            content_json={
                "lotId": lot_id,
                "source": "linked-farmchain-records",
                "language": "vi",
            },
            change_reason="Tổng hợp dữ liệu nguồn liên kết",
            created_at=now,
        )
    db.flush()

    reviews = [
        (
            "review-001",
            "dossier-version-001",
            "APPROVED",
            "Hồ sơ đầy đủ, khối lượng nằm trong ngưỡng cho phép.",
            "2026-11-03T02:20:00",
        ),
        (
            "review-005",
            "dossier-version-005",
            "REJECTED",
            "Phát hiện lô bị dập vượt ngưỡng chấp nhận.",
            "2026-11-19T02:20:00",
        ),
    ]
    for review_id, dossier_version_id, decision, reason, reviewed_at in reviews:
        ensure(
            db,
            QAReview,
            review_id,
            review_id=review_id,
            dossier_version_id=dossier_version_id,
            checklist_id="checklist-mango-v1",
            reviewed_by_user_id="qa-demo",
            decision=decision,
            reason=reason,
            reviewed_at=dt(reviewed_at),
        )
        db.flush()
        for item_id, *_ in checklist_items:
            result_id = f"{review_id}-{item_id}"
            result = (
                "FAIL"
                if decision == "REJECTED" and item_id == "check-item-quality"
                else "PASS"
            )
            ensure(
                db,
                QACheckResult,
                result_id,
                result_id=result_id,
                review_id=review_id,
                item_id=item_id,
                result=result,
                note="Đánh giá theo hồ sơ liên kết",
                checked_at=dt(reviewed_at),
            )
    db.flush()
    ensure(
        db,
        QARejection,
        "rejection-005",
        rejection_id="rejection-005",
        review_id="review-005",
        minutes_file_id=None,
        violation_detail="Tỷ lệ nông sản dập vượt ngưỡng cho phép.",
        status="OPEN",
        created_at=dt("2026-11-19T02:20:00"),
        closed_at=None,
    )

    ensure(
        db,
        SmartContract,
        "contract-trace",
        contract_id="contract-trace",
        contract_name="FarmChainTraceEvidence",
        description="Hợp đồng lưu bằng chứng truy xuất; chưa kết nối trong môi trường local.",
        status="NOT_CONNECTED",
    )
    db.flush()
    ensure(
        db,
        SmartContractVersion,
        "contract-trace-v1",
        contract_version_id="contract-trace-v1",
        contract_id="contract-trace",
        version_no=1,
        abi_json={},
        bytecode_hash="not-deployed",
        created_at=now,
    )
    db.flush()
    ensure(
        db,
        ContractDeployment,
        "deployment-local",
        deployment_id="deployment-local",
        contract_version_id="contract-trace-v1",
        deployed_by_user_id="admin-demo",
        chain_id=0,
        contract_address=None,
        deployment_tx_hash=None,
        status="NOT_CONNECTED",
        deployed_at=None,
        retired_at=None,
    )
    db.flush()
    canonical_payload = '{"lot":"XOAI-001","dossierVersion":1,"decision":"APPROVED"}'
    payload_hash = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
    ensure(
        db,
        BlockchainEvidence,
        "evidence-local-001",
        evidence_id="evidence-local-001",
        review_id="review-001",
        deployment_id="deployment-local",
        payload_hash=payload_hash,
        hash_algorithm="SHA-256",
        canonicalization_version="LOCAL-V1",
        idempotency_key="seed-evidence-xoai-001",
        status="LOCAL_HASH_ONLY",
        created_at=dt("2026-11-03T02:21:00"),
        finalized_at=None,
    )
    db.flush()
    ensure(
        db,
        GS1Product,
        "product-mango-001",
        product_id="product-mango-001",
        crop_type_id="crop-mango-cat-chu",
        configured_by_user_id="admin-demo",
        gtin="08931234000018",
        product_name="Xoài Cát Chu FarmChain",
        status="ACTIVE",
    )
    ensure(
        db,
        GS1Config,
        "gs1-config-001",
        config_id="gs1-config-001",
        configured_by_user_id="admin-demo",
        resolver_domain="http://localhost:3000/trace",
        batch_rule="LOT_CODE",
        status="ACTIVE",
        created_at=now,
    )
    db.flush()
    ensure(
        db,
        QRCode,
        "qr-xoai-001",
        qr_id="qr-xoai-001",
        lot_id="lot-xoai-001",
        product_id="product-mango-001",
        config_id="gs1-config-001",
        evidence_id="evidence-local-001",
        batch_code="XOAI-001",
        canonical_uri="http://localhost:3000/trace/XOAI-001",
        status="ACTIVE_LOCAL_ONLY",
        issued_at=dt("2026-11-03T02:22:00"),
    )
    db.flush()

    event_specs = [
        (
            "event-001",
            "lot-xoai-001",
            "HARVESTED",
            "Cao Lãnh – Vùng 02",
            "2026-11-02T00:30:00",
            "Thu hoạch 500 kg",
        ),
        (
            "event-002",
            "lot-xoai-001",
            "HANDOVER",
            "HTX Xoài Cao Lãnh",
            "2026-11-02T03:00:00",
            "Bàn giao cho Cơ sở Đóng gói Mekong",
        ),
        (
            "event-003",
            "lot-xoai-001",
            "RECEIVED",
            "Cơ sở Đóng gói Mekong",
            "2026-11-02T04:05:00",
            "Tiếp nhận thực tế 498 kg",
        ),
        (
            "event-004",
            "lot-xoai-001",
            "PACKAGED",
            "Cơ sở Đóng gói Mekong",
            "2026-11-02T08:30:00",
            "Hoàn tất đóng gói 475 kg",
        ),
        (
            "event-005",
            "lot-xoai-001",
            "QA_APPROVED",
            "FarmChain Quality",
            "2026-11-03T02:20:00",
            "QA phê duyệt hồ sơ truy xuất",
        ),
        (
            "event-006",
            "lot-xoai-002",
            "QA_PENDING",
            "Cơ sở Đóng gói Mekong",
            "2026-11-07T03:10:00",
            "Đã gửi hồ sơ chờ QA kiểm duyệt",
        ),
        (
            "event-007",
            "lot-xoai-003",
            "HANDOVER",
            "HTX Xoài Cao Lãnh",
            "2026-11-08T02:00:00",
            "Đã bàn giao, chờ tiếp nhận",
        ),
    ]
    for event_id, lot_id, event_type, location, occurred_at, description in event_specs:
        ensure(
            db,
            SupplyChainEvent,
            event_id,
            event_id=event_id,
            lot_id=lot_id,
            recorded_by_user_id="farmer-demo"
            if event_type in {"HARVESTED", "HANDOVER"}
            else "packer-demo",
            event_type=event_type,
            location_label=location,
            occurred_at=dt(occurred_at),
            recorded_at=dt(occurred_at),
            description=description,
        )

    public_rules = [
        ("rule-lot", "HARVEST_LOT", "*"),
        ("rule-area", "PLANTING_AREA", "area_name"),
        ("rule-log", "CULTIVATION_ACTIVITY", "*"),
        ("rule-qa", "QA_REVIEW", "decision"),
    ]
    for rule_id, entity_type, field_path in public_rules:
        ensure(
            db,
            PublicFieldRule,
            rule_id,
            rule_id=rule_id,
            updated_by_user_id="admin-demo",
            entity_type=entity_type,
            field_path=field_path,
            is_public=True,
            updated_at=now,
        )

    ensure(
        db,
        ConsumerFeedback,
        "feedback-001",
        feedback_id="feedback-001",
        qr_id="qr-xoai-001",
        feedback_type="QUALITY",
        description="Sản phẩm mẫu có chất lượng tốt.",
        status="RECEIVED",
        created_at=dt("2026-11-20T02:00:00"),
    )
    ensure(
        db,
        BesuNode,
        "besu-local",
        node_id="besu-local",
        configured_by_user_id="admin-demo",
        chain_id=0,
        node_name="Hyperledger Besu local",
        rpc_endpoint="not-configured",
        status="NOT_CONNECTED",
    )
    ensure(
        db,
        LLMConfig,
        "llm-local",
        llm_config_id="llm-local",
        configured_by_user_id="admin-demo",
        endpoint="not-configured",
        secret_ref="not-configured",
        model_name="not-configured",
        timeout_seconds=15,
        status="NOT_CONNECTED",
        created_at=now,
        last_test_at=None,
        last_test_status=None,
    )

    audit_specs = [
        (
            "audit-001",
            "farmer-demo",
            "FARMER",
            "LOT_HANDOVER",
            "HARVEST_LOT",
            "lot-xoai-003",
            "Bàn giao XOAI-003",
            "BUSINESS",
            "SUCCESS",
            "2026-11-08T02:00:00",
        ),
        (
            "audit-002",
            "packer-demo",
            "PACKER",
            "PACKAGING_COMPLETED",
            "HARVEST_LOT",
            "lot-xoai-002",
            "Hoàn tất đóng gói XOAI-002",
            "BUSINESS",
            "SUCCESS",
            "2026-11-07T03:10:00",
        ),
        (
            "audit-003",
            "qa-demo",
            "QA",
            "QA_APPROVED",
            "HARVEST_LOT",
            "lot-xoai-001",
            "Phê duyệt XOAI-001",
            "QUALITY",
            "SUCCESS",
            "2026-11-03T02:20:00",
        ),
    ]
    for (
        audit_id,
        actor,
        role,
        action,
        entity,
        record,
        reason,
        category,
        outcome,
        created_at,
    ) in audit_specs:
        ensure(
            db,
            AuditLog,
            audit_id,
            audit_id=audit_id,
            actor_user_id=actor,
            actor_role_snapshot=role,
            action_type=action,
            entity_type=entity,
            record_id=record,
            old_value_json=None,
            new_value_json=None,
            reason=reason,
            event_category=category,
            outcome=outcome,
            source_ip=None,
            created_at=dt(created_at),
        )

    # Assign only the linked demo records; never infer access for existing real data.
    for lot in db.query(HarvestLot).filter(
        HarvestLot.lot_id.in_(
            [
                "lot-xoai-001",
                "lot-xoai-002",
                "lot-xoai-003",
                "lot-xoai-004",
                "lot-xoai-005",
            ]
        )
    ):
        if lot.custodian_org_id is None:
            lot.custodian_org_id = (
                "org-packer"
                if lot.status in {"RECEIVED", "QA_PENDING", "APPROVED", "REJECTED"}
                else "org-farmer"
            )
        if lot.qa_org_id is None and lot.status in {
            "QA_PENDING",
            "APPROVED",
            "REJECTED",
        }:
            lot.qa_org_id = "org-enterprise"
    db.commit()
