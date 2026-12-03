"use client";
import { useT } from "@/components/language-provider";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { number } from "@/lib/farmer";
import { errorText, inspectionLabels } from "@/lib/packer";
import { qLink, type TraceGraph } from "@/lib/quality";
import { Empty, PagedTable } from "./farmer-ui";

export function QaPolygon({
  geometry,
  name,
}: {
  geometry: GeoJSON.Polygon | null;
  name: string;
}) {
  const uiText = useT();
  if (!geometry?.coordinates?.length)
    return <Empty>{uiText("Chưa có polygon lưu cho ")}{name}.</Empty>;
  const points = geometry.coordinates.flat(),
    xs = points.map((p) => p[0]),
    ys = points.map((p) => p[1]);
  const minX = Math.min(...xs),
    maxY = Math.max(...ys),
    dx = Math.max(0.000001, Math.max(...xs) - minX),
    dy = Math.max(0.000001, maxY - Math.min(...ys));
  const factor = Math.min(550 / dx, 180 / dy),
    offsetX = (600 - dx * factor) / 2,
    offsetY = (220 - dy * factor) / 2;
  const d = geometry.coordinates
    .map(
      (r) =>
        r
          .map(
            (p, i) =>
              `${i ? "L" : "M"}${offsetX + (p[0] - minX) * factor},${offsetY + (maxY - p[1]) * factor}`,
          )
          .join(" ") + " Z",
    )
    .join(" ");
  return (
    <figure>
      <svg
        className="qa-polygon"
        viewBox="0 0 600 220"
        role="img"
        aria-label={uiText(`Polygon vùng trồng ${name}`)}
      >
        <path d={d} />
      </svg>
      <figcaption>{name}</figcaption>
    </figure>
  );
}
export function QaGenealogy({ lotId }: { lotId: string }) {
  const uiText = useT();
  const [root, setRoot] = useState(lotId),
    [graph, setGraph] = useState<TraceGraph | null>(null),
    [error, setError] = useState(""),
    [direction, setDirection] = useState("all");
  useEffect(() => {
    const c = new AbortController();
    setGraph(null);
    api<TraceGraph>(`/api/qa/trace/${root}`, { signal: c.signal })
      .then((r) => {
        setGraph(r);
        setError("");
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(errorText(e));
      });
    return () => c.abort();
  }, [root]);
  if (error)
    return (
      <p role="alert" className="farm-message error">
        {uiText(error)}
      </p>
    );
  if (!graph) return <p role="status">{uiText("Đang truy vấn phả hệ thực tế…")}</p>;
  const allowed = new Set(
    direction === "up"
      ? graph.upstreamIds
      : direction === "down"
        ? graph.downstreamIds
        : graph.nodes.map((n) => n.id),
  );
  const nodes = graph.nodes.filter((n) => allowed.has(n.id)),
    edges = graph.edges.filter((e) => allowed.has(e.from) && allowed.has(e.to));
  const levels: Record<string, number> = Object.fromEntries(
    nodes.map((n) => [n.id, 0]),
  );
  for (let i = 0; i < nodes.length; i++) {
    let changed = false;
    for (const e of edges)
      if (levels[e.to] <= levels[e.from]) {
        levels[e.to] = Math.min(nodes.length, levels[e.from] + 1);
        changed = true;
      }
    if (!changed) break;
  }
  const counts: Record<number, number> = {};
  const positions = Object.fromEntries(
    nodes.map((n) => {
      const level = levels[n.id];
      const row = counts[level] ?? 0;
      counts[level] = row + 1;
      return [n.id, { x: 20 + level * 260, y: 25 + row * 122 }];
    }),
  );
  const width = Math.max(
      600,
      280 + Math.max(0, ...Object.values(levels)) * 260,
    ),
    height = Math.max(180, Math.max(0, ...Object.values(counts)) * 122 + 30);
  return (
    <div>
      <div className="farmer-actions">
        <button
          className="farm-button secondary"
          onClick={() => setRoot(lotId)}
        >
          {uiText("Về lô ban đầu ")}</button>
        <button
          className="farm-button secondary"
          aria-pressed={direction === "up"}
          onClick={() => setDirection("up")}
        >
          {uiText("Truy ngược nguồn ")}</button>
        <button
          className="farm-button secondary"
          aria-pressed={direction === "down"}
          onClick={() => setDirection("down")}
        >
          {uiText("Truy xuôi lô liên quan ")}</button>
        <button
          className="farm-button secondary"
          aria-pressed={direction === "all"}
          onClick={() => setDirection("all")}
        >
          {uiText("Cả hai hướng ")}</button>
      </div>
      <p>{uiText("Chọn một lô để truy vết nguồn gốc và các lô liên quan.")}</p>
      <div className="qa-graph">
        <svg
          width={width}
          height={height}
          viewBox={`0 0 ${width} ${height}`}
          aria-label={uiText("Đồ thị phả hệ lô hàng")}
        >
          <defs>
            <marker
              id="qa-arrow"
              markerWidth="8"
              markerHeight="8"
              refX="7"
              refY="3"
              orient="auto"
            >
              <path d="M0,0 L0,6 L7,3 z" fill="#7d9586" />
            </marker>
          </defs>
          {edges.map((e) => {
            const a = positions[e.from],
              b = positions[e.to];
            return (
              <g key={`${e.from}-${e.to}`}>
                <path
                  className="qa-edge"
                  markerEnd="url(#qa-arrow)"
                  d={`M${a.x + 220},${a.y + 42} C${a.x + 240},${a.y + 42} ${b.x - 20},${b.y + 42} ${b.x},${b.y + 42}`}
                />
                <text x={(a.x + 220 + b.x) / 2 - 14} y={(a.y + b.y) / 2 + 30}>
                  {number(e.kg, uiText.locale)} kg
                </text>
              </g>
            );
          })}
          {nodes.map((n) => {
            const p = positions[n.id];
            return (
              <g
                key={n.id}
                transform={`translate(${p.x},${p.y})`}
                role="button"
                tabIndex={0}
                aria-label={uiText(`Truy vết lô ${n.code}`)}
                onClick={() => setRoot(n.id)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setRoot(n.id);
                  }
                }}
              >
                <rect
                  className={`qa-node ${n.id === root ? "selected" : ""} ${["QUARANTINED", "RECALLED"].includes(n.status) ? "danger" : ""}`}
                  width="220"
                  height="90"
                  rx="3"
                />
                <text x="10" y="23">
                  {n.code}
                </text>
                <text x="10" y="45">
                  {n.kind} · {number(n.kg, uiText.locale)} kg
                </text>
                <text x="10" y="68">
                  {uiText(inspectionLabels[n.status] || n.status)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="farmer-actions">
        <Link
          className="farm-button secondary"
          href={qLink("cach-ly-thu-hoi", root, undefined, "contain")}
        >
          {uiText("Cách ly / thu hồi từ lô đang truy vết ")}</Link>
        {nodes.find((n) => n.id === root)?.canInspect && (
          <Link className="farm-button" href={qLink("kiem-duyet", root)}>
            {uiText("Mở hồ sơ kiểm định ")}</Link>
        )}
      </div>
      <details>
        <summary>{uiText("Danh sách lô, mùa vụ và vùng trồng (")}{nodes.length})</summary>
        <PagedTable
          headers={[uiText("Mã lô"), uiText("Vùng trồng / mùa vụ"), uiText("Loại"), uiText("Trạng thái")]}
          empty={uiText("Không có lô phù hợp.")}
          rows={nodes.map((n) => (
            <tr key={n.id}>
              <td>
                <button onClick={() => setRoot(n.id)}>{n.code}</button>
              </td>
              <td>
                {n.area}
                <small>{n.season}</small>
              </td>
              <td>{n.kind}</td>
              <td>{uiText(inspectionLabels[n.status] || n.status)}</td>
            </tr>
          ))}
        />
      </details>
      <details>
        <summary>{uiText("Polygon vùng trồng nguồn")}</summary>
        {graph.areas.map((a) => (
          <QaPolygon key={a.id} geometry={a.geometry} name={a.name} />
        ))}
      </details>
    </div>
  );
}
