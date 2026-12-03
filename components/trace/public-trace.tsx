"use client";
import { UiText, useT } from "@/components/language-provider";
import Link from "next/link";
import { FarmPageFooter, FarmPageHeader } from "@/components/farm-page";
import { FarmChainMascot } from "@/components/mascot/farmchain-mascot";
import { Reveal } from "@/components/page-motion";
import { API_URL, formatDateTime } from "@/lib/api";
import { TraceShare } from "@/components/trace/trace-share";
import { TraceFeedback } from "@/components/trace/trace-feedback";

export type TraceData = {
  code: string;
  name: string;
  crop: string;
  status: string;
  statusLabel: string;
  quantityKg: number;
  packagedKg: number | null;
  harvestDate: string;
  organization: string;
  growingArea: { code: string; name: string; areaHectares: number };
  packaging?:{specification:string;unit_net_kg:string;unit_count:number;packaged_at:string;expiry_date:string|null}|null;
  growingSeasons?: Array<{id:string;areaId:string;startDate:string;endDate:string|null}>;
  cultivationLogs: Array<{ activity: string; detail: string; occurredAt: string }>;
  timeline: Array<{ type: string; title: string; actor: string; occurredAt: string }>;
  qa: { reason: string | null; reviewedAt: string | null };
  blockchain: { label: string };
  privacy: string;
  qrUrl?: string;
};

