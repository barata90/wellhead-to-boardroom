import { inRepo } from '@/lib/data';

interface Stop {
  name: string;
  what: string;
  path?: string;
}

const COLUMNS: Array<{ title: string; stops: Stop[] }> = [
  {
    title: 'Where it starts',
    stops: [
      { name: 'SAP S/4HANA', what: 'Ledger, orders, maintenance and master data through 16 CDS extraction views', path: 'sap-s4hana/src/extraction/' },
      { name: 'Truck loading', what: 'A plant system that has no connector' },
      { name: 'Field, HSE and HR files', what: 'Daily and monthly, as their owners send them' },
      { name: 'Two finance workbooks', what: 'Budget and conversion factors' },
    ],
  },
  {
    title: 'How it travels',
    stops: [
      { name: 'Datasphere replication flow', what: 'Initial load, then changes every hour. No ODP over RFC.', path: 'sap-business-data-cloud/replication-flow.yml' },
      { name: 'OData V4 with delta links', what: 'Exchange rates and plants, without another license', path: 'microsoft-fabric/workspace/nb_15_odata_delta.Notebook/' },
      { name: 'Open mirroring', what: 'Truck tickets, seconds after loading', path: 'microsoft-fabric/open_mirroring.py' },
      { name: 'Dataflow Gen2', what: 'Workbooks that finance keeps editing', path: 'microsoft-fabric/workspace/df_reference_files.Dataflow/' },
    ],
  },
  {
    title: 'Fabric lakehouse',
    stops: [
      { name: 'Bronze', what: 'What arrived, exactly as it arrived', path: 'microsoft-fabric/workspace/nb_10_bronze.Notebook/' },
      { name: 'Silver', what: 'Duplicates out, units and signs right, every repair marked', path: 'microsoft-fabric/workspace/nb_20_silver.Notebook/' },
      { name: 'Gold', what: 'A star schema, the meter balance and the delivery forecast', path: 'microsoft-fabric/workspace/nb_30_gold.Notebook/' },
      { name: 'Quality gate', what: 'One failed rule here, and yesterday’s report stays', path: 'microsoft-fabric/workspace/nb_40_quality_gate.Notebook/' },
    ],
  },
  {
    title: 'What it feeds',
    stops: [
      { name: 'Fabric Warehouse', what: 'Each publishing step changes all of its tables or none', path: 'microsoft-fabric/workspace/W2B_Warehouse.Warehouse/' },
      { name: 'Semantic model', what: '39 measures, four roles', path: 'power-bi/Sambuk Upstream.SemanticModel/' },
      { name: 'Report and board pack', what: 'Six pages for the week, one PDF for the month', path: 'power-bi/Sambuk Upstream.Report/' },
      { name: 'Power Automate', what: 'Decisions on late spares, approval of the pack, news when a run fails', path: 'power-automate/solution/' },
    ],
  },
];

export function Architecture() {
  return (
    <div className="route">
      {COLUMNS.map((c) => (
        <div key={c.title} className="leg">
          <h3>{c.title}</h3>
          <ul>
            {c.stops.map((s) => (
              <li key={s.name} className={s.name === 'Quality gate' ? 'gate' : undefined}>
                <strong>{s.path ? <a href={inRepo(s.path)}>{s.name}</a> : s.name}</strong>
                <span>{s.what}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}
