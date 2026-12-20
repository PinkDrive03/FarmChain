"use client";
import { useT } from "@/components/language-provider";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { api, formatDateTime, hasWorkspaceRole } from "@/lib/api";
import { number, dateLabel } from "@/lib/farmer";
import { verificationLabel } from "@/lib/customer";
import {
  packerPages,
  inspectionLabels,
  packerLink,
  errorText,
  type PackerData,
  type PackerLot,
} from "@/lib/packer";
import { qLink } from "@/lib/quality";
import type { DashboardPage } from "@/lib/rbac";
import { useDashboard } from "./dashboard-context";
import { Field, Empty, PagedTable } from "./farmer-ui";
import { PackerForm } from "./packer-form";
import { PackerDetail, QrLabel } from "./packer-detail";

export function PackerWorkspace({ page }: { page: DashboardPage }) {
  const t = useT();
  const { data: dashboard, onRefresh } = useDashboard();
  const canPack=hasWorkspaceRole(dashboard.user,"PACKER");
  const canInspect=hasWorkspaceRole(dashboard.user,"QA");
  const params = useSearchParams(), router = useRouter(), pathname = usePathname();
  const [data, setData] = useState<PackerData | null>(null);
  const [error, setError] = useState(""), [notice, setNotice] = useState(""), [loading, setLoading] = useState(false);
  const [query, setQuery] = useState(""), [status, setStatus] = useState("");
  const generation = useRef(0);
  const load = useCallback(async (signal?: AbortSignal) => {
    const version = ++generation.current;
    setLoading(true);
    try {
      const result = await api<PackerData>("/api/packer/workspace", { signal, cache: "no-store" });
      if (!signal?.aborted && version === generation.current) { setData(result); setError(""); }
    } catch (e) { if (!signal?.aborted && version === generation.current) setError(errorText(e)); }
    finally { if (!signal?.aborted && version === generation.current) setLoading(false); }
  }, []);
  useEffect(() => {
    const c = new AbortController(); setData(null); void load(c.signal);
    const refresh = () => { if (!document.hidden) void load(c.signal); };
    const timer = setInterval(refresh, ["tong-quan","tiep-nhan-dong-goi"].includes(page)?5000:20000); window.addEventListener("focus", refresh);document.addEventListener("visibilitychange",refresh);
    return () => { c.abort(); generation.current++; clearInterval(timer); window.removeEventListener("focus", refresh);document.removeEventListener("visibilitychange",refresh); };
  }, [load, dashboard.user.id,page]);
  useEffect(() => { setQuery(""); setStatus(""); }, [page]);
  const lot = data?.lots.find(l => l.id === params.get("lot"));
  const action = params.get("action");
  function close() { const p = new URLSearchParams(params.toString()); p.delete("action"); router.replace(`${pathname}?${p}`, { scroll: false }); }
  async function saved(message: string, created?: string[]) {
    setNotice(message); await load(); void onRefresh();
    if (created?.length) router.replace(packerLink("kho-thanh-pham", created.length === 1 ? created[0] : undefined));
    else close();
  }
  const raw = data?.lots.filter(l => l.inCustody && l.inventoryType === "RAW" && l.status !== "HANDOVER_PENDING") ?? [];
  const finished = data?.lots.filter(l => l.inCustody && l.inventoryType === "FINISHED") ?? [];
  const pending = data?.lots.filter(l => l.status === "HANDOVER_PENDING") ?? [];
  const match = (l: PackerLot) => (!status || l.status === status || l.handover?.status === status) && [l.code, l.crop, ...l.origins.flatMap(o => [o.farmer, o.area, o.season, o.lotCode])].join(" ").toLocaleLowerCase().includes(query.trim().toLocaleLowerCase());
  const primary = !canPack ? null : page === "dong-goi" ? packerLink(page, undefined, "transform") : page === "tong-quan" ? packerLink("tiep-nhan-dong-goi") : null;
  return <div data-tour="workspace" className="farmer-workspace packer-workspace" data-page={page}>
    <header className="farmer-heading"><h1>{t(packerPages[page])}</h1><div className="farmer-actions"><button className="farm-button secondary" disabled={loading} onClick={() => void load()}>{t("Làm mới")}</button>{primary && !lot && <Link className="farm-button" href={primary}>{t(page === "dong-goi" ? "Tạo mẻ đóng gói" : "Kiểm tra bàn giao")}</Link>}</div></header>
    {error && <p role="alert" className="farm-message error">{t(error)}</p>}{notice && <p role="status" className="farm-message">{t(notice)}</p>}
    {!data ? <p role="status">{t("Đang tải…")}</p> : <>
      {page === "tong-quan" && <>
        <dl className="farm-metrics">{[
          ["Chờ tiếp nhận", pending.length, "tiep-nhan-dong-goi"],
          ["Nguyên liệu khả dụng", `${number(raw.filter(l=>l.inputQuality.status==="APPROVED").reduce((n, l) => n + l.availableKg, 0), t.locale)} kg`, "dong-goi"],
          ["Chờ kiểm định đầu vào", raw.filter(l=>l.inputQuality.status==="PENDING").length, "kiem-duyet"],
          ["Chờ kiểm định", finished.filter(l => ["PACKAGED", "QA_PENDING", "QA_REVIEWING", "QA_RETEST_PENDING", "QA_SUPPLEMENT"].includes(l.status)).length, "kho-thanh-pham"],
        ].map(([label, value, target]) => <div key={label}><dt><Link href={packerLink(String(target))}>{t(String(label))}</Link></dt><dd>{value}</dd></div>)}</dl>
        {raw.some(l=>l.inputQuality.status!=="APPROVED")&&<section className="farm-panel"><h2>{t("Nguyên liệu cần kiểm định")}</h2><PagedTable headers={[t("Mã lô"),t("Khối lượng"),t("Kết quả đầu vào"),t("Thao tác")]} empty={t("Chưa có hồ sơ.")} rows={raw.filter(l=>l.inputQuality.status!=="APPROVED").map(l=><tr key={l.id}><td>{l.code}</td><td>{number(l.availableKg,t.locale)} kg</td><td>{t(l.inputQuality.status==="REJECTED"?"Không đạt":"Chờ kiểm định")}</td><td><Link href={qLink("kiem-duyet",l.id,5,undefined,undefined,"INPUT")}>{t("Kiểm định đầu vào")}</Link></td></tr>)}/></section>}<section className="farm-panel"><h2>{t("Cần xử lý")}</h2><FinishedTable rows={finished.filter(l => ["PACKAGED", "QA_SUPPLEMENT", "REJECTED", "QUARANTINED", "RECALLED"].includes(l.status)).slice(0, 5)} page="kho-thanh-pham"/></section>
      </>}
      {page !== "tong-quan" && !lot && <div className="farm-filters"><Field label={t("Tìm lô / nguồn gốc")}><input value={query} onChange={e => setQuery(e.target.value)}/></Field><Field label={t("Trạng thái")}><select value={status} onChange={e => setStatus(e.target.value)}><option value="">{t("Tất cả")}</option>{Object.entries(inspectionLabels).map(([key, label]) => <option key={key} value={key}>{t(label)}</option>)}</select></Field></div>}
      {page === "tiep-nhan-dong-goi" && !lot && <PagedTable headers={[t("Mã bàn giao"), t("Nguồn gốc"), t("Dự kiến"), t("Trạng thái"), t("Thao tác")]} empty={t("Chưa có yêu cầu bàn giao.")} rows={data.lots.filter(l => l.handover && match(l)).map(l => <tr key={l.id}><td><Link href={packerLink(page, l.id)}>{l.code}</Link><small>{l.handover!.farmer}</small></td><td><Origins lot={l}/></td><td>{number(l.handover!.expectedKg, t.locale)} kg</td><td><PackerStatus status={l.status}/></td><td><Link className="farm-button secondary" href={packerLink(page, l.id)}>{t("Kiểm tra hồ sơ")}</Link></td></tr>)}/>}
      {page === "dong-goi" && !lot && <section className="farm-panel"><h2>{t("Nguyên liệu đã tiếp nhận")}</h2><InventoryTable rows={raw.filter(match)} page={page}/>{canPack&&<details className="workflow-advanced"><summary>{t("Tách / gộp nguyên liệu")}</summary><Link className="farm-button secondary" href={packerLink(page, undefined, "split")}>{t("Tách / gộp nguyên liệu")}</Link></details>}</section>}
      {page === "kho-thanh-pham" && !lot && <FinishedTable rows={finished.filter(match)} page={page}/>}
      {params.get("lot") && !lot && <p role="alert">{t("Lô không tồn tại hoặc không thuộc phạm vi cơ sở này.")}</p>}
      {lot && <>
        <section className="workflow-object-toolbar"><div><strong>{lot.code}</strong> · <PackerStatus status={lot.status}/><small>{t(verificationLabel(lot.blockchain.status))}</small><p>{t(lot.commercialEligible ? (lot.qr?"QR đã sẵn sàng. Tải tem hoặc ghi nhận xuất hàng.":"Bước tiếp theo: phát hành QR hoặc xuất hàng.") : lot.commercialReason)}</p></div><div className="farmer-actions">
          {canPack && lot.status === "HANDOVER_PENDING" && <><Link className="farm-button" href={packerLink(page, lot.id, "receive")}>{t("Tiếp nhận")}</Link><Link className="farm-button secondary" href={packerLink(page, lot.id, "reject")}>{t("Từ chối")}</Link></>}
          {canPack && lot.inputQuality.status === "APPROVED" && lot.inventoryType === "RAW" && lot.status === "RECEIVED" && lot.availableKg > 0 && <Link className="farm-button" href={packerLink("dong-goi", lot.id, "transform")}>{t("Đóng gói")}</Link>}
          {canPack && lot.kind === "FINISHED" && !lot.packingReleaseEligible && ["PACKAGED", "REJECTED", "QA_SUPPLEMENT"].includes(lot.status) && <Link className="farm-button" href={packerLink("kho-thanh-pham", lot.id, "submit")}>{t(lot.status === "PACKAGED" ? "Chuyển kiểm định" : "Bổ sung hồ sơ kiểm định")}</Link>}
          {canPack && lot.commercialEligible && lot.qr && lot.availableKg > 0 && <Link className="farm-button" href={packerLink(page, lot.id, "dispatch")}>{t("Xuất kho")}</Link>}
          {canInspect&&!lot.packingReleaseEligible&&lot.kind==="FINISHED"&&["QA_PENDING","QA_REVIEWING","QA_RETEST_PENDING"].includes(lot.status)&&<Link className="farm-button" href={qLink("kiem-duyet",lot.id,5,undefined,undefined,"FINISHED")}>{t(lot.status==="QA_REVIEWING"?"Hoàn tất kiểm định thành phẩm":"Tiếp nhận kiểm định thành phẩm")}</Link>}
          {lot.commercialEligible||lot.packingReleaseEligible?<a className="farm-button secondary" href="#lot-qr">{t(lot.qr?"Xem / tải QR":"Phát hành QR")}</a>:canPack&&lot.kind==="FINISHED"&&<button type="button" className="farm-button secondary" disabled title={t(lot.commercialReason)}>{t("Phát hành QR")}</button>}
          {canPack && lot.inventoryType === "RAW" && lot.status === "RECEIVED" && <details className="workflow-more"><summary>{t("Thao tác khác")}</summary><Link href={packerLink(page, lot.id, "classify")}>{t("Phân loại")}</Link><Link href={packerLink(page, lot.id, "adjust")}>{t("Điều chỉnh tồn")}</Link></details>}
        </div></section>
        {lot.inventoryType === "RAW" && lot.status === "RECEIVED" && <Link className="farm-button secondary" href={qLink("kiem-duyet",lot.id,0,undefined,undefined,"INPUT")}>{t("Kiểm định đầu vào")}</Link>}
        {lot.kind === "FINISHED" && canInspect && !["QA_PENDING","QA_REVIEWING","QA_RETEST_PENDING"].includes(lot.status) && <Link className="farm-button secondary" href={qLink("kiem-duyet",lot.id,0,undefined,undefined,"FINISHED")}>{t("Kiểm định thành phẩm")}</Link>}
        {(lot.commercialEligible || lot.packingReleaseEligible) && <QrLabel canIssue={canPack} lot={lot} onError={setError} onReload={load}/>}
        <PackerDetail readOnly={!canPack} key={`${lot.id}-${lot.version}`} lot={lot} data={data} page={page} onReload={load} onError={setError}/>
      </>}
      {page === "kho-thanh-pham" && <details className="farm-panel" open={params.get("view") === "history"}><summary>{t("Lịch sử xuất kho và hoạt động")}</summary><PagedTable headers={[t("Mã lô"), t("Đơn vị nhận"), t("Khối lượng"), t("Thời điểm")]} empty={t("Chưa có phiếu xuất kho.")} rows={data.dispatches.filter(d => !lot || d.lotId === lot.id).map(d => <tr key={d.id}><td>{d.code}</td><td>{d.recipient}</td><td>{number(d.kg, t.locale)} kg</td><td>{formatDateTime(d.date, t.locale)}</td></tr>)}/><PagedTable headers={[t("Thời gian"), t("Thao tác"), t("Nội dung")]} empty={t("Chưa có thao tác.")} rows={data.history.filter(h => !lot || h.recordId === lot.id).map(h => <tr key={h.id}><td>{formatDateTime(h.date, t.locale)}</td><td>{h.action}</td><td>{h.reason}</td></tr>)}/></details>}
      {canPack && action && ["receive", "reject", "classify", "adjust", "transform", "split", "submit", "dispatch"].includes(action) && <PackerForm key={`${action}-${lot?.id}`} action={action} lot={lot} data={data} onClose={close} onSaved={saved}/>}
    </>}
  </div>;
}

