"use client";
import { useT } from "@/components/language-provider";

import { useEffect, useRef, useState } from "react";
import { ModalFrame } from "@/components/dashboard/modal-frame";
import type { GrowingArea } from "@/lib/api";

export type CreateLotInput = {
  code: string;
  name: string;
  crop: string;
  growing_area_id: string;
  quantity_kg: number;
  harvest_date: string;
};

type CreateLotModalProps = {
  areas: GrowingArea[];
  onClose: () => void;
  onCreate: (input: CreateLotInput) => Promise<void>;
};

export function CreateLotModal({ areas, onClose, onCreate }: CreateLotModalProps) {
  const uiText = useT();
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");
  const [areaId, setAreaId] = useState(areas[0]?.id ?? "");
  const area = areas.find((item) => item.id === areaId);
  const closeTimer = useRef<number | null>(null);

  useEffect(() => () => {
    if (closeTimer.current !== null) window.clearTimeout(closeTimer.current);
  }, []);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!area || saving) return;
    setError("");
    setSaving(true);
    const form = new FormData(event.currentTarget);
    try {
      await onCreate({
        code: String(form.get("code") ?? "").trim().toUpperCase(),
        name: String(form.get("name") ?? "").trim(),
        crop: area.crop,
        growing_area_id: area.id,
        quantity_kg: Number(form.get("quantity_kg")),
        harvest_date: String(form.get("harvest_date") ?? ""),
      });
      setSaved(true);
      closeTimer.current = window.setTimeout(onClose, 900);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể tạo lô.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <ModalFrame titleId="new-lot-title" onClose={saving || saved ? undefined : onClose}>
        {saved ? (
          <div className="modal-enter flex min-h-72 flex-col items-center justify-center text-center">
            <h2 id="new-lot-title" role="status" className="text-xl font-bold text-slate-900">{uiText("Đã tạo lô")}</h2>
          </div>
        ) : (
          <>
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 id="new-lot-title" className="modal-title mt-1 font-extrabold text-slate-950">{uiText("Tạo lô mới")}</h2>
              </div>
              <button type="button" disabled={saving} onClick={onClose} className="min-h-11 shrink-0 rounded-lg border border-slate-200 px-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">{uiText("Đóng")}</button>
            </div>
            <form onSubmit={submit} className="mt-6 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block"><span className="text-sm font-semibold text-slate-700">{uiText("Mã lô")}</span><input name="code" required minLength={4} maxLength={40} pattern="[A-Za-z0-9-]+" placeholder="XOAI-005" className="field-control mt-2 uppercase" /></label>
                <label className="block"><span className="text-sm font-semibold text-slate-700">{uiText("Khối lượng dự kiến (kg)")}</span><input name="quantity_kg" required type="number" min="0.01" max="1000000" step="0.01" inputMode="decimal" placeholder="500" className="field-control mt-2" /></label>
              </div>
              <label className="block"><span className="text-sm font-semibold text-slate-700">{uiText("Tên lô nông sản")}</span><input name="name" required minLength={3} maxLength={160} placeholder={uiText("Xoài Cát Chu loại 1")} className="field-control mt-2" /></label>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block">
                  <span className="text-sm font-semibold text-slate-700">{uiText("Vùng trồng")}</span>
                  <select value={areaId} onChange={(event) => setAreaId(event.target.value)} disabled={!areas.length} required className="field-control mt-2">
                    {!areas.length && <option value="">{uiText("Chưa có vùng trồng")}</option>}
                    {areas.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.crop}</option>)}
                  </select>
                </label>
                <label className="block"><span className="text-sm font-semibold text-slate-700">{uiText("Ngày thu hoạch")}</span><input name="harvest_date" required type="date" className="field-control mt-2" /></label>
              </div>
              {error && <p role="alert" className="rounded-lg border border-farm-200 bg-farm-50 px-4 py-3 text-sm font-medium text-farm-950">{uiText(error)}</p>}
              <div className="grid gap-3 pt-2 sm:grid-cols-2">
                <button type="button" disabled={saving} onClick={onClose} className="min-h-12 rounded-xl border border-slate-300 text-base font-semibold text-slate-700 hover:bg-slate-50">{uiText("Hủy")}</button>
                <button disabled={saving || !area} type="submit" className="action-motion min-h-12 rounded-xl bg-farm-700 font-semibold text-white hover:bg-farm-800 disabled:opacity-60">{saving ? uiText("Đang tạo…") : uiText("Tạo lô")}</button>
              </div>
            </form>
          </>
        )}
    </ModalFrame>
  );
}

