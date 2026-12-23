'use client';

import { useEffect, useId, useRef, useState, type PointerEvent, type ReactNode } from 'react';

/** Width of an element in pixels, so that chart text keeps its size on a phone. */
export function useWidth(initial = 640) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(initial);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => entry && setWidth(Math.max(240, Math.round(entry.contentRect.width))));
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

export const linear = (d0: number, d1: number, r0: number, r1: number) => (v: number) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0);

export interface Tip {
  x: number;
  y: number;
  title: string;
  lines: Array<[label: string, value: string, color?: string]>;
}

/** A line, a bar or a dashed limit in the legend. */
export type LegendItem = [name: string, color: string, mark?: 'line' | 'bar' | 'dash'];

export function ChartWindow({
  title,
  note,
  legend = [],
  height,
  head,
  rows,
  tip,
  children,
  source,
}: {
  title: string;
  note?: ReactNode;
  legend?: LegendItem[];
  height: number;
  head: string[];
  rows: Array<Array<string>>;
  tip?: Tip | null;
  children: (width: number) => ReactNode;
  source?: string;
}) {
  const [table, setTable] = useState(false);
  const [ref, width] = useWidth();
  const id = useId();
  return (
    <figure className="window" aria-labelledby={id}>
      <div className="window-head">
        <figcaption id={id}>
          <strong>{title}</strong>
          {note && <span>{note}</span>}
        </figcaption>
        <button type="button" className="link" aria-pressed={table} onClick={() => setTable(!table)}>
          {table ? 'Show the chart' : 'Show the numbers'}
        </button>
      </div>
      {legend.length > 1 && !table && (
        <ul className="legend">
          {legend.map(([name, color, mark = 'bar']) => (
            <li key={name}>
              <i className={mark} style={{ color }} aria-hidden="true" />
              {name}
            </li>
          ))}
        </ul>
      )}
      <div ref={ref} className="plot" style={{ height }}>
        {table ? (
          <div className="numbers" tabIndex={0} role="region" aria-label={`${title}, as a table`}>
            <table>
              <thead>
                <tr>
                  {head.map((h) => (
                    <th key={h} scope="col">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r[0]}>
                    {r.map((cell, i) => (i ? <td key={i}>{cell}</td> : <th key={i} scope="row">{cell}</th>))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <>
            {children(width)}
            {tip && (
              <div className={`tip${tip.x > width / 2 ? ' left' : ''}`} style={{ left: tip.x, top: Math.max(0, tip.y) }}>
                <b>{tip.title}</b>
                {tip.lines.map(([label, value, color]) => (
                  <span key={label}>
                    {color && <i style={{ background: color }} />}
                    {label} <em>{value}</em>
                  </span>
                ))}
              </div>
            )}
          </>
        )}
      </div>
      {source && <p className="source">{source}</p>}
    </figure>
  );
}

/** Follows the pointer or a finger and reports the nearest position along x. */
export function useNearest(count: number, xOf: (i: number) => number) {
  const [index, setIndex] = useState<number | null>(null);
  const onMove = (event: PointerEvent<SVGSVGElement>) => {
    const x = event.clientX - event.currentTarget.getBoundingClientRect().left;
    let best = 0;
    for (let i = 1; i < count; i++) if (Math.abs(xOf(i) - x) < Math.abs(xOf(best) - x)) best = i;
    setIndex(best);
  };
  return { index, handlers: { onPointerMove: onMove, onPointerDown: onMove, onPointerLeave: () => setIndex(null) } };
}
