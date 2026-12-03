# Quality Assurance Dashboard — 03/12/2026

## Phạm vi và audit

QA hiện là không gian quản lý kiểm định, dùng trực tiếp hồ sơ Farmer/Packer và database hiện tại. Giữ các luồng Farmer/Packer, không sửa `.env`, không nâng dependency hay seed dữ liệu nghiệp vụ vào MySQL. Trước migration đã backup riêng ngoài repository. Đối chiếu sau migration: **177 bản ghi cũ, 0 mất, 0 trường cũ khác biệt**, gồm 3 vùng trồng/2 mùa vụ. Đăng nhập/đăng xuất để mở dashboard cuối phiên tạo audit/session theo cơ chế xác thực bình thường, không phải thay đổi hồ sơ nghiệp vụ.

| Thiếu trước audit | Đã triển khai |
| --- | --- |
| Hàng đợi chỉ phê duyệt/từ chối | Request từ dossier version, ưu tiên, tiếp nhận/phân công, bản nháp và báo cáo ban hành |
| Chưa lưu mẫu/phương pháp/kết quả thực/ngưỡng/minh chứng | Mẫu nhiều chỉ tiêu, ngày lấy mẫu, quan sát thực tế, phương pháp/đơn vị/nguồn tiêu chuẩn, nhận xét, file private có checksum |
| Checklist chưa phân biệt tiêu chuẩn và tổ chức | Checklist theo cây, tiêu chuẩn, nguồn và đơn vị QA; chốt phiên bản khi tiếp nhận |
| Thiếu bản đính chính và vòng tái kiểm định sau duyệt | Báo cáo bất biến; correction link; lượt mới cho kết luận mới; giữ cách ly và QR trong lúc tái kiểm định lô đã đạt |
| Truy vết mới ở dạng danh sách | Đồ thị SVG tương tác, ngược/xuôi nhiều nguồn và nhiều đầu ra, mùa vụ/polygon thực |
| Chưa có vòng xử lý cảnh báo đầy đủ | Phân tích quy tắc có căn cứ, AI tóm tắt riêng, xác nhận/bác bỏ/yêu cầu xác minh thêm có người và thời điểm |
| Cách ly/thu hồi chưa có đề xuất vượt phạm vi | QA quyết định trong quyền; đề xuất nguồn/chuỗi ngoài quyền để Admin xử lý; đồng bộ qua genealogy |

## Điều hướng và hồ sơ

| Sidebar | Route | Mục đích |
| --- | --- | --- |
| Tổng quan | `/dashboard/tong-quan` | Request chưa nhận/đang kiểm định, chờ bổ sung, lô bị khóa; CTA bước tiếp theo |
| Yêu cầu kiểm định | `/dashboard/yeu-cau-kiem-dinh` | Mã lô, crop, kg/đơn vị, đóng gói, Packer gửi, thời điểm, ưu tiên, người phụ trách và trạng thái |
| Kiểm định & đánh giá | `/dashboard/kiem-duyet` | Hồ sơ 8 tab, tiếp nhận, mẫu/nháp, ban hành, kết quả lịch sử và checklist |
| Truy vết nguồn gốc | `/dashboard/truy-vet-nguon-goc` | Đồ thị lô, truy ngược và truy xuôi, nguồn/mùa vụ/polygon |
| Cảnh báo AI | `/dashboard/canh-bao-ai` | Chạy quy tắc, tóm tắt AI tùy cấu hình, xử lý cảnh báo có căn cứ |
| Chứng nhận | `/dashboard/chung-nhan` | Tách báo cáo nội bộ khỏi chứng nhận bên ngoài có tài liệu gốc |
| Cách ly & thu hồi | `/dashboard/cach-ly-thu-hoi` | Đối chiếu phạm vi ảnh hưởng, đề xuất/thực hiện và lịch sử quyết định |
| Lịch sử hoạt động | `/dashboard/nhat-ky` | Audit đơn vị, tìm kiếm/phân trang tối đa 500 mục |