export function PublicTrace({ data, error }: { data: TraceData | null; error?: string }) {
  const uiText = useT();
  const approved = data?.status === "APPROVED";

  return (
    <main className="min-h-screen bg-canvas text-slate-950">
      <FarmPageHeader>
        <Link href="/trace" className="action-motion inline-flex min-h-10 items-center rounded-lg border border-farm-300 px-3 text-sm font-semibold hover:bg-farm-50"><UiText text={"Tra cứu mã lô"}/></Link>
      </FarmPageHeader>

      {!data ? (
        <div className="farm-dots mx-auto max-w-6xl px-4 py-12 sm:px-8">
          <h1 className="display-title hero-heading"><UiText text={"Truy xuất nguồn gốc"}/></h1>
          <p className="hero-caption mt-4 text-slate-700">{uiText(error)}</p>
          <Link href="/trace" className="hero-actions action-motion mt-6 inline-flex min-h-11 items-center rounded-lg bg-farm-700 px-4 font-semibold text-white hover:bg-farm-800"><UiText text={"Nhập mã khác"}/></Link>
        </div>
      ) : (
        <>
          <div className="mx-auto max-w-6xl px-4 pt-5 sm:px-8 sm:pt-8">
            <article className="grid items-start gap-4 rounded-lg border border-farm-200 bg-white p-4 sm:gap-6 sm:p-6 md:grid-cols-[minmax(0,1fr)_auto]">
              <div className="min-w-0">
                <p className="break-words text-sm font-semibold text-farm-800"><UiText text={"Mã lô "}/>{data.code}</p>
                <h1 className="workspace-title mt-1 break-words">{data.name}</h1>
                <p className="mt-2 break-words text-slate-700">{data.organization} · {data.growingArea.name}</p>
                <section className="mt-4 rounded-lg border border-farm-200 bg-farm-50 px-3 py-2.5 sm:px-4">
                  <h2 className="font-bold"><UiText text={"Kết quả kiểm duyệt: "}/>{uiText(data.statusLabel)}</h2>
                  {data.qa.reviewedAt && <p className="mt-1 text-sm text-slate-600"><time dateTime={data.qa.reviewedAt}>{formatDateTime(data.qa.reviewedAt, uiText.locale)}</time></p>}
                  {(data.qa.reason || !approved) && <p className="mt-2 max-w-prose break-words text-sm leading-relaxed text-slate-700">{data.qa.reason || uiText("Hồ sơ chưa đáp ứng điều kiện phê duyệt.")}</p>}
                </section>
                <section className="mt-4 border-t border-farm-200 pt-4">
                  <h2 className="text-lg font-bold"><UiText text={"Thông tin lô"}/></h2>
                  <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
                    <Fact label={uiText("Ngày thu hoạch")} value={data.harvestDate} />
                    {data.packagedKg !== null && <Fact label={uiText("Khối lượng đóng gói")} value={`${data.packagedKg} kg`} />}
                    <Fact label={uiText("Khối lượng dự kiến")} value={`${data.quantityKg} kg`} />
                    <Fact label={uiText("Nông sản")} value={data.crop} />
                    <Fact label={uiText("Mã vùng trồng")} value={data.growingArea.code} />
                    <Fact label={uiText("Diện tích vùng")} value={`${data.growingArea.areaHectares} ha`} />
                    {data.packaging&&<><Fact label={uiText("Quy cách")} value={data.packaging.specification}/><Fact label={uiText("Đơn vị đóng gói")} value={`${data.packaging.unit_count} × ${data.packaging.unit_net_kg} kg`}/><Fact label={uiText("Ngày đóng gói")} value={formatDateTime(data.packaging.packaged_at, uiText.locale)}/>{data.packaging.expiry_date&&<Fact label={uiText("Hạn sử dụng khai báo")} value={data.packaging.expiry_date}/>}</>}
                  </dl>
                  {data.growingSeasons?.map(s=><p key={s.id} className="mt-3 break-all text-xs text-slate-600"><UiText text={"Mùa vụ: "}/>{s.id} <UiText text={" · Bắt đầu "}/>{s.startDate}{s.endDate?uiText(` · Kết thúc ${s.endDate}`):""}</p>)}
                </section>
                <TraceShare code={data.code} />
                {data.qrUrl && (
                  <div className="mt-4 flex items-center gap-4 rounded-xl border border-farm-200 bg-white p-3">
                    <img src={`${API_URL}${data.qrUrl}`} alt={uiText(`Mã QR truy xuất lô ${data.code}`)} width={96} height={96} className="size-24 rounded-lg bg-white" />
                    
                  </div>
                )}
              </div>
              <FarmChainMascot state={approved ? "success" : "warning"} variant="buyer" size={108} draggable className="hero-art justify-self-end md:mr-3 md:mt-2" />
            </article>
          </div>
          <Reveal className="mx-auto max-w-6xl px-4 py-5 sm:px-8 sm:py-7">

          <div className="mt-5 grid items-start gap-5 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)]">
            <section data-reveal className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
              <h2 className="text-xl font-bold tracking-tight"><UiText text={"Nhật ký canh tác"}/></h2>
              {data.cultivationLogs.length ? (
                <ol className="mt-3 divide-y divide-slate-200">
                  {data.cultivationLogs.map((log) => (
                    <li data-reveal key={`${log.activity}-${log.occurredAt}`} className="ink-row row-motion py-3">
                      <p className="ink-row-title font-semibold">{uiText(log.activity)}</p>
                      <p className="mt-1 text-sm text-slate-700">{log.detail}</p>
                      <time dateTime={log.occurredAt} className="mt-1 block text-sm text-slate-600">{formatDateTime(log.occurredAt, uiText.locale)}</time>
                    </li>
                  ))}
                </ol>
              ) : <p className="mt-4 text-sm text-slate-700"><UiText text={"Chưa có nhật ký công khai."}/></p>}
            </section>

            <section data-reveal className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
              <h2 className="text-xl font-bold tracking-tight"><UiText text={"Hành trình sản phẩm"}/></h2>
              {data.timeline.length ? (
                <ol className="mt-5">
                  {data.timeline.map((event, index) => (
                    <li data-reveal key={`${event.type}-${event.occurredAt}`} className="trace-step relative flex gap-4 pb-5 last:pb-0">
                      <span aria-hidden="true" className="relative grid size-8 shrink-0 place-items-center rounded-lg bg-farm-700 text-sm font-semibold text-white">{index + 1}</span>
                      <div>
                        <p className="font-semibold">{event.title}</p>
                        <p className="mt-1 text-sm text-slate-700">{event.actor}</p>
                        <time dateTime={event.occurredAt} className="mt-1 block text-sm text-slate-600">{formatDateTime(event.occurredAt, uiText.locale)}</time>
                      </div>
                    </li>
                  ))}
                </ol>
              ) : <p className="mt-4 text-sm text-slate-700"><UiText text={"Chưa có sự kiện công khai."}/></p>}
            </section>
          </div>

          <details data-reveal className="group mt-5 rounded-2xl border border-slate-200 bg-white px-5 py-3 sm:px-6">
            <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 font-semibold">
              <UiText text={"Xác minh hồ sơ "}/><span aria-hidden="true" className="group-open:hidden">+</span>
              <span aria-hidden="true" className="hidden group-open:inline">−</span>
            </summary>
            <p className="detail-enter border-t border-slate-200 py-4 text-sm text-slate-700">{uiText(data.blockchain.label)}</p>
          </details>
          {approved && <TraceFeedback code={data.code} />}
          </Reveal>
        </>
      )}
      <div className="mx-auto max-w-[1500px] px-4 pb-4 sm:px-8">
        <FarmPageFooter>
          {data && <p className="max-w-lg text-sm text-farm-900">{data.privacy}</p>}
        </FarmPageFooter>
      </div>
    </main>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  const uiText = useT();
  return (
    <div className="min-w-0">
      <dt className="text-sm text-slate-600">{uiText(label)}</dt>
      <dd className="mt-1 break-words font-semibold">{value}</dd>
    </div>
  );
}
