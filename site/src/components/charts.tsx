'use client';

import { ChartWindow, linear, useNearest, type Tip } from './chart';
import { day, dayShort, dec, int, monthName, monthShort, pct, signedUsd2, time } from '@/lib/format';

const S1 = 'var(--s1)';
const S2 = 'var(--s2)';

function YAxis({ ticks, y, x0, x1, label }: { ticks: number[]; y: (v: number) => number; x0: number; x1: number; label: (v: number) => string }) {
  return (
    <g className="axis">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={x0} x2={x1} y1={y(t)} y2={y(t)} className={t === 0 ? 'base' : 'grid'} />
          <text x={x0 - 8} y={y(t)} dy="0.32em" textAnchor="end">
            {label(t)}
          </text>
        </g>
      ))}
    </g>
  );
}

/** A dated event above the plot, with a thin line down to the axis. */
function Mark({ x, y0, y1, anchor = 'middle', date, text }: { x: number; y0: number; y1: number; anchor?: 'start' | 'middle' | 'end'; date: string; text: string }) {
  const dx = anchor === 'start' ? 6 : anchor === 'end' ? -6 : 0;
  return (
    <g className="mark">
      <line x1={x} x2={x} y1={anchor === 'middle' ? y0 + 4 : y0 - 24} y2={y1} />
      <text x={x + dx} y={y0 - 14} textAnchor={anchor}>
        <tspan className="strong">{date}</tspan>
        <tspan x={x + dx} dy="1.2em">
          {text}
        </tspan>
      </text>
    </g>
  );
}

// ---- Maintenance ---------------------------------------------------------------------------------------

export function OutageChart({ days, rental, received }: { days: Array<[string, number]>; rental: string; received: string }) {
  const H = 292;
  const [top, bottom, left] = [58, 26, 46];
  const layout = (w: number) => {
    const step = (w - left - 4) / days.length;
    return { step, x: (i: number) => left + step * i, y: linear(0, 20000, H - bottom, top) };
  };
  const waiting = (d: string) => d < received;
  return (
    <ChartWindow
      title="Production held back each day, boe"
      legend={[
        ['Waiting for the seal', S1],
        ['Fitting it', S2],
      ]}
      height={H}
      head={['Day', 'boe held back', 'What was going on']}
      rows={days.map(([d, v]) => [day(d), int(v), waiting(d) ? 'Waiting for the seal' : 'Fitting it'])}
    >
      {(w) => <OutagePlot w={w} H={H} days={days} layout={layout(w)} rental={rental} received={received} left={left} top={top} bottom={bottom} />}
    </ChartWindow>
  );
}

function OutagePlot({
  w,
  H,
  days,
  layout: { step, x, y },
  rental,
  received,
  left,
  top,
  bottom,
}: {
  w: number;
  H: number;
  days: Array<[string, number]>;
  layout: { step: number; x: (i: number) => number; y: (v: number) => number };
  rental: string;
  received: string;
  left: number;
  top: number;
  bottom: number;
}) {
  const { index, handlers } = useNearest(days.length, (i) => x(i) + step / 2);
  const at = (d: string) => x(days.findIndex(([k]) => k === d));
  const bar = Math.min(24, step - 2);
  const hovered = index === null ? null : days[index]!;
  return (
    <>
      <svg width={w} height={H} role="img" aria-label="Bars for 24 days. Nearly 20,000 boe a day for the first week, about 13,000 after a rented compressor started, and zero after 22 March." {...handlers}>
        <YAxis ticks={[0, 10000, 20000]} y={y} x0={left} x1={w} label={(t) => (t ? `${t / 1000}k` : '0')} />
        {days.map(([d, v], i) => (
          <path
            key={d}
            d={roundTop(x(i) + (step - bar) / 2, y(v), bar, y(0) - y(v))}
            fill={d < received ? S1 : S2}
            opacity={index === null || index === i ? 1 : 0.45}
          />
        ))}
        <Mark x={at(days[0]![0])} y0={top - 18} y1={y(0)} anchor="start" date={dayShort(days[0]![0])} text={w > 520 ? 'Compressor trips' : 'Trip'} />
        <Mark x={at(rental)} y0={top - 18} y1={y(0)} anchor="start" date={dayShort(rental)} text={w > 520 ? 'Rented unit starts' : 'Rental'} />
        <Mark x={at(received)} y0={top - 18} y1={y(0)} anchor={w > 520 ? 'start' : 'end'} date={dayShort(received)} text="Seal arrives" />
        <g className="axis">
          {days.map(([d], i) => (i % (w > 520 ? 4 : 7) === 0 ? <text key={d} x={x(i) + step / 2} y={H - 8} textAnchor="middle">{dayShort(d)}</text> : null))}
        </g>
      </svg>
      {hovered && index !== null && (
        <Tooltip w={w} tip={{ x: x(index) + step / 2, y: y(hovered[1]) - 8, title: day(hovered[0]), lines: [[hovered[0] < received ? 'Waiting' : 'Fitting', `${int(hovered[1])} boe`, hovered[0] < received ? S1 : S2]] }} />
      )}
    </>
  );
}

