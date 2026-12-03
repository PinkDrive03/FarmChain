"use client";
import { useT } from "@/components/language-provider";

import { useMemo, useState, useEffect } from "react";
import { api } from "@/lib/api";
import { ModalFrame } from "@/components/dashboard/modal-frame";
import type { Account, Lot } from "@/lib/api";
import type { WorkflowAction } from "@/components/dashboard/dashboard-context";
import { StatusBadge } from "@/components/dashboard/dashboard-ui";

export type WorkflowFormInput = {
  receivedKg?: number;
  packagedKg?: number;
  handlerName?: string;
  steps?: string;
  reason?: string;
  checklistResults?:Record<string,"PASS"|"FAIL"|"NOT_APPLICABLE">;
};

const copy: Record<WorkflowAction, { title: string; description: string; confirm: string }> = {
  "reject-handover": {title:"Từ chối bàn giao", description:"Ghi lý do từ chối; khối lượng phân bổ được trả lại cho nông hộ.", confirm:"Xác nhận từ chối bàn giao"},
  handover: {
    title: "Xác nhận bàn giao",
    description: "Lô sẽ chuyển sang cơ sở tiếp nhận đã được cấu hình.",
    confirm: "Xác nhận bàn giao",
  },
  receive: {
    title: "Tiếp nhận lô",
    description: "Đối chiếu mã lô và nhập khối lượng thực nhận.",
    confirm: "Xác nhận tiếp nhận",
  },
  package: {
    title: "Hoàn tất đóng gói",
    description: "Ghi nhận khối lượng, người phụ trách và các bước xử lý.",
    confirm: "Chuyển hồ sơ sang QA",
  },
  approve: {
    title: "Phê duyệt hồ sơ",
    description: "Lô đã duyệt sẽ được phép xuất hiện trên trang truy xuất công khai.",
    confirm: "Phê duyệt hồ sơ",
  },
  reject: {
    title: "Từ chối hồ sơ",
    description: "Nêu rõ lý do để đơn vị liên quan có thể đối chiếu.",
    confirm: "Xác nhận từ chối",
  },
};

