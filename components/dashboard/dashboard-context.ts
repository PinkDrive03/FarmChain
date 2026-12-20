"use client";

import { createContext, useContext } from "react";
import type { DashboardData } from "@/lib/api";

type DashboardContextValue = {
  data: DashboardData;
  onRefresh: () => void;
};

export const DashboardContext = createContext<DashboardContextValue | null>(null);

export function useDashboard() {
  const context = useContext(DashboardContext);
  if (!context) throw new Error("Dashboard data is unavailable outside the workspace.");
  return context;
}
