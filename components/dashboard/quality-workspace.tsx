"use client";
import { auditAction, auditReason } from "@/lib/audit-labels";
import { useT } from "@/components/language-provider";
import Link from "next/link";
import {ConsumerFeedbackInbox} from "./consumer-feedback-inbox";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams, usePathname, useRouter } from "next/navigation";
import { api, API_URL, formatDateTime, hasWorkspaceRole } from "@/lib/api";
import { number } from "@/lib/farmer";
import { errorText, inspectionLabels } from "@/lib/packer";
import {
  qLink as qualityLink,
  qualityPages,
  qaLabels,
  type QaData,
  type QaDossier,
  type QaRequest,
  type ExternalCertificate,
} from "@/lib/quality";
import type { DashboardPage } from "@/lib/rbac";
import { useDashboard } from "./dashboard-context";
import { Field, Empty, PagedTable } from "./farmer-ui";
import { QaDossierView, QaReportList } from "./quality-dossier";
import { QaGenealogy } from "./quality-genealogy";
import { QaManagementForm } from "./quality-forms";

export function QualityWorkspace({ page }: { page: DashboardPage }) {
  const uiText = useT();
  const { data: dashboard, onRefresh } = useDashboard();
  const params = useSearchParams(),
    router = useRouter(),
    pathname = usePathname();
  const [data, setData] = useState<QaData | null>(null),
    [detail, setDetail] = useState<QaDossier | null>(null);
  const [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [loading, setLoading] = useState(false);
  const [query, setQuery] = useState(""),
    [status, setStatus] = useState(""),
    [priority, setPriority] = useState("");
  const [certs, setCerts] = useState<ExternalCertificate[]>([]);
  const [revision, setRevision] = useState(0);
  const generation = useRef(0);
  const lotId = params.get("lot") || "",
    action = params.get("action") || "";
  const account = dashboard.user.id;
  const stage=params.get("stage")==="finished"?"FINISHED":"INPUT";
  const canInspect=hasWorkspaceRole(dashboard.user,"QA");
  const qLink=(p="kiem-duyet",lot?:string,tab?:number,action?:string,report?:string)=>qualityLink(p,lot,tab,action,report,stage);
  const view = params.get("view") || "results";
  const load = useCallback(async (signal?: AbortSignal) => {
    const g = ++generation.current;
    setLoading(true);
    try {
      const r = await api<QaData>("/api/qa/workspace", { signal });
      if (g === generation.current && !signal?.aborted) {
        setData(r);
        setError("");
      }
    } catch (e) {
      if (!signal?.aborted && g === generation.current) setError(errorText(e));
    } finally {
      if (g === generation.current) setLoading(false);
    }
  }, []);
  useEffect(() => {
    const c = new AbortController();
    setData(null);
    setDetail(null);
    void load(c.signal);
    const refresh = () => {
      if (document.visibilityState === "visible") void load(c.signal);
    };
    const id = setInterval(refresh, 20000);
    window.addEventListener("focus", refresh);
    return () => {
      c.abort();
      generation.current++;
      clearInterval(id);
      window.removeEventListener("focus", refresh);
    };
  }, [load, account]);
  useEffect(() => {
    setQuery("");
    setStatus("");
    setPriority("");
    setNotice("");
  }, [page,stage]);
  const lot = data?.lots.find((l) => l.id === lotId);
  const request = data?.requests.find((r) => r.lot.id === lotId);
  useEffect(() => {
    const c = new AbortController();
    setDetail(current=>current?.lot.id===lotId?current:null);
    if (lotId && lot)
      api<QaDossier>(`/api/qa/lots/${lotId}/dossier`, { signal: c.signal })
        .then(value=>{if(!c.signal.aborted)setDetail(value);})
        .catch((e) => {
          if (!c.signal.aborted) setError(errorText(e));
        });
    return () => c.abort();
  }, [lotId, lot?.version, revision, account]);
  useEffect(() => {
    if (page !== "ho-so-qa" || view !== "certificates") return;
    const c = new AbortController();
    api<{ items: ExternalCertificate[] }>("/api/qa/certificates", {
      signal: c.signal,
    })
      .then((r) => setCerts(r.items))
      .catch((e) => {
        if (!c.signal.aborted) setError(errorText(e));
      });
    return () => c.abort();
  }, [page, view, revision, account]);
  async function reload(message?: string) {
    if (message) setNotice(message);
    await load();
    setRevision((n) => n + 1);
    onRefresh();
  }
  function close() {
    const p = new URLSearchParams(params.toString());
    if (p.get("return_action") === "accept") p.set("action", "accept");
    else p.delete("action");
    p.delete("return_action");
    p.delete("report");
    router.replace(`${pathname}?${p}`, { scroll: false });
  }
  async function saved(message: string) {
    await reload(message);
    close();
  }
  async function startInput(lot:QaData["lots"][number]){
    try{
      await api(`/api/qa/lots/${lot.id}/input-inspection`,{method:"POST",headers:{"Idempotency-Key":crypto.randomUUID()},body:JSON.stringify({expected_version:lot.version,reason:"Mở hồ sơ kiểm định đầu vào sau tiếp nhận"})});
      await reload();router.push(qLink("kiem-duyet",lot.id,0));
    }catch(e){setError(errorText(e));}
  }
  const normalized = query.trim().toLocaleLowerCase("vi");
  const matches = (s: string) => s.toLocaleLowerCase("vi").includes(normalized);
  const requests =
    data?.requests
      .filter(r=>r.stage===stage)
      .filter(
        (r) =>
          (!status || r.lot.status === status || r.status === status) &&
          (!priority || r.priority === priority) &&
          matches([r.lot.code, r.lot.crop, r.sender, r.inspector].join(" ")),
      )
      .sort((a, b) => {
        const rank = ["URGENT", "HIGH", "NORMAL", "LOW"];
        return (
          rank.indexOf(a.priority) - rank.indexOf(b.priority) ||
          a.submittedAt.localeCompare(b.submittedAt)
        );
      }) ?? [];
  const reports =
    data?.reports.filter((r) =>
      matches(
        [
          r.id,
          r.reason,
          r.issuedBy,
          data.lots.find((l) => l.id === r.lotId)?.code,
        ].join(" "),
      ),
    ) ?? [];
  const tab = Math.min(7, Math.max(0, Number(params.get("tab") || 0) || 0));
  const actionRequest =
    request ??
    detail?.cases.find((c) => c.status === "DRAFT") ??
    detail?.cases[0];
  return (
    <div data-tour="workspace" className="farmer-workspace qa-workspace">
      <header className="farmer-heading" data-overview={page === "tong-quan" || undefined}>
        <div>
          <nav aria-label={uiText("Đường dẫn")}>
            <Link href={qLink("tong-quan")}>{uiText("Cơ sở thu mua & đóng gói")}</Link> / {uiText(qualityPages[page])}
            {lot && ` / ${lot.code}`}
          </nav>
          <h1>{uiText(page==="kiem-duyet"?(stage==="INPUT"?"Kiểm định đầu vào":"Kiểm định thành phẩm"):qualityPages[page])}</h1>
        </div>
        <div className="farmer-actions">
          <button
            className="farm-button secondary"
            disabled={loading}
            onClick={() => void reload()}
          >
            {loading ? uiText("Đang tải…") : uiText("Làm mới")}
          </button>
          {page === "tong-quan" && <Link className="farm-button" href={qLink("kiem-duyet")}>
            {uiText("Mở yêu cầu kiểm định")}</Link>}
        </div>
      </header>
      {error && (
        <p role="alert" className="farm-message error">
          {uiText(error)}
        </p>
      )}
      {notice && (
        <p role="status" className="farm-message">
          {uiText(notice)}
        </p>
      )}
      {!data ? (
        <p role="status" className="farm-panel">
          {uiText(error
            ? "Chọn Làm mới để thử lại."
            : "Đang tải hồ sơ kiểm định…")}
        </p>
      ) : (
        <>
          {page === "tong-quan" && (
            <>
              <dl className="farm-metrics">
                {[
                  [
                    uiText("Chờ tiếp nhận"),
                    data.requests.filter((r) => r.status === "QUEUED").length,
                  ],
                  [
                    uiText("Đang kiểm định"),
                    data.requests.filter((r) => r.status === "DRAFT").length,
                  ],
                  [
                    uiText("Chờ Packer bổ sung"),
                    data.requests.filter(
                      (r) => r.lot.status === "QA_SUPPLEMENT",
                    ).length,
                  ],
                  [
                    uiText("Cách ly / thu hồi"),
                    data.lots.filter((l) =>
                      ["QUARANTINED", "RECALLED"].includes(l.status),
                    ).length,
                  ],
                ].map(([k, v]) => (
                  <div key={k}>
                    <dt>{uiText(k)}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>

            </>
          )}
          {["tong-quan", "kiem-duyet"].includes(page) && !lotId && (
            <section className="farm-panel">
              <h2>
                {page === "kiem-duyet"
                  ? uiText("Hồ sơ đang xử lý")
                  : uiText("Yêu cầu từ Packer")}
              </h2>
              <div className="farmer-filters">
                <Field label={uiText("Tìm mã lô / sản phẩm / đơn vị")}>
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                </Field>
                <Field label={uiText("Trạng thái xử lý")}>
                  <select
                    value={status}
                    onChange={(e) => setStatus(e.target.value)}
                  >
                    <option value="">{uiText("Tất cả")}</option>
                    <option value="QUEUED">{uiText("Chờ tiếp nhận")}</option>
                    <option value="DRAFT">{uiText("Đang kiểm định")}</option>
                    <option value="QA_SUPPLEMENT">{uiText("Chờ bổ sung")}</option>
                    <option value="QA_RETEST_PENDING">{uiText("Chờ tái kiểm định")}</option>
                  </select>
                </Field>
                <Field label={uiText("Mức độ ưu tiên")}>
                  <select
                    value={priority}
                    onChange={(e) => setPriority(e.target.value)}
                  >
                    <option value="">{uiText("Tất cả")}</option>
                    {["LOW", "NORMAL", "HIGH", "URGENT"].map((p) => (
                      <option key={p} value={p}>
                        {uiText(qaLabels[p])}
                      </option>
                    ))}
                  </select>
                </Field>
              </div>
              <PagedTable
                headers={[
                  uiText("Lô / sản phẩm"),
                  uiText("Khối lượng / đóng gói"),
                  uiText("Đơn vị gửi / thời điểm"),
                  uiText("Ưu tiên / người phụ trách"),
                  uiText("Trạng thái"),
                  uiText("Thao tác"),
                ]}
                empty={uiText(stage==="INPUT"?"Chưa có nguyên liệu chờ kiểm định đầu vào.":"Chưa có thành phẩm chờ kiểm định.")}
                rows={(page === "tong-quan" ? requests.slice(0, 5) : requests).map((r) => (
                  <tr key={r.id}>
                    <td>
                      <strong>{r.lot.code}</strong>
                      <small>{r.lot.crop}</small>
                    </td>
                    <td>
                      {number(r.lot.quantityKg, uiText.locale)} kg
                      <small>
                        {r.lot.packaging
                          ? uiText(`${r.lot.packaging.unit_count} đơn vị · ${formatDateTime(r.lot.packaging.packaged_at, uiText.locale)}`)
                          : uiText("Hồ sơ quy trình cũ")}
                      </small>
                    </td>
                    <td>
                      {r.sender}
                      <small>{formatDateTime(r.submittedAt, uiText.locale)}</small>
                    </td>
                    <td>
                      <span className="farm-badge">{uiText(qaLabels[r.priority])}</span>
                      <small>{r.inspector || uiText("Chưa phân công")}</small>
                    </td>
                    <td>
                      {uiText(inspectionLabels[r.lot.status])}
                      <small>{uiText(qaLabels[r.status])}</small>
                    </td>
                    <td>
                      <div className="farmer-actions">
                        <Link
                          className="farm-button secondary"
                          href={qLink("kiem-duyet", r.lot.id, 0)}
                        >
                          {uiText("Mở hồ sơ ")}</Link>
                        {canInspect && !data.isAdmin && r.status === "QUEUED" && (
                          <Link
                            className="farm-button"
                            href={qLink("kiem-duyet", r.lot.id, 5, "accept")}
                          >
                            {uiText("Tiếp nhận ")}</Link>
                        )}
                        {canInspect && r.status === "DRAFT" && r.assignedTo === account && (
                          <>
                            <Link
                              className="farm-button"
                              href={qLink("kiem-duyet", r.lot.id, 5)}
                            >
                              {uiText("Nhập kết quả ")}</Link>
                            <Link
                              className="farm-button secondary"
                              href={qLink("kiem-duyet", r.lot.id, 5, "accept")}
                            >
                              {uiText("Phân công lại ")}</Link>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              />
            </section>
          )}
          {page === "ho-so-qa" && !lotId && <nav className="workflow-tabs" aria-label={uiText("Hồ sơ chất lượng")}>{[["results", "Kết quả kiểm định"], ["history", "Lịch sử hoạt động"], ["certificates", "Chứng nhận"], ["issues", "Lô có vấn đề"]].map(([key, label]) => <Link data-tour={`qa-view-${key}`} key={key} href={`/dashboard/kiem-duyet?stage=records&view=${key}`} aria-current={view === key ? "page" : undefined}>{uiText(label)}</Link>)}</nav>}
          {page === "ho-so-qa" && (view === "results" || view === "history") && !lotId && (
            <section className="farm-panel">
              <h2>{uiText("Hồ sơ đã xử lý")}</h2>
              <PagedTable
                headers={[uiText("Lô / sản phẩm"), uiText("Trạng thái"), uiText("Thao tác")]}
                empty={uiText("Chưa có hồ sơ đã xử lý.")}
                rows={data.lots
                  .filter((l) => data.reports.some(r=>r.lotId===l.id))
                  .map((l) => (
                    <tr key={l.id}>
                      <td>
                        {l.code}
                        <small>{l.crop}</small>
                      </td>
                      <td>{uiText(inspectionLabels[l.status] || l.status)}</td>
                      <td>
                        <Link
                          className="farm-button secondary"
                          href={qualityLink("kiem-duyet", l.id, 5,undefined,undefined,l.inventoryType==="RAW"?"INPUT":"FINISHED")}
                        >
                          {uiText("Mở kết quả / tái kiểm định ")}</Link>
                      </td>
                    </tr>
                  ))}
              />
              <QaReportList reports={reports} lots={data.lots} page="ho-so-qa"/>

            </section>
          )}
          {page==="kiem-duyet"&&stage==="INPUT"&&!lotId&&data.lots.some(l=>l.inventoryType==="RAW"&&l.custodianOrgId===dashboard.user.organizationId&&["RECEIVED","CONSUMED","QUARANTINED","RECALLED"].includes(l.status)&&!data.requests.some(r=>r.lot.id===l.id))&&<section className="farm-panel">
            <h2>{uiText("Hồ sơ nguyên liệu")}</h2>
            <PagedTable headers={[uiText("Lô / sản phẩm"),uiText("Khối lượng"),uiText("Kết quả đầu vào"),uiText("Thao tác")]} empty={uiText("Chưa có hồ sơ.")} rows={data.lots.filter(l=>l.inventoryType==="RAW"&&l.custodianOrgId===dashboard.user.organizationId&&["RECEIVED","CONSUMED","QUARANTINED","RECALLED"].includes(l.status)&&!l.inputQuality.inherited&&!data.requests.some(r=>r.lot.id===l.id)&&matches(l.code+" "+l.crop)).map(l=><tr key={l.id}><td>{l.code}<small>{l.crop}</small></td><td>{number(l.availableKg,uiText.locale)} kg</td><td>{uiText(l.inputQuality.status==="APPROVED"?"Đạt":l.inputQuality.status==="REJECTED"?"Không đạt":"Chờ kiểm định")}</td><td>{l.inputQuality.inspectionId?<Link href={qLink("kiem-duyet",l.id,5)}>{uiText("Xem kết quả")}</Link>:<button className="farm-button secondary" onClick={()=>void startInput(l)}>{uiText("Mở kiểm định đầu vào")}</button>}</td></tr>)}/>
          </section>}
          {page==="kiem-duyet"&&stage==="INPUT"&&lot&&!request&&!lot.inputQuality.inspectionId&&!lot.inputQuality.inherited&&lot.status==="RECEIVED"&&<button className="farm-button" onClick={()=>void startInput(lot)}>{uiText("Mở kiểm định đầu vào")}</button>}
          {page === "kiem-duyet" && !lotId && <details className="farm-panel">              <summary>{uiText("Checklist theo nông sản và tiêu chuẩn")}</summary>

              {canInspect&&<Link
                className="farm-button secondary"
                href={qLink(page, lotId || undefined, tab, "standard")}
              >
                {uiText("Tạo phiên bản checklist ")}</Link>}
              <PagedTable
                headers={[
                  uiText("Nông sản"),
                  uiText("Tiêu chuẩn / nguồn"),
                  uiText("Phiên bản"),
                  uiText("Trạng thái"),
                ]}
                empty={uiText("Chưa có checklist. Tạo tiêu chuẩn có nguồn trước khi tiếp nhận.")}
                rows={data.checklists.map((c) => (
                  <tr key={c.id}>
                    <td>
                      {data.crops.find((p) => p.id === c.cropTypeId)?.name}
                    </td>
                    <td>
                      {c.standard}
                      <small>
                        {c.source ||
                          uiText("Checklist đánh giá hồ sơ hiện có; chưa khai báo ngưỡng xét nghiệm.")}
                      </small>
                      <details>
                        <summary>{c.items.length} {uiText(" chỉ tiêu")}</summary>
                        {c.items.map((i) => (
                          <p key={i.id}>
                            {i.text} ·{" "}
                            {i.definition.kind === "MEASUREMENT"
                              ? uiText("Đo/kiểm tra")
                              : uiText("Đánh giá hồ sơ")}
                            {i.definition.threshold &&
                              ` · ${i.definition.threshold} ${i.definition.unit || ""}`}
                          </p>
                        ))}
                      </details>
                    </td>
                    <td>v{c.version}</td>
                    <td>{c.status}</td>
                  </tr>
                ))}
              /></details>}
          {lot &&
            ["kiem-duyet", "ho-so-qa"].includes(page) &&
            (detail ? (
              <QaDossierView
                key={lot.id}
                detail={detail}
                request={request}
                data={data}
                tab={tab}
                page={page}
                onReload={reload}
              />
            ) : (
              <p role="status">{uiText("Đang tải hồ sơ nguồn và lịch sử…")}</p>
            ))}
          {page === "ho-so-qa" && view === "certificates" && !lotId && (
            <>
              <section className="farm-panel">
                <div className="farm-row">
                  <div>
                    <h2>{uiText("Chứng nhận từ tổ chức có thẩm quyền")}</h2>

                  </div>
                  {canInspect&&<Link
                    className="farm-button"
                    href={qLink(page, undefined, undefined, "certificate")}
                  >
                    {uiText("Ghi nhận chứng nhận có sẵn ")}</Link>}
                </div>
                <PagedTable
                  headers={[
                    uiText("Số / loại"),
                    uiText("Lô / phạm vi"),
                    uiText("Tổ chức cấp"),
                    uiText("Ngày cấp / hiệu lực"),
                    uiText("Tài liệu"),
                  ]}
                  empty={uiText("Chưa có chứng nhận bên ngoài được ghi nhận.")}
                  rows={certs.map((c) => (
                    <tr key={c.certificate_id}>
                      <td>
                        {c.certificate_no}
                        <small>{c.certificate_type} {uiText(" · Bên ngoài")}</small>
                      </td>
                      <td>
                        {data.lots.find((l) => l.id === c.lot_id)?.code ||
                          c.organization}
                        <small>{c.scope_text || uiText("Theo tài liệu gốc")}</small>
                      </td>
                      <td>{c.issuer_name}</td>
                      <td>
                        {c.issued_on || uiText("Chưa khai báo")}
                        <small>
                          {c.valid_from} → {c.valid_to}
                        </small>
                      </td>
                      <td>
                        <a
                          href={`${API_URL}/api/qa/certificates/${c.certificate_id}/file`}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {c.fileName}
                        </a>
                      </td>
                    </tr>
                  ))}
                />
              </section>
            </>
          )}
          {canInspect&&page === "ho-so-qa" && view === "issues" && <details className="farm-panel"><summary>{uiText("Phản hồi từ người tiêu dùng")}</summary><ConsumerFeedbackInbox/></details>}
          {page === "ho-so-qa" && view === "issues" && (
            <>
              <section className="farm-panel">
                <h2>{uiText("Phạm vi ảnh hưởng và hành động")}</h2>

                <Field label={uiText("Lô bắt đầu truy vết")}>
                  <select
                    value={lotId}
                    onChange={(e) => router.push(qLink(page, e.target.value))}
                  >
                    <option value="">{uiText("Chọn lô")}</option>
                    {data.lots.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.code} · {uiText(inspectionLabels[l.status] || l.status)}
                      </option>
                    ))}
                  </select>
                </Field>
                {lotId && (
                  <>
                    <QaGenealogy key={lotId} lotId={lotId} />
                    {canInspect&&<Link
                      className="farm-button"
                      href={qLink(page, lotId, undefined, "contain")}
                    >
                      {uiText("Lập đề xuất / quyết định cách ly, thu hồi ")}</Link>}
                  </>
                )}
              </section>
              <section className="farm-panel">
                <h2>{uiText("Đề xuất và quyết định đã ghi nhận")}</h2>
                <QaReportList
                  reports={reports.filter((r) =>
                    /QUARANTINED|RECALLED/.test(r.decision),
                  )}
                  lots={data.lots}
                  page={page}
                  isAdmin={data.isAdmin}
                />
              </section>
            </>
          )}
          {page === "ho-so-qa" && view === "history" && (
            <section className="farm-panel">
              <h2>{uiText("Lịch sử hoạt động kiểm định")}</h2><p>{uiText("Các lần tiếp nhận, lưu nháp, ban hành kết quả và yêu cầu bổ sung.")}</p>
              <Field label={uiText("Tìm hành động / hồ sơ / lý do")}>
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </Field>

              <PagedTable
                headers={[uiText("Thời điểm"), uiText("Hành động"), uiText("Hồ sơ"), uiText("Lý do")]}
                empty={uiText("Chưa có hoạt động phù hợp.")}
                rows={data.history
                  .filter((h) =>
                    matches([h.action, auditAction(h.action), h.recordId, h.reason, auditReason(h.reason)].join(" ")),
                  )
                  .map((h) => (
                    <tr key={h.id}>
                      <td>{formatDateTime(h.date, uiText.locale)}</td>
                      <td>{uiText(auditAction(h.action))}</td>
                      <td className="farm-code">{h.recordId}</td>
                      <td>{uiText(auditReason(h.reason))}</td>
                    </tr>
                  ))}
              />
            </section>
          )}
          {action && canInspect && (
            <QaManagementForm
              key={`${action}-${lotId}-${params.get("report")}`}
              action={action}
              lot={lot}
              request={actionRequest}
              data={data}
              report={data.reports.find((r) => r.id === params.get("report"))}
              onClose={close}
              onSaved={saved}
            />
          )}
        </>
      )}
    </div>
  );
}
