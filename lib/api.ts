import { presentRecords, recordLabel } from "./record-labels";

export type Role = "FARMER" | "PACKER" | "QA" | "ADMIN" | "CUSTOMER";

export type Account = {
  id: string;
  email: string;
  fullName: string;
  role: Role;
  primaryRole?: Role;
  workspaceRole?: Role;
  roles?: Role[];
  organizationId?: string;
  roleLabel: string;
  avatar: string;
  organization: string;
  demoPassword?: string;
};

export function workspaceAccount(user:Account):Account {
  return {...user,primaryRole:user.primaryRole??user.role,role:user.workspaceRole??(user.role==="QA"?"PACKER":user.role)};
}

export function hasWorkspaceRole(user:Account,role:Role){
  return (user.roles??[user.primaryRole??user.role]).includes(role);
}

export type Lot = {
  cropTypeId?: string | null;
  kind?: string;
  custodianOrgId?:string|null;
  qaOrgId?:string|null;
  id: string;
  code: string;
  name: string;
  crop: string;
  area: string;
  quantityKg: number;
  receivedKg: number | null;
  packagedKg: number | null;
  harvestDate: string;
  status: string;
  statusLabel: string;
  version: number;
  updatedAt: string;
};

export type DashboardData = {
  user: Account;
  capabilities: string[];
  demoSwitcher: boolean;
  stats: Array<{ label: string; value: string; unit: string; hint: string; tone: "emerald" | "lime" | "teal" | "amber" }>;
  lots: Lot[];
  activities: Array<{ id: string; title: string; action: string; time: string }>;
  growingAreas: GrowingArea[];
  cultivationLogs: CultivationEntry[];
  serverTime: string;
};

export type AreaSeason = {
  id: string;
  name: string;
  startDate: string;
  endDate: string | null;
  status: string;
};

export type GrowingArea = {
  showOnCultivationMap?:boolean;
  id: string;
  code: string;
  name: string;
  cropTypeId: string;
  crop: string;
  areaHectares: number;
  areaSquareMeters: number;
  boundaryGeojson: GeoJSON.Polygon | null;
  provinceCode?: string | null;
  commune?: string | null;
  version?: number;
  status: string;
  organization: string;
  canEdit: boolean;
  seasons: AreaSeason[];
};

export type CultivationEntry = {
  id: string;
  areaId: string;
  activity: string;
  detail: string;
  occurredAt: string;
  locked: boolean;
};

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

// Keep requests on the device's current host. Next.js forwards them to the API.
export const API_URL = "/backend";

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "Accept-Language": typeof document !== "undefined" ? document.documentElement.lang || "vi" : "vi",
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Không thể kết nối máy chủ." }));
    const detail = Array.isArray(body.detail) ? body.detail.map((item: {loc?: (string | number)[]; msg?: string}) => `${item.loc?.slice(1).join(".") ?? "Dữ liệu"}: ${item.msg ?? "không hợp lệ"}`).join("; ") : body.detail;
    throw new ApiError(typeof detail === "string" ? recordLabel(detail) : "Có lỗi xảy ra.", response.status);
  }
  return presentRecords(await response.json()) as T;
}

export function formatDateTime(value: string, locale: "vi"|"en" = "vi") {
  const timestamp = /(?:Z|[+-]\d{2}:\d{2})$/i.test(value) ? value : `${value}Z`;
  return new Intl.DateTimeFormat(locale === "en" ? "en-GB" : "vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh",
    dateStyle: "short",
    timeStyle: "short",
  }).format(new Date(timestamp));
}

