"use client";
import { useT } from "@/components/language-provider";
import { useEffect, useState, type FormEvent } from "react";
import { api, type Lot } from "@/lib/api";
import { errorText, type WorkflowDetails } from "@/lib/packer";
import { PackerDetail } from "./packer-detail";
import { Field } from "./farmer-ui";
import { useDashboard } from "./dashboard-context";

export function QaPackerIntegration({ lot }: { lot: Lot }) {
  const uiText = useT();
  const { onRefresh } = useDashboard();
  const [detail, setDetail] = useState<WorkflowDetails | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [requestOpen, setRequestOpen] = useState(false);
  useEffect(() => {
    const c = new AbortController();
    api<WorkflowDetails>(`/api/lots/${lot.id}/workflow-details`, {
      signal: c.signal,
    })
      .then(setDetail)
      .catch((e) => {
        if (!c.signal.aborted) setError(errorText(e));
      });
    return () => c.abort();
  }, [lot.id, lot.version]);
  async function start() {
    setBusy(true);
    try {
      await api(`/api/qa/lots/${lot.id}/start-inspection`, {
        method: "POST",
        body: JSON.stringify({ expected_version: lot.version }),
      });
      onRefresh();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function supplement(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    const f = new FormData(e.currentTarget);
    try {
      await api(`/api/lots/${lot.id}/supplement-requests`, {
        method: "POST",
        body: JSON.stringify({
          target_org_id: lot.custodianOrgId,
          content: String(f.get("content") ?? ""),
        }),
      });
      setRequestOpen(false);
      onRefresh();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="farmer-workspace">
      <div className="farmer-actions">
        {["QA_PENDING", "QA_RETEST_PENDING"].includes(lot.status) && (
          <button
            className="farm-button secondary"
            disabled={busy}
            onClick={start}
          >
            {uiText("Bắt đầu kiểm định ")}</button>
        )}
        {["QA_PENDING", "QA_REVIEWING", "QA_RETEST_PENDING"].includes(
          lot.status,
        ) && (
          <button
            className="farm-button secondary"
            disabled={busy}
            onClick={() => setRequestOpen((current) => !current)}
          >
            {uiText("Yêu cầu bổ sung ")}</button>
        )}
      </div>
      {error && (
        <p role="alert" className="farm-message error">
          {uiText(error)}
        </p>
      )}
      {requestOpen && (
        <form onSubmit={supplement} className="farm-panel">
          <Field label={uiText("Nội dung yêu cầu Packer bổ sung *")}>
            <textarea
              name="content"
              required
              minLength={5}
              maxLength={2000}
              rows={3}
            />
          </Field>
          <button className="farm-button" disabled={busy}>
            {uiText("Gửi yêu cầu bổ sung ")}</button>
        </form>
      )}
      <details className="packer-subsection">
        <summary>{uiText("Đối chiếu nguồn gốc, tiếp nhận, đóng gói & phả hệ")}</summary>
        {detail ? (
          <PackerDetail
            key={`${lot.id}-${lot.version}`}
            lot={detail.lot}
            initialDetail={detail}
            data={{ insights: [], organizationId: "" }}
            page="kiem-duyet"
            readOnly
            onReload={async () => onRefresh()}
            onError={setError}
          />
        ) : (
          <p role="status">{uiText("Đang tải hồ sơ nguồn…")}</p>
        )}
      </details>
    </div>
  );
}
