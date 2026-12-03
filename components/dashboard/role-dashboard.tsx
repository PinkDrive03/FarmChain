"use client";
import { useT } from "@/components/language-provider";

import Link from "next/link";
import { ControlTower } from "./control-tower";
import { Suspense } from "react";
import { FarmerDashboard } from "./farmer-dashboard";
import { PackerWorkspace } from "./packer-workspace";
import { QualityWorkspace } from "./quality-workspace";
import type { Lot, Role } from "@/lib/api";
import { canViewPage, dashboardHref, dashboardPages, navigationForRole, overviewPage, type DashboardPage } from "@/lib/rbac";
import { useDashboard } from "@/components/dashboard/dashboard-context";
import { dashboardText, overviewTitle, pageLabel, useDashboardPreferences, type DashboardLocale } from "@/components/dashboard/dashboard-preferences";
import { ActivityPanel, DashboardHeader, LotProgress, MetricStrip } from "@/components/dashboard/dashboard-ui";
import { GrowingAreaPanel } from "@/components/dashboard/growing-area-panel";
import { LotList } from "@/components/dashboard/lot-list";
import { PackerQueue } from "@/components/dashboard/packer-dashboard";
import { QaQueue } from "@/components/dashboard/qa-dashboard";
import { DashboardMascot } from "@/components/mascot/dashboard-mascot";
import type { MascotVariant } from "@/components/mascot/farmchain-mascot";

const rolePresentation: Record<Role, { mascot: MascotVariant }> = {
  FARMER: { mascot: "farmer" },
  PACKER: { mascot: "packer" },
  QA: { mascot: "qa" },
  ADMIN: { mascot: "admin" },
  CUSTOMER: { mascot: "buyer" },
};

const primaryButton = "action-motion inline-flex min-h-11 items-center rounded-lg bg-farm-900 px-4 text-sm font-semibold text-white hover:bg-farm-700";

export function RoleDashboard({ page }: { page: DashboardPage }) {
  const uiText = useT();
  const { data, searchQuery, actionBusy, onAction, onRefresh } = useDashboard();
  const { locale } = useDashboardPreferences();
  const { role } = data.user;
  const overviewHref = dashboardHref(overviewPage);
  const navigation = navigationForRole(role);

  if (!canViewPage(role, page)) {
    return (
      <div className="farm-dots rounded-lg border border-slate-200 p-6 sm:p-9">
        <h1 className="workspace-title">{dashboardText(locale, "denied")}</h1>
        <Link href={overviewHref} className={`mt-6 ${primaryButton}`}>{dashboardText(locale, "back")}</Link>
      </div>
    );
  }

  if (role === "ADMIN") return <Suspense fallback={<p>{uiText("Đang tải Control Tower…")}</p>}><ControlTower page={page}/></Suspense>;
  if (role === "FARMER") return <Suspense fallback={<p role="status">{uiText("Đang tải không gian canh tác…")}</p>}><FarmerDashboard page={page} /></Suspense>;
  if (role === "PACKER") return <Suspense fallback={<p role="status">{uiText("Đang tải kho và bàn giao…")}</p>}><PackerWorkspace page={page}/></Suspense>;
  if (role === "QA") return <Suspense fallback={<p role="status">{uiText("Đang tải không gian kiểm định…")}</p>}><QualityWorkspace page={page === "ho-so-qa" ? "chung-nhan" : page === "vung-trong" ? "truy-vet-nguon-goc" : page}/></Suspense>;

  if (page === overviewPage) {
    const presentation = rolePresentation[role];
    const shortcuts = navigation.filter((item) => item.page !== overviewPage);
    const quickLinks = shortcuts.slice(1);
    const baseStats = translateStats(data.stats, locale);
    const stats = baseStats;

    return (
      <>
        <DashboardHeader
          title={overviewTitle(locale, role)}
          mascot={<DashboardMascot variant={presentation.mascot} restingState="idle" messages={roleMessages(role, data.lots, locale)} />}
          action={role === "CUSTOMER"
              ? <Link className={primaryButton} href="/trace">{dashboardText(locale, "trace")}</Link>
              : <Link className={primaryButton} href={shortcuts[0].href}>{pageLabel(locale, shortcuts[0].page, role)}</Link>}
        />
        <nav aria-label={uiText("Lối tắt")} className="my-4 flex flex-wrap gap-2">
          {quickLinks.map((item) => (
            <Link
              key={item.page}
              href={item.href}
              className="workspace-quick-link inline-flex min-h-11 items-center rounded-lg border border-farm-200 bg-white px-3 py-2 text-sm font-semibold text-farm-900 hover:border-farm-400 hover:bg-farm-50"
            >
              {pageLabel(locale, item.page, role)}
            </Link>
          ))}
        </nav>
        <MetricStrip stats={stats} />
        <div className="mt-5 grid items-start gap-5 min-[900px]:grid-cols-2">
          <LotProgress lots={data.lots} />
          <ActivityPanel activities={data.activities.filter(({ action }) => action !== "DEMO_LOGIN" && action !== "DEMO_SESSION_SWITCH").slice(0, 3)} compact />
        </div>
      </>
    );
  }

  const normalizedQuery = searchQuery.trim().toLocaleLowerCase("vi");
  const pageLots = page === "ho-so-qa" ? data.lots.filter(({ status }) => status === "APPROVED" || status === "REJECTED") : data.lots;
  const lots = normalizedQuery
    ? pageLots.filter((lot) =>
        [lot.code, lot.name, lot.crop, lot.area, lot.statusLabel].join(" ").toLocaleLowerCase("vi").includes(normalizedQuery))
    : pageLots;
  const title = pageLabel(locale, page, role);

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-3 border-b border-farm-200 pb-4 sm:pb-5">
        <div className="min-w-0">
          <Link href={overviewHref} className="inline-flex min-h-8 items-center text-sm font-semibold text-farm-700 hover:underline">{dashboardText(locale, "backOverview")}</Link>
          <h1 className="workspace-title mt-1 text-farm-950">{uiText(title)}</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={onRefresh} className="action-motion min-h-11 rounded-lg border border-slate-300 bg-white px-3 text-sm font-semibold text-farm-900 hover:bg-farm-50">{dashboardText(locale, "refresh")}</button>
        </div>
      </header>
      <div className="mt-5">
        {page === "nhat-ky" && <ActivityPanel activities={data.activities} />}
        {page === "vung-trong" && <GrowingAreaPanel areas={data.growingAreas ?? []} entries={data.cultivationLogs ?? []} role={role} />}
        {page === "tiep-nhan-dong-goi" && <PackerQueue lots={lots} actionBusy={actionBusy} onAction={onAction} />}
        {page === "kiem-duyet" && <QaQueue lots={lots} actionBusy={actionBusy} onAction={onAction} />}
        {(page === "lo-nong-san" || page === "ho-so-qa") && (
          <LotList lots={lots} allLots={pageLots} role={role} actionBusy={actionBusy} onAction={onAction} />
        )}
      </div>
    </>
  );
}

