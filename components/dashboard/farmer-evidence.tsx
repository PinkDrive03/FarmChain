"use client";
import { useT } from "@/components/language-provider";
import { useCallback, useEffect, useState } from "react";
import { api, API_URL } from "@/lib/api";

export function EvidenceUpload({
  path,
  onSaved,
  lot = false,
}: {
  path: string;
  onSaved: () => void;
  lot?: boolean;
}) {
  const uiText = useT();
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  async function upload(file: File) {
    setBusy(true);
    setStatus("");
    const body = new FormData();
    body.append("file", file);
    if (lot) {
      body.append("document_type", "HARVEST_EVIDENCE");
      body.append("is_public", "false");
    }
    try {
      const response = await fetch(API_URL + path, {
        method: "POST",
        credentials: "include",
        body,
      });
      if (!response.ok) {
        const result = await response.json();
        throw new Error(result.detail ?? "Không tải được ảnh.");
      }
      setStatus("Đã lưu ảnh minh chứng.");
      onSaved();
    } catch (e) {
      setStatus(
        e instanceof Error
          ? e.message
          : "Tải ảnh chưa thành công; có thể thử lại.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div>
      <label className="farm-note">
        {busy ? uiText("Đang tải ảnh…") : uiText("Bổ sung ảnh minh chứng")}
        <input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          disabled={busy}
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) void upload(file);
          }}
        />
      </label>
      {status && (
        <p role="status" className="farm-note">
          {status}
        </p>
      )}
    </div>
  );
}

export function LotEvidence({
  lotId,
  readOnly = false,
}: {
  lotId: string;
  readOnly?: boolean;
}) {
  const uiText = useT();
  const [files, setFiles] = useState<{ id: string; name: string }[]>([]);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    try {
      const result = await api<{ items: { id: string; name: string }[] }>(
        `/api/lots/${lotId}/files`,
      );
      setFiles(result.items);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không tải được ảnh.");
    }
  }, [lotId]);
  useEffect(() => {
    void load();
  }, [load]);
  return (
    <section className="farm-panel">
      <h2>{uiText("Chứng từ & ảnh minh chứng")}</h2>
      
      {error && <p role="alert">{uiText(error)}</p>}
      <ul>
        {files.map((f) => (
          <li key={f.id}>
            <a
              href={`${API_URL}/api/lots/${lotId}/files/${f.id}`}
              target="_blank"
              rel="noreferrer"
            >
              {f.name}
            </a>
          </li>
        ))}
      </ul>
      {!readOnly && (
        <EvidenceUpload
          path={`/api/lots/${lotId}/files`}
          lot
          onSaved={() => void load()}
        />
      )}
    </section>
  );
}
