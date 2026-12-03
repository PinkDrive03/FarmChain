"use client";
import { useT } from "@/components/language-provider";

import { useState } from "react";
import { Check, X } from "lucide-react";

type NewBatchModalProps = {
  open: boolean;
  onClose: () => void;
};

export function NewBatchModal({ open, onClose }: NewBatchModalProps) {
  const uiText = useT();
  const [saved, setSaved] = useState(false);

  if (!open) return null;

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaved(true);
    window.setTimeout(() => {
      setSaved(false);
      onClose();
    }, 1400);
  }

  return (
    <div className="fixed inset-0 z-[70] grid place-items-center overflow-y-auto bg-farm-950/55 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-labelledby="new-batch-title">
      <button className="absolute inset-0 cursor-default" onClick={onClose} aria-label={uiText("Đóng hộp thoại")} />
      <div className="relative my-auto w-full max-w-lg rounded-3xl bg-white p-6 shadow-float sm:p-7">
        {saved ? (
          <div className="flex min-h-72 flex-col items-center justify-center text-center">
            <div className="grid size-14 place-items-center rounded-full bg-farm-100 text-farm-700">
              <Check className="size-7" />
            </div>
            <h2 className="mt-5 text-xl font-bold text-slate-900">{uiText("Tạo lô thành công")}</h2>
            
          </div>
        ) : (
          <>
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.14em] text-farm-600">{uiText("Lô nông sản")}</p>
                <h2 id="new-batch-title" className="mt-1.5 text-xl font-bold tracking-[-0.03em] text-slate-900">{uiText("Tạo lô mới")}</h2>
                <p className="mt-1.5 text-sm text-slate-500">{uiText("Nhập thông tin cơ bản để khởi tạo lô canh tác.")}</p>
              </div>
              <button onClick={onClose} className="grid size-9 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-500 hover:bg-slate-200" aria-label={uiText("Đóng")}>
                <X className="size-4" />
              </button>
            </div>

            <form onSubmit={submit} className="mt-6 space-y-4">
              <label className="block">
                <span className="text-xs font-semibold text-slate-600">{uiText("Tên lô nông sản")}</span>
                <input required placeholder={uiText("Ví dụ: Cà phê Arabica A19")} className="mt-2 h-11 w-full rounded-xl border border-slate-200 px-3.5 text-sm outline-none focus:border-farm-400 focus:ring-4 focus:ring-farm-100" />
              </label>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block">
                  <span className="text-xs font-semibold text-slate-600">{uiText("Loại nông sản")}</span>
                  <select required defaultValue="" className="mt-2 h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 text-sm text-slate-600 outline-none focus:border-farm-400 focus:ring-4 focus:ring-farm-100">
                    <option value="" disabled>{uiText("Chọn loại")}</option>
                    <option>{uiText("Cà phê")}</option><option>Rau xanh</option><option>{uiText("Trái cây")}</option><option>{uiText("Khác")}</option>
                  </select>
                </label>
                <label className="block">
                  <span className="text-xs font-semibold text-slate-600">{uiText("Diện tích (ha)")}</span>
                  <input required type="number" min="0" step="0.1" placeholder="0.0" className="mt-2 h-11 w-full rounded-xl border border-slate-200 px-3.5 text-sm outline-none focus:border-farm-400 focus:ring-4 focus:ring-farm-100" />
                </label>
              </div>
              <label className="block">
                <span className="text-xs font-semibold text-slate-600">{uiText("Vùng trồng")}</span>
                <select required defaultValue="" className="mt-2 h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 text-sm text-slate-600 outline-none focus:border-farm-400 focus:ring-4 focus:ring-farm-100">
                  <option value="" disabled>{uiText("Chọn vùng trồng")}</option>
                  <option>{uiText("Cầu Đất – Lô 03")}</option><option>{uiText("Đơn Dương – Nhà màng 02")}</option><option>{uiText("Cao Lãnh – Vùng 02")}</option>
                </select>
              </label>
              <div className="flex gap-3 pt-2">
                <button type="button" onClick={onClose} className="h-11 flex-1 rounded-xl border border-slate-200 text-sm font-semibold text-slate-600 hover:bg-slate-50">{uiText("Hủy")}</button>
                <button type="submit" className="h-11 flex-1 rounded-xl bg-farm-700 text-sm font-semibold text-white shadow-sm hover:bg-farm-800">{uiText("Tạo lô nông sản")}</button>
              </div>
            </form>
          </>
        )}
      </div>
    </div>
  );
}