const roundTop = (x: number, y: number, w: number, h: number, r = 4) => {
  const k = Math.min(r, h, w / 2);
  return `M${x} ${y + h}V${y + k}Q${x} ${y} ${x + k} ${y}H${x + w - k}Q${x + w} ${y} ${x + w} ${y + k}V${y + h}Z`;
};
const roundBottom = (x: number, y: number, w: number, h: number, r = 4) => {
  const k = Math.min(r, h, w / 2);
  return `M${x} ${y}V${y + h - k}Q${x} ${y + h} ${x + k} ${y + h}H${x + w - k}Q${x + w} ${y + h} ${x + w} ${y + h - k}V${y}Z`;
};

function Tooltip({ w, tip }: { w: number; tip: Tip }) {
  return (
    <div className={`tip${tip.x > w / 2 ? ' left' : ''}`} style={{ left: tip.x, top: Math.max(0, tip.y) }}>
      <b>{tip.title}</b>
      {tip.lines.map(([label, value, color]) => (
        <span key={label}>
          {color && <i style={{ background: color }} />}
          {label} <em>{value}</em>
        </span>
      ))}
    </div>
  );
}

// ---- Procurement ---------------------------------------------------------------------------------------

export function ChanceChart({ points, promised, needed }: { points: Array<[string, number]>; promised: string; needed: string }) {
  const H = 320;
  return (
    <ChartWindow
      title="Chance that the seal arrives by the day it is needed"
      note="Recomputed as the days pass, from the supplier's earlier deliveries"
      height={H}
      head={['Seen on', 'Chance of arriving in time']}
      rows={points.map(([d, v]) => [day(d), pct(v, 1)])}
    >
      {(w) => <ChancePlot w={w} H={H} points={points} promised={promised} needed={needed} />}
    </ChartWindow>
  );
}

