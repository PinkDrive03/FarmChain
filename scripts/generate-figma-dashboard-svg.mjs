import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";

const output = resolve("design/figma/FarmChain-Dashboards-Editable.svg");
const clipboard = resolve("design/figma/FarmChain-Dashboards-Clipboard.html");
const preview = resolve("design/figma/FarmChain-Dashboards-Preview.html");

const W = 1440;
const H = 900;
const GAP_X = 88;
const GAP_Y = 110;
const START_Y = 160;
const palette = {
  ink: "#123629",
  muted: "#6B7F75",
  brand: "#08633F",
  brand2: "#0F7A4E",
  lime: "#94D82D",
  rail: "#063D2A",
  surface: "#FFFFFF",
  canvas: "#F4F9F6",
  soft: "#E8F5ED",
  line: "#D8E8DE",
  warning: "#F4B740",
};

const roleLabels = {
  FARMER: "Nông dân / Nông hộ",
  PACKER: "Cơ sở thu mua / Đóng gói",
  QA: "Kiểm soát chất lượng",
  ADMIN: "Quản trị viên",
  CUSTOMER: "Khách hàng / Người tiêu dùng",
};

const rolePages = {
  FARMER: [
    ["tong-quan", "Tổng quan"],
    ["lo-nong-san", "Lô & bàn giao"],
    ["vung-trong", "Vùng trồng & canh tác"],
    ["nhat-ky", "Nhật ký hoạt động"],
  ],
  PACKER: [
    ["tong-quan", "Tổng quan"],
    ["tiep-nhan-dong-goi", "Tiếp nhận & đóng gói"],
    ["vung-trong", "Vùng trồng cung cấp"],
    ["lo-nong-san", "Tất cả lô"],
    ["nhat-ky", "Nhật ký hoạt động"],
  ],
  QA: [
    ["tong-quan", "Tổng quan"],
    ["kiem-duyet", "Kiểm duyệt QA"],
    ["vung-trong", "Vùng trồng liên quan"],
    ["ho-so-qa", "Hồ sơ QA"],
    ["nhat-ky", "Lịch sử đánh giá"],
  ],
  ADMIN: [
    ["tong-quan", "Tổng quan"],
    ["lo-nong-san", "Lô toàn hệ thống"],
    ["vung-trong", "Bản đồ vùng trồng"],
    ["nhat-ky", "Nhật ký hệ thống"],
  ],
  CUSTOMER: [
    ["tong-quan", "Tổng quan"],
    ["lo-nong-san", "Sản phẩm đã truy xuất"],
    ["vung-trong", "Vùng trồng sản phẩm"],
  ],
};

const screens = Object.entries(rolePages).flatMap(([role, pages]) =>
  pages.map(([slug, label]) => ({ role, slug, label })),
);

const esc = (value) => String(value)
  .replaceAll("&", "&amp;")
  .replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;")
  .replaceAll('"', "&quot;");

const text = (x, y, value, size = 16, weight = 500, fill = palette.ink, anchor = "start") =>
  `<text x="${x}" y="${y}" font-family="Nunito, Arial, sans-serif" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${anchor}">${esc(value)}</text>`;

const rect = (x, y, width, height, fill, radius = 0, stroke = "none", strokeWidth = 1) =>
  `<rect x="${x}" y="${y}" width="${width}" height="${height}" rx="${radius}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeWidth}"/>`;

const line = (x1, y1, x2, y2, stroke = palette.line, width = 1) =>
  `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${stroke}" stroke-width="${width}"/>`;

function iconBox(x, y, label, active = false) {
  return `<g id="Icon-${esc(label)}">${rect(x, y, 44, 44, active ? palette.lime : "rgba(255,255,255,.08)", 13)}${text(x + 22, y + 28, label.slice(0, 2).toUpperCase(), 11, 800, active ? palette.rail : "#FFFFFF", "middle")}</g>`;
}