8 tab hồ sơ: Tổng quan; Nguồn gốc vùng trồng; Nhật ký canh tác; Lịch sử thu hoạch; Tiếp nhận và đóng gói; Kết quả kiểm định; AI Risk Analysis; Blockchain Verification. Dữ liệu đọc từ quan hệ đã có, không yêu cầu nhập lại nguồn Farmer/Packer. Polygon SVG là ranh giới WGS84 đã lưu, không phải vùng minh họa. Đồ thị ghi khối lượng phân bổ từ BatchEdge; click node để đổi điểm bắt đầu và tìm các thành phẩm chung nguồn. QA được đọc chuỗi liên quan để truy vết; quyền sửa kho/kết luận không mở rộng theo quyền đọc này.

Giữ design system Farmer, bảng dữ liệu/toolbar/trạng thái, góc nhỏ, không thêm gradient trang trí. Các route QA cũ `/dashboard/ho-so-qa` và `/dashboard/vung-trong` được ánh xạ sang trang mới, không thêm tab trùng chức năng. Admin có mục Cách ly & thu hồi để xử lý đề xuất. UI refresh sau mutation, khi focus và định kỳ 20 giây; không gọi đây là push realtime.

## Yêu cầu, phân công và kiểm định

Packer gửi QA tạo `qa_inspection` trong cùng transaction với dossier version và sự kiện QA_SUBMITTED. Mỗi dossier version chỉ có một request. Hàng đợi legacy được suy ra từ version thực; record được tạo khi tiếp nhận, không tạo data mock khi đọc GET.

QA trong tổ chức được giao tiếp nhận và phân công một QA đang hoạt động cùng tổ chức. Sau khi phân công, chỉ người phụ trách hoặc Admin được phân công lại; chỉ người được phân công được sửa nháp và ban hành. Admin không thay người QA ban hành kết quả. Có CAS/version, row lock, kiểm tra dossier hiện hành và idempotency ở các lệnh tạo quyết định.

Checklist có tên/nguồn tiêu chuẩn, crop, đơn vị QA, version và các chỉ tiêu. Phân biệt đánh giá hồ sơ/ngoại quan với đo kiểm/xét nghiệm. Chỉ tiêu đo bắt buộc khai báo phương pháp, ngưỡng, đơn vị từ nguồn do người có quyền nhập. Không có ngưỡng an toàn thực phẩm do hệ thống tự sinh. Tạo version mới không thay checklist đã chốt ở hồ sơ cũ; báo cáo còn giữ snapshot tiêu chuẩn để đối chiếu.

Nháp cho phép thiếu thông tin trong lúc làm việc. Trước phê duyệt/từ chối cần mã mẫu, ngày lấy mẫu, kết quả thực tế, phương pháp và đánh giá từng chỉ tiêu bắt buộc. Chặn mẫu trùng, ngày tương lai/trước thu hoạch, tiêu chí không thuộc checklist, ngưỡng hoặc đơn vị khác cấu hình. Chỉ tiêu đo cần tài liệu kết quả đã liên kết với lô/nguồn. Chỉ tiêu tùy chọn không áp dụng cần lý do. Không tự so sánh một con số với ngưỡng tự đặt rồi kết luận PASS; QA phải tự đánh giá theo tiêu chuẩn thực.

Minh chứng PDF/ảnh dùng file service hiện có: xác minh MIME/nội dung, private theo scope, checksum. Snapshot kết quả lưu các file IDs/checksum, không biến tài liệu được tải lên thành chứng nhận đã được tổ chức phát hành xác thực độc lập.

## Ban hành, bổ sung, tái kiểm định và đính chính

- **APPROVED/REJECTED:** tạo QAReview/QACheckResult có dữ liệu mẫu và báo cáo `qa_inspection_report` bất biến; người thực hiện, thời điểm, căn cứ và source version. Packer nhận cả trạng thái và bảng kết quả/đính chính, không được sửa kết quả QA.
- **SUPPLEMENT:** tạo yêu cầu đến Packer; bình thường chuyển QA_SUPPLEMENT, đóng lượt cũ, chờ trả lời rồi Packer gửi version mới để tái kiểm định.
- **RETEST:** tạo dossier version và request mới, không ghi đè mẫu/kết quả cũ. Sau kết quả không đạt có CTA mở lượt mới.
- **Tái kiểm định lô đã đạt:** chuyển lô thành phẩm sang QUARANTINED và gắn hold với lượt kiểm định mới. QR cũ vẫn mở với cảnh báo, xuất kho/QR thương mại bị khóa. Người QA tiếp nhận, lập mẫu và kiểm định lại trong trạng thái cách ly. Kết quả không đạt giữ cách ly. Kết quả đạt chỉ mở hold của chính lượt này khi QA xác nhận rõ thao tác mở khóa; không mở recall hoặc hold từ nguồn nguyên liệu. Giữ nguyên mã/record QR đã có. Có thể yêu cầu Packer bổ sung trong lúc cách ly: giữ lượt nháp/hold, Packer trả lời và QA không được phê duyệt khi còn yêu cầu OPEN.
- **AMENDMENT:** tạo bản đính chính có liên kết báo cáo gốc và lý do; không sửa số đo/kết luận âm thầm. Muốn thay kết luận/số liệu phải qua lượt tái kiểm định. Báo cáo có thể tải HTML để lưu/in theo nhu cầu, ghi rõ là kết quả nội bộ.