export function WorkflowActionModal({
  lot,
  action,
  user,
  busy,
  onClose,
  onConfirm,
}: {
  lot: Lot;
  action: WorkflowAction;
  user: Account;
  busy: boolean;
  onClose: () => void;
  onConfirm: (input: WorkflowFormInput) => Promise<void>;
}) {
  const uiText = useT();
  const [receivedKg, setReceivedKg] = useState(String(lot.quantityKg));
  const [packagedKg, setPackagedKg] = useState(String(lot.receivedKg ?? lot.quantityKg));
  const [handlerName, setHandlerName] = useState(user.fullName);
  const [steps, setSteps] = useState("");
  const [reason, setReason] = useState("");
  const [checklist,setChecklist]=useState<{id:string;text:string;required:boolean}[]>([]);
  const [checks,setChecks]=useState<Record<string,"PASS"|"FAIL"|"NOT_APPLICABLE">>({});
  const [checkError,setCheckError]=useState("");
  const needsChecklist=lot.kind==="FINISHED"&&(action==="approve"||action==="reject");
  useEffect(()=>{if(!needsChecklist)return;const c=new AbortController();api<{items:typeof checklist}>(`/api/lots/${lot.id}/checklist`,{signal:c.signal}).then(r=>setChecklist(r.items)).catch(e=>{if(!c.signal.aborted)setCheckError(e instanceof Error?e.message:"Chưa tải được checklist.");});return()=>c.abort();},[lot.id,needsChecklist]);
  const details = copy[action];

  const valid = useMemo(() => {
    if (action === "receive") return Number(receivedKg) > 0 && Number(receivedKg) <= lot.quantityKg;
    if (action === "package") {
      const maximum = lot.receivedKg ?? 0;
      return Number(packagedKg) > 0 && Number(packagedKg) <= maximum && handlerName.trim().length >= 2 && steps.trim().length >= 3;
    }
    if (action === "approve" || action === "reject" || action === "reject-handover") return reason.trim().length >= 5 && (!needsChecklist || (checklist.length>0&&checklist.every(i=>checks[i.id]&& (action!=="approve"||!i.required||checks[i.id]==="PASS"))));
    return true;
  }, [action, handlerName, lot.quantityKg, lot.receivedKg, packagedKg, reason, receivedKg, steps,needsChecklist,checklist,checks]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!valid || busy) return;
    await onConfirm({
      receivedKg: action === "receive" ? Number(receivedKg) : undefined,
      packagedKg: action === "package" ? Number(packagedKg) : undefined,
      handlerName: action === "package" ? handlerName.trim() : undefined,
      steps: action === "package" ? steps.trim() : undefined,
      reason: action === "approve" || action === "reject" || action === "reject-handover" ? reason.trim() : undefined,
      checklistResults:needsChecklist?checks:undefined,
    });
  }

  return (
    <ModalFrame titleId="workflow-title" onClose={busy ? undefined : onClose} wide>
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-sm font-semibold text-farm-700">{lot.code}</p>
            <h2 id="workflow-title" className="modal-title mt-1 font-extrabold text-slate-950">{uiText(details.title)}</h2>
            <p className="mt-2 text-base leading-6 text-slate-600">{uiText(details.description)}</p>
          </div>
          <button type="button" onClick={onClose} disabled={busy} className="min-h-11 shrink-0 rounded-lg border border-slate-200 px-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">
            {uiText("Đóng ")}</button>
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-4">
          <div>
            <p className="font-semibold text-slate-900">{lot.name}</p>
            <p className="mt-1 text-sm text-slate-500">{lot.crop} · {lot.area}</p>
          </div>
          <StatusBadge lot={lot} />
        </div>

        <form onSubmit={submit} className="mt-5 space-y-5">
          {needsChecklist&&<fieldset className="space-y-3"><legend className="font-semibold">{uiText("Đánh giá từng tiêu chí của lô thành phẩm")}</legend>{checkError&&<p role="alert" className="text-red-700">{checkError}</p>}{checklist.map(i=><label key={i.id} className="block text-sm font-semibold">{i.text}{i.required?" *":""}<select className="field-control mt-1" required value={checks[i.id]??""} onChange={e=>setChecks(current=>({...current,[i.id]:e.target.value as "PASS"|"FAIL"|"NOT_APPLICABLE"}))}><option value="" disabled>{uiText("Chọn kết quả thực tế")}</option><option value="PASS">{uiText("Đạt")}</option><option value="FAIL">{uiText("Không đạt")}</option>{!i.required&&<option value="NOT_APPLICABLE">{uiText("Không áp dụng")}</option>}</select></label>)}</fieldset>}
          {action === "handover" && (
            <div className="rounded-lg border border-farm-200 bg-farm-50 p-4">
              <p className="text-sm leading-6 text-farm-950">{uiText("Nhật ký của lô có thể bị khóa sau khi bàn giao.")}</p>
            </div>
          )}

          {action === "receive" && (
            <Field label={uiText("Khối lượng thực nhận (kg)")}>
              <input
                value={receivedKg}
                onChange={(event) => setReceivedKg(event.target.value)}
                required
                min="0.01"
                max="1000000"
                step="0.01"
                type="number"
                inputMode="decimal"
                className="field-control"
              />
            </Field>
          )}

          {action === "package" && (
            <>
              <Field label={uiText(`Khối lượng đóng gói (kg) · tối đa ${lot.receivedKg ?? 0} kg`)}>
                <input value={packagedKg} onChange={(event) => setPackagedKg(event.target.value)} required min="0.01" max={lot.receivedKg ?? 0} step="0.01" type="number" inputMode="decimal" className="field-control" />
              </Field>
              <Field label={uiText("Người phụ trách")}>
                <input value={handlerName} onChange={(event) => setHandlerName(event.target.value)} required minLength={2} maxLength={120} className="field-control" />
              </Field>
              <label className="block">
                <span className="text-sm font-semibold text-slate-700">{uiText("Các bước xử lý")}</span>
                <textarea value={steps} onChange={(event) => setSteps(event.target.value)} required minLength={3} maxLength={500} rows={3} placeholder={uiText("Ví dụ: Phân loại, làm sạch, đóng thùng")} className="field-control mt-2 min-h-28 resize-y py-3" />
              </label>
            </>
          )}

          {(action === "approve" || action === "reject" || action === "reject-handover") && (
            <label className="block">
              <span className="text-sm font-semibold text-slate-700">{action === "approve" ? uiText("Ghi chú phê duyệt") : uiText("Lý do từ chối")}</span>
              <textarea value={reason} onChange={(event) => setReason(event.target.value)} required minLength={5} maxLength={1000} rows={4} placeholder={action === "approve" ? uiText("Nêu căn cứ phê duyệt hồ sơ") : uiText("Nêu nội dung cần bổ sung hoặc điều chỉnh")} className="field-control mt-2 min-h-32 resize-y py-3" />
              <span className="mt-1.5 block text-sm text-slate-600">{uiText("Tối thiểu 5 ký tự.")}</span>
            </label>
          )}

          <div className="grid gap-3 border-t border-slate-200 pt-5 sm:grid-cols-2">
            <button type="button" onClick={onClose} disabled={busy} className="min-h-12 rounded-xl border border-slate-300 px-5 text-base font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">{uiText("Hủy")}</button>
            <button
              type="submit"
              disabled={!valid || busy}
              className="action-motion min-h-12 rounded-xl bg-farm-700 px-5 font-semibold text-white hover:bg-farm-800 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-700"
            >
              {busy ? uiText("Đang xử lý…") : details.confirm}
            </button>
          </div>
        </form>
    </ModalFrame>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  const uiText = useT();
  return (
    <label className="block">
      <span className="text-sm font-semibold text-slate-700">{uiText(label)}</span>
      <div className="mt-2">{children}</div>
    </label>
  );
}