function logo(x, y) {
  return `<g id="Brand-Logo">${rect(x, y, 40, 40, palette.lime, 12)}<path d="M${x + 20} ${y + 31}V${y + 13}M${x + 20} ${y + 20}C${x + 12} ${y + 20},${x + 11} ${y + 13},${x + 11} ${y + 10}C${x + 18} ${y + 10},${x + 20} ${y + 14},${x + 20} ${y + 20}M${x + 20} ${y + 17}C${x + 28} ${y + 17},${x + 30} ${y + 10},${x + 30} ${y + 7}C${x + 23} ${y + 7},${x + 20} ${y + 11},${x + 20} ${y + 17}" fill="none" stroke="${palette.rail}" stroke-width="2.5" stroke-linecap="round"/></g>`;
}

function sidebar(screen) {
  const items = rolePages[screen.role];
  const start = 174;
  return `<g id="Sidebar-${screen.role}">
    ${rect(0, 0, 92, H, palette.rail)}
    ${logo(26, 28)}
    ${iconBox(24, 91, "≡")}
    ${items.map(([slug, label], i) => iconBox(24, start + i * 62, label, slug === screen.slug)).join("")}
    ${iconBox(24, 704, "VI")}
    ${iconBox(24, 766, "⚙")}
    ${rect(24, 828, 44, 44, "#FFFFFF", 22)}
    ${text(46, 856, screen.role.slice(0, 1), 13, 900, palette.brand, "middle")}
  </g>`;
}

function topbar(screen) {
  return `<g id="Topbar">
    ${rect(92, 0, W - 92, 92, palette.surface)}
    ${line(92, 91, W, 91)}
    ${text(132, 40, screen.label, 24, 800)}
    ${text(132, 67, roleLabels[screen.role], 14, 600, palette.muted)}
    ${rect(850, 24, 310, 44, palette.canvas, 12, palette.line)}
    ${text(876, 52, "Tìm kiếm trong hệ thống...", 14, 500, palette.muted)}
    ${rect(1180, 24, 44, 44, palette.soft, 12)}${text(1202, 52, "↻", 18, 800, palette.brand, "middle")}
    ${rect(1240, 22, 164, 48, palette.surface, 12, palette.line)}
    ${rect(1252, 30, 32, 32, palette.brand, 16)}${text(1268, 51, screen.role.slice(0, 1), 12, 900, "#FFFFFF", "middle")}
    ${text(1296, 43, roleLabels[screen.role].split(" / ")[0], 12, 800)}
    ${text(1296, 61, "Đang hoạt động", 11, 600, palette.brand2)}
  </g>`;
}

function header(title, subtitle, action) {
  return `<g id="Page-Header">${text(132, 142, title, 30, 900)}${text(132, 173, subtitle, 15, 500, palette.muted)}${action ? `${rect(1184, 120, 220, 48, palette.brand, 13)}${text(1294, 151, action, 14, 800, "#FFFFFF", "middle")}` : ""}</g>`;
}

function metricCards(labels) {
  return `<g id="Metric-Cards">${labels.map((label, i) => {
    const x = 132 + i * 310;
    return `<g id="Metric-${i + 1}">${rect(x, 204, 286, 116, palette.surface, 18, palette.line)}${rect(x + 20, 226, 42, 42, palette.soft, 12)}${text(x + 41, 253, "0", 16, 900, palette.brand, "middle")}${text(x + 78, 246, label, 13, 700, palette.muted)}${text(x + 78, 282, "—", 27, 900)}</g>`;
  }).join("")}</g>`;
}

function emptyState(x, y, width, height, titleValue, detail) {
  return `<g id="Empty-State">${rect(x, y, width, height, palette.surface, 18, palette.line)}${rect(x + width / 2 - 28, y + 48, 56, 56, palette.soft, 18)}${text(x + width / 2, y + 83, "○", 22, 900, palette.brand, "middle")}${text(x + width / 2, y + 138, titleValue, 17, 800, palette.ink, "middle")}${text(x + width / 2, y + 165, detail, 13, 500, palette.muted, "middle")}</g>`;
}

