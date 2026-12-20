# Khôi phục chọn vai trò demo

Lỗi thực tế: hai API local 8000/8011 trả đủ năm tài khoản, nhưng frontend hosted trả 503. Cloudflared vẫn còn process nên status cũ báo đang chạy, trong khi log liên tục báo `Unauthorized: Tunnel not found`. Địa chỉ Quick Tunnel cũ không còn dùng được.

Helper kết nối kiểm tra health qua tunnel có khóa, không chỉ PID. Khi tunnel cũ mất hiệu lực qua hai lần kiểm tra, helper dừng đúng process tunnel của FarmChain và tạo lại; API/MySQL vẫn giữ nguyên. Lệnh deploy cập nhật địa chỉ tunnel và build frontend. Status phân biệt process tồn tại và kết nối thực sự hoạt động.

Trang đăng nhập demo hiện sẵn năm lựa chọn trong lúc tải/mất API khi bật `NEXT_PUBLIC_FARMCHAIN_DEMO_LOGIN=true`. Chưa tải được tài khoản thật thì nút chưa cho chọn; không tạo email, mật khẩu hoặc session giả. Khi nhận được danh sách thực tế, lựa chọn điền tài khoản như cũ. Có nút Thử lại, tự thử khi online/focus và mỗi 10 giây trong lúc lỗi. Backend trả 403 tắt demo thì frontend tôn trọng và ẩn lựa chọn. Không cache mật khẩu hoặc nới quyền đăng nhập.

Kiểm tra: TypeScript/i18n; hai test health/recreate tunnel với process còn sống; browser mất API → đủ năm lựa chọn → Thử lại → điền đủ năm tài khoản; tự phục hồi khi online; backend opt-out 403. Browser fixture chỉ mô phỏng lỗi kết nối, lấy tài khoản phục hồi từ API local thật. Không đổi schema, database hay dữ liệu nghiệp vụ.

Backend và database vẫn ở máy local; máy và kết nối tunnel cần hoạt động để đăng nhập/truy xuất dữ liệu. Quick Tunnel có thể cần tạo lại sau khi mất kết nối dài; chạy `scripts/connect-vercel.ps1 deploy` sẽ kiểm tra và thiết lập lại kết nối.

Bản sửa đã lên https://farmchain-pi.vercel.app, deployment `dpl_9qiSjQLfEqcNXn8jz6LUeMxMzzMw` READY. Bảy nhóm hosted smoke checks đạt, gồm đăng nhập qua giao diện đủ Farmer/Packer/QA/Admin/Customer, điền preset đúng, cookie Secure/RBAC, Mầm Mơ và Customer PWA. Hai test phục hồi tunnel đạt; 1975 kiểm tra i18n và TypeScript đạt. Ảnh thật trang chọn đủ năm vai trò: `%LOCALAPPDATA%\FarmChain\vercel-link\checks\demo-role-picker.png`.
