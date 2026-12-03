# Packer Dashboard — 03/12/2026

## Phạm vi và kết quả audit

Đợt này thực hiện yêu cầu Packer mới nhất, thay cho ràng buộc giữ nguyên frontend ở đợt backend ngày 02/12. Giữ design system và nghiệp vụ Farmer đã hoàn thiện. Không xóa hay seed lại dữ liệu MySQL; trước khi migrate đã tạo backup riêng ngoài repository. Đối chiếu sau thay đổi: **176 bản ghi cũ, 0 mất, 0 trường cũ khác biệt**. Có 3 vùng trồng và 2 mùa vụ được giữ nguyên. Các bản ghi thử nghiệm nằm trong SQLite tạm.

| Vấn đề trước audit | Thay đổi |
| --- | --- |
| Tiếp nhận và đóng gói nằm chung hàng đợi, thiếu bước kho/QA rõ ràng | 9 trang theo nghiệp vụ, bảng dữ liệu, tìm kiếm/lọc/trang, trạng thái và CTA bước tiếp theo |
| Nhận thiếu chưa phân biệt trả lại với hao hụt | Phiếu nhận lưu dự kiến, thực nhận, trả lại, hao hụt và lý do; đồng bộ phần còn lại phía Farmer |
| Thiếu thao tác quản lý kho theo lô | Vị trí, phân hạng, lượng ban đầu/khả dụng/đã dùng, điều chỉnh có quyền và audit |
| Tách/gộp một số trường hợp đơn giản, thành phẩm chưa có đầy đủ quy cách | Biến đổi N:M, phân loại trước đóng gói, đơn vị tịnh/số đơn vị, phụ phẩm/hao hụt, hạn dùng có căn cứ và người phụ trách |
| Thiếu bước gửi QA riêng và vòng bổ sung/tái kiểm định | Thành phẩm PACKAGED chưa gửi, QA_PENDING/REVIEWING/SUPPLEMENT/RETEST_PENDING, checklist do QA chọn từng tiêu chí |
| Nguồn nhiều nông hộ có thể không đọc đủ qua PostgreSQL RLS | Quyền đọc tổ tiên theo bàn giao/phả hệ, tách quyền sửa stock khỏi quyền đọc nguồn |
| Thiếu nội dung cụ thể của giao dịch trong outbox | Hash snapshot gồm khối lượng nhận/trả/loss, inputs và phân bổ, quy cách, version QA, phiếu xuất và thời điểm |
| Số liệu/CTA cũ không phù hợp dữ liệu lịch sử | Hiển thị chênh lệch phiếu cũ suy ra từ giá trị gốc; không tạo lịch sử hay cho CTA tái kiểm định mới trên lô legacy không hỗ trợ |

## Chín trang riêng

| Sidebar | Route | Mục đích và CTA |
| --- | --- | --- |
| Tổng quan | `/dashboard/tong-quan` | Số liệu thực, các bước còn chờ, nguyên liệu theo ngày nhập; chuyển đến bàn giao/phân loại/QR |
| Tiếp nhận & thu mua | `/dashboard/tiep-nhan-dong-goi` | Yêu cầu database từ Farmer, nguồn/mùa vụ/ngày thu hoạch/nhật ký/chứng từ/Blockchain; nhận toàn bộ, một phần hoặc từ chối |
| Kho nguyên liệu | `/dashboard/kho-nguyen-lieu` | Tồn theo lô, phân hạng/vị trí, hư hỏng/hao hụt/kiểm kê có lý do |
| Phân loại & đóng gói | `/dashboard/dong-goi` | Chọn lô, tách/gộp RAW hoặc đóng FINISHED N:M; đối chiếu mass balance trước xác nhận |
| Kiểm định chất lượng | `/dashboard/kiem-dinh-chat-luong` | Gửi QA, hồ sơ/kết quả/version và phản hồi yêu cầu bổ sung, gửi lại QA |
| Kho thành phẩm | `/dashboard/kho-thanh-pham` | Hai bảng riêng: đủ điều kiện và chưa đủ điều kiện; giữ lô cách ly/thu hồi/hết hạn trong nhóm bị khóa |
| QR & xuất kho | `/dashboard/qr-xuat-kho` | Phát hành/xem trước/tải SVG/in nhãn, mở đúng passport, phiếu xuất có người nhận/khối lượng/số đơn vị/thời điểm |
| Cảnh báo AI | `/dashboard/canh-bao-ai` | Quy tắc có bằng chứng và tổng hợp AI tùy cấu hình; phân biệt nguồn phân tích |
| Lịch sử hoạt động | `/dashboard/nhat-ky` | Audit theo cơ sở, tìm/lọc/phân trang, tối đa 500 mục gần nhất được công bố |

