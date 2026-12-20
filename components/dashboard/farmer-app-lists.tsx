"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ChevronRight, Package, Sprout } from "lucide-react";
import { useT } from "@/components/language-provider";
import { dateLabel, number, seasonHref, type FarmLot, type Season } from "@/lib/farmer";
import { Badge } from "./farmer-ui";

function useVisible(ids:string[]) {
  const [count,setCount]=useState(6), signature=ids.join("|");
  useEffect(()=>setCount(6),[signature]);
  return {count,more:()=>setCount(n=>n+6)};
}
export function SeasonCards({items,empty}:{items:Season[];empty:string}) {
  const t=useT(), visible=useVisible(items.map(s=>s.id));
  if(!items.length)return <p className="app-empty">{empty}</p>;
  return <><ul className="app-object-list">{items.slice(0,visible.count).map(s=><li key={s.id}><Link className="app-object-heading" href={seasonHref(s.id)}><span className="app-object-icon"><Sprout size={23}/></span><span><strong>{s.area}</strong><small>{s.crop} · {s.name}</small></span><ChevronRight size={19}/></Link><div className="app-object-meta"><Badge status={s.status}/><span>{number(s.actualAreaHa,t.locale)} ha</span>{s.expectedHarvestDate&&<span>{t("Dự kiến: ")}{dateLabel(s.expectedHarvestDate,t.locale)}</span>}</div>{s.status==="ACTIVE"&&<Link className="app-object-action" href={seasonHref(s.id,"log")}>{t("Ghi nhật ký")}<ChevronRight size={16}/></Link>}{s.status==="ACTIVE"&&<Link className="app-object-action" href={seasonHref(s.id,"harvest")}>{t("Thu hoạch")}<ChevronRight size={16}/></Link>}</li>)}</ul>{visible.count<items.length&&<button className="app-load-more" onClick={visible.more}>{t("Xem thêm")}</button>}</>;
}
export function HarvestCards({items,empty}:{items:FarmLot[];empty:string}) {
  const t=useT(), visible=useVisible(items.map(l=>l.id));
  if(!items.length)return <p className="app-empty">{empty}</p>;
  return <><ul className="app-object-list app-harvest-list">{items.slice(0,visible.count).map(l=><li key={l.id}><Link className="app-object-heading" href={`/dashboard/lo-nong-san?lot=${l.id}`}><span className="app-object-icon"><Package size={23}/></span><span><strong>{l.code}</strong><small>{l.area} · {l.crop}</small></span><ChevronRight size={19}/></Link><div className="app-harvest-quantity"><span>{t("Còn lại")}</span><strong>{number(l.remainingKg,t.locale)} <small>kg</small></strong><span>{dateLabel(l.harvestDate,t.locale)}</span></div><details className="app-row-details"><summary>{t("Thông tin lô")}</summary><dl><div><dt>{t("Ban đầu")}</dt><dd>{number(l.originalKg,t.locale)} kg</dd></div><div><dt>{t("Đã phân bổ")}</dt><dd>{number(l.allocatedKg,t.locale)} kg</dd></div><div><dt>{t("Phân loại")}</dt><dd>{l.quality||t("Chưa phân loại")}</dd></div></dl><Link href={seasonHref(l.seasonId)}>{t("Mùa vụ & nhật ký")}</Link></details>{l.remainingKg>0&&l.status==="CULTIVATING"?<Link className="app-object-action" href={`/dashboard/lo-nong-san?lot=${l.id}&action=handover`}>{t("Tạo bàn giao")}<ChevronRight size={16}/></Link>:<span className="app-object-status">{t(l.remainingKg<=0?"Đã phân bổ hết":l.statusLabel)}</span>}</li>)}</ul>{visible.count<items.length&&<button className="app-load-more" onClick={visible.more}>{t("Xem thêm")}</button>}</>;
}
