# FR/NFR traceability — cập nhật 05/12/2026

Luồng thu hoạch/QR mới nhất: [ghi nhận kg, kết thúc mùa vụ, bản đồ lịch sử, MySQL và QR thực](TRACE_FLOW_20261205.md). Migration 005 cho phép QR theo lô không buộc có danh mục GS1; giữ dữ liệu nguồn và các liên kết cũ.

Yêu cầu đang áp dụng: [tích hợp cơ sở thu mua & đóng gói ngày 05/12/2026](FACILITY_INTEGRATION_20261205.md). Giao diện Packer và QA được hợp nhất thành 5 mục, kiểm định có 3 mục con. PACKER/QA vẫn là các quyền backend riêng theo tổ chức. Các bảng đối chiếu theo ngày bên dưới giữ lịch sử yêu cầu, số trang cũ không còn là tiêu chí hiện tại.

Nguồn: FULL SYSTEM UPGRADE ngày 02/12 và yêu cầu GIS, Farmer, Packer và QA ngày 03/12. Ràng buộc giữ nguyên frontend áp dụng cho đợt backend 02/12; các màn hình Farmer/Packer/QA sau đó được người dùng yêu cầu cụ thể. Workspace không có bộ FR/NFR/Use Case gốc riêng để xác nhận các mã FR001–FR065; không suy đoán các mã này. Các mã dưới ánh xạ trực tiếp yêu cầu đã nhận.

| ID | Yêu cầu | Hiện thực / bằng chứng / giới hạn |
| --- | --- | --- |
| FC-02 | Database/migration | PostgreSQL/Supabase, MySQL, SQLite; 91 bảng/192 FK; QA migration giữ 177 bản ghi cũ, 0 trường cũ đổi |
| FC-03-F | Farmer | Vùng, mùa vụ, nhật ký typed, lịch, thu hoạch, bàn giao từng phần; [Farmer workflow](FARMER_WORKFLOW_20261203.md); hồi quy trong 40 tests |
| FC-03-P | Packer | 9 trang WMS, business logic xuyên vai trò; [Packer workflow](PACKER_WORKFLOW_20261203.md) |
| FC-03-Q | QA | 8 trang QMS, mẫu/nháp/kết quả, checklist version, đồ thị nguồn, AI, chứng nhận, cách ly/thu hồi; [QA workflow](QA_WORKFLOW_20261203.md) |
| FC-03-A | Admin | Tài khoản, role, tổ chức, danh mục, audit, trạng thái tích hợp; nhiều công cụ nâng cao vẫn qua API |
| FC-03-C | Customer | Public projection, QR, feedback/assistant, quy cách thành phẩm; không công khai tài khoản/liên hệ/chứng từ riêng |
| FC-04 | PWA/Switch View | Chưa triển khai, ngoài phạm vi hiện tại |
| FC-05 | Single Source of Truth | Transaction, stock/version locks, fingerprint idempotency; concurrency 1 thành công/1 conflict; Packer refresh 20 giây/focus, chưa push realtime |
| FC-06 | Blockchain | Canonical FC-C14N-1, Solidity, outbox/retry/verify, facts Packer; 4 tests EVM ký tx local; chưa Sepolia |
| FC-07 | GIS/tỉnh/polygon | Worker cùng origin, 34 tỉnh, boundary/mask/containment, focus vùng đã lưu; [GIS report](GIS_FIX_20261203.md) |
| FC-08-R | Risk có căn cứ | Risk engine hiện có và packer-rules-v1; record IDs và ngưỡng rõ; chưa OCR/ML/scan anomaly |
| FC-08-A | AI | Adapter Gemini/local, context theo quyền, citations/cache/quota, Packer summary; AI_UNAVAILABLE khi thiếu cấu hình; chưa gọi model thật |
| FC-09 | Passport/QR | URL/SVG/preview/download/print layout, timeline, nguồn/quy cách; browser tải SVG/mở passport đạt; chưa camera/máy in vật lý |
| FC-10 | Genealogy | BatchEdge N:M, transformation, backward/forward; đồ thị tương tác QA và bảng Packer; test nhiều nguồn/đầu ra và RLS khác nông hộ |
| FC-11 | Recall | Lan hậu duệ, lý do/lịch sử xuất; chặn QR/dispatch sau recall; giữ passport cảnh báo |
| FC-12 | GUI | Farmer workflow/Packer WMS/QA QMS theo design system; không redesign toàn bộ vai trò ngoài phạm vi |
| FC-13 | Audit/upload/security | Append-only, private files, MIME/checksum, scope/RLS, notifications; chưa Supabase Storage/project thật |
| FC-14 | Kiểm thử | 40 backend tests, 36 PGlite checks, browser Packer→QA→QR→xuất; [Kết quả](TEST_RESULTS.md) |
| FC-15/16 | Deployment/tài liệu | Vercel entry/env, DDL/ERD/OpenAPI, backup/restore; chưa deployment cloud |