function ChancePlot({ w, H, points, promised, needed }: { w: number; H: number; points: Array<[string, number]>; promised: string; needed: string }) {
  const [left, right, top, bottom] = [44, 14, 40, 26];
  const first = points[0]!;
  const x = linear(time(first[0]), time(points.at(-1)![0]), left, w - right);
  const y = linear(0, 0.6, H - bottom, top);
  const { index, handlers } = useNearest(points.length, (i) => x(time(points[i]![0])));
  const p = index === null ? null : points[index]!;
  const path = points.map(([d, v], i) => `${i ? 'L' : 'M'}${x(time(d)).toFixed(1)} ${y(v).toFixed(1)}`).join('');
  const months = ['2025-11-01', '2025-12-01', '2026-01-01', '2026-02-01'];
  return (
    <>
      <svg width={w} height={H} role="img" aria-label="Line falling from 21 percent on 28 October to zero on 20 February. It never reaches the 50 percent line that triggers a question to the maintenance manager." {...handlers}>
        <YAxis ticks={[0, 0.25, 0.5]} y={y} x0={left} x1={w} label={(t) => `${t * 100}%`} />
        <line x1={left} x2={w} y1={y(0.5)} y2={y(0.5)} stroke={S2} strokeWidth={2} strokeDasharray="6 5" />
        <text className="note strong" x={w - 2} y={y(0.5) - 9} textAnchor="end">
          {w > 520 ? 'Below this line, somebody has to decide' : 'Below this, somebody decides'}
        </text>
        <line className="hairline" x1={x(time(promised))} x2={x(time(promised))} y1={y(0.36)} y2={y(0)} />
        <text className="note" x={x(time(promised)) - 6} y={y(0.36) + 10} textAnchor="end">
          Promised {dayShort(promised)}
        </text>
        <line className="hairline" x1={x(time(needed))} x2={x(time(needed))} y1={y(0.29)} y2={y(0)} />
        <text className="note" x={x(time(needed)) - 6} y={y(0.29) + 10} textAnchor="end">
          Needed {dayShort(needed)}
        </text>
        <path d={path} fill="none" stroke={S1} strokeWidth={2.5} strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={x(time(first[0]))} cy={y(first[1])} r={5} fill={S1} stroke="#fff" strokeWidth={2} />
        <text className="note strong" x={x(time(first[0])) + 2} y={y(first[1]) - 14}>
          {pct(first[1])} on the order day
        </text>
        <g className="axis">
          {months.map((m) => (
            <text key={m} x={x(time(m))} y={H - 8} textAnchor="middle">
              {monthName(m)}
            </text>
          ))}
        </g>
        {p && <Cross x={x(time(p[0]))} y0={top} y1={y(0)} dots={[[y(p[1]), S1]]} />}
      </svg>
      {p && <Tooltip w={w} tip={{ x: x(time(p[0])), y: y(p[1]) - 62, title: day(p[0]), lines: [['Chance', pct(p[1], 1), S1]] }} />}
    </>
  );
}

function Cross({ x, y0, y1, dots }: { x: number; y0: number; y1: number; dots: Array<[number, string]> }) {
  return (
    <g pointerEvents="none">
      <line className="cross" x1={x} x2={x} y1={y0} y2={y1} />
      {dots.map(([y, color]) => (
        <circle key={color} cx={x} cy={y} r={5} fill={color} stroke="#fff" strokeWidth={2} />
      ))}
    </g>
  );
}

export function OnTimeChart({ first, last }: { first: Array<[string, number]>; last: Array<[string, number]> }) {
  const H = 260;
  return (
    <ChartWindow
      title="Orders delivered on time, two definitions"
      note="The data begins with orders placed in January 2025, so the first three months hold only the quick ones"
      legend={[
        ["Against the supplier's first promise", S1, 'line'],
        ['Against the last promise', S2, 'line'],
      ]}
      height={H}
      head={['Month', 'First promise', 'Last promise']}
      rows={first.map(([m, v], i) => [monthShort(m), pct(v, 1), pct(last[i]![1], 1)])}
    >
      {(w) => <OnTimePlot w={w} H={H} first={first} last={last} />}
    </ChartWindow>
  );
}

