"use client";
import { useT } from "@/components/language-provider";
import Link from "next/link";
import { FarmIcon } from "@/components/design/farm-icon";
import { Children, cloneElement, isValidElement, useId, useState, type ReactNode } from "react";
import { stateLabels } from "@/lib/farmer";
export function Field({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  const uiText = useT();
  const id = useId();
  return <label className="farm-field"><span id={id}>{uiText(label)}</span>{isValidElement<{ "aria-labelledby"?: string }>(children) ? cloneElement(children, { "aria-labelledby": id }) : children}</label>;
}
export function Empty({ children }: { children: ReactNode }) {
  const uiText=useT(); return <div className="farm-empty"><FarmIcon name="pack" size={42}/><div>{uiText(children)}</div></div>;
}
export function Badge({ status }: { status: string }) {
  const uiText = useT();
  return (
    <span className={`farm-badge ${status.toLowerCase()}`}>
      {uiText(stateLabels[status] ?? status)}
    </span>
  );
}
export function PagedTable({
  headers,
  rows,
  empty,
}: {
  headers: string[];
  rows: ReactNode[];
  empty: string;
}) {
  const uiText = useT();
  const [page, setPage] = useState(1);
  const size = 10;
  const total = Math.max(1, Math.ceil(rows.length / size));
  const current = Math.min(page, total);
  return rows.length ? (
    <>
      <div className="farm-table-wrap">
        <table>
          <thead>
            <tr>
              {headers.map((h) => (
                <th key={h} scope="col">
                  {uiText(h)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>{rows.slice((current - 1) * size, current * size).map(row => {
            if (!isValidElement<{ children?: ReactNode }>(row)) return row;
            return cloneElement(row, {}, Children.map(row.props.children, (cell, i) =>
              isValidElement<{ "data-label"?: string }>(cell) ? cloneElement(cell, { "data-label": headers[i] }) : cell,
            ));
          })}</tbody>
        </table>
      </div>
      {total > 1 && (
        <nav className="farm-pagination" aria-label={uiText("Phân trang")}>
          <button
            className="farm-button secondary"
            disabled={current === 1}
            onClick={() => setPage(current - 1)}
          >
            {uiText("Trước ")}</button>
          <span>
            {uiText("Trang")} {current}/{total} · {rows.length} {uiText(" mục ")}</span>
          <button
            className="farm-button secondary"
            disabled={current === total}
            onClick={() => setPage(current + 1)}
          >
            {uiText("Sau")}
          </button>
        </nav>
      )}
    </>
  ) : (
    <Empty>{uiText(empty)}</Empty>
  );
}
