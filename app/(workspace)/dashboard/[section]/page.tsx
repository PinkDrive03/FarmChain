import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { RoleDashboard } from "@/components/dashboard/role-dashboard";
import { dashboardPages, isDashboardPage } from "@/lib/rbac";

type Props = { params: Promise<{ section: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  return Object.keys(dashboardPages).map((section) => ({ section }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { section } = await params;
  return isDashboardPage(section) ? { title: `${dashboardPages[section].title} | FarmChain` } : {};
}

export default async function WorkspaceSection({ params }: Props) {
  const { section } = await params;
  if (!isDashboardPage(section)) notFound();
  return <RoleDashboard page={section} />;
}
