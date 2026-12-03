"use client";
import { useT } from "@/components/language-provider";

import { useState } from "react";
import type { Lot } from "@/lib/api";
import type { WorkflowAction } from "@/components/dashboard/dashboard-context";
import {
  EmptyState,
  lotWeight,
  StatusBadge,
} from "@/components/dashboard/dashboard-ui";
import { actionForLot } from "@/components/dashboard/lot-table";

export function PackerQueue({
  lots,
  actionBusy,
  onAction,
}: {
  lots: Lot[];
  actionBusy: string | null;
  onAction: (lot: Lot, action: WorkflowAction) => void;
}) {
  const uiText = useT();
  const [stage, setStage] = useState("");
  const pending = lots.filter((lot) => lot.status === "HANDOVER_PENDING");
  const received = lots.filter((lot) => lot.status === "RECEIVED");
  const workQueue =
    stage === "HANDOVER_PENDING"
      ? pending
      : stage === "RECEIVED"
        ? received
        : [...pending, ...received];
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected =
    workQueue.find((lot) => lot.id === selectedId) ?? workQueue[0] ?? null;

  return (
    <section
      data-reveal
      aria-label={uiText("Lô chờ xử lý")}
      className="grid overflow-hidden rounded-2xl border border-slate-200 bg-white lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.4fr)]"
    >
      <div className="border-b border-slate-200 p-4 lg:border-b-0 lg:border-r sm:p-5">
        <label className="block text-sm font-semibold text-slate-700">
          {uiText("Công đoạn ")}<select
            className="field-control mt-2"
            value={stage}
            onChange={(event) => setStage(event.target.value)}
          >
            <option value="">
              {uiText("Cần xử lý (")}{pending.length + received.length})
            </option>
            <option value="HANDOVER_PENDING">
              {uiText("Chờ tiếp nhận (")}{pending.length})
            </option>
            <option value="RECEIVED">{uiText("Đã tiếp nhận (")}{received.length})</option>
          </select>
        </label>
        <div className="mt-4 space-y-2">
          {workQueue.map((lot) => {
            const active = lot.id === selected?.id;
            return (
              <button
                key={lot.id}
                type="button"
                onClick={() => setSelectedId(lot.id)}
                className={`row-motion w-full rounded-lg border p-3 text-left ${active ? "border-farm-300 bg-farm-100" : "border-slate-200"}`}
                aria-pressed={active}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="ink-row-title truncate text-base font-semibold text-slate-900">
                      {lot.code}
                    </p>
                    <p className="mt-1 truncate text-sm text-slate-600">
                      {lot.name}
                    </p>
                  </div>
                  <StatusBadge lot={lot} />
                </div>
                <p className="mt-3 text-sm text-slate-500">{lot.area}</p>
              </button>
            );
          })}
        </div>
      </div>

      <div className="p-5 sm:p-6 lg:p-7">
        {selected ? (
          <PackerLotDetail
            key={selected.id}
            lot={selected}
            busy={actionBusy === selected.id}
            onAction={onAction}
          />
        ) : (
          <EmptyState
            title={uiText("Không có lô phù hợp")}
            description={uiText("Đổi công đoạn hoặc từ khóa để xem các lô khác.")}
          />
        )}
      </div>
    </section>
  );
}

function PackerLotDetail({
  lot,
  busy,
  onAction,
}: {
  lot: Lot;
  busy: boolean;
  onAction: (lot: Lot, action: WorkflowAction) => void;
}) {
  const uiText = useT();
  const action = actionForLot("PACKER", lot);
  const weight = lotWeight(lot);
  return (
    <div className="modal-enter">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-sm font-semibold text-farm-700">{lot.code}</p>
          <h2 className="mt-1 text-xl font-bold tracking-[-0.03em] text-slate-950">
            {lot.name}
          </h2>
          <p className="mt-2 text-base text-slate-600">
            {lot.crop} · {lot.area}
          </p>
        </div>
        <StatusBadge lot={lot} />
      </div>

      <dl className="mt-6 grid gap-3 sm:grid-cols-3">
        <Info
          label={
            weight.label === uiText("thực nhận")
              ? uiText("Khối lượng thực nhận")
              : uiText("Khối lượng hiện tại")
          }
          value={`${weight.value} kg`}
        />
        <Info label={uiText("Dự kiến ban đầu")} value={`${lot.quantityKg} kg`} />
        <Info label={uiText("Ngày thu hoạch")} value={lot.harvestDate} />
      </dl>

      <div className="mt-7 flex flex-wrap gap-3 border-t border-slate-200 pt-5">
        {lot.status === "HANDOVER_PENDING" && (
          <button
            type="button"
            disabled={busy}
            onClick={() => onAction(lot, "reject-handover")}
            className="min-h-11 rounded-lg border border-red-300 px-4 text-sm font-semibold text-red-800"
          >
            {uiText("Từ chối bàn giao ")}</button>
        )}
        {action && (
          <button
            type="button"
            disabled={busy}
            onClick={() => onAction(lot, action)}
            className="action-motion min-h-11 w-full rounded-lg bg-farm-700 px-4 py-2 text-sm font-semibold text-white hover:bg-farm-800 disabled:opacity-60 sm:w-auto"
          >
            {action === "receive"
              ? uiText("Nhập khối lượng tiếp nhận")
              : uiText("Hoàn tất hồ sơ đóng gói")}
          </button>
        )}
      </div>
    </div>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  const uiText = useT();
  return (
    <div className="rounded-xl bg-slate-50 p-4">
      <dt className="text-sm text-slate-500">{uiText(label)}</dt>
      <dd className="mt-1 font-semibold text-slate-900">{value}</dd>
    </div>
  );
}
