# Luồng thu hoạch đến QR — 05/12/2026

## Thay đổi

- Farmer có nút Thu hoạch tại trang chủ, danh sách/chi tiết mùa vụ và trang Thu hoạch. Form ghi ngày, số lượng kg/tấn và phân loại ban đầu. Chọn thu hoạch hết (mặc định trên UI) hoặc thu hoạch từng phần. Sau lưu mở đúng lô vừa tạo để bàn giao, không phải tìm lại trong danh sách.
- Thu hoạch hết tạo lô và hoàn tất mùa vụ trong cùng transaction; đóng công việc chưa thực hiện, lưu audit và sự kiện registry. Kiểm tra thời gian, số lượng và chống gửi trùng vẫn hoạt động. API cũ không truyền `complete_season` tiếp tục hỗ trợ nhiều đợt, không tự đóng mùa vụ cũ.
- Bản đồ Farmer mặc định ẩn vùng không còn mùa vụ đang trồng/dự kiến. Chọn Tất cả / lịch sử để xem lại và tạo mùa mới. Polygon không bị xóa khỏi database; Customer vẫn truy xuất được nguồn lịch sử theo quyền công khai vị trí. Lô đã thu hoạch hiển thị Chờ bàn giao, không còn gọi là đang canh tác.
- Cơ sở tiếp nhận đọc đúng bàn giao từ MySQL, cập nhật danh sách mỗi 5 giây khi đang xem tổng quan/tiếp nhận và khi quay lại trang. Chưa xác nhận không có tồn kho. Nhận → kiểm định đầu vào → đóng gói → kiểm định thành phẩm → QR/xuất dùng nguyên quan hệ lô, không nhập lại vùng trồng hoặc nhật ký.
- Kiểm tra MySQL phát hiện việc làm tròn phần thập phân của thời điểm tiếp nhận có thể làm lô vừa nhận bị coi là chưa nhập kho. Giờ tiếp nhận được kiểm tra đầy đủ múi giờ/ngày trước, rồi chuẩn hóa về độ chính xác giây trước khi lưu, phù hợp cột đang dùng. Không nới lỏng kiểm tra ngày tương lai.
- Hồ sơ Customer bổ sung cơ sở đóng gói, phân hạng thành phẩm và phân loại ở các lô thu hoạch nguồn; công khai lượng tưới, phân bón/vật tư, đơn vị, phương pháp và diện tích từ nhật ký thật. Chỉ công khai các trường được phép, không đưa toàn bộ JSON riêng tư ra ngoài. Hành trình phân nhóm đúng IRRIGATION/FERTILIZER/HARVEST, tránh đưa thu hoạch vào mục chăm sóc.
- QR vẫn do backend sinh từ mã lô trong database, trỏ đúng URL `/trace/<mã-lô>` trên frontend công khai. SVG có nền trắng và khoảng trống 4 module để dễ quét/in. Có thao tác QR / in tem hộp tại lô đã đủ điều kiện, xem trước, tải SVG, in và kiểm tra hồ sơ. Một mã QR theo lô có thể in lên các hộp cùng lô; không triển khai serial riêng từng hộp.

## Dữ liệu và bảo mật

Database dự án chính vẫn là MySQL `farmchain` trên máy local. Migration `005_batch_qr` chỉ cho phép `qr_code.product_id` để trống khi không dùng danh mục GS1: QR URL theo mã lô vẫn hoạt động, không sinh GTIN giả cho cây trồng mới. FK và các liên kết GS1 cũ được giữ. SQLite cũ được nâng cấp bằng transaction có kiểm tra FK, giữ bản ghi/index/trigger; MySQL/PostgreSQL nới ràng buộc cột trực tiếp. Không thêm bảng, bản sao nghiệp vụ theo role, xóa polygon hoặc seed lại dữ liệu chính. Sao lưu trước migration/triển khai tại `%LOCALAPPDATA%/FarmChain/backups`. Giữ nguyên phân quyền theo cơ sở, kết quả kiểm định bất biến, genealogy N:M, mass balance, khóa thu hồi và Blockchain outbox thực.

