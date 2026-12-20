"use client";
import { useT } from "@/components/language-provider";
import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { api, API_URL, formatDateTime } from "@/lib/api";
import { number, activityLabels } from "@/lib/farmer";
import {
  inspectionLabels,
  packerLink,
  errorText,
  type PackerData,
  type PackerLot,
  type WorkflowDetails,
} from "@/lib/packer";
import { Field, PagedTable } from "./farmer-ui";
import { LotEvidence } from "./farmer-evidence";

const activityDataLabels:Record<string,string>={amount:"Lượng sử dụng",unit:"Đơn vị",method:"Phương pháp",product:"Vật tư",area_ha:"Diện tích (ha)",withdrawal_days:"Thời gian cách ly (ngày)",active_ingredient:"Hoạt chất",withdrawal_source:"Căn cứ cách ly",pest:"Sâu bệnh",severity:"Mức độ",action:"Xử lý",quality:"Phân loại"};

type Genealogy = {
  nodes: { id: string; code: string; status: string; kind: string }[];
  edges: { parentId: string; childId: string; quantityKg: number }[];
};
export function PackerDetail({
  lot,
  data,
  page,
  onReload,
  onError,
  readOnly = false,
  initialDetail,
}: {
  lot: PackerLot;
  data: Pick<PackerData, "insights" | "organizationId">;
  page: string;
  onReload: () => Promise<void>;
  onError: (s: string) => void;
  readOnly?: boolean;
  initialDetail?: WorkflowDetails;
}) {
  const uiText = useT();
  const [detail, setDetail] = useState<WorkflowDetails | null>(
    initialDetail ?? null,
  );
  const [graph, setGraph] = useState<Genealogy | null>(null);
  const [error, setError] = useState("");
  const [graphError, setGraphError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    setError(""); setGraphError(""); setGraph(null);
    setDetail(initialDetail ?? null);
    (initialDetail
        ? Promise.resolve(initialDetail)
        : api<WorkflowDetails>(`/api/lots/${lot.id}/workflow-details`, {
            signal: c.signal,
          }))
      .then(d => { if (!c.signal.aborted) setDetail(d); })
      .catch((e) => {
        if (!c.signal.aborted) setError(errorText(e));
      });
    api<Genealogy>(`/api/lots/${lot.id}/genealogy`, { signal: c.signal })
      .then(g => { if (!c.signal.aborted) setGraph(g); })
      .catch(e => { if (!c.signal.aborted) setGraphError(errorText(e)); });
    return () => c.abort();
  }, [lot.id, initialDetail, retry]);
  const issues = data.insights.filter((i) => i.lotId === lot.id);
  return (
    <section
      className="farm-panel packer-detail"
      data-tour="packer-detail"
      aria-label={uiText(`Hồ sơ lô ${lot.code}`)}
    >
      <div className="farm-row">
        <div>
          <h2>{uiText("Hồ sơ lô ")}{lot.code}</h2>
          <p>
            {lot.crop} · {uiText(inspectionLabels[lot.status] ?? lot.status)} {uiText(" · Phiên bản ")}{lot.version}
          </p>
        </div>
        {!readOnly && (
          <Link className="farm-button secondary" href={packerLink(page)}>
            {uiText("Đóng hồ sơ ")}</Link>
        )}
      </div>
      {issues.map((i) => (
        <p className="farm-message" key={i.id}>
          <strong>{uiText("Quy tắc:")}</strong> {uiText(i.message)}
          <small>{uiText("Căn cứ: ")}{i.evidence.join(", ")}</small>
        </p>
      ))}
      <div className="farm-table-wrap">
        <table>
          <thead>
            <tr>
              <th>{uiText("Lô thu hoạch gốc")}</th>
              <th>{uiText("Nông hộ")}</th>
              <th>{uiText("Vùng trồng")}</th>
              <th>{uiText("Mùa vụ")}</th>
              <th>{uiText("Thu hoạch")}</th>
            </tr>
          </thead>
          <tbody>
            {lot.origins.map((o) => (
              <tr key={o.lotId}>
                <td>{o.lotCode}</td>
                <td>{o.farmer}</td>
                <td>{o.area}</td>
                <td>{o.season}</td>
                <td>{o.harvestDate}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {lot.packaging && (
        <details className="packer-subsection"><summary>{uiText("Thông tin đóng gói")}</summary>
          <dl className="farm-metrics">
            {[
              [uiText("Quy cách"), lot.packaging.specification],
              [
                uiText("Khối lượng đơn vị"),
                `${number(Number(lot.packaging.unit_net_kg), uiText.locale)} kg`,
              ],
              [uiText("Số đơn vị"), lot.packaging.unit_count],
              [uiText("Ngày đóng gói"), formatDateTime(lot.packaging.packaged_at, uiText.locale)],
              [uiText("Người phụ trách"), lot.packaging.handler],
              [uiText("Hạn dùng"), lot.packaging.expiry_date ?? uiText("Chưa khai báo")],
            ].map(([label, value]) => (
              <div key={label}>
                <dt>{uiText(label)}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
          {lot.packaging.expiry_basis && (
            <p>{uiText("Căn cứ hạn dùng: ")}{lot.packaging.expiry_basis}</p>
          )}
        </details>
      )}
      {error && (
        <p role="alert" className="farm-message error">
          {uiText(error)}
          <button type="button" className="farm-button secondary" onClick={() => setRetry(n => n + 1)}>{uiText("Thử lại")}</button>
        </p>
      )}
      {!detail ? (
        !error && <p role="status">{uiText("Đang tải nhật ký, phiếu nhập và phả hệ…")}</p>
      ) : (
        <>
          <section className="packer-subsection" data-testid="packer-cultivation-logs" aria-label={uiText("Nhật ký canh tác liên quan")}><h3>{uiText("Nhật ký canh tác liên quan")} · {detail.activities.length}</h3>
            <PagedTable
              headers={[uiText("Ngày giờ"), uiText("Hoạt động"), uiText("Nội dung"), uiText("Chi tiết thực hiện"), uiText("Ảnh minh chứng")]}
              rows={detail.activities.map((a) => (
                <tr key={a.id}>
                  <td>{formatDateTime(a.date, uiText.locale)}</td>
                  <td>{uiText(activityLabels[a.type] ?? a.type)}</td>
                  <td>{a.detail}</td>
                  <td>
                    {a.data
                      ? Object.entries(a.data).filter(([k]) => k in activityDataLabels)
                          .map(([k, v]) => `${uiText(activityDataLabels[k])}: ${typeof v === "number" ? number(v, uiText.locale) : v}`)
                          .join(" · ")
                      : uiText("Hồ sơ trước khi có form chi tiết")}
                  </td>
                  <td>{(a.files??[]).length?<div className="evidence-gallery">{a.files!.map(file=><a key={file.id} href={API_URL+file.url} target="_blank" rel="noreferrer">{file.mimeType.startsWith("image/")?<img src={API_URL+file.url} alt={uiText("Ảnh minh chứng")} loading="lazy"/>:file.name}</a>)}</div>:"—"}</td>
                </tr>
              ))}
              empty={uiText("Chưa có nhật ký liên kết. Cần đối chiếu nguồn gốc trước khi tiếp nhận/xử lý.")}
            />
          </section>
          <details className="packer-subsection"><summary>{uiText("Phiếu tiếp nhận")}</summary>
            <PagedTable
              headers={[
                uiText("Lô"),
                uiText("Dự kiến"),
                uiText("Thực nhận"),
                uiText("Hao hụt/lệch"),
                uiText("Trả lại"),
                uiText("Lý do / thời điểm"),
              ]}
              rows={detail.receipts.map((r) => (
                <tr key={r.id}>
                  <td>{r.code}</td>
                  <td>{number(r.expectedKg, uiText.locale)} kg</td>
                  <td>{number(r.receivedKg, uiText.locale)} kg</td>
                  <td>{number(r.lossKg, uiText.locale)} kg</td>
                  <td>{number(r.returnedKg, uiText.locale)} kg</td>
                  <td>
                    {r.note}
                    <small>{formatDateTime(r.date, uiText.locale)}</small>
                  </td>
                </tr>
              ))}
              empty={uiText("Chưa có phiếu tiếp nhận được xác nhận.")}
            />
          </details>
          <details className="packer-subsection"><summary>{uiText("Mẻ xử lý & cân bằng khối lượng")}</summary>
            {detail.transformations.map((t) => (
              <details key={t.id}>
                <summary>
                  {t.type} · {formatDateTime(t.date, uiText.locale)} · {t.note}
                </summary>
                <p>
                  {uiText("Hao hụt ")}{number(t.lossKg, uiText.locale)} {uiText(" kg · Phụ phẩm")}{" "}
                  {number(t.byproductKg, uiText.locale)} kg · {t.byproductNote}
                </p>
                <PagedTable
                  headers={[uiText("Lô"), uiText("Vai trò"), uiText("Khối lượng")]}
                  rows={t.lines.map((r, i) => (
                    <tr key={`${r.lotId}-${i}`}>
                      <td>{r.code}</td>
                      <td>{r.role === "INPUT" ? uiText("Đầu vào") : uiText("Đầu ra")}</td>
                      <td>{number(r.kg, uiText.locale)} kg</td>
                    </tr>
                  ))}
                  empty={uiText("Chưa có dòng xử lý.")}
                />
              </details>
            ))}
          </details>
          <details className="packer-subsection"><summary>{uiText("Phả hệ nguồn nguyên liệu → thành phẩm")}</summary>
            {graphError && <p role="alert">{uiText(graphError)} <button type="button" className="farm-button secondary" onClick={() => setRetry(n => n + 1)}>{uiText("Thử lại")}</button></p>}
            
            <PagedTable
              headers={[uiText("Lô nguồn"), uiText("Lô đầu ra"), uiText("Khối lượng phân bổ")]}
              rows={
                graph?.edges.map((e, i) => (
                  <tr key={i}>
                    <td>
                      {graph.nodes.find((n) => n.id === e.parentId)?.code ??
                        e.parentId}
                    </td>
                    <td>
                      {graph.nodes.find((n) => n.id === e.childId)?.code ??
                        e.childId}
                    </td>
                    <td>{number(e.quantityKg, uiText.locale)} kg</td>
                  </tr>
                )) ?? []
              }
              empty={uiText("Lô chưa có quan hệ tách/gộp đã xác nhận.")}
            />
          </details>
          <details className="packer-subsection"><summary>{uiText("Điều chỉnh tồn kho")}</summary>
            <PagedTable
              headers={[
                uiText("Thời gian"),
                uiText("Loại"),
                uiText("Thay đổi"),
                uiText("Trước → sau"),
                uiText("Lý do"),
              ]}
              rows={detail.adjustments.map((a) => (
                <tr key={a.id}>
                  <td>{formatDateTime(a.date, uiText.locale)}</td>
                  <td>{a.type}</td>
                  <td>
                    {a.deltaKg === null
                      ? uiText("Không tác động tồn")
                      : `${number(a.deltaKg, uiText.locale)} kg`}
                  </td>
                  <td>
                    {a.beforeKg === null
                      ? "—"
                      : `${number(a.beforeKg, uiText.locale)} → ${number(a.afterKg ?? 0, uiText.locale)} kg`}
                  </td>
                  <td>{a.reason}</td>
                </tr>
              ))}
              empty={uiText("Chưa có điều chỉnh tồn kho.")}
            />
          </details>
          <details className="packer-subsection"><summary>{uiText("Yêu cầu bổ sung từ QA")}</summary>
            {detail.supplements.length ? (
              detail.supplements.map((r) => (
                <div className="farm-message" key={r.request_id}>
                  <p>
                    {r.request_content} ·{" "}
                    {r.status === "OPEN" ? uiText("Chưa phản hồi") : uiText("Đã phản hồi")}
                  </p>
                  {!readOnly &&
                    r.status === "OPEN" &&
                    r.target_org_id === data.organizationId && (
                      <SupplementReply
                        requestId={r.request_id}
                        onSaved={onReload}
                      />
                    )}
                </div>
              ))
            ) : (
              <p>{uiText("Chưa có yêu cầu bổ sung.")}</p>
            )}
            {!readOnly && lot.status === "QA_SUPPLEMENT" && (
              <Link
                className="farm-button"
                href={packerLink("kiem-dinh-chat-luong", lot.id, "submit")}
              >
                {uiText("Gửi lại QA sau bổ sung ")}</Link>
            )}
          </details>
          <details className="packer-subsection" data-tour="packer-qa-results"><summary>{uiText("Kết quả và phiên bản hồ sơ QA")}</summary>
            <PagedTable
              headers={[
                uiText("Ngày giờ"),
                uiText("Quyết định QA"),
                uiText("Phiên bản hồ sơ"),
                uiText("Nội dung"),
              ]}
              rows={detail.reviews.map((r) => (
                <tr key={r.id}>
                  <td>{formatDateTime(r.date, uiText.locale)}</td>
                  <td>{uiText(inspectionLabels[r.decision] ?? r.decision)}</td>
                  <td>
                    {detail.versions.find((v) => v.id === r.versionId)
                      ?.version ?? r.versionId}
                  </td>
                  <td>{r.reason}</td>
                </tr>
              ))}
              empty={uiText("Chưa có kết quả QA. Packer không thể tự phê duyệt.")}
            />
            {detail.versions.map((v) => (
              <p key={v.id} className="farm-note">
                {uiText("Phiên bản ")}{v.version} · {formatDateTime(v.date, uiText.locale)} · {v.reason}
              </p>
            ))}
            {(detail.qualityReports ?? []).map((r) => (
              <details key={r.id} className="packer-subsection">
                <summary>
                  {r.decision} · {r.issuedBy} · {formatDateTime(r.issuedAt, uiText.locale)}
                </summary>
                <p>{r.reason}</p>
                {r.correctsReportId && (
                  <p>
                    {uiText("Đính chính báo cáo ")}{r.correctsReportId}:{" "}
                    {r.snapshot.correction}
                  </p>
                )}
                {r.snapshot.samples?.map((s) => (
                  <div key={s.code}>
                    <h4>
                      {uiText("Mẫu ")}{s.code} · {s.sampled_on}
                    </h4>
                    <PagedTable
                      headers={[
                        uiText("Chỉ tiêu"),
                        uiText("Kết quả thực tế"),
                        uiText("Phương pháp"),
                        uiText("Ngưỡng / tiêu chuẩn"),
                        uiText("Đánh giá"),
                      ]}
                      empty={uiText("Chưa có dữ liệu chi tiết.")}
                      rows={s.results.map((v) => (
                        <tr key={v.item_id}>
                          <td>
                            {r.snapshot.checklist?.items.find(
                              (i) => i.id === v.item_id,
                            )?.text || v.item_id}
                          </td>
                          <td>
                            {v.actual_value} {v.unit}
                          </td>
                          <td>{v.method}</td>
                          <td>
                            {v.threshold}
                            <small>{v.reference}</small>
                          </td>
                          <td>{v.assessment}</td>
                        </tr>
                      ))}
                    />
                  </div>
                ))}
              </details>
            ))}
          </details>
          <details className="packer-subsection"><summary>{uiText("Bằng chứng Blockchain")}</summary>
            
            <PagedTable
              headers={[
                uiText("Sự kiện"),
                uiText("Trạng thái"),
                "Transaction hash",
                uiText("Lỗi / chờ xử lý"),
              ]}
              rows={detail.blockchain.map((e) => (
                <tr key={e.id}>
                  <td>{e.eventType}</td>
                  <td>{e.status}</td>
                  <td className="farm-code">
                    {e.txHash ?? uiText("Chưa có transaction")}
                  </td>
                  <td>{uiText(e.error)}</td>
                </tr>
              ))}
              empty={uiText("Chưa có sự kiện được xếp vào outbox.")}
            />
          </details>
        </>
      )}
      <LotEvidence
        lotId={lot.id}
        readOnly={
          readOnly ||
          (!detail?.supplements.some(
            (s) =>
              s.status === "OPEN" && s.target_org_id === data.organizationId,
          ) &&
            !["RECEIVED", "PACKAGED", "QA_SUPPLEMENT", "REJECTED"].includes(
              lot.status,
            ))
        }
      />
    </section>
  );
}

function SupplementReply({
  requestId,
  onSaved,
}: {
  requestId: string;
  onSaved: () => Promise<void>;
}) {
  const uiText = useT();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    const f = new FormData(e.currentTarget);
    try {
      await api(`/api/supplement-requests/${requestId}/responses`, {
        method: "POST",
        body: JSON.stringify({ content: String(f.get("content") ?? "") }),
      });
      await onSaved();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={submit}>
      <Field label={uiText("Nội dung bổ sung *")}>
        <textarea
          name="content"
          required
          minLength={5}
          maxLength={2000}
          rows={3}
        />
      </Field>
      {error && <p role="alert">{uiText(error)}</p>}
      <button className="farm-button secondary" disabled={busy}>
        {busy ? uiText("Đang gửi…") : uiText("Lưu phản hồi bổ sung")}
      </button>
    </form>
  );
}

export function QrLabel({
  lot,
  canIssue=true,
  onError,
  onReload,
}: {
  lot: PackerLot;
  onError: (s: string) => void;
  onReload: () => Promise<void>;
  canIssue?:boolean;
}) {
  const uiText = useT();
  const [busy, setBusy] = useState(false);
  async function issue() {
    setBusy(true);
    try {
      await api(`/api/lots/${lot.id}/qr`, {
        method: "POST",
        body: JSON.stringify({ expected_version: lot.version }),
      });
      await onReload();
    } catch (e) {
      onError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function download() {
    if (!lot.qr) return;
    setBusy(true);
    try {
      const r = await fetch(API_URL + lot.qr.imageUrl, {
        credentials: "include",
      });
      if (!r.ok) throw new Error("Không tải được QR.");
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = `${lot.code}-qr.svg`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      onError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="farm-panel" id="lot-qr" data-tour="packer-qr">
      <h2>{uiText("Nhãn QR · ")}{lot.code}</h2>
      {lot.qr ? (
        <>
          <div className="packer-print-label">
            <img
              src={API_URL + lot.qr.imageUrl}
              alt={uiText(`QR truy xuất ${lot.code}`)}
              width={180}
              height={180}
            />
            <div>
              <strong>{lot.code}</strong>
              <p>{lot.crop}</p>
              {lot.packaging && <p>{lot.packaging.specification}</p>}
              <p className="farm-code">{lot.qr.url}</p>
            </div>
          </div>
          <div className="farmer-actions">
            <a
              className="farm-button secondary"
              href={lot.qr.url}
              target="_blank"
              rel="noreferrer"
            >
              {uiText("Kiểm tra hồ sơ truy xuất ")}</a>
            <button
              className="farm-button secondary"
              disabled={busy}
              onClick={download}
            >
              {uiText("Tải QR (SVG) ")}</button>
            <button
              className="farm-button secondary"
              onClick={() => window.print()}
            >
              {uiText("In nhãn QR ")}</button>
          </div>
        </>
      ) : (
        <button className="farm-button" disabled={busy||!canIssue} onClick={issue}>
          {busy ? uiText("Đang xử lý…") : uiText(lot.packingReleaseEligible ? "Phát hành QR và mở xuất kho" : "Phát hành QR cho lô đã đạt")}
        </button>
      )}
    </section>
  );
}