function overview(screen) {
  const titles = {
    FARMER: ["Quản lý mùa vụ", "Theo dõi vùng trồng, mùa vụ và lô nông sản trong một nơi."],
    PACKER: ["Không gian đóng gói", "Tiếp nhận, sơ chế, đóng gói và chuyển kiểm định."],
    QA: ["Kiểm soát chất lượng", "Rà soát hồ sơ và ra quyết định kiểm định minh bạch."],
    ADMIN: ["Quản trị hệ thống", "Giám sát tài khoản, dữ liệu và hoạt động toàn hệ thống."],
    CUSTOMER: ["Truy xuất nguồn gốc", "Nhập mã hoặc quét QR để xem hành trình sản phẩm."],
  };
  const [titleValue, subtitle] = titles[screen.role];
  if (screen.role === "CUSTOMER") return customerOverview(titleValue, subtitle);
  const metrics = screen.role === "FARMER"
    ? ["Vùng trồng", "Mùa vụ", "Lô nông sản", "Chờ bàn giao"]
    : screen.role === "PACKER"
      ? ["Chờ tiếp nhận", "Đang xử lý", "Đã đóng gói", "Chờ QA"]
      : screen.role === "QA"
        ? ["Chờ kiểm định", "Đang đánh giá", "Đạt", "Cần xử lý"]
        : ["Tài khoản", "Lô toàn hệ thống", "Cảnh báo", "Hoạt động hôm nay"];
  return `${header(titleValue, subtitle, screen.role === "FARMER" ? "+ Tạo lô nông sản" : null)}${metricCards(metrics)}
    <g id="Workflow-Panel">${rect(132, 348, 758, 486, palette.surface, 18, palette.line)}${text(158, 390, "Quy trình đang theo dõi", 18, 800)}${text(158, 415, "Các bước nghiệp vụ sẽ xuất hiện khi có dữ liệu.", 13, 500, palette.muted)}${["Khởi tạo", "Xử lý", "Kiểm định", "Hoàn tất"].map((v, i) => `${rect(164, 465 + i * 76, 36, 36, i === 0 ? palette.brand : palette.soft, 11)}${text(182, 489 + i * 76, i + 1, 12, 800, i === 0 ? "#FFFFFF" : palette.brand, "middle")}${text(220, 481 + i * 76, v, 14, 800)}${text(220, 503 + i * 76, "Chưa có dữ liệu để hiển thị", 12, 500, palette.muted)}${i < 3 ? line(182, 505 + i * 76, 182, 535 + i * 76, palette.line, 2) : ""}`).join("")}</g>
    <g id="Recent-Activity">${rect(914, 348, 490, 486, palette.surface, 18, palette.line)}${text(940, 390, "Hoạt động gần đây", 18, 800)}${emptyState(940, 430, 438, 360, "Chưa có hoạt động", "Dữ liệu mới sẽ được cập nhật tại đây.")}</g>`;
}

function customerOverview(titleValue, subtitle) {
  return `${header(titleValue, subtitle)}
    <g id="Trace-Card">${rect(132, 212, 780, 330, palette.surface, 20, palette.line)}${text(166, 258, "Tra cứu mã sản phẩm", 22, 900)}${text(166, 286, "Nhập mã truy xuất được in trên tem sản phẩm.", 14, 500, palette.muted)}${rect(166, 324, 560, 54, palette.canvas, 14, palette.line)}${text(188, 357, "Nhập mã lô hoặc mã QR", 15, 500, palette.muted)}${rect(742, 324, 136, 54, palette.brand, 14)}${text(810, 358, "Tra cứu", 15, 800, "#FFFFFF", "middle")}${line(166, 416, 878, 416)}${text(166, 454, "Hoặc sử dụng camera điện thoại", 14, 700)}${rect(166, 474, 220, 46, palette.soft, 13)}${text(276, 503, "Quét mã QR", 14, 800, palette.brand, "middle")}</g>
    <g id="QR-Preview">${rect(938, 212, 466, 330, palette.soft, 20, palette.line)}${rect(1080, 268, 180, 180, "#FFFFFF", 18)}${text(1170, 360, "QR", 42, 900, palette.brand, "middle")}${text(1170, 490, "Sẵn sàng quét", 14, 800, palette.ink, "middle")}</g>
    ${emptyState(132, 572, 1272, 262, "Chưa có sản phẩm đã truy xuất", "Lịch sử tra cứu hợp lệ sẽ xuất hiện tại đây.")}`;
}

