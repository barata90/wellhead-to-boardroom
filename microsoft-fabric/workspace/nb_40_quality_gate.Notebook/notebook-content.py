# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "2071b560-791e-5614-81f9-bd65d32bba03",
# META       "default_lakehouse_name": "W2B_Lakehouse",
# META       "default_lakehouse_workspace_id": "00000000-0000-0000-0000-000000000000"
# META     },
# META     "environment": {
# META       "environmentId": "0d14b6ed-9e4a-5503-8040-54af960987b1",
# META       "workspaceId": "00000000-0000-0000-0000-000000000000"
# META     }
# META   }
# META }

# MARKDOWN ********************

# # Quality gate
# Runs every rule in `quality/rules.yml`. A rule is one SQL query that returns the rows breaking it, so the
# same text runs in Spark here, in DuckDB on the project site, and in anyone's SQL editor.
#
# A failed `block` rule stops the pipeline **before** the semantic model is refreshed. Yesterday's report
# stays up and the owner of the rule gets the message. A failed `warn` rule is logged and the run goes on.

# CELL ********************

# MAGIC %run nb_00_shared

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import yaml

with open(os.environ.get("W2B_RULES", "/lakehouse/default/Files/config/rules.yml")) as f:
    rules = yaml.safe_load(f)["rules"]

results = []
for rule in rules:
    failing = spark.sql(rule["sql"].replace(":as_of", f"DATE'{AS_OF}'"))
    keys = [r[0] for r in failing.limit(5).collect()]
    failed = failing.count() if keys else 0
    checked = spark.sql(f"SELECT COUNT(*) FROM {rule['table']}").first()[0]
    results.append((RUN_ID, rule["id"], rule["name"], rule["severity"], rule["owner"], rule["table"], checked, failed,
                    "Pass" if failed == 0 else ("Blocked" if rule["severity"] == "block" else "Warning"), "; ".join(map(str, keys))))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

columns = "run_id string, rule_id string, rule string, severity string, owner string, table_name string, checked_rows long, failed_rows long, status string, examples string"
write_table(spark.createDataFrame(results, columns), "gold.fact_quality_result")

blocked = [r for r in results if r[8] == "Blocked"]
print(f"{len(results)} rules, {sum(r[8] == 'Pass' for r in results)} passed, {sum(r[8] == 'Warning' for r in results)} warnings, {len(blocked)} blocked")
if blocked:
    raise RuntimeError("Quality gate closed: " + " | ".join(f"{r[1]} {r[2]}: {r[7]} rows, e.g. {r[9]}" for r in blocked))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
