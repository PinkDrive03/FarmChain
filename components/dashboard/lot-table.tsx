"use client";
import { UiText, useT } from "@/components/language-provider";
import Link from "next/link";
import { motion } from "motion/react";
import { useFarmMotion } from "@/components/motion-preference";
import type { Lot, Role } from "@/lib/api";
import type { WorkflowAction } from "@/components/dashboard/dashboard-context";
import { EmptyState, lotWeight, StatusBadge } from "@/components/dashboard/dashboard-ui";

const labels: Record<WorkflowAction, string> = {
  "reject-handover": "Từ chối bàn giao",
  handover: "Bàn giao",
  receive: "Tiếp nhận",
  package: "Đóng gói",
  approve: "Kiểm duyệt",
  reject: "Từ chối",
};

export function actionForLot(role: Role, lot: Lot): WorkflowAction | null {
  if (role === "FARMER" && lot.status === "CULTIVATING") return "handover";
  if (role === "PACKER" && lot.status === "HANDOVER_PENDING") return "receive";
  if (role === "PACKER" && lot.status === "RECEIVED") return "package";
  if (role === "QA" && lot.status === "QA_PENDING") return "approve";
  return null;
}

export function LotTable({
  lots,
  sortOrder,
  role,
  actionBusy,
  onAction,
  onDetails,
  emptyTitle = "Không có lô phù hợp",
}: {
  lots: Lot[];
  sortOrder: string;
  role: Role;
  actionBusy: string | null;
  onAction: (lot: Lot, action: WorkflowAction) => void;
  onDetails: (lot: Lot) => void;
  emptyTitle?: string;
}) {
  const uiText = useT();
  const reduced = useFarmMotion();
  if (!lots.length) {
    return <EmptyState title={emptyTitle} description={uiText("Thử đổi từ khóa tìm kiếm hoặc tải lại dữ liệu.")} />;
  }

  const rowMotion = {
    layout: reduced ? false as const : "position" as const,
    layoutDependency: sortOrder,
    initial: reduced ? false as const : { opacity: 0.3 },
    animate: { opacity: 1 },
    transition: { duration: reduced ? 0 : 0.18, layout: { duration: 0.18, ease: "easeOut" as const } },
  };

  return (
    <>
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
              <th className="px-5 py-3"><UiText text={"Lô nông sản"}/></th>
              <th className="px-4 py-3"><UiText text={"Khối lượng"}/></th>
              <th className="px-4 py-3"><UiText text={"Trạng thái"}/></th>
              <th className="px-4 py-3 text-right"><UiText text={"Thao tác"}/></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {lots.map((lot) => {
              const action = actionForLot(role, lot);
              const weight = lotWeight(lot);
              const busy = actionBusy === lot.id;
              return (
                <motion.tr key={lot.id} {...rowMotion} className="ink-table-row row-motion">
                  <td className="px-5 py-4">
                    <div className="flex items-center gap-3">
                      <div className="min-w-0">
                        <button type="button" aria-label={uiText(`Chi tiết lô ${lot.code}`)} onClick={() => onDetails(lot)} className="ink-row-title break-words text-left text-sm font-semibold text-slate-900 underline-offset-4 hover:underline">{lot.name}</button>
                        <p className="mt-1 break-words text-xs text-slate-500">{lot.code} · {lot.area}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-4">
                    <p className="text-sm font-semibold text-slate-800">{weight.value} kg</p>
                    <p className="mt-1 text-xs text-slate-500">{weight.label}</p>
                  </td>
                  <td className="px-4 py-4"><StatusBadge lot={lot} /></td>
                  <td className="px-4 py-4">
                    <div className="flex justify-end gap-2">
                      {lot.status === "APPROVED" && (
                        <Link
                          href={`/trace/${encodeURIComponent(lot.code)}`}
                          className="action-motion inline-flex min-h-11 items-center whitespace-nowrap rounded-lg border border-slate-200 px-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                        >
                          <UiText text={"Xem truy xuất "}/></Link>
                      )}
                      {action && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => onAction(lot, action)}
                          className="action-motion inline-flex min-h-11 items-center whitespace-nowrap rounded-lg bg-farm-700 px-3 text-sm font-semibold text-white hover:bg-farm-800 disabled:cursor-wait disabled:opacity-60"
                        >
                          {uiText(busy ? "Đang xử lý…" : labels[action])}
                        </button>
                      )}
                    </div>
                  </td>
                </motion.tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="divide-y divide-slate-100 md:hidden">
        {lots.map((lot) => {
          const action = actionForLot(role, lot);
          const weight = lotWeight(lot);
          const busy = actionBusy === lot.id;
          return (
            <motion.article key={lot.id} {...rowMotion} className="ink-row row-motion py-5 first:pt-0 last:pb-0">
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1">
                  <button type="button" aria-label={uiText(`Chi tiết lô ${lot.code}`)} onClick={() => onDetails(lot)} className="ink-row-title min-h-11 break-words text-left font-semibold text-slate-900 underline underline-offset-4">{lot.name}</button>
                  <p className="mt-1 text-sm text-slate-500">{lot.code} · {lot.area}</p>
                </div>
              </div>
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                <StatusBadge lot={lot} />
                <p className="text-sm font-semibold text-slate-800">{weight.value} kg</p>
              </div>
              <div className="mt-4 flex flex-col gap-2 sm:flex-row">
                {lot.status === "APPROVED" && (
                  <Link href={`/trace/${encodeURIComponent(lot.code)}`} className="action-motion inline-flex min-h-11 flex-1 items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 text-sm font-semibold text-slate-700">
                    <UiText text={"Xem truy xuất "}/></Link>
                )}
                {action && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onAction(lot, action)}
                    className="inline-flex min-h-11 flex-1 items-center justify-center gap-2 rounded-xl bg-farm-700 px-4 text-sm font-semibold text-white disabled:opacity-60"
                  >
                    {uiText(busy ? "Đang xử lý…" : labels[action])}
                  </button>
                )}
              </div>
            </motion.article>
          );
        })}
      </div>
    </>
  );
}
