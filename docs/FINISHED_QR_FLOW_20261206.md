# Kiểm định thành phẩm và QR — 06/12/2026

Lô `TP-20261206-58D66EDC` đã có kết quả đầu vào đạt ở lô nguyên liệu. Tại thời điểm kiểm tra, kiểm định thành phẩm vẫn là `DRAFT`, lô là `QA_REVIEWING` và chưa có QR. Trong lúc xử lý, người dùng đã lưu một mẫu với ba chỉ tiêu PASS; hồ sơ vẫn cần ban hành quyết định. Không tự phê duyệt hoặc sửa kết quả của lô vận hành.

Giao diện thay đổi:

- Trang thành phẩm giải thích rõ kết quả thành phẩm chưa được ban hành, hiển thị QR đang khóa và nút **Hoàn tất kiểm định thành phẩm** mở thẳng tab kết quả, đúng giai đoạn FINISHED.
- Hồ sơ mới mở sẵn một mẫu trống: mã/ngày/quan sát thực tế vẫn trống, đánh giá là UNASSESSED. Không tự lưu dữ liệu khi mở trang.
- Thông báo sau lưu ghi rõ đây là bản nháp. Sau lưu cuộn đến bước ban hành; hồ sơ đã lưu có lối tắt **Đến bước ban hành kết quả**.
- Sau khi kết quả thành phẩm đạt được ban hành qua API QA, giữ cơ chế tạo QR thật hiện tại và hiển thị **Xem / tải QR** ở cả hồ sơ kiểm định và trang thành phẩm. Không đổi quyền phát hành hoặc bỏ qua điều kiện QA/cách ly/thu hồi/hạn dùng.

Không thay đổi schema. Luồng ghi kết quả QA và tạo QR vẫn trong transaction hiện tại; kiểm định đầu vào hoặc lưu nháp không tự phát hành QR.

Kiểm thử: TypeScript/production build đạt; 11 kiểm thử QA/cơ sở/QR gate đạt. Kiểm thử riêng trên MySQL xác nhận không có QR trước quyết định, phê duyệt với quan sát thực tế mới tạo đúng một QR và mở được hồ sơ công khai. Browser hoàn thành Farmer → tiếp nhận → kiểm định đầu vào → đóng gói → kiểm định thành phẩm → tải QR → quét ảnh QR thật → xem passport, trong database `farmchain_test_trace_*`. Kết quả và ảnh ở `%LOCALAPPDATA%\FarmChain\finished-qr-check`.
