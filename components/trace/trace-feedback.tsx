"use client";
import { useT } from "@/components/language-provider";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";

export function TraceFeedback({ code }: { code: string }) {
  const uiText = useT();
  const [description, setDescription] = useState("");
  const [type, setType] = useState("QUALITY");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      await api(`/api/public/trace/${encodeURIComponent(code)}/feedback`, {
        method: "POST",
        body: JSON.stringify({ feedback_type: type, description }),
      });
      setDescription("");
      setMessage("Phản hồi đã được ghi nhận trên hệ thống.");
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Không thể gửi phản hồi.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <details className="group mt-5 rounded-2xl border border-slate-200 bg-white px-5 py-3 sm:px-6">
      <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 font-semibold">
        {uiText("Gửi phản hồi về sản phẩm ")}<span aria-hidden="true" className="group-open:hidden">+</span>
        <span aria-hidden="true" className="hidden group-open:inline">−</span>
      </summary>
      <form onSubmit={submit} className="border-t border-slate-200 py-4">
        <label className="block text-sm font-semibold text-slate-700">
          {uiText("Loại phản hồi ")}<select value={type} onChange={(event) => setType(event.target.value)} className="field-control mt-2">
            <option value="QUALITY">{uiText("Chất lượng")}</option>
            <option value="TRACEABILITY">{uiText("Thông tin truy xuất")}</option>
            <option value="SAFETY">{uiText("An toàn sản phẩm")}</option>
            <option value="OTHER">{uiText("Khác")}</option>
          </select>
        </label>
        <label className="mt-4 block text-sm font-semibold text-slate-700">
          {uiText("Nội dung ")}<textarea required minLength={5} maxLength={2000} rows={4} value={description} onChange={(event) => setDescription(event.target.value)} className="field-control mt-2 min-h-28 resize-y py-3" />
        </label>
        {message && <p role="status" className="mt-3 text-sm text-farm-800">{uiText(message)}</p>}
        <button disabled={busy || description.trim().length < 5} className="action-motion mt-4 min-h-11 rounded-lg bg-farm-700 px-4 text-sm font-semibold text-white disabled:opacity-60">
          {busy ? uiText("Đang gửi…") : uiText("Gửi phản hồi")}
        </button>
      </form>
    </details>
  );
}