## Đối chiếu yêu cầu Packer

| ID | Yêu cầu | Hiện thực / kiểm chứng |
| --- | --- | --- |
| P-01 | Sidebar 9 mục riêng | Tổng quan, nhận/thu mua, raw stock, xử lý, QA, finished stock, QR/xuất, AI, audit |
| P-02 | Yêu cầu thực từ Farmer | Database đúng cơ sở; nguồn, mùa vụ, nhật ký/tài liệu/Blockchain; receive/return/loss/reject, Farmer remaining đồng thời |
| P-02-M | Thu mua tài chính nếu FR/NFR có | Chưa có tài liệu riêng xác định giá/công nợ; không tự xây thanh toán hoặc sổ tài chính |
| P-03 | Kho theo lô | Initial/available/used/location/grade; incidents before/delta/after, lý do/quyền/audit, chống tồn âm |
| P-04 | Phân loại/tách/gộp/đóng gói N:M | Đúng crop/grade/custody, tịnh/units/dates/expiry basis/handler, mass balance, phần còn lại, genealogy |
| P-05 | QA độc lập | PACKAGED→QA_PENDING/REVIEWING/SUPPLEMENT/RETEST_PENDING→APPROVED/REJECTED; cách ly/thu hồi khóa; version/result bất biến |
| P-06 | Kho thành phẩm/QR/xuất | Hai bảng đủ/chưa đủ điều kiện; QA+nguồn+expiry; xuất cần active QR+stock+nguyên đơn vị; recipient/time/history |
| P-07 | AI đúng ngữ cảnh | Receipt discrepancy, loss, usage conflict, thiếu nhật ký/nguồn bị khóa/expiry; AI summary riêng, không cảnh báo ngẫu nhiên |
| P-08 | Schema/quyền/transaction | Additive columns, row lock/CAS, fingerprint ledger, FK/outbox; PostgreSQL đọc ancestry không mở quyền sửa stock |
| P-09 | ERP UX nhất quán Farmer | Bảng, lọc, trạng thái, pagination, toolbar, CTA theo giai đoạn, scoped styles |
| P-10 | Test & hồi quy | API partial/reject/split/merge/loss/negative/duplicate/unauthorized/concurrency; browser nhận→phân loại→pack→QA→QR→export; Farmer regression |

## NFR

| NFR | Cơ chế | Kết quả / giới hạn |
| --- | --- | --- |
| Bền vững | Database nguồn chính, backup ngoài repo, migration bổ sung | MySQL 177 bản ghi cũ giữ nguyên, test SQLite tách biệt |
| Toàn vẹn | FK/index, Decimal/grams, transaction/version, immutable records | 40 tests và 36 PGlite checks đạt; chưa benchmark tải |
| Bảo mật | HttpOnly digest, CSRF/rate limit, role/org scope, PostgreSQL RLS | Tách scope đọc nguồn/sửa kho; Next.js còn cảnh báo bảo mật chưa nâng dependency |
| Riêng tư | Public allowlist, hash lên chain, AI projection giới hạn | Không gửi raw private notes/chứng từ vào Packer summary |
| Khả dụng | No-config/quota/error rõ, persisted outbox/retry | Fault injection/EVM local; chưa outage cloud thật |
| Chi phí | Chạy local, không tự bật billing/provider | Quota cloud tùy provider |
| Khôi phục | Backup/restore vào DB trống | Tests đạt; file storage cần backup riêng |
| Hiệu năng | Index, pagination UI, audit 500, AI 100 lô | Workspace tải lot trong scope; chưa benchmark WMS tải lớn |

## Đối chiếu yêu cầu Quality Assurance

