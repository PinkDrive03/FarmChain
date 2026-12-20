"use client";

import { PanelLeftClose, PanelLeftOpen, Search, Settings2, LogOut } from "lucide-react";
import { ScrollProgress } from "@/components/page-motion";
import { dashboardText, localizedRoleLabel, useDashboardPreferences } from "@/components/dashboard/dashboard-preferences";
import type { Account } from "@/lib/api";
import { BrandLogo } from "@/components/brand-logo";
import { ReplayOnboardingButton } from "@/components/onboarding/guided-onboarding";

type TopbarProps = {
  user: Account;
  searchQuery: string;
  searchable: boolean;
  menuOpen: boolean;
  refreshing: boolean;
  onSearchChange: (value: string) => void;
  onMenuClick: () => void;
  onLogout: () => void;
};

export function Topbar({ user, searchQuery, searchable, menuOpen, refreshing, onSearchChange, onMenuClick, onLogout }: TopbarProps) {
  const { locale, setLocale, appearance, setAppearance } = useDashboardPreferences();
  const initials = user.fullName.split(/\s+/).filter(Boolean).slice(-2).map((part) => part[0]).join("").toLocaleUpperCase("vi");

  return (
    <header className="workspace-topbar sticky top-0 z-30 border-b border-farm-200/80 bg-white/90 backdrop-blur-xl">
      <div className="mx-auto flex min-h-[76px] max-w-[1500px] items-center gap-3 px-4 sm:px-6 lg:px-8">
        {user.role !== "FARMER" && <button
          id="workspace-menu-trigger"
          type="button"
          onClick={onMenuClick}
          aria-controls="workspace-menu"
          aria-expanded={menuOpen}
          aria-label={dashboardText(locale, menuOpen ? "collapse" : "expand")}
          className="grid size-11 shrink-0 place-items-center rounded-xl border border-farm-200 bg-farm-50 text-farm-900 shadow-sm hover:border-farm-300 hover:bg-farm-100"
        >
          {menuOpen ? <PanelLeftClose size={20} /> : <PanelLeftOpen size={20} />}
        </button>}

        {user.role === "FARMER" ? <BrandLogo/> : <div className="min-w-0">
          <p className="truncate text-sm font-black text-farm-950">{localizedRoleLabel(locale, user.role)}</p>
          <p className="hidden truncate text-xs text-slate-500 sm:block">{user.organization}</p>
        </div>}

        <div className="min-w-0 flex-1" />
        {searchable && (
          <label className="relative hidden w-full max-w-[22rem] md:block">
            <span className="sr-only">{dashboardText(locale, "search")}</span>
            <Search aria-hidden="true" size={17} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              aria-label={dashboardText(locale, "search")}
              value={searchQuery}
              onChange={(event) => onSearchChange(event.target.value)}
              type="search"
              placeholder={dashboardText(locale, "search")}
              className="h-11 w-full rounded-xl border border-slate-200 bg-canvas pl-10 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-farm-500 focus:ring-4 focus:ring-farm-100"
            />
          </label>
        )}

        <details className="workspace-settings">
          <summary aria-label={dashboardText(locale, "preferences")}><Settings2 size={20}/></summary>
          <div className="workspace-settings-menu">
            <ReplayOnboardingButton/>
            <label>{dashboardText(locale, "language")}<select value={locale} onChange={e => setLocale(e.target.value as "vi" | "en")}><option value="vi">{dashboardText(locale, "language") === "Language" ? "Vietnamese" : "Tiếng Việt"}</option><option value="en">English</option></select></label>
            <label>{dashboardText(locale, "appearance")}<select value={appearance} onChange={e => setAppearance(e.target.value as "light" | "dark")}><option value="light">{dashboardText(locale, "light")}</option><option value="dark">{dashboardText(locale, "dark")}</option></select></label>
            <button type="button" onClick={onLogout}><LogOut size={17}/>{dashboardText(locale, "signOut")}</button>
          </div>
        </details>
        <div className="flex shrink-0 items-center gap-2 rounded-2xl border border-farm-100 bg-farm-50 p-1.5 pr-2.5">
          <span className="grid size-9 place-items-center rounded-xl bg-farm-700 text-xs font-black text-white">{initials || "FC"}</span>
          <div className="hidden max-w-[11rem] min-w-0 lg:block"><p className="truncate text-xs font-extrabold text-farm-950">{user.fullName}</p><p className="truncate text-[10px] text-slate-500">{user.email}</p></div>
          <span className="size-2 rounded-full bg-lime-500 ring-4 ring-lime-500/10" aria-label="Online" />
        </div>
      </div>
      {searchable && <div className="border-t border-farm-100 px-4 py-2 md:hidden"><label className="relative block"><span className="sr-only">{dashboardText(locale, "search")}</span><Search aria-hidden="true" size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input aria-label={dashboardText(locale, "search")} value={searchQuery} onChange={(event) => onSearchChange(event.target.value)} type="search" placeholder={dashboardText(locale, "search")} className="h-10 w-full rounded-xl border border-slate-200 bg-canvas pl-9 pr-3 text-sm" /></label></div>}
      <ScrollProgress />
      {refreshing && <><div aria-hidden="true" className="refresh-track" /><span role="status" className="sr-only">Loading data</span></>}
    </header>
  );
}
