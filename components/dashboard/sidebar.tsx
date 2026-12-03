"use client";
import { useT } from "@/components/language-provider";

import Link from "next/link";
import { useEffect, useRef } from "react";
import { LayoutGroup, motion } from "motion/react";
import {
  Boxes,
  ClipboardCheck,
  History,
  Languages,
  LayoutDashboard,
  LogOut,
  MapPinned,
  Moon,
  Package,
  PanelLeftClose,
  PanelLeftOpen,
  QrCode,
  Settings2,
  ShieldCheck,
  Sprout,
  Sun,
  Warehouse,
  X,
  type LucideIcon,
} from "lucide-react";
import { BrandMark } from "@/components/brand-logo";
import { useFarmMotion } from "@/components/motion-preference";
import {
  dashboardText,
  localizedRoleLabel,
  pageLabel,
  useDashboardPreferences,
} from "@/components/dashboard/dashboard-preferences";
import type { Account } from "@/lib/api";
import { dashboardHref, navigationForRole, overviewPage, type DashboardPage } from "@/lib/rbac";

type SidebarProps = {
  mobileOpen: boolean;
  expanded: boolean;
  user: Account;
  page: DashboardPage | null;
  onClose: () => void;
  onToggle: () => void;
  onLogout: () => void;
};

const pageIcons: Record<DashboardPage, LucideIcon> = {
"tai-khoan": Settings2,
"to-chuc": Settings2,
"giam-sat-chuoi": Settings2,
"chat-luong-thu-hoi": Settings2,
"ai-monitoring": Settings2,
"blockchain-explorer": Settings2,
"danh-muc": Settings2,
"audit-log": Settings2,
"cai-dat": Settings2,

  "yeu-cau-kiem-dinh": ClipboardCheck, "truy-vet-nguon-goc": Boxes,
  "chung-nhan": ShieldCheck, "cach-ly-thu-hoi": ShieldCheck,
  "kho-nguyen-lieu":Warehouse, "dong-goi":Package, "kiem-dinh-chat-luong":ClipboardCheck,
  "kho-thanh-pham":Warehouse, "qr-xuat-kho":QrCode,
  "mua-vu": ClipboardCheck, "ban-giao": Warehouse, "canh-bao-ai": ShieldCheck,
  "tong-quan": LayoutDashboard,
  "lo-nong-san": Package,
  "tiep-nhan-dong-goi": Warehouse,
  "kiem-duyet": ShieldCheck,
  "ho-so-qa": ClipboardCheck,
  "nhat-ky": History,
  "vung-trong": MapPinned,
};

