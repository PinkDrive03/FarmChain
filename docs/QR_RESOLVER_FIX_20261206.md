# Sửa cấu hình URL phát hành QR — 06/12/2026

Lỗi ở `TP-20261206-58D66EDC`: vùng trồng nguồn gốc vẫn tồn tại nhưng bảng `gs1_config` và danh mục sản phẩm GS1 đều trống. Hàm phát hành QR yêu cầu cấu hình này, vốn chỉ được tạo kèm danh mục GTIN, nên transaction ban hành kết quả bị rollback. Bản nháp và kết quả người dùng đã nhập vẫn còn.

Thay đổi backend:

- Khởi tạo cấu hình URL theo `FARMCHAIN_PUBLIC_BASE_URL` khi database chưa có cấu hình; không tạo sản phẩm GS1 hoặc GTIN giả. Nếu cấu hình đã bị ngừng sử dụng thì vẫn chặn, không tự kích hoạt lại.
- Kiểm tra URL công khai hợp lệ, HTTPS trên production; tách thông báo lỗi URL khỏi lỗi thiếu vùng trồng.
- Tạo cấu hình có audit log, chống trùng bằng ID xác định từ resolver, trong transaction nghiệp vụ. Rollback không để sót cấu hình; giữ kiểm tra QA, thu hồi, hạn dùng và quyền hiện tại.

Vận hành: chạy `scripts/configure-qr-resolver.py --public-base-url https://farmchain-pi.vercel.app --apply`, có backup đầy đủ trước thay đổi tại `%LOCALAPPDATA%/FarmChain/qr-resolver-fix`, actor quản trị và audit log. Chỉ thêm một cấu hình `https://farmchain-pi.vercel.app/trace`; không đổi schema, quyết định kiểm định hoặc tạo QR cho lô thật. Backend local phục vụ Vercel đã restart và health check MySQL đạt.

Kiểm thử: 19 bài QA/cơ sở/QR/configuration đạt, cộng một bài end-to-end trên database riêng hoàn toàn không có danh mục/cấu hình GS1: lưu nháp không phát hành; ban hành kết quả đạt mới tạo đúng một QR, mở passport và SVG được. Kiểm tra hosting chỉ đọc xác nhận lô thật còn `QA_REVIEWING`, hồ sơ `DRAFT` v6, chưa có QR. Không tự ban hành quyết định thay người kiểm định.

Chạy lại bộ QR gate trên MySQL riêng bằng `backend/scripts/verify_mysql_trace.py --finished-qr`: 2 bài đạt (luồng chính dùng MySQL, tình huống danh mục trống dùng SQLite riêng). Database vận hành không có thay đổi quyết định hoặc khối lượng trong kiểm thử.
