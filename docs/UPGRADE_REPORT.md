# FarmChain — bàn giao nâng cấp backend ngày 02/12/2026

Đợt QA mới nhất: [QA_WORKFLOW_20261203.md](QA_WORKFLOW_20261203.md). Đây là biên bản backend lịch sử.

Đây là biên bản lịch sử của phạm vi giữ nguyên frontend ngày 02/12. Các yêu cầu UI được cho phép sau đó đã triển khai tại [Farmer 03/12](FARMER_WORKFLOW_20261203.md), [GIS 03/12](GIS_FIX_20261203.md) và [Packer 03/12](PACKER_WORKFLOW_20261203.md). Kết quả mới nhất nằm trong [TEST_RESULTS.md](TEST_RESULTS.md).

## Phạm vi theo yêu cầu mới nhất

Giữ nguyên frontend. Đối chiếu SHA-256 trước/sau trên 61 file trong `app`, `components`, `lib`, `public` và các file package/config frontend: không thay đổi. Không triển khai redesign, mobile view, PWA, camera scanner, Switch View hoặc màn hình mới. Các API mới có thể kiểm tra qua `/api/docs`; những chức năng chưa có điều khiển trong giao diện hiện tại vẫn cần một đợt tích hợp frontend được cho phép riêng.

## Các thay đổi đã thực hiện

- Database hỗ trợ PostgreSQL/Supabase, MySQL hiện tại và SQLite local. 88 bảng thực tế; migration bổ sung cột/index/FK, precision diện tích, không xóa bảng hoặc seed lại dữ liệu đang dùng.
- Đã áp dụng migration trên MySQL local. Đối chiếu toàn bộ 112 bản ghi trong backup trước nâng cấp: 0 bản ghi mất, 0 trường cũ thay đổi. Các cột kỹ thuật mới về custody/QA được suy ra từ liên kết hiện có.
- Session cookie HttpOnly, lưu digest SHA-256 trong database; kiểm tra khóa/hết hạn tài khoản, tổ chức và vai trò. Session cũ cần đăng nhập lại. PostgreSQL có RLS cho SQL role riêng; không cấp quyền bảng cho Supabase `anon`/`authenticated`. API production từ chối SQLite tạm và PostgreSQL role bypass RLS.
- State machine, khóa hàng, optimistic concurrency, fingerprint Idempotency-Key, Decimal cho cân bằng khối lượng, tồn kho, tách/gộp, dispatch, QA theo tổ chức và checklist theo cây trồng. Checklist tổng thể của UI cũ được ghi `NOT_ASSESSED` ở cấp tiêu chí; không tự tạo các kết quả PASS riêng lẻ. API có thể nhận đánh giá từng tiêu chí và chặn duyệt khi tiêu chí bắt buộc FAIL.
- Phả hệ nhiều nguồn, truy ngược/truy xuôi và thu hồi/cách ly lan tới các hậu duệ. Hồ sơ QR đã phát hành tiếp tục mở được để hiển thị cảnh báo thu hồi trong các trường mà frontend cũ đã hỗ trợ. Dispatch lưu đơn vị nhận phục vụ thu hồi.
- Hộp thông báo, cursor, đánh dấu đã đọc, SSE có giới hạn thời gian; audit và các sự kiện/version quan trọng được bảo vệ append-only tại database.
- GIS kiểm tra topology bằng Shapely, tính diện tích ellipsoid WGS84 bằng pyproj, danh mục mã 34 tỉnh; API nhập ranh giới có nguồn/giấy phép, bounds và containment. Bảo toàn polygon của vùng đã có lô thu hoạch.
- Solidity contract chỉ ghi hash, worker outbox gửi transaction ký thật, persisted signed bytes, retry/backoff, xác nhận, đối soát receipt và verify lại dữ liệu/sự kiện. Sepolia chỉ được sử dụng sau khi cấu hình. Mã hash không được trình bày như transaction Blockchain.
- Risk engine có bằng chứng database và phương pháp chấm điểm công khai, lưu lịch sử cảnh báo, QA/Admin xác minh. Trợ lý dùng projection giới hạn quyền, Gemini hoặc local Ollama tùy chọn, cache, quota dùng database và citation kiểm tra được. Thiếu key/hết quota trả `AI_UNAVAILABLE`, không giả mạo câu trả lời mô hình.
- File upload private: xác minh MIME/nội dung, giới hạn dung lượng/kích thước ảnh, checksum, download theo quyền; adapter Supabase Storage và filesystem chỉ dùng local. Production không ghi file vào ổ tạm.
- Hồ sơ tổ chức, danh mục cây/sản phẩm/vật tư/checklist, ghi nhận sử dụng vật tư, lịch thu hoạch, sự cố, yêu cầu bổ sung, hiệu chỉnh nhật ký có version và phê duyệt, chứng nhận do người có quyền nhập.
- Cấu hình Vercel ASGI, env example, backup/restore không ghi đè database có dữ liệu, CLI bootstrap không phụ thuộc demo seed.

