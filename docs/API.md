# API FarmChain

Danh sách được sinh từ OpenAPI của ứng dụng. Schema request/response đầy đủ: `openapi.json` hoặc `/api/docs`. Farmer/Packer có màn hình nghiệp vụ riêng; xem báo cáo workflow tương ứng để biết phạm vi UI. Cookie xác thực HttpOnly; mutation JSON dùng Content-Type application/json, Idempotency-Key tối đa 96 ký tự ở các route hỗ trợ. Retry phải giữ nguyên method/path/body và cùng tài khoản.

| Method | Endpoint | Chức năng | Truy cập |
| --- | --- | --- | --- |
| GET | `/api/health` | Health | Công khai theo projection/rate limit |
| GET | `/api/demo/accounts` | Demo Accounts | Công khai theo projection/rate limit |
| POST | `/api/auth/login` | Login | Công khai theo projection/rate limit |
| POST | `/api/auth/logout` | Logout | Session + RBAC/scope trong route |
| GET | `/api/auth/me` | Me | Session + RBAC/scope trong route |
| GET | `/api/dashboard` | Dashboard | Session + RBAC/scope trong route |
| GET | `/api/catalogs` | Catalogs | Session + RBAC/scope trong route |
| POST | `/api/farmer/areas` | Create Area | Session + RBAC/scope trong route |
| GET | `/api/planting-areas` | List Planting Areas | Session + RBAC/scope trong route |
| PATCH | `/api/farmer/areas/{area_id}` | Update Area | Session + RBAC/scope trong route |
| GET | `/api/geo/search` | Search Geography | Session + RBAC/scope trong route |
| POST | `/api/farmer/seasons` | Create Season | Session + RBAC/scope trong route |
| POST | `/api/farmer/cultivation-logs` | Create Cultivation Log | Session + RBAC/scope trong route |
| POST | `/api/lots` | Create Lot | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/handover` | Handover Lot | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/receive` | Receive Lot | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/package` | Package Lot | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/qa-review` | Qa Review | Session + RBAC/scope trong route |
| GET | `/api/public/trace/{code}` | Public Trace | Công khai theo projection/rate limit |
| GET | `/api/public/trace/{code}/qr.svg` | Public Qr | Công khai theo projection/rate limit |
| POST | `/api/public/trace/{code}/feedback` | Create Feedback | Công khai theo projection/rate limit |
| GET | `/api/admin/users` | Admin Users | Session + RBAC/scope trong route |
| POST | `/api/admin/users` | Create User | Session + RBAC/scope trong route |
| PATCH | `/api/admin/users/{user_id}/status` | Admin User Status | Session + RBAC/scope trong route |
| GET | `/api/admin/audit-logs` | Admin Audit Logs | Session + RBAC/scope trong route |
| GET | `/api/admin/rbac` | Admin Rbac | Session + RBAC/scope trong route |
| GET | `/api/admin/system-status` | Admin System Status | Session + RBAC/scope trong route |
| GET | `/api/lots/{lot_id}` | Lot Detail | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/reject-handover` | Reject Handover | Session + RBAC/scope trong route |
| POST | `/api/batches/transform` | Transform | Session + RBAC/scope trong route |
| GET | `/api/lots/{lot_id}/genealogy` | Genealogy | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/recall` | Recall | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/dispatch` | Dispatch | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/qr` | Issue Qr | Session + RBAC/scope trong route |
| GET | `/api/notifications` | Notifications | Session + RBAC/scope trong route |
| POST | `/api/notifications/{notification_id}/read` | Read Notification | Session + RBAC/scope trong route |
| GET | `/api/geo/provinces` | Provinces | Session + RBAC/scope trong route |
| GET | `/api/geo/provinces/{code}` | Province Detail | Session + RBAC/scope trong route |
| PUT | `/api/admin/geo/provinces/{code}` | Import Boundary | Session + RBAC/scope trong route |
| GET | `/api/geo/areas` | Geo Areas | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/risk-analysis` | Risks | Session + RBAC/scope trong route |
| GET | `/api/lots/{lot_id}/alerts` | Alerts | Session + RBAC/scope trong route |
| PATCH | `/api/alerts/{alert_id}` | Review Alert | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/assistant` | Staff Assistant | Session + RBAC/scope trong route |
| POST | `/api/public/trace/{code}/assistant` | Consumer Assistant | Công khai theo projection/rate limit |
| POST | `/api/lots/{lot_id}/files` | Upload | Session + RBAC/scope trong route |
| GET | `/api/lots/{lot_id}/files` | Files | Session + RBAC/scope trong route |
| GET | `/api/lots/{lot_id}/files/{file_id}` | Download | Session + RBAC/scope trong route |
| GET | `/api/public/trace/{code}/files/{file_id}` | Public Download | Công khai theo projection/rate limit |
| GET | `/api/organizations` | Organizations | Session + RBAC/scope trong route |
| POST | `/api/admin/organizations` | Create Organization | Session + RBAC/scope trong route |
| PATCH | `/api/admin/users/{user_id}/role` | Update Role | Session + RBAC/scope trong route |
| PUT | `/api/admin/public-field-rules` | Public Rules | Session + RBAC/scope trong route |
| GET | `/api/admin/blockchain/events` | Chain Events | Session + RBAC/scope trong route |
| GET | `/api/lots/{lot_id}/verify-integrity` | Verify | Session + RBAC/scope trong route |
| POST | `/api/admin/blockchain/events/{event_id}/retry` | Retry Event | Session + RBAC/scope trong route |
| GET | `/api/notifications/stream` | Notification Stream | Session + RBAC/scope trong route |
| GET | `/api/organization/profile` | Profile | Session + RBAC/scope trong route |
| PATCH | `/api/organization/profile` | Update Profile | Session + RBAC/scope trong route |
| GET | `/api/planting-areas/{area_id}` | Area Detail | Session + RBAC/scope trong route |
| POST | `/api/admin/catalogs/crops` | Create Crop | Session + RBAC/scope trong route |
| POST | `/api/admin/catalogs/products` | Create Product | Session + RBAC/scope trong route |
| POST | `/api/admin/checklists` | Create Checklist | Session + RBAC/scope trong route |
| GET | `/api/lots/{lot_id}/checklist` | Checklist For Lot | Session + RBAC/scope trong route |
| POST | `/api/farmer/cultivation-logs/{log_id}/corrections` | Correct Log | Session + RBAC/scope trong route |
| POST | `/api/qa/log-corrections/{request_id}/review` | Review Correction | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/supplement-requests` | Supplement | Session + RBAC/scope trong route |
| GET | `/api/lots/{lot_id}/supplement-requests` | Supplements | Session + RBAC/scope trong route |
| POST | `/api/supplement-requests/{request_id}/responses` | Supplement Response | Session + RBAC/scope trong route |
| POST | `/api/qa/certificates` | Certificate | Session + RBAC/scope trong route |
| GET | `/api/qa/certificates` | Certificates | Session + RBAC/scope trong route |
| GET | `/api/catalogs/materials` | Materials | Session + RBAC/scope trong route |
| POST | `/api/admin/catalogs/materials` | Create Material | Session + RBAC/scope trong route |
| POST | `/api/farmer/harvest-schedules` | Create Schedule | Session + RBAC/scope trong route |
| GET | `/api/harvest-schedules` | Schedules | Session + RBAC/scope trong route |
| POST | `/api/lots/{lot_id}/incidents` | Incident | Session + RBAC/scope trong route |
| GET | `/api/farmer/workspace` | Workspace | Session + RBAC/scope trong route |
| PATCH | `/api/farmer/seasons/{season_id}` | Update Season | Session + RBAC/scope trong route |
| POST | `/api/farmer/seasons/{season_id}/harvests` | Harvest | Session + RBAC/scope trong route |
| POST | `/api/farmer/seasons/{season_id}/tasks` | Create Task | Session + RBAC/scope trong route |
| POST | `/api/farmer/tasks/{task_id}/cancel` | Cancel Task | Session + RBAC/scope trong route |
| POST | `/api/farmer/lots/{lot_id}/handovers` | Allocate | Session + RBAC/scope trong route |
| POST | `/api/farmer/seasons/{season_id}/summary` | Summary | Session + RBAC/scope trong route |
| POST | `/api/farmer/activities/{activity_id}/files` | Activity Upload | Session + RBAC/scope trong route |
| GET | `/api/farmer/activities/{activity_id}/files/{file_id}` | Activity File | Session + RBAC/scope trong route |
| GET | `/api/packer/workspace` | Workspace | Session + RBAC/scope trong route |
| GET | `/api/lots/{lot_id}/workflow-details` | Details | Session + RBAC/scope trong route |
| PATCH | `/api/packer/lots/{lot_id}/storage` | Metadata | Session + RBAC/scope trong route |
| POST | `/api/packer/lots/{lot_id}/stock-adjustments` | Adjust | Session + RBAC/scope trong route |
| POST | `/api/packer/lots/{lot_id}/submit-qa` | Submit Qa | Session + RBAC/scope trong route |
| POST | `/api/qa/lots/{lot_id}/start-inspection` | Start Inspection | Session + RBAC/scope trong route |
| POST | `/api/packer/summary` | Summary | Session + RBAC/scope trong route |
| GET | `/api/qa/workspace` | Workspace | Session + RBAC/scope trong route |
| GET | `/api/qa/lots/{lot_id}/dossier` | Dossier | Session + RBAC/scope trong route |
| GET | `/api/qa/trace/{lot_id}` | Genealogy | Session + RBAC/scope trong route |
| POST | `/api/qa/requests/{case_id}/accept` | Accept | Session + RBAC/scope trong route |
| PUT | `/api/qa/requests/{case_id}/draft` | Save Draft | Session + RBAC/scope trong route |
| POST | `/api/qa/requests/{case_id}/decisions` | Decide | Session + RBAC/scope trong route |
| POST | `/api/qa/lots/{lot_id}/retest` | Retest | Session + RBAC/scope trong route |
| POST | `/api/qa/reports/{report_id}/amendments` | Amend | Session + RBAC/scope trong route |
| POST | `/api/qa/trace/{lot_id}/containment` | Contain | Session + RBAC/scope trong route |
| POST | `/api/qa/checklists` | Create Standard | Session + RBAC/scope trong route |
| POST | `/api/qa/external-certificates` | Record Certificate | Session + RBAC/scope trong route |
| GET | `/api/qa/certificates/{certificate_id}/file` | Certificate File | Session + RBAC/scope trong route |
| POST | `/api/qa/lots/{lot_id}/risk-analysis` | Qa Risks | Session + RBAC/scope trong route |
| POST | `/api/qa/lots/{lot_id}/summary` | Qa Summary | Session + RBAC/scope trong route |
| GET | `/api/admin/control/workspace` | Workspace | Session + RBAC/scope trong route |
| GET | `/api/admin/control/organizations` | Organizations | Session + RBAC/scope trong route |
| PATCH | `/api/admin/control/users/{user_id}/organization` | User Scope | Session + RBAC/scope trong route |
| PATCH | `/api/admin/control/organizations/{org_id}` | Org Status | Session + RBAC/scope trong route |
| GET | `/api/admin/control/cases` | Cases | Session + RBAC/scope trong route |
| POST | `/api/admin/control/cases` | Create Case | Session + RBAC/scope trong route |
| PUT | `/api/admin/control/cases/{case_id}` | Update Case | Session + RBAC/scope trong route |
| GET | `/api/admin/control/configuration` | Configuration | Session + RBAC/scope trong route |
| PUT | `/api/admin/control/configuration/operations` | Configure | Session + RBAC/scope trong route |
| GET | `/api/admin/control/ai` | Ai Monitor | Session + RBAC/scope trong route |
| POST | `/api/admin/control/alerts/{alert_id}/assign` | Assign Alert | Session + RBAC/scope trong route |
| GET | `/api/admin/control/blockchain/{event_id}/integrity` | Integrity | Session + RBAC/scope trong route |
| GET | `/api/admin/control/audit` | Audit Records | Session + RBAC/scope trong route |
| GET | `/api/admin/control/export` | Export | Session + RBAC/scope trong route |
| GET | `/api/admin/control/catalogs` | Catalogs | Session + RBAC/scope trong route |
| POST | `/api/admin/control/catalogs/{category}` | Create Catalog | Session + RBAC/scope trong route |
| PATCH | `/api/admin/control/catalogs/{category}/{record_id}` | Catalog Status | Session + RBAC/scope trong route |
| GET | `/api/admin/control/health` | Health | Session + RBAC/scope trong route |
| POST | `/api/admin/control/health/probe` | Probe | Session + RBAC/scope trong route |
| GET | `/api/catalogs/packaging-specifications` | Packaging Catalog | Session + RBAC/scope trong route |
| POST | `/api/public/feedback/status` | Feedback Status | Công khai theo projection/rate limit |
| GET | `/api/customer/feedback` | Own Feedback | Session + RBAC/scope trong route |
| GET | `/api/feedback/inbox` | Inbox | Session + RBAC/scope trong route |
| PATCH | `/api/feedback/{feedback_id}` | Reply | Session + RBAC/scope trong route |