function OnTimePlot({ w, H, first, last }: { w: number; H: number; first: Array<[string, number]>; last: Array<[string, number]> }) {
  const [left, right, top, bottom] = [48, 10, 12, 26];
  const x = linear(0, first.length - 1, left, w - right);
  const y = linear(0.5, 1, H - bottom, top);
  const { index, handlers } = useNearest(first.length, x);
  const line = (series: Array<[string, number]>) => series.map(([, v], i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join('');
  return (
    <>
      <svg width={w} height={H} role="img" aria-label="Two lines over 23 months. Against the last promise orders look about 18 points better than against the first promise." {...handlers}>
        <YAxis ticks={[0.5, 0.75, 1]} y={y} x0={left} x1={w} label={(t) => pct(t)} />
        <path d={line(last)} fill="none" stroke={S2} strokeWidth={2} strokeLinejoin="round" />
        <path d={line(first)} fill="none" stroke={S1} strokeWidth={2} strokeLinejoin="round" />
        <g className="axis">
          {first.map(([m], i) => (i % (w > 520 ? 6 : 12) === 0 ? <text key={m} x={x(i)} y={H - 8} textAnchor={i ? 'middle' : 'start'}>{monthShort(m)}</text> : null))}
        </g>
        {index !== null && <Cross x={x(index)} y0={top} y1={y(0.5)} dots={[[y(first[index]![1]), S1], [y(last[index]![1]), S2]]} />}
      </svg>
      {index !== null && (
        <Tooltip w={w} tip={{ x: x(index), y: 24, title: monthShort(first[index]![0]), lines: [['Last promise', pct(last[index]![1], 1), S2], ['First promise', pct(first[index]![1], 1), S1]] }} />
      )}
    </>
  );
}

// ---- Finance -------------------------------------------------------------------------------------------

export interface Bridge {
  month: string;
  change: number;
  spending: number;
  volume: number;
}

export function BridgeChart({ months }: { months: Bridge[] }) {
  const H = 320;
  return (
    <ChartWindow
      title="Change in lifting cost per boe against the month before"
      legend={[
        ['Caused by spending', S1],
        ['Caused by volume', S2],
      ]}
      height={H}
      head={['Month', 'Change', 'Spending', 'Volume']}
      rows={months.map((m) => [monthShort(m.month), signedUsd2(m.change), signedUsd2(m.spending), signedUsd2(m.volume)])}
    >
      {(w) => <BridgePlot w={w} H={H} months={months} />}
    </ChartWindow>
  );
}

function BridgePlot({ w, H, months }: { w: number; H: number; months: Bridge[] }) {
  const [left, top, bottom] = [54, 26, 26];
  const step = (w - left) / months.length;
  const y = linear(-0.6, 0.6, H - bottom, top);
  const x = (i: number) => left + step * i;
  const bar = Math.min(24, step / 2 - 6);
  const { index, handlers } = useNearest(months.length, (i) => x(i) + step / 2);
  const m = index === null ? null : months[index]!;
  return (
    <>
      <svg width={w} height={H} role="img" aria-label="Pairs of bars per month. In February almost the whole rise comes from volume, in March from spending." {...handlers}>
        <YAxis ticks={[-0.5, 0, 0.5]} y={y} x0={left} x1={w} label={(t) => (t ? signedUsd2(t) : '$0')} />
        {months.map((row, i) =>
          (
            [
              [row.spending, S1, x(i) + step / 2 - bar - 1],
              [row.volume, S2, x(i) + step / 2 + 1],
            ] as const
          ).map(([v, color, bx]) => (
            <g key={color} opacity={index === null || index === i ? 1 : 0.45}>
              <path d={v >= 0 ? roundTop(bx, y(v), bar, y(0) - y(v)) : roundBottom(bx, y(0), bar, y(v) - y(0))} fill={color} />
              {Math.abs(v) > 0.5 && (
                <text className="note strong" x={bx + bar / 2 + (w > 520 || v < 0 ? 0 : color === S1 ? 9 : -9)} y={v > 0 ? y(v) - 8 : y(v) + 17} textAnchor="middle">
                  {signedUsd2(v)}
                </text>
              )}
            </g>
          )),
        )}
        <g className="axis">
          {months.map((row, i) => (
            <text key={row.month} x={x(i) + step / 2} y={H - 8} textAnchor="middle">
              {monthName(row.month)}
            </text>
          ))}
        </g>
      </svg>
      {m && index !== null && (
        <Tooltip
          w={w}
          tip={{
            x: x(index) + step / 2,
            y: 4,
            title: monthShort(m.month),
            lines: [
              ['Spending', signedUsd2(m.spending), S1],
              ['Volume', signedUsd2(m.volume), S2],
              ['Total', signedUsd2(m.change)],
            ],
          }}
        />
      )}
    </>
  );
}

// ---- HSE -----------------------------------------------------------------------------------------------

type SafetyMonth = [month: string, count: number, rate: number, low: number, high: number];

export function NearMissChart({ months, usual, special }: { months: SafetyMonth[]; usual: number; special: string }) {
  const H = 330;
  return (
    <ChartWindow
      title="Near misses per million hours worked"
      note="The band holds 95 of 100 months if nothing but chance is at work"
      height={H}
      head={['Month', 'Near misses', 'Per million hours', 'Band']}
      rows={months.map(([m, n, r, a, b]) => [monthShort(m), int(n), dec(r), `${dec(a)} to ${dec(b)}`])}
    >
      {(w) => <NearMissPlot w={w} H={H} months={months} usual={usual} special={special} />}
    </ChartWindow>
  );
}

function NearMissPlot({ w, H, months, usual, special }: { w: number; H: number; months: SafetyMonth[]; usual: number; special: string }) {
  const [left, right, top, bottom] = [40, 12, 14, 26];
  const x = linear(0, months.length - 1, left + 8, w - right);
  const y = linear(0, 60, H - bottom, top);
  const { index, handlers } = useNearest(months.length, x);
  const m = index === null ? null : months[index]!;
  const at = months.findIndex(([k]) => k === special);
  const outside = ([, , r, a, b]: SafetyMonth) => r > b || r < a;
  const edge = (pick: 3 | 4) => months.map((row, i) => `${x(i).toFixed(1)} ${y(row[pick]).toFixed(1)}`);
  return (
    <>
      <svg width={w} height={H} role="img" aria-label="Dots for 23 months around a usual rate of 25 per million hours. March 2026 lies above the band at 48.9. April 2025 and July 2026 lie below it." {...handlers}>
        <path className="usual" d={`M${edge(4).join('L')}L${edge(3).reverse().join('L')}Z`} />
        <YAxis ticks={[0, 20, 40, 60]} y={y} x0={left} x1={w} label={int} />
        <line x1={left} x2={w} y1={y(usual)} y2={y(usual)} className="limit" />
        {months.map((row, i) => (
          <circle key={row[0]} cx={x(i)} cy={y(row[2])} r={index === i ? 6 : 5} fill={outside(row) ? S2 : S1} stroke="#fff" strokeWidth={2} />
        ))}
        <text className="note strong" x={x(at) + (w > 520 ? 12 : -12)} y={y(months[at]![2]) + 4} textAnchor={w > 520 ? 'start' : 'end'}>
          March 2026, {months[at]![1]} reports
        </text>
        <text className="note" x={w - 2} y={y(usual) - 8} textAnchor="end">
          Usual rate
        </text>
        <g className="axis">
          {months.map(([k], i) => (i % (w > 520 ? 6 : 12) === 0 ? <text key={k} x={x(i)} y={H - 8} textAnchor={i ? 'middle' : 'start'}>{monthShort(k)}</text> : null))}
        </g>
      </svg>
      {m && index !== null && (
        <Tooltip
          w={w}
          tip={{
            x: x(index),
            y: y(m[2]) - 74 < 0 ? y(m[2]) + 12 : y(m[2]) - 74,
            title: monthShort(m[0]),
            lines: [
              ['Reports', int(m[1])],
              ['Per million hours', dec(m[2]), outside(m) ? S2 : S1],
              ['Band', `${dec(m[3], 0)} to ${dec(m[4], 0)}`],
            ],
          }}
        />
      )}
    </>
  );
}

// ---- Operations ----------------------------------------------------------------------------------------

export function MeterChart({ days, drift, flagged, calibrated, limit }: { days: Array<[string, number, number, number]>; drift: string; flagged: string; calibrated: string; limit: number }) {
  const H = 420;
  return (
    <ChartWindow
      title="Meter FT-2108 against the rest of the plant"
      legend={[
        ['Daily gap between the meter and the balance', S1, 'line'],
        ['Running sum of the corrections', S2, 'line'],
      ]}
      height={H}
      head={['Day', 'Metered, t', 'Balance says, t', 'Gap', 'Running sum']}
      rows={days.map(([d, t, e, s]) => [day(d), dec(t), dec(e), pct(t / e - 1, 1), dec(s, 1)])}
    >
      {(w) => <MeterPlot w={w} H={H} days={days} drift={drift} flagged={flagged} calibrated={calibrated} limit={limit} />}
    </ChartWindow>
  );
}

function MeterPlot({ w, H, days, drift, flagged, calibrated, limit }: { w: number; H: number; days: Array<[string, number, number, number]>; drift: string; flagged: string; calibrated: string; limit: number }) {
  const [left, right, top, middle, bottom] = [48, 8, 56, 238, 26];
  const x = linear(time(days[0]![0]), time(days.at(-1)![0]), left, w - right);
  const gap = (row: [string, number, number, number]) => row[1] / row[2] - 1;
  const y = linear(-0.045, 0.02, middle, top);
  const highest = Math.max(...days.map((d) => d[3]));
  const y2 = linear(0, Math.ceil(highest / 20) * 20, H - bottom, middle + 44);
  const { index, handlers } = useNearest(days.length, (i) => x(time(days[i]![0])));
  const row = index === null ? null : days[index]!;
  const line = (value: (d: [string, number, number, number]) => number) => days.map((d, i) => `${i ? 'L' : 'M'}${x(time(d[0])).toFixed(1)} ${value(d).toFixed(1)}`).join('');
  const wide = w > 560;
  return (
    <>
      <svg width={w} height={H} role="img" aria-label="Upper panel: the meter reads close to the balance until July, then drifts to almost 3 percent low until it is calibrated in September. Lower panel: the running sum of corrections passes the limit on 31 July." {...handlers}>
        <rect x={x(time(drift))} y={top} width={x(time(calibrated)) - x(time(drift))} height={H - bottom - top} className="band" />
        <YAxis ticks={[-0.04, -0.02, 0, 0.02]} y={y} x0={left} x1={w} label={(t) => pct(t)} />
        <path d={line((d) => y(gap(d)))} fill="none" stroke={S1} strokeWidth={2} strokeLinejoin="round" />
        <YAxis ticks={[0, Math.ceil(highest / 20) * 20]} y={y2} x0={left} x1={w} label={(t) => int(t)} />
        <line x1={left} x2={w} y1={y2(limit)} y2={y2(limit)} className="limit" />
        <text className="note strong" x={left + 6} y={y2(limit) - 8}>
          Limit {limit}
        </text>
        <path d={line((d) => y2(d[3]))} fill="none" stroke={S2} strokeWidth={2} strokeLinejoin="round" />
        <Mark x={x(time(drift))} y0={top - 16} y1={H - bottom} anchor={wide ? 'start' : 'end'} date={dayShort(drift)} text="Drift begins" />
        <Mark x={x(time(flagged))} y0={top - 16} y1={H - bottom} anchor="start" date={dayShort(flagged)} text="Flagged" />
        <Mark x={x(time(calibrated))} y0={top - 16} y1={H - bottom} anchor="start" date={dayShort(calibrated)} text="Calibrated" />
        <g className="axis">
          {['2026-06-01', '2026-07-01', '2026-08-01', '2026-09-01', '2026-10-01'].map((m) => (
            <text key={m} x={x(time(m))} y={H - 8} textAnchor={m === '2026-06-01' ? 'start' : 'middle'}>
              {monthName(m)}
            </text>
          ))}
        </g>
        {row && <Cross x={x(time(row[0]))} y0={top} y1={H - bottom} dots={[[y(gap(row)), S1], [y2(row[3]), S2]]} />}
      </svg>
      {row && (
        <Tooltip
          w={w}
          tip={{
            x: x(time(row[0])),
            y: middle - 40,
            title: day(row[0]),
            lines: [
              ['Gap', pct(gap(row), 1), S1],
              ['Running sum', dec(row[3], 1), S2],
              ['Meter', `${int(row[1])} t`],
              ['Balance', `${int(row[2])} t`],
            ],
          }}
        />
      )}
    </>
  );
}

