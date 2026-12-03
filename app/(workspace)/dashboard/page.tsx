import { redirect } from "next/navigation";
import { dashboardHref, overviewPage } from "@/lib/rbac";

export default function DashboardPage() {
  redirect(dashboardHref(overviewPage));
}
