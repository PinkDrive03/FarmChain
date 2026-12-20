"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, CalendarDays, ChevronRight, NotebookPen, Package, Sprout } from "lucide-react";
import { useT } from "@/components/language-provider";
import { activityLabels, number, seasonHref, type FarmerData } from "@/lib/farmer";

export function FarmerAppHome({data,name}:{data:FarmerData;name:string}) {
  const t=useT();
  const active=data.seasons.filter(s=>s.status==="ACTIVE");
  const [selected,setSelected]=useState("");
  const current=active.find(s=>s.id===selected)??active[0];
  const upcoming=data.tasks.filter(task=>task.status==="PLANNED"&&active.some(s=>s.id===task.seasonId)).sort((a,b)=>a.plannedAt.localeCompare(b.plannedAt)).slice(0,3);
  const ready=data.lots.filter(l=>l.status==="CULTIVATING"&&l.remainingKg>0);
  const pending=data.handovers.filter(h=>h.status==="PENDING");
  return <div className="farmer-app-home">
    <header className="app-page-title"><p>{t("Chào bạn, ")}{name.split(/\s+/).at(-1)}</p><h1>{t("Vườn hôm nay")}</h1></header>
    <section className="app-season-focus" aria-label={t("Mùa vụ đang hoạt động")}>
      <div className="app-section-title"><span className="app-kicker"><Sprout size={17}/>{t("Đang canh tác")}</span></div>
      {current?<>
        {active.length>1&&<label className="app-season-picker"><span className="sr-only">{t("Chọn mùa vụ")}</span><select aria-label={t("Chọn mùa vụ")} value={current.id} onChange={e=>setSelected(e.target.value)}>{active.map(s=><option key={s.id} value={s.id}>{s.area} · {s.crop}</option>)}</select></label>}
        <h2>{current.area}</h2><p className="app-crop">{current.crop}</p>
        <Link className="app-season-name" href={seasonHref(current.id)}>{current.name}<ChevronRight size={16}/></Link>
        <Link className="app-primary-action" href={seasonHref(current.id,"log")}><NotebookPen size={20}/>{t("Ghi nhật ký")}<ArrowRight size={18}/></Link><Link className="app-object-action" data-tour="farmer-harvest" href={seasonHref(current.id,"harvest")}><Package size={20}/>{t("Thu hoạch")}<ArrowRight size={18}/></Link>
      </>:<div className="app-start"><Sprout size={34}/><h2>{t("Bắt đầu mùa vụ mới")}</h2><Link className="app-primary-action" href={data.areas.length?"/dashboard/mua-vu?action=create":"/dashboard/vung-trong"}>{t(data.areas.length?"Tạo mùa vụ":"Tạo vùng trồng")}<ArrowRight size={18}/></Link></div>}
    </section>
    <div className="app-inline-stats"><Link href="/dashboard/vung-trong"><strong>{data.areas.length}</strong><span>{t("Vùng trồng")}</span><ChevronRight size={16}/></Link><Link href="/dashboard/mua-vu"><strong>{active.length}</strong><span>{t("Mùa vụ hoạt động")}</span><ChevronRight size={16}/></Link></div>
    {upcoming.length>0&&<section className="app-home-section"><div className="app-section-title"><h2>{t("Việc sắp tới")}</h2><CalendarDays size={19}/></div><ul className="app-task-preview">{upcoming.map(task=><li key={task.id}><Link href={`${seasonHref(task.seasonId,"log",task.type)}&task=${task.id}`}><span className="app-task-icon"><NotebookPen size={19}/></span><span><strong>{task.title||t(activityLabels[task.type])}</strong><small>{data.seasons.find(s=>s.id===task.seasonId)?.area} · {new Intl.DateTimeFormat(t.locale==="en"?"en-GB":"vi-VN",{timeZone:"Asia/Ho_Chi_Minh",day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"}).format(new Date(task.plannedAt))}</small></span><ChevronRight size={18}/></Link></li>)}</ul></section>}
    <Link className="app-handover-preview" href="/dashboard/nhat-ky"><span><strong>{t("Lịch sử hoạt động")}</strong><small>{data.history.length} {t("thao tác đã ghi nhận")}</small></span><ChevronRight size={18}/></Link>
    {(ready.length>0||pending.length>0)&&<section className="app-home-section"><div className="app-section-title"><h2>{t("Thu hoạch & bàn giao")}</h2><Package size={19}/></div><Link className="app-handover-preview" href="/dashboard/lo-nong-san"><span><strong>{ready.length?`${number(ready.reduce((sum,l)=>sum+l.remainingKg,0),t.locale)} kg`:t("Theo dõi bàn giao")}</strong><small>{t(ready.length?"Sẵn sàng bàn giao":"Đang chờ cơ sở tiếp nhận")}</small></span>{pending.length>0&&<span className="app-count">{pending.length} {t("chờ nhận")}</span>}<ChevronRight size={18}/></Link></section>}
  </div>;
}
