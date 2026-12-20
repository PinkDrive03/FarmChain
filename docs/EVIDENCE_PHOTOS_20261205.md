# Ảnh minh chứng canh tác — 05/12/2026

Ảnh được lưu cùng database MySQL local, không phụ thuộc filesystem tạm của Vercel. Nút Chụp ảnh dùng camera sau qua trình chọn ảnh gốc của điện thoại; nút Tải ảnh lên mở thư viện. Ảnh có xem trước và có thể xóa khỏi lựa chọn trước khi lưu. Các hoạt động gieo trồng, tưới, bón phân, phun thuốc, chăm sóc và thu hoạch dùng chung bộ chọn này.

Ảnh điện thoại được thu nhỏ tối đa 1920 px, chuyển JPEG và giới hạn dưới 3 MiB trước khi tải. Vị trí/EXIF được loại bỏ ở trình duyệt và được xử lý lại tại API nếu ảnh gửi trực tiếp có metadata. API vẫn kiểm tra nội dung/MIME, kích thước, quyền sở hữu và checksum SHA-256.

## Database và quyền xem

- Migration `006_evidence_storage` thêm `file_asset_content(file_id, content LONGBLOB)` liên kết FK với `file_asset`. Nội dung và metadata được ghi trong cùng transaction.
- Thêm `cultivation_activity_attachment.is_public`, mặc định false cho dữ liệu cũ. Ảnh nhật ký được liên kết với đúng hoạt động; ảnh thu hoạch dùng liên kết `lot_document` hiện tại.
- Farmer chọn công khai ảnh ngay trong form. Đây là quyền công khai ảnh, không phải quyền phê duyệt chất lượng. Customer chỉ tải được ảnh thuộc genealogy/nhật ký của đúng lô có QR đủ điều kiện công khai; ảnh riêng tư và ảnh thuộc lô khác bị chặn.
- Customer xem ảnh trong từng công đoạn của Hành trình sản phẩm và có thể mở ảnh đầy đủ. Ảnh từ các lô nguyên liệu được truy ngược qua genealogy, không sao chép BLOB sang từng thành phẩm.
- Giữ nguyên khả năng đọc file local/Supabase trước đây; `FARMCHAIN_FILE_STORAGE=database` được cấu hình cho API local phục vụ Vercel. Chế độ auto vẫn giữ Supabase nếu đã được cấu hình. Backup/restore hiện hỗ trợ BLOB bằng base64 có định dạng rõ ràng, không đổi canonical Blockchain.

Khi ảnh tải lỗi, form giữ lại ảnh và cho thử lại; dữ liệu nhật ký/thu hoạch đã lưu không được tạo lại. Các trường nghiệp vụ bị khóa trong lần thử lưu ảnh lại. Ảnh chưa từng tải lên thành công không thể phục hồi từ máy chủ; người dùng cần chọn/chụp lại nếu đã đóng form cũ.

## Kiểm tra thực tế

- 73 kiểm thử backend đạt, gồm nghiệp vụ cũ và các kiểm tra ảnh công khai/riêng tư, nguồn gốc, rollback, metadata, phân quyền và backup/restore.
- 6 kiểm thử trên MySQL riêng `farmchain_test_trace_*` đạt; hoàn thành canh tác → bàn giao → tiếp nhận → kiểm định đầu vào → đóng gói → kiểm định thành phẩm → QR → tải ảnh công khai. Không ghi dữ liệu thử vào database vận hành.
- Kiểm tra Chrome với viewport 390 × 844 đạt: hai nút riêng, cấu hình camera sau, ảnh lớn được xử lý, thử lại sau lỗi không nhân đôi hoạt động, JPEG lớn hơn 64 KiB đọc lại từ MySQL, Customer tải được ảnh theo hành trình. Chưa thử phần cứng camera trên điện thoại vật lý.
- TypeScript và production build đạt. Kết quả và ảnh chụp kiểm tra ở `%LOCALAPPDATA%\FarmChain\evidence-check`.
- Database vận hành được backup trước migration; số bảng tăng từ 98 lên 99, giữ nguyên các bản ghi cũ. Kết quả ở `%LOCALAPPDATA%\FarmChain\evidence-migration\result.json`.
