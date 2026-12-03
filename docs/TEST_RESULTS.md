# Chuyển ngôn ngữ VI/EN — 03/12/2026

- Đồng bộ locale giữa sidebar và nội dung Farmer, Packer, QA, Admin, Customer, đăng nhập và trang công khai. Giữ tên riêng, mã hồ sơ, nội dung người dùng và giá trị form.
- Bổ sung 1.638 bản dịch UI và 60 mẫu thông báo có biến; xử lý nhãn do API trả về, ngày/số, tiêu đề trang, báo cáo QA và màn hình offline. Không đổi schema hoặc dữ liệu nghiệp vụ.
- `node scripts/test-i18n.mjs`: **1.705 kiểm tra đạt**, render VI/EN của bảng/form/trạng thái, kiểm tra mẫu thông báo và audit 60 file TSX (text, thuộc tính, giá trị form).
- `node scripts/test-consumer.mjs`: **11 kiểm tra đạt**, API/passport không được cache.
- Backend: **46 passed**, gồm 2 ca ngôn ngữ mới cho 8 câu hỏi công khai và việc tách locale giữa các request; 2 cảnh báo deprecation cũ. Database SQLite tạm.
- `pnpm check` đạt. `pnpm build` đạt (exit 0), sinh 35 trang; Next.js vẫn có cảnh báo bảo mật của phiên bản hiện tại.
- OpenAPI xuất lại: 130 operations. HTTP localhost Dashboard/Customer/API đều 200; backend đang chạy đã nhận trường locale mới. Công cụ trình duyệt timeout khi kết nối localhost; chưa xác minh trực quan hoặc thao tác đổi ngôn ngữ trên thiết bị.

---

# Customer Web & Mobile PWA — 03/12/2026

- Backend: **44 passed**, gồm 42 ca hồi quy và 2 ca Customer mới. Sau khi thêm kiểm tra ảnh công khai/nội bộ, 2 ca Customer chạy lại đều đạt.
- PostgreSQL/PGlite: **41 checks passed**, schema 97 bảng; kiểm tra quyền QA, public receipt digest và chặn ghi phản hồi từ khách.
- Parser QR + offline service worker: **11 checks passed**, không cache API hoặc hồ sơ sản phẩm.
- QR PNG chứa canonical URI của lô Packer/QA trong database tạm được **jsQR giải mã đúng**. Test bao gồm ảnh public/private, QR sai/chưa công bố, AI unavailable, nguồn gốc nhiều vùng, thu hồi và phản hồi có mã tra cứu.
- `pnpm check` đạt; production build sinh 35 trang, gồm manifest và gateway Customer. Build cuối được kiểm tra sau thay đổi giao diện.
- HTTP thực tế: `/trace`, trang mã, manifest, SW, icon, offline page đều 200; QR không tồn tại qua gateway 404/no-store; đường dẫn Admin qua gateway Customer 404.
- Migration MySQL đạt; đối chiếu 168 dòng nghiệp vụ gốc: 0 mất, 0 thay trường cũ (loại trừ session/rate limit).
- Chưa có hosting HTTPS (public base localhost). Browser tool lỗi attach/timeout; **chưa xác minh camera phần cứng, quét bằng điện thoại, cài PWA hay GUI trực quan**. Không báo các mục này là đã kiểm thử thiết bị.
- Next.js hiện có security advisory; chưa nâng dependency trong phạm vi này.
- Báo cáo chi tiết: [CUSTOMER_PWA_20261203.md](CUSTOMER_PWA_20261203.md).

---

# Admin Control Tower — 03/12/2026

- Backend hồi quy: **42 passed**, gồm 2 ca Control Tower mới và 40 ca Farmer/Packer/QA/Blockchain hiện có. Database SQLite tạm, không seed MySQL.
- Kiểm tra sau cùng sau khi giới hạn checklist chung và GIS: Admin + QA **8 passed**; `pnpm check` đạt.
- PostgreSQL qua PGlite WASM: **36 checks passed**, 96 bảng, RLS và guards cài lặp lại được.
- TypeScript: `pnpm check` đạt. Build production chạy thành công, 34 trang; lần build cuối bao gồm timeline/genealogy và biểu mẫu checklist.
- MySQL: migration đạt; `/api/health` báo 96 bảng. Admin login và workspace/catalogs/ai/health/cases đều HTTP 200.
- Đối chiếu backup: 179 dòng gốc, 0 trường gốc thay đổi; một auth_session hết hạn được dọn. Vùng/mùa vụ/lô/QA giữ nguyên.
- Browser automation lỗi attach webview nên chưa xác minh hình ảnh/interaction bằng trình duyệt. Không tuyên bố kiểm thử cloud AI/Supabase/production Blockchain.
- Báo cáo: [ADMIN_CONTROL_TOWER_20261203.md](ADMIN_CONTROL_TOWER_20261203.md).

