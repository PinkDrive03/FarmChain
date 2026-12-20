"use client";
import { useT } from "@/components/language-provider";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import Link from "next/link";
import { api, API_URL } from "@/lib/api";
import { localNow } from "@/lib/farmer";
import { errorText, type PackerLot } from "@/lib/packer";
import {
  qaLabels,
  type QaData,
  type QaRequest,
  type QaReport,
  type QaFile,
  type TraceGraph,
} from "@/lib/quality";
import { useDashboard } from "./dashboard-context";
import { Field, Empty } from "./farmer-ui";
import { ModalFrame } from "./modal-frame";

export function QaEvidence({
  lotId,
  onFiles,
}: {
  lotId: string;
  onFiles?: (f: QaFile[]) => void;
}) {
  const uiText = useT();
  const [files, setFiles] = useState<QaFile[]>([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [refresh, setRefresh] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    api<{ items: QaFile[] }>(`/api/lots/${lotId}/files`, { signal: c.signal })
      .then((r) => {
        setFiles(r.items);
        onFiles?.(r.items);
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(errorText(e));
      });
    return () => c.abort();
  }, [lotId, refresh, onFiles]);
  async function upload(file: File) {
    setBusy(true);
    setError("");
    try {
      const body = new FormData();
      body.append("file", file);
      body.append("document_type", "QA_EVIDENCE");
      body.append("is_public", "false");
      const r = await fetch(`${API_URL}/api/lots/${lotId}/files`, {
        method: "POST",
        credentials: "include",
        body,
      });
      if (!r.ok) {
        const e = await r.json();
        throw Error(e.detail || "Không tải được tài liệu.");
      }
      setRefresh((n) => n + 1);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="qa-criterion">
      <h3>{uiText("Hình ảnh và tài liệu minh chứng")}</h3>
      
      {files.length ? (
        <ul>
          {files.map((f) => (
            <li key={f.id}>
              <a
                href={`${API_URL}/api/lots/${lotId}/files/${f.id}`}
                target="_blank"
                rel="noreferrer"
              >
                {f.name}
              </a>{" "}
              · {f.type}
            </li>
          ))}
        </ul>
      ) : (
        <Empty>{uiText("Chưa có tài liệu liên kết.")}</Empty>
      )}
      <Field label={busy ? uiText("Đang tải…") : uiText("Tải minh chứng PDF / ảnh")}>
        <input
          type="file"
          accept="application/pdf,image/png,image/jpeg,image/webp"
          disabled={busy}
          onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f) void upload(f);
          }}
        />
      </Field>
      {error && (
        <p role="alert" className="farm-message error">
          {uiText(error)}
        </p>
      )}
    </section>
  );
}
type ConfigCriterion = {
  text: string;
  kind: string;
  method: string;
  threshold: string;
  unit: string;
  reference: string;
  required: boolean;
};
const blankCriterion = (): ConfigCriterion => ({
  text: "",
  kind: "DOCUMENT",
  method: "",
  threshold: "",
  unit: "",
  reference: "",
  required: true,
});
export function QaManagementForm({
  action,
  lot,
  request,
  data,
  report,
  onClose,
  onSaved,
}: {
  action: string;
  lot?: PackerLot;
  request?: QaRequest;
  data: QaData;
  report?: QaReport;
  onClose: () => void;
  onSaved: (m: string) => Promise<void>;
}) {
  const uiText = useT();
  const { data: dashboard } = useDashboard();
  const params = useSearchParams();
  const pathname = usePathname();
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const key = useRef(crypto.randomUUID()),
    version = useRef(request?.version),
    lotVersion = useRef(lot?.version);
  const [criteria, setCriteria] = useState<ConfigCriterion[]>([
    blankCriterion(),
  ]);
  const [certificateLot, setCertificateLot] = useState(lot?.id || ""),
    [files, setFiles] = useState<QaFile[]>([]);
  const [trace, setTrace] = useState<TraceGraph | null>(null);
  const rootId = lot?.id || params.get("lot") || report?.lotId || "";
  useEffect(() => {
    if (action !== "contain" || !rootId) return;
    const c = new AbortController();
    api<TraceGraph>(`/api/qa/trace/${rootId}`, { signal: c.signal })
      .then((g) => {
        setTrace(g);
        if (lotVersion.current === undefined)
          lotVersion.current = g.nodes.find((n) => n.id === rootId)?.version;
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(errorText(e));
      });
    return () => c.abort();
  }, [action, rootId]);
  const title =
    (
      {
        accept: "Tiếp nhận & phân công kiểm định",
        standard: "Tạo phiên bản checklist",
        certificate: "Ghi nhận chứng nhận bên ngoài",
        contain: "Cách ly & thu hồi theo phả hệ",
        amend: "Đính chính kết quả đã ban hành",
        retest: "Mở lượt tái kiểm định",
      } as Record<string, string>
    )[action] || "Thao tác QA";
  const inspectionLot = lot ?? request?.lot;
  const cropId = inspectionLot?.cropTypeId ?? data.crops.find((c) => c.name === inspectionLot?.crop)?.id;
  const checklists = data.checklists.filter(
    (c) =>
      (c.id === request?.checklistId || c.status === "ACTIVE") &&
      c.cropTypeId === cropId &&
      (!c.organizationId || c.organizationId === (inspectionLot?.qaOrgId || dashboard.user.organizationId)),
  );
  const [checklistChoice, setChecklistChoice] = useState(request?.checklistId || "");
  const selectedChecklist = checklists.some(c => c.id === checklistChoice) ? checklistChoice : checklists[0]?.id || "";
  const createParams = new URLSearchParams(params.toString());
  createParams.set("action", "standard"); createParams.set("return_action", "accept");
  function updateCriterion(
    index: number,
    field: keyof ConfigCriterion,
    value: string | boolean,
  ) {
    setCriteria((all) =>
      all.map((c, i) => (i === index ? { ...c, [field]: value } : c)),
    );
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    const f = new FormData(e.currentTarget);
    const text = (k: string) => String(f.get(k) || "").trim();
    try {
      let path = "",
        body: Record<string, unknown> = {},
        message = "Đã lưu hồ sơ QA.";
      if (action === "accept") {
        if (!request) throw Error("Chưa chọn yêu cầu kiểm định.");
        path = `/api/qa/requests/${request.id}/accept`;
        body = {
          expected_version: version.current,
          assignee_id: text("assignee"),
          checklist_id: text("checklist") || null,
          priority: text("priority"),
          reason: text("reason"),
        };
        message =
          "Đã tiếp nhận và phân công. Mở tab Kết quả kiểm định để lập mẫu và lưu nháp.";
      } else if (action === "standard") {
        path = "/api/qa/checklists";
        body = {
          crop_type_id: text("crop"),
          name: text("standard_name"),
          source: text("source"),
          criteria,
        };
        message =
          "Đã tạo phiên bản checklist mới có nguồn. Hồ sơ đã tiếp nhận giữ checklist đã chốt.";
      } else if (action === "certificate") {
        path = "/api/qa/external-certificates";
        body = {
          lot_id: certificateLot,
          file_id: text("file_id"),
          number: text("number"),
          type: text("type"),
          issuer: text("issuer"),
          scope: text("scope"),
          issued_on: text("issued_on"),
          valid_from: text("valid_from"),
          valid_to: text("valid_to"),
        };
        message = "Đã ghi nhận tài liệu chứng nhận do tổ chức bên ngoài cấp.";
      } else if (action === "contain") {
        if (!rootId || lotVersion.current === undefined)
          throw Error("Chưa tải được phạm vi ảnh hưởng.");
        path = `/api/qa/trace/${rootId}/containment`;
        body = {
          expected_version: lotVersion.current,
          action: text("contain_action"),
          mode: text("mode"),
          reason: text("reason"),
          proposal_id: report?.decision.startsWith("PROPOSE_")
            ? report.id
            : null,
        };
        message =
          text("mode") === "PROPOSE"
            ? "Đã ghi nhận đề xuất; trạng thái kho chưa thay đổi."
            : "Đã cập nhật cách ly/thu hồi đến các lô liên quan và khóa thao tác thương mại.";
      } else if (action === "amend") {
        if (!report) throw Error("Chưa chọn báo cáo gốc.");
        path = `/api/qa/reports/${report.id}/amendments`;
        body = { reason: text("reason"), correction: text("correction") };
        message =
          "Đã tạo bản đính chính liên kết báo cáo gốc; giữ nguyên kết luận và số liệu cũ.";
      } else if (action === "retest") {
        if (!lot) throw Error("Chưa chọn lô.");
        path = `/api/qa/lots/${lot.id}/retest`;
        body = { expected_version: lotVersion.current, reason: text("reason") };
        message = "Đã tạo phiên bản hồ sơ và yêu cầu tái kiểm định mới.";
      } else throw Error("Thao tác không hợp lệ.");
      await api(path, {
        method: "POST",
        headers: { "Idempotency-Key": key.current },
        body: JSON.stringify(body),
      });
      await onSaved(message);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <ModalFrame
      titleId="qa-form-title"
      onClose={busy ? undefined : onClose}
      wide
    >
      <div className="qa-form farmer-workspace">
        <div className="farm-row">
          <h2 id="qa-form-title">{uiText(title)}</h2>
          <button
            className="farm-button secondary"
            disabled={busy}
            onClick={onClose}
          >
            {uiText("Đóng ")}</button>
        </div>
        {lot && (
          <p>
            {lot.code} · {lot.crop}
          </p>
        )}
        {error && (
          <p role="alert" className="farm-message error">
            {uiText(error)}
          </p>
        )}
        <form onSubmit={submit} data-tour={`qa-${action}-form`}>
          {action === "accept" && request && (
            <>
              <div className="farmer-form-grid">
                <Field label={uiText("Người kiểm định *")}>
                  <select
                    name="assignee"
                    required
                    defaultValue={request.assignedTo || dashboard.user.id}
                  >
                    {data.inspectors
                      .filter(
                        (u) =>
                          !lot?.qaOrgId || u.organizationId === lot.qaOrgId,
                      )
                      .map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.name}
                        </option>
                      ))}
                  </select>
                </Field>
                <Field label={uiText("Mức độ ưu tiên *")}>
                  <select name="priority" defaultValue={request.priority}>
                    {["LOW", "NORMAL", "HIGH", "URGENT"].map((p) => (
                      <option key={p} value={p}>
                        {uiText(qaLabels[p])}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label={uiText("Checklist & tiêu chuẩn áp dụng *")}>
                  <select
                    name="checklist"
                    required
                    value={selectedChecklist}
                    onChange={e => setChecklistChoice(e.target.value)}
                    disabled={!checklists.length || busy}
                  >
                    <option value="" disabled>
                      {uiText("Chọn checklist ")}</option>
                    {checklists.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.standard} · v{c.version}
                      </option>
                    ))}
                  </select>
                </Field>
                {!checklists.length && <div className="farm-message" role="status"><p>{uiText("Chưa có checklist phù hợp với nông sản và đơn vị kiểm định.")}</p><Link className="farm-button secondary" href={`${pathname}?${createParams}`}>{uiText("Tạo checklist cho nông sản này")}</Link></div>}
              </div>
              
            </>
          )}
          {action === "standard" && (
            <>
              <div className="farmer-form-grid">
                <Field label={uiText("Loại nông sản *")}>
                  <select name="crop" required defaultValue={cropId || ""}>
                    <option value="" disabled>
                      {uiText("Chọn nông sản ")}</option>
                    {data.crops.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label={uiText("Tên tiêu chuẩn / quy trình *")}>
                  <input
                    name="standard_name"
                    required
                    minLength={3}
                    maxLength={255}
                  />
                </Field>
              </div>
              <Field label={uiText("Nguồn tiêu chuẩn / tài liệu áp dụng *")}>
                <textarea
                  name="source"
                  required
                  minLength={5}
                  maxLength={1000}
                  rows={2}
                />
              </Field>
              
              {criteria.map((c, i) => (
                <fieldset className="qa-sample" key={i}>
                  <legend>{uiText("Chỉ tiêu ")}{i + 1}</legend>
                  <Field label={uiText(`Nội dung chỉ tiêu ${i + 1} *`)}>
                    <input
                      value={c.text}
                      required
                      minLength={3}
                      maxLength={255}
                      onChange={(e) =>
                        updateCriterion(i, "text", e.target.value)
                      }
                    />
                  </Field>
                  <div className="farmer-form-grid">
                    <Field label={uiText(`Loại kiểm tra ${i + 1}`)}>
                      <select
                        value={c.kind}
                        onChange={(e) =>
                          updateCriterion(i, "kind", e.target.value)
                        }
                      >
                        <option value="DOCUMENT">
                          {uiText("Đánh giá hồ sơ / ngoại quan ")}</option>
                        <option value="MEASUREMENT">
                          {uiText("Đo kiểm / xét nghiệm có tài liệu ")}</option>
                      </select>
                    </Field>
                    <Field
                      label={uiText(`Phương pháp ${i + 1}${c.kind === "MEASUREMENT" ? " *" : ""}`)}
                    >
                      <input
                        value={c.method}
                        required={c.kind === "MEASUREMENT"}
                        maxLength={1000}
                        onChange={(e) =>
                          updateCriterion(i, "method", e.target.value)
                        }
                      />
                    </Field>
                    <Field
                      label={uiText(`Ngưỡng theo tài liệu ${i + 1}${c.kind === "MEASUREMENT" ? " *" : ""}`)}
                    >
                      <input
                        value={c.threshold}
                        required={c.kind === "MEASUREMENT"}
                        maxLength={1000}
                        onChange={(e) =>
                          updateCriterion(i, "threshold", e.target.value)
                        }
                      />
                    </Field>
                    <Field
                      label={uiText(`Đơn vị đo ${i + 1}${c.kind === "MEASUREMENT" ? " *" : ""}`)}
                    >
                      <input
                        value={c.unit}
                        required={c.kind === "MEASUREMENT"}
                        placeholder={c.kind === "DOCUMENT" ? uiText("Để trống nếu quan sát bằng mắt") : undefined}
                        maxLength={100}
                        onChange={(e) =>
                          updateCriterion(i, "unit", e.target.value)
                        }
                      />
                    </Field>
                  </div>
                  <Field label={uiText(`Tham chiếu cụ thể ${i + 1}`)}>
                    <input
                      value={c.reference}
                      maxLength={1000}
                      onChange={(e) =>
                        updateCriterion(i, "reference", e.target.value)
                      }
                    />
                  </Field>
                  <label className="packer-check">
                    <input
                      type="checkbox"
                      checked={c.required}
                      onChange={(e) =>
                        updateCriterion(i, "required", e.target.checked)
                      }
                    />
                    {uiText("Chỉ tiêu bắt buộc ")}</label>
                  {criteria.length > 1 && (
                    <button
                      type="button"
                      className="farm-button secondary"
                      onClick={() =>
                        setCriteria((all) => all.filter((_, j) => j !== i))
                      }
                    >
                      {uiText("Bỏ chỉ tiêu ")}{i + 1}
                    </button>
                  )}
                </fieldset>
              ))}
              <button
                type="button"
                className="farm-button secondary"
                disabled={criteria.length >= 50}
                onClick={() => setCriteria((all) => [...all, blankCriterion()])}
              >
                {uiText("Thêm chỉ tiêu ")}</button>
            </>
          )}
          {action === "certificate" && (
            <>
              <Field label={uiText("Lô thuộc phạm vi chứng nhận *")}>
                <select
                  value={certificateLot}
                  onChange={(e) => {
                    setCertificateLot(e.target.value);
                    setFiles([]);
                  }}
                  required
                >
                  <option value="" disabled>
                    {uiText("Chọn lô ")}</option>
                  {data.lots.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.code} · {l.crop}
                    </option>
                  ))}
                </select>
              </Field>
              {certificateLot && (
                <QaEvidence
                  key={certificateLot}
                  lotId={certificateLot}
                  onFiles={setFiles}
                />
              )}
              <Field label={uiText("Tài liệu chứng nhận gốc *")}>
                <select name="file_id" required>
                  <option value="">{uiText("Chọn PDF hoặc ảnh đã tải")}</option>
                  {files.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.name}
                    </option>
                  ))}
                </select>
              </Field>
              <div className="farmer-form-grid">
                <Field label={uiText("Số chứng nhận *")}>
                  <input name="number" required minLength={2} maxLength={96} />
                </Field>
                <Field label={uiText("Loại chứng nhận *")}>
                  <input
                    name="type"
                    required
                    minLength={3}
                    maxLength={255}
                    placeholder={uiText("Tên ghi trên tài liệu gốc")}
                  />
                </Field>
                <Field label={uiText("Tổ chức cấp *")}>
                  <input name="issuer" required minLength={3} maxLength={255} />
                </Field>
                <Field label={uiText("Ngày cấp *")}>
                  <input
                    type="date"
                    name="issued_on"
                    required
                    max={localNow().slice(0, 10)}
                  />
                </Field>
                <Field label={uiText("Hiệu lực từ *")}>
                  <input type="date" name="valid_from" required />
                </Field>
                <Field label={uiText("Ngày hết hạn *")}>
                  <input type="date" name="valid_to" required />
                </Field>
              </div>
              <Field label={uiText("Phạm vi áp dụng theo tài liệu *")}>
                <textarea
                  name="scope"
                  required
                  minLength={5}
                  maxLength={2000}
                  rows={3}
                />
              </Field>
              
            </>
          )}
          {action === "contain" && (
            <>
              <p>
                {uiText("Điểm bắt đầu:")}{" "}
                <strong>
                  {trace?.nodes.find((n) => n.id === rootId)?.code || rootId}
                </strong>
                . {trace?.downstreamIds.length ?? "…"} {uiText(" lô trong phạm vi xuôi, gồm lô bắt đầu. ")}</p>
              <div className="farmer-form-grid">
                <Field label={uiText("Hành động *")}>
                  <select
                    name="contain_action"
                    defaultValue={
                      report?.decision.replace("PROPOSE_", "") || "QUARANTINED"
                    }
                  >
                    <option value="QUARANTINED">{uiText("Cách ly")}</option>
                    <option value="RECALLED">{uiText("Thu hồi")}</option>
                  </select>
                </Field>
                <Field label={uiText("Hình thức xử lý *")}>
                  <select
                    name="mode"
                    defaultValue={data.isAdmin ? "EXECUTE" : "PROPOSE"}
                  >
                    <option value="PROPOSE">
                      {uiText("Đề xuất để người có quyền xử lý ")}</option>
                    <option value="EXECUTE">
                      {uiText("Thực hiện theo quyền hiện tại ")}</option>
                  </select>
                </Field>
              </div>
              <p>{uiText("Thao tác này sẽ khóa xuất kho. QR đã phát hành vẫn hiển thị cảnh báo.")}</p>
              {report && <p>{uiText("Đề xuất liên quan: ")}{report.id}</p>}
            </>
          )}
          {action === "amend" && (
            <>
              <p>{uiText("Báo cáo gốc: ")}{report?.id}{uiText(". Thay đổi kết quả hoặc số đo cần tái kiểm định.")}</p>
              <Field label={uiText("Nội dung đính chính *")}>
                <textarea
                  name="correction"
                  required
                  minLength={10}
                  maxLength={4000}
                  rows={4}
                />
              </Field>
            </>
          )}
          {action === "retest" && (
            <p>{uiText("Lô đã đạt sẽ bị cách ly và khóa xuất kho trong thời gian tái kiểm định.")}</p>
          )}
          {action !== "standard" && action !== "certificate" && (
            <Field label={uiText("Căn cứ / lý do *")}>
              <textarea
                name="reason"
                required
                minLength={action === "accept" ? 5 : 10}
                maxLength={1000}
                rows={3}
              />
            </Field>
          )}
          <div className="farmer-actions">
            <button
              type="submit"
              className="farm-button"
              disabled={busy || (action === "contain" && !trace) || (action === "accept" && !selectedChecklist)}
            >
              {busy
                ? uiText("Đang lưu…")
                : action === "standard"
                  ? uiText("Lưu phiên bản checklist")
                  : action === "certificate"
                    ? uiText("Ghi nhận tài liệu")
                    : uiText("Xác nhận")}
            </button>
            <button
              type="button"
              className="farm-button secondary"
              disabled={busy}
              onClick={onClose}
            >
              {uiText("Hủy ")}</button>
          </div>
        </form>
      </div>
    </ModalFrame>
  );
}
