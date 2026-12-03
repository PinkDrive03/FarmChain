# Farmer Dashboard — 03/12/2026

## Thay đổi đã triển khai

Sidebar Farmer theo thứ tự: Tổng quan → Vùng trồng → Mùa vụ & canh tác → Lô thu hoạch → Bàn giao → Cảnh báo AI → Lịch sử hoạt động. Các vai trò khác tiếp tục dùng màn hình đang có; Packer có thêm từ chối bàn giao, QA có chứng từ/ảnh kế thừa. Không thay trang chủ hoặc thiết kế lại GIS.

- Giữ worker MapLibre cùng origin, polygon có tô màu/nhãn, chọn tỉnh và giới hạn bản đồ, nhập cây thủ công.
- Lưu vùng trồng xong chọn ngay polygon đó. Panel có mùa vụ, hoạt động gần nhất, số lô, cảnh báo và CTA chứa đúng ID vùng/mùa vụ. Gỡ form mùa vụ khỏi bản đồ.
- Trang mùa vụ có tìm kiếm, bộ lọc vùng/cây/trạng thái/khoảng thời gian, phân trang, breadcrumb và thông báo tải/lưu/lỗi. Lưu giống, diện tích thực tế, kế hoạch thu hoạch/sản lượng; tổng sản lượng thực lấy từ các lô gốc của mùa vụ.
- Planned → Active → Completed; Planned/Active có thể Cancelled nếu chưa thu hoạch. Không mở lại mùa vụ đã đóng; không hủy mùa vụ đã có thu hoạch. Hoàn tất cần có thu hoạch, ngày kết thúc mặc định là ngày đóng theo Việt Nam; công việc chưa thực hiện được hủy cùng giao dịch.
- Form riêng cho gieo trồng, tưới, phân, thuốc, kiểm tra sâu bệnh, làm cỏ, chăm sóc và việc khác. Ngày giờ có múi giờ UTC+7, kiểm tra ngày tương lai và giới hạn mùa vụ/diện tích. Phun thuốc không tự đặt thời gian cách ly.
- Lịch tháng bắt đầu từ thứ Hai, chuyển tháng/chọn ngày, chấm màu theo loại việc, trạng thái và danh sách công việc. Công việc lưu trong DB; chỉ hoàn tất bằng nhật ký đúng loại và đúng mùa vụ. Không tự sinh lịch chăm sóc.
- Thu hoạch kế thừa vùng và mùa vụ, tạo mã lô tự động, ghi nhật ký HARVEST, lưu chất lượng ban đầu/ghi chú/ảnh và liên kết nhật ký có trước hoặc cùng ngày thu hoạch. Mỗi mùa vụ có thể thu nhiều đợt và vẫn Active sau mỗi đợt.
- Bàn giao từng phần chọn Packer thực từ DB, kiểm tra khối lượng còn lại và phiên bản. Lô gốc giữ tổng sản lượng; phần bàn giao có mã riêng cho tiếp nhận/đóng gói/QA/QR. Chênh lệch thực nhận được giữ để đối chiếu, không giả định đã trả hàng.
- Yêu cầu Pending giữ chỗ sản lượng; Accepted tiếp tục giữ phần đã phân bổ; Rejected giải phóng phần giữ chỗ. Cạnh phả hệ bất biến chỉ ghi khi tiếp nhận, tránh cộng các yêu cầu bị từ chối vào dòng hàng thực tế.
- Ảnh canh tác dùng `cultivation_activity_attachment` và storage hiện có; ảnh thu hoạch dùng `lot_document`. Chứng từ được liên kết sang phần lô bàn giao ở chế độ riêng tư, để Packer/QA đối chiếu. Có chức năng bổ sung/thử tải lại ảnh mà không tạo lại nhật ký. Nhật ký đã khóa sử dụng luồng bổ sung chứng từ theo lô.
- Passport liên kết vùng, mã/ngày mùa vụ và các nhật ký nguồn. Thông tin công khai vẫn đi qua danh mục trường hiện có; ảnh không tự công khai.

## Kiến trúc và dữ liệu

Schema hiện tại: **89 bảng, 178 foreign keys**, **84 API operations**. Đã xuất lại SQL, ERD, relationship schema và OpenAPI.

Tái sử dụng crop_season, cultivation_log/activity, harvest_lot, lot_handover/receipt, lot_transformation/detail, batch_edge, lot_document, audit_log, registry_event và chain_outbox. Chỉ thêm bảng `farming_task` cho công việc chăm sóc cây; `harvest_schedule` hiện có tiếp tục phục vụ kế hoạch giao thu hoạch cho cơ sở, không bị thay thế.

Migration chỉ bổ sung cột/bảng, có khóa ngoại và RLS cho bảng lịch. Phiên bản lạc hậu trả 409; các lệnh tạo chính hỗ trợ Idempotency-Key. Việc lưu dữ liệu, audit và outbox nằm trong cùng transaction. Các thay đổi mùa vụ và yêu cầu tổng hợp AI lưu snapshot trong audit bất biến.

