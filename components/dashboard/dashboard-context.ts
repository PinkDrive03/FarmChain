"use client";

import { createContext, useContext } from "react";
import type { DashboardData, Lot } from "@/lib/api";

export type WorkflowAction = "handover" | "receive" | "package" | "approve" | "reject" | "reject-handover";

type DashboardContextValue = {
  data: DashboardData;
  searchQuery: string;
  actionBusy: string | null;
  onCreateLot: () => void;
  onAction: (lot: Lot, action: WorkflowAction) => void;
  onRefresh: () => void;
};

export const DashboardContext = createContext<DashboardContextValue | null>(null);

export function useDashboard() {
  const context = useContext(DashboardContext);
  if (!context) throw new Error("Dashboard data is unavailable outside the workspace.");
  return context;
}
