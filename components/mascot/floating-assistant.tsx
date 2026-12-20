"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { ArrowUpRight, Bell, Check, MessageCircle, X } from "lucide-react";
import { useT } from "@/components/language-provider";
import { FarmChainMascot, type MascotVariant } from "./farmchain-mascot";

export type AssistantAlert = { id: string; message: string; href?: string; urgent?: boolean; source?: string; evidence?: unknown; subject?:string; method?:string|null };

export function FloatingAssistant({ alerts = [], loading = false, error = "", variant = "welcome", identity = "customer", children, onRefresh, onOpenChange }: {
  alerts?: AssistantAlert[]; loading?: boolean; error?: string; variant?: MascotVariant;
  identity?: string; children: ReactNode; onRefresh?: () => void; onOpenChange?: (open: boolean) => void;
}) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState<"alerts" | "chat">("alerts");
  const [seen, setSeen] = useState("");
  const trigger = useRef<HTMLButtonElement>(null);
  const close = useRef<HTMLButtonElement>(null);
  const signature = `${identity}:${alerts.map(a => `${a.id}:${a.message}`).sort().join("|")}`;
  const attention = alerts.length > 0 && seen !== signature;
  const urgent = alerts.some(alert => alert.urgent);
  useEffect(() => {
    if (!attention || open || urgent) return;
    const timer = window.setTimeout(() => setSeen(signature), 8000);
    return () => window.clearTimeout(timer);
  }, [attention, open, urgent, signature]);
  useEffect(() => { if (open) close.current?.focus({ preventScroll: true }); }, [open]);
  useEffect(()=>{if(!open)return;const escape=(event:KeyboardEvent)=>{if(event.key==="Escape"){setOpen(false);trigger.current?.focus({preventScroll:true});}};window.addEventListener("keydown",escape);return()=>window.removeEventListener("keydown",escape);},[open]);
  useEffect(() => { if (open) setSeen(signature); }, [open, signature]);
  useEffect(() => { onOpenChange?.(open); }, [open, onOpenChange]);
  useEffect(()=>{const show=(event:Event)=>{setTab((event as CustomEvent).detail?.tab==="chat"?"chat":"alerts");setOpen(true);};window.addEventListener("farmchain:open-assistant",show);return()=>window.removeEventListener("farmchain:open-assistant",show);},[]);
  function dismiss() { setOpen(false); trigger.current?.focus({ preventScroll: true }); }
  function toggle() { if (open) dismiss(); else { setTab(alerts.length || error || loading ? "alerts" : "chat"); setOpen(true); } }

  return <aside className="farm-assistant" aria-label={t("Trợ lý Mầm Mơ")} onClick={event=>{if((event.target as Element).closest("a[href]"))dismiss();}}>
    {open && <div className="assistant-panel" id="farm-assistant-panel" role="dialog" aria-labelledby="farm-assistant-title" onKeyDown={e => { if (e.key === "Escape") dismiss(); }}>
      <header className="assistant-header"><div><strong id="farm-assistant-title">{t("Mầm Mơ")}</strong><span>{t("Trợ lý FarmChain")}</span></div><button ref={close} type="button" className="assistant-icon" onClick={dismiss} aria-label={t("Đóng trợ lý")}><X size={20}/></button></header>
      <div className="assistant-tabs" role="tablist" aria-label={t("Nội dung trợ lý")}>
        <button id="assistant-alerts-tab" role="tab" aria-selected={tab === "alerts"} aria-controls="assistant-alerts" onClick={() => setTab("alerts")}><Bell size={16}/>{t("Cần chú ý")}<span>{alerts.length}</span></button>
        <button id="assistant-chat-tab" role="tab" aria-selected={tab === "chat"} aria-controls="assistant-chat" onClick={() => setTab("chat")}><MessageCircle size={16}/>{t("Hỏi trợ lý")}</button>
      </div>
      <div className="assistant-body" id={tab === "alerts" ? "assistant-alerts" : "assistant-chat"} role="tabpanel" aria-labelledby={tab === "alerts" ? "assistant-alerts-tab" : "assistant-chat-tab"}>
        {tab === "alerts" ? <>
          {loading && <p role="status">{t("Đang kiểm tra cảnh báo…")}</p>}
          {error ? <div className="assistant-load-error" role="status"><p>{t(error)}</p>{onRefresh && <button onClick={onRefresh}>{t("Thử lại")}</button>}</div> : !loading && !alerts.length && <div className="assistant-clear"><Check size={24}/><strong>{t("Chưa có việc cần chú ý")}</strong><p>{t("Mình sẽ nhắc khi có cảnh báo mới.")}</p></div>}
          <ul className="assistant-alerts">{alerts.map(a => <li key={a.id} data-urgent={a.urgent || undefined}><span className="assistant-alert-dot"/><div>{a.subject&&<strong>{a.subject}</strong>}<p>{t(a.message)}</p>{a.source&&<small className="assistant-source">{t(a.source==="RULES"?"Quy tắc":a.source==="WORKFLOW"?"Nhắc việc":"Dữ liệu hệ thống")}</small>}{a.evidence!=null&&<details><summary>{t("Căn cứ dữ liệu")}</summary><pre>{typeof a.evidence==="string"?a.evidence:JSON.stringify(a.evidence,null,2)}{a.method&&`\n${a.method}`}</pre></details>}{a.href && <Link href={a.href} onClick={dismiss}>{t("Xem và xử lý")}<ArrowUpRight size={15}/></Link>}</div></li>)}</ul>
        </> : children}
      </div>
    </div>}
    {!open && attention && <div className="assistant-nudge" role="status"><button className="assistant-nudge-content" onClick={() => { setTab("alerts"); setOpen(true); }}><strong>{t("Có việc cần bạn xem")}</strong><span>{t((alerts.find(alert=>alert.urgent) ?? alerts[0]).message)}</span></button><button className="assistant-icon" aria-label={t("Ẩn lời nhắc")} onClick={() => setSeen(signature)}><X size={15}/></button></div>}
    <button data-tour="assistant-launcher" ref={trigger} className="assistant-launcher" aria-expanded={open} aria-controls="farm-assistant-panel" aria-label={t(open ? "Đóng trợ lý Mầm Mơ" : "Mở trợ lý Mầm Mơ")} onClick={toggle}><FarmChainMascot state={attention ? "warning" : "idle"} variant={variant} size={76}/>{alerts.length > 0 && <span className="assistant-count" aria-label={t("Số cảnh báo")}>{alerts.length > 99 ? "99+" : alerts.length}</span>}</button>
  </aside>;
}
