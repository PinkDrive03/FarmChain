"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "next/navigation";
import { Send } from "lucide-react";
import Link from "next/link";
import { api, type DashboardData } from "@/lib/api";
import { useT } from "@/components/language-provider";
import { FloatingAssistant, type AssistantAlert } from "./floating-assistant";

type Feed = { items: AssistantAlert[]; lots: {id:string;code:string;status:string}[]; checkedAt:string };
type Answer = {answer:string|null;status:string;source:string;items:AssistantAlert[];references:{id:string;href?:string;type?:string}[]};
export function WorkspaceAssistant({data}:{data:DashboardData}) {
  const t = useT(), params = useSearchParams();
  const [feed, setFeed] = useState<Feed|null>(null), [error,setError] = useState(""), [loading,setLoading] = useState(true);
  const generation = useRef(0);
  const refresh = useCallback(async (signal?:AbortSignal) => {
    const version=++generation.current;
    try {
      const next=await api<Feed>("/api/assistant/workspace",{signal,cache:"no-store",headers:{"Accept-Language":t.locale}});
      if(!signal?.aborted&&version===generation.current){setFeed(next);setError("");}
    } catch {if(!signal?.aborted&&version===generation.current){setFeed(null);setError("Chưa tải được cảnh báo mới nhất.");}}
    finally {if(!signal?.aborted&&version===generation.current)setLoading(false);}
  },[t.locale]);
  useEffect(()=>{
    const controller=new AbortController();setLoading(true);
    const update=()=>{if(!document.hidden)void refresh(controller.signal);};
    const offline=()=>{generation.current++;setFeed(null);setLoading(false);setError("Không có kết nối mạng. Cảnh báo sẽ được cập nhật khi kết nối lại.");};
    update();const timer=setInterval(update,60000);
    window.addEventListener("focus",update);window.addEventListener("online",update);window.addEventListener("offline",offline);document.addEventListener("visibilitychange",update);
    return()=>{controller.abort();generation.current++;clearInterval(timer);window.removeEventListener("focus",update);window.removeEventListener("online",update);window.removeEventListener("offline",offline);document.removeEventListener("visibilitychange",update);};
  },[refresh,data.user.id,data.serverTime]);
  const variant={FARMER:"farmer",PACKER:"packer",QA:"qa",ADMIN:"admin",CUSTOMER:"buyer"} as const;
  return <FloatingAssistant identity={data.user.id} alerts={feed?.items??[]} loading={loading} error={error} variant={variant[data.user.role]} onRefresh={()=>void refresh()}>
    <StaffChat key={`${data.user.id}:${t.locale}`} feed={feed} currentLot={params.get("lot")||""}/>
  </FloatingAssistant>;
}

function StaffChat({feed,currentLot}:{feed:Feed|null;currentLot:string}) {
  const t=useT();
  const [lot,setLot]=useState(currentLot),[question,setQuestion]=useState(""),[answer,setAnswer]=useState<Answer|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const generation=useRef(0);
  useEffect(()=>{generation.current++;setLot(currentLot);setAnswer(null);setError("");setBusy(false);},[currentLot]);
  useEffect(()=>()=>{generation.current++;},[]);
  async function ask(value:string) {
    if(busy||value.trim().length<3)return;
    const version=++generation.current;setBusy(true);setError("");setAnswer(null);setQuestion(value);
    try {
      const result=await api<Answer>("/api/assistant/workspace",{method:"POST",headers:{"Accept-Language":t.locale},body:JSON.stringify({question:value.trim(),locale:t.locale,lot_id:lot||null})});
      if(version===generation.current)setAnswer(result);
    } catch(e){if(version===generation.current)setError(e instanceof Error?e.message:"Không gửi được câu hỏi.");}
    finally {if(version===generation.current)setBusy(false);}
  }
  function submit(event:FormEvent){event.preventDefault();void ask(question);}
  return <div className="assistant-chat">
    <div className="assistant-prompts">{["Hôm nay cần làm gì?","Có bất thường nào?"].map(q=><button key={q} disabled={busy||!feed} onClick={()=>void ask(t(q))}>{t(q)}</button>)}</div>
    <form onSubmit={submit}><label htmlFor="assistant-lot">{t("Phạm vi hỏi đáp")}</label><select id="assistant-lot" value={lot} disabled={busy} onChange={e=>{setLot(e.target.value);setAnswer(null);setError("");}}><option value="">{t("Công việc của tôi")}</option>{feed?.lots.map(l=><option key={l.id} value={l.id}>{l.code}</option>)}</select>
      <label htmlFor="assistant-question">{t("Câu hỏi của bạn")}</label><textarea id="assistant-question" required minLength={3} maxLength={1000} disabled={busy} value={question} onChange={e=>setQuestion(e.target.value)}/>
      <button type="submit" className="assistant-send" disabled={busy||!feed}><Send size={16}/>{t(busy?"Đang đối chiếu…":"Gửi câu hỏi")}</button>
    </form>
    {error&&<p role="alert">{t(error)}</p>}
    {answer&&<div className="assistant-answer" role="status">
      {answer.status==="RETRIEVED"?<><p>{t(answer.items.length?"Các việc cần bạn xem:":"Chưa có việc phù hợp trong hồ sơ hiện tại.")}</p><ul>{answer.items.map(item=><li key={item.id}><Link href={item.href||"/dashboard/tong-quan"}>{item.subject&&`${item.subject} · `}{t(item.message)}</Link></li>)}</ul></>:<p>{answer.answer||t("AI hiện chưa khả dụng hoặc chưa đủ dữ liệu có căn cứ để trả lời. Hãy xem các mục trong hồ sơ hoặc chọn câu hỏi gợi ý.")}</p>}
      <small>{t(answer.source==="DATABASE_RETRIEVAL"?"Từ dữ liệu hệ thống":"Phân tích từ mô hình AI")}</small>
      {answer.references.length>0&&<details><summary>{t("Căn cứ dữ liệu")}</summary><ul>{answer.references.map((ref,index)=><li key={index}>{ref.href?<Link href={ref.href}>{ref.id}</Link>:ref.id}</li>)}</ul></details>}
    </div>}
  </div>;
}
