"use client";
import { useT } from "@/components/language-provider";
import Link from "next/link";
import { useState } from "react";
import { api, formatDateTime } from "@/lib/api";
import {
  activityLabels,
  stateLabels,
  seasonHref,
  localNow,
  dateLabel,
  type Season,
  type FarmTask,
} from "@/lib/farmer";
import { Badge, Empty } from "./farmer-ui";
export function FarmingCalendar({
  season,
  tasks,
  onReload,
  setError,
}: {
  season: Season;
  tasks: FarmTask[];
  onReload: () => Promise<void>;
  setError: (s: string) => void;
}) {
  const uiText = useT();
  const [month, setMonth] = useState(localNow().slice(0, 7));
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState("");
  const [year, monthNumber] = month.split("-").map(Number);
  const first = new Date(Date.UTC(year, monthNumber - 1, 1));
  const offset = (first.getUTCDay() + 6) % 7;
  const count =
    Math.ceil(
      (offset + new Date(Date.UTC(year, monthNumber, 0)).getUTCDate()) / 7,
    ) * 7;
  const dayKey = (value: string) =>
    new Intl.DateTimeFormat("sv-SE", {
      timeZone: "Asia/Ho_Chi_Minh",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(new Date(value));
  const shown = tasks.filter(
    (t) =>
      (!selected || dayKey(t.plannedAt) === selected) &&
      t.status !== "CANCELLED",
  );
  async function cancel(t: FarmTask) {
    setBusy(t.id);
    try {
      await api(`/api/farmer/tasks/${t.id}/cancel`, {
        method: "POST",
        body: JSON.stringify({ expected_version: t.version }),
      });
      await onReload();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy("");
    }
  }
  function shift(delta: number) {
    const d = new Date(Date.UTC(year, monthNumber - 1 + delta, 1));
    setMonth(d.toISOString().slice(0, 7));
    setSelected("");
  }
  return (
    <section className="farm-panel">
      <div className="farm-row">
        <div>
          <h2>{uiText("Lịch canh tác")}</h2>
          <p>
            {season.area} · {season.name} {uiText(" · Công việc do bạn lập ")}</p>
        </div>
        <div className="farmer-actions">
          <button
            className="farm-button secondary"
            aria-label={uiText("Tháng trước")}
            onClick={() => shift(-1)}
          >
            ‹
          </button>
          <label className="sr-only" htmlFor="farm-month">
            {uiText("Tháng canh tác ")}</label>
          <input
            id="farm-month"
            type="month"
            value={month}
            onChange={(e) => {
              if (e.target.value) {
                setMonth(e.target.value);
                setSelected("");
              }
            }}
          />
          <button
            className="farm-button secondary"
            aria-label={uiText("Tháng sau")}
            onClick={() => shift(1)}
          >
            ›
          </button>
          {["ACTIVE", "PLANNED"].includes(season.status) && (
            <Link
              className="farm-button"
              href={`${seasonHref(season.id, "task")}${selected ? `&day=${selected}` : ""}`}
            >
              {uiText("Lên lịch công việc ")}</Link>
          )}
        </div>
      </div>
      <div
        className="farm-calendar"
        role="group"
        aria-label={uiText(`Lịch tháng ${month}`)}
      >
        {(uiText.locale === "en" ? ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] : ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]).map((day) => (
          <span className="farm-weekday" key={day}>
            {day}
          </span>
        ))}
        {Array.from({ length: count }, (_, i) => {
          const d = new Date(Date.UTC(year, monthNumber - 1, i - offset + 1));
          const key = d.toISOString().slice(0, 10);
          const matches = tasks.filter(
            (t) => dayKey(t.plannedAt) === key && t.status !== "CANCELLED",
          );
          return (
            <button
              type="button"
              key={key}
              aria-label={uiText(`${dateLabel(key, uiText.locale)}, ${matches.length} công việc`)}
              aria-pressed={selected === key}
              className={`${d.getUTCMonth() !== monthNumber - 1 ? "muted " : ""}${key === localNow().slice(0, 10) ? "today " : ""}${selected === key ? "selected" : ""}`}
              onClick={() =>
                setSelected((current) => (current === key ? "" : key))
              }
            >
              <span>{d.getUTCDate()}</span>
              <div>
                {[...new Set(matches.map((t) => t.type))].map((type) => (
                  <i className={`task-dot ${type.toLowerCase()}`} key={type} />
                ))}
              </div>
            </button>
          );
        })}
      </div>
      <div className="farm-legend">
        {[
          "IRRIGATION",
          "FERTILIZER",
          "PEST_CHECK",
          "PESTICIDE",
          "SOWING",
          "OTHER",
        ].map((t) => (
          <span key={t}>
            <i className={`task-dot ${t.toLowerCase()}`} />
            {uiText(activityLabels[t])}
          </span>
        ))}
      </div>
      <div className="farm-row">
        <h3>
          {selected
            ? uiText(`Công việc ngày ${dateLabel(selected, uiText.locale)}`)
            : uiText("Công việc theo lịch")}
        </h3>
        {selected && (
          <button
            className="farm-button secondary"
            onClick={() => setSelected("")}
          >
            {uiText("Xem tất cả ")}</button>
        )}
      </div>
      <TaskList
        tasks={shown}
        seasons={[season]}
        onCancel={cancel}
        busy={busy}
      />
      <p className="farm-note">{uiText("Chọn Ghi nhận sau khi thực hiện công việc.")}</p>
    </section>
  );
}

export function TaskList({
  tasks,
  seasons,
  onCancel,
  busy,
}: {
  tasks: FarmTask[];
  seasons: Season[];
  onCancel?: (t: FarmTask) => void;
  busy?: string;
}) {
  const uiText = useT();
  if (!tasks.length)
    return (
      <Empty>
        {uiText("Chưa có công việc. Mở một mùa vụ và chọn Lên lịch công việc. ")}</Empty>
    );
  return (
    <ul className="farm-task-list">
      {tasks.map((t) => (
        <li key={t.id}>
          <i className={`task-dot ${t.type.toLowerCase()}`} />
          <div>
            <strong>{t.title}</strong>
            <p>
              {formatDateTime(t.plannedAt, uiText.locale)} ·{" "}
              {seasons.find((s) => s.id === t.seasonId)?.name}
            </p>
            {t.notes && <small>{t.notes}</small>}
          </div>
          <Badge status={t.status} />
          {t.status === "PLANNED" && (
            <div className="farmer-actions">
              {seasons.find((s) => s.id === t.seasonId)?.status ===
                "ACTIVE" && (
                <Link
                  className="farm-button secondary"
                  href={`${seasonHref(t.seasonId, "log", t.type)}&task=${t.id}`}
                >
                  {uiText("Ghi nhận ")}</Link>
              )}
              {onCancel && (
                <button
                  className="farm-button secondary"
                  disabled={busy === t.id}
                  onClick={() => onCancel(t)}
                >
                  {uiText("Hủy lịch ")}</button>
              )}
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

function message(e: unknown) {
  return e instanceof Error ? e.message : "Không hoàn tất được thao tác.";
}
