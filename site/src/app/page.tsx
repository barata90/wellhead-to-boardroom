import type { ReactNode } from 'react';
import { Architecture } from '@/components/architecture';
import { BreakIt } from '@/components/break-it';
import { BridgeChart, ChanceChart, MeterChart, NearMissChart, OnTimeChart, OutageChart } from '@/components/charts';
import { McpConsole } from '@/components/mcp-console';
import { OrderSlip } from '@/components/order-slip';
import { ReportFrame } from '@/components/report-frame';
import { RoleSwitch, type RoleView, type SiteRow } from '@/components/role-switch';
import { RoleTable } from '@/components/role-table';
import { Bottom, Top } from '@/components/top';
import { TraceExplorer } from '@/components/trace-explorer';
import dates from '@/data/dates.json';
import { copies } from '@/lib/copies';
import { GITHUB, LINKEDIN, REPO, SITES, at, inRepo, kpis, roles, story, trace } from '@/lib/data';
import { day, dec, int, measure, pct, usd, usd2 } from '@/lib/format';
import { call } from '@/lib/tools';

const { part, cost, ids, warning, on_time, meter, pipeline, safety } = story;
const site = process.env.VERCEL_PROJECT_PRODUCTION_URL ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}` : 'http://localhost:3000';

function Sheet({ id, paper, copy, tables, children }: { id?: string; paper: string; copy: string; tables: string; children: ReactNode }) {
  return (
    <section id={id} className={`sheet ${paper}`}>
      <div className="wrap">
        {children}
        <p className="copyline">
          <strong>{copy} copy</strong>
          <span>{tables}</span>
        </p>
      </div>
    </section>
  );
}

// ---- Procurement
const { backtest, abap_check, open_now } = warning;
const METHODS: Array<[name: string, key: 'survival' | 'average_delay' | 'base_rate']> = [
  ['Survival curve, used here', 'survival'],
  ['Average delay of past orders', 'average_delay'],
  ['Always the overall share', 'base_rate'],
];

// ---- Finance
const bridge = ['2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06'].map((m) => ({
  month: m,
  change: at('Unit cost change', m),
  spending: at('Unit cost change from spending', m),
  volume: at('Unit cost change from volume', m),
}));

// ---- Who sees what
const LAST = '2026-11';
const COLUMNS = ['Lifting cost per boe', 'On-time delivery', 'Headcount', 'Overtime hours', 'Average base salary'];
const formatOf = (name: string) => kpis.find((k) => k.name === name)!.format;
const cell = (name: string, code?: string) => {
  try {
    const v = at(name, LAST, code);
    return name === 'Average base salary' ? usd(v) : measure(v, formatOf(name));
  } catch {
    return '';
  }
};
const siteRows: SiteRow[] = ['HAZ', 'RIM', 'HQO'].map((code) => ({ site: SITES[code]!, values: COLUMNS.map((c) => cell(c, code)) }));
const everywhere = Object.values(SITES);
const views: RoleView[] = roles.map((r) => {
  const manager = r.role === 'Site manager';
  const people = !r.hidden.includes('Workforce');
  return {
    role: r.role,
    label: manager ? 'Manager of the gas plant' : r.role,
    about: r.about,
    rule: manager ? "Site[Site id] is in Access for USERPRINCIPALNAME()" : 'Every row',
    hidden: r.hidden.length ? (people ? 'Workforce[Base salary USD]' : 'The whole Workforce table') : 'None',
    sites: manager ? [SITES.HAZ!] : everywhere,
    columns: COLUMNS.map((c) => (c === 'Average base salary' ? !r.hidden.length : c === 'Headcount' || c === 'Overtime hours' ? people : true)),
  };
});
const totals = Object.fromEntries(views.map((v) => [v.role, v.sites.length === 1 ? siteRows[0]!.values : COLUMNS.map((c) => cell(c))]));

// ---- The first answer of the console is computed here, so it is on the page before anyone clicks
const answer = call('explain_change', { month: '2026-03' });
const first = answer.ok ? JSON.stringify(answer.data, null, 2) : answer.message;

export default function Home() {
  const wait = cost.waiting_days;
  const repair = cost.outage_days - wait;
  const extra = cost.extra_cost_by_category;
  const before = cost.daily[1]![1] as number;
  const after = cost.daily.find(([d]) => d === dates.rental_from)![1] as number;
  return (
    <>
      <Top />
      <main id="main">
        <section className="hero">
          <div className="wrap">
            <div>
              <h1>
                A {usd(part.value_usd)} seal arrived {part.days_late} days late. Waiting for it held back ${dec(cost.deferred_revenue_waiting_usd / 1e6)} million.
              </h1>
              <p className="lead">
                I am Barata Amrin, a statistician at Statistics Indonesia. This is my work sample for a data analyst role on SAP, Microsoft Fabric and Power BI. It follows one purchase order from the SAP tables to the board report, and shows what the
                order did to every department on the way.
              </p>
              <div className="buttons">
                <a className="button solid" href="#role">
                  Check it against the role
                </a>
                <a className="button" href="#report">
                  See the live report
                </a>
              </div>
              <p className="small quiet">Sambuk Energy is an invented gas company and its data is synthetic. The code is real, and it computed every number on this page.</p>
            </div>
            <OrderSlip copies={copies} serial={ids.purchase_order} company="Hazm Operating Company" supplier={part.supplier} item={part.material} />
          </div>
        </section>

        <section id="role" className="ruled">
          <div className="wrap">
            <div className="head">
              <h2>What the role asks for, and where to check it</h2>
              <p className="lead">The rows follow the job description. Each one says what is here, how far it was tested, and which file to open.</p>
            </div>
            <RoleTable />
          </div>
        </section>

        <Sheet id="order" paper="goldenrod" copy="Maintenance" tables={`Orders ${ids.planned_order} and ${ids.maintenance_order}, notification ${ids.notification}`}>
          <div className="split">
            <div className="stack">
              <h2>
                The repair took {repair} days. Waiting for the seal took {wait}.
              </h2>
              <p>
                The seal was due to be replaced on {day(part.need_by)}. The new one was still on its way, the old one began to leak four days later, and on {day(part.trip)} compressor K-301 stopped. A rented unit brought back about{' '}
                {pct(1 - after / before)} of the lost flow.
              </p>
              <ol className="dates">
                {(
                  [
                    [dates.last_spare_used, 'The last spare leaves the shelf'],
                    [part.ordered, 'A new one is ordered'],
                    [part.promised, 'Promised for this day'],
                    [part.need_by, 'Replacement planned'],
                    [dates.leak_alarm, 'Leak alarm'],
                    [part.trip, 'Compressor K-301 trips'],
                    [part.received, 'The seal arrives'],
                    [part.back_online, 'Back online'],
                  ] as const
                ).map(([d, what]) => (
                  <li key={d}>
                    <time className="typed" dateTime={d}>
                      {day(d)}
                    </time>
                    {what}
                  </li>
                ))}
              </ol>
            </div>
            <div className="stack wide">
              <OutageChart days={cost.daily as Array<[string, number]>} rental={dates.rental_from} received={part.received} />
              <div className="window ledger">
                <h3>What the outage cost on top of the seal</h3>
                <table>
                  <tbody>
                    {(
                      [
                        ['Rented compressor', extra.Rental],
                        ['Contractors and repair services', extra.Services],
                        ['Overtime', extra.Overtime],
                        ['Air freight', extra.Expediting],
                        ['Other materials', extra.Materials],
                      ] as const
                    ).map(([label, v]) => (
                      <tr key={label}>
                        <th scope="row">{label}</th>
                        <td>{usd(v)}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr>
                      <th scope="row">Booked to order {ids.maintenance_order}</th>
                      <td>{usd(cost.extra_cost_usd)}</td>
                    </tr>
                    <tr>
                      <th scope="row">Revenue held back while waiting</th>
                      <td>{usd(cost.deferred_revenue_waiting_usd)}</td>
                    </tr>
                  </tfoot>
                </table>
              </div>
            </div>
          </div>
        </Sheet>

        <Sheet id="procurement" paper="canary" copy="Procurement" tables="SAP tables EKKO, EKPO, EKET, EKBE">
          <div className="split">
            <div className="stack">
              <h2>On the day it was ordered, the chance was already {pct(warning.first_day[1] as number)}</h2>
              <p>
                Of {abap_check.lines_observed} earlier order lines from this supplier, half slipped by {abap_check.median_slip} days or more. The ABAP check reads that history while the buyer still has the order on the screen. For this order it expected{' '}
                {day(abap_check.projected)}, {abap_check.days_short} days after the seal was needed.
              </p>
              <p>
                After that, a forecast runs every night. Orders that are still open say something too: they have been late for at least so many days. An average over delivered orders throws that away. A Kaplan-Meier curve, the one used for survival times
                in medicine, keeps it.
              </p>
              <p>The first warning came {warning.days_before_trip} days before the compressor stopped.</p>
            </div>
            <div className="stack wide">
              <ChanceChart points={warning.chance_by_day as Array<[string, number]>} promised={part.promised} needed={part.need_by} />
            </div>
          </div>
          <div className="split even">
            <div className="window">
              <h3>Does the forecast work?</h3>
              <p className="small">
                {int(backtest.forecasts)} forecasts at {backtest.month_ends} month-ends, each made with only what was known on that day.
              </p>
              <div className="numbers" tabIndex={0} role="region" aria-label="Backtest of three forecasting methods">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Method</th>
                      <th scope="col">Right</th>
                      <th scope="col">Late orders caught</th>
                      <th scope="col">Brier score, lower is better</th>
                    </tr>
                  </thead>
                  <tbody>
                    {METHODS.map(([name, key]) => (
                      <tr key={key}>
                        <th scope="row">{name}</th>
                        <td>{key === 'base_rate' ? '' : pct(backtest.right[key])}</td>
                        <td>{key === 'base_rate' ? '' : pct(backtest.late_caught[key])}</td>
                        <td>{dec(backtest.brier[key], 3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="small">
                On {day(pipeline.as_of)}, the last day in the data, {open_now.lines} critical orders were open. {open_now.more_likely_late} of them were more likely late than not.
              </p>
            </div>
            <div className="window">
              <h3>What happens below 50%</h3>
              <ol className="steps">
                <li>At seven every morning a flow asks the semantic model for new risks.</li>
                <li>The maintenance manager gets one question per order: expedite it, use a second source, or accept the risk.</li>
                <li>The buyer receives the decision with the manager&apos;s comment.</li>
                <li>Without an answer in two days, the operations manager is told.</li>
                <li>Every step is logged. If the flow itself fails, the platform team hears about it the same morning.</li>
              </ol>
              <p className="small">
                Built as a <a href={inRepo('power-automate/solution/')}>Power Automate solution</a>.
              </p>
            </div>
          </div>
          <div className="split">
            <div className="stack">
              <h3>A common KPI hides how often suppliers are late</h3>
              <p>
                Suppliers move their dates, and SAP keeps both. Compare the receipt with the latest promise and {pct(on_time.rescheduled)} of {int(on_time.lines)} lines were on time. Compare it with the first promise and it was{' '}
                {pct(on_time.first_promise)}. The report shows both and names the first one as the target.
              </p>
            </div>
            <div className="stack wide">
              <OnTimeChart first={story.trend['On-time delivery'] as Array<[string, number]>} last={story.trend['On-time delivery after rescheduling'] as Array<[string, number]>} />
            </div>
          </div>
        </Sheet>

        <Sheet id="finance" paper="green" copy="Finance" tables="SAP table ACDOCA, daily production report">
          <div className="split">
            <div className="stack">
              <h2>Unit cost rose by about 50 cents twice, for two different reasons</h2>
              <p>In February nothing went wrong. The month has 28 days, most lifting costs stay the same, and fewer barrels had to carry them.</p>
              <p>
                In March the bill for the outage arrived. Without it, a barrel would have cost {usd2(cost.march_unit_cost_without_outage)} and not {usd2(at('Lifting cost per boe', '2026-03'))}.
              </p>
              <p>A single line of unit cost shows the same step in both months. So the model has one measure for each cause, and the two always add up to the change.</p>
            </div>
            <div className="stack wide">
              <BridgeChart months={bridge} />
            </div>
          </div>
          <div className="stack block">
            <h3>Follow a number back to SAP</h3>
            <p className="measure">Pick a measure and a month. Each stage shows how many rows it holds and what they add up to, so a difference has an address.</p>
            <TraceExplorer trace={trace} />
          </div>
        </Sheet>

        <Sheet id="operations" paper="pink" copy="Operations" tables="Twelve flow meters, five balance points, calibration records">
          <div className="split">
            <div className="stack">
              <h2>A condensate meter read {dec(Math.abs(meter.found_error_pct))}% low. The plant itself gave it away.</h2>
              <p>
                Mass has to balance. Each day the twelve readings are adjusted, in proportion to how uncertain they are, until they add up. A meter that needs the same correction day after day is drifting. This one was flagged after {meter.days_to_flag} days,
                when it was off by {dec(Math.abs(meter.error_when_flagged_pct))}%.
              </p>
              <p>
                By the calibration in September, {int(meter.unbilled_tonnes)} tonnes had left without an invoice, worth {usd(Math.round(meter.unbilled_usd / 1000) * 1000)}. Acting on the flag would have saved {usd(Math.round(meter.saved_if_acted_usd / 1000) * 1000)}{' '}
                of it.
              </p>
              <h3>Why a statistician sees this</h3>
              <p>
                National accounts have the same problem: production, income and spending never agree. Stone, Champernowne and Meade published the least-squares answer in 1942, and process engineers use the same step under the name data reconciliation. My own
                field is regional accounts and input-output tables, where supply has to equal use.
              </p>
            </div>
            <div className="stack wide">
              <MeterChart days={meter.daily as Array<[string, number, number, number]>} drift={meter.drift_began} flagged={meter.flagged_on} calibrated={meter.calibrated_on} limit={8} />
            </div>
          </div>
        </Sheet>

        <Sheet id="hse" paper="salmon" copy="HSE" tables="Incident register, hours worked by employees and contractors">
          <div className="split">
            <div className="stack">
              <h2>Was March just bad luck?</h2>
              <p>
                People reported {safety.march} near misses in March. For the hours they worked, {dec(safety.march_expected, 0)} would have been normal. By chance alone, such a month comes about once in {int(1 / safety.chance)}. This one had a major repair and{' '}
                {pct(at('Overtime hours', '2026-03') / at('Overtime hours', '2026-02') - 1)} more overtime, so the HSE manager has a question to ask the crew.
              </p>
              <p>
                Injuries cannot answer it. There were {safety.injuries_in_a_year} in twelve months. A TRIR of {dec(at('TRIR last 12 months', '2026-03'), 2)} from so few cases fits any true rate between {dec(safety.trir_interval[0]!)} and{' '}
                {dec(safety.trir_interval[1]!)}.
              </p>
              <p>Two quiet months lie below the band. That can also mean that people reported less, which is why this measure has no target.</p>
            </div>
            <div className="stack wide">
              <NearMissChart months={safety.months as Array<[string, number, number, number, number]>} usual={safety.usual_rate} special="2026-03" />
            </div>
          </div>
        </Sheet>

        <Sheet id="access" paper="blue" copy="HR" tables="Employee master, time records, access table">
          <div className="split">
            <div className="stack">
              <h2>Four people open the same report</h2>
              <p>
                The rules live in the data, below the report. A site manager gets the rows of one site. Supply chain works without people data. Pay is a hidden column for every role but HR, and a query for it fails instead of returning a blank.
              </p>
              <p>The same rules exist a second time in the warehouse, and in the CDS access controls on the SAP side, so another tool cannot walk around them.</p>
              <p className="small">This switch is a picture of the rules, drawn in your browser. In Power BI the hidden column never leaves the server.</p>
            </div>
            <div className="stack wide">
              <RoleSwitch roles={views} columns={COLUMNS} rows={siteRows} totals={totals} />
            </div>
          </div>
        </Sheet>

        <section id="break">
          <div className="wrap">
            <div className="head">
              <h2>Break the data and see what stops it</h2>
              <p className="lead">
                Anyone can show a report on a good day. Here you choose the bad one. The twelve rules that can hold a release run again on the damaged tables, with the same SQL the nightly pipeline uses. Then the ledger is compared with the totals that SAP
                computed itself.
              </p>
            </div>
            <BreakIt />
          </div>
        </section>

        <section id="report" className="ruled">
          <div className="wrap">
            <div className="head">
              <h2>The report is live</h2>
              <p className="lead">
                It runs in NusaBI, a business intelligence tool that I built. NusaBI understands DAX, so I used it to check the Power BI model: {int(story.pipeline.dax_values)} results from its engine match independent SQL, without a
                difference.
              </p>
            </div>
            <ReportFrame />
            <div className="split even">
              <div className="stack">
                <h3>The board pack</h3>
                <p>
                  One PDF per month, made from the paginated report after the quality gate passes and the CFO approves. <a href="/board-pack-2026-03.pdf">Open the pack for March 2026</a>, the month of the outage.
                </p>
                <h3>The catalog</h3>
                <p>
                  Each of the {pipeline.measures} measures has one definition, one owner and one formula. The warehouse, the Power BI model and this report are generated from it. <a href={inRepo('docs/kpi-catalog.md')}>Read the KPI catalog</a>.
                </p>
              </div>
              <div className="stack">
                <h3>Or ask it from your own assistant</h3>
                <p>The same KPIs answer over the Model Context Protocol. Add this address to Copilot, VS Code or another client. It can read, it cannot write, and it runs without the HR role.</p>
                <McpConsole url={`${site}/api/mcp`} first={first} />
              </div>
            </div>
          </div>
        </section>

        <section id="built">
          <div className="wrap">
            <div className="head">
              <h2>How the data travels</h2>
              <p className="lead">
                {int(pipeline.rows_landed)} rows from {pipeline.entities} sources, once a night. After the run, {pipeline.sap_comparisons} totals are compared with what SAP says about itself. Differences: {pipeline.sap_differences === 0 ? 'none' : pipeline.sap_differences}.
              </p>
            </div>
            <Architecture />
          </div>
        </section>

        <section className="ruled">
          <div className="wrap">
            <div className="split">
              <div className="stack">
                <h2>If you extract from SAP over RFC, look at 31 December 2026</h2>
              </div>
              <div className="stack wide">
                <p className="lead">
                  SAP is closing the ODP interface over RFC to software from other vendors. A pipeline that still reads SAP that way needs another route.
                </p>
                <p>
                  Security note 3748819 of June 2026 makes the system reject such callers. A temporary opt-out, note 3731818, is reported to end on 31 December 2026. The SAP CDC connector of Azure Data Factory and Fabric uses this interface, and Microsoft&apos;s own
                  documentation says so. This project extracts through a Datasphere replication flow and OData instead, and the decision record compares the alternatives.
                </p>
                <p className="links">
                  <a href={inRepo('docs/decisions/001-extraction-path.md')}>Decision record</a>
                  <a href="https://cloud.securitybridge.com/advisory/detail/3748819">Security note 3748819</a>
                  <a href="https://torck.io/en/sap-odp-rfc-block">Timeline of the opt-out</a>
                  <a href="https://learn.microsoft.com/en-us/azure/data-factory/sap-change-data-capture-introduction-architecture">Microsoft on the CDC connector</a>
                </p>
              </div>
            </div>
          </div>
        </section>

        <section className="ruled">
          <div className="wrap">
            <div className="head">
              <h2>What has not happened yet</h2>
              <p className="lead">I built this without a paid tenant from any vendor. That leaves the following steps for a real system.</p>
            </div>
            <dl className="limits">
              <div>
                <dt>SAP S/4HANA</dt>
                <dd>The ABAP ran on an open-source runtime. No view was activated in a system, and no transport was released.</dd>
              </div>
              <div>
                <dt>Datasphere</dt>
                <dd>The view ran on another SQL engine. The replication flow exists as a reviewed specification.</dd>
              </div>
              <div>
                <dt>Microsoft Fabric</dt>
                <dd>Notebooks ran on local Spark, the warehouse on SQL Server 2022. The dataflow and the pipeline have only been published to a stand-in for the API.</dd>
              </div>
              <div>
                <dt>Power BI</dt>
                <dd>Microsoft&apos;s library loads the model and the report files match the schema. Nobody has opened them in Power BI Desktop.</dd>
              </div>
              <div>
                <dt>Power Automate</dt>
                <dd>The solution packs, and the logic ran in a simulator that I wrote. No real approval was sent.</dd>
              </div>
              <div>
                <dt>Scale</dt>
                <dd>{int(pipeline.journal_lines)} ledger lines are small. Partitions and incremental refresh are in place and still have to prove themselves on a real volume.</dd>
              </div>
            </dl>
          </div>
        </section>

        <section id="contact" className="ruled">
          <div className="wrap">
            <div className="split">
              <div className="stack">
                <h2>What I would do in the first 90 days</h2>
                <ol className="plan">
                  <li>
                    <strong>By day 30</strong>
                    One list of every SAP extract, its method, its owner and its readers. The ones on ODP over RFC come first. One finance figure traced from the board slide to the ledger line.
                  </li>
                  <li>
                    <strong>By day 60</strong>
                    The ten KPIs that leadership reads most, each with an owner, a written rule and a test that runs every night. Quality gates on the two models that people rely on.
                  </li>
                  <li>
                    <strong>By day 90</strong>
                    One department&apos;s report taken through development, test, acceptance and production, handed over with a runbook and a training session.
                  </li>
                </ol>
              </div>
              <div className="stack wide about">
                <h2>Who built this</h2>
                <p>
                  I am a statistician and quantitative economist with more than ten years at Statistics Indonesia (BPS), where I work on quarterly regional accounts and economic models. I hold a degree in statistics from Politeknik Statistika STIS and started a
                  full-time master&apos;s in artificial intelligence at Universitas Syiah Kuala in 2026. I have taught statistics and econometrics. I also build my own tools, and NusaBI is one of them.
                </p>
                <p>In official statistics a number has a definition, an owner and a revision policy before anyone sees it. That is the habit I would bring to a reporting team.</p>
                <div className="buttons">
                  <a className="button solid" href={LINKEDIN}>
                    Write to me on LinkedIn
                  </a>
                  <a className="button" href={REPO}>
                    Read the code
                  </a>
                  <a className="button" href={GITHUB}>
                    Other projects
                  </a>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>
      <Bottom />
    </>
  );
}