export function Sidebar({ mobileOpen, expanded, user, page, onClose, onToggle, onLogout }: SidebarProps) {
  const uiText = useT();
  const navigation = navigationForRole(user.role);
  const reduced = useFarmMotion();
  const closeButton = useRef<HTMLButtonElement>(null);
  const { locale, appearance, setLocale, setAppearance } = useDashboardPreferences();
  const initials = user.fullName.split(/\s+/).filter(Boolean).slice(-2).map((part) => part[0]).join("").toLocaleUpperCase("vi");

  useEffect(() => {
    if (!mobileOpen) return;
    closeButton.current?.focus({ preventScroll: true });
    return () => document.getElementById("workspace-menu-trigger")?.focus({ preventScroll: true });
  }, [mobileOpen]);

  return (
    <>
      <button
        type="button"
        tabIndex={-1}
        aria-hidden="true"
        onClick={onClose}
        data-no-press
        className={`fixed inset-0 z-40 bg-emerald-950/45 backdrop-blur-[3px] transition-opacity duration-300 lg:hidden ${mobileOpen ? "opacity-100" : "pointer-events-none opacity-0"}`}
      />
      <aside
        id="workspace-menu"
        data-expanded={expanded ? "true" : "false"}
        data-role={user.role}
        aria-label={dashboardText(locale, "navigation")}
        role={mobileOpen ? "dialog" : undefined}
        aria-modal={mobileOpen || undefined}
        className={`workspace-sidebar fixed inset-y-0 left-0 z-50 flex w-[min(18rem,88vw)] flex-col overflow-hidden border-r border-white/10 bg-[var(--sidebar-bg)] text-white shadow-[14px_0_42px_rgba(4,47,30,.2)] lg:visible lg:translate-x-0 ${expanded ? "lg:w-64" : "lg:w-[76px]"} ${mobileOpen ? "visible translate-x-0" : "invisible -translate-x-full"}`}
        onKeyDown={(event) => {
          if (!mobileOpen) return;
          if (event.key === "Escape") {
            event.preventDefault();
            onClose();
          }
          if (event.key !== "Tab") return;
          const items = Array.from(event.currentTarget.querySelectorAll<HTMLElement>("a[href], button:not(:disabled)"));
          const first = items[0];
          const last = items.at(-1);
          if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last?.focus();
          } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first?.focus();
          }
        }}
      >
        <div className="flex h-[76px] shrink-0 items-center gap-2 border-b border-white/10 px-3">
          <Link href={dashboardHref(overviewPage)} onNavigate={onClose} aria-label="FarmChain · Overview" className="flex min-w-0 flex-1 items-center gap-3 rounded-xl px-1 py-2 text-white">
            <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-lime-300 text-emerald-950 shadow-[0_8px_24px_rgba(190,242,100,.22)]"><BrandMark className="size-7" /></span>
            <span className="sidebar-label truncate text-xl font-black tracking-[-.045em]">FarmChain</span>
          </Link>
          <button ref={closeButton} type="button" onClick={onClose} aria-label={dashboardText(locale, "close")} className="grid size-11 shrink-0 place-items-center rounded-xl text-emerald-50 hover:bg-white/10 lg:hidden"><X size={20} /></button>
          <button type="button" onClick={onToggle} aria-label={dashboardText(locale, expanded ? "collapse" : "expand")} className="sidebar-label hidden size-10 shrink-0 place-items-center rounded-xl text-emerald-50 hover:bg-white/10 lg:grid">
            <PanelLeftClose size={19} />
          </button>
        </div>

        <div className="sidebar-wide-only mx-3 mt-3 rounded-2xl border border-white/10 bg-white/[.07] px-3 py-3">
          <p className="truncate text-sm font-extrabold">{localizedRoleLabel(locale, user.role)}</p>
          <p className="mt-0.5 truncate text-xs text-emerald-100/75">{user.organization}</p>
        </div>

        <nav aria-label={dashboardText(locale, "workspace")} className="scrollbar-hide mt-3 flex-1 space-y-1 overflow-y-auto px-2.5 pb-3">
          <LayoutGroup id="workspace-nav">
            {navigation.map((item) => {
              const active = page === item.page;
              const Icon = pageIcons[item.page];
              const label = pageLabel(locale, item.page, user.role);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onNavigate={onClose}
                  aria-current={active ? "page" : undefined}
                  aria-label={uiText(label)}
                  title={!expanded ? label : undefined}
                  className={`workspace-sidebar-link group isolate flex min-h-[52px] items-center gap-3 rounded-xl px-3 text-sm ${active ? "font-extrabold text-white" : "font-semibold text-emerald-50/80 hover:bg-white/[.08] hover:text-white"}`}
                >
                  {active && <motion.span aria-hidden="true" layoutId={reduced ? undefined : "workspace-active"} transition={reduced ? { duration: 0 } : { type: "spring", stiffness: 340, damping: 30 }} className="pointer-events-none absolute inset-0 -z-10 rounded-xl border border-white/15 bg-white/[.13] shadow-[inset_3px_0_0_#bef264]" />}
                  <Icon aria-hidden="true" size={20} strokeWidth={active ? 2.4 : 2} className="shrink-0" />
                  <span className="sidebar-label min-w-0 leading-tight">{uiText(label)}</span>
                  <span className="sidebar-tooltip" role="tooltip">{uiText(label)}</span>
                </Link>
              );
            })}
          </LayoutGroup>
        </nav>

        <div className="border-t border-white/10 px-2.5 py-3">
          <div className="sidebar-wide-only mb-2 rounded-2xl border border-white/10 bg-black/10 p-3">
            <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-[.14em] text-emerald-100/75"><Settings2 size={15} /> {dashboardText(locale, "preferences")}</div>
            <div className="mt-3 grid grid-cols-2 gap-2">
              <button type="button" onClick={() => setLocale(locale === "vi" ? "en" : "vi")} className="flex min-h-10 w-full items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/[.07] px-2 text-xs font-extrabold hover:bg-white/[.12]"><Languages size={15} /> {locale === "vi" ? "VI" : "EN"}</button>
              <button type="button" onClick={() => setAppearance(appearance === "light" ? "dark" : "light")} aria-label={dashboardText(locale, "appearance")} className="flex min-h-10 items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/[.07] px-2 text-xs font-extrabold hover:bg-white/[.12]">{appearance === "light" ? <Sun size={15} /> : <Moon size={15} />} {dashboardText(locale, appearance)}</button>
            </div>
          </div>

          <div className="sidebar-compact-only mb-2 space-y-1">
            <CompactButton icon={Languages} label={dashboardText(locale, "language")} onClick={() => setLocale(locale === "vi" ? "en" : "vi")} badge={locale.toLocaleUpperCase()} />
            <CompactButton icon={appearance === "light" ? Sun : Moon} label={dashboardText(locale, "appearance")} onClick={() => setAppearance(appearance === "light" ? "dark" : "light")} />
          </div>

          <SidebarAction href="/trace" icon={QrCode} label={dashboardText(locale, "publicTrace")} />
          <button type="button" onClick={onLogout} aria-label={dashboardText(locale, "signOut")} title={!expanded ? dashboardText(locale, "signOut") : undefined} className="workspace-sidebar-link group relative flex min-h-[50px] w-full items-center gap-3 rounded-xl px-3 text-left text-sm font-semibold text-emerald-50/80 hover:bg-red-400/10 hover:text-white">
            <LogOut size={20} className="shrink-0" /><span className="sidebar-label truncate">{dashboardText(locale, "signOut")}</span><span className="sidebar-tooltip" role="tooltip">{dashboardText(locale, "signOut")}</span>
          </button>
          <div className="mt-2 flex min-h-[54px] items-center gap-3 rounded-2xl border border-white/10 bg-white/[.06] px-2.5">
            <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-lime-300 text-xs font-black text-emerald-950">{initials || "FC"}</span>
            <div className="sidebar-label min-w-0"><p className="truncate text-sm font-extrabold">{user.fullName}</p><p className="truncate text-[11px] text-emerald-100/70">{user.email}</p></div>
            <span className="ml-auto size-2 shrink-0 rounded-full bg-lime-300 ring-4 ring-lime-300/10" aria-label="Online" />
          </div>
        </div>
      </aside>
    </>
  );
}

