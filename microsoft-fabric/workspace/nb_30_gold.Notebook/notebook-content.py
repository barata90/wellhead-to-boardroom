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

# # Gold: the star schema that Power BI reads
# Seven dimensions, eleven facts, one grain per fact. Names are the ones people use in meetings.
#
# Business rules that change a number are written next to the line that applies them and listed in
# `docs/kpi-catalog.md` with their owner.

# CELL ********************

# MAGIC %run nb_00_shared

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

silver = lambda name: spark.table(f"silver.{name}")
as_of = F.lit(AS_OF)
site_of = silver("plant").select("plant", F.when(F.col("plant") == "2100", "HAZ").when(F.col("plant") == "3100", "RIM").otherwise("HQO").alias("site_id"))
with_site = lambda df, column="plant": df.join(F.broadcast(site_of.withColumnRenamed("plant", column)), column, "left").drop(column)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Dimensions

# CELL ********************

# The calendar runs to the end of the year of the last promised delivery. A date without a calendar row would
# drop out of every report that joins on it (rule Q16 checks this).
days = spark.sql("""SELECT explode(sequence(DATE'2025-01-01', to_date(concat(year(MAX(GREATEST(promised_date, COALESCE(rescheduled_date, promised_date)))), '-12-31')))) AS date
                    FROM silver.po_schedule""")
write_table(days.select(
    "date", F.year("date").alias("year"), F.concat(F.year("date"), F.lit(" Q"), F.quarter("date")).alias("quarter"), F.month("date").alias("month_no"),
    F.trunc("date", "month").alias("month_start"), F.date_format("date", "yyyy-MM").alias("year_month"), F.date_format("date", "MMM yyyy").alias("month"),
    (F.last_day("date") <= as_of).alias("is_closed_month")), "gold.dim_date")

write_table(with_site(silver("plant").withColumn("plant_code", F.col("plant"))).select("site_id", "site", "plant_code", "company_code", "company"), "gold.dim_site")
write_table(silver("gl_account").select("gl_account", "account", "category", "statement"), "gold.dim_account")
write_table(with_site(silver("cost_center")).select("cost_center", "cost_center_name", "department", F.col("site_id").alias("cost_center_site")), "gold.dim_cost_center")
write_table(silver("supplier").select("supplier_id", "supplier", "country", "industry"), "gold.dim_supplier")
write_table(silver("material").select("material_id", "material", "material_group", "is_critical", "planned_days"), "gold.dim_material")
write_table(with_site(silver("equipment")).select("equipment_id", "tag", "equipment", "equipment_class", "functional_location", "criticality",
                                                  F.col("site_id").alias("equipment_site")), "gold.dim_equipment")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Finance
# Amounts keep the ledger's sign: a debit is positive, so cost is positive and revenue is negative.
# Measures flip revenue once, in the semantic model, and nowhere else.

# CELL ********************

write_table(with_site(silver("journal")).select(
    "posting_date", "site_id", "company_code", "fiscal_year", "period", "document_no", "line_no", "document_type", "gl_account", "cost_center",
    "supplier_id", "material_id", "order_no", "po_no", "po_item", "debit_credit", "amount_usd", "amount_local", "currency_local", "item_text"), "gold.fact_journal")
write_table(with_site(silver("budget")), "gold.fact_budget")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Purchase order lines
# * **Late** means after `promised_date`, the first commitment. Measured on the rescheduled date the
#   same orders look far better, because moving the date is how a late line stops looking late.
# * A line that has not arrived is late from the day after its promise, not only once it arrives.
# * Lines promised for a later date are not due and stay out of the on-time rate.
# * Value is converted at the rate of the order month.

# CELL ********************

receipts = (silver("po_history").filter("event = 'Goods receipt'").groupBy("po_no", "po_item")
            .agg(F.max("posting_date").alias("last_receipt"), F.sum("amount_local").alias("received_usd")))
rate = silver("exchange_rate").withColumnRenamed("currency", "rate_currency")

lines = (silver("purchase_order_item")
         .join(silver("po_schedule"), ["po_no", "po_item"])
         .join(silver("requirement"), ["po_no", "po_item"], "left")
         .join(receipts, ["po_no", "po_item"], "left")
         .join(F.broadcast(rate), (F.col("currency") == F.col("rate_currency")) & (F.trunc("po_date", "month") == F.col("valid_from")), "left")
         .join(F.broadcast(silver("material").select("material_id", "is_critical")), "material_id", "left"))

received = F.when(F.col("is_delivered"), F.col("last_receipt"))
end = F.coalesce(received, as_of)
write_table(with_site(lines).select(
    "po_no", "po_item", "line_type", "po_date", "supplier_id", "material_id", "material_group", "item_text", "site_id",
    F.coalesce("is_critical", F.lit(False)).alias("is_critical"), "order_qty",
    (F.col("net_amount") * F.coalesce("usd_per_unit", F.lit(1))).cast("decimal(18,2)").alias("net_value_usd"),
    "promised_date", "rescheduled_date", "need_by_date", received.alias("received_date"), "order_no",
    received.isNull().alias("is_open"),
    (F.col("promised_date") <= as_of).alias("is_due"),
    F.greatest(F.datediff(end, "promised_date"), F.lit(0)).alias("days_late"),
    (end > F.col("promised_date")).alias("is_late"),
    (end > F.col("rescheduled_date")).alias("is_late_after_reschedule"),
    F.coalesce(end > F.col("need_by_date"), F.lit(False)).alias("misses_need_by")), "gold.fact_po_line")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Operations

