import { story } from './data';
import { int } from './format';

export type Level = 'Executed' | 'Validated' | 'Written';

export const LEVELS: Record<Level, string> = {
  Executed: 'It ran here, and a second method or a test confirmed the result.',
  Validated: "The vendor's own compiler, library or schema accepts it. It has not run on the vendor's platform.",
  Written: 'Complete, and waiting for a real system or a real team.',
};

export interface Requirement {
  asks: string;
  here: string;
  level: Level;
  how: string;
  look: Array<[label: string, path: string]>;
}

export const ROLE_MAP: Array<{ area: string; rows: Requirement[] }> = [
  {
    area: 'SAP S/4HANA',
    rows: [
      {
        asks: 'ABAP programs, classes and enhancements',
        here: 'A check that warns the buyer while the order is still open on the screen, called from ME_PROCESS_PO_CUST. The same history logic finds late spares every night. A report lists goods received but not invoiced.',
        level: 'Executed',
        how: 'The classes pass 16 unit tests on an ABAP runtime for Node.js. The BAdI adapter and the report are linted only.',
        look: [['Classes and report', 'sap-s4hana/src/logic/']],
      },
      {
        asks: 'CDS views, associations, annotations, access controls, OData exposure',
        here: '16 extraction views, seven of them with change data capture, one consumption view with 11 access controls behind them, and an OData V4 service.',
        level: 'Validated',
        how: 'abaplint reads all 109 files without a finding. Activation in a real system is still to come.',
        look: [
          ['Extraction views', 'sap-s4hana/src/extraction/'],
          ['Consumption view and service', 'sap-s4hana/src/consumption/'],
        ],
      },
      {
        asks: 'Extractors, authorizations, transports, troubleshooting',
        here: 'Which authorization object guards which view, the transport route, and a decision record on how to extract after SAP closes ODP over RFC to other vendors.',
        level: 'Written',
        how: 'Each decision names the SAP note it rests on.',
        look: [
          ['Security matrix', 'docs/security.md'],
          ['Extraction decision', 'docs/decisions/001-extraction-path.md'],
        ],
      },
    ],
  },
  {
    area: 'SAP Business Data Cloud and Datasphere',
    rows: [
      {
        asks: 'Modeling, data products, row-level access',
        here: 'A view of open purchase commitments, published as a data product with CSN and ORD descriptors and a data access control by plant.',
        level: 'Executed',
        how: "The view's SQL gives the same 9,317 order lines as the Fabric model. Both descriptors match SAP's published schemas.",
        look: [
          ['View', 'sap-business-data-cloud/views/V_PURCHASE_ORDER_COMMITMENT.sql'],
          ['Data product', 'sap-business-data-cloud/data-product/'],
        ],
      },
      {
        asks: 'Source integration, replication, orchestration',
        here: 'The settings of a replication flow for 16 views and the task chain around it. A test keeps them in step with the CDS views and with what Fabric reads.',
        level: 'Written',
        how: 'A flow is created in the Datasphere editor, so this is the reviewed specification.',
        look: [['Replication flow', 'sap-business-data-cloud/replication-flow.yml']],
      },
    ],
  },
  {
    area: 'Microsoft Fabric',
    rows: [
      {
        asks: 'Lakehouse, medallion layers, notebooks in PySpark and Python',
        here: 'Nine notebooks from bronze to gold, a quality gate, a reconciliation with SAP, a meter balance and a delivery forecast.',
        level: 'Executed',
        how: '153,608 rows went through Spark 4 and Spark 3.5 with Delta, and both gave the same 48 tables. All 147 planted errors were found.',
        look: [['Workspace', 'microsoft-fabric/workspace/']],
      },
      {
        asks: 'Warehouse, T-SQL, row and column security',
        here: 'A star schema with 28 declared keys. Publishing runs in transactions, and the ledger rolls back when a single line goes missing.',
        level: 'Executed',
        how: "It ran on SQL Server 2022 and compiles with Microsoft's Fabric Warehouse target, without a warning.",
        look: [['Warehouse project', 'microsoft-fabric/workspace/W2B_Warehouse.Warehouse/']],
      },
      {
        asks: 'Pipelines, Dataflow Gen2, mirroring, APIs, deployment',
        here: 'The daily pipeline, a dataflow for two finance workbooks, open mirroring for a truck-loading system that has no connector, and a release script.',
        level: 'Validated',
        how: "Microsoft's fabric-cicd library published every item to a stand-in for the Fabric API.",
        look: [
          ['Pipeline', 'microsoft-fabric/workspace/pl_daily.DataPipeline/'],
          ['Release script', 'microsoft-fabric/deploy.py'],
          ['Open mirroring', 'microsoft-fabric/open_mirroring.py'],
        ],
      },
    ],
  },
  {
    area: 'Power BI',
    rows: [
      {
        asks: 'Semantic models, DAX, Power Query',
        here: '39 measures with a definition, an owner and a rule each, a calculation group for time, and incremental refresh on the ledger.',
        level: 'Executed',
        how: `The DAX ran in NusaBI and gave the same ${int(story.pipeline.dax_values)} results as independent SQL. The model loads in Microsoft's Tabular Object Model, and its Power Query passes Microsoft's parser.`,
        look: [
          ['Model in TMDL', 'power-bi/Sambuk Upstream.SemanticModel/'],
          ['KPI catalog', 'docs/kpi-catalog.md'],
        ],
      },
      {
        asks: 'Row-level and object-level security, reports, apps',
        here: 'Four roles. Site managers come from an access table, pay is hidden from every role but HR. A report of six pages, one per audience.',
        level: 'Validated',
        how: "The report files match Microsoft's public schemas. The live version on this site is the same report in NusaBI.",
        look: [['Report in PBIR', 'power-bi/Sambuk Upstream.Report/']],
      },
      {
        asks: 'Paginated reports',
        here: 'The board pack, with the month as a parameter.',
        level: 'Executed',
        how: 'A report engine rendered the RDL file. The PDF is on this site.',
        look: [['Board pack', 'power-bi/Board pack.PaginatedReport/']],
      },
    ],
  },
  {
    area: 'Power Automate',
    rows: [
      {
        asks: 'Approvals, notifications, scheduled refresh and publishing, logging, exception handling',
        here: 'Three flows. One asks for a decision on late spares, one sends the board pack after the CFO approves it, one reports the result of the nightly run without crying wolf.',
        level: 'Validated',
        how: "Microsoft's CLI packs the solution. The logic ran in a simulator with approvals, time-outs and failures; it exposed a design fault, now fixed.",
        look: [
          ['Solution', 'power-automate/solution/'],
          ['Simulator', 'power-automate/simulator/flowsim.py'],
        ],
      },
    ],
  },
  {
    area: 'Data quality and governance',
    rows: [
      {
        asks: 'Validating outputs against source systems',
        here: 'Ledger totals by company and month are compared with control totals that SAP computes itself, in two layers of the lakehouse.',
        level: 'Executed',
        how: '138 comparisons, no difference.',
        look: [['Reconciliation', 'microsoft-fabric/workspace/nb_50_reconcile.Notebook/']],
      },
      {
        asks: 'KPI definitions, business rules, access by role',
        here: 'One contract file feeds the warehouse, the Power BI model, the NusaBI report and the catalog, so a definition cannot differ between them.',
        level: 'Executed',
        how: '16 quality rules, each with an owner. 12 of them hold the release when they fail.',
        look: [
          ['Contract', 'kpi/catalog.yml'],
          ['Rules', 'quality/rules.yml'],
        ],
      },
    ],
  },
  {
    area: 'Delivery and support',
    rows: [
      {
        asks: 'Azure DevOps, Git, testing, promotion, Key Vault',
        here: 'Check, test and production stages. Secrets stay in Key Vault, and production waits for an approval.',
        level: 'Validated',
        how: 'The YAML matches the Azure Pipelines schema. The same checks run on GitHub for this repository.',
        look: [
          ['Pipeline', 'azure-devops/azure-pipelines.yml'],
          ['Tests', 'tests/'],
        ],
      },
      {
        asks: 'UAT, documentation, training, support after release',
        here: 'An acceptance script per department, a runbook for the night something fails, a short user guide and the KPI catalog.',
        level: 'Written',
        how: 'Real users have not signed it yet.',
        look: [
          ['Runbook', 'docs/runbook.md'],
          ['Acceptance test', 'docs/acceptance-test.md'],
          ['User guide', 'docs/user-guide.md'],
        ],
      },
    ],
  },
  {
    area: 'Listed as an advantage',
    rows: [
      {
        asks: 'Pandas, NumPy, Seaborn, R and ggplot2',
        here: 'A survival model for deliveries, a least-squares balance for meters, and figures in both languages.',
        level: 'Executed',
        how: 'The forecast was checked on 631 past cases.',
        look: [
          ['Python', 'python/w2b/'],
          ['R', 'r/figures.R'],
        ],
      },
      {
        asks: 'MCP servers',
        here: 'Six tools that answer questions about the KPIs from Copilot, VS Code or any other MCP client. You can call it from this page.',
        level: 'Executed',
        how: 'It is running at /api/mcp.',
        look: [['Server', 'site/src/app/api/mcp/route.ts']],
      },
      {
        asks: 'Snowflake',
        here: "A secure share of monthly production and cost for a joint-venture partner, limited to the partner's own site.",
        level: 'Validated',
        how: 'The statements ran in an emulator. The row access policy itself needs a real account.',
        look: [['Share', 'snowflake/partner_share.sql']],
      },
    ],
  },
];
