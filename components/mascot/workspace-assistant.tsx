"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Send } from "lucide-react";
import { useT } from "@/components/language-provider";
import { api, type DashboardData, type Lot } from "@/lib/api";
import type { FarmerData } from "@/lib/farmer";
import type { PackerData } from "@/lib/packer";
import type { QaData } from "@/lib/quality";
import { FloatingAssistant, type AssistantAlert } from "./floating-assistant";

type Answer = { answer: string | null; status: string };
export function WorkspaceAssistant({ data }: { data: DashboardData }) {
  const [alerts, setAlerts] = useState<AssistantAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const role = data.user.role;
  useEffect(() => {
    const controller = new AbortController();
    let pending = false;
    async function load() {
      if (pending || document.hidden) return;
      pending = true;
      try {
        let next: AssistantAlert[] = [];
        if (role === "FARMER") {
          const r = await api<FarmerData>("/api/farmer/workspace", { signal: controller.signal });
          next = r.insights.map(i => ({ id: i.id, message: i.message, href: `/dashboard/mua-vu?season=${encodeURIComponent(i.seasonId)}` }));
        } else if (role === "PACKER") {
          const r = await api<PackerData>("/api/packer/workspace", { signal: controller.signal });
          next = r.insights.map(i => ({ id: i.id, message: i.message, href: `/dashboard/kho-nguyen-lieu?lot=${encodeURIComponent(i.lotId)}` }));
        } else if (role === "QA") {
          const r = await api<QaData>("/api/qa/workspace", { signal: controller.signal });
          next = r.alerts.filter(a => !["RESOLVED", "DISMISSED"].includes(a.status)).map(a => ({ id: a.id, message: a.reason, href: `/dashboard/kiem-duyet?lot=${encodeURIComponent(a.lotId)}&tab=6` }));
        } else if (role === "ADMIN") {
          const r = await api<{ alerts: { id: string; description: string; status: string; severity: string }[] }>("/api/admin/control/ai", { signal: controller.signal });
          next = r.alerts.filter(a => !["RESOLVED", "DISMISSED"].includes(a.status)).map(a => ({ id: a.id, message: a.description, urgent: ["HIGH", "CRITICAL"].includes(a.severity), href: "/dashboard/ai-monitoring" }));
        }
        if (!controller.signal.aborted) { setAlerts(next); setError(""); }
      } catch { if (!controller.signal.aborted) setError("Chưa tải được cảnh báo mới nhất."); }
      finally { pending = false; if (!controller.signal.aborted) setLoading(false); }
    }
    void load();
    const timer = window.setInterval(load, 60000);
    const refresh = () => { if (!document.hidden) void load(); };
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => { controller.abort(); clearInterval(timer); window.removeEventListener("focus", refresh); document.removeEventListener("visibilitychange", refresh); };
  }, [data.user.id, role, data.serverTime, revision]);
  const variants = { FARMER: "farmer", PACKER: "packer", QA: "qa", ADMIN: "admin", CUSTOMER: "buyer" } as const;
  return <FloatingAssistant identity={data.user.id} alerts={alerts} loading={loading} error={error} variant={variants[role]} onRefresh={() => setRevision(v => v + 1)}><StaffChat lots={data.lots}/></FloatingAssistant>;
}

function StaffChat({ lots }: { lots: Lot[] }) {
  const t = useT();
  const [lotId, setLotId] = useState(lots[0]?.id ?? "");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function ask(e: FormEvent) {
    e.preventDefault();
    if (busy || !lotId || question.trim().length < 3) return;
    setBusy(true); setError(""); setAnswer(null);
    try { setAnswer(await api<Answer>(`/api/lots/${encodeURIComponent(lotId)}/assistant`, { method: "POST", body: JSON.stringify({ question: question.trim(), locale: t.locale }) })); }
    catch (e) { setError(e instanceof Error ? e.message : "Không gửi được câu hỏi."); }
    finally { setBusy(false); }
  }
  if (!lots.length) return <p>{t("Chọn một lô nông sản sau khi có dữ liệu để hỏi trợ lý.")}</p>;
  return <div className="assistant-chat"><p>{t("Bạn muốn kiểm tra điều gì về lô nông sản?")}</p><form onSubmit={ask}>
    <label htmlFor="assistant-lot">{t("Lô nông sản")}</label><select id="assistant-lot" value={lotId} disabled={busy} onChange={e => { setLotId(e.target.value); setAnswer(null); setError(""); }}>{lots.map(l => <option key={l.id} value={l.id}>{l.code} · {l.name}</option>)}</select>
    <label htmlFor="assistant-question">{t("Câu hỏi của bạn")}</label><textarea id="assistant-question" required minLength={3} maxLength={1000} disabled={busy} placeholder={t("Ví dụ: Lô này cần bổ sung gì?")} value={question} onChange={e => setQuestion(e.target.value)}/>
    <button type="submit" className="assistant-send" disabled={busy}><Send size={16}/>{t(busy ? "Đang đối chiếu…" : "Gửi câu hỏi")}</button>
  </form>{error && <p role="alert">{t(error)}</p>}{answer && <p className="assistant-answer" role="status">{t(answer.answer || "Trợ lý chưa khả dụng. Bạn vẫn có thể xem cảnh báo và hồ sơ lô.")}</p>}</div>;
}
