# FarmChain Supply Chain Control Tower — 03/12/2026

## Phạm vi và quyền hạn

Admin có 11 mục điều hướng: tổng quan toàn chuỗi, tài khoản/phân quyền, tổ chức, GIS, giám sát chuỗi, chất lượng/thu hồi, AI Monitoring, Blockchain Explorer, danh mục, Audit Log, cài đặt. Farmer, Packer và QA giữ nguyên không gian làm việc. API quyết định kiểm định vẫn yêu cầu QA; Admin không được phê duyệt thay QA.

## Dữ liệu và KPI

`GET /api/admin/control/workspace` đọc cùng database nghiệp vụ. KPI và drilldown dùng chung tập dữ liệu. Lô gốc được nhận diện từ quan hệ Batch Edge và nguồn bàn giao; sản lượng không cộng lại lô tách/gộp/tiếp nhận. Diện tích cộng các vùng ACTIVE duy nhất. Mùa vụ là số hồ sơ mùa vụ trong bộ lọc. Nguyên liệu đang chờ đóng gói là lô RECEIVED; kiến trúc hiện tại chưa có lệnh sản xuất IN_PROGRESS nên không giả lập trạng thái đó.

Bộ lọc: ngày, tỉnh, tổ chức, cây, trạng thái, nông hộ, mùa vụ và tìm kiếm mã lô/vùng/QR/nông hộ/Packer. Thời gian theo Việt Nam: ngày tạo lô/vùng, ngày bắt đầu mùa vụ, ngày phát sinh sự kiện/cảnh báo. Bộ lọc tổ chức của lô bao gồm các nguồn và đơn vị tham gia. GIS dùng polygon, mùa vụ và ranh giới tỉnh hiện có; chỉ đọc, có vùng tô màu và giới hạn tỉnh. Mỗi KPI dẫn đến danh sách và giữ bộ lọc.

## Backend và migration

Migration cộng thêm, không thay hoặc xóa hồ sơ cũ:

- `control_case`: vụ việc, lô gốc, tổ chức/người phụ trách, mức độ, ảnh hưởng, hạn, trạng thái và phiên bản.
- `control_case_change`: lịch sử vụ việc bất biến.
- `control_config_version`: cấu hình ngưỡng và thay đổi danh mục bất biến.
- `packaging_specification`: quy cách dùng chung; lô có FK tùy chọn và API Packer kiểm tra tên/khối lượng khi tham chiếu.
- `service_observation`: kết quả probe dịch vụ và lỗi AI đã quan sát, không lưu URL hay thông tin bí mật.
- Cây trồng/đơn vị có trạng thái để ngừng sử dụng; cảnh báo AI có người được phân công.

Vụ việc có transaction, optimistic concurrency, idempotency theo actor/request, FK, audit và sự kiện Blockchain outbox. Cập nhật vụ việc không thay trạng thái kiểm định hoặc khối lượng lô. Phạm vi ảnh hưởng đọc Batch Genealogy. Cách ly/thu hồi tái sử dụng cơ chế cascade hiện có; QR còn truy xuất được và hiển thị cảnh báo.

## Tài khoản và danh mục

Tạo tài khoản dùng mật khẩu băm. Danh sách/CSV không trả password/hash. Chuyển tổ chức, khóa tài khoản và ngừng tổ chức hủy phiên đăng nhập liên quan. Không tự đổi vai trò/phạm vi hoặc ngừng tổ chức Admin đang sử dụng. API Admin được kiểm tra role ở backend, PostgreSQL có RLS cho các bảng mới.

Danh mục không cung cấp DELETE. Crop/material/UOM/spec có ACTIVE/INACTIVE và lịch sử; đơn vị nền tảng kg/ha không được ngừng tùy tiện. Hồ sơ đang tham chiếu vẫn giữ dữ liệu cũ. Tiêu chí hồ sơ dùng API checklist phiên bản hiện có; tiêu chuẩn đo có nguồn tiếp tục thuộc quy trình QA. Tạo checklist chung chỉ nghỉ phiên bản chung cũ, không nghỉ checklist riêng của tổ chức QA. Trạng thái workflow là danh mục hệ thống gắn với state machine, không cho sửa chuỗi trạng thái tùy tiện. Ranh giới tỉnh sử dụng API GIS/import hiện tại, không tạo database GIS khác.

## AI, Blockchain, health và xuất dữ liệu

AI Monitoring hiển thị cảnh báo đã lưu, căn cứ, vai trò, phương pháp, người xác minh, kết quả và tỷ lệ CONFIRMED/(CONFIRMED+DISMISSED). Khi chưa có nhãn thì precision là null. Không tạo điểm ngẫu nhiên. Ngưỡng đình trệ/hao hụt có phiên bản và được dùng bởi giám sát/Packer; đây là ngưỡng rà soát vận hành, không phải ngưỡng an toàn thực phẩm. Token đã dùng và ngân sách cục bộ được phân biệt với quota bên cung cấp chưa đo.

Blockchain Explorer đọc outbox thật: event, actor, timestamp, hash/block/chain nếu có. Integrity sử dụng verifier hiện có; retry giữ nguyên payload/signed transaction, không cho retry CONFIRMED hoặc lỗi integrity. External explorer chỉ bật với transaction có hash và mạng có URL được nhận diện. Sepolia/local là testnet. Không có RPC/contract thì NOT_CONFIGURED/NOT_ANCHORED; không giả giao dịch xác nhận.

Health đo DB/API, quyền truy cập thư mục local và probe AI/storage/RPC theo yêu cầu, có thời điểm quan sát. CONFIGURED_UNCHECKED không được gọi là khỏe. Không công bố uptime/latency giả. Worker hiện không có heartbeat nên hiển thị NO_HEARTBEAT_IN_ARCHITECTURE. CSV kiểm tra quyền, giữ bộ lọc, chống spreadsheet formula injection và ghi audit xuất dữ liệu.

## Triển khai và xác minh

Backup trước migration nằm ngoài repository trong thư mục riêng `.codex/backups/farmchain/before-admin-workflow-20261203-85f0307d359a47e7aa982001de7f79ad.json`. Đối chiếu 179 dòng gốc: không thay trường dữ liệu cũ; một auth_session đã hết hạn không còn, không mất hồ sơ nghiệp vụ. MySQL sau migration: 3 vùng, 2 mùa vụ, 0 lô, 0 yêu cầu QA, 0 vụ việc. Không nạp lô kiểm thử vào MySQL.

Các ca mới dùng database SQLite tạm để thực hiện Farmer → tiếp nhận → đóng gói → gửi QA → giám sát/điều phối. Kiểm tra KPI không cộng trùng, bộ lọc, RBAC, idempotency, phiên bản, audit, CSV, danh mục và tính bất biến. Các bộ kiểm thử Farmer/Packer/QA/thu hồi/QR/EVM hiện có được chạy hồi quy; kết quả cuối được ghi trong TEST_RESULTS.md.

API MySQL thực tế: đăng nhập Admin và GET workspace/catalogs/AI/health/cases đều HTTP 200. Công cụ browser không gắn được webview trong phiên kiểm tra này; chưa xác nhận hình ảnh và tương tác trực quan. Dịch vụ cloud và giao dịch production không được xác nhận nếu chưa có cấu hình thật.

Lưu ý dependency: Next.js 16.4.4 hiện có cảnh báo security advisory từ build tool. Không thay dependency trong đợt Control Tower này; cần xử lý bản vá và kiểm thử tương thích riêng.
