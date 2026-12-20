# Tích hợp cơ sở thu mua & đóng gói — 05/12/2026

Yêu cầu mới hợp nhất hai dashboard Packer/QA. Đây là cấu trúc hiện hành, thay cho số trang riêng trong các báo cáo 03–04/12.

## Giao diện và luồng

- Đăng nhập có 4 lựa chọn: Farmer, Cơ sở thu mua & đóng gói, Admin, Customer. Tài khoản QA cũ vẫn đăng nhập bằng email; không xóa tài khoản hoặc hồ sơ.
- Sidebar cơ sở gồm Tổng quan, Tiếp nhận, Kiểm định, Đóng gói, Quản lý lô thành phẩm. Kiểm định gồm Đầu vào, Thành phẩm, Hồ sơ chất lượng; tái sử dụng editor/checklist, chứng nhận, chứng từ, phả hệ và xử lý thu hồi hiện có.
- Tiếp nhận tạo hồ sơ kiểm định đầu vào trong cùng transaction. Không phát sinh tồn trước khi xác nhận cân. Đóng gói, tách/gộp và API đóng gói cũ đều chặn nguyên liệu chưa đạt; nguồn dẫn xuất kế thừa kết quả từ tất cả nguồn cha. Không thay kết quả đầu vào bằng trạng thái phê duyệt thương mại và không cấp QR cho nguyên liệu.
- Thành phẩm kế thừa nguồn, quy cách, khối lượng; chuyển kiểm định tại cùng cơ sở. Giữ tương thích các hồ sơ trước đây được gửi đơn vị QA khác, không tự chuyển hoặc tự duyệt chúng. Thành phẩm đủ điều kiện mới được QR/xuất; thu hồi vẫn giữ truy xuất công khai và khóa xuất hàng.
- Hướng dẫn cơ sở có 8 bước theo yêu cầu, dùng các nút/sub-tab thật, Mầm Mơ mini và hiệu ứng chuyển động hiện tại. Đăng nhập lại khởi động lượt mới; lựa chọn bỏ qua được giữ theo tài khoản. Mobile, VI/EN, dark/light và reduced motion được giữ.

## Quyền và dữ liệu

PACKER/QA vẫn là hai quyền backend. `user_role_assignment` bổ sung quyền theo tài khoản + role + tổ chức, có FK, trạng thái và người cấp. Chỉ Admin được cấp/thu hồi qua giao diện người dùng hoặc API. Đổi tổ chức/role chính thu hồi quyền bổ sung và phiên đăng nhập; không có quyền tự nâng cấp. Một tài khoản chỉ PACKER không thể ban hành kiểm định; tài khoản chỉ QA không thể tiếp nhận/đóng gói/xuất hàng. Scope kiểm định vẫn theo đơn vị được giao, quyền ghi không kế thừa từ quyền xem nguồn gốc.

Migration `004_facility_integration` bổ sung bảng quyền và cột `stage` cho `qa_inspection`, `qa_inspection_report` (INPUT/FINISHED). Hồ sơ cũ mặc định FINISHED. Không xóa/đổi tên bảng, không sao chép inventory, không ghi đè báo cáo đã ban hành. DDL/RLS/ERD được xuất lại từ metadata 98 bảng. Sự kiện kiểm định đầu vào đi qua outbox/verification hiện tại, không tạo transaction giả.

Đã sao lưu MySQL ra thư mục riêng ngoài repository trước migration. Đối chiếu 93 bảng ổn định: 407 bản ghi trước và sau migration, không bảng nào giảm. Chỉ tài khoản cơ sở demo đã định danh được cấp bổ sung QA bằng thao tác opt-in có audit; tài khoản QA cũ và các tổ chức giữ nguyên. Công cụ vận hành: `backend/scripts/migrate_facility.py` yêu cầu tên database xác nhận và backup ngoài repository; không seed lại database đang dùng.

## Kiểm chứng

- Backend: **66 tests passed**, bao gồm nhận từng phần/từ chối, cân chênh lệch, input fail/retest, split/merge/inheritance, stock/mass balance, idempotency, quyền khác tổ chức, QA version/correction, QR, dispatch, recall và Customer. Blockchain được kiểm tra với giao dịch ký trên EVM cục bộ.
- Rà soát quyền bổ sung: **10 tests passed** sau khi kiểm tra cả tài khoản primary QA có thêm PACKER, tóm tắt hồ sơ theo quyền xem và Admin phân công cảnh báo cho nhân viên cơ sở có QA. Phân công QA khác tổ chức vẫn bị từ chối; Mầm Mơ dùng đầy đủ quyền thực tế của tài khoản.
- PostgreSQL/PGlite: **45 checks passed**, 98 bảng, kiểm tra RLS và quyền bổ sung không vượt tổ chức hoặc role chính.
- Frontend: TypeScript, **155 navigation checks**, **2.008 i18n checks** đạt.
- Browser trên SQLite biệt lập: thao tác form thật Farmer → tiếp nhận 11/12 kg → kiểm định đầu vào → đóng gói 10 kg + hao hụt 1 kg → kiểm định thành phẩm → QR thật mở public passport đầy đủ nguồn. Không lỗi JavaScript; không ghi dữ liệu thử vào MySQL.
- Guided onboarding: 8 kịch bản bao gồm các role cũ/mới, cơ sở desktop/mobile, Farmer/Customer mobile, VI/EN và reduced motion; không remount spotlight/caption, có vị trí chuyển động trung gian, không phát sinh ghi dữ liệu nghiệp vụ.
- Trên bản production cuối, `test-facility-login-tour.py` đạt: đóng tour rồi đăng xuất/đăng nhập sẽ hiện lại bước 1/8; bỏ qua vĩnh viễn vẫn có hiệu lực sau đăng nhập tiếp; xem lại hướng dẫn vẫn hoạt động. Không lỗi JavaScript.
- Production [farmchain-pi.vercel.app](https://farmchain-pi.vercel.app) đã READY (`dpl_De6Xx2MA9diTDkcoNgeGbkRMDDKD`). Trên hosting đạt 7 nhóm smoke checks: 4 lựa chọn đăng nhập, cơ sở 5 mục/3 sub-tab, tài khoản QA cũ chỉ giữ QA, Farmer/Admin/Customer, session/RBAC, Mầm Mơ, QR sai, PWA/offline. Cả 8 kịch bản onboarding cũng chạy đạt trên hosting, không lỗi JavaScript hoặc business write. API/DB vẫn chạy local qua gateway được bảo vệ.

Giới hạn: kết quả mẫu trong kiểm thử được ghi rõ SYNTHETIC, không phải xét nghiệm an toàn thực phẩm. Kiểm thử EVM cục bộ không chứng minh đã neo lên mạng production. Không thêm dịch vụ trả phí. Backend/MySQL và đường hầm vẫn phụ thuộc máy local đang chạy theo cấu hình hosting hiện tại.
