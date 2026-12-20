# Guided Onboarding — 04/12/2026

Cập nhật 05/12: Packer và QA dùng chung hướng dẫn cơ sở 8 bước theo [báo cáo tích hợp](FACILITY_INTEGRATION_20261205.md). Các số bước Packer/QA bên dưới là lịch sử trước tích hợp.

## Phạm vi

Hướng dẫn sử dụng trên giao diện hiện có, kèm Mầm Mơ mini, màn che và spotlight cho phần tử thật. Không thêm nghiệp vụ, endpoint, bảng, cột hoặc migration.

| Vai trò | Số bước | Luồng |
|---|---:|---|
| Farmer | 5 | Trang chủ → Vùng trồng → Mùa vụ → Thu hoạch → Mầm Mơ |
| Packer | 6 | Tổng quan → Tiếp nhận → Đóng gói → Form đóng gói → Quản lý lô thành phẩm → Mầm Mơ |
| QA | 4 | Tổng quan → Kiểm định → Hồ sơ chất lượng → Mầm Mơ |
| Admin | 6 | Tổng quan → Người dùng & tổ chức → Vùng trồng → Giám sát chuỗi → Quản trị hệ thống → Mầm Mơ |
| Customer | 2 | Quét QR hoặc nhập mã → Lịch sử truy xuất; Mầm Mơ mini đi kèm cả 2 bước |

Packer được rút từ 13 xuống đúng 6 bước, gồm một bước riêng cho form đóng gói thật; không tự nhập hay lưu form. Farmer được rút từ 14 xuống đúng 5 bước theo yêu cầu mới, chỉ giới thiệu các mục chính và Mầm Mơ; không còn bước form chi tiết hoặc phụ thuộc hồ sơ. Customer được rút từ 12 xuống đúng 2 bước theo yêu cầu mới. Không còn các bước hồ sơ, QA, Blockchain, phản hồi hoặc trợ lý riêng trong tour Customer. QA và Admin chỉ giới thiệu đúng các mục sidebar đang có và chatbot; không mở hồ sơ, form, sub-tab kỹ thuật hoặc thao tác phê duyệt.

## Hành vi

- Tự bắt đầu một lần trong phiên tab trình duyệt. Tải lại cùng tab không khởi động lại hướng dẫn đã đóng/hoàn thành. Phiên mới tự bắt đầu nếu chưa chọn bỏ qua.
- Quay lại, Tiếp theo, Hoàn thành, đóng tạm/Escape, Bỏ qua hướng dẫn và Xem lại hướng dẫn trong menu cài đặt.
- `sessionStorage` lưu tiến độ và bước cần tiếp tục; chỉ nút Bỏ qua ghi lựa chọn lâu dài vào `localStorage`. Khóa chứa ID tài khoản và role; khách chưa đăng nhập có khóa riêng. Phạm vi ghi nhớ là trình duyệt/thiết bị hiện tại, không đồng bộ giữa các thiết bị.
- Xem lại vẫn hoạt động sau khi đã bỏ qua và không tự xóa lựa chọn bỏ qua.
- Điều hướng, cuộn, mở các mục chi tiết và sidebar mobile; giữ nút thật có thể tương tác. Keyboard focus nằm trong caption và vùng được hướng dẫn.
- Nếu người dùng tự lưu/hủy form, tour tôn trọng hành động đó, không ép mở lại. Tiếp theo/Hoàn thành không submit form. Bấm Mầm Mơ ở bước cuối kết thúc tour và mở trợ lý hiện có.
- Khi thiếu dữ liệu/phân quyền, hướng dẫn vùng danh sách hoặc empty state; có thể tiếp tục các bước chi tiết khi mở đúng hồ sơ được phép truy cập. Không tạo hồ sơ minh họa trong database production.
- Customer mở QR/nhập mã sẽ vào hồ sơ ngay, không bị tour kéo về trang chủ. Mở đường dẫn hồ sơ trực tiếp không tự chạy tour. Cảnh báo cách ly/thu hồi thật vẫn hiển thị bình thường trong hồ sơ.
- Tiến độ QA 16 bước và Admin 12 bước đang chạy trở về 1/4 và 1/6; giữ trạng thái đã đóng, skip và replay riêng từng tài khoản.
- Tiến độ Packer 13 bước đang chạy trở về 1/6, giữ trạng thái đã đóng và khóa bỏ qua. Form đóng gói vẫn được giới thiệu khi chưa có nguyên liệu; cảnh báo và nút lưu bị khóa của form thật giữ nguyên.
- Tiến độ Farmer 14 bước đang chạy trở về 1/5, giữ trạng thái đã đóng và khóa bỏ qua riêng tài khoản.
- Tiến độ tour Customer 12 bước cũ được chuyển sang tour 2 bước, giữ trạng thái đã đóng và lựa chọn bỏ qua; tour đang chạy cũ bắt đầu lại ở bước 1/2. Tour Customer không cần gọi API hồ sơ sản phẩm.
- Caption VI/EN, theo theme hiện tại; tooltip tránh che spotlight, hỗ trợ màn hình 320px và landscape.

## Tính toàn vẹn

