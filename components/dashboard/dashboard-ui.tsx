"use client";
import { useT } from "@/components/language-provider";

import { useState } from "react";
import { motion } from "motion/react";
import Link from "next/link";
import { useFarmMotion } from "@/components/motion-preference";
import { useDashboardPreferences, type DashboardLocale } from "@/components/dashboard/dashboard-preferences";
import type { DashboardData, Lot } from "@/lib/api";
import { formatDateTime } from "@/lib/api";

const statusStyles: Record<string, string> = {
  APPROVED: "border-farm-700 bg-farm-700 text-white",
  REJECTED: "border-farm-700 bg-white text-farm-950",
  HANDOVER_PENDING: "border-farm-300 bg-farm-100 text-farm-950",
  QA_PENDING: "border-farm-300 bg-farm-100 text-farm-950",
};

export function StatusBadge({ lot }: { lot: Lot }) {
  const uiText = useT();
  const { locale } = useDashboardPreferences();
  return (
    <span className={`inline-flex min-h-7 items-center rounded border px-2.5 py-1 text-xs font-semibold ${statusStyles[lot.status] ?? "border-slate-200 bg-canvas text-slate-800"}`}>
      {uiText(statusLabel(lot, locale))}
    </span>
  );
}

export function DashboardHeader({
  title,
  action,
  mascot,
}: {
  title: string;
  action?: React.ReactNode;
  mascot?: React.ReactNode;
}) {
  const uiText = useT();
  return (
    <section id="overview" className="grid items-center gap-4 border-b border-farm-200 pb-4 text-farm-950 sm:gap-6 sm:pb-5 min-[900px]:grid-cols-[minmax(0,1fr)_minmax(0,19rem)]">
      <div className="min-w-0">
        <h1 className="workspace-title">{uiText(title)}</h1>
        {action && <div className="mt-3">{action}</div>}
      </div>
      {mascot && <div className="min-w-0 max-w-[20rem] min-[900px]:justify-self-end">{mascot}</div>}
    </section>
  );
}