function roleMessages(role: Role, lots: Lot[], locale: DashboardLocale): string[] {
  if (locale === "en") {
    if (role === "FARMER") return [`You have ${lots.filter((lot) => lot.status === "CULTIVATING").length} lots under cultivation.`, "Use Handover when a lot is ready for the next step."];
    if (role === "PACKER") return [`${lots.filter((lot) => lot.status === "HANDOVER_PENDING" || lot.status === "RECEIVED").length} lots need receiving or packaging.`, "Verify the received quantity before continuing."];
    if (role === "QA") return [`${lots.filter((lot) => ["QA_PENDING", "QA_REVIEWING", "QA_SUPPLEMENT", "QA_RETEST_PENDING"].includes(lot.status)).length} dossiers await review.`, "Always record a clear reason when rejecting a dossier."];
    if (role === "CUSTOMER") return ["Scan a QR code or enter a lot code to view its verified journey.", `${lots.length} products are available for public traceability.`];
    return [`The system is monitoring ${lots.length} agricultural lots.`, "Open the activity log to review recent actions."];
  }
  if (role === "FARMER") {
    return [`Bạn có ${lots.filter((lot) => lot.status === "CULTIVATING").length} lô đang canh tác.`, "Khi lô sẵn sàng, chọn Bàn giao trong danh sách."];
  }
  if (role === "PACKER") {
    const pending = lots.filter((lot) => lot.status === "HANDOVER_PENDING" || lot.status === "RECEIVED").length;
    return [`${pending} lô đang cần tiếp nhận hoặc đóng gói.`, "Kiểm tra khối lượng thực nhận trước khi chuyển bước."];
  }
  if (role === "QA") {
    return [`${lots.filter((lot) => ["QA_PENDING", "QA_REVIEWING", "QA_SUPPLEMENT", "QA_RETEST_PENDING"].includes(lot.status)).length} hồ sơ đang chờ duyệt.`, "Ghi rõ lý do khi từ chối hồ sơ nhé!"];
  }
  if (role === "CUSTOMER") {
    return ["Quét QR hoặc nhập mã lô để xem hành trình thực tế.", `${lots.length} sản phẩm đã đủ điều kiện công khai.`];
  }
  return [`Hệ thống đang theo dõi ${lots.length} lô nông sản.`, "Xem Nhật ký hệ thống để tra lại các thao tác gần đây."];
}

function translateStats(stats: ReturnType<typeof useDashboard>["data"]["stats"], locale: DashboardLocale) {
  if (locale === "vi") return stats;
  const labels: Record<string, string> = {
    "Lô trong phạm vi": "Lots in scope",
    "Đang chờ xử lý": "Awaiting action",
    "Đã phê duyệt": "Approved",
    "Khối lượng": "Total weight",
  };
  const units: Record<string, string> = { "lô": "lots" };
  return stats.map((stat) => ({ ...stat, label: labels[stat.label] ?? stat.label, unit: units[stat.unit] ?? stat.unit }));
}