Các trang tải database theo tài khoản, hủy request cũ khi đổi tài khoản và refresh sau mutation. Refresh định kỳ 20 giây khi đang hiển thị và khi focus lại. Không tuyên bố realtime push/SSE. Giao diện dùng bảng WMS, toolbar, form theo bước và token/style Farmer hiện có.

## Luồng nghiệp vụ và kiểm soát

Farmer tạo Harvest Batch → yêu cầu bàn giao từng phần → Packer xác nhận → Receiving Record → kho nguyên liệu → phân loại → tách/gộp hoặc đóng gói → thành phẩm chưa gửi QA → gửi hồ sơ → QA kiểm định → đạt/không đạt/bổ sung/cách ly → QR/xuất kho khi đủ điều kiện.

- Yêu cầu bàn giao chưa xác nhận chỉ là reservation ở Farmer, không trở thành tồn Packer. Nhận ít hơn dự kiến phải ghi nhận phần chênh lệch. `RETURN` trả phần chưa nhận vào lượng có thể bàn giao tiếp của Farmer; `LOSS` ghi hao hụt; luồng API cũ chưa giải trình giữ nhãn `UNEXPLAINED`, không tự tạo trả hàng. Lý do từ chối/phản hồi hiển thị lại phía Farmer. Luồng legacy bàn giao nguyên lô không có `source_lot_id` không được tự suy diễn RETURN; API hướng dẫn tạo bàn giao từng phần mới.
- Nguyên liệu chỉ dùng sau khi nhận; FINISHED yêu cầu tất cả inputs đã phân loại, cùng loại cây và phân hạng tương thích. Mỗi lô giữ nguồn riêng. Tồn không âm và không dùng quá khả dụng; phần chưa chọn tiếp tục ở kho.
- `input sử dụng = tổng output + phụ phẩm + hao hụt`. Toàn bộ tồn trước xử lý = lượng sử dụng + phần còn lại. FINISHED còn phải có `output kg = đơn vị tịnh kg × số đơn vị`. Dùng Decimal chính xác 3 chữ số, không dùng số thực nhị phân để quyết định cân bằng. Phụ phẩm ghi nhận lượng/cách xử lý, không tự trở thành hàng đạt trong kho.
- Một input tạo nhiều outputs và nhiều inputs tạo nhiều outputs; BatchEdge giữ quan hệ N:M. Phần đóng góp cạnh phân bổ tỷ lệ bằng số nguyên gram, có tên phương pháp; đây là phân bổ sổ sách từ hồ sơ mẻ. Xem được mọi Harvest Batch tổ tiên, vùng, mùa vụ, nông hộ, nhật ký và chứng từ riêng tư đã liên kết. Không lấy một vùng đại diện để thay thế danh sách nguồn nhiều vùng.
- Thông tin đóng gói gồm quy cách, đơn vị tịnh, số đơn vị, thời điểm có múi giờ, phân hạng, kho, người phụ trách. Ngày đóng gói không trước thu hoạch/nhập kho và không ở tương lai. Hạn dùng tùy chọn cần căn cứ nhập tay; hệ thống không tự suy đoán hạn dùng nông sản. Quy cách/phân hạng thành phẩm chốt khi tạo mẻ; endpoint phân loại chỉ sửa nguyên liệu đã nhận.
- Điều chỉnh giảm chỉ khi trạng thái cho phép, có loại/lý do, before/delta/after và audit. Packer không tự tăng tồn. Admin chỉ sửa tăng trước QA, tối đa lượng nguồn chưa dùng/chưa xuất; không dùng kiểm kê để tạo thêm nguồn hàng. Phiếu receipt, transformation/details và incidents được bảo vệ append-only ở DB.
- Gửi QA tạo version hồ sơ bất biến; QA nhận nguồn, nhật ký, phiếu nhận, mẻ đóng gói và phả hệ. Packer không được gọi API duyệt kết quả. QA có thể bắt đầu kiểm định hoặc yêu cầu bổ sung. Packer phải trả lời đủ yêu cầu OPEN trước khi gửi tái kiểm định. Kết quả trước vẫn giữ nguyên; bản gửi lại có version mới.
- Lô mới FINISHED yêu cầu QA đánh giá đúng từng tiêu chí, không tự điền PASS. Chỉ APPROVED, nguồn không bị cách ly/thu hồi và chưa quá hạn theo hồ sơ mới được phát hành QR. Xuất kho còn yêu cầu QR active, đang giữ lô, có đơn vị nhận khác cơ sở xuất và còn đủ tồn; xuất theo số đơn vị nguyên. Ghi phiếu xuất/thời điểm thực/số đơn vị và audit trong cùng transaction. Thu hồi nguồn lan đến hậu duệ; mọi hành động thương mại tiếp tục kiểm tra trạng thái nguồn phía server.
- Giữ tương thích lô/quy trình cũ với nhãn riêng, không tự tạo quy cách/QA criteria/biên bản lịch sử. QA phê duyệt tiếp tục cơ chế tạo QR hiện có, cùng kiểm soát nguồn/hạn dùng. Sự kiện chưa neo chain hiển thị `NOT_ANCHORED`; QR có thể có `ACTIVE_UNANCHORED` theo kiến trúc hiện tại, không được ghi là đã xác nhận Blockchain.