QR công khai đòi hỏi lô đủ điều kiện và cấu hình URL truy xuất hợp lệ. Có danh mục GS1 thì tiếp tục dùng liên kết đó; chưa có thì dùng QR FarmChain theo lô, tên sản phẩm từ đúng loại cây. Danh mục đã bị Admin ngừng phát hành không được tự bỏ qua. Checklist và kết quả kiểm định vẫn do người có quyền cấu hình/ban hành. Không tạo GTIN, kết quả xét nghiệm, chứng nhận hay giao dịch Blockchain giả. Nếu nhật ký không có dữ liệu cấu trúc từ trước, vẫn hiển thị phần mô tả đã ghi; không suy đoán lượng phân/nước bị thiếu.

## Kiểm chứng thực tế

- Toàn bộ backend: **70 tests passed**.
- Database MySQL riêng `farmchain_test_trace_*`: **13 tests passed**, thực hiện cùng API/authentication/business logic. Ghi và đọc lại vùng, mùa vụ, canh tác, thu hoạch, bàn giao, tiếp nhận, phả hệ, kiểm định và QR; bao gồm cây trồng mới chưa có sản phẩm GS1 và nâng cấp cột QR cũ. Giữ database dự án chính riêng. Dữ liệu mẫu được đánh dấu SYNTHETIC, không phải xét nghiệm thật. Công cụ: `backend/scripts/verify_mysql_trace.py`.
- PostgreSQL/PGlite: **45 checks passed**, metadata 98 bảng/211 FK. SQLite migration: giữ QR cũ, FK feedback, index và trigger, chạy lặp lại an toàn.
- Migration MySQL chính: đã sao lưu và đối chiếu 94 bảng ổn định, 427 bản ghi trước/sau, không bảng nào giảm; không cấp lại quyền hoặc seed dữ liệu.
- Browser với MySQL thử: bấm Thu hoạch tạo 12 kg, kết thúc mùa vụ và kiểm tra bản đồ lịch sử; bấm bàn giao và xác minh danh sách cơ sở tự hiện lô mới; cân nhận 11 kg; kiểm định đầu vào; đóng gói 10 hộp × 1 kg + 1 kg hao hụt; ban hành kiểm định thành phẩm; tải chính SVG QR do API sinh, chuyển thành ảnh và đưa vào bộ quét Customer. Bộ quét mở đúng hồ sơ có nguồn, 500 lít nước tưới, 20 kg phân bón, phân loại và cơ sở đóng gói. Không lỗi JavaScript.
- TypeScript và **2.020 i18n checks** đạt. Giữ thiết kế hiện tại và chế độ VI/EN.
- Hosting: frontend READY `dpl_A1coiaph5bKxbrXn9ruDHhRtpHJ1`, API local đã khởi động lại sau migration, tunnel khỏe và nối MySQL chính. Kiểm tra form thu hoạch trên hosting đạt, không ghi nghiệp vụ trong bài smoke test. Database chính hiện chưa có lô đã công bố QR, nên chưa có QR sản phẩm tại đó để thử quét trên điện thoại; mã sẽ được sinh từ lô hoàn thành nghiệp vụ. Không chèn kết quả kiểm định mẫu vào database chính.
- Các ảnh và kết quả không chứa credentials nằm tại `%LOCALAPPDATA%/FarmChain/trace-flow/browser`; báo cáo MySQL tại `mysql-result.json`. `runtime.json` cùng thư mục là cấu hình riêng cho máy thử, không chia sẻ/commit.

Chưa thử camera vật lý của điện thoại trong đợt này; đã giải mã ảnh QR thực bằng chính scanner của Customer. Khi frontend chạy Vercel còn API/MySQL ở local, máy và đường hầm phải đang hoạt động để người dùng điện thoại tải hồ sơ mới nhất.
