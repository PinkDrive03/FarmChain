# Customer Web & Mobile PWA — 03/12/2026

## Trải nghiệm

Điểm vào là `/trace`. Customer đăng nhập qua màn hình chung sẽ được chuyển tới đây, không thấy sidebar/bảng ERP. Web và mobile dùng cùng component, API, database và phiên đăng nhập; chế độ `auto`, `web`, `mobile` được lưu trên thiết bị. Mobile có bottom navigation, safe area, nút quét lớn và camera sau ưu tiên. Không có giỏ hàng hoặc thanh toán.

Trang chủ gồm nhập mã, quét QR, hướng dẫn ngắn và lịch sử. Lịch sử chỉ lưu mã/tên/thời điểm trên thiết bị, không lưu kết quả kiểm định hay trạng thái thu hồi; mỗi lần mở phải gọi lại API. Customer có thể đăng nhập tại trang truy xuất để theo dõi phản hồi của mình; không yêu cầu đăng nhập để đọc hồ sơ.

## Quét thật và nguồn dữ liệu

`QrScanner` gọi `navigator.mediaDevices.getUserMedia` (audio false, camera sau ưu tiên), vẽ frame vào canvas và giải mã bằng jsQR 1.4.0. Cùng bộ giải mã đọc ảnh PNG/JPEG/WebP trên thiết bị. Có xử lý từ chối quyền, không có camera, môi trường không an toàn, ảnh sai định dạng/kích thước và QR không đọc được. Dừng track khi thoát màn hình hoặc ứng dụng bị ẩn; không upload camera/image lên server để giải mã.

Mã/URL giải mã chỉ được chuyển thành mã tra cứu. Không tự điều hướng tới website bên ngoài hoặc tự tạo hồ sơ. API kiểm tra đúng QR trong database, trạng thái công bố và quyền public. Test giải mã PNG của canonical URI do quy trình Packer/QA tạo, rồi đối chiếu URI với hồ sơ thật trong database kiểm thử. Không tuyên bố đã thử webcam phần cứng từ việc test decoder này.

`/api/consumer/[...path]` là gateway cùng origin, chỉ cho phép các đường dẫn Customer/public/auth được liệt kê. Không cung cấp gateway Admin. Gateway dùng `FARMCHAIN_BACKEND_URL` (server), hoặc `NEXT_PUBLIC_API_URL`, mặc định API local. Điều này tránh việc điện thoại gọi `localhost:8000` trên chính điện thoại. File public trong storage có thể chuyển hướng tới URL HTTPS được backend cấp.

## Hộ chiếu sản phẩm

Projection public trong `passport.py` tiếp tục là nguồn duy nhất cho UI và trợ lý. Hiển thị toàn bộ vùng/đơn vị/mùa vụ và ngày thu hoạch của các lô gốc trong genealogy, không chỉ vùng đại diện của lô gộp. Ngày đóng gói, hạn dùng và quy cách lấy từ hồ sơ đóng gói. Không tự sinh hạn dùng, ảnh, chứng nhận hoặc kết quả xét nghiệm.

Ảnh sản phẩm chỉ lấy tài liệu image public được gắn `PRODUCT_IMAGE`/`PRODUCT_PHOTO`; nếu chưa có thì hiện thông báo thiếu ảnh. Không lấy ảnh kết quả xét nghiệm làm ảnh sản phẩm. File nội bộ không được tải qua API public. Vùng chưa công khai vị trí có polygon null; bản đồ chỉ vẽ polygon được phép. Hình ảnh vùng trồng hiện chưa có nguồn public riêng nên UI nói rõ chưa có thay vì dùng ảnh giả.

Timeline gồm các bước gieo trồng/chăm sóc/thu hoạch/tiếp nhận/đóng gói/kiểm định/QR, mở rộng các bản ghi thật, thời điểm và tổ chức. Bước không có dữ liệu công khai ghi rõ chưa có. Không suy diễn ngày gieo trồng từ ngày bắt đầu mùa vụ. Các sự kiện điều phối nội bộ không được đưa vào timeline public. Không công khai tên tài khoản, liên hệ, raw payload hoặc ghi chú nội bộ.

Kết quả QA, chứng nhận và trạng thái thu hồi tách biệt. Chứng nhận ghi nguồn, phạm vi và thời hạn; không tự cấp chứng nhận bên thứ ba. QR của lô bị thu hồi/cách ly còn đọc được và có cảnh báo nổi bật. Blockchain hiển thị trạng thái bằng chứng và thông tin giao dịch thật nếu có; phạm vi verifier là sự kiện gần nhất của lô, không được gọi là bảo đảm an toàn/toàn bộ khai báo ngoài thực tế. Sepolia ghi rõ là mạng thử nghiệm.

## Trợ lý

