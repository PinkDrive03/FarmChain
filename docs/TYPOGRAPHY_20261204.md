# Độ rõ chữ — 04/12/2026

- Thay Nunito bằng Inter variable (400–800), lưu WOFF2 Latin, Latin Extended và Vietnamese tại `public/fonts`. License SIL OFL kèm theo `inter-OFL.txt`; nguồn Google Fonts. Trình duyệt tải font từ FarmChain, không gọi Google Fonts.
- Nội dung mặc định medium 500, mô tả 16px, bảng 15px, nhãn/menu 14px; điều chỉnh footer và thanh điều hướng mobile. Chữ phụ dùng màu rõ hơn ở cả sáng/tối.
- Quy tắc chung tại `app/typography.css`; giữ cấp bậc tiêu đề, trạng thái và số liệu.
- TypeScript, 1.844 kiểm tra i18n và 11 nhóm kiểm tra presentation UI đạt. Kiểm tra Chrome trên trang chủ/đăng nhập/Customer/cả bốn role, font Inter tải đúng và không tràn ngang ở các cỡ kiểm tra; thêm VI/EN mobile 320px.
- Độ tương phản chữ phụ: 6,31:1 trên nền sáng và 9,80:1 trên nền tối. Ảnh kiểm tra tại `C:/Users/lenovo/.codex/backups/farmchain/typography-20261204`.
