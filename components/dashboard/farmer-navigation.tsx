"use client";
import Link from "next/link";
import { Home, MapPinned, Sprout, Package, Menu } from "lucide-react";
import { useT } from "@/components/language-provider";
import type { DashboardPage } from "@/lib/rbac";
const items = [
  { page: "tong-quan", label: "Trang chủ", icon: Home },
  { page: "vung-trong", label: "Vùng trồng", icon: MapPinned },
  { page: "mua-vu", label: "Mùa vụ", icon: Sprout },
  { page: "lo-nong-san", label: "Thu hoạch", icon: Package },
];
export function FarmerNavigation({ page, onMenu, menuOpen }: { page: DashboardPage | null; onMenu: () => void; menuOpen: boolean }) {
  const t = useT();
  return <nav className="farmer-bottom-nav" aria-label={t("Điều hướng nông hộ")}>
    {items.map(({ page: target, label, icon: Icon }) => <Link key={target} href={`/dashboard/${target}`} aria-current={page === target ? "page" : undefined}><Icon size={21}/><span>{t(label)}</span></Link>)}
    <button id="farmer-menu-trigger" aria-label={t("Mở menu nông hộ")} aria-expanded={menuOpen} aria-controls="workspace-menu" onClick={onMenu}><Menu size={21}/><span>{t("Thêm")}</span></button>
  </nav>;
}