## Database, API và tích hợp

Tái sử dụng 89 bảng/178 FK, không tạo database hay bảng stock riêng. `harvest_lot.available_kg` là stock hiện hành; lot_handover/receipt, transformation/details, BatchEdge, lot_incident và stock_dispatch là chứng từ liên quan. Chỉ bổ sung cột cần thiết trong extensions/migration. Toàn bộ endpoint ghi dùng scope role/org, transaction, row lock/CAS/version. Các lệnh nhận/từ chối, điều chỉnh, biến đổi, gửi QA và xuất kho hỗ trợ idempotency theo fingerprint tài khoản/method/path/body; storage/start-inspection dùng version để chặn áp dụng lặp.

7 API mới:

- `GET /api/packer/workspace`
- `GET /api/lots/{id}/workflow-details`
- `PATCH /api/packer/lots/{id}/storage`
- `POST /api/packer/lots/{id}/stock-adjustments`
- `POST /api/packer/lots/{id}/submit-qa`
- `POST /api/qa/lots/{id}/start-inspection`
- `POST /api/packer/summary`

Mở rộng receive/reject/transform/QA/supplements/QR/dispatch trên API hiện tại; chi tiết schema trong OpenAPI, hiện có 91 operations. PostgreSQL RLS cho phép đọc tổ tiên cần thiết nhưng không cho Packer/QA sửa tồn kho Farmer chỉ vì được xem nguồn. MySQL sử dụng scope API, FK, optimistic locking và trigger bảo vệ; không gọi đó là PostgreSQL RLS.

Farmer giữ nguyên route, form vùng trồng, mùa vụ, lịch, nhật ký và thu hoạch. Tích hợp thêm returnedKg/lý do phản hồi trong bàn giao. QA thêm bảng nguồn và điều khiển cần thiết cho lô FINISHED; Customer passport thêm quy cách/số đơn vị/ngày đóng gói. Giữ nguyên `.env`, dependency, thiết kế Farmer và credentials.

## AI và Blockchain

