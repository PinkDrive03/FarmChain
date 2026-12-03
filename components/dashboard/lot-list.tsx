"use client";
import { useT } from "@/components/language-provider";

import { useState } from "react";
import Link from "next/link";
import { AnimatePresence } from "motion/react";
import { LotTable } from "@/components/dashboard/lot-table";
import { ModalFrame } from "@/components/dashboard/modal-frame";
import { StatusBadge } from "@/components/dashboard/dashboard-ui";
import type { WorkflowAction } from "@/components/dashboard/dashboard-context";
import { formatDateTime, type Lot, type Role } from "@/lib/api";

export function LotList({ lots, allLots, role, actionBusy, onAction }: {
  lots: Lot[];
  allLots: Lot[];
  role: Role;
  actionBusy: string | null;
  onAction: (lot: Lot, action: WorkflowAction) => void;
}) {
  const uiText = useT();
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("recent");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const statuses = Array.from(new Map(allLots.map((lot) => [lot.status, lot.statusLabel])));
  const visible = lots.filter((lot) => !status || lot.status === status);
  if (sort === "code") visible.sort((a, b) => a.code.localeCompare(b.code, "vi", { numeric: true }));
  else if (sort === "weight") visible.sort((a, b) => b.quantityKg - a.quantityKg);
  else visible.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  const selected = allLots.find((lot) => lot.id === selectedId);

  return (
    <>
      <section data-reveal aria-label={uiText("Danh sách lô")} className="min-w-0 rounded-xl border border-farm-200 bg-white p-4 sm:p-5">
      <div className="mb-4 grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] xl:grid-cols-[minmax(0,16rem)_minmax(0,19rem)_1fr]">
        <label className="min-w-0 text-sm font-semibold">
          {uiText("Trạng thái ")}<select value={status} onChange={(event) => setStatus(event.target.value)} className="field-control mt-1">
            <option value="">{uiText("Tất cả trạng thái")}</option>
            {statuses.map(([value, label]) => <option key={value} value={value}>{uiText(label)}</option>)}
          </select>
        </label>
        <label className="min-w-0 text-sm font-semibold">
          {uiText("Sắp xếp ")}<select value={sort} onChange={(event) => setSort(event.target.value)} className="field-control mt-1">
            <option value="recent">{uiText("Cập nhật gần nhất")}</option>
            <option value="code">{uiText("Theo mã lô")}</option>
            <option value="weight">{uiText("Khối lượng dự kiến giảm dần")}</option>
          </select>
        </label>
        <p role="status" className="text-sm text-slate-600 tabular-nums sm:col-span-2 xl:col-span-1 xl:justify-self-end xl:py-2"><span key={visible.length} className="result-change inline-block">{visible.length}</span> / {allLots.length} {uiText(" lô")}</p>
      </div>
      <LotTable lots={visible} sortOrder={sort} role={role} actionBusy={actionBusy} onAction={onAction} onDetails={(lot) => setSelectedId(lot.id)} />
      </section>
      <AnimatePresence>
      {selected && (
        <ModalFrame key={selected.id} titleId="lot-details-title" onClose={() => setSelectedId(null)} wide>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="break-all text-sm font-semibold text-farm-700">{selected.code}</p>
              <h2 id="lot-details-title" className="modal-title mt-1 break-words font-bold">{selected.name}</h2>
            </div>
            <button type="button" className="action-motion min-h-10 rounded-lg border border-farm-200 px-3 text-sm font-semibold" onClick={() => setSelectedId(null)}>{uiText("Đóng")}</button>
          </div>
          <div className="mt-4"><StatusBadge lot={selected} /></div>
          <dl className="mt-5 grid grid-cols-2 gap-3">
            {[
              [uiText("Cây trồng"), selected.crop], [uiText("Vùng trồng"), selected.area], [uiText("Ngày thu hoạch"), selected.harvestDate],
              [uiText("Khối lượng dự kiến"), `${selected.quantityKg} kg`],
              [uiText("Khối lượng thực nhận"), selected.receivedKg === null ? uiText("Chưa tiếp nhận") : `${selected.receivedKg} kg`],
              [uiText("Khối lượng đóng gói"), selected.packagedKg === null ? uiText("Chưa đóng gói") : `${selected.packagedKg} kg`],
              [uiText("Cập nhật"), formatDateTime(selected.updatedAt, uiText.locale)],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg bg-farm-50 p-3">
                <dt className="text-sm text-slate-600">{uiText(label)}</dt><dd className="mt-1 break-words text-sm font-semibold">{value}</dd>
              </div>
            ))}
          </dl>
          {["APPROVED", "REJECTED"].includes(selected.status) && <Link className="action-motion mt-4 inline-flex min-h-10 items-center text-sm font-semibold text-farm-800 underline underline-offset-4" href={`/trace/${encodeURIComponent(selected.code)}`}>{uiText("Xem hồ sơ công khai →")}</Link>}
        </ModalFrame>
      )}
      </AnimatePresence>
    </>
  );
}
