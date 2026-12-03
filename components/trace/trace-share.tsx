"use client";
import { useT } from "@/components/language-provider";

import { useState } from "react";

export function TraceShare({ code }: { code: string }) {
  const uiText = useT();
  const [feedback, setFeedback] = useState("");
  const [fallback, setFallback] = useState("");

  async function copy() {
    const url = new URL(`/trace/${encodeURIComponent(code)}`, window.location.origin).href;
    try {
      await navigator.clipboard.writeText(url);
      setFallback("");
      setFeedback("Đã sao chép liên kết.");
    } catch {
      setFallback(url);
      setFeedback("Chọn và sao chép liên kết bên dưới.");
    }
  }

  return (
    <div className="mt-4">
      <button type="button" className="action-motion min-h-11 rounded-lg border border-farm-300 bg-white px-3 text-sm font-semibold text-farm-900 hover:bg-farm-50" onClick={copy}>{uiText("Sao chép liên kết hồ sơ")}</button>
      <p role="status" className={`text-sm text-farm-900 ${feedback ? "modal-enter mt-2" : ""}`}>{feedback}</p>
      {fallback && <input aria-label={uiText("Liên kết hồ sơ")} readOnly value={fallback} className="field-control mt-2" onFocus={(event) => event.target.select()} />}
    </div>
  );
}