# CELL ********************

production = with_site(silver("production"))
write_table(production.select(
    F.col("prod_date").alias("date"), "site_id", "product", "uom", F.col("volume"), (F.col("volume") * F.col("boe_per_unit")).alias("produced_boe"),
    (F.col("deferred_volume") * F.col("boe_per_unit")).alias("deferred_boe"), "flared_mmscf"), "gold.fact_production")

# The log records lost gas. Condensate and LPG are lost with it, so the day's deferred boe is shared out by gas volume.
site_day = production.groupBy("prod_date", "site_id").agg(F.sum(F.col("deferred_volume") * F.col("boe_per_unit")).alias("day_boe"))
log = with_site(silver("deferment")).withColumn("share", F.col("gas_mmscf") / F.sum("gas_mmscf").over(Window.partitionBy("defer_date", "site_id")))
gas_side = (log.join(site_day, (log.defer_date == site_day.prod_date) & (log.site_id == site_day.site_id))
               .select(log.defer_date.alias("date"), log.site_id, "reason", "equipment_id", (F.col("share") * F.col("day_boe")).alias("deferred_boe")))
oil_side = (site_day.filter("site_id = 'RIM' AND day_boe > 0")
                    .select(F.col("prod_date").alias("date"), "site_id", F.lit("Well downtime").alias("reason"), F.lit(None).cast("string").alias("equipment_id"), F.col("day_boe").alias("deferred_boe")))
write_table(gas_side.unionByName(oil_side), "gold.fact_deferment")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Maintenance
# A preventive order is compliant when it is completed within seven days of its due date. Orders that are
# not due yet, or still inside the seven days, are left out of the rate.

# CELL ********************

order_cost = (spark.table("gold.fact_journal").join(F.broadcast(spark.table("gold.dim_account")), "gl_account")
              .filter("statement = 'Lifting cost' AND order_no IS NOT NULL").groupBy("order_no").agg(F.sum("amount_usd").alias("cost_usd")))
limit = F.date_add("due_date", 7)
write_table(with_site(silver("maintenance_order")).join(silver("malfunction").select("order_no", "down_from", "down_to", "downtime_hours"), "order_no", "left")
            .join(order_cost, "order_no", "left").select(
    "order_no", "order_text", "site_id", "equipment_id", "created_date", "due_date", "completed_date",
    F.when(F.col("order_type") == "PM02", "Preventive").otherwise("Breakdown").alias("order_type"),
    F.when(F.col("order_type") != "PM02", "Not planned").when(F.col("completed_date") <= limit, "On time").when(limit < as_of, "Late").otherwise("Not due").alias("compliance"),
    "down_from", "down_to", F.coalesce("downtime_hours", F.lit(0)).cast("double").alias("downtime_hours"),
    F.coalesce("cost_usd", F.lit(0)).cast("decimal(18,2)").alias("cost_usd")), "gold.fact_maintenance_order")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Safety and people

# CELL ********************

recordable = ["Medical treatment", "Restricted work", "Lost time injury"]
write_table(with_site(silver("hse_event")).select("incident_no", F.col("event_date").alias("date"), "site_id", "event_type", "workforce",
    F.col("event_type").isin(recordable).alias("is_recordable"), (F.col("event_type") == "Lost time injury").alias("is_lost_time")), "gold.fact_safety_event")
write_table(with_site(silver("hse_hours")).select("month_start", "site_id", "workforce", "hours"), "gold.fact_exposure_hours")

months = spark.table("gold.dim_date").filter("is_closed_month").select("month_start").distinct()
people = with_site(silver("employee"))
on_payroll = people.join(months, (F.col("hire_date") <= F.last_day("month_start")) & (F.col("leave_date").isNull() | (F.col("leave_date") > F.last_day("month_start"))))
overtime = silver("overtime").join(people.select("person_id", "site_id", "job_family", "is_uae_national"), "person_id").groupBy("month_start", "site_id", "job_family", "is_uae_national").agg(F.sum("overtime_hours").alias("overtime_hours"))
write_table(on_payroll.groupBy("month_start", "site_id", "job_family", "is_uae_national")
            .agg(F.count("*").alias("headcount"), F.sum("base_salary_usd").alias("base_salary_usd"))
            .join(overtime, ["month_start", "site_id", "job_family", "is_uae_national"], "full")
            .fillna(0, ["headcount", "base_salary_usd", "overtime_hours"]), "gold.fact_workforce")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

for t in spark.catalog.listTables("gold"):
    print(f"{t.name:26s} {spark.table('gold.' + t.name).count():>8,}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