function toolbar(buttonText) {
  return `<g id="List-Toolbar">${rect(132, 204, 1272, 82, palette.surface, 16, palette.line)}${rect(156, 222, 408, 46, palette.canvas, 12, palette.line)}${text(180, 251, "Tìm kiếm theo mã, tên hoặc trạng thái...", 13, 500, palette.muted)}${rect(584, 222, 158, 46, palette.surface, 12, palette.line)}${text(663, 251, "Tất cả trạng thái", 13, 700, palette.ink, "middle")}${rect(758, 222, 126, 46, palette.surface, 12, palette.line)}${text(821, 251, "Bộ lọc", 13, 700, palette.ink, "middle")}${buttonText ? `${rect(1182, 222, 198, 46, palette.brand, 12)}${text(1281, 251, buttonText, 13, 800, "#FFFFFF", "middle")}` : ""}</g>`;
}

function listPage(screen) {
  const action = screen.role === "FARMER" ? "+ Tạo lô mới" : screen.role === "PACKER" ? "+ Tiếp nhận lô" : null;
  return `${header(screen.label, "Quản lý dữ liệu liên kết theo đúng phạm vi vai trò.")}${toolbar(action)}
    <g id="Data-Table">${rect(132, 310, 1272, 524, palette.surface, 18, palette.line)}${rect(132, 310, 1272, 62, palette.soft, 18)}${["Mã lô", "Tên sản phẩm", "Nguồn gốc", "Trạng thái", "Cập nhật", "Thao tác"].map((v, i) => text([158, 350, 620, 866, 1080, 1282][i], 350, v, 13, 800, palette.ink, i === 5 ? "middle" : "start")).join("")}${emptyState(158, 404, 1220, 396, "Chưa có dữ liệu", "Tạo mới hoặc điều chỉnh bộ lọc để bắt đầu.")}</g>`;
}

function mapPage(screen) {
  const permissions = {
    FARMER: "Tạo và chỉnh sửa ranh giới Polygon, quản lý mùa vụ và cây trồng.",
    PACKER: "Xem vùng trồng đã cung cấp lô hàng cho cơ sở của bạn.",
    QA: "Đối chiếu vùng trồng liên quan đến các lô đang kiểm định.",
    ADMIN: "Bản đồ tổng hợp toàn hệ thống theo quyền quản trị.",
    CUSTOMER: "Chỉ hiển thị vùng trồng thuộc sản phẩm được phép công khai.",
  };
  return `${header(screen.label, permissions[screen.role], screen.role === "FARMER" ? "+ Thêm vùng trồng" : null)}
    <g id="Map-Toolbar">${rect(132, 204, 1272, 70, palette.surface, 16, palette.line)}${rect(156, 216, 440, 46, palette.canvas, 12, palette.line)}${text(180, 245, "Tìm địa điểm trên bản đồ...", 13, 500, palette.muted)}${rect(1034, 216, 166, 46, palette.brand, 12)}${text(1117, 245, "Bản đồ 2D", 13, 800, "#FFFFFF", "middle")}${rect(1208, 216, 166, 46, palette.surface, 12, palette.line)}${text(1291, 245, "Mô hình 3D", 13, 800, palette.ink, "middle")}</g>
    <g id="Polygon-Map">${rect(132, 298, 862, 536, "#DDEBE4", 18, palette.line)}${[0,1,2,3,4,5].map(i => line(150, 330 + i * 84, 976, 330 + i * 84, "#C5D9CD")).join("")}${[0,1,2,3,4,5,6,7].map(i => line(170 + i * 106, 316, 170 + i * 106, 816, "#C5D9CD")).join("")}<path d="M340 612 L442 428 L684 390 L806 548 L714 690 L474 726 Z" fill="#93D6A8" fill-opacity=".68" stroke="${palette.brand}" stroke-width="4" stroke-linejoin="round"/>${[[340,612],[442,428],[684,390],[806,548],[714,690],[474,726]].map(([x,y]) => `<circle cx="${x}" cy="${y}" r="8" fill="#FFFFFF" stroke="${palette.brand}" stroke-width="4"/>`).join("")}${rect(158, 318, 174, 42, palette.surface, 11, palette.line)}${text(245, 345, "Công cụ Polygon", 13, 800, palette.brand, "middle")}${text(562, 570, "Chưa có vùng trồng", 18, 900, palette.brand, "middle")}${text(562, 595, "Polygon minh họa — không phải dữ liệu đo đạc", 12, 600, palette.muted, "middle")}</g>
    <g id="Area-Details">${rect(1018, 298, 386, 536, palette.surface, 18, palette.line)}${text(1046, 340, "Thông tin vùng trồng", 18, 900)}${text(1046, 374, "Tên vùng", 12, 700, palette.muted)}${rect(1046, 388, 330, 46, palette.canvas, 11, palette.line)}${text(1062, 417, "Chưa chọn vùng trồng", 13, 500, palette.muted)}${text(1046, 470, "Diện tích", 12, 700, palette.muted)}${text(1046, 502, "— m²  /  — ha", 22, 900)}${line(1046, 528, 1376, 528)}${text(1046, 566, "Mùa vụ hiện tại", 12, 700, palette.muted)}${text(1046, 596, "Chưa có dữ liệu", 15, 800)}${text(1046, 638, "Loại cây", 12, 700, palette.muted)}${text(1046, 668, "Chưa xác định", 15, 800)}${rect(1046, 742, 330, 50, screen.role === "FARMER" ? palette.brand : palette.soft, 13)}${text(1211, 773, screen.role === "FARMER" ? "Lưu ranh giới" : "Xem chi tiết", 14, 800, screen.role === "FARMER" ? "#FFFFFF" : palette.brand, "middle")}</g>`;
}

