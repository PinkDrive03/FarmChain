const actions: Record<string, string> = {
  LOGIN: "Đăng nhập", LOGOUT: "Đăng xuất", DEMO_LOGIN: "Đăng nhập", DEMO_SESSION_SWITCH: "Chuyển tài khoản",
  AREA_CREATED: "Tạo vùng trồng", AREA_UPDATED: "Cập nhật vùng trồng", SEASON_CREATED: "Tạo mùa vụ",
  SEASON_UPDATED: "Cập nhật mùa vụ", SEASON_COMPLETED: "Hoàn tất mùa vụ", SEASON_SUMMARY_REQUESTED: "Yêu cầu tổng hợp mùa vụ",
  CULTIVATION_LOG_CREATED: "Ghi nhật ký canh tác", FARM_TASK_PLANNED: "Lên lịch công việc", FARM_TASK_CANCELLED: "Hủy công việc",
  LOT_CREATED: "Ghi nhận thu hoạch", FARMER_PARTIAL_HANDOVER: "Gửi yêu cầu bàn giao", LOT_HANDOVER: "Bàn giao lô",
  HANDOVER_REJECTED: "Từ chối bàn giao", LOT_RECEIVED: "Tiếp nhận lô", CLASSIFIED: "Phân loại nguyên liệu",
  PACKAGING: "Đóng gói thành phẩm", PACKAGING_COMPLETED: "Hoàn tất đóng gói", PACKING_RELEASED: "Phát hành thành phẩm sau kiểm định đầu vào", DISPATCHED: "Xuất kho",
  INPUT_QA_APPROVED: "Kiểm định đầu vào đạt", INPUT_QA_REJECTED: "Kiểm định đầu vào không đạt",
  INPUT_QA_REQUESTED: "Mở kiểm định đầu vào", INPUT_QA_RETEST: "Yêu cầu kiểm định lại đầu vào",
  QA_SUBMITTED: "Gửi hồ sơ kiểm định", QA_ASSIGNED: "Tiếp nhận và phân công kiểm định", QA_STARTED: "Bắt đầu kiểm định",
  QA_DRAFT_SAVED: "Lưu nháp kiểm định", QA_APPROVED: "Phê duyệt kiểm định", QA_REJECTED: "Kiểm định không đạt",
  QA_SUPPLEMENT: "Yêu cầu bổ sung hồ sơ", SUPPLEMENT_RESPONDED: "Phản hồi bổ sung hồ sơ", QA_RETEST: "Yêu cầu tái kiểm định",
  QA_STANDARD_CREATED: "Tạo tiêu chuẩn kiểm định", QR_RESOLVER_INITIALIZED: "Cấu hình truy xuất QR", QR_ISSUED: "Phát hành QR",
  QUARANTINED: "Cách ly lô", RECALLED: "Thu hồi lô", CONTROL_CASE_OPENED: "Mở vụ việc điều phối",
  CONTROL_CASE_UPDATED: "Cập nhật vụ việc điều phối", CONTROL_DATA_EXPORTED: "Xuất dữ liệu giám sát",
  CONTROL_POLICY_VERSIONED: "Cập nhật chính sách giám sát", CATALOG_VERSIONED: "Cập nhật danh mục",
  CONSUMER_FEEDBACK_UPDATED: "Xử lý phản hồi khách hàng", FEEDBACK_CREATED: "Gửi phản hồi khách hàng",
  FILE_UPLOADED: "Tải tài liệu lên", FACILITY_ROLES_CHANGED: "Cập nhật quyền cơ sở", SYSTEM_SERVICES_PROBED: "Kiểm tra dịch vụ hệ thống",
  ACCOUNT_PROFILE_UPDATED: "Cập nhật thông tin tài khoản", USER_ORGANIZATION_CHANGED: "Chuyển tổ chức của tài khoản",
  ORGANIZATION_STATUS_CHANGED: "Đổi trạng thái tổ chức", AI_ALERT_ASSIGNED: "Phân công xử lý cảnh báo",
};
const entities: Record<string, string> = {
  CONSUMER_FEEDBACK: "Phản hồi khách hàng", CONTROL_CASE: "Vụ việc điều phối", CROP_SEASON: "Mùa vụ",
  CULTIVATION_LOG: "Nhật ký canh tác", EXPORT: "Tệp xuất dữ liệu", FARMING_TASK: "Công việc canh tác",
  GS1_CONFIG: "Cấu hình mã truy xuất", HARVEST_LOT: "Lô hàng", LOT_DOCUMENT: "Chứng từ lô hàng",
  LOT_TRANSFORMATION: "Mẻ xử lý", PLANTING_AREA: "Vùng trồng", PRODUCT_RECALL: "Cách ly / thu hồi",
  QA_CHECKLIST: "Tiêu chuẩn kiểm định", QA_INSPECTION: "Hồ sơ kiểm định", QA_INSPECTION_REPORT: "Báo cáo kiểm định",
  SUPPLEMENT_REQUEST: "Yêu cầu bổ sung", SYSTEM: "Hệ thống", USER_ACCOUNT: "Tài khoản", ORGANIZATION: "Tổ chức",
  AI_ALERT: "Cảnh báo", CONTROL_CONFIG: "Cấu hình giám sát",
};
const roles: Record<string, string> = { ADMIN: "Quản trị viên", FARMER: "Nông hộ", PACKER: "Cơ sở đóng gói", QA: "Kiểm định chất lượng", CUSTOMER: "Khách hàng", PUBLIC: "Khách truy cập" };
const outcomes: Record<string, string> = { SUCCESS: "Thành công", FAILED: "Thất bại", DENIED: "Bị từ chối", FAILURE: "Thất bại" };
const reasons: Record<string, string> = { IRRIGATION: "Tưới nước", WEEDING: "Làm cỏ", PEST_CHECK: "Kiểm tra sâu bệnh", FERTILIZATION: "Bón phân", PLANTING: "Gieo trồng", CARE: "Chăm sóc cây", HARVEST: "Thu hoạch" };

export const auditAction = (code: string) => actions[code] ?? `Thao tác hệ thống (${code})`;
export const auditEntity = (code: string) => entities[code] ?? `Hồ sơ (${code})`;
export const auditRole = (code: string) => roles[code] ?? code;
export const auditOutcome = (code: string) => outcomes[code] ?? code;
export const auditReason = (reason: string | null) => reason ? reasons[reason] ?? reason : "—";