Tám câu hỏi nguồn gốc/đơn vị/ngày thu hoạch/công đoạn/kiểm định/chứng nhận/Blockchain/thu hồi được trả lời bằng phép đối chiếu trực tiếp projection public, có references. Source là `DATABASE_RETRIEVAL`, status `PUBLIC_RECORD_ANSWER`, không gắn nhãn là suy luận LLM. Câu hỏi khác dùng adapter AI hiện có với context public giới hạn; thiếu mô hình hoặc căn cứ thì `AI_UNAVAILABLE`, không tự bịa câu trả lời. API không cho AI thay đổi hồ sơ hay kết luận an toàn.

Hợp đồng fallback cũ chỉ trả `AI_UNAVAILABLE` cho câu hỏi thu hồi được nâng thành câu trả lời có căn cứ trực tiếp kể cả khi mô hình chưa cấu hình. Kiểm thử hồi quy được cập nhật để kiểm tra nội dung thu hồi và reference thực, không chỉ trạng thái unavailable.

## Phản hồi và bảo vệ quyền truy cập

Phản hồi gắn FK tới QR/lô thực tế. Nếu đăng nhập thì gắn người gửi; khách vãng lai nhận token ngẫu nhiên 256 bit. Database chỉ lưu SHA-256 của token. Mã được gửi qua POST để tra cứu, không nhúng vào URL. Người gửi giữ mã riêng; ứng dụng không lưu token vào lịch sử sản phẩm.

Admin/QA có inbox trong mục chất lượng/cách ly; QA chỉ xử lý phản hồi được giao tổ chức mình. Thay đổi có version/CAS, audit và `feedback_status_change` bất biến. Chỉ `public_response` trả cho người tiêu dùng; lý do nội bộ không trả qua receipt. Thông báo được gửi tới Admin và QA liên quan. Tài khoản khác không xem được phản hồi của người gửi qua API danh sách.

Migration cộng thêm các cột tracking/user/org/response/version và bảng lịch sử; không tạo database Customer mới. PostgreSQL RLS giới hạn theo người gửi, QA org hoặc digest tra cứu do backend đặt trong transaction. Notification public chỉ được tạo cho feedback mới trong transaction đó.

## PWA, offline và triển khai

Manifest có start URL/scope `/trace`, standalone và icon PNG 192/512/maskable. Service worker chỉ cache trang hướng dẫn offline và icon. Không cache API, hồ sơ, kết quả kiểm định, phản hồi, auth hoặc HTML hồ sơ sản phẩm. Mất mạng sẽ ẩn hộ chiếu đang mở và hiện thông báo không thể xác nhận trạng thái thu hồi hiện tại; truy cập mới khi offline dùng trang hướng dẫn. Khi online/focus quay lại sẽ truy vấn mới, có nút kiểm tra lại và thời điểm kiểm tra. Gateway/API đều trả no-store.

Camera/PWA trên điện thoại cần HTTPS (localhost chỉ dùng trực tiếp trên máy chạy). Để deploy phải đặt `FARMCHAIN_PUBLIC_BASE_URL` là origin HTTPS thật trước khi phát QR, `FARMCHAIN_FRONTEND_ORIGIN` đúng origin cho CSRF và backend URL có thể truy cập từ server Next. API/DB/storage vẫn theo kiến trúc triển khai hiện có. Không được hardcode địa chỉ localhost vào QR dùng trên điện thoại. iPhone cài bằng Chia sẻ → Thêm vào màn hình chính; trình duyệt hỗ trợ install prompt sẽ có nút cài khi đủ điều kiện.

Cấu hình được kiểm tra trong phiên này: public host `localhost`, chưa có HTTPS hosting. Công cụ browser không attach được webview, nên chưa kiểm thử trực quan, quyền camera phần cứng, cài PWA thực tế hoặc quét trên điện thoại. Đây là giới hạn xác minh, không được báo thành thử nghiệm thiết bị đã đạt.

## Backup và kiểm tra

Backup trước thay đổi: `.codex/backups/farmchain/before-customer-pwa-20261203-f094db74b51f43b8b1f75683dd47a04c.json` ngoài repository. Đối chiếu 168 dòng gốc ngoài bảng phiên/rate limit: 0 mất, 0 thay trường gốc. Schema dùng chung sau migration có 97 bảng; API có 130 operations. Test không seed sản phẩm vào MySQL.

Các bài test mới: real Farmer → Packer → QA → public QR, PNG QR decoding bằng jsQR, API public không đăng nhập, mã sai/chưa công bố, thu hồi vẫn truy xuất và cảnh báo, AI unavailable/direct evidence, feedback token hash/owner/inbox/public reply, ảnh public/private, lô gộp hai nguồn và policy polygon. `scripts/test-consumer.mjs` kiểm tra parser và service worker không cache API. PostgreSQL/PGlite bổ sung kiểm tra feedback RLS. Kết quả thực thi cuối ghi trong TEST_RESULTS.md.

Next.js 16.4.4 đang có cảnh báo security advisory của dependency hiện tại. Không tự đổi phiên bản framework trong đợt Customer; cần xử lý bản vá và kiểm thử tương thích trước production.
