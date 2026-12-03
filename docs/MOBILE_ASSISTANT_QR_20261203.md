# Mobile, trợ lý nổi và QR — 03/12/2026

## Giao diện

- Nông hộ và khách hàng dùng bố cục app rộng tối đa 480px, thanh điều hướng dưới và vùng chạm phù hợp điện thoại. Packer, QA và Admin dùng bố cục web.
- Nông hộ có lối tắt ghi canh tác, vùng trồng, bàn giao; bảng dữ liệu chuyển thành danh sách có nhãn. Menu phụ mở bằng “Thêm”.
- Khách hàng có màn hình quét QR làm thao tác chính, nhập mã thu gọn, lịch sử và phản hồi. Bỏ hướng dẫn cài đặt thường trực, khối hướng dẫn lặp lại và footer lớn trong dashboard.
- Dùng mascot Mầm Mơ hiện có. Nút nổi góc phải dưới mở cảnh báo hoặc hỏi đáp; lời nhắc có thể đóng, số cảnh báo vẫn hiển thị. Cảnh báo được làm mới khi quay lại trang và mỗi 60 giây khi trang đang hiện.
- Ẩn “Cảnh báo AI” và “AI Monitoring” khỏi sidebar. Các đường dẫn cũ còn hoạt động để mở chi tiết, xác minh và xử lý cảnh báo.
- Trợ lý chỉ lấy dữ liệu qua API theo quyền của người đăng nhập. Hỏi đáp khách hàng dùng hồ sơ công khai; dịch vụ hỏi đáp nội bộ cần mô hình AI được cấu hình, có thông báo khi chưa khả dụng.

## Những điểm QR đã xác nhận và sửa

1. Backend xuất tem `qr.svg`, trong khi trình chọn ảnh cũ chỉ nhận JPEG/PNG/WebP. Scanner mới nhận cả SVG, nền trong suốt được vẽ lên nền trắng trước khi giải mã.
2. Scanner có chọn camera sau khi được cấp quyền, ưu tiên camera sau trên điện thoại và vẫn dùng được camera laptop. Xử lý riêng quyền bị từ chối, camera bận/không tồn tại, ảnh không đọc được. Dừng track khi quét thành công, chuyển màn hình hoặc ẩn trang.
3. Lời gọi API nội bộ cũ mặc định đi tới `localhost:8000` từ trình duyệt. Trên điện thoại, localhost trỏ về chính điện thoại. Client mới gọi `/backend/api/...` trên cùng origin; Next.js chuyển tiếp đến `FARMCHAIN_BACKEND_URL`, với `NEXT_PUBLIC_API_URL` là cấu hình dự phòng. Tiền tố `/backend` tránh xung đột với route Python `/api/*` trong cấu hình Vercel hiện có.

Đây là trình quét dùng camera của thiết bị đang mở web, không phải tính năng ghép camera điện thoại với laptop. Camera trên điện thoại cần HTTPS; localhost được dùng trực tiếp trên laptop. `FARMCHAIN_PUBLIC_BASE_URL` phải là địa chỉ HTTPS thật khi phát tem dùng bên ngoài; QR demo có địa chỉ localhost chỉ phù hợp môi trường local. Bộ quét trong app đọc mã và mở hồ sơ trên origin hiện tại.

## Kiểm tra đã chạy

- `pnpm check`: đạt.
- `pnpm build` với `FARMCHAIN_DIST_DIR=.next-build-check`: đạt. Framework Next.js hiện tại vẫn phát cảnh báo bảo mật dependency; cần cập nhật bản vá trước triển khai production.
- `node scripts/test-consumer.mjs`: 11 kiểm tra parser và service worker đạt.
- `node scripts/test-i18n.mjs`: 1.763 kiểm tra, 63 file TSX đạt.
- `python scripts/test-mobile-ui.py`: 13 nhóm kiểm tra trên Chromium đạt; gồm 4 kích thước màn hình, 4 vai trò nội bộ, trợ lý công khai, SVG/PNG thật từ API, video camera giả lập, chọn camera, từ chối quyền và giải phóng track. Kết quả/ảnh nằm trong `.qa-artifacts/` được gitignore.

Kiểm thử dùng SQLite demo riêng `backend/ui-preview.db`. Camera vật lý, Safari/iPhone, Android và triển khai HTTPS thật chưa được kiểm thử. Không có mô hình AI bên ngoài được gọi trong bộ kiểm tra này.

## Thử trên laptop

Mở `/trace?tab=scan` tại website local, chọn **Mở camera**, cho phép quyền, đưa QR trên một màn hình khác hoặc bản in vào camera trước. Có thể dùng `.qa-artifacts/product-qr.png` hoặc chọn tệp `.qa-artifacts/product-qr.svg` để kiểm tra nhập ảnh. QR mẫu mở hồ sơ `XOAI-001` trong database demo.

Để chạy lại kiểm thử trình duyệt: cài Python Playwright và Chromium theo phần đầu `scripts/test-mobile-ui.py`, chạy backend với database demo riêng và frontend, sau đó chạy script. Các tài khoản mẫu dùng mật khẩu demo của seed; không chạy bộ này với dữ liệu production.