---

# Kết quả kiểm thử thực tế

## Quality Assurance và hồi quy Farmer/Packer — 03/12/2026

- `backend/.venv/Scripts/python -m pytest -q --tb=short` từ `backend`: **40 passed**, 2 cảnh báo deprecation websockets/Starlette-httpx. SQLite test riêng, không ghi lô thử vào MySQL.
- `node ../tests/postgres.mjs` từ `backend/blockchain`: **36 checks passed**, **91 bảng**, DDL/security áp dụng lặp. Thêm case/report scope, chặn Packer sửa nháp, chặn tổ chức khác xem case và append-only report kể cả migration owner.
- Schema/OpenAPI xuất lại: **91 bảng, 192 FK, 106 operations**. Ruff F, compileall và `pnpm check` đạt; `pnpm build` compile/typecheck/25 trang đạt, retry cùng lệnh exit 0. Cảnh báo bảo mật Next.js 16.4.4 còn tồn tại.
- 4 tests EVM local ký transaction thật; bài mới neo và verify snapshot mẫu/checklist/kết quả/report và bản đính chính. Không phải Sepolia.
- 6 bài API QA mới: quan sát/nháp/ban hành/immutable/idempotency/QR; supplement→retest→reject→new approve; genealogy 1→2 và QA proposal→Admin quarantine/recall; chứng nhận có PDF/withdrawal rule có nguồn/cảnh báo/AI_UNAVAILABLE; phân công QA cùng đơn vị/chặn người khác/stale update/tổ chức khác; lô APPROVED tái kiểm định giữ QR+hold cho tới PASS/xác nhận mở khóa và chặn nguồn recall.
- IAB test UI trên database tạm: tiếp nhận, ưu tiên/phân công, lập mẫu/ngày/3 chỉ tiêu, lưu nháp/reload, ban hành, tải báo cáo HTML, tạo đính chính và kiểm chứng trạng thái chưa neo. Đồ thị truy xuôi từ nguồn tìm đủ hai thành phẩm 14/10 kg. Packer đăng nhập lại thấy kết quả/bản đính chính; QR mở passport Customer đúng lô. Console error cuối luồng: không có. Không có xét nghiệm/chứng nhận thực được phát hành từ dataset thử.
- MySQL migration: đối chiếu **177 bản ghi cũ, 0 mất, 0 trường cũ đổi** ngay sau migration, trước chuyển tài khoản để mở dashboard. Giữ 3 vùng trồng/2 mùa vụ. Server test đã dừng; server chính `:3000`/`:8000` tiếp tục chạy.

[Báo cáo QA và giới hạn](QA_WORKFLOW_20261203.md). Các biên bản bên dưới là kết quả lịch sử của những đợt trước.

## Packer và hồi quy Farmer — 03/12/2026

