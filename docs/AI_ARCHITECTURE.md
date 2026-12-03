# Kiến trúc AI và rủi ro

```mermaid
flowchart LR
    A[Session hoặc QR công khai] --> B[RBAC và scope backend]
    B --> C[PostgreSQL hoặc MySQL]
    C --> D[Projection dữ liệu tối thiểu]
    C --> E[Risk rules v1]
    E --> F[Analysis run và alert trong database]
    F --> G[QA hoặc Admin xác minh]
    D --> H[Rate limit và quota database]
    H --> I[Cache theo câu hỏi và hash hồ sơ]
    I --> J[Gemini Free hoặc Ollama local]
    J --> K[Kiểm tra JSON và citation]
    K --> L[Câu trả lời có nguồn, chỉ hỗ trợ]
    J --> M[AI_UNAVAILABLE khi thiếu key, lỗi hoặc hết quota]
```

`RULES_V1.0` không phải kết quả từ mô hình AI. Điểm rủi ro bằng min(100, tổng trọng số các phát hiện). LOW <25, MEDIUM 25–49, HIGH 50–74, CRITICAL ≥75. Mỗi alert lưu trọng số, bằng chứng record ID, thời điểm, run ID, phiên bản và hành động đề xuất. Việc sửa trạng thái alert yêu cầu QA/Admin cùng phạm vi lô và được audit.

| Quy tắc | Trọng số | Căn cứ |
| --- | --- | --- |
| Đầu ra vượt đầu vào / hao hụt âm | 60 | LotLossRecord |
| Thực nhận vượt thu hoạch | 40 | LotReceipt + HarvestLot |
| Thu hoạch ngoài mùa vụ | 35 | CropSeason |
| Thiếu nhật ký liên kết | 20 | LotCultivationLog |
| Ngày nhật ký sau thu hoạch | 25 | CultivationLog |
| Trùng nhật ký trong cùng ngày | 15/lần | Chuẩn hóa loại hoạt động và nội dung |
| Sản lượng bất thường | 30 | Ít nhất 5 lô cùng cây trồng trong lịch sử; ngưỡng max(3×median, median + 3×1.4826×MAD) |
| Chồng lấn vùng cùng tổ chức >5% | 25 | Diện tích giao ellipsoid WGS84 |
| Không khớp hash/toàn vẹn | 80 | Verify event payload và Blockchain nếu có |

Các nghiệp vụ mới chặn cân bằng khối lượng sai ngay lúc ghi. Rules vẫn kiểm tra để phát hiện dữ liệu legacy/import hoặc dữ liệu bị thay đổi ngoài API. Không tự tạo thời tiết, cảm biến, đánh giá đất hoặc chứng từ.

Trợ lý Farmer/QA lấy dữ liệu từ database theo scope, chỉ gửi số liệu mùa vụ/lô và các ID tham chiếu được giới hạn. Trợ lý Customer gọi cùng public passport projection và không yêu cầu tài khoản. Không gửi toàn bộ chứng từ, nội dung nhật ký tự do, email, số điện thoại, private key hoặc hồ sơ QA nội bộ tới Gemini Free. Câu hỏi và dữ liệu được truyền như dữ liệu cho model; không có công cụ cho model sửa database hoặc tự phê duyệt.

Cache key gồm câu hỏi, projection, actor và model. Thu hồi/thay đổi hồ sơ làm đổi context hash. Rate limit 6 yêu cầu/phút/actor; ngân sách toàn hệ thống được đặt qua `FARMCHAIN_AI_DAILY_TOKENS` với đơn vị reservation 6000 token/yêu cầu và lưu usage model báo cáo. Đây là giới hạn reservation bảo thủ, không phải hóa đơn provider. Cấu hình quota quá thấp hoặc hết quota trả `AI_UNAVAILABLE` cùng dữ liệu retrieval và nguồn.

JSON model phải có câu trả lời và sourceIds nằm trong bộ tham chiếu thực tế. Kiểm tra citation không chứng minh mọi câu trong diễn giải đều đúng; kết quả luôn cần người dùng xác minh và không được dùng làm kết luận an toàn, chứng nhận hay quyết định QA tự động. Chưa có cuộc gọi Gemini thật trong phiên triển khai do thiếu key/model Free đã cấu hình.