API `/api/lots/{id}/qa-review` cũ được giữ cho đánh giá hồ sơ nhằm tương thích Farmer/Packer/legacy clients. Kết quả được ghi rõ `COMPAT_DOCUMENT_REVIEW`, không bịa mẫu/số đo. Khi request đã được tiếp nhận thành nháp chi tiết, API cũ bị chặn; checklist có MEASUREMENT cũng không được duyệt qua API hồ sơ cũ. Nhờ vậy không âm thầm chuyển kết quả đánh giá hồ sơ lịch sử thành kết quả xét nghiệm.

## AI, chứng nhận và cách ly/thu hồi

`qa-rules-v1` đối chiếu nguồn thật: thiếu nhật ký/tài liệu, hoạt động sau thu hoạch, receipt/stock/processing, nguồn bị khóa, hết hạn và mâu thuẫn mass balance. Chỉ đối chiếu khoảng cách ly thuốc khi có số ngày và nguồn nhãn/tài liệu được khai báo; tính theo ngày Việt Nam. Nguồn khai báo vẫn cần QA xác minh, không tự coi là tài liệu đã được kiểm chứng. Thiếu nguồn thì cảnh báo thiếu dữ liệu, không ước lượng số ngày. Mỗi alert có record IDs và link về phần hồ sơ liên quan. QA xác nhận, bác bỏ hoặc yêu cầu xác minh thêm kèm note/actor/timestamp; lịch sử được audit và sự kiện hóa.

AI tóm tắt sử dụng adapter hiện có, dữ liệu giới hạn về nguồn, hoạt động/ngày, phiếu nhận và mẻ. Không gửi raw chứng từ hay ghi chú cá nhân vào context Packer/QA summary. Thiếu model trả AI_UNAVAILABLE, quy tắc vẫn hoạt động. AI không ký quyết định, cấp chứng nhận hoặc kết luận sản phẩm an toàn.

Trang Chứng nhận tách **kết quả nội bộ** khỏi **chứng nhận bên ngoài**. Ghi số, loại, tổ chức cấp, scope, ngày cấp/hiệu lực/hết hạn và tài liệu gốc gắn đúng lô. Chứng nhận được ghi nhận private, không tự công khai, không tự tạo VietGAP/GlobalG.A.P. Public certificate projection chỉ lấy dữ liệu được công khai trong đúng phạm vi lô/tổ chức nguồn.

QA thực hiện cách ly/thu hồi khi toàn bộ phạm vi nằm trong quyền quyết định của đơn vị. Với nguồn/chuỗi ngoài quyền, tạo đề xuất bất biến để Admin xử lý. Admin xem được đề xuất và thực hiện cascade qua BatchEdge; lưu các lô ảnh hưởng và đơn vị đã nhận hàng từ dispatch. Đồng bộ trạng thái/audit/notification/outbox tới các vai trò liên quan. Customer QR tiếp tục mở, có cảnh báo rõ, không xóa hồ sơ. Kết quả tái kiểm định không thể tự đảo ngược nguồn đã thu hồi.

## Database, API và Blockchain

Schema từ 89 lên **91 bảng/192 foreign key**, thêm 2 bảng QA case/report; bổ sung định nghĩa tiêu chí, quan sát mẫu, phạm vi chứng nhận và dấu thời gian review alert. Reuse dossier/QAReview/check results, files, BatchEdge, Recall/stock/outbox. Triggers bảo vệ report và chứng nhận append-only; FK, transaction/CAS và scoped API. PostgreSQL RLS cho case/report/checklist/certificates/audit, đọc ancestry và forward trace; giữ quyền cập nhật stock theo tổ chức đang giữ hoặc QA được giao. MySQL dùng API scope cùng FK/trigger, không được gọi là PostgreSQL RLS.

