# Chạy local và triển khai miễn phí

## Local với dữ liệu MySQL hiện tại

Không thay `.env` đang sử dụng nếu muốn giữ database hiện tại. Cài requirements và chạy migration từ thư mục `backend`:

```powershell
$env:PYTHONUTF8='1'
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m app.cli migrate
.\.venv\Scripts\python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Tại root: `pnpm dev`. API docs: `http://localhost:8000/api/docs`. Frontend: `http://localhost:3000`.

## Local sạch không cần dịch vụ bên ngoài

Copy `.env.example` thành `.env` nếu chưa có file này. Chạy các lệnh backend trong thư mục `backend` để URL SQLite tương đối giữ cùng một đường dẫn. SQLite chỉ dành cho local. Nếu muốn dữ liệu demo, đặt `FARMCHAIN_ENV=demo`, `FARMCHAIN_DEMO_MODE=true`, rồi chạy `python -m app.cli setup`. Lệnh này không tự xóa dữ liệu hoặc seed lại khi khởi động.

Tài khoản demo, chỉ được public trong môi trường demo không phải production:

| Role | Email | Mật khẩu demo |
| --- | --- | --- |
| Farmer | nongho@farmchain.demo | Demo@123 |
| Packer | donggoi@farmchain.demo | Demo@123 |
| QA | qa@farmchain.demo | Demo@123 |
| Admin | admin@farmchain.demo | Demo@123 |
| Customer | customer@farmchain.demo | Demo@123 |

## Supabase PostgreSQL

1. Tạo project Free trong tài khoản của bạn. Không bật add-on trả phí. Lấy URL pooler và project URL trong dashboard.
2. Đặt `FARMCHAIN_MIGRATION_DATABASE_URL` bằng URL owner PostgreSQL dùng trực tiếp hoặc session pooler. Driver phải là `postgresql+psycopg://...`; thêm `sslmode=require`.
3. Chạy `python -m app.cli migrate`. Migration tạo schema, FK/index, trigger và RLS. Các file SQL trong `backend/migrations` là snapshot cho database mới, không thay thế incremental migration trên database đã có dữ liệu.
4. Trong SQL Editor, đặt mật khẩu mạnh riêng và cho phép login cho role được migration tạo:

```sql
ALTER ROLE farmchain_api LOGIN PASSWORD 'REPLACE_WITH_A_NEW_RANDOM_PASSWORD';
```

5. Runtime dùng `FARMCHAIN_DATABASE_URL=postgresql+psycopg://farmchain_api.PROJECT_REF:URL_ENCODED_PASSWORD@POOLER_HOST:6543/postgres?sslmode=require`. Không dùng owner, `postgres` hoặc role `BYPASSRLS` cho API online. Prepared statements được tắt và dùng `NullPool` cho transaction pooler.
6. Với database sạch, đặt `FARMCHAIN_ADMIN_EMAIL`, `FARMCHAIN_ADMIN_PASSWORD` ở shell local và chạy `python -m app.cli bootstrap` bằng owner migration connection. Bootstrap từ chối database đã có tài khoản. Tạo tổ chức/tài khoản, cây trồng, sản phẩm GTIN, checklist qua API Admin. Không cần dữ liệu demo để phát hành QR.
7. Nếu cần chuyển dữ liệu MySQL sang PostgreSQL, backup MySQL rồi restore vào PostgreSQL mới và trống. Không xóa MySQL. Sau restore kiểm tra tất cả role, đơn vị đo, QR URL và phạm vi tổ chức. Migration có backfill scope cho dữ liệu cũ.

Không expose trực tiếp bảng bằng Supabase Data API. Auth hiện tại được giữ lại dưới dạng session server và RLS xác định user từ session digest. Frontend không nhận database password hoặc service role key.

## File Storage

