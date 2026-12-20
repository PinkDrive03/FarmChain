"use client";
import { useT } from "@/components/language-provider";
import Link from "next/link";
import { recordLabel } from "@/lib/record-labels";
import { translateUi, type UiLocale } from "@/lib/i18n";
import { useState, type FormEvent } from "react";
import { api, formatDateTime, hasWorkspaceRole } from "@/lib/api";
import { number } from "@/lib/farmer";
import { verificationLabel } from "@/lib/customer";
import { inspectionLabels, errorText, packerLink, type PackerLot } from "@/lib/packer";
import {
  qaTabs,
  qLink as baseQLink,
  qaLabels,
  type QaDossier,
  type QaRequest,
  type QaData,
  type QaReport,
  type QaAlert,
} from "@/lib/quality";
import { Field, Empty, PagedTable } from "./farmer-ui";
import { useDashboard } from "./dashboard-context";
import { LotEvidence } from "./farmer-evidence";
import { QaInspectionEditor } from "./quality-editor";
import { QaGenealogy, QaPolygon } from "./quality-genealogy";
const qLink=baseQLink;

function downloadReport(r: QaReport, locale: UiLocale) {
  const label = (text: string) => translateUi(text, locale);
  const escape = (v: unknown) =>
    String(v ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c]!,
    );
  const rows = (r.snapshot.samples ?? [])
    .flatMap((s) =>
      s.results.map(
        (v) =>
          `<tr>${[s.code, s.sampled_on, v.item_id, v.actual_value, v.unit, v.method, v.threshold, v.reference, label(qaLabels[v.assessment] || v.assessment), v.comment].map((x) => `<td>${escape(x)}</td>`).join("")}</tr>`,
      ),
    )
    .join("");
  const headings = ["Mẫu", "Ngày lấy mẫu", "Chỉ tiêu", "Kết quả thực", "Đơn vị", "Phương pháp", "Ngưỡng", "Nguồn", "Đánh giá", "Nhận xét"];
  const body = `<!doctype html><html lang="${locale}"><meta charset="utf-8"><title>${label("Báo cáo QA")} ${escape(r.id)}</title><style>body{font:14px Arial;margin:35px;color:#172b1e}table{border-collapse:collapse;width:100%}th,td{border:1px solid #999;padding:7px;text-align:left}p{white-space:pre-wrap}</style>
<h1>${label("Kết quả kiểm định nội bộ FarmChain")}</h1><p>${label("Không phải chứng nhận an toàn do tổ chức bên thứ ba cấp.")}</p>
<p>${label("Mã báo cáo:")} ${escape(r.id)}<br>${label("Lô:")} ${escape(r.lotId)}<br>${label("Quyết định:")} ${escape(label(qaLabels[r.decision] || r.decision))}<br>${label("Người ban hành:")} ${escape(r.issuedBy)}<br>${label("Thời điểm:")} ${escape(formatDateTime(r.issuedAt, locale))}</p>
<p>${label("Căn cứ:")} ${escape(r.reason)}</p><p>${label("Tiêu chuẩn:")} ${escape(r.snapshot.checklist?.standard)} · ${escape(r.snapshot.checklist?.source)}</p>
<table><thead><tr>${headings.map((x) => `<th>${label(x)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table><p>${escape(r.snapshot.comment || r.snapshot.correction)}</p><p>${label("Đính chính báo cáo:")} ${escape(r.correctsReportId)}</p></html>`;
  const url = URL.createObjectURL(
    new Blob([body], { type: "text/html;charset=utf-8" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = `FarmChain-QA-${r.id}.html`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function QaReportList({
  reports,
  lots,
  page,
  isAdmin = false,
}: {
  reports: QaReport[];
  lots: PackerLot[];
  page: string;
  isAdmin?: boolean;
}) {
  const uiText = useT();
  const {data:dashboard}=useDashboard();
  const canInspect=hasWorkspaceRole(dashboard.user,"QA");
  return reports.length ? (
    <div>
      {reports.map((r) => (
        <article className="qa-report" key={r.id}>
          <details>
            <summary>
              {lots.find((l) => l.id === r.lotId)?.code || r.lotId} · {uiText(r.stage==="INPUT"?"Đầu vào":"Thành phẩm")} ·{" "}
              {uiText(qaLabels[r.decision] || r.decision)} ·{" "}
              {formatDateTime(r.issuedAt, uiText.locale)}
            </summary>
            <p className="farm-code">
              {uiText("Báo cáo ")}{r.id}
              {r.correctsReportId && uiText(` · Đính chính ${r.correctsReportId}`)}
            </p>
            <p>{r.reason}</p>
            <p>
              {uiText("Người thực hiện: ")}{r.issuedBy} · {formatDateTime(r.issuedAt, uiText.locale)}
            </p>
            {r.snapshot.checklist && (
              <p>
                {uiText("Tiêu chuẩn: ")}{recordLabel(r.snapshot.checklist.standard)} · v
                {r.snapshot.checklist.version}
                <small>{r.snapshot.checklist.source ? recordLabel(r.snapshot.checklist.source) : ""}</small>
              </p>
            )}
            {r.snapshot.mode === "COMPAT_DOCUMENT_REVIEW" && (
              <p>{uiText("Chỉ đánh giá hồ sơ; chưa có kết quả đo hoặc xét nghiệm.")}</p>
            )}
            {r.snapshot.correction && (
              <p>{uiText("Đính chính: ")}{recordLabel(r.snapshot.correction)}</p>
            )}
            {r.snapshot.samples?.map((s) => (
              <section key={s.code}>
                <h4>
                  {uiText("Mẫu ")}{recordLabel(s.code)} {uiText(" · Ngày lấy mẫu ")}{s.sampled_on}
                </h4>
                <PagedTable
                  headers={[
                    uiText("Chỉ tiêu"),
                    uiText("Thực tế"),
                    uiText("Phương pháp"),
                    uiText("Ngưỡng / nguồn"),
                    uiText("Đánh giá"),
                    uiText("Nhận xét"),
                  ]}
                  empty={uiText("Chưa có số liệu mẫu.")}
                  rows={s.results.map((v) => (
                    <tr key={v.item_id}>
                      <td>
                        {recordLabel(r.snapshot.checklist?.items.find((i) => i.id === v.item_id)?.text || v.item_id)}
                      </td>
                      <td>
                        {recordLabel(v.actual_value || "")} {v.unit}
                      </td>
                      <td>{recordLabel(v.method || "")}</td>
                      <td>
                        {v.threshold || uiText("Theo hồ sơ")}
                        <small>{recordLabel(v.reference || "")}</small>
                      </td>
                      <td>{uiText(qaLabels[v.assessment] || v.assessment)}</td>
                      <td>{recordLabel(v.comment || "")}</td>
                    </tr>
                  ))}
                />
              </section>
            ))}
            {r.snapshot.comment && <p>{uiText("Nhận xét: ")}{recordLabel(r.snapshot.comment)}</p>}
            {r.snapshot.affectedLotIds && (
              <p>{uiText("Các lô liên quan: ")}{r.snapshot.affectedLotIds.join(", ")}</p>
            )}
            <div className="farmer-actions">
              <Link
                className="farm-button secondary"
                href={qLink("kiem-duyet", r.lotId, 5,undefined,undefined,r.stage)}
              >
                {uiText("Mở hồ sơ và kết quả ")}</Link>
              <button
                className="farm-button secondary"
                onClick={() => downloadReport(r, uiText.locale)}
              >
                {uiText("Tải báo cáo nội bộ ")}</button>
              {!isAdmin && canInspect &&
                ["APPROVED", "REJECTED", "AMENDMENT"].includes(r.decision) && (
                  <Link
                    className="farm-button secondary"
                    href={qLink(page, r.lotId, 5, "amend", r.id)}
                  >
                    {uiText("Tạo bản đính chính ")}</Link>
                )}
              {isAdmin && r.decision.startsWith("PROPOSE_") && (
                <Link
                  className="farm-button"
                  href={qLink(
                    "cach-ly-thu-hoi",
                    r.lotId,
                    undefined,
                    "contain",
                    r.id,
                  )}
                >
                  {uiText("Xử lý đề xuất ")}</Link>
              )}
            </div>
          </details>
        </article>
      ))}
    </div>
  ) : (
    <Empty>{uiText("Chưa có báo cáo được ban hành trong phạm vi này.")}</Empty>
  );
}
function QaAlertReview({
  alert,
  onReload,
}: {
  alert: QaAlert;
  onReload: (s?: string) => Promise<void>;
}) {
  const uiText = useT();
  const {data:dashboard}=useDashboard();
  const canReview=hasWorkspaceRole(dashboard.user,"QA")||dashboard.user.role==="ADMIN";
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function review(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    const f = new FormData(e.currentTarget);
    try {
      await api(`/api/alerts/${alert.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: f.get("status"), note: f.get("note") }),
      });
      await onReload("Đã ghi nhận đánh giá cảnh báo kèm căn cứ.");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <article className="qa-report">
      <h4>
        {alert.type} {uiText(" · Quy tắc ")}{alert.method}
      </h4>
      <p>{uiText(alert.reason)}</p>
      <p>{uiText("Đề nghị kiểm tra: ")}{uiText(alert.action)}</p>
      <div className="farmer-actions">
        <Link
          href={qLink(
            "kiem-duyet",
            alert.lotId,
            alert.type.includes("WITHDRAWAL") || alert.type.includes("LOG")
              ? 2
              : 4,
          )}
        >
          {uiText("Căn cứ dữ liệu ")}</Link>
      </div>
      <dl className="qa-fact">
        {Object.entries(alert.evidence).map(([k, v]) => (
          <div key={k}>
            <dt>
              {(
                {
                  lotId: uiText("Mã lô"),
                  activityId: uiText("Mã nhật ký hoạt động"),
                  recordIds: uiText("Mã chứng từ"),
                  transformationId: uiText("Mã mẻ xử lý"),
                  declaredDays: uiText("Số ngày cách ly khai báo"),
                  source: uiText("Nguồn nhãn / tài liệu khai báo"),
                  earliestDeclaredDate: uiText("Mốc sớm nhất theo khai báo"),
                } as Record<string, string>
              )[k] || k}
            </dt>
            <dd>{Array.isArray(v) ? v.join(", ") : String(v)}</dd>
          </div>
        ))}
      </dl>
      <p>
        {uiText("Trạng thái: ")}{uiText(qaLabels[alert.status] || alert.status)}
        {alert.reviewNote && ` · ${alert.reviewNote}`}
        {alert.reviewedAt && ` · ${formatDateTime(alert.reviewedAt, uiText.locale)}`}
      </p>
      {canReview&&<form onSubmit={review}>
        <Field label={uiText(`Đánh giá cảnh báo ${alert.id}`)}>
          <select
            name="status"
            defaultValue={
              ["CONFIRMED", "DISMISSED", "VERIFY_REQUESTED"].includes(
                alert.status,
              )
                ? alert.status
                : "VERIFY_REQUESTED"
            }
          >
            <option value="CONFIRMED">{uiText("Xác nhận có căn cứ")}</option>
            <option value="DISMISSED">{uiText("Bác bỏ có lý do")}</option>
            <option value="VERIFY_REQUESTED">{uiText("Yêu cầu xác minh thêm")}</option>
          </select>
        </Field>
        <Field label={uiText(`Lý do đánh giá ${alert.id}`)}>
          <textarea
            name="note"
            required
            minLength={5}
            maxLength={2000}
            rows={2}
          />
        </Field>
        <button className="farm-button secondary" disabled={busy}>
          {busy ? uiText("Đang lưu…") : uiText("Lưu đánh giá cảnh báo")}
        </button>
      </form>}
      {error && <p role="alert">{uiText(error)}</p>}
    </article>
  );
}
export function QaRiskPanel({
  lotId,
  alerts,
  onReload,
}: {
  lotId: string;
  alerts: QaAlert[];
  onReload: (s?: string) => Promise<void>;
}) {
  const uiText = useT();
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [summary, setSummary] = useState<{
      answer?: string | null;
      reason?: string;
      source?: string;
      references?: { id: string }[];
    } | null>(null);
  async function run(kind: "risk-analysis" | "summary") {
    setBusy(true);
    setError("");
    try {
      const r = await api<{ analysis?: NonNullable<typeof summary> }>(
        `/api/qa/lots/${lotId}/${kind}`,
        { method: "POST", body: "{}" },
      );
      if (kind === "summary") setSummary(r.analysis ?? null);
      else
        await onReload(
          "Đã đối chiếu dữ liệu.",
        );
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section>
      
      <div className="farmer-actions">
        <button
          className="farm-button"
          disabled={busy}
          onClick={() => void run("risk-analysis")}
        >
          {uiText("Đối chiếu quy tắc ")}</button>
        <button
          className="farm-button secondary"
          disabled={busy}
          onClick={() => void run("summary")}
        >
          {uiText("AI tóm tắt hồ sơ ")}</button>
      </div>
      {error && (
        <p role="alert" className="farm-message error">
          {uiText(error)}
        </p>
      )}
      {summary && (
        <section className="farm-message">
          <strong>
            {summary.answer ? uiText("Phân tích hỗ trợ AI") : uiText("AI chưa khả dụng")}
          </strong>
          <p>{uiText(summary.answer || summary.reason)}</p>
          <small>{uiText("Nguồn: ")}{summary.source}</small>
          {summary.references?.map((r) => (
            <Link key={r.id} href={qLink("kiem-duyet", lotId, 2)}>
              {uiText("Căn cứ: ")}{r.id}{" "}
            </Link>
          ))}
        </section>
      )}
      {alerts.length ? (
        alerts.map((a) => (
          <QaAlertReview key={a.id} alert={a} onReload={onReload} />
        ))
      ) : (
        <Empty>
          {uiText("Chưa có cảnh báo được ghi nhận. Chọn Đối chiếu quy tắc để phân tích. ")}</Empty>
      )}
    </section>
  );
}

export function QaDossierView({
  detail,
  request,
  data,
  tab,
  page,
  onReload,
}: {
  detail: QaDossier;
  request?: QaRequest;
  data: QaData;
  tab: number;
  page: string;
  onReload: (s?: string) => Promise<void>;
}) {
  const uiText = useT();
  const { data: dashboard } = useDashboard();
  const lot = detail.lot;
  const canInspect=hasWorkspaceRole(dashboard.user,"QA");
  const qLink=(p="kiem-duyet",id?:string,tab?:number,action?:string,report?:string)=>baseQLink(p,id,tab,action,report,lot.inventoryType==="RAW"?"INPUT":"FINISHED");
  const checklist = data.checklists.find((c) => c.id === request?.checklistId);
  const [verification, setVerification] = useState<{
      events: {
        eventId: string;
        status: string;
        txHash?: string;
        reason?: string;
      }[];
      meaning: string;
    } | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function verify() {
    setBusy(true);
    try {
      setVerification(await api(`/api/lots/${lot.id}/verify-integrity`));
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="farm-panel" aria-label={uiText(`Hồ sơ QA ${lot.code}`)}>
      <div className="farm-row">
        <div>
          <h2>
            {lot.code} · {lot.crop}
          </h2>
          <p>
            {uiText(inspectionLabels[lot.status] || lot.status)} {uiText(" · Phiên bản lô")}{" "}
            {lot.version}
          </p>
        </div>
        <Link className="farm-button secondary" href={qLink(page)}>
          {uiText("Đóng hồ sơ ")}</Link>
      </div>
      <details className="workflow-advanced"><summary>{uiText(verificationLabel(lot.blockchain.status))}</summary><Link href={qLink(page, lot.id, 7)}>{uiText("Xem chi tiết Blockchain")}</Link><p>{uiText(lot.blockchain.status)}</p></details>
      <nav className="qa-tabs" aria-label={uiText("Các phần hồ sơ kiểm định")}>
        {[0, 1, 5, 6].map((index) => (
          <Link
            key={index}
            href={qLink(page, lot.id, index)}
            aria-current={(index === 1 ? [1, 2, 3, 4].includes(tab) : tab === index) ? "page" : undefined}
          >
            {uiText(index === 1 ? "Nguồn gốc & hành trình" : qaTabs[index])}
          </Link>
        ))}
      </nav>
      {tab === 0 && (
        <>
          <dl data-tour="qa-overview" className="farm-metrics">
            <div>
              <dt>{uiText("Khối lượng thành phẩm")}</dt>
              <dd>{number(lot.quantityKg, uiText.locale)} kg</dd>
            </div>
            <div>
              <dt>{uiText("Quy cách")}</dt>
              <dd>{lot.packaging?.specification || uiText("Hồ sơ lịch sử")}</dd>
            </div>
            <div>
              <dt>{uiText("Người kiểm định")}</dt>
              <dd>{request?.inspector || uiText("Chưa tiếp nhận / đã kết thúc")}</dd>
            </div>
            <div>
              <dt>{uiText("Ưu tiên")}</dt>
              <dd>{uiText(qaLabels[request?.priority || "NORMAL"])}</dd>
            </div>
          </dl>
          <p>
            {uiText("Ngày đóng gói:")}{" "}
            {lot.packaging
              ? formatDateTime(lot.packaging.packaged_at, uiText.locale)
              : uiText("Chưa khai báo")}{" "}
            {uiText("· Nguồn: ")}{lot.origins.length} {uiText(" lô thu hoạch. ")}</p>
           {canInspect && request?.status === "QUEUED" && (
            <Link
              className="farm-button"
              href={qLink(page, lot.id, 5, "accept")}
            >
              {uiText("Tiếp nhận & phân công ")}</Link>
          )}
          {canInspect && request?.status === "DRAFT" && (
            <Link className="farm-button" href={qLink(page, lot.id, 5)}>
              {uiText("Tiếp tục nhập kết quả ")}</Link>
          )}
          <h3>{uiText("Các phiên bản hồ sơ")}</h3>
          <PagedTable
            headers={[uiText("Phiên bản"), uiText("Thời điểm"), uiText("Căn cứ")]}
            empty={uiText("Chưa có phiên bản.")}
            rows={detail.versions.map((v) => (
              <tr key={v.id}>
                <td>v{v.version}</td>
                <td>{formatDateTime(v.date, uiText.locale)}</td>
                <td>{v.reason}</td>
              </tr>
            ))}
          />
        </>
      )}
      {[1, 2, 3, 4].includes(tab) && <details data-tour="qa-origins"><summary>{uiText("Truy vết các lô liên quan")}</summary><QaGenealogy lotId={lot.id}/></details>}
      {[1, 2, 3, 4].includes(tab) && (
        <>
          <PagedTable
            headers={[
              uiText("Lô thu hoạch"),
              uiText("Nông hộ"),
              uiText("Vùng trồng"),
              uiText("Mùa vụ"),
              uiText("Truy vết"),
            ]}
            empty={uiText("Chưa có nguồn liên kết.")}
            rows={lot.origins.map((o) => (
              <tr key={o.lotId}>
                <td>{o.lotCode}</td>
                <td>{o.farmer}</td>
                <td>{o.area}</td>
                <td>{o.season}</td>
                <td>
                  <Link href={qLink("truy-vet-nguon-goc", lot.id)}>
                    {uiText("Xem đồ thị nguồn ")}</Link>
                </td>
              </tr>
            ))}
          />
          {detail.areas.map((a) => (
            <div key={a.id}>
              <h3>
                {a.name} · {number(a.hectares, uiText.locale)} {uiText(" ha · Tỉnh")}{" "}
                {a.provinceCode || uiText("chưa khai báo")}
              </h3>
              <QaPolygon geometry={a.geometry} name={a.name} />
            </div>
          ))}
        </>
      )}
      {[1, 2, 3, 4].includes(tab) && (
        <>
          <h3 data-tour="qa-cultivation">{uiText("Nhật ký từ Farmer, không nhập lại")}</h3>
          <PagedTable
            headers={[uiText("Ngày giờ"), uiText("Hoạt động"), uiText("Mùa vụ"), uiText("Nội dung / dữ liệu")]}
            empty={uiText("Nguồn chưa có nhật ký liên kết; QA có thể yêu cầu bổ sung.")}
            rows={detail.activities.map((a) => (
              <tr key={a.id} id={a.id}>
                <td>{formatDateTime(a.date, uiText.locale)}</td>
                <td>{a.type}</td>
                <td>
                  {lot.origins.find((o) => o.seasonId === a.seasonId)?.season ||
                    a.seasonId}
                </td>
                <td>
                  {a.detail}
                  {a.data && (
                    <dl>
                      {Object.entries(a.data).map(([k, v]) => (
                        <div key={k}>
                          <dt>{uiText(k)}</dt>
                          <dd>{String(v)}</dd>
                        </div>
                      ))}
                    </dl>
                  )}
                </td>
              </tr>
            ))}
          />
        </>
      )}
      {[1, 2, 3, 4].includes(tab) && (
        <>
          <h3 data-tour="qa-harvests">{uiText("Lịch sử các lô thu hoạch gốc")}</h3>
          <PagedTable
            headers={[
              uiText("Lô"),
              uiText("Ngày thu hoạch"),
              uiText("Khối lượng"),
              uiText("Mùa vụ"),
              uiText("Trạng thái"),
            ]}
            empty={uiText("Chưa có lô thu hoạch liên kết.")}
            rows={detail.harvests.map((h) => (
              <tr key={h.id}>
                <td>{h.code}</td>
                <td>{h.harvestDate}</td>
                <td>{number(h.kg, uiText.locale)} kg</td>
                <td>
                  {lot.origins.find((o) => o.seasonId === h.seasonId)?.season ||
                    h.seasonId}
                </td>
                <td>{uiText(inspectionLabels[h.status] || h.status)}</td>
              </tr>
            ))}
          />
        </>
      )}
      {[1, 2, 3, 4].includes(tab) && (
        <>
          <h3 data-tour="qa-processing">{uiText("Tiếp nhận từ Farmer")}</h3>
          <PagedTable
            headers={[
              uiText("Lô"),
              uiText("Dự kiến"),
              uiText("Thực nhận"),
              uiText("Hao hụt / chênh lệch"),
              uiText("Trả lại"),
              uiText("Thời điểm / lý do"),
            ]}
            empty={uiText("Chưa có phiếu tiếp nhận.")}
            rows={detail.receipts.map((r) => (
              <tr key={r.id}>
                <td>{r.code}</td>
                <td>{number(r.expectedKg, uiText.locale)} kg</td>
                <td>{number(r.receivedKg, uiText.locale)} kg</td>
                <td>{number(r.lossKg, uiText.locale)} kg</td>
                <td>{number(r.returnedKg, uiText.locale)} kg</td>
                <td>
                  {formatDateTime(r.date, uiText.locale)}
                  <small>{r.note}</small>
                </td>
              </tr>
            ))}
          />
          <h3>{uiText("Phân loại và đóng gói")}</h3>
          {lot.packaging && (
            <p>
              {lot.packaging.specification} · {lot.packaging.unit_count} {uiText(" ×")}{" "}
              {lot.packaging.unit_net_kg} {uiText(" kg · Phụ trách ")}{lot.packaging.handler}{" "}
              · {formatDateTime(lot.packaging.packaged_at, uiText.locale)}
              <br />
              {uiText("Hạn dùng: ")}{lot.packaging.expiry_date || uiText("Chưa khai báo")} {uiText(" · Căn cứ:")}{" "}
              {lot.packaging.expiry_basis || uiText("Không có hạn dùng được khai báo")}
            </p>
          )}
          {detail.transformations.map((t) => (
            <details className="qa-report" key={t.id}>
              <summary>
                {t.type} · {formatDateTime(t.date, uiText.locale)}
              </summary>
              <p>{t.note}</p>
              <p>
                {uiText("Đầu vào")}{" "}
                {number(
                  t.lines
                    .filter((l) => l.role === "INPUT")
                    .reduce((n, l) => n + l.kg, 0), uiText.locale
                )}{" "}
                {uiText("kg = Đầu ra")}{" "}
                {number(
                  t.lines
                    .filter((l) => l.role === "OUTPUT")
                    .reduce((n, l) => n + l.kg, 0), uiText.locale
                )}{" "}
                {uiText("+ Hao hụt ")}{number(t.lossKg, uiText.locale)} {uiText(" + Phụ phẩm ")}{number(t.byproductKg, uiText.locale)}{" "}
                kg.
              </p>
              <PagedTable
                headers={[uiText("Lô"), uiText("Vai trò"), uiText("Khối lượng")]}
                empty={uiText("Không có dòng xử lý.")}
                rows={t.lines.map((l) => (
                  <tr key={`${l.role}-${l.lotId}`}>
                    <td>{l.code}</td>
                    <td>{l.role}</td>
                    <td>{number(l.kg, uiText.locale)} kg</td>
                  </tr>
                ))}
              />
            </details>
          ))}
          <LotEvidence lotId={lot.id} readOnly />
        </>
      )}
      {tab === 5 && (
        <div data-tour="qa-results">
          {lot.kind==="FINISHED"&&lot.commercialEligible&&<Link className="farm-button" href={packerLink("kho-thanh-pham",lot.id)}>{uiText("Xem / tải QR")}</Link>}
          {canInspect && request?.status === "QUEUED" && (
            <Link
              className="farm-button"
              href={qLink(page, lot.id, 5, "accept")}
            >
              {uiText("Tiếp nhận yêu cầu để lập kiểm định ")}</Link>
          )}
          {canInspect && request?.status === "DRAFT" &&
          request.assignedTo === dashboard.user.id &&
          checklist ? (
            <QaInspectionEditor
              key={request.id}
              request={request}
              checklist={checklist}
              onReload={onReload}
            />
          ) : (
            request?.status === "DRAFT" && (
              <p>
                {uiText("Người được phân công: ")}{request.inspector}{uiText(". Bạn đang xem hồ sơ, không sửa bản nháp của người khác. ")}</p>
            )
          )}
          {canInspect && !request &&
            ((lot.inventoryType==="RAW"&&lot.status==="RECEIVED"&&Boolean(lot.inputQuality.inspectionId)) || ["REJECTED", "APPROVED"].includes(lot.status) ||
              (lot.status === "QUARANTINED" &&
                detail.cases[0]?.retestHoldId &&
                detail.cases[0].status === "ISSUED")) && (
              <Link
                className="farm-button secondary"
                href={qLink(page, lot.id, 5, "retest")}
              >
                {uiText("Yêu cầu tái kiểm định ")}</Link>
            )}
          {lot.status === "QA_SUPPLEMENT" && (
            <section>
              <h3>{uiText("Chờ bổ sung hồ sơ")}</h3>
              {detail.supplements.map((s) => (
                <p key={s.request_id}>
                  {s.request_content} · {s.status}
                </p>
              ))}
              <p>
                {uiText("Packer phản hồi yêu cầu rồi gửi phiên bản hồ sơ mới để tái kiểm định. ")}</p>
            </section>
          )}
          <h3>{uiText("Kết quả đã ban hành và bản đính chính")}</h3>
          <QaReportList reports={detail.reports} lots={data.lots} page={page} />
          {detail.legacyReviews
            .filter((r) => !detail.reports.some((p) => p.reviewId === r.id))
            .map((r) => (
              <article className="qa-report" key={r.id}>
                <h4>{uiText("Kết quả lịch sử · ")}{uiText(qaLabels[r.decision])}</h4>
                <p>
                  {r.reason} · {formatDateTime(r.date, uiText.locale)}
                </p>
                <p>
                  {uiText("Hồ sơ cũ không có dữ liệu mẫu/xét nghiệm chi tiết được khai báo. ")}</p>
              </article>
            ))}
        </div>
      )}
      {tab === 6 && (
        <div data-tour="qa-risk"><QaRiskPanel
          lotId={lot.id}
          alerts={data.alerts.filter((a) => a.lotId === lot.id)}
          onReload={onReload}
        /></div>
      )}
      {tab === 7 && (
        <>
          <h3 data-tour="qa-blockchain">{uiText("Xác minh tính toàn vẹn Blockchain")}</h3>
          <p>{uiText("Xác minh dữ liệu không thay thế kiểm định chất lượng.")}</p>
          <button
            className="farm-button"
            disabled={busy}
            onClick={() => void verify()}
          >
            {busy ? uiText("Đang kiểm chứng…") : uiText("Kiểm chứng sự kiện của lô này")}
          </button>
          {error && <p role="alert">{uiText(error)}</p>}
          {verification && (
            <>
              <p>{verification.meaning}</p>
              <PagedTable
                headers={[uiText("Sự kiện"), uiText("Kết quả xác minh"), "Transaction"]}
                empty={uiText("Lô chưa có sự kiện để kiểm chứng.")}
                rows={verification.events.map((e) => (
                  <tr key={e.eventId}>
                    <td>{e.eventId}</td>
                    <td>
                      {e.status}
                      <small>{e.reason}</small>
                    </td>
                    <td>{e.txHash || uiText("Chưa có transaction xác nhận")}</td>
                  </tr>
                ))}
              />
            </>
          )}
          <h3>{uiText("Trạng thái outbox toàn chuỗi nguồn")}</h3>
          <PagedTable
            headers={[
              uiText("Loại sự kiện"),
              uiText("Trạng thái thực"),
              "Transaction hash",
              uiText("Lỗi / chờ"),
            ]}
            empty={uiText("Chưa có outbox liên quan.")}
            rows={detail.blockchain.map((e) => (
              <tr key={e.id}>
                <td>{e.eventType}</td>
                <td>{e.status}</td>
                <td className="farm-code">{e.txHash || uiText("Chưa neo")}</td>
                <td>{uiText(e.error)}</td>
              </tr>
            ))}
          />
        </>
      )}
    </section>
  );
}