export function MetricStrip({ stats }: { stats: Pick<DashboardData["stats"][number], "label" | "value" | "unit">[] }) {
  const uiText = useT();
  const { locale } = useDashboardPreferences();
  return (
    <section data-reveal aria-label={locale === "vi" ? uiText("Số liệu tổng quan") : "Overview metrics"} className="overflow-hidden rounded-2xl border border-farm-200 bg-white shadow-card">
      <div className="grid grid-cols-2 gap-px bg-farm-200 min-[900px]:grid-cols-4">
        {stats.slice(0, 4).map((stat, index) => (
          <article
            key={stat.label}
            className="min-w-0 bg-white p-3.5 sm:p-4"
          >
            <p className="text-sm font-medium text-slate-700">{stat.label}</p>
            <div className="metric-value mt-2 flex flex-wrap items-baseline gap-x-2" style={{ "--metric-index": index } as React.CSSProperties}>
              <span className="text-3xl font-bold leading-none tracking-tight text-farm-800 tabular-nums sm:text-4xl">{stat.value}</span>
              <span className="text-sm text-slate-600">{stat.unit}</span>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

const actionNamesVi: Record<string, string> = {
  DEMO_LOGIN: "Đăng nhập demo", DEMO_SESSION_SWITCH: "Chuyển phiên demo", LOT_CREATED: "Tạo lô", LOT_HANDOVER: "Bàn giao",
  LOT_RECEIVED: "Tiếp nhận", PACKAGING_COMPLETED: "Đóng gói", QA_APPROVED: "QA phê duyệt", QA_REJECTED: "QA từ chối",
};

const actionNamesEn: Record<string, string> = {
  DEMO_LOGIN: "Demo login", DEMO_SESSION_SWITCH: "Demo session switch", LOT_CREATED: "Lot created", LOT_HANDOVER: "Handover",
  LOT_RECEIVED: "Received", PACKAGING_COMPLETED: "Packaging completed", QA_APPROVED: "QA approved", QA_REJECTED: "QA rejected",
};
const auditRolesVi: Record<string, string> = { FARMER: "Nông hộ / HTX", PACKER: "Cơ sở đóng gói", QA: "Bộ phận QA", ADMIN: "Quản trị" };
const auditRolesEn: Record<string, string> = { FARMER: "Farmer / Cooperative", PACKER: "Packer", QA: "QA team", ADMIN: "Administrator" };

function activityTitle(item: DashboardData["activities"][number], locale: DashboardLocale) {
  if (item.action !== "DEMO_LOGIN" && item.action !== "DEMO_SESSION_SWITCH") return item.title;
  const roles = locale === "vi" ? auditRolesVi : auditRolesEn;
  return item.title.replace(/\b(FARMER|PACKER|QA|ADMIN)$/, (role) => roles[role]);
}

export function LotProgress({ lots }: { lots: Lot[] }) {
  const uiText = useT();
  const { locale } = useDashboardPreferences();
  const groups = new Map<string, { label: string; count: number }>();
  for (const lot of lots) {
    const group = groups.get(lot.status);
    if (group) group.count++;
    else groups.set(lot.status, { label: lot.statusLabel, count: 1 });
  }
  return (
    <section data-reveal className="rounded-xl border border-farm-200 bg-white p-4 sm:p-5">
      <h2 className="text-lg font-bold">{locale === "vi" ? uiText("Tiến độ lô nông sản") : "Agricultural lot progress"}</h2>
      {lots.length ? <ul className="mt-4 space-y-3">
        {Array.from(groups, ([status, { label, count }], index) => (
          <li key={status}>
            <div className="flex justify-between gap-2 text-sm"><span>{uiText(locale === "vi" ? label : statusLabel({ status, statusLabel: label } as Lot, locale))}</span><strong>{count} {locale === "vi" ? uiText("lô") : "lots"}</strong></div>
            <div aria-hidden="true" className="mt-1.5 h-2 overflow-hidden rounded bg-farm-100"><div className="lot-progress-fill h-full rounded bg-farm-600" style={{ width: `${count / lots.length * 100}%`, "--metric-index": `${index * 70}ms` } as React.CSSProperties} /></div>
          </li>
        ))}
      </ul> : <p className="mt-3 text-sm text-slate-600">{locale === "vi" ? uiText("Chưa có lô trong phạm vi tài khoản.") : "No lots are available within this account's scope."}</p>}
    </section>
  );
}

export function ActivityPanel({ activities, compact = false }: { activities: DashboardData["activities"]; compact?: boolean }) {
  const uiText = useT();
  const { locale } = useDashboardPreferences();
  const [query, setQuery] = useState("");
  const [action, setAction] = useState("");
  const reduced = useFarmMotion();
  const actions = Array.from(new Set(activities.map((item) => item.action)));
  const normalized = query.trim().toLocaleLowerCase(locale);
  const visible = activities.filter((item) => (!action || item.action === action) && (!normalized || activityTitle(item, locale).toLocaleLowerCase(locale).includes(normalized)));
  return (
    <section data-reveal aria-label={locale === "vi" ? uiText("Hoạt động gần đây") : "Recent activity"} className="rounded-2xl border border-farm-200 bg-white p-4 shadow-card sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-bold">{locale === "vi" ? uiText("Hoạt động gần đây") : "Recent activity"}</h2>
        {compact && <Link className="action-motion text-sm font-semibold text-farm-800 hover:underline" href="/dashboard/nhat-ky">{locale === "vi" ? uiText("Mở nhật ký") : "Open log"} →</Link>}
      </div>
      {!compact && <div className="my-4 grid gap-3 sm:grid-cols-2">
        <label className="text-sm font-semibold">{locale === "vi" ? uiText("Tìm hoạt động") : "Search activity"}<input type="search" className="field-control mt-1" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={locale === "vi" ? uiText("Nhập mã lô hoặc nội dung") : "Enter lot code or content"} /></label>
        <label className="text-sm font-semibold">{locale === "vi" ? uiText("Loại hoạt động") : "Activity type"}<select className="field-control mt-1" value={action} onChange={(event) => setAction(event.target.value)}>
          <option value="">{locale === "vi" ? uiText("Tất cả hoạt động") : "All activities"}</option>
          {actions.map((item) => <option key={item} value={item}>{(locale === "vi" ? actionNamesVi : actionNamesEn)[item] ?? item}</option>)}
        </select></label>
        <p role="status" className="text-sm text-slate-600">{locale === "vi" ? uiText("Hiển thị") : "Showing"} <span key={visible.length} className="result-change inline-block">{visible.length}</span> / {activities.length} {locale === "vi" ? uiText("hoạt động gần đây") : "recent activities"}</p>
      </div>}
        {visible.length ? (
          <ol className="divide-y divide-slate-100">
            {visible.map((item) => (
              <motion.li key={item.id} layout={reduced ? false : "position"} transition={{ layout: { type: "spring", stiffness: 340, damping: 31 } }} className="list-item-enter ink-row row-motion flex gap-3 py-4 last:pb-0">
                <span className="mt-2 size-2 shrink-0 rounded-full bg-farm-600" aria-hidden="true" />
                <div className="min-w-0">
                  <p className="ink-row-title text-sm font-medium leading-6 text-slate-800">{activityTitle(item, locale)}</p>
                  <p className="mt-1 text-sm text-slate-600"><time dateTime={item.time}>{formatDateTime(item.time, uiText.locale)}</time></p>
                </div>
              </motion.li>
            ))}
          </ol>
        ) : (
          <p className="mt-3 rounded-lg bg-farm-50 p-3 text-sm text-slate-600">{activities.length ? (locale === "vi" ? uiText("Không có hoạt động phù hợp với bộ lọc.") : "No activity matches the current filters.") : (locale === "vi" ? uiText("Chưa có hoạt động trong phạm vi tài khoản.") : "No activity is available within this account's scope.")}</p>
        )}
    </section>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  const uiText = useT();
  return (
    <div className="modal-enter rounded-xl border border-dashed border-slate-300 bg-slate-50 px-5 py-8 text-center">
      <p className="font-semibold text-slate-800">{uiText(title)}</p>
      <p className="mt-1 text-sm leading-6 text-slate-500">{description}</p>
    </div>
  );
}

export function lotWeight(lot: Lot) {
  if (lot.packagedKg !== null) return { value: lot.packagedKg, label: "đã đóng gói" };
  if (lot.receivedKg !== null) return { value: lot.receivedKg, label: "thực nhận" };
  return { value: lot.quantityKg, label: "dự kiến" };
}

function statusLabel(lot: Pick<Lot, "status" | "statusLabel">, locale: DashboardLocale) {
  if (locale === "vi") return lot.statusLabel;
  return ({ CULTIVATING: "Cultivating", HANDOVER_PENDING: "Awaiting receipt", RECEIVED: "Received", QA_PENDING: "Awaiting QA", APPROVED: "Approved", REJECTED: "Rejected" } as Record<string, string>)[lot.status] ?? lot.statusLabel;
}

