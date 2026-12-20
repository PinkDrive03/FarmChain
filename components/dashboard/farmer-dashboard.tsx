"use client";
import { useT } from "@/components/language-provider";

import Link from "next/link";
import { auditAction, auditEntity, auditReason } from "@/lib/audit-labels";
import {translateUi,type UiLocale} from "@/lib/i18n";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, API_URL, formatDateTime } from "@/lib/api";
import {
  activityLabels,
  stateLabels,
  seasonHref,
  number,
  dateLabel,
  type FarmerData,
  type Season,
} from "@/lib/farmer";
import type { DashboardPage } from "@/lib/rbac";
import { useDashboard } from "./dashboard-context";
import { GrowingAreaPanel } from "./growing-area-panel";
import { FarmerForm } from "./farmer-form";
import { FarmingCalendar } from "./farmer-calendar";
import { Field, Empty, Badge, PagedTable } from "./farmer-ui";
import { FarmerAppHome } from "./farmer-app-home";
import { SeasonCards, HarvestCards } from "./farmer-app-lists";
import { ChevronDown, RefreshCw, SlidersHorizontal } from "lucide-react";
import { EvidenceUpload, LotEvidence } from "./farmer-evidence";

const titles: Record<string, string> = {
  "tong-quan": "Tổng quan nông hộ",
  "vung-trong": "Vùng trồng",
  "mua-vu": "Mùa vụ",
  "lo-nong-san": "Thu hoạch",
  "ban-giao": "Bàn giao",
  "canh-bao-ai": "Cảnh báo AI",
  "nhat-ky": "Lịch sử hoạt động",
};
export function FarmerDashboard({ page }: { page: DashboardPage }) {
  const uiText = useT();
  const { data: dashboard, onRefresh } = useDashboard();
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const [data, setData] = useState<FarmerData | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState("");
  const [areaFilter, setAreaFilter] = useState(params.get("area") ?? "");
  const [cropFilter, setCropFilter] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const requestVersion = useRef(0);
  const filtersRef = useRef<HTMLDetailsElement>(null);
  function closeFilters() {
    if (filtersRef.current) {
      filtersRef.current.open = false;
      filtersRef.current.querySelector("summary")?.focus();
    }
  }
  const accountId = dashboard.user.id;
  const load = useCallback(async (signal?: AbortSignal) => {
    const version = ++requestVersion.current;
    setLoading(true);
    try {
      const result = await api<FarmerData>("/api/farmer/workspace", { signal });
      if (version === requestVersion.current && !signal?.aborted) {
        setData(result);
        setError("");
      }
    } catch (e) {
      if (!signal?.aborted && version === requestVersion.current)
        setError(message(e));
    } finally {
      if (!signal?.aborted && version === requestVersion.current)
        setLoading(false);
    }
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    void load(controller.signal);
    const refresh = () => {
      if (document.visibilityState === "visible") void load(controller.signal);
    };
    const timer = window.setInterval(refresh, 20000);
    window.addEventListener("focus", refresh);
    return () => {
      controller.abort();
      ++requestVersion.current;
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
    };
  }, [load, accountId]);
  useEffect(() => {
    setAreaFilter(params.get("area") ?? "");
  }, [params]);
  useEffect(() => {
    setQuery("");
    setStateFilter("");
    setCropFilter("");
    setFromDate("");
    setToDate("");
  }, [page]);
  const season = data?.seasons.find((s) => s.id === params.get("season"));
  const selectedLot = data?.lots.find((l) => l.id === params.get("lot"));
  const task = data?.tasks.find((t) => t.id === params.get("task"));
  const action = params.get("action");
  const isForm = [
    "create",
    "edit",
    "log",
    "harvest",
    "task",
    "handover",
  ].includes(action ?? "");
  function closeForm() {
    const p = new URLSearchParams(params.toString());
    for (const key of ["action", "type", "task", "day"]) p.delete(key);
    router.replace(`${pathname}?${p}`, { scroll: false });
  }
  async function saved(text: string,lotId?:string) {
    setNotice(text);
    if(!lotId)closeForm();
    await load();
    onRefresh();
    if(lotId)router.replace(`/dashboard/lo-nong-san?lot=${encodeURIComponent(lotId)}`,{scroll:false});
  }
  const normalized = query.trim().toLocaleLowerCase("vi");
  const match = (...values: (string | null)[]) =>
    values.join(" ").toLocaleLowerCase("vi").includes(normalized);
  const seasons =
    data?.seasons.filter(
      (s) =>
        (!areaFilter || s.areaId === areaFilter) &&
        (!cropFilter || s.crop === cropFilter) &&
        (!stateFilter || s.status === stateFilter) &&
        (!fromDate || (s.endDate ?? "9999") >= fromDate) &&
        (!toDate || s.startDate <= toDate) &&
        match(s.name, s.crop, s.variety, s.area),
    ) ?? [];
  const lots =
    data?.lots.filter(
      (l) =>
        (!areaFilter || l.areaId === areaFilter) &&
        match(l.code, l.crop, l.area, l.quality),
    ) ?? [];
  const mainLink =
    page === "lo-nong-san" || page === "ban-giao"
      ? "/dashboard/lo-nong-san?action=harvest"
      : page === "mua-vu"
        ? `/dashboard/mua-vu?${new URLSearchParams({ action: "create", ...(areaFilter ? { area: areaFilter } : {}) })}`
        : "/dashboard/vung-trong";
  return (
    <div className="farmer-workspace" data-page={page} data-tour="workspace">
      {page !== "tong-quan" && <header className="farmer-heading">
        <div>
          <nav aria-label={uiText("Đường dẫn")}>
            <Link href="/dashboard/tong-quan">{uiText("Nông hộ")}</Link> / {uiText(titles[page])}
            {season && <> / {season.name}</>}
          </nav>
          <h1>{uiText(titles[page])}</h1>
        </div>
        <div className="farmer-actions">
          <button
            className="farm-button secondary app-refresh-button"
            aria-label={uiText("Làm mới")}
            onClick={() => void load()}
            disabled={loading}
          >
            <RefreshCw size={18}/><span className="sr-only">{loading ? uiText("Đang tải…") : uiText("Làm mới")}</span>
          </button>
          {page !== "vung-trong" && page !== "nhat-ky" && !season && !selectedLot && (
            <Link className="farm-button" href={mainLink}>
              {page === "mua-vu"
                ? uiText("Tạo mùa vụ")
                : page === "lo-nong-san"
                  ? uiText("Ghi nhận thu hoạch")
                  : page === "ban-giao"
                    ? uiText("Chọn mùa vụ / lô")
                    : uiText("Quản lý vùng trồng")}
            </Link>
          )}
        </div>
      </header>}
      {error && (
        <p role="alert" className="farm-message error">
          {uiText(error)}
        </p>
      )}
      {notice && (
        <p role="status" className="farm-message">
          {uiText(notice)}
        </p>
      )}
      {!data ? (
        <section className="farm-panel" role="status">
          {uiText(error
            ? "Chưa tải được dữ liệu. Chọn Làm mới để thử lại."
            : "Đang tải dữ liệu nông hộ…")}
        </section>
      ) : (
        <>
          {page === "tong-quan" && <FarmerAppHome data={data} name={dashboard.user.fullName}/>}
          {page === "vung-trong" && (
            <GrowingAreaPanel
              areas={data.areas}
              entries={data.activities.map((a) => ({
                id: a.id,
                areaId: a.areaId,
                activity: activityLabels[a.type] ?? a.type,
                detail: a.detail,
                occurredAt: a.occurredAt,
                locked: a.locked,
              }))}
              role="FARMER"
              farmerData={data}
              onSaved={() => void load()}
            />
          )}
          {page === "mua-vu" && (
            <>
              {params.get("season") && !season && (
                <p role="alert" className="farm-message error">
                  {uiText("Mùa vụ không tồn tại hoặc không thuộc đơn vị của bạn. ")}</p>
              )}
              {!season && (
                <>
                  <div className="farm-filters app-season-search">
                    <Field label={uiText("Tìm mùa vụ")}>
                      <input
                        placeholder={uiText("Tên mùa vụ, cây, giống…")}
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                      />
                    </Field>
                    <details ref={filtersRef} className="app-filters"><summary><SlidersHorizontal size={18}/>{uiText("Bộ lọc")}<span className="app-filter-count">{[areaFilter,cropFilter,stateFilter,fromDate,toDate].filter(Boolean).length||""}</span></summary><div className="app-filter-fields">
                    <Field label={uiText("Vùng trồng")}>
                      <select
                        value={areaFilter}
                        onChange={(e) => setAreaFilter(e.target.value)}
                      >
                        <option value="">{uiText("Tất cả vùng")}</option>
                        {data.areas.map((a) => (
                          <option value={a.id} key={a.id}>
                            {a.name}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Field label={uiText("Cây trồng")}>
                      <select
                        value={cropFilter}
                        onChange={(e) => setCropFilter(e.target.value)}
                      >
                        <option value="">{uiText("Tất cả cây")}</option>
                        {[...new Set(data.seasons.map((s) => s.crop))].map(
                          (c) => (
                            <option key={c}>{c}</option>
                          ),
                        )}
                      </select>
                    </Field>
                    <Field label={uiText("Trạng thái")}>
                      <select
                        value={stateFilter}
                        onChange={(e) => setStateFilter(e.target.value)}
                      >
                        <option value="">{uiText("Tất cả trạng thái")}</option>
                        {["PLANNED", "ACTIVE", "COMPLETED", "CANCELLED"].map(
                          (s) => (
                            <option key={s} value={s}>
                              {uiText(stateLabels[s])}
                            </option>
                          ),
                        )}
                      </select>
                    </Field>
                    <Field label={uiText("Từ ngày")}>
                      <input
                        type="date"
                        value={fromDate}
                        onChange={(e) => setFromDate(e.target.value)}
                      />
                    </Field>
                    <Field label={uiText("Đến ngày")}>
                      <input
                        type="date"
                        value={toDate}
                        onChange={(e) => setToDate(e.target.value)}
                      />
                    </Field>
                    <div className="app-filter-actions"><button className="farm-button" onClick={closeFilters}>{uiText("Xong")}</button>{[areaFilter,cropFilter,stateFilter,fromDate,toDate].some(Boolean)&&<button className="farm-button secondary" onClick={()=>{setAreaFilter("");setCropFilter("");setStateFilter("");setFromDate("");setToDate("");closeFilters();}}>{uiText("Xóa bộ lọc")}</button>}</div></div></details>
                  </div>
                  <SeasonCards items={seasons} empty={uiText(data.areas.length ? "Chưa có mùa vụ phù hợp." : "Tạo vùng trồng để bắt đầu mùa vụ.")}/>
                </>
              )}
              {season && (
                <SeasonDetail
                  key={season.id}
                  season={season}
                  data={data}
                  onReload={load}
                  setError={setError}
                />
              )}
            </>
          )}
          {(page === "lo-nong-san" || page === "ban-giao" || page === "nhat-ky") && (
            <>
              {!selectedLot && page !== "nhat-ky" && <div className="farm-filters app-season-search">
                <Field label={uiText("Tìm lô / giao dịch")}>
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={uiText("Mã lô, cây trồng, cơ sở…")}
                  />
                </Field>
                <details ref={filtersRef} className="app-filters"><summary><SlidersHorizontal size={18}/>{uiText("Bộ lọc")}<span className="app-filter-count">{areaFilter ? "1" : ""}</span></summary><div className="app-filter-fields"><Field label={uiText("Vùng trồng")}>
                  <select
                    value={areaFilter}
                    onChange={(e) => setAreaFilter(e.target.value)}
                  >
                    <option value="">{uiText("Tất cả vùng")}</option>
                    {data.areas.map((a) => (
                      <option value={a.id} key={a.id}>
                        {a.name}
                      </option>
                    ))}
                  </select>
                </Field><div className="app-filter-actions"><button className="farm-button" onClick={closeFilters}>{uiText("Xong")}</button>{areaFilter&&<button className="farm-button secondary" onClick={()=>{setAreaFilter("");closeFilters();}}>{uiText("Xóa bộ lọc")}</button>}</div></div></details>
              </div>}
              {page !== "nhat-ky" && <section className="app-harvest-section">
                {selectedLot && <Link href="/dashboard/lo-nong-san">{uiText("Xem tất cả lô")}</Link>}
                <h2 className="sr-only">
                  {page === "ban-giao"
                    ? uiText("Chọn lô để bàn giao")
                    : uiText("Lô thu hoạch")}
                </h2>

                <HarvestCards items={selectedLot ? [selectedLot] : lots} empty={uiText("Chưa có lô thu hoạch.")}/>
              </section>}
              {selectedLot && (
                <LotEvidence key={selectedLot.id} lotId={selectedLot.id} />
              )}
              <details id="handover-history" data-tour="farmer-handovers" className="farm-panel app-secondary-details" open>
                <summary>
                  {uiText("Lịch sử bàn giao ")}{selectedLot && `· ${selectedLot.code}`}
                </summary>
                {selectedLot && (
                  <Link href="/dashboard/lo-nong-san">{uiText("Xem tất cả giao dịch")}</Link>
                )}
                <PagedTable
                  headers={[
                    uiText("Mã bàn giao"),
                    uiText("Cơ sở"),
                    uiText("Ngày gửi"),
                    uiText("Đề nghị"),
                    uiText("Thực nhận"),
                    uiText("Trạng thái"),
                    uiText("Ghi chú"),
                  ]}
                  rows={data.handovers
                    .filter(
                      (h) =>
                        (!selectedLot || h.sourceLotId === selectedLot.id) &&
                        (!areaFilter ||
                          data.lots.find((l) => l.id === h.sourceLotId)
                            ?.areaId === areaFilter) &&
                        match(h.code, h.packer, h.note),
                    )
                    .map((h) => (
                      <tr key={h.id}>
                        <td><Link href={`/dashboard/lo-nong-san?lot=${h.sourceLotId}`}>{h.code}</Link></td>
                        <td>{h.packer}</td>
                        <td>{formatDateTime(h.date, uiText.locale)}</td>
                        <td>{number(h.quantityKg, uiText.locale)} kg</td>
                        <td>
                          {h.receivedKg === null
                            ? uiText("Chưa nhận")
                            : `${number(h.receivedKg, uiText.locale)} kg`}
                          {Boolean(h.returnedKg)&&<small>{uiText("Không tiếp nhận / trả lại ")}{number(h.returnedKg!, uiText.locale)} kg</small>}
                        </td>
                        <td>
                          <Badge status={h.status} />
                          <small>{uiText(h.lotStatus)}</small>
                        </td>
                        <td>{h.note}</td>
                      </tr>
                    ))}
                  empty={uiText("Chưa có giao dịch. Chọn Tạo bàn giao ở lô còn khối lượng phía trên.")}
                />
              </details>
            </>
          )}
          {page === "mua-vu" && !season && params.get("view") === "alerts" && (
            <section className="farm-panel">
              <h2>{uiText("Kiểm tra theo dữ liệu thực tế")}</h2>

              <button className="farm-button secondary" onClick={()=>window.dispatchEvent(new Event("farmchain:open-assistant"))}>{uiText("Xem nhắc việc trong Mầm Mơ")}</button>
            </section>
          )}
          {(page === "nhat-ky" || (page === "mua-vu" && !season)) && (
            <section className="farm-panel">
              {page === "nhat-ky" && <><h2>{uiText("Lịch sử nông hộ")}</h2><p>{uiText("Các lần thu hoạch, bàn giao và công việc đã ghi nhận.")}</p><Link className="farm-button secondary" href="/dashboard/lo-nong-san#handover-history">{uiText("Xem lịch sử bàn giao")}</Link></>}
              <details open={page === "nhat-ky" || params.get("view") === "history"}><summary>{uiText("Lịch sử thao tác hệ thống")}</summary>
              <p>{data.historyLimit} {uiText(" thao tác gần nhất.")}</p>
              <Field label={uiText("Tìm thao tác")}>
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder={uiText("Thao tác, hồ sơ, nội dung…")}
                />
              </Field>
              <PagedTable
                headers={[
                  uiText("Thời gian"),
                  uiText("Thao tác"),
                  uiText("Loại hồ sơ"),
                  uiText("Mã hồ sơ"),
                  uiText("Nội dung"),
                ]}
                rows={data.history
                  .filter((h) =>
                    match(h.action, auditAction(h.action), h.entity, auditEntity(h.entity), h.recordId, h.reason, auditReason(h.reason)),
                  )
                  .map((h) => (
                    <tr key={h.id}>
                      <td>{formatDateTime(h.occurredAt, uiText.locale)}</td>
                      <td>{uiText(auditAction(h.action))}</td>
                      <td>{uiText(auditEntity(h.entity))}</td>
                      <td className="farm-code">{h.recordId}</td>
                      <td>{uiText(auditReason(h.reason))}</td>
                    </tr>
                  ))}
                empty={uiText("Chưa có thao tác trong đơn vị.")}
              /></details>
            </section>
          )}
          {action==="harvest"&&!season&&<section className="farm-panel" data-tour="harvest-season-picker"><h2>{uiText("Chọn mùa vụ để thu hoạch")}</h2>{data.seasons.filter(s=>s.status==="ACTIVE").map(s=><p key={s.id}><Link className="farm-button" href={seasonHref(s.id,"harvest")}>{s.area} · {s.crop} · {s.name}</Link></p>)}{!data.seasons.some(s=>s.status==="ACTIVE")&&<Empty>{uiText("Chưa có mùa vụ đang canh tác.")}</Empty>}</section>}
          {isForm && !(action==="harvest"&&!season) && (
            <FarmerForm
              key={`${action}-${season?.id}-${selectedLot?.id}-${task?.id}`}
              action={action!}
              data={data}
              season={season}
              lot={selectedLot}
              task={task}
              areaId={params.get("area") ?? undefined}
              activityType={params.get("type") ?? task?.type ?? "IRRIGATION"}
              day={params.get("day") ?? undefined}
              onClose={closeForm}
              onSaved={saved}
            />
          )}
        </>
      )}
    </div>
  );
}

function SeasonDetail({
  season: s,
  data,
  onReload,
  setError,
}: {
  season: Season;
  data: FarmerData;
  onReload: () => Promise<void>;
  setError: (s: string) => void;
}) {
  const uiText = useT();
  const [view, setView] = useState("timeline");
  const [visibleActivities, setVisibleActivities] = useState(6);
  const [analysis, setAnalysis] = useState<{
    answer?: string;
    reason?: string;
    source?: string;
    status?: string;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const activities = data.activities.filter((a) => a.seasonId === s.id);
  async function summarize() {
    setBusy(true);
    try {
      const r = await api<{ analysis: NonNullable<typeof analysis> }>(
        `/api/farmer/seasons/${s.id}/summary`,
        { method: "POST", body: "{}" },
      );
      setAnalysis(r.analysis);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <section className="farm-panel">
        <div className="farm-row">
          <div>
            <Link href="/dashboard/mua-vu">{uiText("← Danh sách mùa vụ")}</Link>
            <h2>{s.name}</h2>
            <p>
              {s.area} · {s.crop} · {s.variety ?? uiText("Chưa khai báo giống")}
            </p>
          </div>
          <div className="farmer-actions">
            <Badge status={s.status} />
            {["ACTIVE", "PLANNED"].includes(s.status) && (
              <Link
                className="farm-button secondary"
                href={seasonHref(s.id, "edit")}
              >
                {uiText("Cập nhật mùa vụ ")}</Link>
            )}
            {s.status === "ACTIVE" && (
              <Link className="farm-button" data-tour="farmer-harvest" href={seasonHref(s.id,"harvest")}>{uiText("Thu hoạch")}</Link>
            )}
            {s.status === "ACTIVE" && (
              <Link className="farm-button" href={seasonHref(s.id, "log")}>
                {uiText("Ghi nhật ký")}</Link>
            )}
          </div>
        </div>
<details className="app-season-metadata"><summary>{uiText("Thông tin mùa vụ")}</summary>
        <dl className="farm-metrics">
          {[
            [uiText("Diện tích thực tế"), `${number(s.actualAreaHa, uiText.locale)} ha`],
            [uiText("Ngày gieo / bắt đầu"), dateLabel(s.startDate, uiText.locale)],
            [uiText("Dự kiến thu hoạch"), dateLabel(s.expectedHarvestDate, uiText.locale)],
            [
              uiText("Sản lượng dự kiến"),
              s.expectedYieldKg === null
                ? uiText("Chưa khai báo")
                : `${number(s.expectedYieldKg, uiText.locale)} kg`,
            ],
            [
              uiText("Đã thu hoạch"),
              uiText(`${number(s.harvestedKg, uiText.locale)} kg / ${s.harvestCount} đợt`),
            ],
          ].map(([label, value]) => (
            <div key={label}>
              <dt>{uiText(label)}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
</details>
        {s.status !== "ACTIVE" && <p>{uiText(s.status === "PLANNED" ? "Mùa vụ chưa bắt đầu." : "Mùa vụ đã đóng.")}</p>}

      </section>
      <details data-tour="farmer-summary" className="farm-panel"><summary>{uiText("Tổng hợp mùa vụ")}</summary>
        <div className="farm-row">
          <button
            className="farm-button secondary"
            onClick={summarize}
            disabled={busy}
          >
            {busy ? uiText("Đang tổng hợp…") : uiText("Tổng hợp bằng AI")}
          </button>
        </div>
        <button className="farm-button secondary" onClick={()=>window.dispatchEvent(new Event("farmchain:open-assistant"))}>{uiText("Xem nhắc việc trong Mầm Mơ")}</button>
        {analysis && (
          <div className="farm-message">
            <strong>
              {analysis.answer
                ? uiText("Tổng hợp từ mô hình AI")
                : uiText("Trạng thái mô hình AI")}
            </strong>
            <p>{uiText(analysis.answer ?? analysis.reason)}</p>
            <small>
              {uiText("Nguồn: ")}{analysis.source}
            </small>
          </div>
        )}
      </details>
      <details data-tour="farmer-calendar" className="farm-panel"><summary>{uiText("Lịch canh tác")}</summary><FarmingCalendar
        season={s}
        tasks={data.tasks.filter((t) => t.seasonId === s.id)}
        onReload={onReload}
        setError={setError}
      /></details>
      <section data-tour="farmer-journal" className="farm-panel app-activity-panel">
        <div className="farm-row app-activity-heading">
          <h2>{uiText("Nhật ký")} <span className="app-count">{activities.length}</span></h2>
          <div className="farmer-actions app-view-switch" role="group" aria-label={uiText("Cách xem nhật ký")}>
            <button
              className={`farm-button ${view === "timeline" ? "" : "secondary"}`}
              aria-pressed={view === "timeline"}
              onClick={() => setView("timeline")}
            >
              {uiText("Danh sách")}</button>
            <button
              className={`farm-button ${view === "table" ? "" : "secondary"}`}
              aria-pressed={view === "table"}
              onClick={() => setView("table")}
            >
              {uiText("Bảng")}</button>
          </div>
        </div>
        {view === "timeline" ? (
          <><ol className="farm-timeline app-activity-list">
            {activities.slice(0, visibleActivities).map((a) => (
              <li key={a.id}>
                <details className="app-activity-entry"><summary><strong>{uiText(activityLabels[a.type] ?? a.type)}</strong><time dateTime={a.occurredAt}>{formatDateTime(a.occurredAt, uiText.locale)}</time><ChevronDown size={17}/></summary><div className="app-activity-body">
                <p>{a.detail}</p>
                <p>{activityDescription(a.data, uiText.locale)}</p>
                <small>{a.locked ? uiText("Đã khóa sau bàn giao") : uiText("Đã lưu")}</small>
                <div className="farmer-actions">
                  {a.files.map((f) => (
                    <a
                      key={f.id}
                      href={API_URL + f.url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      {f.mimeType?.startsWith("image/")&&<img className="evidence-saved-image" src={API_URL+f.url} alt={uiText("Ảnh minh chứng")} loading="lazy"/>}
                      {f.name}
                    </a>
                  ))}
                </div>
                {!a.locked && (
                  <details>
                    <summary className="farm-note">{uiText("Thêm ảnh minh chứng")}</summary>
                    <EvidenceUpload
                      path={`/api/farmer/activities/${a.id}/files`}
                      onSaved={() => void onReload()}
                    />
                  </details>
                )}
                </div></details>
              </li>
            ))}
            {!activities.length && (
              <Empty>
                {uiText("Chưa có nhật ký.")}</Empty>
            )}
          </ol>{activities.length > visibleActivities && <button className="app-load-more" onClick={()=>setVisibleActivities(count=>count+6)}>{uiText("Xem thêm")}</button>}</>
        ) : (
          <PagedTable
            headers={[uiText("Ngày giờ"), uiText("Hoạt động"), uiText("Dữ liệu"), uiText("Ghi chú"), uiText("Hồ sơ")]}
            rows={activities.map((a) => (
              <tr key={a.id}>
                <td>{formatDateTime(a.occurredAt, uiText.locale)}</td>
                <td>{uiText(activityLabels[a.type] ?? a.type)}</td>
                <td>{activityDescription(a.data, uiText.locale)}</td>
                <td>{a.detail}</td>
                <td>{a.locked ? uiText("Đã khóa") : uiText("Đã lưu")}</td>
              </tr>
            ))}
            empty={uiText("Chưa ghi nhận canh tác.")}
          />
        )}
      </section>
      <section className="farm-panel">
        <h2>{uiText("Các đợt thu hoạch")}</h2>
        <PagedTable
          headers={[uiText("Lô thu hoạch"), uiText("Ngày"), uiText("Sản lượng"), uiText("Còn lại"), uiText("Thao tác")]}
          rows={data.lots
            .filter((l) => l.seasonId === s.id)
            .map((l) => (
              <tr key={l.id}>
                <td>{l.code}</td>
                <td>{dateLabel(l.harvestDate, uiText.locale)}</td>
                <td>{number(l.originalKg, uiText.locale)} kg</td>
                <td>{number(l.remainingKg, uiText.locale)} kg</td>
                <td>
                  <Link href={`/dashboard/lo-nong-san?lot=${l.id}`}>
                    {uiText("Bàn giao / giao dịch → ")}</Link>
                </td>
              </tr>
            ))}
          empty={uiText("Chưa có lô thu hoạch.")}
        />
      </section>
    </>
  );
}

const dataLabels: Record<string, string> = {
  amount: "Lượng",
  unit: "Đơn vị",
  area_ha: "Diện tích (ha)",
  method: "Phương pháp",
  product: "Sản phẩm",
  active_ingredient: "Hoạt chất",
  withdrawal_days: "Cách ly (ngày)",
  withdrawal_source: "Nguồn cách ly",
  pest: "Sâu bệnh",
  severity: "Mức độ",
  action: "Xử lý",
  quality: "Phân loại",
};
function activityDescription(data: Record<string, string | number>, locale: UiLocale) {
  return Object.entries(data)
    .filter(([k]) => k in dataLabels)
    .map(
      ([k, v]) => `${translateUi(dataLabels[k], locale)}: ${typeof v === "number" ? number(v, locale) : v}`,
    )
    .join(" · ");
}
function message(e: unknown) {
  return e instanceof Error ? e.message : "Không hoàn tất được thao tác.";
}