Đã sao lưu MySQL trước thay đổi:
`C:\Users\lenovo\.codex\backups\farmchain\before-farmer-workflow-20261203-5bbac1cbdb4e4ad39570af8aa1e392b9.json`

Đối chiếu trước/sau migration: planting_area **3→3**, crop_season **2→2**, nhật ký/hoạt động/lô/bàn giao/tiếp nhận **0→0**. Không seed hoặc ghi dữ liệu kiểm thử vào MySQL của người dùng. Không thay `.env`.

## Quy tắc và mô hình AI

Các cảnh báo `RULES / farming-rules-v1` dựa vào hồ sơ cụ thể: chưa ghi nhật ký/gieo trồng, thiếu nhật ký trong 14 ngày, công việc quá giờ theo lịch, quá ngày thu hoạch dự kiến, dữ liệu cách ly thiếu nguồn, thu hoạch sớm hơn mốc cách ly do người ghi cung cấp, chênh lệch bàn giao/thực nhận, yêu cầu có khả năng nhập trùng trong 60 giây. Cảnh báo ghi rõ mã hồ sơ làm căn cứ.

Năng suất bất thường chỉ so sánh các mùa vụ **đã hoàn tất** cùng vùng, có ít nhất 5 mùa vụ lịch sử; dùng trung vị/MAD và ngưỡng lệch 50%, không coi từng đợt thu hoạch là mẫu độc lập. Không kết luận nguyên nhân.

Nút Tổng hợp bằng AI dùng pipeline mô hình hiện có, chỉ gửi các số liệu/trạng thái đã chọn lọc, đếm hoạt động/công việc và mã tham chiếu. Chưa có key mô hình thì trả `AI_UNAVAILABLE` cùng dữ liệu thực, không giả kết quả AI. Không kiểm chứng được tính xác thực của nhãn thuốc do người ghi cung cấp và không xác nhận an toàn thuốc.

## Kiểm thử đã chạy

- `python -m pytest -q`: **28 passed**. Bao gồm chuỗi tạo vùng → mùa vụ → gieo → tưới → phân → thuốc → kiểm tra sâu bệnh → nhiều đợt thu hoạch → bàn giao phần lô → từ chối/giải phóng → tiếp nhận → đóng gói → QA → Customer; tải ảnh/private download, ảnh kế thừa, idempotency, version, state machine, FK/outbox, phiên đăng nhập mới và cô lập nông hộ.
- Hai phiên đồng thời phân bổ 7 kg từ lô 10 kg: một 201, một 409, còn đúng 3 kg.
- PostgreSQL qua PGlite WASM: **21 checks passed**, gồm quyền lịch theo nông hộ, chống sửa lịch khác đơn vị và quyền ghi hồ sơ phân bổ. Chưa thay thế kiểm thử Supabase thật.
- `pnpm check`, `pnpm build`: qua TypeScript và production build. Next 16.4.4 có cảnh báo bảo mật hiện hữu; lượt build đầu dừng ở thông báo này, chạy lại cùng lệnh đã hoàn tất. Chưa nâng dependency Next.js trong thay đổi này.
- Ruff `--select F` và compileall: qua.
- Trình duyệt với DB SQLite tạm, API 8001/web 3001: tạo mùa vụ; ghi gieo/tưới/phân/thuốc; lên lịch rồi hoàn tất bằng nhật ký; refresh vẫn còn dữ liệu; thu hoạch lô 100 kg; chặn 101 kg; gửi 60 kg và còn 40 kg; đăng xuất/đăng nhập Packer để tiếp nhận, đóng gói; đổi sang QA phê duyệt; mở passport công khai thấy mùa vụ và nhật ký gốc. Kiểm tra required fields và console error (không có lỗi).
- Kiểm tra bố cục mùa vụ/lịch ở viewport **390×844**. Chưa kiểm tra trên thiết bị vật lý hay mọi trình duyệt; không gọi đây là kiểm thử đổi thiết bị thật. Các form ít dùng và upload đã kiểm thử API, không khẳng định đã bấm mọi nút trên mọi thiết bị.

## Chạy lại kiểm tra giao diện tách riêng

```powershell
cd backend
.\.venv\Scripts\python tests/ui_server.py
```

Script tự tạo DB tạm, kiểm tra đường dẫn SQLite trước seed, dùng cookie riêng và chỉ bind 127.0.0.1:8001. Không dùng migration URL hoặc storage/chain/model của `.env`.

Terminal khác tại root:

```powershell
$env:NEXT_PUBLIC_API_URL='http://127.0.0.1:8001'
$env:FARMCHAIN_DIST_DIR='.next-farmer-check'
node node_modules/next/dist/bin/next dev --hostname 127.0.0.1 --port 3001
```

Dừng hai terminal sau khi kiểm tra. Không dùng dữ liệu demo này làm hồ sơ sản xuất. Cây nhập mới muốn đi tới QA/QR cần Admin cấu hình checklist và sản phẩm/GTIN hợp lệ; thiếu cấu hình thì API chặn, không tự phê duyệt.
