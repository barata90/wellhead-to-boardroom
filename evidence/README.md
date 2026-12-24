# Evidence

Files written by the code, committed so that anybody can compare them with a run of their own. `make data && make test` produces them again, and the GitHub workflow fails when they differ.

| File | Written by | What it shows |
|---|---|---|
| `abap_run.json` | `python/w2b/land.py`, which runs `sap-s4hana/tools/run_in_node.mjs` | Results of the ABAP classes on the generated tables: control totals and the late-spare check |
| `story.json` | `python/w2b/story.py` | Every number quoted in the README and on the site |
| `trace.json` | `python/w2b/trace.py` | Three measures, month by month, at each stage from the source to the report |
| `dax_nusabi.json` | NusaBI, see below | Every measure in total, by month, by site, and by month and site, computed from its DAX |

## How the DAX was checked

Power BI Desktop runs on Windows with a license, so it was not available here. The measures were checked by three engines that share no code:

1. **NusaBI** reads the DAX from `kpi/catalog.yml` and runs it on the model tables. NusaBI is my own business intelligence tool with a DAX parser and compiler. Its source is private, so its results are committed as `dax_nusabi.json`.
2. **DuckDB** computes the same figures from the gold tables with SQL that is built from the components in the catalog, without looking at the DAX (`python/w2b/measures.py`).
3. **SQL Server 2022** computes them in the warehouse with the view and the function that the board pack uses.

`tests/test_measures.py` compares 1 with 2: 2,906 values, no difference above rounding. `tests/test_warehouse.py` compares 3 with 1, by month and site: 1,904 of the same values, no difference.

What this does not show: how the Power BI engine itself behaves with these measures, and how fast.

## The words used for evidence

| Word | Meaning |
|---|---|
| Executed | It ran, and a second method or a test confirmed the result |
| Validated | The vendor's own compiler, library or schema accepts it. It has not run on the vendor's platform |
| Written | Complete, and waiting for a real system or a real team |
