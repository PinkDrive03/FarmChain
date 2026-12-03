"use client";
import { useT } from "@/components/language-provider";
import {useLanguage} from "@/components/language-provider";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { AnimatePresence } from "motion/react";
import { BrandMark } from "@/components/brand-logo";
import { WorkspaceAssistant } from "@/components/mascot/workspace-assistant";
import { FarmerNavigation } from "./farmer-navigation";
import { Reveal } from "@/components/page-motion";
import { LoginScreen } from "@/components/auth/login-screen";
import { CreateLotModal, type CreateLotInput } from "@/components/dashboard/create-lot-modal";
import { DashboardContext, type WorkflowAction } from "@/components/dashboard/dashboard-context";
import {
  DashboardPreferencesContext,
  type DashboardAccent,
  type DashboardAppearance,
  type DashboardLocale,
} from "@/components/dashboard/dashboard-preferences";
import { Sidebar } from "@/components/dashboard/sidebar";
import { Topbar } from "@/components/dashboard/topbar";
import { WorkflowActionModal, type WorkflowFormInput } from "@/components/dashboard/workflow-action-modal";
import { api, ApiError, type Account, type DashboardData, type Lot } from "@/lib/api";
import { canViewPage, dashboardHref, dashboardPageFromPath, dashboardPages, loginPath, overviewPage } from "@/lib/rbac";

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const uiText = useT();
  const pathname = usePathname();
  const router = useRouter();
  const page = dashboardPageFromPath(pathname);
  const [data, setData] = useState<DashboardData | null>(null);
  const [accounts, setAccounts] = useState<Account[]>([]);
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
  const [createOpen, setCreateOpen] = useState(false);
  const [workflow, setWorkflow] = useState<{ lot: Lot; action: WorkflowAction } | null>(null);
  const [search, setSearch] = useState({ path: "", value: "" });
  const [actionBusy, setActionBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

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
      window.localStorage.removeItem("farmchain-dashboard-preferences");
    } finally {
      setPreferencesReady(true);
    }
  }, []);

  useEffect(() => {
    if (!preferencesReady) return;
    document.documentElement.lang = locale;
    document.documentElement.dataset.theme = accent;
    document.documentElement.dataset.mode = data?.user.role === "FARMER" ? "light" : appearance;
    window.localStorage.setItem("farmchain-dashboard-preferences", JSON.stringify({ locale, accent, appearance, sidebarOpen: sidebarExpanded }));
  }, [accent, appearance, locale, preferencesReady, sidebarExpanded, data?.user.role]);

  const loadDashboard = useCallback(async (signal?: AbortSignal) => {
    const version = sessionVersion.current;
    const dashboard = await api<DashboardData>("/api/dashboard", { signal, cache: "no-store" });
    if (!signal?.aborted && version === sessionVersion.current) setData(dashboard);
    return dashboard;
  }, []);

  useEffect(() => {
    const request = new AbortController();
    async function bootstrap() {
      setLoading(true);
      setError("");
      const accountsRequest = api<{ accounts: Account[] }>("/api/demo/accounts", { signal: request.signal })
        .then((demo) => { if (!request.signal.aborted) setAccounts(demo.accounts); })
        .catch(() => {});
      try {
        await loadDashboard(request.signal);
      } catch (reason) {
        if (!request.signal.aborted && !(reason instanceof ApiError && reason.status === 401)) {
          setError(reason instanceof Error ? reason.message : "Không thể tải Dashboard.");
        }
      } finally {
        await accountsRequest;
        if (!request.signal.aborted) setLoading(false);
      }
    }
    void bootstrap();
    return () => request.abort();
  }, [loadDashboard]);

  useEffect(() => {
    if (loading) return;
    if (!data) {
      if (pathname === loginPath) {
        signedOutHere.current = false;
        return;
      }
      const next = page && !signedOutHere.current ? `?next=${encodeURIComponent(dashboardHref(page))}` : "";
      router.replace(`${loginPath}${next}`);
      return;
    }
    if (data.user.role === "CUSTOMER") {router.replace("/trace");return;}
    if (pathname === loginPath) {
      const next = new URLSearchParams(window.location.search).get("next");
      const target = next ? dashboardPageFromPath(next) : null;
      router.replace(dashboardHref(target && canViewPage(data.user.role, target) ? target : overviewPage));
    }
  }, [data, loading, page, pathname, router]);

  async function loginWithCredentials(email: string, password: string) {
    setCredentialsBusy(true);
    setError("");
    try {
      await api("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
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
      setCreateOpen(false);
      setWorkflow(null);
      setActionBusy(null);
      setNotice("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể đăng xuất. Vui lòng thử lại.");
    }
  }

  async function createLot(input: CreateLotInput) {
    const version = sessionVersion.current;
    await api("/api/lots", { method: "POST", body: JSON.stringify(input) });
    if (version !== sessionVersion.current) return;
    await loadDashboard();
    if (version === sessionVersion.current) setNotice(`Đã tạo lô ${input.code}.`);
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

  async function runAction(lot: Lot, action: WorkflowAction, input: WorkflowFormInput) {
    const version = sessionVersion.current;
    setActionBusy(lot.id);
    setError("");
    const headers = { "Idempotency-Key": crypto.randomUUID() };
    let path = "";
    let body: Record<string, unknown> = { expected_version: lot.version };

    if (action === "handover") path = `/api/lots/${lot.id}/handover`;
    if (action === "reject-handover") {
      path = `/api/lots/${lot.id}/reject-handover`;
      body = { ...body, reason: input.reason ?? "" };
    }
    if (action === "receive") {
      path = `/api/lots/${lot.id}/receive`;
      body = { ...body, received_kg: input.receivedKg ?? 0 };
    }
    if (action === "package") {
      path = `/api/lots/${lot.id}/package`;
      body = {
        ...body,
        packaged_kg: input.packagedKg ?? 0,
        handler_name: input.handlerName ?? "",
        steps: input.steps ?? "",
      };
    }
    if (action === "approve" || action === "reject") {
      path = `/api/lots/${lot.id}/qa-review`;
      body = {
        ...body,
        decision: action === "approve" ? "APPROVED" : "REJECTED",
        reason: input.reason ?? "",
        ...(input.checklistResults?{checklist_results:input.checklistResults}:{}),
      };
    }

    try {
      await api(path, { method: "POST", headers, body: JSON.stringify(body) });
      if (version !== sessionVersion.current) return;
      await loadDashboard();
      if (version !== sessionVersion.current) return;
      setWorkflow(null);
      setNotice(`${actionLabel(action)} lô ${lot.code} thành công.`);
    } catch (reason) {
      if (version === sessionVersion.current) setError(reason instanceof Error ? reason.message : "Không thể cập nhật lô.");
    } finally {
      if (version === sessionVersion.current) setActionBusy(null);
    }
  }

  const preferenceValue = useMemo(() => ({ locale, accent, appearance, setLocale, setAccent, setAppearance }), [accent, appearance, locale]);

  if (loading || (!data && pathname !== loginPath) || (data && !page)) return <LoadingScreen />;
  if (!data) {
    return (
      <LoginScreen
        accounts={accounts}
        credentialsBusy={credentialsBusy}
        error={error}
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
      <Sidebar mobileOpen={sidebarMobileOpen} expanded={data.user.role === "FARMER" || sidebarExpanded} user={data.user} page={page} onClose={() => setSidebarMobileOpen(false)} onToggle={() => setSidebarExpanded((current) => !current)} onLogout={logout} />
      <div inert={sidebarMobileOpen} className={`workspace-shell-main min-w-0 ${sidebarExpanded ? "lg:pl-64" : "lg:pl-[76px]"}`}>
        <Topbar user={data.user} searchable={searchable} searchQuery={searchQuery} menuOpen={sidebarMobileOpen || sidebarExpanded} refreshing={refreshing} onSearchChange={(value) => setSearch({ path: pathname, value })} onMenuClick={handleMenuClick} />
        <main className="mx-auto max-w-[1500px] p-4 sm:p-6 lg:p-8">
          {(error || notice) && (
            <div className="modal-enter mb-4 flex items-center gap-3 rounded-lg border border-farm-200 bg-white px-4 py-2 text-sm">
              <p role={error ? "alert" : "status"} className="flex-1">{uiText(error || notice)}</p>
              <button onClick={() => { setError(""); setNotice(""); }} className="min-h-11 rounded-lg px-3 text-sm font-semibold">{uiText("Đóng")}</button>
            </div>
          )}
          <Reveal key={pathname} className="workspace-content">
            <DashboardContext.Provider value={{ data, searchQuery, actionBusy, onCreateLot: () => setCreateOpen(true), onAction: (lot, action) => setWorkflow({ lot, action }), onRefresh: refreshDashboard }}>
              {children}
            </DashboardContext.Provider>
          </Reveal>
        </main>
      </div>
      {data.user.role === "FARMER" && <FarmerNavigation page={page} menuOpen={sidebarMobileOpen} onMenu={() => setSidebarMobileOpen(true)}/>}
      <div hidden={sidebarMobileOpen}><WorkspaceAssistant key={data.user.id} data={data}/></div>
      <AnimatePresence>
        {createOpen && <CreateLotModal key="create-lot" areas={data.growingAreas ?? []} onClose={() => setCreateOpen(false)} onCreate={createLot} />}
        {workflow && (
          <WorkflowActionModal
            key={`${workflow.lot.id}-${workflow.action}`}
            lot={workflow.lot}
            action={workflow.action}
            user={data.user}
            busy={actionBusy === workflow.lot.id}
            onClose={() => setWorkflow(null)}
            onConfirm={(input) => runAction(workflow.lot, workflow.action, input)}
          />
        )}
      </AnimatePresence>
    </div>
    </DashboardPreferencesContext.Provider>
  );
}

function actionLabel(action: WorkflowAction) {
  return ({ "reject-handover": "Từ chối bàn giao", handover: "Bàn giao", receive: "Tiếp nhận", package: "Đóng gói", approve: "Phê duyệt", reject: "Từ chối" })[action];
}

function LoadingScreen() {
  const uiText = useT();
  return <main className="grid min-h-screen place-items-center bg-canvas p-6"><div className="text-center text-farm-800"><BrandMark className="mascot-float mx-auto size-14" /><p role="status" className="mt-4 font-semibold">{uiText("Đang tải FarmChain…")}</p></div></main>;
}


