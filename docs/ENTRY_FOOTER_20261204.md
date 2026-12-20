# Intro và footer — 04/12/2026

Trang chủ dùng ảnh vườn FarmChain với chuyển động zoom nhẹ, logo xuất hiện giữa màn hình rồi thu về header trong khoảng 4 giây. Có nút bỏ qua, Escape, quản lý focus và tự kết thúc khi cuộn/đổi kích thước. Giới thiệu chỉ chạy ở lần vào trang chủ đầu tiên trong một phiên điều hướng; tải lại trang sẽ phát lại. Reduced motion hoặc tắt JavaScript vẫn mở được nội dung ngay. Không sử dụng video hoặc logo của website tham khảo ColdSlot.

Footer xanh dùng chung cho trang chủ, trang đăng nhập và dashboard Farmer/Packer/QA/Admin. Thông tin theo yêu cầu: UEH, `0389580739`, `ngchlee1520@gmail.com`. Có liên kết Google Maps tìm UEH (không tự chọn cơ sở), gọi điện, email, sao chép và lên đầu trang. Không thêm tài khoản mạng xã hội không được cung cấp. Customer giữ giao diện PWA riêng.

## Xác minh

- TypeScript và production build đạt; build riêng tại `.next-build-check`, không dừng dev server.
- `node scripts/test-i18n.mjs`: 1.844 kiểm tra đạt, 68 file TSX.
- `scripts/test-presentation-ui.py`: 11 nhóm đạt trên Google Chrome headless; kiểm tra intro hoàn tất, skip/Escape/focus, reduced motion, không JavaScript, footer VI/EN, contact links, sao chép (stub clipboard trong context kiểm thử), lên đầu trang, 320/390/768/1440px và cả bốn role. Không có page error.
- Kiểm tra lại bố cục Farmer vùng trồng: bản đồ rộng trên, chi tiết dưới tại 320/390/1440px.
- Không seed hoặc thay dữ liệu nghiệp vụ. Kiểm thử đăng nhập dùng tài khoản demo local và đăng xuất sau mỗi role.

Ảnh kiểm tra và `results.json` lưu ngoài repository tại `C:/Users/lenovo/.codex/backups/farmchain/presentation-20261204`. Chưa kiểm tra trên thiết bị điện thoại vật lý.