Controller hướng dẫn không gọi API và không cần hồ sơ nghiệp vụ. Trang được điều hướng vẫn tải dữ liệu theo quyền như bình thường; chỉ Packer có một bước mở form đóng gói hiện có. Các hành động do người dùng bấm trực tiếp vẫn tuân theo business logic, validation và quyền hiện có. Không thay đổi cấu hình AI, Blockchain, database hoặc hosting.

## Kiểm thử

Bộ kiểm thử luồng ban đầu dùng Next 3001 và SQLite tạm 8001; mọi fixture ghi nghiệp vụ đều kiểm tra database là SQLite. Các script short-tour mới chạy trên local 3000 và production, chỉ đọc dữ liệu và tạo phiên đăng nhập/audit; không sửa dữ liệu nghiệp vụ.

- `test-onboarding-ui.py`: kiểm thử ban đầu đủ 67 bước (trước khi rút Customer); script hiện đã cập nhật tổng 23 bước, điều hướng/tab, nút thật, mascot, desktop/mobile, replay/đóng/skip và điều hướng khi danh sách đang trống; không có business write.
- `test-onboarding-accessibility-ui.py`: VI/EN, dark, 320×568/390×844/740×390, keyboard và điều hướng sidebar, session/replay/account isolation, lỗi nhận diện người dùng và QR deep link.
- `test-onboarding-mobile-ui.py`: mobile drawer, form đóng gói thật; QA/Admin chỉ có các bước sidebar và chatbot, không tạo draft hay quyết định kiểm định.
- `test-onboarding-interaction-ui.py`: người dùng tự lưu/hủy form sau khi tour đã đóng; thao tác thủ công không bị tour mở lại.
- `test-onboarding-safety-ui.py`: bấm tạo vùng sau khi chọn tỉnh mở trình vẽ; hồ sơ thu hồi giữ cảnh báo thật, không có tour che hồ sơ; không có business write từ tour.
- Regression `test-simplified-ui.py`: luồng Farmer → Packer → QA → QR → Customer cùng phân quyền. `test-mobile-ui.py`: QR camera/ảnh bằng browser harness, mobile layout và trạng thái lỗi.
- `test-qa-admin-short-tour.py`: đã đạt trên local và production Vercel; QA 4 bước, Admin 6 bước; chỉ sidebar và chatbot, mobile/desktop, VI/EN, Back/Finish, launcher thật, migration tiến độ cũ, đóng/skip/replay; không mở form/hồ sơ hoặc ghi dữ liệu nghiệp vụ.
- `test-packer-short-tour.py`: đã đạt trên local và production Vercel; đúng 6 bước, một form đóng gói thật, mobile/desktop, VI/EN, chatbot, đóng/skip/replay và tiến độ cũ 13 bước; không tạo dữ liệu nghiệp vụ.
- `test-farmer-short-tour.py`: đã đạt trên local và production Vercel; đúng 5 bước, VI/EN, mobile/desktop, chuyển trang, Back/Finish, launcher chatbot thật; tiến độ cũ 14 bước được chuyển an toàn, giữ đóng/skip/replay; không tự mở form hoặc ghi dữ liệu.
- `test-customer-short-tour.py`: đúng 2 bước, mascot, VI/EN, mobile/desktop, Back/Finish, quét QR/nhập mã, tiến độ cũ, lựa chọn bỏ qua và QR deep link.
- TypeScript và i18n checks. Các bài test giao diện cũ chủ động bỏ qua onboarding để kiểm tra riêng nghiệp vụ.
- `test-onboarding-hosted.py`: cả 5 role trên hosting cùng Customer công khai đã đạt; tự mở, mascot, chuyển trang, đóng, replay và skip; không có JavaScript error hoặc business write từ tour.
- `test-vercel-link.py`: 7 nhóm kiểm tra hosting đạt, gồm 5 tài khoản demo, session bảo mật, RBAC, Mầm Mơ hiện có, mobile PWA, QR sai và offline.

Ảnh và kết quả chạy nằm tại `%LOCALAPPDATA%/FarmChain/onboarding-checks`. Chưa kiểm thử thủ công trên điện thoại vật lý; kiểm thử camera dùng browser harness, không phải camera thật của điện thoại.

## Tệp chính

- `lib/onboarding.ts`: cấu hình bước, caption VI/EN và chọn hồ sơ hợp lệ.
- `components/onboarding/guided-onboarding.tsx`: điều phối, điều hướng, spotlight, session và replay.
- `app/onboarding.css`: overlay, tooltip, theme và responsive.
- Các component nghiệp vụ chỉ bổ sung marker `data-tour`/vùng bọc; Customer bổ sung đồng bộ query/tab và nhận diện tài khoản cho tùy chọn hướng dẫn.

## Triển khai

- Production: https://farmchain-pi.vercel.app
- Deployment: `dpl_9y9wtL892s4NfiE6T7aXhBVGZ4Mx`, trạng thái READY.
- Frontend Vercel tiếp tục nối qua gateway/tunnel riêng đến API local và MySQL hiện có. Không đưa database hoặc backend lên Vercel, không seed dữ liệu kiểm thử vào MySQL.
