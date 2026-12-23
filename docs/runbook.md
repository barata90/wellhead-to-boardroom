# Runbook: the nightly run

Everything here can be done without calling the author. If a step does not work as written, fix the step.

| Time (Gulf) | What runs | Where to look |
|---|---|---|
| 02:00 | Datasphere task chain `TC_W2B_NIGHTLY` | Datasphere, Data Integration Monitor |
| 05:30 | Fabric pipeline `pl_daily` | Fabric, Monitor |
| about 06:00 | semantic model refreshed, result sent to Teams | channel Data platform |
| 07:00 | flow `CriticalSpareAtRisk` | SharePoint lists "Flow log" and "Spare decisions" |
| 08:00 on working days | flow `PublishTheBoardPack`, which does something only on a day in "Closing calendar" | SharePoint list "Flow log" |

## When a message arrives

The message names the first activity that failed. A failed run never changes the report. It keeps the last complete refresh, so there is time to look.

### Bronze failed

*Usually:* a file or a batch is missing.

1. Open `ops.ingest_log` in the lakehouse and compare the row counts with the previous version of the table (`VERSION AS OF`). The source with a gap stands out.
2. SAP source: check the replication flow in Datasphere. Status "Retrying" often means no free batch work process in S/4HANA; Basis can see it in SM50.
3. Other source: ask the owner for the file, put it in the landing folder and run the pipeline again. The KPI catalog names the owner of every figure that depends on it.

The pipeline can run twice. Bronze is rebuilt from what has landed, silver keeps one copy per key, and publishing the same night a second time changes nothing.

### Quality gate failed

*Meaning:* a rule marked `block` found rows. The message holds the rule, the count and five keys.

1. Look up the rule in `quality/rules.yml`. It has an owner and one sentence on why it matters.
2. Run its SQL in the lakehouse to see all rows.
3. The owner decides. Either the source is corrected and the pipeline runs again, or a correction is entered in the steward file with a reason and a name. Silver applies it by key.
4. Do not change the rule to get through the night. If the rule is wrong, that is a pull request with the owner as reviewer.

### Reconcile with SAP failed

*Meaning:* the ledger in Fabric does not add up to what SAP counted itself. The message gives company code, period and both differences.

| Rows | Debits | Likely cause |
|---|---|---|
| fewer | lower | a batch is missing, or a document was posted after the control total. Refresh the totals first |
| more | higher | a batch arrived twice and the key does not separate the copies |
| equal | different | an amount changed, or a currency was read from the wrong field |

For the first case, let the replication flow catch up and recompute the totals of the year with `ZCL_W2B_CONTROL_TOTALS`, methods `JOURNAL` and `SAVE`. Then rerun from Bronze.

### A publish step failed

Each publish procedure is one transaction. It rolled back, and the warehouse holds yesterday's tables. The reason is in `ops.publish_log`. The usual one is a new value that is longer than its column, or a gap in a column that may not be empty. Fix the source or the column, then rerun from "Publish dimensions".

### The model refresh failed

1. Fabric capacity over its limit: the metrics app shows it. Wait, then refresh the model alone.
2. A renamed column: the pull request checks should have caught it. Release the previous commit, then find out why they did not.

### A flow failed

The flow writes the failed step to "Flow log" and mails the platform team itself. If an approval expired, nothing is broken: the operations manager was told, and "Spare decisions" shows the status "Escalated".

## Every month

- Close: after finance closes the period, compare revenue and lifting cost with the trial balance. Two figures, five minutes.
- Read the rules with status "Warning". A warning that has been there for three months is either not a problem or not being solved.
- Look at the calibration of the delivery forecast. If fewer than 60% of the "80 to 100%" orders arrive in time, the suppliers have changed.

## Once a year

- Extend nothing by hand: the calendar reaches the end of the year of the last promised date, and rule Q16 watches it.
- Review the access table with every site manager.
- Check the SAP and Microsoft notes in `docs/decisions/001-extraction-path.md`.
