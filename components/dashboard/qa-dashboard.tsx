"use client";
import { useT } from "@/components/language-provider";

import { LotEvidence } from "./farmer-evidence";
import { QaPackerIntegration } from "./qa-packer-integration";
import { useState } from "react";
import { formatDateTime, type Lot } from "@/lib/api";
import type { WorkflowAction } from "@/components/dashboard/dashboard-context";
import { EmptyState, lotWeight, StatusBadge } from "@/components/dashboard/dashboard-ui";

export function QaQueue({
  lots,
  actionBusy,
  onAction,
}: {
  lots: Lot[];
  actionBusy: string | null;
  onAction: (lot: Lot, action: WorkflowAction) => void;
}) {
  const uiText = useT();
  const [newestFirst, setNewestFirst] = useState(false);
  const reviewQueue = lots.filter((lot) => ["QA_PENDING","QA_REVIEWING","QA_RETEST_PENDING","QA_SUPPLEMENT"].includes(lot.status)).sort((a, b) => newestFirst ? b.updatedAt.localeCompare(a.updatedAt) : a.updatedAt.localeCompare(b.updatedAt));
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = reviewQueue.find((lot) => lot.id === selectedId) ?? reviewQueue[0] ?? null;

  if (!selected) return <EmptyState title={uiText("Không có hồ sơ phù hợp")} description={uiText("Thử đổi từ khóa hoặc tải lại hồ sơ chờ duyệt.")} />;

  return (
        <section data-reveal aria-label={uiText("Hàng đợi kiểm duyệt")} className="grid overflow-hidden rounded-2xl border border-slate-200 bg-white lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.4fr)]">
          <div className="border-b border-slate-200 p-4 lg:border-b-0 lg:border-r sm:p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
              {uiText("Cần kiểm tra (")}{reviewQueue.length})
            </div>
            <label className="mt-3 block text-sm font-semibold">{uiText("Sắp xếp hồ sơ")}<select className="field-control mt-1" value={newestFirst ? "newest" : "oldest"} onChange={(event) => setNewestFirst(event.target.value === "newest")}>
              <option value="oldest">{uiText("Cập nhật cũ nhất trước")}</option><option value="newest">{uiText("Cập nhật mới nhất trước")}</option>
            </select></label>
            <div className="mt-4 space-y-2">
              {reviewQueue.map((lot) => {
                const active = lot.id === selected.id;
                return (
                  <button
                    key={lot.id}
                    type="button"
                    onClick={() => setSelectedId(lot.id)}
                    aria-pressed={active}
                    className={`row-motion w-full rounded-lg border p-3 text-left ${active ? "border-farm-300 bg-farm-100" : "border-slate-200"}`}
                  >
                    <p className="ink-row-title text-base font-semibold text-slate-900">{lot.code}</p>
                    <p className="mt-1 truncate text-sm text-slate-600">{lot.name}</p>
                    <div className="mt-3"><StatusBadge lot={lot} /></div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="p-5 sm:p-6 lg:p-7">
            <QaLotDetail key={selected.id} lot={selected} busy={actionBusy === selected.id} onAction={onAction} />
          </div>
        </section>
  );
}

function QaLotDetail({ lot, busy, onAction }: { lot: Lot; busy: boolean; onAction: (lot: Lot, action: WorkflowAction) => void }) {
  const uiText = useT();
  const weight = lotWeight(lot);
  return (
    <div className="modal-enter">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-sm font-semibold text-farm-700">{lot.code}</p>
          <h2 className="mt-1 text-xl font-bold tracking-[-0.03em] text-slate-950">{lot.name}</h2>
          <p className="mt-2 text-base text-slate-600">{lot.crop} · {lot.area}</p>
        </div>
        <StatusBadge lot={lot} />
      </div>

      <dl className="mt-6 grid gap-4 rounded-xl bg-slate-50 p-5 sm:grid-cols-3">
        <div><dt className="text-sm text-slate-500">{uiText("Khối lượng")}</dt><dd className="mt-1 font-semibold text-slate-900">{weight.value} kg</dd></div>
        <div><dt className="text-sm text-slate-500">{uiText("Thu hoạch")}</dt><dd className="mt-1 font-semibold text-slate-900">{lot.harvestDate}</dd></div>
        <div><dt className="text-sm text-slate-500">{uiText("Phiên bản hồ sơ")}</dt><dd className="mt-1 font-semibold text-slate-900">v{lot.version}</dd></div>
      </dl>
      <div className="farmer-workspace"><LotEvidence key={lot.id} lotId={lot.id} readOnly /></div>
      <p className="mt-3 text-sm text-slate-600">{uiText("Cập nhật lần cuối: ")}<time dateTime={lot.updatedAt}>{formatDateTime(lot.updatedAt, uiText.locale)}</time></p>
      {lot.kind==="FINISHED"&&<QaPackerIntegration lot={lot}/>}

      <div className="mt-6 grid gap-3 sm:grid-cols-2">
        <button
          type="button"
          disabled={busy||lot.status==="QA_SUPPLEMENT"}
          onClick={() => onAction(lot, "reject")}
          className="action-motion min-h-11 rounded-lg border border-farm-700 bg-white px-4 text-sm font-semibold text-farm-900 hover:bg-farm-50 disabled:opacity-60"
        >
          {uiText("Từ chối ")}</button>
        <button
          type="button"
          disabled={busy||lot.status==="QA_SUPPLEMENT"}
          onClick={() => onAction(lot, "approve")}
          className="action-motion min-h-11 rounded-lg bg-farm-700 px-4 text-sm font-semibold text-white hover:bg-farm-800 disabled:opacity-60"
        >
          {uiText("Phê duyệt ")}</button>
      </div>

    </div>
  );
}