Quy tắc `packer-rules-v1` dùng receipt/stock/nguồn/mẻ thực: chênh lệch nhận, thiếu nhật ký, nguồn bị khóa, tổng dùng mâu thuẫn và hết hạn. Hao hụt xử lý trên 10% là **ngưỡng rà soát vận hành**, không là chuẩn khoa học/chứng nhận chất lượng. Validation tồn kho/cân bằng/chống dùng trùng là chặn đồng bộ theo quy tắc, không gắn nhãn AI.

Tổng hợp AI gọi adapter hiện có với tối đa 100 lô thuộc cơ sở, khối lượng/trạng thái/ngày/hạn dùng/rule codes và references. Không gửi nguyên văn chứng từ riêng tư, ghi chú cá nhân hoặc PII; không tự kết luận chất lượng. Thiếu key/model trả AI_UNAVAILABLE với dữ liệu quy tắc vẫn hoạt động. Không tạo cảnh báo ngẫu nhiên. Chưa gọi model Gemini thực trong cấu hình hiện tại.

Tiếp nhận, biến đổi/đóng gói, phân loại, điều chỉnh, gửi QA, kiểm định và xuất kho ghi event/outbox ở transaction hiện tại. Hash snapshot có số liệu và IDs cụ thể, sử dụng canonical FC-C14N-1, Solidity/worker/retry/receipt/verify hiện có. 3 test EVM local dùng transaction ký thật, gồm test Packer neo và verify facts nhận/trả, mass balance và version QA. Không tạo Blockchain mô phỏng để hiển thị thành công; chưa có transaction Sepolia trong phiên này.

## Kiểm thử và giới hạn

**33 backend tests passed**, gồm hồi quy Farmer, **29 PostgreSQL/PGlite checks passed**, `pnpm check`, `pnpm build`, Ruff F, compileall đạt. DDL/ERD/OpenAPI được xuất lại. Chi tiết [TEST_RESULTS.md](TEST_RESULTS.md).

Đã thao tác trình duyệt trên database tạm từ nhận một phần, phân loại, đóng gói, gửi QA, đổi vai trò QA để kiểm định/checklist/phê duyệt, trở lại Packer tải SVG, mở passport đúng mã và xuất kho. Ví dụ thật của phiên thử: 100 dự kiến → 80 nhận/20 trả; 80 tồn → dùng 60 → 50 thành phẩm + 5 phụ phẩm + 5 hao hụt, còn 20 nguyên liệu; xuất 10/50 túi → còn 40 kg thành phẩm. Server test đã dừng, không ghi những lô này vào MySQL người dùng.

Cuối phiên đã mở sẵn dashboard chính `http://localhost:3000/dashboard/tong-quan` bằng tài khoản Packer hiện có. Database MySQL hiện chưa có lô thu hoạch/bàn giao nên màn hình kho hiển thị rỗng đúng dữ liệu, kèm hướng dẫn Farmer gửi bàn giao. Thao tác đăng nhập/đăng xuất này tạo/xóa session và thêm audit xác thực theo cơ chế bình thường; số đối chiếu 176 bản ghi ở trên được chụp ngay sau migration, trước bước chuyển tài khoản để mở dashboard. Không thêm lô/hàng tồn thử vào database chính.

Không tìm thấy bộ FR/NFR nghiệp vụ gốc riêng xác định đơn giá, hợp đồng/mua bán hay trạng thái thanh toán. Theo điều kiện trong yêu cầu, đợt này quản lý tiếp nhận/bàn giao và kho; chưa tạo sổ công nợ hoặc thanh toán thực tế. Có thể bổ sung khi có quy tắc thu mua và tiền tệ được xác định. Không có deployment cloud, test thiết bị camera/máy in, Supabase project/Storage thật hoặc model thật. PostgreSQL thử bằng PGlite, không thay thế test Supabase TCP/Supavisor. Workspace endpoint còn tải tập lot trong scope rồi phân trang UI; audit trả 500 mục, AI 100 lô. Chưa benchmark WMS tải lớn hay kiểm chứng thiết bị di động trong đợt Packer.

Next.js 16.4.4 có cảnh báo bảo mật tồn tại từ đợt trước. Build retry exit 0 không có nghĩa lỗ hổng đã được sửa; dependency chưa được nâng trong phạm vi Packer.