## Các giới hạn còn lại

1. Chưa có credentials Supabase, Sepolia hoặc Gemini trong cấu hình hiện tại. Chưa deploy online, chưa có URL công khai và chưa xác minh quét QR từ điện thoại ngoài mạng local. Không ghi nhận test dịch vụ thật là thành công.
2. Chưa nhập dữ liệu ranh giới 34 tỉnh. Một nguồn tìm được có điều khoản dữ liệu GIS riêng chưa rõ quyền tái sử dụng; không đưa dữ liệu đó vào dự án dưới nhãn MIT. API trả `BOUNDARY_NOT_IMPORTED` và từ chối khẳng định polygon thuộc tỉnh khi thiếu ranh giới. Danh mục mã tỉnh dựa trên Quyết định 19/2025/QĐ-TTg.
3. Frontend giữ nguyên nên chưa có UI cho các API mới như phả hệ, chứng nhận, AI, điều khiển tỉnh và notification SSE. Các dashboard hiện tại vẫn tải lại dữ liệu theo cơ chế hiện có, chưa tự đăng ký SSE. Không tuyên bố UI realtime/PWA đã hoàn thành.
4. RLS đã thử bằng PostgreSQL qua PGlite WASM; chưa kiểm thử kết nối psycopg/Supavisor và cấu hình Storage trên một project Supabase thật. MySQL không có PostgreSQL RLS; phiên bản MySQL dựa vào RBAC và scope ở API cùng FK/trigger database.
5. Blockchain đã chạy trên EVM local; chưa có transaction Sepolia. Worker phải được chạy bằng CLI trên máy tin cậy, không dựa vào background task của Vercel Hobby. Contract v1 có writer duy nhất; không có quy trình xoay writer trong contract này.
6. Verify xác minh snapshot sự kiện và các trường gốc ổn định của lô. Chỉ sự kiện được anchor mới có bằng chứng; không tuyên bố toàn bộ database đã được chứng thực. Blockchain không chứng minh khai báo đúng với thực tế.
7. Risk engine hiện là quy tắc và thống kê, chưa phải mô hình ML học từ dữ liệu. Chưa phân tích OCR chứng từ hoặc bất thường quét QR khi chưa có nguồn đủ tin cậy.
8. Chưa triển khai gửi email/SMS hoặc dịch vụ sao lưu tự động. Notification là trong ứng dụng; backup/restore thủ công đã được kiểm thử.
9. Next.js hiện tại phát cảnh báo lỗ hổng bảo mật khi build. Build lần chạy tiếp theo thành công, nhưng cảnh báo chưa được xử lý vì package/lock frontend được giữ nguyên. Không xem việc build thành công là đã khắc phục cảnh báo.

## Tài liệu kèm theo

API local đã được mở tại `http://127.0.0.1:8000/api/docs` để kiểm tra trực tiếp. Đây là dịch vụ local, không phải URL deployment công khai.

- `DEPLOYMENT.md`: local, Supabase, Vercel, worker và credentials cần cấu hình.
- `TEST_RESULTS.md`: kiểm thử đã chạy và các tình huống chưa xác minh.
- `API.md` và `openapi.json`: API lấy từ ứng dụng thực tế.
- `ERD.md`, `RELATIONSHIPS.md`: sinh từ metadata database hiện tại.
- `AI_ARCHITECTURE.md`, `FR_TRACEABILITY.md` và `backend/migrations/*.sql`.

Backup trước migration: `C:\Users\lenovo\.codex\backups\farmchain\before-upgrade-20261202-10c5f4c1c53f41dc83053f066f9178bf.json`. File có dữ liệu nhạy cảm, không nằm trong endpoint công khai hoặc gói deploy.
