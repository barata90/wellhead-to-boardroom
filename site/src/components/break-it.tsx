'use client';

import { useState } from 'react';
import { check, faults, open, rules, tableNames, type RuleResult } from '@/lib/lab';
import { int } from '@/lib/format';

const OWN = 'own';
const lines = (sql: string) => sql.replace(/ (SET|WHERE|VALUES) /g, '\n$1 ');
const STARTER = "UPDATE silver.journal\nSET amount_local = amount_local * 1.05, amount_usd = amount_usd * 1.05\nWHERE posting_date = '2026-11-12'";

export function BreakIt() {
  const [chosen, setChosen] = useState(faults[0]!.id);
  const [own, setOwn] = useState(STARTER);
  const [run, setRun] = useState<{ results: RuleResult[]; ms: number } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const fault = faults.find((f) => f.id === chosen);

  const choose = (id: string) => {
    setChosen(id);
    setRun(null);
    setProblem(null);
  };
  const apply = async () => {
    setBusy(true);
    setProblem(null);
    setRun(null);
    try {
      await open((share) => setProgress(share));
      setProgress(null);
      setRun(await check(fault ? fault.sql : own));
    } catch (error) {
      setProblem(error instanceof Error ? error.message.split('\n')[0]! : String(error));
    } finally {
      setProgress(null);
      setBusy(false);
    }
  };

  return (
    <div className="lab">
      <fieldset className="window faults">
        <legend>What goes wrong tonight</legend>
        {[...faults, { id: OWN, name: 'Your own damage', story: 'Write the SQL yourself and try to get past the rules.' }].map((f) => (
          <label key={f.id} className={f.id === chosen ? 'on' : undefined}>
            <input type="radio" name="fault" checked={f.id === chosen} onChange={() => choose(f.id)} />
            <span>
              <strong>{f.name}</strong>
              {f.story}
            </span>
          </label>
        ))}
      </fieldset>
      <div className="bench">
        <div className="window statement">
          <label htmlFor="damage">{fault ? 'The damage' : 'Your damage'}</label>
          <textarea id="damage" className="typed" value={fault ? lines(fault.sql) : own} readOnly={!!fault} onChange={(e) => setOwn(e.target.value)} rows={4} spellCheck={false} />
          {!fault && (
            <p className="small quiet">
              Tables:{' '}
              {tableNames.map((t, i) => (
                <span key={t}>
                  {i > 0 && ', '}
                  <code>{t}</code>
                </span>
              ))}
            </p>
          )}
          <div className="run">
            <button type="button" className="button solid" onClick={apply} disabled={busy}>
              Break it and run the rules
            </button>
            {progress !== null ? <progress value={progress} max={1} aria-label="Loading the database engine" /> : busy && <span className="small quiet">Checking</span>}
          </div>
          <p className="small quiet">The first run loads a database engine and one month of data into your browser, about 8 MB. What you type stays on your computer, and every run starts from healthy tables.</p>
          {problem && <p className="problem">The run stopped. {problem}</p>}
        </div>
        {run && <Outcome results={run.results} ms={run.ms} own={!fault} />}
      </div>
    </div>
  );
}

function Outcome({ results, ms, own }: { results: RuleResult[]; ms: number; own: boolean }) {
  const stopped = results.filter((r) => r.failed);
  const count = stopped.length === 1 ? 'One of them stops' : `${stopped.length} of them stop`;
  return (
    <div className="window outcome" aria-live="polite">
      <h3>{stopped.length ? 'Held. The report keeps yesterday’s numbers.' : 'Published. Nothing noticed.'}</h3>
      <p className="small">
        {rules.length} checks ran in {int(ms)} ms.{' '}
        {stopped.length
          ? `${count} the release, and the owner gets a message with the rows below.${stopped.length === 1 && stopped[0]!.id === 'SAP' ? ' All twelve rules passed. Only the comparison with SAP gave it away.' : ''}`
          : own
            ? 'Every check passed on the damaged tables. You have found the next rule to write.'
            : 'That should not happen for a fault on this list.'}
      </p>
      {stopped.map((r) => (
        <div key={r.id} className="caught">
          <p>
            <strong>
              {r.id} {r.name}.
            </strong>{' '}
            {r.why}
          </p>
          <p className="small">
            Owner: {r.owner}. {r.failed === 1 ? 'One finding' : `${int(r.failed)} findings`}
            {r.failed > r.sample.length ? `, the first ${r.sample.length}:` : ':'}
          </p>
          <div className="numbers" tabIndex={0} role="region" aria-label={`Rows found by ${r.id}`}>
            <table>
              <thead>
                <tr>
                  {Object.keys(r.sample[0]!).map((k) => (
                    <th key={k} scope="col">
                      {k}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {r.sample.map((row, i) => (
                  <tr key={i}>
                    {Object.values(row).map((v, j) => (
                      <td key={j}>{v ?? 'null'}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
      <ul className="passed">
        {results.map((r) => (
          <li key={r.id} className={r.failed ? 'fail' : 'ok'}>
            <span>
              <span className="vh">{r.failed ? 'Failed: ' : 'Passed: '}</span>
              {r.id} {r.name}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
