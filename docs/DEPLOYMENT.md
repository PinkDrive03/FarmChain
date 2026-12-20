# Chạy local và triển khai miễn phí

## Khôi phục đăng nhập sau reboot — 11/12/2026

Chẩn đoán thực tế: MySQL vẫn tự khởi động, nhưng API, gateway, tunnel và watchdog đều dừng sau khi Windows khởi động lại. Frontend Vercel còn mở được nhưng `/backend/api/health` trả 503, nên không tải được tài khoản hoặc đăng nhập. Retry trong trình duyệt không thể bật lại các process trên máy chủ.

Cài cơ chế khởi động tự động cho tài khoản Windows hiện tại (không cần quyền admin):

```powershell
.\scripts\install-vercel-autostart.ps1 -Action enable
.\scripts\install-vercel-autostart.ps1 -Action status
# Gỡ cơ chế tự khởi động:
.\scripts\install-vercel-autostart.ps1 -Action disable
```

Task `FarmChain Vercel Connection` chạy ẩn bằng Python khi đăng nhập Windows; kiểm tra mỗi 5 phút để khởi động lại watchdog nếu process đã chết. Task cho phép chạy trên pin, không có giới hạn chạy 72 giờ và không tạo nhiều instance. Watchdog kiểm tra/khôi phục ngay lần đầu, sau đó kiểm tra kết nối mỗi 30 giây. Khóa hệ điều hành ngăn hai bộ theo dõi hoặc hai lần khôi phục chạy đồng thời. Tác vụ chỉ nối lại bản frontend đã công bố, không triển khai các chỉnh sửa source local khác.

`connect-vercel.ps1 -Action stop` ghi trạng thái dừng chủ động để task không tự bật lại backend; `start` hoặc `recover` cho phép hoạt động lại. Muốn tắt cả task Windows, dùng `install-vercel-autostart.ps1 -Action disable`. Nhật ký Python không có console được nối tiếp vào `%LOCALAPPDATA%\FarmChain\vercel-link\watch.log`.

Máy vẫn phải bật, có mạng và đăng nhập Windows. Khi máy sleep/tắt máy thì backend local không phục vụ được; muốn đăng nhập 24/7 kể cả khi máy này tắt cần chuyển backend và database lên máy chủ luôn hoạt động. Quick Tunnel vẫn đổi hostname khi tạo mới, nên khôi phục có thể phải chờ Vercel redeploy; cơ chế này không thể bảo đảm không có gián đoạn.

Kiểm tra ngày 11/12/2026: 16 kiểm thử helper và 8 kiểm thử API/gateway đạt; 6 nhóm kiểm tra trình duyệt trên `farmchain-pi.vercel.app` đạt (đăng nhập đủ FARMER/PACKER/QA/ADMIN/CUSTOMER, cookie Secure/HttpOnly/SameSite, giữ phiên sau reload, logout thu hồi phiên, phục hồi danh sách tài khoản sau HTTP 503). Đã dừng/chạy lại riêng task giám sát, xác nhận Python chạy ẩn và API giữ nguyên process; đã kiểm tra trigger đăng nhập, lặp 5 phút, chạy trên pin và không giới hạn thời gian. Chưa reboot Windows thật trong phiên kiểm tra. Ảnh/kết quả: `%LOCALAPPDATA%\FarmChain\vercel-link\checks\login-reboot`, cấu hình task và trạng thái ở `checks\login-autostart.json`. Backend/database vẫn ở local, không migration/seed hoặc thay đổi dữ liệu nghiệp vụ; kiểm tra đăng nhập chỉ tạo/thu hồi session và audit tương ứng.

## Cấu hình ban đầu — 05/12/2026

