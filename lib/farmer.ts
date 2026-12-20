import type { GrowingArea, Lot } from "./api";

export const activityLabels: Record<string, string> = {
  SOWING: "Gieo trồng",
  IRRIGATION: "Tưới nước",
  FERTILIZER: "Bón phân",
  PESTICIDE: "Phun thuốc",
  PEST_CHECK: "Kiểm tra sâu bệnh",
  WEEDING: "Làm cỏ",
  CARE: "Chăm sóc cây",
  HARVEST: "Thu hoạch",
  OTHER: "Hoạt động khác",
};
export const stateLabels: Record<string, string> = {
  CULTIVATING:"Chờ bàn giao",
  PLANNED: "Dự kiến",
  ACTIVE: "Đang hoạt động",
  COMPLETED: "Hoàn tất",
  CANCELLED: "Đã hủy",
  DONE: "Đã thực hiện",
  PENDING: "Chờ tiếp nhận",
  ACCEPTED: "Đã tiếp nhận",
  REJECTED: "Đã từ chối",
};
export type Season = {
  id: string;
  areaId: string;
  area: string;
  crop: string;
  name: string;
  variety: string | null;
  actualAreaHa: number;
  startDate: string;
  endDate: string | null;
  expectedHarvestDate: string | null;
  expectedYieldKg: number | null;
  harvestedKg: number;
  harvestCount: number;
  status: string;
  version: number;
};
export type FarmActivity = {
  id: string;
  logId: string;
  seasonId: string;
  areaId: string;
  type: string;
  detail: string;
  date: string;
  occurredAt: string;
  data: Record<string, string | number>;
  locked: boolean;
  files: { id: string; name: string; url: string; mimeType?: string }[];
};
export type FarmTask = {
  id: string;
  seasonId: string;
  type: string;
  title: string;
  plannedAt: string;
  status: string;
  notes: string | null;
  completedLogId: string | null;
  version: number;
};
export type FarmLot = Lot & {
  seasonId: string;
  areaId: string;
  originalKg: number;
  allocatedKg: number;
  remainingKg: number;
  quality: string | null;
  notes: string | null;
};
export type Handover = {
  id: string;
  sourceLotId: string;
  lotId: string;
  code: string;
  packer: string;
  quantityKg: number;
  receivedKg: number | null;
  returnedKg?:number;
  status: string;
  lotStatus: string;
  date: string;
  note: string;
};
export type Insight = {
  id: string;
  seasonId: string;
  areaId: string;
  code: string;
  message: string;
  evidence: string[];
  source: string;
  method: string;
};
export type FarmerData = {
  areas: GrowingArea[];
  seasons: Season[];
  activities: FarmActivity[];
  lots: FarmLot[];
  handovers: Handover[];
  packers: { id: string; name: string }[];
  tasks: FarmTask[];
  insights: Insight[];
  history: {
    id: string;
    action: string;
    entity: string;
    recordId: string;
    reason: string;
    occurredAt: string;
  }[];
  historyLimit: number;
  generatedAt: string;
};
export const seasonHref = (id: string, action?: string, type?: string) =>
  `/dashboard/mua-vu?${new URLSearchParams({ season: id, ...(action ? { action } : {}), ...(type ? { type } : {}) })}`;
export const number = (n: number, locale: "vi"|"en" = "vi") =>
  new Intl.NumberFormat(locale === "en" ? "en-GB" : "vi-VN", { maximumFractionDigits: 3 }).format(n);
export const dateLabel = (s: string | null, locale: "vi"|"en" = "vi") =>
  s ? (locale === "en" ? new Intl.DateTimeFormat("en-GB",{timeZone:"Asia/Ho_Chi_Minh",dateStyle:"medium"}).format(new Date(s.length===10?s+"T00:00:00+07:00":s)) : s.split("-").reverse().join("/")) : locale === "en" ? "Not declared" : "Chưa khai báo";
export function localNow() {
  return new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Ho_Chi_Minh",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  })
    .format(new Date())
    .replace(" ", "T");
}
