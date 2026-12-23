# 002. Import mode for the semantic model

**Status:** accepted, November 2026.

## The situation

Fabric offers Direct Lake: Power BI reads the Delta tables without a copy. It is fast to refresh and saves memory. The model could also import the data, as Power BI has always done.

## What decided it

| Question | Direct Lake | Import |
|---|---|---|
| Refresh | seconds, no copy | minutes, once a night |
| Row and column rules | depends on the variant: on the SQL endpoint it falls back to DirectQuery, on OneLake it needs OneLake security | the model has its own rules, tested against those of the warehouse |
| A run that fails halfway | the report can show new tables next to old ones | the report keeps the last complete refresh |
| Data volume today | far below any limit | far below any limit |
| Works without Fabric capacity | no | yes |

The third line decided it. The board reads these numbers once a month, and finance reads them every morning. Yesterday's complete picture is worth more to both than a picture that is half from today.

## The decision

Import mode. The ledger has an incremental refresh policy, so only the last months are read again. Everything else is small.

## When to change it

- The ledger grows beyond what the nightly window can import.
- Somebody needs figures during the day. The meter balance is the likely first case.

The model is generated from `kpi/model.yml`, so switching the storage mode is a change in one program, `power-bi/tools/ModelBuilder`. The measures stay as they are.