Tạo bucket private `farmchain-private`, giới hạn MIME JPEG/PNG/WebP/PDF, giới hạn file 4 MB cho gói Vercel này. Đặt `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `FARMCHAIN_STORAGE_BUCKET` chỉ ở backend. Không tạo policy public bucket. API kiểm tra quyền trước khi tạo URL ký 60 giây. Adapter Storage chưa được kiểm thử với tài khoản thật.

## Vercel Hobby, giữ frontend

Import repository như dự án Next.js. `api/index.py`, root `requirements.txt`, `vercel.json` cung cấp FastAPI dưới `/api`; không sửa component hoặc Next config. Chưa chạy deploy trong phiên này nên rewrite/đóng gói dependency phải được xác minh trong preview.

Đặt biến môi trường:

```dotenv
FARMCHAIN_ENV=production
FARMCHAIN_DEMO_MODE=false
FARMCHAIN_AUTO_MIGRATE=false
FARMCHAIN_DATABASE_URL=YOUR_RESTRICTED_SUPABASE_POOLER_URL
FARMCHAIN_FRONTEND_ORIGIN=https://YOUR_DEPLOYMENT.vercel.app
FARMCHAIN_PUBLIC_BASE_URL=https://YOUR_DEPLOYMENT.vercel.app
NEXT_PUBLIC_API_URL=https://YOUR_DEPLOYMENT.vercel.app
FARMCHAIN_MAX_UPLOAD_MB=4
```

`NEXT_PUBLIC_API_URL` phải là URL đầy đủ cùng origin: client và SSR hiện tại dùng chung giá trị này. Thêm Storage và AI/RPC nếu có. Không đưa `FARMCHAIN_MIGRATION_DATABASE_URL`, admin bootstrap password hoặc Blockchain private key vào frontend/biến `NEXT_PUBLIC_*`. Chỉ worker local cần private key. Build lại sau khi đổi `NEXT_PUBLIC_API_URL`.

Sau deploy cần chạy lại: `/api/health`, đăng nhập đủ role, hai thiết bị, QR từ điện thoại, public recall, upload, logout, rate limit và SSE. Chưa có URL deploy được xác nhận. Cảnh báo bảo mật Next.js hiện tại cần được xử lý trong đợt cập nhật dependency được cho phép.

## Blockchain local và Sepolia

```powershell
cd backend/blockchain
pnpm install --ignore-scripts
pnpm run compile
pnpm run local
```

Local chain là EVM chain ID 31337. Ví deterministic chỉ dùng local. Với Sepolia, cấu hình RPC, ví testnet có test ETH từ faucet, chain ID 11155111. Không dùng ví mainnet hoặc mua ETH. Từ `backend`, chạy `python -m app.cli deploy-contract`, lấy contractAddress thật và đặt `FARMCHAIN_CONTRACT_ADDRESS` cho API và worker. Không chạy deploy nhiều lần không cần thiết.

Worker: `python -m app.cli worker --limit 20`, chạy lặp trên máy local tin cậy. Dùng migration/worker database connection có quyền outbox; không đưa key vào Vercel nếu chỉ chạy worker local. Có thể lập lịch ngoài ứng dụng bằng công cụ hệ điều hành sau khi cấu hình; dự án không tự tạo automation hoặc dịch vụ tính phí. Sự kiện tồn tại trong database kể cả khi worker tắt. Sau 8 lần thử cần Admin yêu cầu retry. Pending transaction đã ký được phát lại cùng bytes và nonce, tránh tạo transaction giả.

## AI

Chỉ đặt key từ project Gemini Free không bật billing. Điền `GEMINI_API_KEY` và `FARMCHAIN_GEMINI_MODEL` bằng model ID Free còn khả dụng trong AI Studio. Không mặc định khẳng định model nào còn miễn phí. Tùy chọn local: đặt `FARMCHAIN_LOCAL_AI_URL=http://127.0.0.1:11434` và model Ollama đã tải. Vercel không truy cập được localhost trên máy cá nhân; local model chỉ hoạt động khi backend cùng mạng/host truy cập được endpoint.

## Backup/restore

```powershell
python -m app.cli backup --file C:\Backups\farmchain-20261202.json
# Trỏ migration URL sang database mới đã migrate, chưa chứa dữ liệu:
python -m app.cli restore --file C:\Backups\farmchain-20261202.json
```

Backup dùng snapshot transaction, không ghi đè file đã tồn tại. Restore chạy trong transaction và từ chối destination có dữ liệu. Backup chứa tài khoản/session và cần lưu riêng tư. Backup file không bao gồm binary trong Supabase Storage hoặc thư mục upload local: cần sao lưu kho file riêng và giữ checksum.

## Nguồn kỹ thuật đã đối chiếu

- [Supabase connection/pooler](https://supabase.com/docs/guides/database/connecting-to-postgres), [SQLAlchemy](https://supabase.com/kb/troubleshooting/using-sqlalchemy-with-supabase-FUqebT), [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security), [Storage access](https://supabase.com/docs/guides/storage/security/access-control).
- [Python và Next.js cùng ứng dụng Vercel](https://vercel.com/kb/guide/how-to-use-python-and-javascript-in-the-same-application), [FastAPI trên Vercel](https://vercel.com/docs/frameworks/backend/fastapi).
- [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing), [text generation](https://ai.google.dev/gemini-api/docs/text-generation).

Quota và điều kiện gói Free có thể thay đổi. Code không tự nâng cấp plan hoặc kích hoạt billing; hết quota phải xử lý như dịch vụ tạm không khả dụng.
