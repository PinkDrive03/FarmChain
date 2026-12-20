# Nhật ký canh tác trong hồ sơ cơ sở thu mua — 05/12/2026

Hồ sơ `BG-138B7E4E723746B7` trả về đủ 4 hoạt động trong API, nhưng giao diện đặt nhật ký trong mục thu gọn. Phần nhật ký được chuyển thành bảng hiển thị trực tiếp, có số bản ghi, nhãn dữ liệu VI/EN và ảnh minh chứng theo từng hoạt động. Các định danh nội bộ như `lotId` không còn được in vào cột chi tiết.

Việc tải nhật ký và phả hệ được tách riêng: lỗi phả hệ không chặn nhật ký; lỗi tải nhật ký có nút thử lại. Các request cũ bị hủy khi chuyển lô để tránh hiển thị dữ liệu của lô trước.

API chi tiết kế thừa đúng các nhật ký liên kết với nguồn nguyên liệu, kể cả bàn giao đang chờ xác nhận. Cơ sở có quyền xem lô được tải ảnh canh tác của các nguồn liên quan. Ảnh riêng tư vẫn không được công khai cho Customer; truy cập ảnh không thuộc nguồn lô bị từ chối.

Các GET xem nhật ký, phả hệ và ảnh không còn yêu cầu khóa cập nhật tồn kho. Điều này tránh chờ khóa khi nhiều ảnh của cùng lô được tải đồng thời; các lệnh thay đổi nghiệp vụ vẫn dùng khóa mặc định hiện tại.

Không thay đổi schema hoặc dữ liệu nghiệp vụ. Kiểm tra: TypeScript đạt, 13 kiểm thử API/phân quyền/tồn kho đạt, 6 kiểm thử MySQL độc lập đạt. Browser kiểm tra desktop/mobile, tải ảnh nguồn, phả hệ lỗi và thử lại nhật ký đạt. Kết quả ở `%LOCALAPPDATA%\FarmChain\packer-log-check`. Dữ liệu thử nằm trong database riêng `farmchain_test_trace_*`.
