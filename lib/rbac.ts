import type { Role } from "@/lib/api";

export const dashboardPages = {
  "tai-khoan": {title: "Người dùng & tổ chức", searchable:false},
  "to-chuc": {title: "Tổ chức & đối tác", searchable:false},
  "giam-sat-chuoi": {title: "Giám sát chuỗi cung ứng", searchable:false},
  "chat-luong-thu-hoi": {title: "Chất lượng & thu hồi", searchable:false},
  "ai-monitoring": {title: "Giám sát AI", searchable:false},
  "blockchain-explorer": {title: "Lịch sử Blockchain", searchable:false},
  "danh-muc": {title: "Danh mục dữ liệu", searchable:false},
  "audit-log": {title: "Nhật ký hệ thống", searchable:false},
  "cai-dat": {title: "Quản trị hệ thống", searchable:false},

  "yeu-cau-kiem-dinh": { title: "Yêu cầu kiểm định", searchable: false },
  "truy-vet-nguon-goc": { title: "Truy vết nguồn gốc", searchable: false },
  "chung-nhan": { title: "Chứng nhận", searchable: false },
  "cach-ly-thu-hoi": { title: "Cách ly & thu hồi", searchable: false },
  "kho-nguyen-lieu": { title: "Kho nguyên liệu", searchable: false },
  "dong-goi": { title: "Đóng gói", searchable: false },
  "kiem-dinh-chat-luong": { title: "Kiểm định chất lượng", searchable: false },
  "kho-thanh-pham": { title: "Quản lý lô thành phẩm", searchable: false },
  "qr-xuat-kho": { title: "QR & xuất kho", searchable: false },
  "tong-quan": { title: "Tổng quan", searchable: false },
  "mua-vu": { title: "Mùa vụ & canh tác", searchable: false },
  "ban-giao": { title: "Bàn giao", searchable: false },
  "canh-bao-ai": { title: "Cảnh báo AI", searchable: false },
  "lo-nong-san": { title: "Thu hoạch & bàn giao", searchable: false },
  "tiep-nhan-dong-goi": { title: "Tiếp nhận", searchable: false },
  "kiem-duyet": { title: "Kiểm định", searchable: false },
  "ho-so-qa": { title: "Hồ sơ chất lượng", searchable: false },
  "nhat-ky": { title: "Nhật ký hoạt động", searchable: false },
  "vung-trong": { title: "Vùng trồng", searchable: false },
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
  FARMER: [{ page: overviewPage }, { page: "vung-trong" }, { page: "mua-vu" }, { page: "lo-nong-san" }, { page: "nhat-ky", label: "Lịch sử" }],
  PACKER: [{ page: overviewPage }, { page: "tiep-nhan-dong-goi" }, { page: "kiem-duyet" }, { page: "dong-goi" }, { page: "kho-thanh-pham" }],
  QA: [{ page: overviewPage }, { page: "tiep-nhan-dong-goi" }, { page: "kiem-duyet" }, { page: "dong-goi" }, { page: "kho-thanh-pham" }],
  ADMIN: [{ page: overviewPage }, { page: "tai-khoan" }, { page: "vung-trong" }, { page: "giam-sat-chuoi" }, { page: "cai-dat" }],
  CUSTOMER: [], // The public customer experience lives at /trace.
};

type Destination = { page: DashboardPage; defaults?: Record<string, string> };
const legacyDestinations: Partial<Record<Role, Partial<Record<DashboardPage, Destination>>>> = {
  FARMER: {
    "ban-giao": { page: "lo-nong-san" },
    "canh-bao-ai": { page: "mua-vu", defaults: { view: "alerts" } },
  },
  PACKER: {
    "ho-so-qa": { page: "kiem-duyet", defaults: { stage:"records" } },
    "yeu-cau-kiem-dinh": { page:"kiem-duyet",defaults:{stage:"finished"} },
    "truy-vet-nguon-goc": { page:"kiem-duyet",defaults:{tab:"1"} },
    "chung-nhan": { page:"kiem-duyet", defaults:{stage:"records",view:"certificates"} },
    "cach-ly-thu-hoi": { page:"kiem-duyet", defaults:{stage:"records",view:"issues"} },
    "kho-nguyen-lieu": { page: "dong-goi" },
    "kiem-dinh-chat-luong": { page: "kiem-duyet",defaults:{stage:"finished"} },
    "qr-xuat-kho": { page: "kho-thanh-pham" },
    "canh-bao-ai": { page: "dong-goi", defaults: { view: "alerts" } },
    "nhat-ky": { page: "kho-thanh-pham", defaults: { view: "history" } },
  },
  QA: {
    "yeu-cau-kiem-dinh": { page: "kiem-duyet",defaults:{stage:"finished"} },
    "truy-vet-nguon-goc": { page: "kiem-duyet", defaults: { stage:"finished",tab: "1" } },
    "vung-trong": { page: "kiem-duyet", defaults: { stage:"finished",tab: "1" } },
    "canh-bao-ai": { page: "kiem-duyet", defaults: { stage:"finished",tab: "6" } },
    "ho-so-qa": { page: "kiem-duyet", defaults: { stage:"records" } },
    "chung-nhan": { page: "kiem-duyet", defaults: { stage:"records",view: "certificates" } },
    "cach-ly-thu-hoi": { page: "kiem-duyet", defaults: { stage:"records",view: "issues" } },
    "nhat-ky": { page: "kiem-duyet", defaults: { stage:"records",view: "history" } },
  },
  ADMIN: {
    "to-chuc": { page: "tai-khoan", defaults: { view: "organizations" } },
    "chat-luong-thu-hoi": { page: "giam-sat-chuoi", defaults: { view: "quality" } },
    "ai-monitoring": { page: "cai-dat", defaults: { view: "ai" } },
    "blockchain-explorer": { page: "cai-dat", defaults: { view: "blockchain" } },
    "danh-muc": { page: "cai-dat", defaults: { view: "catalog" } },
    "audit-log": { page: "cai-dat", defaults: { view: "audit" } },
  },
};

export function dashboardDestination(role: Role, page: DashboardPage): Destination {
  return legacyDestinations[role]?.[page] ?? { page };
}

export function consolidatedHref(role: Role, page: DashboardPage, search = "") {
  const destination = dashboardDestination(role, page);
  const params = new URLSearchParams(search);
  for (const [key, value] of Object.entries(destination.defaults ?? {})) {
    if (!params.has(key)) params.set(key, value);
  }
  return `${dashboardHref(destination.page)}${params.size ? `?${params}` : ""}`;
}

export function navigationForRole(role: Role) {
  return rolePages[role].map(({ page, label }) => ({
    page,
    label: label ?? dashboardPages[page].title,
    href: dashboardHref(page),
  }));
}

export function canViewPage(role: Role, page: DashboardPage) {
  const destination = dashboardDestination(role, page).page;
  return rolePages[role].some((item) => item.page === destination);
}

export function dashboardNext(role: Role, value: string | null) {
  const fallback = dashboardHref(overviewPage);
  if (!value?.startsWith("/dashboard/")) return fallback;
  try {
    const url = new URL(value, "https://farmchain.invalid");
    const page = dashboardPageFromPath(url.pathname);
    return page && canViewPage(role, page) ? consolidatedHref(role, page, url.search) : fallback;
  } catch { return fallback; }
}