| ID | Yêu cầu | Hiện thực / kiểm chứng |
| --- | --- | --- |
| Q-01 | Sidebar 8 mục riêng | Overview, requests, inspections, genealogy, risk, certificates, containment, audit; routes cũ có alias |
| Q-02 | Yêu cầu thực/tiếp nhận/phân công | Case gắn dossier version trong transaction Packer; ưu tiên, QA cùng tổ chức, người phụ trách/CAS |
| Q-03 | Hồ sơ 8 tab | Farmer/Packer source, polygon, mùa vụ, nhật ký/thu hoạch, receipt/processing, reports, AI và verification riêng |
| Q-04 | Checklist/mẫu/nháp | Phiên bản crop/standard/nguồn, mã/ngày mẫu, actual/method/threshold/unit/verdict/evidence/comment; không sinh số đo/ngưỡng |
| Q-05 | Quyết định có căn cứ | Approve/reject/supplement/retest; actor/time, immutable reports, correction links; sau duyệt tái kiểm định giữ hold/QR cho đến release rõ ràng |
| Q-06 | Batch Genealogy | Đồ thị click node/truy ngược/xuôi; nguồn/mùa vụ/polygon, khối lượng thật từ BatchEdge |
| Q-07 | Risk/AI | qa-rules-v1 với record IDs, thời gian cách ly chỉ từ nguồn đã khai báo và ngày VN; xác nhận/bác bỏ/xác minh thêm; AI tùy cấu hình |
| Q-08 | Chứng nhận | Kết quả nội bộ tách hồ sơ chứng nhận bên ngoài; số/scope/issuer/dates/proof, không tự cấp VietGAP/GlobalG.A.P. |
| Q-09 | Cách ly/thu hồi | Scope QA→proposal Admin khi vượt quyền; genealogy cascade, giữ Customer QR cảnh báo, không xóa trace |
| Q-10 | DB/Blockchain/test | 91 bảng/192 FK/106 API; append-only/scope/outbox; 40 tests, 36 PG checks, 4 EVM tests và UI QA→Packer→Customer |


## Admin Control Tower (yêu cầu 03/12/2026)

| Phạm vi | Triển khai | Kiểm tra |
|---|---|---|
| 11 tab, KPI, filter, GIS, drilldown | control-tower.tsx, control_tower.py, api_control.py | test_control_tower, MySQL API smoke, build |
| Tài khoản/org/RBAC | api_admin, api_public_admin, control/users/organization | test_control_tower + regression |
| Incident, genealogy, recall | control_case/change, QA trace, existing recall | concurrency/idem/audit tests + QA/Packer regression |
| AI/model/quota/threshold version | control_policy, AIAlert assignment, service_observation | configuration and monitoring tests |
| Blockchain/integrity/retry | existing chain_outbox/verifier/worker | existing signed EVM tests; no production tx claim |
| Catalog lifecycle/export/health | catalog status/version, packaging FK, CSV/probes | catalog immutability, RLS 36 checks, health/export tests |

Không có bản FR gốc đánh số đầy đủ trong workspace; bảng này ánh xạ yêu cầu người dùng, không tự gán số FR.


## Customer Web & PWA (03/12/2026)

| Yêu cầu | Triển khai | Xác minh |
|---|---|---|
| Web/mobile, bỏ ERP, lookup/history | customer-app, dashboard Customer redirect, shared consumer API gateway | TypeScript/build/HTTP smoke; chưa browser visual |
| Camera/image QR -> QR trong DB | qr-scanner/getUserMedia/jsQR, public API validation | PNG QR từ chain Farmer/Packer/QA được giải mã và đối chiếu; chưa hardware phone |
| Passport/timeline/GIS/multi-origin | passport projection allowlist, customer-map | test_customer_experience merge 2 origins, private polygon |
| Blockchain/AI public | existing verifier + customer_answers/AI adapter | actual hashes only, unanchored/AI unavailable/direct references tests |
| Feedback -> QA/Admin/receipt | api_customer, feedback status changes, inbox | owner/role/digest/version/public-private tests, PostgreSQL RLS |
| PWA/offline | manifest/icons/consumer-sw/gateway no-store | scripts/test-consumer.mjs; không cache API hoặc passport |

Không thêm thương mại điện tử/thanh toán. Hosting hiện chưa có HTTPS cấu hình nên chưa kiểm thử thiết bị thật.


## Tinh gọn workflow — 04/12/2026

Yêu cầu mới thay số trang 7/9/8/11 trước đây bằng Farmer 4, Packer 4, QA 3, Admin 5; Customer 3 điều hướng chính với Web/Mobile PWA dùng chung dữ liệu. Nghiệp vụ, schema, scope, audit, genealogy và outbox không bị xóa. Các yêu cầu cũ về số lượng trang được gộp vào hồ sơ/context/subview, không coi là yêu cầu bắt buộc phải giữ module độc lập. Xem [phân loại KEEP/MERGE/SIMPLIFY/REMOVE và kết quả](SIMPLIFICATION_20261204.md).
