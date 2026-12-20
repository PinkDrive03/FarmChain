# Checklist đối chiếu hồ sơ nội bộ — 05/12/2026

Database vận hành chưa có checklist nào, khiến bước tiếp nhận kiểm định không thể chọn tiêu chuẩn. Đã bổ sung cấu hình có phiên bản qua API QA hiện có, đúng quyền của cơ sở, cho bốn loại nông sản đang được quản lý: Đậu xanh, Cà phê, Xoài và Xoài Cát Chu. Có backup MySQL trước thay đổi. Không chạy seed, không sửa hồ sơ kiểm định hoặc ban hành kết quả.

## Quy trình nội bộ v1

Tên hiển thị: **Đối chiếu hồ sơ truy xuất nội bộ**. Ba chỉ tiêu dạng `DOCUMENT`:

1. Đối chiếu vùng trồng, mùa vụ và nhật ký canh tác của lô với hồ sơ nguồn.
2. Đối chiếu khối lượng thu hoạch, bàn giao, thực nhận, hao hụt và giải trình; kiểm tra hồ sơ đóng gói khi có.
3. Rà soát sự cố chất lượng, cách ly và thu hồi đã ghi nhận, cùng các minh chứng và yêu cầu bổ sung.

Đây là quy trình đối chiếu hồ sơ của FarmChain. Không có ngưỡng xét nghiệm hoặc số đo tự tạo, không là chứng nhận VietGAP/GlobalG.A.P. Người kiểm định vẫn phải ghi nhận quan sát, minh chứng và tự ban hành quyết định theo quyền. Các chỉ tiêu đo cần được cơ sở cấu hình bằng tiêu chuẩn và nguồn áp dụng thực tế.

Định nghĩa cấu hình ở `backend/app/checklist_defaults.py`; lệnh áp dụng rõ ràng nằm ở `scripts/configure-qa-checklists.py`. Lệnh mặc định chỉ xem trước, `--apply` mới tạo qua API; giữ nguyên checklist đang hoạt động và phù hợp, dùng idempotency để chống tạo trùng. Cấu hình này không tự chạy khi mở dashboard hoặc đăng nhập.

## Form và liên kết dữ liệu

Form dùng `cropTypeId` của lô thay vì phụ thuộc tên hiển thị, lọc theo tổ chức kiểm định và giữ checklist đã chốt trên hồ sơ cũ. Khi chưa có lựa chọn phù hợp, dropdown và nút tiếp nhận được khóa kèm nút **Tạo checklist cho nông sản này**. Luồng tạo/quay lại giữ lô, loại cây và giai đoạn kiểm định. Sau khi lưu checklist, dữ liệu được tải lại trước khi quay về form tiếp nhận.

Không thay đổi schema (database vẫn 99 bảng). Có thêm bốn checklist nội bộ, 12 chỉ tiêu và audit/configuration records tương ứng; không tạo kết quả xét nghiệm, kết luận đạt, QR hoặc giao dịch thanh toán.

Kiểm tra: TypeScript đạt; 11 kiểm thử QA/cơ sở/checklist đạt, gồm tạo cấu hình, chọn đúng loại cây/tổ chức, giữ phiên bản và không tự phát hành kết quả. Kiểm tra browser desktop/mobile đạt cho trường hợp rỗng, tạo/quay lại, cập nhật lựa chọn và loại trừ checklist sai cây/đơn vị. Kết quả và ảnh ở `%LOCALAPPDATA%\FarmChain\checklist-config`.
