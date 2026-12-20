"use client";
import { useT } from "@/components/language-provider";
import {useLanguage} from "@/components/language-provider";

import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { WorkspaceAssistant } from "@/components/mascot/workspace-assistant";
import { GuidedOnboarding, resetFacilityOnboarding } from "@/components/onboarding/guided-onboarding";
import { usePathname, useRouter } from "next/navigation";
import { BrandMark } from "@/components/brand-logo";
import { FarmFooter } from "@/components/farm-footer";
import { FarmerNavigation } from "./farmer-navigation";
import { Reveal } from "@/components/page-motion";
import { LoginScreen } from "@/components/auth/login-screen";
import { DashboardContext } from "@/components/dashboard/dashboard-context";
import {
  DashboardPreferencesContext,
  type DashboardAccent,
  type DashboardAppearance,
  type DashboardLocale,
} from "@/components/dashboard/dashboard-preferences";
import { Sidebar } from "@/components/dashboard/sidebar";
import { Topbar } from "@/components/dashboard/topbar";
import { api, ApiError, workspaceAccount, type Account, type DashboardData } from "@/lib/api";
import { canViewPage, consolidatedHref, dashboardNext, dashboardDestination, dashboardHref, dashboardPageFromPath, dashboardPages, loginPath, overviewPage } from "@/lib/rbac";

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const uiText = useT();
  const pathname = usePathname();
  const router = useRouter();
  const routePage = dashboardPageFromPath(pathname);
  const page = routePage;
  const publicDemoLogin = process.env.NEXT_PUBLIC_FARMCHAIN_DEMO_LOGIN === "true";
  const [data, setData] = useState<DashboardData | null>(null);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [demoLoading, setDemoLoading] = useState(false);
  const [demoUnavailable, setDemoUnavailable] = useState(false);
  const [demoDisabled, setDemoDisabled] = useState(false);
  const demoVersion = useRef(0);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const refreshRequest = useRef<AbortController | null>(null);
  const sessionVersion = useRef(0);
  const signedOutHere = useRef(false);
  const [credentialsBusy, setCredentialsBusy] = useState(false);
  const [sidebarMobileOpen, setSidebarMobileOpen] = useState(false);
  const [sidebarExpanded, setSidebarExpanded] = useState(true);
  const {locale,setLocale}=useLanguage();
  const [accent, setAccent] = useState<DashboardAccent>("farm");
  const [appearance, setAppearance] = useState<DashboardAppearance>("light");
  const [preferencesReady, setPreferencesReady] = useState(false);
  const [search, setSearch] = useState({ path: "", value: "" });
  const [error, setError] = useState("");
  const [bootstrapError, setBootstrapError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(()=>{
    const menu=(event:Event)=>setSidebarMobileOpen(Boolean((event as CustomEvent).detail?.open));
    window.addEventListener("farmchain:tour-menu",menu);
    return()=>window.removeEventListener("farmchain:tour-menu",menu);
  },[]);

  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 1024px)");
    const closeOnDesktop = () => {
      if (desktop.matches) setSidebarMobileOpen(false);
    };
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, []);

  useEffect(() => {
    try {
      const stored = JSON.parse(window.localStorage.getItem("farmchain-dashboard-preferences") ?? "{}") as {
        locale?: DashboardLocale;
        accent?: DashboardAccent;
        appearance?: DashboardAppearance;
        // Menu mặc định mở. Khoá cũ "sidebarExpanded" từng bị lưu false tự động nên không đọc lại.
        sidebarOpen?: boolean;
      };
      if (stored.locale === "vi" || stored.locale === "en") setLocale(stored.locale);
      if (stored.accent === "farm" || stored.accent === "emerald" || stored.accent === "teal") setAccent(stored.accent);
      if (stored.appearance === "light" || stored.appearance === "dark") setAppearance(stored.appearance);
      if (typeof stored.sidebarOpen === "boolean") setSidebarExpanded(stored.sidebarOpen);
    } catch {
      try { window.localStorage.removeItem("farmchain-dashboard-preferences"); } catch {}
    } finally {
      setPreferencesReady(true);
    }
  }, []);

  useEffect(() => {
    if (!preferencesReady) return;
    document.documentElement.lang = locale;
    document.documentElement.dataset.theme = accent;
    document.documentElement.dataset.mode = appearance;
    try { window.localStorage.setItem("farmchain-dashboard-preferences", JSON.stringify({ locale, accent, appearance, sidebarOpen: sidebarExpanded })); } catch {}
  }, [accent, appearance, locale, preferencesReady, sidebarExpanded, data?.user.role]);

  const loadDashboard = useCallback(async (signal?: AbortSignal) => {
    const version = sessionVersion.current;
    const dashboard = await api<DashboardData>("/api/dashboard", { signal, cache: "no-store" });
    if (!signal?.aborted && version === sessionVersion.current) setData({...dashboard,user:workspaceAccount(dashboard.user)});
    return dashboard;
  }, []);

  const loadDemoAccounts = useCallback(async (signal?: AbortSignal) => {
    const version = ++demoVersion.current;
    setDemoLoading(true);
    try {
      const demo = await api<{ accounts: Account[] }>("/api/demo/accounts", {signal, cache:"no-store"});
      if (signal?.aborted || version !== demoVersion.current) return;
      setAccounts(demo.accounts);
      setDemoUnavailable(false);
      setDemoDisabled(false);
    } catch (reason) {
      if (signal?.aborted || version !== demoVersion.current) return;
      const disabled = reason instanceof ApiError && [403,404].includes(reason.status);
      setDemoDisabled(disabled);
      setDemoUnavailable(!disabled);
      if (disabled) setAccounts([]);
    } finally {
      if (!signal?.aborted && version === demoVersion.current) setDemoLoading(false);
    }
  }, []);

  useEffect(() => {
    const request = new AbortController();
    async function bootstrap() {
      setLoading(true);
      setError("");
      setBootstrapError("");
      try {
        await loadDashboard(request.signal);
      } catch (reason) {
        if (!request.signal.aborted && !(reason instanceof ApiError && reason.status === 401)) {
          setBootstrapError(reason instanceof Error ? reason.message : "Không thể tải Dashboard.");
        }
      } finally {
        if (!request.signal.aborted) setLoading(false);
      }
    }
    void bootstrap();
    return () => request.abort();
  }, [loadDashboard]);

  useEffect(() => {
    if (pathname !== loginPath || data) return;
    const request = new AbortController();
    void loadDemoAccounts(request.signal);
    return () => request.abort();
  }, [pathname, Boolean(data), loadDemoAccounts]);

  useEffect(() => {
    if (!demoUnavailable || data || credentialsBusy) return;
    const request = new AbortController();
    const retry = () => { if (!document.hidden) void loadDemoAccounts(request.signal); };
    const timer = window.setInterval(retry, 10000);
    window.addEventListener("online",retry);
    window.addEventListener("focus",retry);
    return () => {request.abort();clearInterval(timer);window.removeEventListener("online",retry);window.removeEventListener("focus",retry);};
  }, [demoUnavailable, data, credentialsBusy, loadDemoAccounts]);

  useEffect(() => {
    if (loading) return;
    if (!data) {
      if (pathname === loginPath) {
        signedOutHere.current = false;
        return;
      }
      const next = page && !signedOutHere.current ? `?next=${encodeURIComponent(dashboardHref(page) + window.location.search)}` : "";
      router.replace(`${loginPath}${next}`);
      return;
    }
    if (data.user.role === "CUSTOMER") {router.replace("/trace");return;}
    if (page && canViewPage(data.user.role, page)) {
      const destination = dashboardDestination(data.user.role, page);
      if (destination.page !== page) {
        router.replace(consolidatedHref(data.user.role, page, window.location.search), { scroll: false });
        return;
      }
    }
    if (pathname === loginPath) {
      const next = new URLSearchParams(window.location.search).get("next");
      router.replace(dashboardNext(data.user.role, next));
    }
  }, [data, loading, page, pathname, router]);

  async function loginWithCredentials(email: string, password: string) {
    setCredentialsBusy(true);
    setError("");
    try {
      const result=await api<{user:Account}>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      if(workspaceAccount(result.user).role==="PACKER")resetFacilityOnboarding(result.user.id);
      await loadDashboard();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể đăng nhập.");
    } finally {
      setCredentialsBusy(false);
    }
  }

  async function logout() {
    setError("");
    try {
      await api("/api/auth/logout", { method: "POST" });
      sessionVersion.current++;
      signedOutHere.current = true;
      refreshRequest.current?.abort();
      setData(null);
      setSidebarMobileOpen(false);
      setSearch({ path: "", value: "" });
      setNotice("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể đăng xuất. Vui lòng thử lại.");
    }
  }

  async function refreshDashboard() {
    if (refreshRequest.current) return;
    const request = new AbortController();
    refreshRequest.current = request;
    setRefreshing(true);
    setError("");
    try {
      await loadDashboard(request.signal);
    } catch (reason) {
      if (!request.signal.aborted) setError(reason instanceof Error ? reason.message : "Không thể tải lại dữ liệu.");
    } finally {
      refreshRequest.current = null;
      setRefreshing(false);
    }
  }

  const preferenceValue = useMemo(() => ({ locale, accent, appearance, setLocale, setAccent, setAppearance }), [accent, appearance, locale]);

  if ((loading && (pathname !== loginPath || !publicDemoLogin)) || (!data && pathname !== loginPath) || (data && !page)) return <LoadingScreen />;
  if (!data) {
    return (
      <LoginScreen
        accounts={accounts}
        credentialsBusy={credentialsBusy}
        error={error || (accounts.length ? "" : bootstrapError)}
        demoLoading={demoLoading}
        demoUnavailable={demoUnavailable}
        demoEnabled={!demoDisabled && publicDemoLogin}
        appearance={appearance}
        appearanceReady={preferencesReady}
        onAppearanceChange={setAppearance}
        onRetryDemo={()=>{setError("");void loadDemoAccounts();}}
        onCredentialsLogin={loginWithCredentials}
      />
    );
  }

  const searchQuery = search.path === pathname ? search.value : "";
  if (data.user.role === "CUSTOMER") return <LoadingScreen />;
  const searchable = data.user.role !== "FARMER" && page !== null && canViewPage(data.user.role, page) && dashboardPages[page].searchable;

  function handleMenuClick() {
    if (data?.user.role !== "FARMER" && window.matchMedia("(min-width: 1024px)").matches) setSidebarExpanded((current) => !current);
    else setSidebarMobileOpen(true);
  }

  return (
    <DashboardPreferencesContext.Provider value={preferenceValue}>
    <div className="dashboard-shell min-h-screen bg-canvas" data-role={data.user.role} data-page={page}>
      <Sidebar mobileOpen={sidebarMobileOpen} expanded={data.user.role === "FARMER" || sidebarExpanded} user={data.user} page={page ? dashboardDestination(data.user.role, page).page : null} onClose={() => setSidebarMobileOpen(false)} onToggle={() => setSidebarExpanded((current) => !current)} onLogout={logout} />
      <div inert={sidebarMobileOpen} className={`workspace-shell-main min-w-0 ${sidebarExpanded ? "lg:pl-64" : "lg:pl-[76px]"}`}>
        <Topbar user={data.user} searchable={searchable} searchQuery={searchQuery} menuOpen={sidebarMobileOpen || sidebarExpanded} refreshing={refreshing} onSearchChange={(value) => setSearch({ path: pathname, value })} onMenuClick={handleMenuClick} onLogout={logout} />
        <main className="mx-auto max-w-[1500px] p-4 sm:p-6 lg:p-8">
          {(error || notice) && (
            <div className="modal-enter mb-4 flex items-center gap-3 rounded-lg border border-farm-200 bg-white px-4 py-2 text-sm">
              <p role={error ? "alert" : "status"} className="flex-1">{uiText(error || notice)}</p>
              <button onClick={() => { setError(""); setNotice(""); }} className="min-h-11 rounded-lg px-3 text-sm font-semibold">{uiText("Đóng")}</button>
            </div>
          )}
          <Reveal key={pathname} className="workspace-content">
            <DashboardContext.Provider value={{ data, onRefresh: refreshDashboard }}>
              {children}
            </DashboardContext.Provider>
          </Reveal>
        </main>
        {data.user.role === "FARMER" ? <details className="app-footer-details"><summary>{uiText("Thông tin FarmChain")}</summary><FarmFooter workspace/></details> : <FarmFooter workspace/>}
      </div>
      {data.user.role === "FARMER" && <FarmerNavigation page={page}/>}
      {!sidebarMobileOpen && <Suspense fallback={null}><WorkspaceAssistant key={data.user.id} data={data}/></Suspense>}
      <Suspense fallback={null}><GuidedOnboarding key={`${data.user.id}:${data.user.role}`} accountId={data.user.id} role={data.user.role}/></Suspense>
    </div>
    </DashboardPreferencesContext.Provider>
  );
}

function LoadingScreen() {
  const uiText = useT();
  return <main className="grid min-h-screen place-items-center bg-canvas p-6"><div className="text-center text-farm-800"><BrandMark className="mascot-float mx-auto size-14" /><p role="status" className="mt-4 font-semibold">{uiText("Đang tải FarmChain…")}</p></div></main>;
}


