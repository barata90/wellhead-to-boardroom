'use client';

import { useState } from 'react';

export interface RoleView {
  role: string;
  label: string;
  about: string;
  rule: string;
  hidden: string;
  sites: string[];
  columns: boolean[];
}
export interface SiteRow {
  site: string;
  values: string[];
}

export function RoleSwitch({ roles, columns, rows, totals }: { roles: RoleView[]; columns: string[]; rows: SiteRow[]; totals: Record<string, string[]> }) {
  const [active, setActive] = useState(0);
  const role = roles[active]!;
  const total = totals[role.role]!;
  const cells = (values: string[]) =>
    values.map((v, i) => (
      <td key={columns[i]} className={role.columns[i] ? undefined : 'masked'}>
        {role.columns[i] ? v : <span className="vh">not in this role</span>}
      </td>
    ));
  return (
    <div className="window roles">
      <fieldset>
        <legend>Open the report as</legend>
        {roles.map((r, i) => (
          <label key={r.role} className={i === active ? 'on' : undefined}>
            <input type="radio" name="role" checked={i === active} onChange={() => setActive(i)} />
            {r.label}
          </label>
        ))}
      </fieldset>
      <p className="verdict">{role.about}</p>
      <div className="numbers" tabIndex={0} role="region" aria-label="The table as this role sees it">
        <table aria-live="polite">
          <thead>
            <tr>
              <th scope="col">November 2026</th>
              {columns.map((c, i) => (
                <th key={c} scope="col" className={role.columns[i] ? undefined : 'masked'}>
                  {role.columns[i] ? c : <span className="vh">hidden column</span>}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows
              .filter((r) => role.sites.includes(r.site))
              .map((r) => (
                <tr key={r.site}>
                  <th scope="row">{r.site}</th>
                  {cells(r.values)}
                </tr>
              ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">Total</th>
              {cells(total)}
            </tr>
          </tfoot>
        </table>
      </div>
      <dl className="rules">
        <div>
          <dt>Rows, checked in the model and again in the warehouse</dt>
          <dd>
            <code>{role.rule}</code>
          </dd>
        </div>
        <div>
          <dt>Hidden objects</dt>
          <dd>
            <code>{role.hidden}</code>
          </dd>
        </div>
      </dl>
    </div>
  );
}