- `backend/.venv/Scripts/python -m pytest -q --tb=short` từ `backend`: **33 passed**, 2 cảnh báo deprecation của websockets và Starlette/httpx; 35,48 giây. Database SQLite tạm, không seed vào MySQL đang dùng.
- `node ../tests/postgres.mjs` từ `backend/blockchain`: **29 checks passed**, 89 bảng. DDL/security chạy lặp lại, append-only, Farmer/Packer/QA/Admin scope; Packer đọc nguồn Farmer qua bàn giao, QA đọc toàn bộ tổ tiên nhiều nông hộ nhưng không sửa tồn kho tổ tiên.
- `pnpm check`: exit 0. `pnpm build`: compile/typecheck/21 trang đạt, lần retry cùng lệnh exit 0. Next.js 16.4.4 vẫn cảnh báo bảo mật; chưa nâng dependency trong đợt này.
- Ruff lỗi F và Python compileall: đạt. OpenAPI/DDL/ERD xuất lại: **91 operations, 89 bảng, 178 FK**.
- 3 test Blockchain sử dụng Ganache, bytecode Solidity, ví tạm, ký transaction và đọc receipt/hash thật. Bài Packer mới kiểm tra facts thực nhận/trả lại, nguyên liệu sử dụng, hao hụt/phụ phẩm và version gửi QA đều được neo và xác minh. Đây là **EVM local**, chưa phải Sepolia.
- Các bài API mới kiểm tra nhận 100→80 kg trả lại 20 kg, nhận 60→55 kg ghi hao hụt; đóng gói N:M 135 = 120 thành phẩm + 10 hao hụt + 5 phụ phẩm; QA yêu cầu bổ sung/khóa duyệt, trả lời, tái kiểm định/checklist; QR đúng nguồn, xuất kho, idempotency, thu hồi lan truyền, hết hạn, điều chỉnh tồn và phân quyền.
- Kiểm tra 2 client đồng thời dùng 7 kg từ cùng 10 kg: một 201, một 409, còn 3 kg. Chặn dùng/xuất vượt kho, số đơn vị không khớp, hạn dùng thiếu căn cứ và sửa phân hạng thành phẩm đã chốt.
- Trình duyệt IAB trên môi trường tạm `127.0.0.1:3001`/API `:8001`: Farmer tạo lô qua API; Packer thao tác UI nhận 80/100 kg, trả 20, phân loại A, dùng 60 để đóng 50 túi × 1 kg + 5 kg hao hụt + 5 kg phụ phẩm, còn 20 kg nguyên liệu; gửi QA. Đăng nhập QA ở UI, bắt đầu kiểm định, chọn từng tiêu chí và phê duyệt. Trở lại Packer, tải SVG QR, mở đúng passport, xuất 10 túi; bảng còn 40 kg, lịch sử ghi đơn vị nhận/thời điểm/10 đơn vị. Trang được tải lại và trạng thái QA vẫn tồn tại. Console error sau thao tác: không có. Không kiểm thử máy in hay camera vật lý.
- MySQL: migrate bổ sung thành công; đối chiếu backup trước Packer: **176 bản ghi, 0 bản ghi mất, 0 trường cũ thay đổi**, gồm 3 vùng trồng và 2 mùa vụ. Main health 200/mysql/89 bảng; trang đăng nhập và route kho nguyên liệu 200. Các server test đã dừng; server người dùng `:3000`/`:8000` tiếp tục chạy.

Chi tiết thay đổi và giới hạn: [Packer workflow](PACKER_WORKFLOW_20261203.md). Các mục dưới là biên bản **lịch sử ngày 02/12**, không thay thế kết quả mới ở trên.

## Biên bản backend ngày 02/12/2026

## Backend

Lệnh `backend/.venv/Scripts/python -m pytest -q --tb=short`, chạy từ `backend`: **22 passed**, 2 cảnh báo dependency, 65.87 giây ở lần xác minh cuối. Test dùng SQLite trong thư mục tạm, foreign keys bật, không xóa database người dùng. Bao gồm baseline cũ và các test nâng cấp trong `test_upgrade.py`, `test_blockchain.py`.

Các bài đã chạy gồm workflow Farmer→Packer→QA→Customer, phiên cookie riêng, polygon lưu/đọc lại, chặn bỏ qua nhật ký, tách/gộp và hao hụt, xuất vượt kho, thu hồi lan truyền tới sản phẩm đã xuất, QR còn truy xuất và cảnh báo sau thu hồi, từ chối tiếp nhận, kết quả checklist FAIL, idempotency fingerprint, stale version, session digest, tổ chức khác, Customer không truy cập nội bộ, MIME giả, file private, CSRF, rate limit, canonical hash, alert có bằng chứng, bổ sung hồ sơ, hiệu chỉnh không ghi đè nhật ký gốc, ghi nhận vật tư, lịch thu hoạch, SSE, backup/restore và từ chối restore đè dữ liệu.

Test lỗi quota Gemini dùng HTTP transport giả lập 429; đây là fault injection, không phải cuộc gọi Gemini thật. Khi không có key, test xác nhận `AI_UNAVAILABLE`/`DATABASE_RETRIEVAL`, không có câu trả lời mô hình giả.

## Blockchain

Hai bài trong bộ 22 test khởi chạy Ganache trên cổng local ngẫu nhiên, triển khai bytecode Solidity đã compile, tạo ví tạm, ký và gửi transaction qua JSON-RPC. Đã kiểm tra receipt thành công, block number, hash đọc lại từ contract, reconciliation giữ cùng transaction, phát hiện payload khác, writer trái phép và từ chối ghi đè commitment. EVM được đóng sau test. Đây là EVM local, chưa phải Ethereum Sepolia.

## PostgreSQL và RLS

