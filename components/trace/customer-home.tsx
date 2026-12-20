"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, ChevronRight, History, ScanLine } from "lucide-react";
import { useT } from "@/components/language-provider";
import { dateText } from "@/lib/customer";

type HistoryItem={code:string;name:string;at:string};
type LookupProps={input:string;setInput:(value:string)=>void;lookup:(value:string)=>void};

export function CustomerHome({recent,onScan,onHistory,...lookup}:{recent:HistoryItem[];onScan:()=>void;onHistory:()=>void}&LookupProps) {
  const t=useT();
  return <div data-tour="customer-home" className="customer-app-home"><header className="app-page-title"><h1>{t("Tra cứu sản phẩm")}</h1></header>
    <div data-tour="customer-trace-entry"><section className="app-scan-focus"><div className="app-scan-symbol" aria-hidden="true"><ScanLine size={66} strokeWidth={1.5}/></div><button className="app-primary-action" aria-label={t("Quét QR sản phẩm")} onClick={onScan}><ScanLine size={21}/>{t("Quét QR")}<ArrowRight size={18}/></button></section>
    <section className="app-manual-lookup"><Lookup {...lookup}/></section></div>
    <section className="app-recent-section"><div className="app-section-title"><h2>{t("Đã xem gần đây")}</h2>{recent.length>0&&<button onClick={onHistory}>{t("Xem tất cả")}<ChevronRight size={15}/></button>}</div><HistoryList items={recent.slice(0,3)}/></section>
  </div>;
}

export function Lookup({input,setInput,lookup}:LookupProps) {
  const t=useT();
  const [ready,setReady]=useState(false);
  useEffect(()=>setReady(true),[]);
  return <form data-tour="customer-lookup" className="consumer-lookup" onSubmit={event=>{event.preventDefault();lookup(input);}}><label htmlFor="consumer-code">{t("Hoặc nhập mã trên tem")}</label><div><input id="consumer-code" disabled={!ready} value={input} onChange={event=>setInput(event.target.value)} required maxLength={500} autoCapitalize="characters" autoComplete="off" placeholder={t("Nhập mã sản phẩm")}/><button className="primary app-lookup-submit" disabled={!ready} type="submit" aria-label={t("Tra cứu")}><ArrowRight size={21}/></button></div></form>;
}

export function HistoryList({items}:{items:HistoryItem[]}) {
  const t=useT();
  return items.length?<ul className="consumer-history">{items.map(item=><li key={item.code}><Link href={`/trace/${encodeURIComponent(item.code)}`}><span className="app-history-icon"><History size={20}/></span><span><strong>{item.name}</strong><small>{item.code} · {dateText(item.at,t.locale)}</small></span><ChevronRight size={18}/></Link></li>)}</ul>:<div className="app-history-empty"><History size={22}/><span>{t("Chưa có lịch sử truy xuất")}</span></div>;
}