function CompactButton({ icon: Icon, label, onClick, badge }: { icon: LucideIcon; label: string; onClick: () => void; badge?: string }) {
  const uiText = useT();
  return <button type="button" onClick={onClick} aria-label={uiText(label)} title={uiText(label)} className="workspace-sidebar-link group relative grid min-h-[48px] w-full place-items-center rounded-xl text-emerald-50/80 hover:bg-white/[.08] hover:text-white"><Icon size={20} />{badge && <span className="absolute right-1.5 top-1 rounded bg-lime-300 px-1 text-[8px] font-black text-emerald-950">{badge}</span>}<span className="sidebar-tooltip" role="tooltip">{uiText(label)}</span></button>;
}

function SidebarAction({ href, icon: Icon, label }: { href: string; icon: LucideIcon; label: string }) {
  const uiText = useT();
  return <Link href={href} aria-label={uiText(label)} className="workspace-sidebar-link group relative flex min-h-[50px] items-center gap-3 rounded-xl px-3 text-sm font-semibold text-emerald-50/80 hover:bg-white/[.08] hover:text-white"><Icon size={20} className="shrink-0" /><span className="sidebar-label truncate">{uiText(label)}</span><span className="sidebar-tooltip" role="tooltip">{uiText(label)}</span></Link>;
}
