# Khôi phục Mầm Mơ — 04/12/2026

Đưa trợ lý nổi trở lại Farmer, Packer, QA, Admin và Customer theo yêu cầu mới; không thêm sidebar/module AI riêng.

- Farmer: lịch đã lập, nhật ký thiếu/chậm, chênh lệch bàn giao và lô còn có thể bàn giao.
- Packer: tiếp nhận đang chờ, hồ sơ gửi/bổ sung QA, chênh lệch khối lượng và thiếu nguồn gốc theo các quy tắc đang dùng.
- QA: hồ sơ đang chờ, cảnh báo chưa xử lý, cách ly/thu hồi trong phạm vi được phân công.
- Admin: cảnh báo đang mở, lô đình trệ theo cấu hình, Blockchain thất bại và cách ly/thu hồi.
- Customer: trên Web/PWA, chỉ hỏi đáp hồ sơ sản phẩm công khai qua API hiện tại; không cần đăng nhập. Mascot tạm ẩn khi camera đang chạy, bỏ chat/hồ sơ cũ khi offline.

Các panel cảnh báo tổng quan Farmer/Packer và danh sách cảnh báo mùa vụ trùng lặp được gom vào Mầm Mơ. Lỗi nhập liệu/API và cảnh báo thu hồi quan trọng vẫn hiện ngay tại thao tác/hồ sơ. Giữ thao tác đánh giá cảnh báo của QA/Admin trong hồ sơ nghiệp vụ.

GET/POST `/api/assistant/workspace` dùng lại projection/RBAC hiện tại. GET không tạo bản ghi phân tích/cảnh báo. Chat truy vấn dữ liệu mới mỗi lần hỏi, kiểm tra quyền theo lô tại server. Không tạo bảng/migration. Mỗi nhắc việc có nguồn, căn cứ và liên kết đúng role. Phân biệt nhắc việc workflow, kiểm tra theo quy tắc và câu trả lời từ mô hình AI. Không gọi LLM để polling hoặc tự quyết định QA.

Feed cập nhật mỗi phút, khi quay lại ứng dụng, sau refresh dashboard và khi có mạng trở lại. Lỗi/mất mạng xóa feed cũ; không kết luận không có cảnh báo khi chưa tải được. Đổi tài khoản/hồ sơ xóa câu trả lời cũ. Hỗ trợ Escape, focus, mobile, sáng/tối, VI/EN và giảm chuyển động.

Máy chưa cấu hình Gemini/Ollama. Hai câu hỏi gợi ý về công việc/bất thường dùng truy vấn database. Hỏi tự do dùng integration AI hiện có và báo `AI_UNAVAILABLE` khi thiếu mô hình. Không giả lập câu trả lời hoặc tải model/dịch vụ tính phí.

Kiểm thử: 58 backend tests đạt; 5 nhóm browser test Mầm Mơ đạt (4 role nội bộ + Customer), gồm dữ liệu thực, chat truy vấn, một mascot mỗi trang, mobile, Escape, VI/EN, hồ sơ công khai và offline. TypeScript và 1923 kiểm tra i18n đạt. Ảnh/kết quả: `%LOCALAPPDATA%\FarmChain\mammo-checks`. Triển khai qua helper Vercel hiện có, giữ backend/MySQL local.

Kiểm tra bổ sung: 10 nhóm QR/camera regression và 6 nhóm smoke test trên Vercel đạt. Camera dùng canvas video mô phỏng, không phải thiết bị vật lý. Bản cập nhật đang chạy tại https://farmchain-pi.vercel.app.
