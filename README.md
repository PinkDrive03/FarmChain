Cập nhật toàn bộ giao diện, bộ icon và ảnh ImageGen: [phạm vi, tài nguyên và kiểm thử](docs/FULL_UI_20261203.md).

Cập nhật giao diện app, trợ lý nổi và sửa quét QR: [thay đổi và kiểm thử 03/12/2026](docs/MOBILE_ASSISTANT_QR_20261203.md).

Customer Web/PWA: [trải nghiệm, QR, bảo vệ dữ liệu và triển khai](docs/CUSTOMER_PWA_20261203.md). Mở `/trace`.

Admin Control Tower: [phạm vi, migration và xác minh](docs/ADMIN_CONTROL_TOWER_20261203.md).

# FarmChain

Luồng ngày 05/12: nút Thu hoạch rõ ràng → kg thực tế → bàn giao → tiếp nhận/kiểm định/đóng gói → QR thật → Customer xem nguồn, phân/nước, phân hạng và cơ sở. Thu hoạch hết ẩn polygon ở bản đồ đang canh tác, giữ lịch sử trong MySQL. [Chi tiết và kiểm thử MySQL](docs/TRACE_FLOW_20261205.md).

Cập nhật 05/12/2026: Packer và QA dùng chung giao diện **Cơ sở thu mua & đóng gói**, gồm 5 mục và kiểm định đầu vào/thành phẩm. Đăng nhập có 4 lựa chọn; quyền PACKER/QA vẫn cấp riêng theo tổ chức. [Thay đổi, migration và kiểm thử](docs/FACILITY_INTEGRATION_20261205.md).

Giao diện app Farmer/Customer được tinh chỉnh gọn hơn: [chi tiết thay đổi và kiểm tra 04/12](docs/APP_REFRESH_20261204.md).

Customer luôn dùng giao diện app điện thoại như Farmer trên mọi kích thước màn hình: [cập nhật bố cục](docs/CUSTOMER_APP_LAYOUT_20261204.md).

Mầm Mơ đã trở lại ở cả 5 role, gom nhắc việc/cảnh báo và hỏi đáp theo hồ sơ: [thay đổi, nguồn dữ liệu và kiểm thử](docs/MAMMO_ASSISTANT_20261204.md).

Đã triển khai frontend tại [farmchain-pi.vercel.app](https://farmchain-pi.vercel.app), backend và MySQL vẫn chạy trên máy local. Sau khi bật máy, chạy `.\scripts\connect-vercel.ps1` tại root để kết nối và cập nhật deployment. Xem [hướng dẫn kết nối, dừng và kiểm tra](docs/DEPLOYMENT.md).

Điều hướng hiện tại: Farmer 4 tab, Cơ sở thu mua & đóng gói 5 tab (gộp Packer/QA), Admin 5 tab, Customer 3 tab. [Báo cáo tinh gọn trước tích hợp](docs/SIMPLIFICATION_20261204.md).

Cập nhật QA Dashboard ngày 03/12/2026: [quản lý yêu cầu, phân công, mẫu/nháp/kết quả, truy vết, chứng nhận và cách ly/thu hồi](docs/QA_WORKFLOW_20261203.md).

Cập nhật Packer Dashboard ngày 03/12/2026: [audit, tiếp nhận, kho theo lô, đóng gói nhiều nguồn, QA, QR và xuất kho](docs/PACKER_WORKFLOW_20261203.md).

Cập nhật Farmer Dashboard ngày 03/12/2026: [mùa vụ, nhật ký, lịch canh tác, thu hoạch và bàn giao](docs/FARMER_WORKFLOW_20261203.md).

Cập nhật bản đồ ngày 03/12/2026: [worker, polygon, chọn tỉnh và nhập cây thủ công](docs/GIS_FIX_20261203.md).

FarmChain dùng frontend Next.js và backend FastAPI hỗ trợ PostgreSQL/Supabase, MySQL đang dùng và SQLite local; có nghiệp vụ xuyên vai trò, phả hệ lô, QA, truy xuất QR, thu hồi, GIS, outbox Blockchain thật và AI tùy chọn. Farmer quản lý vùng trồng, mùa vụ, lịch/nhật ký, thu hoạch và bàn giao. Cơ sở tiếp nhận, kiểm định đầu vào, phân loại/tách/gộp/đóng gói N:M, kiểm định thành phẩm, phát hành QR và xuất hàng có điều kiện.

Database MySQL local đã được sao lưu và migration bổ sung; lần tích hợp cơ sở giữ nguyên 407 bản ghi được đối chiếu. Schema hiện tại có 98 bảng và 211 foreign key. Không thay file `.env` đang dùng. Phiên đăng nhập từ trước đợt nâng cấp session digest cần đăng nhập lại.

## Chạy trên máy hiện tại

```powershell
cd backend
$env:PYTHONUTF8='1'
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m app.cli migrate
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

Mở terminal khác tại root, chạy `pnpm dev`. Frontend: http://localhost:3000; API docs: http://localhost:8000/api/docs.

Database mới: xem `.env.example` và `docs/DEPLOYMENT.md`. Không ghi đè `.env` hiện tại nếu muốn tiếp tục dữ liệu MySQL.

## Kiểm thử

```powershell
pnpm check
pnpm build
cd backend/blockchain
pnpm install --ignore-scripts
pnpm run compile
cd ..
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
cd blockchain
pnpm run test:postgres
```

EVM test chạy contract bytecode và transaction ký thật trên Ganache local. PostgreSQL/RLS test chạy bằng PGlite WASM, chưa thay thế kiểm thử project Supabase thật.

## Tài liệu bàn giao

- [Báo cáo hoàn thành và giới hạn](docs/UPGRADE_REPORT.md)
- [Chạy local, Supabase, Vercel, credentials, backup/restore](docs/DEPLOYMENT.md)
- [Kết quả kiểm thử thực tế](docs/TEST_RESULTS.md)
- [API endpoints](docs/API.md), [OpenAPI](docs/openapi.json)
- [ERD](docs/ERD.md), [Relationship schema](docs/RELATIONSHIPS.md)
- [FR/NFR matrix](docs/FR_TRACEABILITY.md), [AI architecture](docs/AI_ARCHITECTURE.md)

Frontend đã deploy và đọc được MySQL local qua kết nối HTTPS có khóa. Next.js đã cập nhật bản vá 16.4.5. Chưa có transaction Sepolia, cuộc gọi Gemini thật hoặc Storage bên ngoài được xác nhận. Kết quả triển khai và giới hạn kiểm thử được cập nhật trong [tài liệu triển khai](docs/DEPLOYMENT.md).