Frontend: [farmchain-pi.vercel.app](https://farmchain-pi.vercel.app). Project Vercel: `ngchieu/farmchain`.

```text
Trình duyệt → Vercel Next.js → HTTPS tunnel có khóa → gateway local :8010
                                                       → FastAPI local :8011 → MySQL hiện tại
```

Backend, database, file upload và các khóa AI/Blockchain vẫn ở máy này. Không mở cổng MySQL ra Internet, không chuyển database sang Supabase, không chạy Python API trên Vercel. Server dev `:8000` / `:3000` vẫn độc lập.

Sau khi bật máy, mở PowerShell tại root dự án và chạy:

```powershell
.\scripts\connect-vercel.ps1
```

Lệnh mặc định `deploy` khởi động các process local ẩn, lấy địa chỉ HTTPS mới nếu cần, đồng bộ hai biến server-only lên Vercel và deploy source frontend local. API đọc `.env` hiện tại, nhưng phiên phục vụ hosting bật chọn vai trò demo theo yêu cầu trình diễn, tắt auto-migration, dùng cookie Secure và giới hạn upload 4 MiB. Không cần chạy migration hoặc seed lại.

```powershell
.\scripts\connect-vercel.ps1 -Action status
.\scripts\connect-vercel.ps1 -Action start
.\scripts\connect-vercel.ps1 -Action recover
.\scripts\connect-vercel.ps1 -Action stop
```

`start` khởi động kết nối và bộ theo dõi ẩn. Sau ba lần kiểm tra thất bại liên tiếp (mỗi lần cách nhau 30 giây), bộ theo dõi khôi phục API/gateway/tunnel. Nếu hostname tunnel thay đổi, nó cập nhật biến kết nối và redeploy **bản frontend đang công bố**, không upload các chỉnh sửa source local chưa triển khai. Khi dịch vụ ngoài chưa sẵn sàng, thời gian thử lại tăng dần, tối đa 5 phút. `recover` chạy khôi phục ngay; `deploy` vẫn dùng source local khi chủ động triển khai thay đổi.

`status` báo trạng thái kết nối thực tế, tiến trình theo dõi và lần kiểm tra/khôi phục gần nhất. `stop` dừng bộ theo dõi trước rồi mới dừng các process thuộc kết nối Vercel, không dừng MySQL hoặc server dev khác. Các thao tác dùng khóa hệ điều hành để tránh hai lệnh sửa kết nối cùng lúc; runtime state được ghi nguyên tử. Từ 11/12/2026 có tác vụ tự khởi động Windows như hướng dẫn ở đầu tài liệu; nếu chưa cài task thì sau khi bật lại máy cần chạy `recover` hoặc `start`.

Kiểm tra khôi phục 05/12/2026: 11 kiểm thử helper và 4 kiểm thử gateway đạt; 7 nhóm smoke test trên hosting đạt, gồm đăng nhập các vai trò, phân quyền và Customer. Đã chủ động ngắt riêng process tunnel và xác nhận bộ theo dõi tự tạo tunnel mới, redeploy bản đã công bố, khôi phục API qua Vercel; giữ nguyên process API và MySQL. Kết quả ở `%LOCALAPPDATA%\FarmChain\vercel-link\checks\watchdog-recovery.json`. Không thay đổi schema hoặc dữ liệu nghiệp vụ; kiểm tra đăng nhập chỉ tạo session/audit tương ứng.

Khóa tunnel, PID và log nằm ngoài repository: `%LOCALAPPDATA%\FarmChain\vercel-link`. Không gửi `runtime.json` cho người khác hoặc commit file đó. Trên Vercel Production chỉ đặt `FARMCHAIN_BACKEND_URL` và Secret `FARMCHAIN_PROXY_SECRET`; không đưa `.env`, database password, API key, private key hoặc thư mục uploads lên Vercel.

Máy, MySQL và tunnel phải chạy và có mạng để dùng nghiệp vụ. Tắt máy/sleep/tắt tunnel làm API không khả dụng; frontend tĩnh vẫn mở được. [Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) dùng hostname tạm, đổi khi tạo tunnel mới, không bảo đảm uptime và không hỗ trợ SSE. Giao diện hiện dùng polling. Cấu hình này phục vụ demo; hostname backend ổn định lâu dài cần Named Tunnel và domain do chủ tài khoản quản lý.

Vercel Functions giới hạn request/response 4.5 MB; API hosting giới hạn file 4 MiB để chừa multipart overhead. Chưa triển khai tải file lớn trực tiếp. Xem [giới hạn Functions](https://vercel.com/docs/functions/limitations).

QR mới dùng địa chỉ frontend công khai. QR cũ lưu URL localhost được render lại khi tải/xem trên hosting; không sửa bản ghi QR hoặc bằng chứng Blockchain. Tem localhost đã in trước đó cần tải và in lại. Database thực tế hiện chưa có QR đã phát hành; không seed dữ liệu demo để lấp chỗ trống.

Vercel CLI đã liên kết GitHub repository. Bản đang chạy được deploy từ working directory local; các thay đổi chưa commit/push không tự xuất hiện trên GitHub. Trước khi sử dụng auto-deploy từ Git, cần đưa cấu hình frontend-only hiện tại vào repository, tránh quay lại cấu hình Python serverless cũ.

Kiểm thử: production build thành công; 54 backend tests đạt trên database tạm; 6 nhóm kiểm tra hosted đạt, gồm đăng nhập đủ 4 role, dữ liệu MySQL, cookie Secure/HttpOnly, RBAC, CSRF, Customer mobile/PWA, mã QR sai và offline. Ảnh và kết quả ở `%LOCALAPPDATA%\FarmChain\vercel-link\checks`. Chưa kiểm thử QR hợp lệ bằng điện thoại vật lý vì database chưa có QR công khai. Không có migration/schema/data nghiệp vụ nào được thay đổi khi triển khai; smoke test chỉ tạo phiên đăng nhập và audit tương ứng.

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

## Supabase PostgreSQL — phương án khác, không dùng cho triển khai hiện tại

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

## Vercel frontend-only

`vercel.json` dùng Next.js, `pnpm install --frozen-lockfile` và `pnpm build`. `.vercelignore` loại backend, credentials, database, cache và tài liệu khỏi deployment. Stub Python serverless `api/index.py` đã bỏ. Hai route `/backend/api/*` và `/api/consumer/*` chuyển tiếp cùng origin, giữ session cookie/CSRF và thêm khóa tunnel ở server. Khóa không xuất hiện trong browser bundle. Next.js đã cập nhật bản vá 16.4.5.

Các bước triển khai/kết nối cụ thể nằm ở phần đầu tài liệu. Không copy cấu hình database production cũ lên Vercel.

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

Cập nhật đăng nhập demo 04/12/2026: helper local bật FARMCHAIN_DEMO_MODE và FARMCHAIN_PUBLIC_DEMO_LOGIN cho trang trình diễn trên Vercel; chọn vai trò điền sẵn tài khoản. Chỉ preset demo hiện hữu còn đúng mật khẩu demo mới được hiển thị. Production seed vẫn bị chặn. Xem APP_REFRESH_20261204.md.
