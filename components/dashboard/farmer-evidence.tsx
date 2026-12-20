"use client";
import { useT } from "@/components/language-provider";
import { useCallback, useEffect, useState } from "react";
import { api, API_URL } from "@/lib/api";
import { uploadEvidence } from "@/lib/evidence";
import { EvidencePicker } from "./evidence-picker";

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
  const [files, setFiles] = useState<File[]>([]);
  const [isPublic, setPublic] = useState(true);
  const [preparing, setPreparing] = useState(false);
  async function upload() {
    setBusy(true);setStatus("");
    const failed:File[]=[];
    let message="";
    for(const file of files){
      try{await uploadEvidence(path,file,isPublic,lot);}
      catch(error){failed.push(file);message=error instanceof Error?error.message:"Không lưu được ảnh. Vui lòng thử lại.";}
    }
    setFiles(failed);setBusy(false);
    setStatus(failed.length?message:"Đã lưu ảnh minh chứng.");
    onSaved();
  }
  return <div>
    <EvidencePicker files={files} onChange={setFiles} disabled={busy} isPublic={isPublic} onPublicChange={setPublic} onProcessingChange={setPreparing}/>
    {!!files.length&&<button type="button" className="farm-button" disabled={busy||preparing} onClick={()=>void upload()}>{uiText(busy?"Đang tải ảnh…":"Lưu ảnh")}</button>}
    {status&&<p role="status" className="farm-note">{uiText(status)}</p>}
  </div>;
}

export function LotEvidence({
  lotId,
  readOnly = false,
}: {
  lotId: string;
  readOnly?: boolean;
}) {
  const uiText = useT();
  const [files, setFiles] = useState<{ id: string; name: string; mimeType?:string }[]>([]);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    try {
      const result = await api<{ items: { id: string; name: string; mimeType?:string }[] }>(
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
              {f.mimeType?.startsWith("image/")&&<img className="evidence-saved-image" src={`${API_URL}/api/lots/${lotId}/files/${f.id}`} alt={uiText("Ảnh minh chứng")} loading="lazy"/>}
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
