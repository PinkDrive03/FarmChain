import { consolidatedHref, isDashboardPage } from "./rbac";
import type { PackerLot, WorkflowDetails } from "./packer";
export const qualityPages: Record<string, string> = {
  "ho-so-qa": "Hồ sơ chất lượng",
  "tong-quan": "Tổng quan QA",
  "yeu-cau-kiem-dinh": "Yêu cầu kiểm định",
  "kiem-duyet": "Kiểm định",
  "truy-vet-nguon-goc": "Truy vết nguồn gốc",
  "canh-bao-ai": "Cảnh báo AI",
  "chung-nhan": "Chứng nhận",
  "cach-ly-thu-hoi": "Cách ly & thu hồi",
  "nhat-ky": "Lịch sử hoạt động",
};
export const qaTabs = [
  "Tổng quan",
  "Nguồn gốc vùng trồng",
  "Nhật ký canh tác",
  "Lịch sử thu hoạch",
  "Tiếp nhận và đóng gói",
  "Kết quả kiểm định",
  "AI Risk Analysis",
  "Blockchain Verification",
];
export const qaLabels: Record<string, string> = {
  QUEUED: "Chờ tiếp nhận",
  DRAFT: "Đang lập hồ sơ",
  ISSUED: "Đã ban hành",
  ISSUED_COMPAT: "Đã đánh giá hồ sơ (API cũ)",
  CANCELLED: "Đã hủy yêu cầu",
  INPUT_APPROVAL_INHERITED: "Kế thừa kiểm định đầu vào",
  LOW: "Thấp",
  NORMAL: "Bình thường",
  HIGH: "Cao",
  URGENT: "Khẩn",
  APPROVED: "Phê duyệt",
  REJECTED: "Không đạt",
  SUPPLEMENT: "Yêu cầu bổ sung",
  RETEST: "Yêu cầu tái kiểm định",
  QUARANTINED: "Cách ly",
  RECALLED: "Thu hồi",
  PROPOSE_QUARANTINED: "Đề xuất cách ly",
  PROPOSE_RECALLED: "Đề xuất thu hồi",
  AMENDMENT: "Bản đính chính",
  OPEN: "Chưa xác minh",
  CONFIRMED: "Đã xác nhận",
  DISMISSED: "Đã bác bỏ",
  VERIFY_REQUESTED: "Cần xác minh thêm",
  RESOLVED: "Đã xử lý",
  PASS: "Đạt",
  FAIL: "Không đạt",
  NOT_APPLICABLE: "Không áp dụng",
  UNASSESSED: "Chưa đánh giá",
};
export const qLink = (
  page = "kiem-duyet",
  lot?: string,
  tab?: number,
  action?: string,
  report?: string,
  stage?: string,
) => {
  const p = new URLSearchParams();
  if (lot) p.set("lot", lot);
  if (tab !== undefined) p.set("tab", String(tab));
  if (action) p.set("action", action);
  if (report) p.set("report", report);
  if (stage && !["ho-so-qa","chung-nhan","cach-ly-thu-hoi","nhat-ky"].includes(page)) p.set("stage",stage.toLowerCase());
  return isDashboardPage(page) ? consolidatedHref("QA", page, p.toString()) : "/dashboard/kiem-duyet";
};
export type Criterion = {
  id: string;
  code: string;
  text: string;
  required: boolean;
  definition: {
    kind?: string;
    method?: string;
    threshold?: string;
    unit?: string;
    reference?: string;
  };
};
export type Checklist = {
  id: string;
  cropTypeId: string;
  version: number;
  standard: string;
  source: string | null;
  organizationId: string | null;
  status: string;
  items: Criterion[];
};
export type Observation = {
  item_id: string;
  actual_value: string;
  method: string;
  threshold: string;
  unit: string;
  reference: string;
  assessment: string;
  comment: string;
  evidence_ids: string[];
};
export type Sample = {
  code: string;
  sampled_on: string | null;
  results: Observation[];
};
export type InspectionDraft = {
  samples: Sample[];
  comment: string;
  evidence_ids: string[];
};
export type QaRequest = {
  stage: "INPUT"|"FINISHED";
  id: string;
  lot: PackerLot;
  version: number;
  dossierVersionId: string;
  priority: string;
  status: string;
  submittedAt: string;
  acceptedAt: string | null;
  assignedTo: string | null;
  inspector: string | null;
  sender: string;
  checklistId: string | null;
  retestHoldId: string | null;
  draft: InspectionDraft | null;
};
export type QaReport = {
  stage: "INPUT"|"FINISHED";
  id: string;
  lotId: string;
  inspectionId: string | null;
  decision: string;
  reason: string;
  snapshot: {
    samples?: Sample[];
    comment?: string;
    checklist?: Checklist;
    mode?: string;
    correction?: string;
    affectedLotIds?: string[];
    proposalId?: string | null;
    [key: string]: unknown;
  };
  issuedBy: string;
  issuedAt: string;
  correctsReportId: string | null;
  reviewId: string | null;
};
export type QaAlert = {
  id: string;
  lotId: string;
  type: string;
  source: string;
  method: string;
  reason: string;
  evidence: Record<string, unknown>;
  action: string;
  status: string;
  reviewedBy: string | null;
  reviewNote: string | null;
  reviewedAt: string | null;
};
export type QaData = {
  requests: QaRequest[];
  lots: PackerLot[];
  inspectors: { id: string; name: string; organizationId: string }[];
  checklists: Checklist[];
  crops: { id: string; name: string }[];
  reports: QaReport[];
  alerts: QaAlert[];
  history: {
    id: string;
    action: string;
    recordId: string;
    reason: string;
    date: string;
  }[];
  organizationId: string;
  isAdmin: boolean;
  generatedAt: string;
};
export type QaDossier = WorkflowDetails & {
  areas: {
    id: string;
    name: string;
    provinceCode: string | null;
    geometry: GeoJSON.Polygon | null;
    hectares: number;
  }[];
  harvests: {
    id: string;
    code: string;
    kind: string;
    harvestDate: string;
    kg: number;
    seasonId: string;
    status: string;
  }[];
  cases: QaRequest[];
  reports: QaReport[];
  legacyReviews: WorkflowDetails["reviews"];
};
export type TraceGraph = {
  rootId: string;
  upstreamIds: string[];
  downstreamIds: string[];
  nodes: {
    id: string;
    code: string;
    kind: string;
    status: string;
    kg: number;
    areaId: string;
    area: string;
    seasonId: string;
    season: string;
    canInspect: boolean;
    version: number;
  }[];
  edges: { from: string; to: string; kg: number }[];
  areas: { id: string; name: string; geometry: GeoJSON.Polygon | null }[];
};
export type ExternalCertificate = {
  certificate_id: string;
  lot_id: string | null;
  file_id: string;
  certificate_no: string;
  certificate_type: string;
  issuer_name: string;
  scope_text: string | null;
  issued_on: string | null;
  valid_from: string | null;
  valid_to: string | null;
  certificate_kind: string;
  fileName: string;
  organization: string;
};
export type QaFile = {
  id: string;
  name: string;
  type: string;
  checksum: string;
};
