# Tốc độ đăng nhập — 04/12/2026

## Nguyên nhân và thay đổi

API `/api/demo/accounts` trước đây chạy PBKDF2 cho cả 5 tài khoản demo mỗi lần tải danh sách. Đo riêng trên máy local mất 4,0–4,7 giây; qua Vercel khoảng 4,9–5,0 giây. Dashboard còn chờ danh sách này dù đã có phiên đăng nhập.

- Chỉ memoize kết quả so khớp mật khẩu demo theo **password hash hiện tại**, tối đa 128 mục trong bộ nhớ backend. Warm các hash demo lúc API khởi động, trước khi nhận request.
- Vẫn đọc trạng thái tài khoản, khóa, hết hạn, role và tổ chức từ database mỗi lần tải danh sách. Đổi mật khẩu tạo hash mới nên phải kiểm tra lại, không dùng kết quả cũ.
- Login thực tế luôn chạy xác minh mật khẩu độc lập, không dùng cache và không giảm số vòng PBKDF2.
- Tách request danh sách demo khỏi bootstrap dashboard; chỉ tải ở trang đăng nhập. Email login và phiên đã đăng nhập không chờ danh sách demo.
- Giữ đủ 5 preset; giữ cơ chế thử lại khi mất kết nối. Xử lý cả 403 và 404 khi backend chủ động tắt demo.

Không thay đổi schema/database, role, mật khẩu tài khoản, cookie hoặc kiến trúc frontend Vercel → backend/MySQL local. Không lưu credential demo vào browser cache để giải quyết độ trễ.

## Đo sau khi sửa backend

| Điểm đo | 3 mẫu liên tiếp |
|---|---|
| API local | 50 ms, 16 ms, 16 ms |
| Qua Vercel | 925 ms, 894 ms, 617 ms |

Sau khi triển khai frontend và khởi động lại API: 1.818 ms, 2.052 ms, 674 ms qua Vercel; cả 3 lần trả đủ 5 role. Network/tunnel có dao động, dù phần xử lý local không còn kiểm tra lặp 5 hash.

Đây là thời gian HTTP của API danh sách demo, không phải cam kết thời gian tải toàn trang. Độ trễ internet/tunnel vẫn có thể thay đổi; lúc khởi động API thực hiện warm-up trước khi sẵn sàng.

## Kiểm thử

- `backend/tests/test_demo_login.py` + `test_rbac.py`: **9 tests đạt** trên SQLite tạm. Kiểm tra reuse hash, mật khẩu sai vẫn bị từ chối, login luôn xác minh, tài khoản vô hiệu hóa và mật khẩu demo bị đổi không được công bố.
- `scripts/test-login-latency-ui.py`: đạt cả local và production Vercel; email vẫn dùng được khi giữ request demo ở trạng thái chờ; authenticated dashboard không gọi demo API; chuyển hướng khỏi trang login không bị request demo treo chặn lại. Không có JavaScript error.
- `scripts/test-login-recovery-ui.py`: 5 preset hiện khi mất kết nối, retry/online phục hồi, điền đủ thông tin và tôn trọng backend tắt demo (403/404).
- TypeScript và i18n: đạt.

Frontend đã triển khai production tại https://farmchain-pi.vercel.app, deployment `dpl_9kvdAyvwuBsjmTH4vtg9pM3xWSRq` (READY). Backend local đã khởi động lại với bản sửa và MySQL kết nối bình thường.

Các fixture thay đổi tài khoản chỉ chạy trong SQLite test; đo trên MySQL chỉ đọc. Browser test đăng nhập tạo session/audit theo cơ chế hiện có.
