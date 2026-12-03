import type { Role } from "@/lib/api";

export const dashboardPages = {
  "tai-khoan": {title: "Tài khoản & phân quyền", searchable:false},
  "to-chuc": {title: "Tổ chức & đối tác", searchable:false},
  "giam-sat-chuoi": {title: "Giám sát chuỗi cung ứng", searchable:false},
  "chat-luong-thu-hoi": {title: "Chất lượng & thu hồi", searchable:false},
  "ai-monitoring": {title: "AI Monitoring", searchable:false},
  "blockchain-explorer": {title: "Blockchain Explorer", searchable:false},
  "danh-muc": {title: "Danh mục dữ liệu", searchable:false},
  "audit-log": {title: "Audit Log", searchable:false},
  "cai-dat": {title: "Cài đặt hệ thống", searchable:false},

  "yeu-cau-kiem-dinh": { title: "Yêu cầu kiểm định", searchable: false },
  "truy-vet-nguon-goc": { title: "Truy vết nguồn gốc", searchable: false },
  "chung-nhan": { title: "Chứng nhận", searchable: false },
  "cach-ly-thu-hoi": { title: "Cách ly & thu hồi", searchable: false },
  "kho-nguyen-lieu": { title: "Kho nguyên liệu", searchable: false },
  "dong-goi": { title: "Phân loại & đóng gói", searchable: false },
  "kiem-dinh-chat-luong": { title: "Kiểm định chất lượng", searchable: false },
  "kho-thanh-pham": { title: "Kho thành phẩm", searchable: false },
  "qr-xuat-kho": { title: "QR & xuất kho", searchable: false },
  "tong-quan": { title: "Tổng quan", searchable: false },
  "mua-vu": { title: "Mùa vụ & canh tác", searchable: false },
  "ban-giao": { title: "Bàn giao", searchable: false },
  "canh-bao-ai": { title: "Cảnh báo AI", searchable: false },
  "lo-nong-san": { title: "Lô nông sản", searchable: true },
  "tiep-nhan-dong-goi": { title: "Tiếp nhận & thu mua", searchable: false },
  "kiem-duyet": { title: "Kiểm định & đánh giá", searchable: false },
  "ho-so-qa": { title: "Hồ sơ QA", searchable: true },
  "nhat-ky": { title: "Nhật ký hoạt động", searchable: false },
  "vung-trong": { title: "Vùng trồng & canh tác", searchable: false },
} as const;

export type DashboardPage = keyof typeof dashboardPages;
type NavigationItem = { page: DashboardPage; label?: string };

export const overviewPage = "tong-quan";
export const loginPath = "/dang-nhap";

export function dashboardHref(page: DashboardPage) {
  return `/dashboard/${page}` as const;
}

export function isDashboardPage(value: string): value is DashboardPage {
  return Object.hasOwn(dashboardPages, value);
}

export function dashboardPageFromPath(path: string) {
  const slug = path.startsWith("/dashboard/") ? path.slice("/dashboard/".length) : "";
  return isDashboardPage(slug) ? slug : null;
}

const rolePages: Record<Role, NavigationItem[]> = {
  FARMER: [
    { page: overviewPage },
    { page: "vung-trong", label: "Vùng trồng" },
    { page: "mua-vu" },
    { page: "lo-nong-san", label: "Lô thu hoạch" },
    { page: "ban-giao" },
    { page: "canh-bao-ai" },
    { page: "nhat-ky", label: "Lịch sử hoạt động" },
  ],
  PACKER: [
    { page: overviewPage },
    { page: "tiep-nhan-dong-goi", label:"Tiếp nhận & thu mua" },
    { page: "kho-nguyen-lieu" },
    { page: "dong-goi" },
    { page: "kiem-dinh-chat-luong" },
    { page: "kho-thanh-pham" },
    { page: "qr-xuat-kho" },
    { page: "canh-bao-ai" },
    { page: "nhat-ky", label:"Lịch sử hoạt động" },
  ],
  QA: [
    { page: overviewPage },
    { page: "yeu-cau-kiem-dinh" },
    { page: "kiem-duyet" },
    { page: "truy-vet-nguon-goc" },
    { page: "canh-bao-ai" },
    { page: "chung-nhan" },
    { page: "cach-ly-thu-hoi" },
    { page: "nhat-ky", label: "Lịch sử hoạt động" },
  ],
  ADMIN: [
    {page:"tong-quan"},
    {page:"tai-khoan"},
    {page:"to-chuc"},
    {page:"vung-trong"},
    {page:"giam-sat-chuoi"},
    {page:"chat-luong-thu-hoi"},
    {page:"ai-monitoring"},
    {page:"blockchain-explorer"},
    {page:"danh-muc"},
    {page:"audit-log"},
    {page:"cai-dat"},
  ],
  CUSTOMER: [
    { page: overviewPage },
    { page: "lo-nong-san", label: "Sản phẩm đã truy xuất" },
    { page: "vung-trong", label: "Vùng trồng sản phẩm" },
  ],
};

export function navigationForRole(role: Role) {
  return rolePages[role].filter(({ page }) => page !== "canh-bao-ai" && page !== "ai-monitoring").map(({ page, label }) => ({
    page,
    label: label ?? dashboardPages[page].title,
    href: dashboardHref(page),
  }));
}

export function canViewPage(role: Role, page: DashboardPage) {
  if (role === "QA" && (page === "ho-so-qa" || page === "vung-trong")) return true;
  return rolePages[role].some((item) => item.page === page);
}

