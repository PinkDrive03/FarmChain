"use client";

import { createContext, useContext } from "react";
import type { Role } from "@/lib/api";
import type { DashboardPage } from "@/lib/rbac";
import {translateUi} from "@/lib/i18n";

export type DashboardLocale = "vi" | "en";
export type DashboardAccent = "farm" | "emerald" | "teal";
export type DashboardAppearance = "light" | "dark";

export type DashboardPreferences = {
  locale: DashboardLocale;
  accent: DashboardAccent;
  appearance: DashboardAppearance;
  setLocale: (locale: DashboardLocale) => void;
  setAccent: (accent: DashboardAccent) => void;
  setAppearance: (appearance: DashboardAppearance) => void;
};

export const DashboardPreferencesContext = createContext<DashboardPreferences | null>(null);

export function useDashboardPreferences() {
  const context = useContext(DashboardPreferencesContext);
  if (!context) throw new Error("Dashboard preferences are unavailable outside the workspace.");
  return context;
}

const messages = {
  vi: {
    "mua-vu": "Mùa vụ & canh tác", "ban-giao": "Bàn giao", "canh-bao-ai": "Cảnh báo AI",
    navigation: "Điều hướng chính",
    workspace: "Không gian làm việc",
    publicTrace: "Truy xuất công khai",
    signOut: "Đăng xuất",
    preferences: "Tùy chỉnh hệ thống",
    color: "Màu chủ đạo",
    language: "Ngôn ngữ",
    appearance: "Hiển thị",
    light: "Sáng",
    dark: "Tối",
    expand: "Mở rộng thanh bên",
    collapse: "Thu gọn thanh bên",
    menu: "Mở menu",
    close: "Đóng menu",
    search: "Tìm mã hoặc tên lô",
    backOverview: "Tổng quan",
    refresh: "Tải lại",
    createLot: "Tạo lô mới",
    trace: "Quét hoặc nhập mã",
    denied: "Trang này không dành cho vai trò của bạn",
    back: "Về Tổng quan",
    paletteFarm: "Xanh FarmChain",
    paletteEmerald: "Ngọc lục",
    paletteTeal: "Xanh ngọc",
  },
  en: {
    "mua-vu": "Seasons & cultivation", "ban-giao": "Handovers", "canh-bao-ai": "AI alerts",
    navigation: "Primary navigation",
    workspace: "Workspace",
    publicTrace: "Public traceability",
    signOut: "Sign out",
    preferences: "System preferences",
    color: "Accent color",
    language: "Language",
    appearance: "Appearance",
    light: "Light",
    dark: "Dark",
    expand: "Expand sidebar",
    collapse: "Collapse sidebar",
    menu: "Open menu",
    close: "Close menu",
    search: "Search lot code or name",
    backOverview: "Overview",
    refresh: "Refresh",
    createLot: "Create lot",
    trace: "Scan or enter code",
    denied: "This page is not available for your role",
    back: "Back to overview",
    paletteFarm: "FarmChain green",
    paletteEmerald: "Emerald",
    paletteTeal: "Teal",
  },
} as const;

export type DashboardMessage = keyof typeof messages.vi;

export function dashboardText(locale: DashboardLocale, key: DashboardMessage) {
  return messages[locale][key];
}

const pageLabels: Record<DashboardLocale, Record<DashboardPage, string>> = {
  vi: {
"tai-khoan":"Tài khoản & phân quyền",
"to-chuc":"Tổ chức & đối tác",
"giam-sat-chuoi":"Giám sát chuỗi cung ứng",
"chat-luong-thu-hoi":"Chất lượng & thu hồi",
"ai-monitoring":"AI Monitoring",
"blockchain-explorer":"Blockchain Explorer",
"danh-muc":"Danh mục dữ liệu",
"audit-log":"Audit Log",
"cai-dat":"Cài đặt hệ thống",

    "yeu-cau-kiem-dinh":"Yêu cầu kiểm định", "truy-vet-nguon-goc":"Truy vết nguồn gốc", "chung-nhan":"Chứng nhận", "cach-ly-thu-hoi":"Cách ly & thu hồi",
    "kho-nguyen-lieu":"Kho nguyên liệu", "dong-goi":"Phân loại & đóng gói", "kiem-dinh-chat-luong":"Kiểm định chất lượng", "kho-thanh-pham":"Kho thành phẩm", "qr-xuat-kho":"QR & xuất kho",
    "mua-vu": "Mùa vụ & canh tác", "ban-giao": "Bàn giao", "canh-bao-ai": "Cảnh báo AI",
    "tong-quan": "Tổng quan",
    "lo-nong-san": "Lô nông sản",
    "tiep-nhan-dong-goi": "Tiếp nhận & đóng gói",
    "kiem-duyet": "Kiểm định & đánh giá",
    "ho-so-qa": "Hồ sơ QA",
    "nhat-ky": "Nhật ký hoạt động",
    "vung-trong": "Vùng trồng & canh tác",
  },
  en: {
"tai-khoan":"Accounts & permissions",
"to-chuc":"Organizations & partners",
"giam-sat-chuoi":"Supply chain monitoring",
"chat-luong-thu-hoi":"Quality & recalls",
"ai-monitoring":"AI Monitoring",
"blockchain-explorer":"Blockchain Explorer",
"danh-muc":"Master data",
"audit-log":"Audit Log",
"cai-dat":"System settings",

    "kho-nguyen-lieu":"Raw inventory", "dong-goi":"Grading & packaging", "kiem-dinh-chat-luong":"Quality inspection", "kho-thanh-pham":"Finished inventory", "qr-xuat-kho":"QR & dispatch",
    "yeu-cau-kiem-dinh":"Inspection requests", "truy-vet-nguon-goc":"Batch genealogy", "chung-nhan":"Certificates", "cach-ly-thu-hoi":"Quarantine & recall",
    "mua-vu": "Seasons & cultivation", "ban-giao": "Handovers", "canh-bao-ai": "AI alerts",
    "tong-quan": "Overview",
    "lo-nong-san": "Agricultural lots",
    "tiep-nhan-dong-goi": "Receiving & packaging",
    "kiem-duyet": "QA review",
    "ho-so-qa": "QA dossiers",
    "nhat-ky": "Activity log",
    "vung-trong": "Growing areas",
  },
};