function activityPage(screen) {
  return `${header(screen.label, "Theo dõi lịch sử thao tác và thay đổi trạng thái.")}${toolbar(null)}
    <g id="Activity-Timeline">${rect(132, 310, 1272, 524, palette.surface, 18, palette.line)}${text(162, 352, "Dòng thời gian hoạt động", 17, 900)}${line(162, 376, 1374, 376)}${emptyState(158, 402, 1220, 398, "Chưa có nhật ký", "Hoạt động hợp lệ sẽ được ghi nhận tự động tại đây.")}</g>`;
}

function processingPage(screen) {
  const qa = screen.slug === "kiem-duyet";
  const labels = qa ? ["Chờ kiểm định", "Đang đánh giá", "Đã phê duyệt", "Không đạt"] : ["Chờ tiếp nhận", "Đang phân loại", "Đang đóng gói", "Chờ QA"];
  return `${header(screen.label, qa ? "Tiếp nhận yêu cầu và ghi nhận kết quả kiểm định." : "Quản lý quy trình tiếp nhận, sơ chế và đóng gói.", qa ? null : "+ Tiếp nhận lô")}${metricCards(labels)}
    <g id="Queue-Tabs">${rect(132, 348, 1272, 486, palette.surface, 18, palette.line)}${["Đang chờ", "Đang xử lý", "Đã hoàn tất"].map((v, i) => `${rect(158 + i * 150, 374, 134, 42, i === 0 ? palette.soft : palette.surface, 11)}${text(225 + i * 150, 401, v, 13, 800, i === 0 ? palette.brand : palette.muted, "middle")}`).join("")}${line(158, 430, 1378, 430)}${emptyState(158, 454, 1220, 344, qa ? "Không có lô chờ kiểm định" : "Không có lô chờ tiếp nhận", "Các yêu cầu mới sẽ xuất hiện tại đây.")}</g>`;
}

