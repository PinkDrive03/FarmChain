"use client";
import Link from "next/link";
import {useSearchParams} from "next/navigation";
import {useT} from "@/components/language-provider";
import type {DashboardPage} from "@/lib/rbac";
import {PackerWorkspace} from "./packer-workspace";
import {QualityWorkspace} from "./quality-workspace";

export function FacilityWorkspace({page}:{page:DashboardPage}) {
  const params=useSearchParams(),t=useT();
  if(page!=="kiem-duyet")return <PackerWorkspace page={page}/>;
  const stage=params.get("stage")||"input";
  const tabs=[["input","Kiểm định đầu vào"],["finished","Kiểm định thành phẩm"],["records","Hồ sơ chất lượng"]];
  return <>
    <nav className="workflow-tabs" aria-label={t("Kiểm định")}>
      {tabs.map(([id,label])=><Link key={id} data-tour={`facility-${id}`} href={`/dashboard/kiem-duyet?stage=${id}`} aria-current={stage===id && !(id === "records" && params.get("view") === "history") ? "page":undefined}>{t(label)}</Link>)}
      <Link href="/dashboard/kiem-duyet?stage=records&view=history" aria-current={stage === "records" && params.get("view") === "history" ? "page" : undefined}>{t("Lịch sử kiểm định")}</Link>
    </nav>
    <QualityWorkspace page={stage==="records"?"ho-so-qa":"kiem-duyet"}/>
  </>;
}
