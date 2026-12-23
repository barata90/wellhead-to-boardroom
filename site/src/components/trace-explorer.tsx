'use client';

import { useId, useState } from 'react';
import { int, month as monthLabel, measure as show } from '@/lib/format';

type Step = [stage: string, object: string, rows: number | null, total: number];

const WHAT: Record<string, { format: string; unit: string; why: (lost: number) => string }> = {
  'Lifting cost': { format: 'usd', unit: '', why: (lost) => `${int(lost)} ledger lines were delivered twice. The key of a line decides which copy stays, so the total does not double.` },
  'Flared gas': { format: 'number1', unit: ' MMscf', why: () => 'On some days one logger counted in thousand scf. No site can flare 100 MMscf in a day, so Silver converts such a value and marks the row.' },
  'Hours worked': { format: 'number', unit: ' h', why: () => 'One contractor return had a digit too many, which would have made the injury rate look far better. The HSE data steward corrected it, and Silver applies that correction by key.' },
};

const EXAMPLES: Array<[label: string, name: string, month: string]> = [
  ['Lines that arrived twice', 'Lifting cost', '2026-08'],
  ['A wrong unit', 'Flared gas', '2025-11'],
  ['A digit too many', 'Hours worked', '2025-06'],
];

export function TraceExplorer({ trace }: { trace: Record<string, Record<string, Step[]>> }) {
  const [name, setName] = useState('Lifting cost');
  const [month, setMonth] = useState('2026-08');
  const id = useId();
  const steps = trace[name]![month]!;
  const { format, unit, why } = WHAT[name]!;
  const text = (v: number) => show(v, format === 'usd' ? 'number' : format) + unit;
  const changed = steps.findIndex((s, i) => i > 0 && Math.abs(s[3] - steps[i - 1]![3]) > 0.005 && s[3] < steps[i - 1]![3]);
  const lost = changed > 0 ? (steps[changed - 1]![2] ?? 0) - (steps[changed]![2] ?? 0) : 0;

  return (
    <div className="window trace">
      <div className="controls">
        <label htmlFor={`${id}-name`}>
          Measure
          <select id={`${id}-name`} value={name} onChange={(e) => setName(e.target.value)}>
            {Object.keys(trace).map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        <label htmlFor={`${id}-month`}>
          Month
          <select id={`${id}-month`} value={month} onChange={(e) => setMonth(e.target.value)}>
            {Object.keys(trace[name]!).map((m) => (
              <option key={m} value={m}>
                {monthLabel(m)}
              </option>
            ))}
          </select>
        </label>
        <div className="examples">
          <span>Months where something went wrong</span>
          {EXAMPLES.map(([label, n, m]) => (
            <button key={label} type="button" className="link" aria-pressed={n === name && m === month} onClick={() => (setName(n), setMonth(m))}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <ol className="stations" aria-live="polite">
        {steps.map(([stage, object, rows, total], i) => (
          <li key={stage} className={i === changed ? 'changed' : undefined}>
            <strong>{stage}</strong>
            <code>{object}</code>
            <span className="typed">
              {format === 'usd' ? '$' : ''}
              {text(total)}
            </span>
            <small>{rows === null ? 'one value in the report' : `${int(rows)} rows`}</small>
          </li>
        ))}
      </ol>
      <p className="verdict">{changed > 0 ? why(lost) : 'Nothing had to be repaired this month. Every stage holds the same total.'}</p>
    </div>
  );
}
