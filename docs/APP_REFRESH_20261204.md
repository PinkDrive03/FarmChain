# Farmer và Customer — giao diện app gọn hơn

Farmer giữ khung điện thoại và bốn tab. Trang chủ ưu tiên mùa vụ đang chọn và một nút Ghi nhật ký; lịch chỉ hiện việc đã được lập, không tự tạo lịch chăm sóc. Tóm tắt bàn giao dùng khối lượng/trạng thái thực tế. Danh sách mùa vụ/lô chuyển từ nhiều dòng nhãn thành mục ngắn có hành động trực tiếp, vẫn xem được chi tiết và tải thêm danh sách. Bộ lọc nâng cao thu gọn, có số bộ lọc đang dùng và nút xóa. Thông số mùa vụ, lịch sử, thông tin kỹ thuật GIS và liên hệ đặt trong phần mở rộng. Trường bắt buộc trên form giữ rõ ràng; thông tin tùy chọn thu vào Thông tin thêm.

Customer luôn là app điện thoại. Trang chủ ưu tiên quét QR, nhập mã và ba mục lịch sử gần nhất. Hồ sơ sản phẩm giữ tên, trạng thái QA, ngày thu hoạch/đóng gói/hạn dùng ngay trên đầu; nguồn gốc, hành trình, chứng nhận và Blockchain mở khi cần. Không loại bỏ vùng trồng/lô nguồn nào khi gộp nguồn. Thu hồi/cách ly vẫn hiện cảnh báo trực tiếp; Mầm Mơ, báo cáo vấn đề, chia sẻ và xem QR vẫn dùng API hiện có.

Hai app dùng chung nhịp khoảng cách, chữ Inter rõ, màu xanh, nền nhẹ và nút chạm lớn. Không thêm gradient, sidebar, module hay dữ liệu riêng. Không đổi API nghiệp vụ/database/migration.

Theo yêu cầu bổ sung, giữ đủ năm vai trò demo tại trang đăng nhập trên Vercel: chọn vai trò điền sẵn tài khoản, sau đó đăng nhập qua API/password bình thường. Hosting bật rõ `FARMCHAIN_DEMO_MODE=true` và `FARMCHAIN_PUBLIC_DEMO_LOGIN=true`; vẫn giữ environment production, cookie Secure và tắt auto-migration. Preset chỉ trả tài khoản demo hiện hữu, còn hoạt động, đúng miền demo và khớp mật khẩu demo; không đọc mật khẩu thật hoặc đưa tài khoản đã đổi mật khẩu vào danh sách. Cờ public login không cho phép seed database production.

Kiểm tra: TypeScript/i18n; bảy nhóm browser workflow Farmer → bàn giao → tiếp nhận → đóng gói → QA → QR → Customer; mười nhóm QR/camera regression; thêm kiểm tra lọc/xóa bộ lọc, tạo mùa vụ khi form tùy chọn đang gấp, nhập mã bằng Enter, lịch sử và đủ nguồn gốc trên màn hình 320–1440px. Chạy với database tạm, không tạo sản phẩm thử vào MySQL thật. Camera thử bằng canvas stream, không khẳng định đã dùng điện thoại vật lý.

Ảnh và kết quả: `%LOCALAPPDATA%\FarmChain\app-refresh-checks`. Source trước đợt chỉnh UI được sao lưu trong `%LOCALAPPDATA%\FarmChain\app-refresh-backup`.

Toàn bộ 60 backend tests và 1963 kiểm tra i18n đạt; build Vercel thành công.

Đợt tinh chỉnh tiếp theo: bỏ lớp khung lồng ở danh sách thu hoạch, bộ lọc có Xong và tự đóng khi xóa; hồ sơ lô không hiện lại bộ lọc danh sách. Form nhật ký dùng nút đóng nhỏ, ghi chú/ảnh tùy chọn mở khi cần, còn nội dung bắt buộc của hoạt động Khác luôn hiện. Nhật ký hiển thị sáu mục ngắn mỗi lần, mở từng mục xem dữ liệu/chứng từ; vẫn giữ chế độ bảng. Bản đồ Farmer toàn chiều ngang, chiều cao phù hợp điện thoại và tăng khi sửa ranh giới. Customer bỏ lời dẫn lặp ở trang chủ, thu nhỏ phần ảnh trống; ô nhập mã chỉ hoạt động sau khi ứng dụng sẵn sàng, tránh mất thao tác khi tải lần đầu. Mầm Mơ tự thu lời nhắc thường sau tám giây, giữ mascot/số cảnh báo và không tự thu cảnh báo khẩn.

Kiểm tra đợt tiếp theo: TypeScript; 1971 kiểm tra i18n; bảy nhóm workflow xuyên role; mười nhóm QR/camera; hai nhóm app refresh và hai nhóm tương tác mới. Kiểm tra ghi chú bắt buộc, ghi nhật ký qua API thật vào database tạm, mở chi tiết nhật ký, kích thước GIS, thu lời nhắc thường và giữ cảnh báo khẩn. Chỉ riêng kiểm tra thời gian hiển thị lời nhắc dùng feed fixture; nghiệp vụ dùng API thật. Không thay đổi database/API nghiệp vụ. Kết quả và ảnh: `%LOCALAPPDATA%\FarmChain\app-refinement-checks`.

Bản tinh chỉnh đã triển khai production: https://farmchain-pi.vercel.app (`dpl_2NTBaYbBu2qMLpK6pngWu6xTGHP7`, READY). Sáu nhóm hosted smoke check đạt: năm preset demo; đăng nhập/RBAC/cookie Secure và Mầm Mơ bốn role nghiệp vụ; Customer mobile PWA công khai, QR sai, mất mạng và API camera qua HTTPS. Backend và MySQL tiếp tục chạy tại máy local qua gateway/tunnel hiện có. Không có sản phẩm công khai trong MySQL thật nên kiểm thử QR hợp lệ xuyên chuỗi dùng database tạm; chưa thử camera điện thoại vật lý.