Lệnh `node ../tests/postgres.mjs` từ `backend/blockchain`: **14 checks passed**, PostgreSQL qua PGlite WASM, **88 bảng**. Đã áp dụng DDL và security hai lần, kiểm tra Farmer/Packer/QA/Admin, tách tổ chức, public/không public, ngăn anonymous insert, audit visibility và append-only kể cả với migration owner. Chưa kiểm thử TCP psycopg, Supavisor hay Supabase project thật.

## MySQL đang sử dụng

- Backup trước migration được lưu ngoài repository trong thư mục riêng của người dùng.
- Migration bổ sung đã chạy thành công, database từ 78 lên 88 bảng.
- Sau migration và smoke test, đối chiếu **112 bản ghi cũ**, **0 trường cũ khác biệt**, **0 bản ghi mất**.
- ASGI smoke với database MySQL thật: health 200, 5 role login 200 và dashboard 200, OpenAPI 200.
- Mã mẫu `XOAI-001` trả 404 vì không tồn tại trong database hiện tại. Không tự seed lại dữ liệu nghiệp vụ vào MySQL. Luồng QR đầy đủ được xác minh trong dataset test riêng.
- Smoke đăng nhập tạo audit/session/rate-limit hợp lệ; không sửa hồ sơ, tồn kho hoặc dữ liệu lô cũ.

## Frontend giữ nguyên

- `pnpm check`: đạt.
- `pnpm build`: compile/typecheck/static pages đạt; lần chạy đầu bị chặn bởi cảnh báo bảo mật của Next.js, lần chạy tiếp theo exit 0 và vẫn có cảnh báo. Chưa cập nhật package/lock frontend.
- SHA-256 của **61 file** frontend/package/config so với trước khi sửa: **0 thay đổi**. Chi tiết `FRONTEND_INTEGRITY.json`.
- Ruff kiểm tra lỗi F và Python compileall: đạt. Không có kiểm thử camera/thiết bị hoặc screenshot trình duyệt được ghi nhận.

## Đối chiếu 20 tình huống trong yêu cầu

| # | Tình huống | Kết quả và phạm vi |
| --- | --- | --- |
| 1 | Chọn tỉnh/vẽ polygon | API polygon đạt; mã tỉnh đủ 34; containment từ chối khi chưa nhập boundary; chưa thao tác UI chọn tỉnh |
| 2 | Polygon sau lưu/refresh | API tạo/đọc từ database đạt; chưa mở browser để reload bản đồ |
| 3 | Mùa vụ, nhật ký, thu hoạch | API đạt; tạo lô khi thiếu nhật ký bị chặn |
| 4 | Yêu cầu bàn giao | API đạt |
| 5 | Packer nhận ở trình duyệt khác | Client/cookie jar độc lập đạt; chưa chạy 2 browser thật |
| 6 | Tiếp nhận, đóng gói | API đạt, không bịa số liệu nhiệt độ/độ ẩm |
| 7 | QA nhận hồ sơ | API đúng scope đạt |
| 8 | Cảnh báo có căn cứ | Duplicate activity + record IDs đạt, nhãn quy tắc rõ |
| 9 | QA phê duyệt | API đạt; chặn tiêu chí bắt buộc FAIL |
| 10 | QR | URL và SVG API đạt trong dataset test |
| 11 | Quét điện thoại | Chưa xác minh; cần URL HTTPS public |
| 12 | Hồ sơ đầy đủ | API passport/genealogy/timeline đạt trên dataset test |
| 13 | Blockchain thật | Contract và transaction ký thật EVM local đạt; Sepolia chưa cấu hình |
| 14 | Customer hỏi AI | Retrieval/unavailable đạt; HTTP quota lỗi được giả lập; model thật chưa gọi |
| 15 | Thu hồi | API từ nguồn lan tới hậu duệ đạt |
| 16 | Quét lại QR thu hồi | GET lại API vẫn 200 và cảnh báo thu hồi đạt; chưa quét camera |
| 17 | Truy cập trái phép | API roles/org, session, PostgreSQL RLS đạt trong các test đã nêu |
| 18 | Từ chối/lỗi dịch vụ | Từ chối bàn giao, QA fail, contract revert, no-config, quota injection đạt; outage cloud thật chưa thử |
| 19 | Tách/gộp/mass integrity | API transaction, Decimal, loss, overstock, stale update đạt |
| 20 | Đổi thiết bị/đăng nhập lại | Client/session mới đọc lại database đạt; chưa kiểm thử 2 thiết bị vật lý |

Không có deployment online, transaction Sepolia, model Gemini thật hoặc Supabase Storage thật nào được đánh dấu đã xác minh trong báo cáo này.