function qaProfilePage(screen) {
  return `${header(screen.label, "Quản lý tiêu chí, minh chứng và lịch sử phê duyệt.", "+ Tạo bộ tiêu chí")}${toolbar("+ Thêm hồ sơ")}
    <g id="QA-Documents">${rect(132, 310, 1272, 524, palette.surface, 18, palette.line)}${text(162, 352, "Hồ sơ kiểm định", 17, 900)}${line(162, 376, 1374, 376)}${emptyState(158, 402, 1220, 398, "Chưa có hồ sơ QA", "Tạo hồ sơ hoặc tiếp nhận yêu cầu kiểm định để bắt đầu.")}</g>`;
}

function content(screen) {
  if (screen.slug === "tong-quan") return overview(screen);
  if (screen.slug === "vung-trong") return mapPage(screen);
  if (screen.slug === "nhat-ky") return activityPage(screen);
  if (screen.slug === "tiep-nhan-dong-goi" || screen.slug === "kiem-duyet") return processingPage(screen);
  if (screen.slug === "ho-so-qa") return qaProfilePage(screen);
  return listPage(screen);
}

function renderScreen(screen, index) {
  const col = index % 3;
  const row = Math.floor(index / 3);
  const x = 48 + col * (W + GAP_X);
  const y = START_Y + row * (H + GAP_Y);
  const name = `${String(index + 1).padStart(2, "0")} · ${screen.role} · ${screen.label}`;
  return `<g id="${esc(name)}" transform="translate(${x} ${y})">
    ${rect(0, -42, W, 32, "none")}${text(0, -18, name, 17, 900, palette.brand)}
    ${rect(0, 0, W, H, palette.canvas, 24, palette.line, 2)}
    ${sidebar(screen)}${topbar(screen)}<g id="Main-Content">${content(screen)}</g>
  </g>`;
}

const rows = Math.ceil(screens.length / 3);
const totalWidth = 3 * W + 2 * GAP_X + 96;
const totalHeight = START_Y + rows * H + (rows - 1) * GAP_Y + 80;
const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${totalWidth}" height="${totalHeight}" viewBox="0 0 ${totalWidth} ${totalHeight}">
  <title>FarmChain Dashboard UI — Editable Layers</title>
  ${rect(0, 0, totalWidth, totalHeight, "#ECF4EF")}
  <g id="Document-Header">${text(48, 60, "FarmChain · Dashboard UI", 34, 900, palette.ink)}${text(48, 96, "21 màn hình theo 5 vai trò · Editable SVG layers · Không bao gồm Landing", 16, 600, palette.muted)}${rect(totalWidth - 330, 42, 282, 48, palette.brand, 14)}${text(totalWidth - 189, 72, "FARMCHAIN DESIGN SYSTEM", 13, 900, "#FFFFFF", "middle")}</g>
  <g id="Screens">${screens.map(renderScreen).join("\n")}</g>
</svg>`;

const html = `<!doctype html><html lang="vi"><meta charset="utf-8"><title>FarmChain Figma Clipboard</title><style>body{font:14px system-ui;background:#eef6f1;color:#123629;margin:0;padding:24px}.bar{display:flex;gap:12px;align-items:center;margin-bottom:16px}button{background:#08633f;color:white;border:0;border-radius:10px;padding:12px 18px;font-weight:700}textarea{width:100%;height:calc(100vh - 96px);box-sizing:border-box;border:1px solid #cfe2d6;border-radius:14px;padding:16px;font:12px ui-monospace,monospace}</style><div class="bar"><strong>FarmChain · 21 dashboard screens · Editable SVG</strong><button onclick="navigator.clipboard.writeText(document.querySelector('textarea').value)">Copy SVG</button></div><textarea>${svg.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")}</textarea></html>`;

mkdirSync(dirname(output), { recursive: true });
writeFileSync(output, svg, "utf8");
writeFileSync(clipboard, html, "utf8");
writeFileSync(preview, `<!doctype html><html><meta charset="utf-8"><style>html,body{margin:0;background:#ecf4ef}img{display:block;width:1148px;height:auto}</style><img src="./FarmChain-Dashboards-Editable.svg" alt="FarmChain dashboard overview"></html>`, "utf8");
console.log(JSON.stringify({ output, clipboard, preview, screens: screens.length, width: totalWidth, height: totalHeight }));