export function PackerStatus({ status }: { status: string }) {
  const uiText = useT();
  return (
    <span className={`farm-badge ${status.toLowerCase()}`}>
      {uiText(inspectionLabels[status] ?? status)}
    </span>
  );
}
export function Origins({ lot }: { lot: PackerLot }) {
  const uiText = useT();
  return (
    <div>
      {lot.origins.map((o) => (
        <small key={o.lotId}>
          <strong>{o.lotCode}</strong> · {o.farmer}
          <br />
          {o.area} · {o.season ?? uiText("Chưa có mùa vụ")} · {o.crop}
        </small>
      ))}
    </div>
  );
}
export function Chain({ lot }: { lot: PackerLot }) {
  const uiText = useT();
  return (
    <span className="farm-note">
      {lot.blockchain.status}
      <small>
        {lot.blockchain.confirmed}/{lot.blockchain.total} {uiText(" sự kiện xác nhận ")}</small>
    </span>
  );
}
function InventoryTable({ rows, page }: { rows: PackerLot[]; page: string }) {
  const uiText = useT();
  const {data:dashboard}=useDashboard();
  const canPack=hasWorkspaceRole(dashboard.user,"PACKER");
  return (
    <PagedTable
      headers={[
        uiText("Lô / nguồn"),
        uiText("Ngày nhập / tạo"),
        uiText("Ban đầu"),
        uiText("Khả dụng"),
        uiText("Đã dùng"),
        uiText("Vị trí / phân hạng"),
        uiText("Trạng thái"),
        uiText("Thao tác"),
      ]}
      rows={rows.map((l) => (
        <tr key={l.id}>
          <td>
            <Link href={packerLink(page, l.id)}>{l.code}</Link>
            <Origins lot={l} />
          </td>
          <td>{formatDateTime(l.receivedAt, uiText.locale)}</td>
          <td>{number(l.initialKg, uiText.locale)} kg</td>
          <td>{number(l.availableKg, uiText.locale)} kg</td>
          <td>
            {number(l.usedKg, uiText.locale)} kg
            <small>{uiText("Điều chỉnh ")}{number(l.adjustmentKg, uiText.locale)} kg</small>
          </td>
          <td>
            {l.location ?? uiText("Chưa khai báo")}
            <small>{l.grade ?? uiText("Chưa phân loại")}</small>
          </td>
          <td>
            <PackerStatus status={l.status} />
            {l.inventoryType==="RAW"&&<small>{uiText(l.inputQuality.status==="APPROVED"?"Đạt kiểm định đầu vào":l.inputQuality.status==="REJECTED"?"Không đạt kiểm định đầu vào":"Chờ kiểm định đầu vào")}</small>}
          </td>
          <td>
            <Link href={packerLink(page, l.id)}>{uiText("Hồ sơ & phả hệ")}</Link>
            {l.status === "RECEIVED" && canPack && l.inputQuality.status === "APPROVED" && (
              <div className="farmer-actions">
                {l.availableKg > 0 && (
                  <Link
                    className="farm-button"
                    href={packerLink("dong-goi", l.id, "transform")}
                  >
                    {uiText("Đóng gói ")}</Link>
                )}

              </div>
            )}
          </td>
        </tr>
      ))}
      empty={uiText("Chưa có nguyên liệu phù hợp. Xác nhận tiếp nhận bàn giao để nhập kho.")}
    />
  );
}
function FinishedTable({ rows, page }: { rows: PackerLot[]; page: string }) {
  const uiText = useT();
  const {data:dashboard}=useDashboard();
  const canPack=hasWorkspaceRole(dashboard.user,"PACKER");
  return (
    <PagedTable
      headers={[
        uiText("Thành phẩm / nguồn"),
        uiText("Quy cách"),
        uiText("Khả dụng"),
        uiText("Kiểm định"),
        uiText("Điều kiện xuất"),
        uiText("Bước tiếp theo"),
      ]}
      rows={rows.map((l) => (
        <tr key={l.id}>
          <td>
            <Link href={packerLink(page, l.id)}>{l.code}</Link>
            <Origins lot={l} />
          </td>
          <td>
            {l.packaging?.specification ?? uiText("Quy trình cũ")}
            <small>
              {l.packaging &&
                uiText(`${l.packaging.unit_count} đơn vị × ${number(Number(l.packaging.unit_net_kg), uiText.locale)} kg`)}
            </small>
            <small>
              {l.packaging?.expiry_date
                ? uiText(`Hạn dùng ${dateLabel(l.packaging.expiry_date, uiText.locale)}`)
                : uiText("Chưa khai báo hạn dùng")}
            </small>
          </td>
          <td>
            {number(l.availableKg, uiText.locale)} kg<small>{l.location}</small>
          </td>
          <td>
            <PackerStatus status={l.status} />
            {l.inventoryType==="RAW"&&<small>{uiText(l.inputQuality.status==="APPROVED"?"Đạt kiểm định đầu vào":l.inputQuality.status==="REJECTED"?"Không đạt kiểm định đầu vào":"Chờ kiểm định đầu vào")}</small>}
          </td>
          <td>{uiText(l.commercialReason)}</td>
          <td>
            <Link href={packerLink(page, l.id)}>{uiText("Hồ sơ & phả hệ")}</Link>
            {canPack && l.kind === "FINISHED" && !l.packingReleaseEligible &&
              ["PACKAGED", "REJECTED", "QA_SUPPLEMENT"].includes(l.status) && (
                <Link
                  className="farm-button"
                  href={packerLink("kho-thanh-pham", l.id, "submit")}
                >
                  {l.status === "PACKAGED" ? uiText("Chuyển kiểm định") : uiText("Bổ sung hồ sơ kiểm định")}
                </Link>
              )}
            {(l.commercialEligible || l.packingReleaseEligible) && (
              <div className="farmer-actions">
                <Link href={packerLink("qr-xuat-kho", l.id)}>{uiText("Xem QR")}</Link>
                {canPack && l.availableKg > 0 && l.qr && (
                  <Link
                    className="farm-button"
                    href={packerLink("qr-xuat-kho", l.id, "dispatch")}
                  >
                    {uiText("Xuất kho ")}</Link>
                )}
              </div>
            )}
          </td>
        </tr>
      ))}
      empty={uiText("Chưa có thành phẩm phù hợp. Tạo mẻ đóng gói từ kho nguyên liệu trước.")}
    />
  );
}
