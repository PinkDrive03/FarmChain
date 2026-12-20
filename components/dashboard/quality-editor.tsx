"use client";
import { useT } from "@/components/language-provider";
import { useRef, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { errorText } from "@/lib/packer";
import {
  type QaRequest,
  type Checklist,
  type InspectionDraft,
  type Sample,
  type Observation,
  type QaFile,
} from "@/lib/quality";
import { Field } from "./farmer-ui";
import { QaEvidence } from "./quality-forms";

function blankSample(checklist: Checklist): Sample {
  return {code:"",sampled_on:null,results:checklist.items.map(i=>({
    item_id:i.id,actual_value:"",method:i.definition.method||"",
    threshold:i.definition.threshold||"",unit:i.definition.unit||"",
    reference:i.definition.reference||checklist.source||"",
    assessment:"UNASSESSED",comment:"",evidence_ids:[],
  }))};
}

export function QaInspectionEditor({
  request,
  checklist,
  onReload,
}: {
  request: QaRequest;
  checklist: Checklist;
  onReload: (s?: string) => Promise<void>;
}) {
  const uiText = useT();
  const checklistUnits = new Map(checklist.items.map(item => [item.id, item.definition.unit || ""]));
  const [draft, setDraft] = useState<InspectionDraft>(
    request.draft?.samples.length ? request.draft : { ...(request.draft ?? {comment:"",evidence_ids:[]}), samples:[blankSample(checklist)] },
  );
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [dirty, setDirty] = useState(() => !request.draft?.samples.length || request.draft.samples.some(sample =>
      sample.results.some(result => checklistUnits.get(result.item_id) !== result.unit)
    ));
  const [decision, setDecision] = useState("APPROVED"),
    [reason, setReason] = useState(""),
    [files, setFiles] = useState<QaFile[]>([]);
  const version = useRef(request.version),
    lotVersion = useRef(request.lot.version),
    key = useRef(crypto.randomUUID());
  const [releaseHold, setReleaseHold] = useState(false);
  const issueForm = useRef<HTMLFormElement>(null);
  function edit(next: InspectionDraft) {
    setDraft(next);
    setDirty(true);
    setMessage("");
  }
  function sampleUpdate(
    index: number,
    field: "code" | "sampled_on",
    value: string,
  ) {
    edit({
      ...draft,
      samples: draft.samples.map((s, i) =>
        i === index
          ? { ...s, [field]: value || (field === "sampled_on" ? null : "") }
          : s,
      ),
    });
  }
  function resultUpdate(
    sampleIndex: number,
    itemId: string,
    field: keyof Observation,
    value: string,
  ) {
    edit({
      ...draft,
      samples: draft.samples.map((s, i) =>
        i === sampleIndex
          ? {
              ...s,
              results: s.results.map((r) =>
                r.item_id === itemId ? { ...r, [field]: value } : r,
              ),
            }
          : s,
      ),
    });
  }
  function addSample() {
    const sample = blankSample(checklist);
    edit({ ...draft, samples: [...draft.samples, sample] });
  }
  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const draftWithChecklistUnits = {
        ...draft,
        samples: draft.samples.map(sample => ({
          ...sample,
          results: sample.results.map(result => ({
            ...result,
            unit: checklistUnits.get(result.item_id) ?? "",
          })),
        })),
      };
      const r = await api<{ request: QaRequest }>(
        `/api/qa/requests/${request.id}/draft`,
        {
          method: "PUT",
          body: JSON.stringify({ expected_version: version.current, draft: draftWithChecklistUnits }),
        },
      );
      version.current = r.request.version;
      lotVersion.current = r.request.lot.version;
      setDraft(r.request.draft ?? draftWithChecklistUnits);
      setDirty(false);
      setMessage("Đã lưu nháp. Chưa ban hành kết quả.");
      await onReload();
      issueForm.current?.scrollIntoView({behavior:"smooth",block:"start"});
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function issue(e: FormEvent) {
    e.preventDefault();
    if (dirty) return;
    setBusy(true);
    setError("");
    try {
      await api(`/api/qa/requests/${request.id}/decisions`, {
        method: "POST",
        headers: { "Idempotency-Key": key.current },
        body: JSON.stringify({
          expected_version: version.current,
          expected_lot_version: lotVersion.current,
          decision,
          reason,
          release_hold: releaseHold,
        }),
      });
      await onReload(
        "Đã ban hành kết quả.",
      );
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="qa-editor">
      <h3>{uiText(request.stage==="FINISHED"?"Kết quả kiểm định thành phẩm":"Kết quả kiểm định đầu vào")}</h3>
      {!dirty&&draft.samples.length>0&&<a className="farm-button secondary" href="#qa-issue-decision">{uiText("Đến bước ban hành kết quả")}</a>}
      <p>
        {checklist.standard} · v{checklist.version}{uiText(". Nguồn:")}{" "}
        {checklist.source || uiText("Đánh giá hồ sơ, chưa có ngưỡng xét nghiệm.")}
      </p>
      
      {error && (
        <p role="alert" className="farm-message error">
          {uiText(error)}
        </p>
      )}
      {message && (
        <p role="status" className="farm-message">
          {uiText(message)}
        </p>
      )}
      <form onSubmit={save}>
        <fieldset disabled={busy}>
          {draft.samples.map((s, index) => (
            <fieldset className="qa-sample" key={index}>
              <legend>{uiText("Mẫu kiểm định ")}{index + 1}</legend>
              <div className="farmer-form-grid">
                <Field label={uiText(`Mã mẫu ${index + 1} *`)}>
                  <input
                    value={s.code}
                    maxLength={96}
                    onChange={(e) =>
                      sampleUpdate(index, "code", e.target.value)
                    }
                  />
                </Field>
                <Field label={uiText(`Ngày lấy mẫu ${index + 1} *`)}>
                  <input
                    type="date"
                    value={s.sampled_on || ""}
                    onChange={(e) =>
                      sampleUpdate(index, "sampled_on", e.target.value)
                    }
                  />
                </Field>
              </div>
              {s.results.map((r) => {
                const item = checklist.items.find((i) => i.id === r.item_id);
                if (!item) return null;
                return (
                  <section className="qa-criterion" key={r.item_id}>
                    <h4>
                      {item.code} · {item.text}
                      {item.required ? " *" : ""}
                    </h4>
                    <div className="farmer-form-grid">
                      <Field
                        label={uiText(`Kết quả thực tế ${index + 1} · ${item.code}`)}
                      >
                        <input
                          value={r.actual_value}
                          maxLength={1000}
                          onChange={(e) =>
                            resultUpdate(
                              index,
                              r.item_id,
                              "actual_value",
                              e.target.value,
                            )
                          }
                        />
                      </Field>
                      <Field label={uiText(`Phương pháp ${index + 1} · ${item.code}`)}>
                        <input
                          value={r.method}
                          maxLength={1000}
                          onChange={(e) =>
                            resultUpdate(
                              index,
                              r.item_id,
                              "method",
                              e.target.value,
                            )
                          }
                        />
                      </Field>
                      <Field
                        label={uiText(`Ngưỡng / tiêu chuẩn ${index + 1} · ${item.code}`)}
                      >
                        <input
                          value={r.threshold}
                          readOnly={!!item.definition.threshold}
                          maxLength={1000}
                          onChange={(e) =>
                            resultUpdate(
                              index,
                              r.item_id,
                              "threshold",
                              e.target.value,
                            )
                          }
                        />
                      </Field>
                      {item.definition.unit && (
                        <Field label={uiText(`Đơn vị đo ${index + 1} · ${item.code}`)}>
                          <input value={item.definition.unit} readOnly />
                        </Field>
                      )}
                      <Field label={uiText(`Đánh giá ${index + 1} · ${item.code}`)}>
                        <select
                          value={r.assessment}
                          onChange={(e) =>
                            resultUpdate(
                              index,
                              r.item_id,
                              "assessment",
                              e.target.value,
                            )
                          }
                        >
                          <option value="UNASSESSED">{uiText("Chưa đánh giá")}</option>
                          <option value="PASS">{uiText("Đạt")}</option>
                          <option value="FAIL">{uiText("Không đạt")}</option>
                          {!item.required && (
                            <option value="NOT_APPLICABLE">
                              {uiText("Không áp dụng ")}</option>
                          )}
                        </select>
                      </Field>
                      <Field label={uiText(`Tham chiếu ${index + 1} · ${item.code}`)}>
                        <input
                          value={r.reference}
                          maxLength={1000}
                          onChange={(e) =>
                            resultUpdate(
                              index,
                              r.item_id,
                              "reference",
                              e.target.value,
                            )
                          }
                        />
                      </Field>
                    </div>
                    <Field label={uiText(`Nhận xét ${index + 1} · ${item.code}`)}>
                      <textarea
                        value={r.comment}
                        maxLength={2000}
                        rows={2}
                        onChange={(e) =>
                          resultUpdate(
                            index,
                            r.item_id,
                            "comment",
                            e.target.value,
                          )
                        }
                      />
                    </Field>
                  </section>
                );
              })}
              <button
                type="button"
                className="farm-button secondary"
                onClick={() =>
                  edit({
                    ...draft,
                    samples: draft.samples.filter((_, i) => i !== index),
                  })
                }
              >
                {uiText("Bỏ mẫu ")}{index + 1}
              </button>
            </fieldset>
          ))}
          <button
            className="farm-button secondary"
            type="button"
            disabled={draft.samples.length >= 30}
            onClick={addSample}
          >
            {uiText("Thêm mẫu kiểm định ")}</button>
          <Field label={uiText("Nhận xét chung của người kiểm định")}>
            <textarea
              value={draft.comment}
              maxLength={4000}
              rows={3}
              onChange={(e) => edit({ ...draft, comment: e.target.value })}
            />
          </Field>
          <div className="qa-evidence-options">
            {files.map((f) => (
              <label key={f.id}>
                <input
                  type="checkbox"
                  checked={draft.evidence_ids.includes(f.id)}
                  onChange={(e) =>
                    edit({
                      ...draft,
                      evidence_ids: e.target.checked
                        ? [...draft.evidence_ids, f.id]
                        : draft.evidence_ids.filter((id) => id !== f.id),
                    })
                  }
                />
                {uiText("Dùng minh chứng: ")}{f.name}
              </label>
            ))}
          </div>
          <div className="farmer-actions">
            <button className="farm-button" disabled={busy}>
              {busy ? uiText("Đang lưu…") : uiText("Lưu nháp kiểm định")}
            </button>
            <span>{dirty ? uiText("Có thay đổi chưa lưu.") : uiText("Bản nháp đã lưu.")}</span>
          </div>
        </fieldset>
      </form>
      <QaEvidence lotId={request.lot.id} onFiles={setFiles} />
      <form ref={issueForm} id="qa-issue-decision" onSubmit={issue} className="qa-criterion">
        <h3>{uiText("Ban hành quyết định")}</h3>
        {request.retestHoldId && (
          <p className="farm-message">
            {uiText("Lô đang cách ly trong lúc tái kiểm định. QR cũ vẫn hiển thị cảnh báo. Chỉ kết quả mới đạt và xác nhận mở khóa rõ ràng mới cho phép tiếp tục xuất. ")}</p>
        )}
        <Field label={uiText("Quyết định kiểm định *")}>
          <select
            value={decision}
            onChange={(e) => setDecision(e.target.value)}
          >
            <option value="APPROVED">{uiText("Phê duyệt")}</option>
            <option value="REJECTED">{uiText("Từ chối / không đạt")}</option>
            {request.stage!=="INPUT"&&<><option value="SUPPLEMENT">{uiText("Yêu cầu Packer bổ sung hồ sơ")}</option>
            <option value="RETEST">{uiText("Yêu cầu lượt tái kiểm định mới")}</option></>}
          </select>
        </Field>
        <Field label={uiText("Căn cứ ban hành quyết định *")}>
          <textarea
            value={reason}
            required
            minLength={10}
            maxLength={2000}
            rows={3}
            onChange={(e) => setReason(e.target.value)}
          />
        </Field>
        
        {request.retestHoldId && decision === "APPROVED" && (
          <label className="packer-check">
            <input
              type="checkbox"
              checked={releaseHold}
              onChange={(e) => setReleaseHold(e.target.checked)}
            />
            {uiText("Xác nhận mở khóa cách ly của lượt tái kiểm định này sau khi kết quả đạt ")}</label>
        )}
        <button
          className="farm-button"
          disabled={
            busy ||
            dirty ||
            (!!request.retestHoldId && decision === "APPROVED" && !releaseHold)
          }
          data-tour="qa-issue"
        >
          {busy ? uiText("Đang xử lý…") : uiText("Ban hành kết quả")}
        </button>
        {dirty && <p>{uiText("Lưu nháp trước khi ban hành.")}</p>}
      </form>
    </section>
  );
}
