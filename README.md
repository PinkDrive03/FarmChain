Cập nhật toàn bộ giao diện, bộ icon và ảnh ImageGen: [phạm vi, tài nguyên và kiểm thử](docs/FULL_UI_20261203.md).

Cập nhật giao diện app, trợ lý nổi và sửa quét QR: [thay đổi và kiểm thử 03/12/2026](docs/MOBILE_ASSISTANT_QR_20261203.md).

Customer Web/PWA: [trải nghiệm, QR, bảo vệ dữ liệu và triển khai](docs/CUSTOMER_PWA_20261203.md). Mở `/trace`.

Admin Control Tower: [phạm vi, migration và xác minh](docs/ADMIN_CONTROL_TOWER_20261203.md).

# FarmChain

Cập nhật QA Dashboard ngày 03/12/2026: [quản lý yêu cầu, phân công, mẫu/nháp/kết quả, truy vết, chứng nhận và cách ly/thu hồi](docs/QA_WORKFLOW_20261203.md).

Cập nhật Packer Dashboard ngày 03/12/2026: [audit, tiếp nhận, kho theo lô, đóng gói nhiều nguồn, QA, QR và xuất kho](docs/PACKER_WORKFLOW_20261203.md).

Cập nhật Farmer Dashboard ngày 03/12/2026: [mùa vụ, nhật ký, lịch canh tác, thu hoạch và bàn giao](docs/FARMER_WORKFLOW_20261203.md).

Cập nhật bản đồ ngày 03/12/2026: [worker, polygon, chọn tỉnh và nhập cây thủ công](docs/GIS_FIX_20261203.md).

FarmChain dùng frontend Next.js và backend FastAPI hỗ trợ PostgreSQL/Supabase, MySQL đang dùng và SQLite local; có nghiệp vụ xuyên vai trò, phả hệ lô, tồn kho, QA, truy xuất QR, thu hồi, GIS, outbox Blockchain thật và AI tùy chọn. Farmer Dashboard có luồng riêng từ vùng trồng đến mùa vụ, lịch và nhật ký canh tác, thu hoạch nhiều đợt, bàn giao từng phần. Packer có 9 trang nghiệp vụ, tiếp nhận một phần/trả lại, kho theo lô, phân loại, tách/gộp và đóng gói N:M, QA riêng, phát hành QR và xuất kho có điều kiện.

Database MySQL local đã được migration bổ sung; lần QA đối chiếu giữ nguyên 177 bản ghi trước thay đổi, 0 trường cũ khác biệt. Schema hiện tại có 91 bảng, 192 foreign key và 106 API operations. Không thay file `.env` đang dùng. Phiên đăng nhập từ trước đợt nâng cấp session digest cần đăng nhập lại.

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

Chưa deploy online vì chưa có credentials dịch vụ. Chưa có transaction Sepolia, cuộc gọi Gemini thật hoặc Storage thật được xác nhận. Farmer có các màn hình nghiệp vụ được mô tả trong báo cáo ngày 03/12; các công cụ quản trị nâng cao vẫn chủ yếu qua API; PWA/redesign/Switch View không nằm trong thay đổi này. Bản Next.js hiện tại có cảnh báo bảo mật đã ghi nhận ở lần nâng cấp trước, chưa nâng dependency frontend.
