"use client";

import Link from "next/link";
import { Suspense } from "react";
import { useT } from "@/components/language-provider";
import { useDashboard } from "./dashboard-context";
import { canViewPage, dashboardDestination, type DashboardPage } from "@/lib/rbac";
import { FarmerDashboard } from "./farmer-dashboard";
import { FacilityWorkspace } from "./facility-workspace";
import { ControlTower } from "./control-tower";

export function RoleDashboard({ page }: { page: DashboardPage }) {
  const t = useT();
  const { data } = useDashboard();
  const role = data.user.role;
  if (!canViewPage(role, page)) return <section><h1 className="workspace-title">{t("Trang này không dành cho vai trò của bạn")}</h1><Link href="/dashboard/tong-quan">{t("Về Tổng quan")}</Link></section>;
  if (dashboardDestination(role, page).page !== page) return <p role="status">{t("Đang tải…")}</p>;
  return <Suspense fallback={<p role="status">{t("Đang tải…")}</p>}>
    {role === "FARMER" && <FarmerDashboard page={page}/>}
    {(role === "PACKER"||role === "QA") && <FacilityWorkspace page={page}/>}
    {role === "ADMIN" && <ControlTower page={page}/>}
  </Suspense>;
}