Thêm 15 operations (tổng **106**) trong `/api/qa`: workspace, dossier, trace; accept, draft, decisions, retest, amendments; containment; cấu hình checklist; danh sách/ghi nhận/tải chứng nhận; risk analysis và summary. Schema chi tiết trong [OpenAPI](openapi.json).

Sự kiện tiếp nhận/phân công, quyết định, bổ sung, tái kiểm định, đính chính, cách ly/thu hồi/mở hold và QR cập nhật dùng event/outbox architecture hiện có. Snapshot quyết định chứa report/case/dossier IDs, mẫu, checklist, quan sát và checksum minh chứng; chain chỉ lưu commitment/hash. Blockchain verification được trình bày riêng với kết luận chất lượng. Có test ký transaction thật và verify commitment báo cáo/đính chính trên Ganache EVM local, không tạo Blockchain giả.

## Kiểm thử thực tế

- **40 tests backend**, gồm 33 bài trước và 7 bài QA/EVM bổ sung; hồi quy Farmer/Packer, luồng nháp/phê duyệt/từ chối/bổ sung/tái kiểm định/đính chính/cách ly/thu hồi, stale version, idempotency, cùng/khác tổ chức và người được phân công.
- **36 PostgreSQL/PGlite checks**, 91 bảng, security cài lặp; scope case/report, Packer không sửa nháp, người ngoài không thấy case, report không sửa được kể cả migration owner.
- 4 tests EVM local: thêm kiểm chứng commitment báo cáo có mẫu và bản đính chính; receipt/transaction/hash thật. Chưa có Sepolia.
- Trình duyệt IAB trên `127.0.0.1:3001` và API `:8001`, database SQLite tạm: Packer gửi 2 thành phẩm 14/10 kg từ 24 kg nguồn qua API; QA thao tác UI tiếp nhận/ưu tiên/phân công, nhập mẫu UI-QA-SAMPLE-01, ngày và 3 chỉ tiêu hồ sơ; lưu/reload đủ dữ liệu; ban hành, tải báo cáo HTML, đính chính, kiểm tra trạng thái Blockchain chưa neo. Đồ thị truy xuôi tìm đủ hai thành phẩm. Đăng nhập Packer thấy kết quả và bản đính chính, mở QR đúng passport Customer. Console không có error cuối luồng. Ngày được thao tác bằng điều khiển date native của browser, không sửa React state qua script.
- Luồng tái kiểm định lô đã đạt/cách ly được kiểm thử API gồm kết quả FAIL vẫn giữ hold, bổ sung chưa trả lời chặn duyệt, PASS cần xác nhận mở hold, QR giữ nguyên và nguồn bị recall không thể mở khóa.
- Typecheck/build, Ruff lỗi F và compileall đạt; DDL/security/ERD/relationships/OpenAPI xuất lại. Chi tiết [TEST_RESULTS.md](TEST_RESULTS.md).

## Giới hạn rõ ràng

Chưa xác minh Sepolia, Gemini/local model thật, Supabase TCP/Storage/project thật hoặc triển khai cloud. PGlite không thay thế kiểm thử Supabase/Supavisor; EVM local không được gọi là Sepolia. Chưa kiểm tra camera/máy in/thiết bị di động. Không có chuẩn an toàn thực phẩm có nguồn được cung cấp để tự cấu hình vào database chính; QA phải nhập tài liệu áp dụng thực tế. Không có kết quả xét nghiệm hay chứng nhận bên thứ ba được giả tạo trong dữ liệu người dùng.

Workspace tải tập lot/request/report trong scope rồi phân trang UI; audit/alerts giới hạn 500. Chưa benchmark tải WMS/QMS lớn. Chỉ release hold được tạo riêng cho tái kiểm định lô thành phẩm; hold/recall ngoài quy trình này không có thao tác tự giải phóng. Next.js 16.4.4 vẫn có cảnh báo bảo mật từ trước; build retry thành công không có nghĩa đã sửa lỗ hổng, dependency chưa nâng trong đợt QA.
