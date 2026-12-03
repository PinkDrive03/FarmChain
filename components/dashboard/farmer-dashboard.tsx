"use client";
import { useT } from "@/components/language-provider";

import Link from "next/link";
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
import { FarmingCalendar, TaskList } from "./farmer-calendar";
import { Field, Empty, Badge, Insights, PagedTable } from "./farmer-ui";
import { EvidenceUpload, LotEvidence } from "./farmer-evidence";

const titles: Record<string, string> = {
  "tong-quan": "Tổng quan nông hộ",
  "vung-trong": "Vùng trồng",
  "mua-vu": "Mùa vụ & canh tác",
  "lo-nong-san": "Lô thu hoạch",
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
  async function saved(text: string) {
    setNotice(text);
    closeForm();
    await load();
    onRefresh();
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
      ? "/dashboard/mua-vu"
      : page === "mua-vu"
        ? `/dashboard/mua-vu?${new URLSearchParams({ action: "create", ...(areaFilter ? { area: areaFilter } : {}) })}`
        : "/dashboard/vung-trong";
  return (
    <div className="farmer-workspace">
      <header className="farmer-heading">
        <div>
          <nav aria-label={uiText("Đường dẫn")}>
            <Link href="/dashboard/tong-quan">{uiText("Nông hộ")}</Link> / {uiText(titles[page])}
            {season && <> / {season.name}</>}
          </nav>
          <h1>{uiText(titles[page])}</h1>
        </div>
        <div className="farmer-actions">
          <button
            className="farm-button secondary"
            onClick={() => void load()}
            disabled={loading}
          >
            {loading ? uiText("Đang tải…") : uiText("Làm mới")}
          </button>
          {page !== "vung-trong" && (
            <Link className="farm-button" href={mainLink}>
              {page === "mua-vu"
                ? uiText("Tạo mùa vụ")
                : page === "lo-nong-san"
                  ? uiText("Thu hoạch từ mùa vụ")
                  : page === "ban-giao"
                    ? uiText("Chọn mùa vụ / lô")
                    : uiText("Quản lý vùng trồng")}
            </Link>
          )}
        </div>
      </header>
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
          {page === "tong-quan" && (
            <>
              <ol className="farm-workflow" aria-label={uiText("Quy trình canh tác")}>
                {[
                  uiText("Vùng trồng"),
                  uiText("Mùa vụ"),
                  uiText("Canh tác"),
                  uiText("Thu hoạch"),
                  uiText("Bàn giao"),
                  "Packer",
                  "QA",
                  uiText("Truy xuất"),
                ].map((s, i) => (
                  <li key={s}>
                    <span>{i + 1}</span>
                    {s}
                  </li>
                ))}
              </ol>
              <dl className="farm-metrics">
                {[
                  [uiText("Vùng trồng"), data.areas.length],
                  [
                    uiText("Mùa vụ hoạt động"),
                    data.seasons.filter((s) => s.status === "ACTIVE").length,
                  ],
                  [
                    uiText("Đã thu hoạch (kg)"),
                    number(data.lots.reduce((n, l) => n + l.originalKg, 0), uiText.locale),
                  ],
                  [
                    uiText("Bàn giao chờ nhận"),
                    data.handovers.filter((h) => h.status === "PENDING").length,
                  ],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt>{uiText(label)}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
              <section className="farm-panel">
                <h2>{uiText("Bước tiếp theo")}</h2>
                {!data.areas.length ? (
                  <Empty>
                    {uiText("Tạo vùng trồng trên bản đồ, sau đó tạo mùa vụ để bắt đầu ghi canh tác.")}{" "}
                    <Link href="/dashboard/vung-trong">{uiText("Mở bản đồ")}</Link>
                  </Empty>
                ) : (
                  data.areas.map((area) => {
                    const current = data.seasons.find(
                      (s) => s.areaId === area.id && s.status === "ACTIVE",
                    );
                    return (
                      <div className="farm-row" key={area.id}>
                        <div>
                          <strong>{area.name}</strong>
                          <p>
                            {area.crop} ·{" "}
                            {current?.name ?? uiText("Chưa có mùa vụ hoạt động")}
                          </p>
                        </div>
                        <div className="farmer-actions">
                          {current ? (
                            <>
                              <Link
                                className="farm-button secondary"
                                href={seasonHref(current.id)}
                              >
                                {uiText("Quản lý mùa vụ ")}</Link>
                              <Link
                                className="farm-button"
                                href={seasonHref(current.id, "log", "SOWING")}
                              >
                                {data.activities.some(
                                  (a) => a.seasonId === current.id,
                                )
                                  ? uiText("Ghi nhật ký canh tác")
                                  : uiText("Ghi nhận gieo trồng")}
                              </Link>
                            </>
                          ) : (
                            <Link
                              className="farm-button"
                              href={`/dashboard/mua-vu?area=${area.id}&action=create`}
                            >
                              {uiText("Tạo mùa vụ ")}</Link>
                          )}
                        </div>
                      </div>
                    );
                  })
                )}
              </section>
              <div className="farm-columns">
                <section className="farm-panel">
                  <h2>{uiText("Công việc theo lịch")}</h2>
                  <TaskList
                    tasks={data.tasks
                      .filter((t) => t.status === "PLANNED")
                      .slice(0, 5)}
                    seasons={data.seasons}
                  />
                </section>
                <section className="farm-panel">
                  <h2>{uiText("Cần kiểm tra")}</h2>
                  <Insights items={data.insights.slice(0, 5)} />
                </section>
              </div>
            </>
          )}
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
                  <div className="farm-filters">
                    <Field label={uiText("Tìm mùa vụ")}>
                      <input
                        placeholder={uiText("Tên mùa vụ, cây, giống…")}
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                      />
                    </Field>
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
                  </div>
                  <PagedTable
                    headers={[
                      uiText("Mùa vụ"),
                      uiText("Vùng / cây"),
                      uiText("Diện tích"),
                      uiText("Bắt đầu"),
                      uiText("Dự kiến thu hoạch"),
                      uiText("Đã thu hoạch"),
                      uiText("Trạng thái"),
                      uiText("Thao tác"),
                    ]}
                    rows={seasons.map((s) => (
                      <tr key={s.id}>
                        <td>
                          <Link href={seasonHref(s.id)}>{s.name}</Link>
                        </td>
                        <td>
                          {s.area}
                          <small>
                            {s.crop} · {s.variety ?? uiText("Chưa có giống")}
                          </small>
                        </td>
                        <td>{number(s.actualAreaHa, uiText.locale)} ha</td>
                        <td>{dateLabel(s.startDate, uiText.locale)}</td>
                        <td>{dateLabel(s.expectedHarvestDate, uiText.locale)}</td>
                        <td>{number(s.harvestedKg, uiText.locale)} kg</td>
                        <td>
                          <Badge status={s.status} />
                        </td>
                        <td>
                          <Link href={seasonHref(s.id)}>{uiText("Quản lý mùa vụ →")}</Link>
                        </td>
                      </tr>
                    ))}
                    empty={
                      data.areas.length
                        ? uiText("Chưa có mùa vụ phù hợp. Chọn Tạo mùa vụ, kế thừa vùng và loại cây.")
                        : uiText("Hãy tạo vùng trồng trên bản đồ trước khi tạo mùa vụ.")
                    }
                  />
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
          {(page === "lo-nong-san" || page === "ban-giao") && (
            <>
              <div className="farm-filters">
                <Field label={uiText("Tìm lô / giao dịch")}>
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={uiText("Mã lô, cây trồng, cơ sở…")}
                  />
                </Field>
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
              </div>
              <section className="farm-panel">
                <h2>
                  {page === "ban-giao"
                    ? uiText("Chọn lô để bàn giao")
                    : uiText("Sản lượng thu hoạch")}
                </h2>
                <p>{uiText("Đã phân bổ gồm khối lượng chờ nhận và đã tiếp nhận.")}</p>
                <PagedTable
                  headers={[
                    uiText("Lô / nguồn gốc"),
                    uiText("Ngày thu hoạch"),
                    uiText("Ban đầu"),
                    uiText("Đã phân bổ"),
                    uiText("Còn lại"),
                    uiText("Thao tác"),
                  ]}
                  rows={lots.map((l) => (
                    <tr key={l.id}>
                      <td>
                        <strong>{l.code}</strong>
                        <small>
                          {l.area} · {l.crop} · {l.quality ?? uiText("Chưa phân loại")}
                        </small>
                        <Link href={seasonHref(l.seasonId)}>
                          {uiText("Xem mùa vụ & nhật ký ")}</Link>
                      </td>
                      <td>{dateLabel(l.harvestDate, uiText.locale)}</td>
                      <td>{number(l.originalKg, uiText.locale)} kg</td>
                      <td>{number(l.allocatedKg, uiText.locale)} kg</td>
                      <td>{number(l.remainingKg, uiText.locale)} kg</td>
                      <td>
                        {l.remainingKg > 0 && l.status === "CULTIVATING" ? (
                          <Link
                            className="farm-button"
                            href={`/dashboard/ban-giao?lot=${l.id}&action=handover`}
                          >
                            {uiText("Tạo bàn giao ")}</Link>
                        ) : (
                          <span>
                            {uiText(l.remainingKg <= 0
                              ? "Đã phân bổ hết"
                              : l.statusLabel)}
                          </span>
                        )}{" "}
                        <Link href={`/dashboard/ban-giao?lot=${l.id}`}>
                          {uiText("Lịch sử ")}</Link>
                      </td>
                    </tr>
                  ))}
                  empty={uiText("Chưa có lô thu hoạch. Vào mùa vụ đang hoạt động và chọn Ghi nhận thu hoạch.")}
                />
              </section>
              {selectedLot && (
                <LotEvidence key={selectedLot.id} lotId={selectedLot.id} />
              )}
              <section className="farm-panel">
                <h2>
                  {uiText("Lịch sử bàn giao ")}{selectedLot && `· ${selectedLot.code}`}
                </h2>
                {selectedLot && (
                  <Link href="/dashboard/ban-giao">{uiText("Xem tất cả giao dịch")}</Link>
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
                        <td>{h.code}</td>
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
              </section>
            </>
          )}
          {page === "canh-bao-ai" && (
            <section className="farm-panel">
              <h2>{uiText("Kiểm tra theo dữ liệu thực tế")}</h2>
              
              <Insights items={data.insights} />
            </section>
          )}
          {page === "nhat-ky" && (
            <section className="farm-panel">
              <h2>{uiText("Lịch sử thao tác hệ thống")}</h2>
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
                    match(h.action, h.entity, h.recordId, h.reason),
                  )
                  .map((h) => (
                    <tr key={h.id}>
                      <td>{formatDateTime(h.occurredAt, uiText.locale)}</td>
                      <td>{h.action}</td>
                      <td>{h.entity}</td>
                      <td className="farm-code">{h.recordId}</td>
                      <td>{h.reason}</td>
                    </tr>
                  ))}
                empty={uiText("Chưa có thao tác trong đơn vị.")}
              />
            </section>
          )}
          {isForm && (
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
              <Link className="farm-button" href={seasonHref(s.id, "harvest")}>
                {uiText("Ghi nhận thu hoạch ")}</Link>
            )}
          </div>
        </div>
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
        {s.status === "ACTIVE" ? (
          <nav className="farmer-actions" aria-label={uiText("Thao tác canh tác nhanh")}>
            {Object.entries(activityLabels)
              .filter(([type]) => type !== "HARVEST")
              .map(([type, label]) => (
                <Link
                  className="farm-button secondary"
                  key={type}
                  href={seasonHref(s.id, "log", type)}
                >
                  {uiText(label)}
                </Link>
              ))}
          </nav>
        ) : (
          <p>
            {s.status === "PLANNED"
              ? uiText("Chọn Cập nhật mùa vụ để bắt đầu hoạt động khi đến ngày canh tác.")
              : uiText("Mùa vụ đã đóng. Nhật ký và lô hàng được giữ để truy xuất.")}
          </p>
        )}
      </section>
      <section className="farm-panel">
        <div className="farm-row">
          <h2>{uiText("Cảnh báo & tổng hợp mùa vụ")}</h2>
          <button
            className="farm-button secondary"
            onClick={summarize}
            disabled={busy}
          >
            {busy ? uiText("Đang tổng hợp…") : uiText("Tổng hợp bằng AI")}
          </button>
        </div>
        <Insights items={data.insights.filter((i) => i.seasonId === s.id)} />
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
      </section>
      <FarmingCalendar
        season={s}
        tasks={data.tasks.filter((t) => t.seasonId === s.id)}
        onReload={onReload}
        setError={setError}
      />
      <section className="farm-panel">
        <div className="farm-row">
          <h2>{uiText("Nhật ký canh tác · ")}{activities.length} {uiText(" hoạt động")}</h2>
          <div className="farmer-actions">
            <button
              className={`farm-button ${view === "timeline" ? "" : "secondary"}`}
              onClick={() => setView("timeline")}
            >
              {uiText("Dòng thời gian ")}</button>
            <button
              className={`farm-button ${view === "table" ? "" : "secondary"}`}
              onClick={() => setView("table")}
            >
              {uiText("Bảng lịch sử ")}</button>
          </div>
        </div>
        {view === "timeline" ? (
          <ol className="farm-timeline">
            {activities.map((a) => (
              <li key={a.id}>
                <time>{formatDateTime(a.occurredAt, uiText.locale)}</time>
                <strong>{uiText(activityLabels[a.type] ?? a.type)}</strong>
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
              </li>
            ))}
            {!activities.length && (
              <Empty>
                {uiText("Chưa có nhật ký. Chọn Gieo trồng hoặc hoạt động đã thực hiện phía trên. ")}</Empty>
            )}
          </ol>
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
                  <Link href={`/dashboard/ban-giao?lot=${l.id}`}>
                    {uiText("Bàn giao / giao dịch → ")}</Link>
                </td>
              </tr>
            ))}
          empty={uiText("Chọn Ghi nhận thu hoạch khi có sản lượng thực tế. Mỗi đợt tạo một mã lô riêng, mùa vụ vẫn tiếp tục.")}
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
