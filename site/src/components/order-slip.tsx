'use client';

import { useId, useRef, useState, type KeyboardEvent } from 'react';

export interface Copy {
  id: string;
  name: string;
  paper: string;
  tables: string;
  fields: Array<[label: string, value: string]>;
  reading: string;
}

export function OrderSlip({ copies, serial, company, supplier, item }: { copies: Copy[]; serial: string; company: string; supplier: string; item: string }) {
  const [active, setActive] = useState(0);
  const tabs = useRef<Array<HTMLButtonElement | null>>([]);
  const id = useId();
  const copy = copies[active]!;

  const move = (event: KeyboardEvent) => {
    const last = copies.length - 1;
    const next = { ArrowRight: active === last ? 0 : active + 1, ArrowLeft: active === 0 ? last : active - 1, Home: 0, End: last }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setActive(next);
    tabs.current[next]?.focus();
    tabs.current[next]?.scrollIntoView({ block: 'nearest', inline: 'center' });
  };

  return (
    <div className="order">
      <div className="tabs" role="tablist" aria-label="Copies of the purchase order" onKeyDown={move}>
        {copies.map((c, i) => (
          <button
            key={c.id}
            ref={(el) => {
              tabs.current[i] = el;
            }}
            type="button"
            role="tab"
            id={`${id}-${c.id}`}
            aria-selected={i === active}
            aria-controls={`${id}-panel`}
            tabIndex={i === active ? 0 : -1}
            className={c.paper}
            onClick={() => setActive(i)}
          >
            {c.name}
          </button>
        ))}
      </div>
      <div className="pile">
        {[4, 3, 2, 1].map((depth) => (
          <div key={depth} className={`under ${copies[(active + depth) % copies.length]!.paper}`} style={{ transform: `translate(${depth * 5}px, ${depth * 5}px)` }} aria-hidden="true" />
        ))}
        <div key={copy.id} className={`slip ${copy.paper}${active ? ' carbon' : ''}`} role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-${copy.id}`}>
          <header>
            <div>
              <h2>Purchase order</h2>
              <p>{company}</p>
            </div>
            <span className="serial">No. {serial}</span>
          </header>
          <dl className="fields">
            <div className="field half wide first">
              <dt>Supplier</dt>
              <dd>{supplier}</dd>
            </div>
            <div className="field half wide">
              <dt>Item</dt>
              <dd>{item}</dd>
            </div>
            {copy.fields.map(([label, value], i) => (
              <div key={label} className={`field${i % 3 === 0 ? ' first' : ''}${i % 2 ? ' right' : ''}`}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
          <p className="reading">{copy.reading}</p>
          <footer>
            <strong>{copy.name} copy</strong>
            <span>{copy.tables}</span>
          </footer>
        </div>
      </div>
    </div>
  );
}
