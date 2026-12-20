# Customer dùng giao diện app điện thoại

Theo yêu cầu mới, Customer luôn hiển thị app điện thoại như Farmer, kể cả trên desktop. Bỏ auto Web View theo chiều rộng và bỏ lựa chọn Web/Mobile trong cài đặt. Giá trị Web đã lưu từ trước không ảnh hưởng giao diện nữa.

Giữ khung 480px căn giữa, thu vừa màn hình nhỏ; header gọn và ba tab cố định phía dưới: Trang chủ, Quét QR, Lịch sử. Khi xem hồ sơ sản phẩm, tab Quét QR được đánh dấu. Mầm Mơ nằm trong khung app, phía trên thanh tab. Giữ chọn ngôn ngữ và chức năng cài PWA.

Không thay database, API, quyền truy cập, camera, hồ sơ truy xuất hoặc logic AI. Cấu hình manifest/service worker hiện có tiếp tục dùng chung.

Kiểm tra bằng browser tại 320/390/768/1440px, kể cả khi localStorage chứa lựa chọn Web cũ. Chạy regression QR/camera/AI/offline hiện tại và kiểm tra lại deployment.
