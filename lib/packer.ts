import type { Lot } from "./api";
export const packerPages: Record<string, string> = {
  "tong-quan": "Tổng quan Packer",
  "tiep-nhan-dong-goi": "Tiếp nhận & thu mua",
  "kho-nguyen-lieu": "Kho nguyên liệu",
  "dong-goi": "Phân loại & đóng gói",
  "kiem-dinh-chat-luong": "Kiểm định chất lượng",
  "kho-thanh-pham": "Kho thành phẩm",
  "qr-xuat-kho": "QR & xuất kho",
  "canh-bao-ai": "Cảnh báo AI",
  "nhat-ky": "Lịch sử hoạt động",
};
export const inspectionLabels: Record<string, string> = {
  HANDOVER_PENDING: "Chờ tiếp nhận",
  RECEIVED: "Đã nhập kho",
  PACKAGED: "Chưa gửi QA",
  QA_PENDING: "Chờ kiểm định",
  QA_REVIEWING: "Đang kiểm định",
  QA_SUPPLEMENT: "Yêu cầu bổ sung",
  APPROVED: "Đạt",
  REJECTED: "Không đạt",
  QUARANTINED: "Cách ly",
  QA_RETEST_PENDING: "Chờ tái kiểm định",
  RECALLED: "Thu hồi",
  CONSUMED: "Đã dùng hết",
  CANCELLED: "Đã từ chối",
};
export type Packaging = {
  specification: string;
  unit_net_kg: string;
  unit_count: number;
  packaged_at: string;
  handler: string;
  grade: string;
  location: string;
  expiry_date: string | null;
  expiry_basis: string | null;
};
export type Origin = {
  lotId: string;
  lotCode: string;
  farmer: string;
  areaId: string;
  area: string;
  seasonId: string;
  season: string | null;
  crop: string;
  harvestDate: string;
  status: string;
};
export type PackerLot = Lot & {
  kind: string;
  inCustody: boolean;
  availableKg: number;
  initialKg: number;
  usedKg: number;
  adjustmentKg: number;
  dispatchedKg: number;
  receivedAt: string;
  location: string | null;
  grade: string | null;
  packaging: Packaging | null;
  inventoryType: "RAW" | "FINISHED";
  origins: Origin[];
  blockchain: { status: string; confirmed: number; total: number };
  handover: null | {
    id: string;
    sourceLotId: string | null;
    status: string;
    expectedKg: number;
    returnedKg: number;
    sentAt: string;
    note: string;
    responseNote: string | null;
    farmer: string;
  };
  receipt: null | {
    id: string;
    receivedKg: number;
    lossKg: number;
    returnedKg: number;
    reason: string;
    date: string;
  };
  commercialEligible: boolean;
  commercialReason: string;
  qr: null | { code: string; url: string; imageUrl: string };
};
export type PackerInsight = {
  id: string;
  lotId: string;
  code: string;
  message: string;
  source: string;
  method: string;
  evidence: string[];
};
export type PackerData = {
  organizationId: string;
  lots: PackerLot[];
  insights: PackerInsight[];
  qaOrganizations: { id: string; name: string }[];
  recipients: { id: string; name: string; type: string }[];
  dispatches: {
    id: string;
    lotId: string;
    code: string;
    recipient: string;
    kg: number;
    unitCount: number | null;
    date: string;
    note: string | null;
  }[];
  history: {
    id: string;
    action: string;
    recordId: string;
    reason: string;
    date: string;
  }[];
  historyLimit: number;
  generatedAt: string;
};
export type WorkflowDetails = {
  qualityReports?: import("./quality").QaReport[];
  lot: PackerLot;
  activities: {
    id: string;
    type: string;
    detail: string;
    data: Record<string, string | number> | null;
    date: string;
    seasonId: string;
  }[];
  receipts: {
    id: string;
    code: string;
    expectedKg: number;
    receivedKg: number;
    lossKg: number;
    returnedKg: number;
    note: string;
    date: string;
  }[];
  transformations: {
    id: string;
    type: string;
    note: string;
    lossKg: number;
    byproductKg: number;
    byproductNote: string | null;
    date: string;
    lines: { lotId: string; code: string; role: string; kg: number }[];
  }[];
  adjustments: {
    id: string;
    type: string;
    deltaKg: number | null;
    beforeKg: number | null;
    afterKg: number | null;
    reason: string;
    date: string;
  }[];
  versions: {
    id: string;
    version: number;
    reason: string;
    snapshot: Record<string, unknown>;
    date: string;
  }[];
  reviews: {
    id: string;
    versionId: string;
    decision: string;
    reason: string;
    date: string;
  }[];
  supplements: {
    request_id: string;
    target_org_id: string;
    request_content: string;
    status: string;
  }[];
  blockchain: {
    id: string;
    eventType: string;
    status: string;
    txHash: string | null;
    error: string | null;
  }[];
};
export const packerLink = (page: string, lot?: string, action?: string) =>
  `/dashboard/${page}${lot || action ? "?" + new URLSearchParams({ ...(lot ? { lot } : {}), ...(action ? { action } : {}) }) : ""}`;
export const errorText = (e: unknown) =>
  e instanceof Error ? e.message : "Không hoàn tất được thao tác.";