export function pageLabel(locale: DashboardLocale, page: DashboardPage, role?: Role) {
  if (locale === "vi") {
    if (role === "ADMIN" && page === "tong-quan") return "Tổng quan toàn chuỗi";
    if (role === "PACKER" && page === "tiep-nhan-dong-goi") return "Tiếp nhận & thu mua";
    if (role === "PACKER" && page === "nhat-ky") return "Lịch sử hoạt động";
      if (role === "FARMER" && page === "lo-nong-san") return "Lô thu hoạch";
      if (role === "FARMER" && page === "vung-trong") return "Vùng trồng";
      if (role === "FARMER" && page === "nhat-ky") return "Lịch sử hoạt động";
    if (role === "PACKER" && page === "vung-trong") return "Vùng trồng cung cấp";
    if (role === "PACKER" && page === "lo-nong-san") return "Tất cả lô";
    if (role === "QA" && page === "vung-trong") return "Vùng trồng liên quan";
    if (role === "QA" && page === "nhat-ky") return "Lịch sử hoạt động";
    if (role === "ADMIN" && page === "lo-nong-san") return "Lô toàn hệ thống";
    if (role === "ADMIN" && page === "vung-trong") return "Bản đồ vùng trồng";
    if (role === "ADMIN" && page === "nhat-ky") return "Nhật ký hệ thống";
    if (role === "CUSTOMER" && page === "lo-nong-san") return "Sản phẩm đã truy xuất";
    if (role === "CUSTOMER" && page === "vung-trong") return "Vùng trồng sản phẩm";
  }
  if (locale === "en") {
      if (role === "FARMER" && page === "lo-nong-san") return "Harvest lots";
    if (role === "PACKER" && page === "vung-trong") return "Supplier farms";
    if (role === "QA" && page === "vung-trong") return "Related farms";
    if (role === "ADMIN" && page === "lo-nong-san") return "System-wide lots";
    if (role === "ADMIN" && page === "vung-trong") return "Farm map";
    if (role === "CUSTOMER" && page === "lo-nong-san") return "Traced products";
    if (role === "CUSTOMER" && page === "vung-trong") return "Product origins";
  }
  return translateUi(pageLabels[locale][page],locale);
}

const roleLabels: Record<DashboardLocale, Record<Role, string>> = {
  vi: {
    FARMER: "Nông dân / Nông hộ",
    PACKER: "Cơ sở thu mua / Đóng gói",
    QA: "Kiểm soát chất lượng",
    ADMIN: "Quản trị viên",
    CUSTOMER: "Khách hàng / Người tiêu dùng",
  },
  en: {
    FARMER: "Farmer / Farm household",
    PACKER: "Collector / Packer",
    QA: "Quality assurance",
    ADMIN: "Administrator",
    CUSTOMER: "Customer / Consumer",
  },
};

export function localizedRoleLabel(locale: DashboardLocale, role: Role) {
  return roleLabels[locale][role];
}

export function overviewTitle(locale: DashboardLocale, role: Role) {
  const titles: Record<DashboardLocale, Record<Role, string>> = {
    vi: { FARMER: "Quản lý mùa vụ", PACKER: "Không gian đóng gói", QA: "Kiểm soát chất lượng", ADMIN: "Quản trị hệ thống", CUSTOMER: "Truy xuất nguồn gốc" },
    en: { FARMER: "Crop management", PACKER: "Packaging workspace", QA: "Quality assurance", ADMIN: "System administration", CUSTOMER: "Product traceability" },
  };
  return titles[locale][role];
}

export const accentOptions: DashboardAccent[] = ["farm", "emerald", "teal"];
