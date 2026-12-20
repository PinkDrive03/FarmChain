"use client";

import { createContext, useContext } from "react";
import type { Role } from "@/lib/api";
import { dashboardPages, dashboardDestination, type DashboardPage } from "@/lib/rbac";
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

export function pageLabel(locale: DashboardLocale, page: DashboardPage, role?: Role) {
  const target = role ? dashboardDestination(role, page).page : page;
  return translateUi(dashboardPages[target].title, locale);
}

const roleLabels: Record<DashboardLocale, Record<Role, string>> = {
  vi: {
    FARMER: "Nông dân / Nông hộ",
    PACKER: "Cơ sở thu mua & đóng gói",
    QA: "Cơ sở thu mua & đóng gói",
    ADMIN: "Quản trị viên",
    CUSTOMER: "Khách hàng / Người tiêu dùng",
  },
  en: {
    FARMER: "Farmer / Farm household",
    PACKER: "Collection & packing facility",
    QA: "Collection & packing facility",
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
