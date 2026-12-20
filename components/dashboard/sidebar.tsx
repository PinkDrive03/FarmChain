"use client";
import { useT } from "@/components/language-provider";

import Link from "next/link";
import { useEffect, useRef } from "react";
import { LayoutGroup, motion } from "motion/react";
import {
  LogOut,
  PanelLeftClose,
  QrCode,
  X,
  type LucideIcon,
} from "lucide-react";
import { FarmIcon, pageIcon } from "@/components/design/farm-icon";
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

export function Sidebar({ mobileOpen, expanded, user, page, onClose, onToggle, onLogout }: SidebarProps) {
  const uiText = useT();
  const navigation = navigationForRole(user.role);
  const reduced = useFarmMotion();
  const closeButton = useRef<HTMLButtonElement>(null);
  const closeHandler = useRef(onClose);
  closeHandler.current = onClose;
  const { locale } = useDashboardPreferences();
  const initials = user.fullName.split(/\s+/).filter(Boolean).slice(-2).map((part) => part[0]).join("").toLocaleUpperCase("vi");

  useEffect(() => {
    if (!mobileOpen) return;
    const frame = window.requestAnimationFrame(() => closeButton.current?.focus({ preventScroll: true }));
    const escape = (event: KeyboardEvent) => { if (event.key === "Escape") closeHandler.current(); };
    document.addEventListener("keydown", escape);
    return () => {
      window.cancelAnimationFrame(frame);
      document.removeEventListener("keydown", escape);
      document.getElementById(user.role === "FARMER" ? "farmer-menu-trigger" : "workspace-menu-trigger")?.focus({ preventScroll: true });
    };
  }, [mobileOpen, user.role]);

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
          const items = Array.from(event.currentTarget.querySelectorAll<HTMLElement>("a[href], button:not(:disabled)")).filter(item => item.getClientRects().length > 0);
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
          <button type="button" onClick={onToggle} aria-label={dashboardText(locale, expanded ? "collapse" : "expand")} className="sidebar-collapse-toggle sidebar-label hidden size-10 shrink-0 place-items-center rounded-xl text-emerald-50 hover:bg-white/10 lg:grid">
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
                  data-tour={`nav-${item.page}`}
                >
                  {active && <motion.span aria-hidden="true" layoutId={reduced ? undefined : "workspace-active"} transition={reduced ? { duration: 0 } : { type: "spring", stiffness: 340, damping: 30 }} className="pointer-events-none absolute inset-0 -z-10 rounded-xl border border-white/15 bg-white/[.13]" />}
                  <FarmIcon name={pageIcon(item.page)} size={30}/>
                  <span className="sidebar-label min-w-0 leading-tight">{uiText(label)}</span>
                  <span className="sidebar-tooltip" role="tooltip">{uiText(label)}</span>
                </Link>
              );
            })}
          </LayoutGroup>
        </nav>

        <div className="border-t border-white/10 px-2.5 py-3">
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

function SidebarAction({ href, icon: Icon, label }: { href: string; icon: LucideIcon; label: string }) {
  const uiText = useT();
  return <Link href={href} data-tour={href==="/trace"?"public-trace":undefined} aria-label={uiText(label)} className="workspace-sidebar-link group relative flex min-h-[50px] items-center gap-3 rounded-xl px-3 text-sm font-semibold text-emerald-50/80 hover:bg-white/[.08] hover:text-white"><Icon size={20} className="shrink-0" /><span className="sidebar-label truncate">{uiText(label)}</span><span className="sidebar-tooltip" role="tooltip">{uiText(label)}</span></Link>;
}
