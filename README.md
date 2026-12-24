# Wellhead to boardroom

A $186,000 compressor seal arrived 41 days late. Waiting for it held back $8.2 million of revenue. This repository follows that one purchase order from the SAP tables to the board report, through every department it touched.

**[Open the site](https://wellhead-to-boardroom.vercel.app)** for the story, a live report, and a lab where you can break the data and watch which rule stops it.

[![The first page: a purchase order on carbon-copy paper, one copy per department](docs/figures/site.png)](https://wellhead-to-boardroom.vercel.app)

It is a work sample for a data analyst role on SAP S/4HANA, SAP Datasphere, Microsoft Fabric, Power BI and Power Automate. Sambuk Energy is an invented gas company. The data is synthetic: 23 months, three sites, 153,608 rows from 29 sources, with 147 errors planted on purpose. The code is real, and it computed every number on the site.

## What is here

| Folder | Content |
|---|---|
| [`sap-s4hana/`](sap-s4hana) | 16 CDS extraction views with access controls, a consumption view, an OData service, ABAP classes with unit tests, a BAdI adapter and an ALV report, in abapGit layout |
| [`sap-business-data-cloud/`](sap-business-data-cloud) | Replication flow, a view of purchase commitments, a data product with CSN and ORD descriptors, row-level access |
| [`microsoft-fabric/`](microsoft-fabric) | Nine notebooks from bronze to gold, a warehouse project, the daily pipeline, a dataflow, open mirroring and the release script |
| [`power-bi/`](power-bi) | Semantic model in TMDL with 39 measures and four roles, a report in PBIR, the board pack as a paginated report |
| [`power-automate/`](power-automate) | Three flows as a solution, and the simulator that tests them |
| [`azure-devops/`](azure-devops) | Check, test and production stages, with secrets from Key Vault |
| [`kpi/`](kpi) | The contract: tables, relationships, roles, components and measures. The warehouse, the model, the report and the catalog are generated from it |
| [`quality/`](quality) | 16 rules, and twelve ways to break them |
| [`python/`](python), [`r/`](r), [`snowflake/`](snowflake) | Data generator, statistics, figures, and a share for a partner |
| [`site/`](site) | The site, with the MCP server at `/api/mcp` |
| [`docs/`](docs) | [Decisions](docs/decisions), [KPI catalog](docs/kpi-catalog.md), [security](docs/security.md), [release](docs/release.md), [runbook](docs/runbook.md), [acceptance test](docs/acceptance-test.md), [user guide](docs/user-guide.md) |

## How far it was tested

[![checks](https://github.com/barata90/wellhead-to-boardroom/actions/workflows/checks.yml/badge.svg)](https://github.com/barata90/wellhead-to-boardroom/actions/workflows/checks.yml)

| Part | Check | Result |
|---|---|---|
| Measures | DAX in one engine against SQL in two others | 2,906 values match in DuckDB, 1,904 of them in SQL Server too, no difference |
| Ledger | rows and debits against control totals computed in ABAP | 138 comparisons, no difference |
| Planted errors | quality rules, quarantine and repairs | 147 of 147 found |
| Notebooks | Spark 4.0 and Spark 3.5, the versions behind Fabric runtimes 2.0 and 1.3 | the same 48 tables from both |
| ABAP and CDS | abaplint, and ABAP Unit on an open-source runtime | 109 files without a finding, 16 tests pass |
| Warehouse | compiled for Fabric, executed on SQL Server 2022 | no warning; 28 keys hold |
| Semantic model | loaded with Microsoft's Tabular Object Model | no error |
| Power Query | parsed with Microsoft's own parser | 25 scripts, no error |
| Datasphere view | compared with the Fabric model | the same 9,317 order lines |
| Flows | packed with Microsoft's CLI, run in a simulator | 19 tests pass |
| Delivery forecast | 631 past forecasts, each with only what was known that day | right in 77% of cases, 63% of late orders caught |

At every push GitHub generates the data again on a new machine, runs the notebooks and the tests, and stops if a committed number differs from its own. Two things are not repeated there: the second run on Spark 3.5, and the DAX engine. NusaBI's source is private, so its results are committed as a file.

The tests found real faults, and the fixes are in the history. Orders promised for next year had disappeared from every report, because the calendar ended too early. A month without production showed a unit cost. An approval that timed out marked the whole flow as failed.

One fault passed every test. The rolling injury rate went on for eleven months after the data ended, and DAX and SQL agreed on it, because both had the same wrong definition. It only showed on the chart. Comparing engines proves the calculation, not the definition, so a test now checks that no measure about the past has a value in the future.

## What has not run on a real system

I had no paid tenant from any vendor. No view was activated in S/4HANA, no notebook ran on a Fabric capacity, nobody opened the model in Power BI Desktop, no real approval was sent, and the Snowflake row access policy has never been executed. [`evidence/README.md`](evidence/README.md) says what each check proves and what it does not.

## Run it yourself

You need Python 3.12, Java 17 or 21, Node.js 22 or newer, and SQL Server 2022 in a container for the warehouse tests.

```bash
make setup      # Python and Node packages
make data       # generate the company, run the ABAP and the notebooks, compute the evidence; about four minutes

docker run -d -p 14333:1433 -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD=Local-Test-Only-2026! mcr.microsoft.com/mssql/server:2022-latest
make test

make site       # or: cd site && npm run dev
```

## Ask it from an assistant

Add `https://wellhead-to-boardroom.vercel.app/api/mcp` as an MCP server in Claude, VS Code or another client, then ask "Why did unit cost rise in March 2026?" or "Which critical orders will probably be late?". It has six read-only tools.

## About

Built by [Barata Amrin](https://www.linkedin.com/in/barata-a-81b051b6/), statistician at Statistics Indonesia, with Claude as pair programmer. The live report runs in NusaBI, my own business intelligence tool; only its compiled build is included in `site/public/report`.

SAP, Microsoft and Snowflake own their product names and have no connection with this project. `tests/sap-schemas` holds SAP's public schemas under the Apache License 2.0.
