"use client";
import { useT } from "@/components/language-provider";
import Link from "next/link";
import { WorkspaceVisual } from "@/components/design/workspace-visual";
import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { api, formatDateTime } from "@/lib/api";
import { number, dateLabel } from "@/lib/farmer";
import {
  packerPages,
  inspectionLabels,
  packerLink,
  errorText,
  type PackerData,
  type PackerLot,
} from "@/lib/packer";
import type { DashboardPage } from "@/lib/rbac";
import { useDashboard } from "./dashboard-context";
import { Field, Empty, PagedTable } from "./farmer-ui";
import { PackerForm } from "./packer-form";
import { PackerDetail, QrLabel } from "./packer-detail";

export function PackerWorkspace({ page }: { page: DashboardPage }) {
  const uiText = useT();
  const { data: dashboard, onRefresh } = useDashboard();
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const [data, setData] = useState<PackerData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [crop, setCrop] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const request = useRef(0);
  const account = dashboard.user.id;
  const load = useCallback(async (signal?: AbortSignal) => {
    const version = ++request.current;
    setLoading(true);
    try {
      const r = await api<PackerData>("/api/packer/workspace", { signal });
      if (version === request.current && !signal?.aborted) {
        setData(r);
        setError("");
      }
    } catch (e) {
      if (!signal?.aborted && version === request.current)
        setError(errorText(e));
    } finally {
      if (!signal?.aborted && version === request.current) setLoading(false);
    }
  }, []);
  useEffect(() => {
    const c = new AbortController();
    setData(null);
    void load(c.signal);
    const update = () => {
      if (document.visibilityState === "visible") void load(c.signal);
    };
    const t = window.setInterval(update, 20000);
    window.addEventListener("focus", update);
    return () => {
      c.abort();
      ++request.current;
      clearInterval(t);
      window.removeEventListener("focus", update);
    };
  }, [load, account]);
  useEffect(() => {
    setQuery("");
    setStatus("");
    setCrop("");
    setFrom("");
    setTo("");
    setNotice("");
  }, [page]);
  const lot = data?.lots.find((l) => l.id === params.get("lot"));
  const action = params.get("action");
  function close() {
    const p = new URLSearchParams(params.toString());
    p.delete("action");
    router.replace(`${pathname}?${p}`, { scroll: false });
  }
  async function saved(text: string) {
    setNotice(text);
    close();
    await load();
    onRefresh();
  }
  const normalized = query.trim().toLocaleLowerCase("vi");
  const match = (l: PackerLot) =>
    (!status || l.status === status || l.handover?.status === status) &&
    (!crop || l.crop === crop) &&
    (!from || l.harvestDate >= from) &&
    (!to || l.harvestDate <= to) &&
    [
      l.code,
      l.crop,
      l.location,
      l.grade,
      ...l.origins.flatMap((o) => [o.farmer, o.lotCode, o.area, o.season]),
    ]
      .join(" ")
      .toLocaleLowerCase("vi")
      .includes(normalized);
  const raw =
    data?.lots.filter(
      (l) =>
        l.inCustody &&
        l.inventoryType === "RAW" &&
        l.status !== "HANDOVER_PENDING",
    ) ?? [];
  const finished =
    data?.lots.filter((l) => l.inCustody && l.inventoryType === "FINISHED") ??
    [];
  const pending =
    data?.lots.filter((l) => l.status === "HANDOVER_PENDING") ?? [];
  const primary =
    page === "dong-goi"
      ? packerLink(page, undefined, "transform")
      : page === "kho-nguyen-lieu"
        ? packerLink("dong-goi", undefined, "transform")
        : page === "kiem-dinh-chat-luong"
          ? packerLink("dong-goi")
          : page === "kho-thanh-pham" || page === "qr-xuat-kho"
            ? packerLink("kiem-dinh-chat-luong")
            : packerLink("tiep-nhan-dong-goi");
  const primaryText =
    page === "dong-goi" || page === "kho-nguyen-lieu"
      ? "Tạo mẻ đóng gói"
      : page === "kiem-dinh-chat-luong"
        ? "Chọn thành phẩm đóng gói"
        : page === "kho-thanh-pham" || page === "qr-xuat-kho"
          ? "Theo dõi kiểm định"
          : "Kiểm tra bàn giao";
  const [summary, setSummary] = useState<{
    answer?: string;
    reason?: string;
    source?: string;
  } | null>(null);
  const [aiBusy, setAiBusy] = useState(false);
  async function summarize() {
    setAiBusy(true);
    try {
      const r = await api<{ analysis: NonNullable<typeof summary> }>(
        "/api/packer/summary",
        { method: "POST", body: "{}" },
      );
      setSummary(r.analysis);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setAiBusy(false);
    }
  }
  return (
    <div className="farmer-workspace packer-workspace">
      <header className="farmer-heading" data-overview={page === "tong-quan" || undefined}>
        <div>
          <nav aria-label={uiText("Đường dẫn")}>
            <Link href={packerLink("tong-quan")}>Packer</Link> /{" "}
            {uiText(packerPages[page])}
            {lot && <> / {lot.code}</>}
          </nav>
          <h1>{uiText(packerPages[page])}</h1>
        </div>
        <div className="farmer-actions">
          <button
            className="farm-button secondary"
            onClick={() => void load()}
            disabled={loading}
          >
            {loading ? uiText("Đang tải…") : uiText("Làm mới")}
          </button>
          <Link className="farm-button" href={primary}>
            {primaryText}
          </Link>
        </div>
        {page === "tong-quan" && <WorkspaceVisual role="PACKER"/>}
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
            ? "Chọn Làm mới để thử lại."
            : "Đang tải kho và yêu cầu bàn giao…")}
        </section>
      ) : (
        <>
          {page === "tong-quan" && (
            <>
              <ol className="farm-workflow" aria-label={uiText("Quy trình Packer")}>
                {[
                  uiText("Bàn giao"),
                  uiText("Tiếp nhận"),
                  uiText("Kho nguyên liệu"),
                  uiText("Phân loại / đóng gói"),
                  "QA",
                  uiText("Kho thành phẩm"),
                  uiText("QR / xuất kho"),
                ].map((s, i) => (
                  <li key={s}>
                    <span>{i + 1}</span>
                    {s}
                  </li>
                ))}
              </ol>
              <dl className="farm-metrics">
                {[
                  [uiText("Chờ tiếp nhận"), pending.length],
                  [
                    uiText("Nguyên liệu khả dụng"),
                    `${number(raw.reduce((n, l) => n + l.availableKg, 0), uiText.locale)} kg`,
                  ],
                  [
                    uiText("Thành phẩm chưa gửi QA"),
                    finished.filter((l) => l.status === "PACKAGED").length,
                  ],
                  [
                    uiText("Đủ điều kiện xuất"),
                    `${number(finished.filter((l) => l.commercialEligible).reduce((n, l) => n + l.availableKg, 0), uiText.locale)} kg`,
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
                {!pending.length && !raw.length && !finished.length ? (
                  <Empty>
                    {uiText("Chưa có bàn giao. Farmer cần gửi yêu cầu từ một lô thu hoạch đến cơ sở này; kho chỉ tăng sau khi bạn xác nhận tiếp nhận. ")}</Empty>
                ) : (
                  <div className="packer-next">
                    {pending.length > 0 && (
                      <Link
                        className="farm-button"
                        href={packerLink("tiep-nhan-dong-goi")}
                      >
                        {uiText("Kiểm tra ")}{pending.length} {uiText(" yêu cầu bàn giao ")}</Link>
                    )}
                    {raw.some((l) => l.availableKg > 0) && (
                      <Link
                        className="farm-button secondary"
                        href={packerLink("kho-nguyen-lieu")}
                      >
                        {uiText("Phân loại nguyên liệu trong kho ")}</Link>
                    )}
                    {finished.some((l) => l.status === "PACKAGED") && (
                      <Link
                        className="farm-button secondary"
                        href={packerLink("kiem-dinh-chat-luong")}
                      >
                        {uiText("Gửi thành phẩm chưa kiểm định ")}</Link>
                    )}
                    {finished.some((l) => l.commercialEligible) && (
                      <Link
                        className="farm-button secondary"
                        href={packerLink("qr-xuat-kho")}
                      >
                        {uiText("Chuẩn bị QR / xuất kho ")}</Link>
                    )}
                  </div>
                )}
              </section>
              <section className="farm-panel">
                <h2>{uiText("Nguyên liệu cần xử lý trước")}</h2>
                
                <InventoryTable
                  rows={[...raw]
                    .filter((l) => l.status === "RECEIVED" && l.availableKg > 0)
                    .sort((a, b) => a.receivedAt.localeCompare(b.receivedAt))
                    .slice(0, 5)}
                  page="kho-nguyen-lieu"
                />
              </section>
              <section className="farm-panel">
                <h2>{uiText("Cần đối chiếu")}</h2>
                <PackerInsights items={data.insights.slice(0, 6)} />
              </section>
            </>
          )}
          {!["tong-quan", "nhat-ky", "canh-bao-ai"].includes(page) && (
            <div className="farm-filters">
              <Field label={uiText("Tìm lô / nguồn gốc")}>
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder={uiText("Mã lô, nông hộ, vùng, vị trí…")}
                />
              </Field>
              <Field label={uiText("Trạng thái")}>
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                >
                  <option value="">{uiText("Tất cả trạng thái")}</option>
                  {Object.entries(inspectionLabels).map(([s, label]) => (
                    <option key={s} value={s}>
                      {uiText(label)}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={uiText("Nông sản")}>
                <select value={crop} onChange={(e) => setCrop(e.target.value)}>
                  <option value="">{uiText("Tất cả nông sản")}</option>
                  {[...new Set(data.lots.map((l) => l.crop))].map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </Field>
              <Field label={uiText("Thu hoạch từ")}>
                <input
                  type="date"
                  value={from}
                  onChange={(e) => setFrom(e.target.value)}
                />
              </Field>
              <Field label={uiText("Đến ngày")}>
                <input
                  type="date"
                  value={to}
                  onChange={(e) => setTo(e.target.value)}
                />
              </Field>
            </div>
          )}
          {page === "tiep-nhan-dong-goi" && (
            <section className="farm-panel">
              <h2>{uiText("Yêu cầu bàn giao từ Farmer")}</h2>
              
              <PagedTable
                headers={[
                  uiText("Bàn giao / nông hộ"),
                  uiText("Nguồn gốc"),
                  uiText("Dự kiến"),
                  uiText("Ngày thu hoạch"),
                  "Blockchain",
                  uiText("Trạng thái"),
                  uiText("Thao tác"),
                ]}
                rows={data.lots
                  .filter((l) => l.handover && match(l))
                  .map((l) => (
                    <tr key={l.id}>
                      <td>
                        <strong>{l.code}</strong>
                        <small>{l.handover?.farmer}</small>
                      </td>
                      <td>
                        <Origins lot={l} />
                      </td>
                      <td>
                        {number(l.handover!.expectedKg, uiText.locale)} kg
                        {l.receipt && (
                          <small>
                            {uiText("Nhận ")}{number(l.receipt.receivedKg, uiText.locale)} {uiText(" · Trả")}{" "}
                            {number(l.receipt.returnedKg, uiText.locale)} {uiText(" · Lệch")}{" "}
                            {number(l.receipt.lossKg, uiText.locale)} kg
                          </small>
                        )}
                      </td>
                      <td>{dateLabel(l.harvestDate, uiText.locale)}</td>
                      <td>
                        <Chain lot={l} />
                      </td>
                      <td>
                        <PackerStatus status={l.status} />
                        <small>{l.handover?.responseNote}</small>
                      </td>
                      <td>
                        <Link href={packerLink(page, l.id)}>
                          {uiText("Kiểm tra hồ sơ ")}</Link>
                        {l.status === "HANDOVER_PENDING" && (
                          <div className="farmer-actions">
                            <Link
                              className="farm-button"
                              href={packerLink(page, l.id, "receive")}
                            >
                              {uiText("Tiếp nhận ")}</Link>
                            <Link
                              className="farm-button secondary"
                              href={packerLink(page, l.id, "reject")}
                            >
                              {uiText("Từ chối ")}</Link>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                empty={uiText("Chưa có yêu cầu phù hợp. Farmer cần gửi bàn giao đến đúng cơ sở này.")}
              />
            </section>
          )}
          {page === "kho-nguyen-lieu" && (
            <section className="farm-panel">
              <h2>{uiText("Tồn kho theo lô nguyên liệu")}</h2>
              <InventoryTable rows={raw.filter(match)} page={page} />
            </section>
          )}
          {page === "dong-goi" && (
            <>
              <section className="farm-panel">
                <div className="farm-row">
                  <div>
                    <h2>{uiText("Nguyên liệu đầu vào")}</h2>
                    
                  </div>
                  <Link
                    className="farm-button secondary"
                    href={packerLink(page, undefined, "split")}
                  >
                    {uiText("Tách / gộp nguyên liệu ")}</Link>
                </div>
                <InventoryTable
                  rows={raw.filter(
                    (l) =>
                      l.status === "RECEIVED" && l.availableKg > 0 && match(l),
                  )}
                  page={page}
                />
              </section>
              <section className="farm-panel">
                <h2>{uiText("Thành phẩm vừa đóng gói")}</h2>
                <FinishedTable rows={finished.filter(match)} page={page} />
              </section>
            </>
          )}
          {page === "kiem-dinh-chat-luong" && (
            <section className="farm-panel">
              <h2>{uiText("Hồ sơ gửi QA")}</h2>
              
              <FinishedTable rows={finished.filter(match)} page={page} />
            </section>
          )}
          {page === "kho-thanh-pham" && (
            <>
              <section className="farm-panel">
                <h2>{uiText("Đủ điều kiện xuất kho")}</h2>
                <FinishedTable
                  rows={finished.filter(
                    (l) => l.commercialEligible && match(l),
                  )}
                  page={page}
                />
              </section>
              <section className="farm-panel">
                <h2>{uiText("Chờ xử lý / đang khóa")}</h2>
                <FinishedTable
                  rows={finished.filter(
                    (l) => !l.commercialEligible && match(l),
                  )}
                  page={page}
                />
              </section>
            </>
          )}
          {page === "qr-xuat-kho" && (
            <>
              <section className="farm-panel">
                <h2>{uiText("QR thương mại & điều kiện xuất")}</h2>
                <FinishedTable rows={finished.filter(match)} page={page} />
              </section>
              {lot && lot.commercialEligible && (
                <QrLabel lot={lot} onError={setError} onReload={load} />
              )}
              <section className="farm-panel">
                <h2>{uiText("Lịch sử xuất kho")}</h2>
                <PagedTable
                  headers={[
                    uiText("Lô thành phẩm"),
                    uiText("Đơn vị nhận"),
                    uiText("Khối lượng"),
                    uiText("Đơn vị đóng gói"),
                    uiText("Thời điểm"),
                    uiText("Ghi chú"),
                  ]}
                  rows={data.dispatches
                    .filter(
                      (d) =>
                        (!lot || d.lotId === lot.id) &&
                        [d.code, d.recipient, d.note]
                          .join(" ")
                          .toLocaleLowerCase("vi")
                          .includes(normalized),
                    )
                    .map((d) => (
                      <tr key={d.id}>
                        <td>{d.code}</td>
                        <td>{d.recipient}</td>
                        <td>{number(d.kg, uiText.locale)} kg</td>
                        <td>{d.unitCount ?? uiText("Không áp dụng")}</td>
                        <td>{formatDateTime(d.date, uiText.locale)}</td>
                        <td>{d.note}</td>
                      </tr>
                    ))}
                  empty={uiText("Chưa có phiếu xuất kho. Chọn một thành phẩm đã đạt kiểm định và còn tồn.")}
                />
              </section>
            </>
          )}
          {page === "canh-bao-ai" && (
            <>
              <section className="farm-panel">
                <div className="farm-row">
                  <h2>{uiText("Kiểm tra theo dữ liệu kho")}</h2>
                  <button
                    className="farm-button"
                    onClick={summarize}
                    disabled={aiBusy}
                  >
                    {aiBusy ? uiText("Đang tổng hợp…") : uiText("Tổng hợp kho bằng AI")}
                  </button>
                </div>
                
                <PackerInsights items={data.insights} />
                {summary && (
                  <div className="farm-message">
                    <strong>
                      {summary.answer
                        ? uiText("Tổng hợp từ mô hình")
                        : uiText("Trạng thái mô hình")}
                    </strong>
                    <p>{uiText(summary.answer ?? summary.reason)}</p>
                    <small>
                      {uiText("Nguồn: ")}{summary.source} {uiText(" · Tối đa 100 lô trong phạm vi ")}</small>
                  </div>
                )}
              </section>
            </>
          )}
          {page === "nhat-ky" && (
            <section className="farm-panel">
              <h2>{uiText("Lịch sử thao tác của đơn vị")}</h2>
              <p>{data.historyLimit} {uiText(" thao tác gần nhất.")}</p>
              <Field label={uiText("Tìm thao tác")}>
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </Field>
              <PagedTable
                headers={[uiText("Ngày giờ"), uiText("Thao tác"), uiText("Mã hồ sơ"), uiText("Nội dung")]}
                rows={data.history
                  .filter((h) =>
                    [h.action, h.recordId, h.reason]
                      .join(" ")
                      .toLocaleLowerCase("vi")
                      .includes(normalized),
                  )
                  .map((h) => (
                    <tr key={h.id}>
                      <td>{formatDateTime(h.date, uiText.locale)}</td>
                      <td>{h.action}</td>
                      <td className="farm-code">{h.recordId}</td>
                      <td>{h.reason}</td>
                    </tr>
                  ))}
                empty={uiText("Chưa có thao tác.")}
              />
            </section>
          )}
          {params.get("lot") && !lot && (
            <p role="alert" className="farm-message error">
              {uiText("Lô không tồn tại hoặc không thuộc phạm vi cơ sở này. ")}</p>
          )}
          {lot && (
            <PackerDetail
              key={`${lot.id}-${lot.version}`}
              lot={lot}
              data={data}
              page={page}
              onReload={load}
              onError={setError}
            />
          )}
          {action &&
            [
              "receive",
              "reject",
              "classify",
              "adjust",
              "transform",
              "split",
              "submit",
              "dispatch",
            ].includes(action) && (
              <PackerForm
                key={`${action}-${lot?.id}`}
                action={action}
                lot={lot}
                data={data}
                onClose={close}
                onSaved={saved}
              />
            )}
        </>
      )}
    </div>
  );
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
            <strong>{l.code}</strong>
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
          </td>
          <td>
            <Link href={packerLink(page, l.id)}>{uiText("Hồ sơ & phả hệ")}</Link>
            {l.status === "RECEIVED" && (
              <div className="farmer-actions">
                <Link
                  className="farm-button secondary"
                  href={packerLink(page, l.id, "classify")}
                >
                  {uiText("Phân loại / vị trí ")}</Link>
                {l.availableKg > 0 && (
                  <Link
                    className="farm-button"
                    href={packerLink("dong-goi", l.id, "transform")}
                  >
                    {uiText("Đóng gói ")}</Link>
                )}
                <Link href={packerLink(page, l.id, "adjust")}>
                  {uiText("Điều chỉnh tồn ")}</Link>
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
            <strong>{l.code}</strong>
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
          </td>
          <td>{uiText(l.commercialReason)}</td>
          <td>
            <Link href={packerLink(page, l.id)}>{uiText("Hồ sơ & phả hệ")}</Link>
            {l.kind === "FINISHED" &&
              ["PACKAGED", "REJECTED", "QA_SUPPLEMENT"].includes(l.status) && (
                <Link
                  className="farm-button"
                  href={packerLink("kiem-dinh-chat-luong", l.id, "submit")}
                >
                  {l.status === "PACKAGED" ? uiText("Gửi QA") : uiText("Bổ sung / gửi lại QA")}
                </Link>
              )}
            {l.commercialEligible && (
              <div className="farmer-actions">
                <Link href={packerLink("qr-xuat-kho", l.id)}>{uiText("Xem QR")}</Link>
                {l.availableKg > 0 && (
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
function PackerInsights({ items }: { items: PackerData["insights"] }) {
  const uiText = useT();
  return items.length ? (
    <ul className="farm-insights">
      {items.map((i) => (
        <li key={i.id}>
          <span className="farm-badge">{uiText("Quy tắc")}</span>{" "}
          <Link href={packerLink("canh-bao-ai", i.lotId)}>{uiText(i.message)}</Link>
          <small>{uiText("Căn cứ: ")}{i.evidence.join(", ")}</small>
        </li>
      ))}
    </ul>
  ) : (
    <p className="farm-note">{uiText("Không có cảnh báo.")}</p>
  );
}
