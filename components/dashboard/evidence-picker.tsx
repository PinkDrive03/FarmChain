"use client";

import { useEffect, useRef, useState } from "react";
import { Camera, ImagePlus, X } from "lucide-react";
import { useT } from "@/components/language-provider";
import { prepareEvidence } from "@/lib/evidence";

export function EvidencePicker({files,onChange,disabled=false,isPublic,onPublicChange,onProcessingChange}:{files:File[];onChange:(files:File[])=>void;disabled?:boolean;isPublic:boolean;onPublicChange:(value:boolean)=>void;onProcessingChange?:(value:boolean)=>void}) {
  const t=useT();
  const camera=useRef<HTMLInputElement>(null), library=useRef<HTMLInputElement>(null);
  const [processing,setProcessing]=useState(false), [error,setError]=useState("");
  const [previews,setPreviews]=useState<string[]>([]);
  useEffect(()=>{const urls=files.map(file=>URL.createObjectURL(file));setPreviews(urls);return()=>urls.forEach(url=>URL.revokeObjectURL(url));},[files]);
  const blocked=disabled||processing;
  async function choose(chosen:File[]) {
    if(!chosen.length)return;
    if(files.length+chosen.length>5){setError("Chọn tối đa 5 ảnh.");return;}
    setProcessing(true);onProcessingChange?.(true);setError("");
    try{onChange([...files,...await Promise.all(chosen.map(prepareEvidence))]);}
    catch(error){setError(error instanceof Error?error.message:"Không xử lý được ảnh. Vui lòng thử lại.");}
    finally{setProcessing(false);onProcessingChange?.(false);}
  }
  return <div className="evidence-picker" aria-busy={processing}>
    <div className="farmer-actions">
      <button type="button" className="farm-button secondary" disabled={blocked||files.length>=5} onClick={()=>camera.current?.click()}><Camera size={19}/>{t("Chụp ảnh")}</button>
      <button type="button" className="farm-button secondary" disabled={blocked||files.length>=5} onClick={()=>library.current?.click()}><ImagePlus size={19}/>{t("Tải ảnh lên")}</button>
    </div>
    <input ref={camera} hidden type="file" accept="image/*" capture="environment" aria-label={t("Chụp ảnh minh chứng")} disabled={blocked} onChange={e=>{const chosen=Array.from(e.target.files??[]);e.target.value="";void choose(chosen);}}/>
    <input ref={library} hidden type="file" accept="image/*" multiple aria-label={t("Chọn ảnh minh chứng")} disabled={blocked} onChange={e=>{const chosen=Array.from(e.target.files??[]);e.target.value="";void choose(chosen);}}/>
    {processing&&<p role="status">{t("Đang xử lý ảnh…")}</p>}
    {error&&<p role="alert">{t(error)}</p>}
    {!!files.length&&<><div className="evidence-previews">{files.map((file,index)=><figure key={`${file.name}-${index}`}>
      {previews[index]&&<img src={previews[index]} alt={t("Ảnh minh chứng")}/>}<button type="button" disabled={blocked} aria-label={`${t("Xóa ảnh")} ${index+1}`} onClick={()=>onChange(files.filter((_,i)=>i!==index))}><X size={17}/></button>
    </figure>)}</div><small>{files.length}/5 {t("ảnh")}</small></>}
    <label className="evidence-public"><input type="checkbox" checked={isPublic} disabled={disabled} onChange={e=>onPublicChange(e.target.checked)}/><span>{t("Cho Customer xem ảnh khi lô có QR")}</span></label>
  </div>;
}
