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

# # Silver: one clean row per business fact
# Types, keys and names are settled here. SAP quirks end in this notebook:
#
# * `DATS` strings become dates, and eight zeros become null
# * leading zeros go, so a supplier is `100017` and not `0000100017`
# * `TCURR-GDATU` is stored as `99999999 - yyyymmdd` and is turned back
# * the replication stream is reduced to the newest image of each key
#
# Rows that cannot be trusted go to `quarantine.rejected` with a reason.

# CELL ********************

# MAGIC %run nb_00_shared

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

spark.sql("DROP TABLE IF EXISTS quarantine.rejected")
bronze = lambda name: spark.table(f"bronze.{name}").drop("_source", "_ingested_at", "_run_id")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Finance

# CELL ********************

journal = latest(bronze("sap_journal_item"), "Ledger", "CompanyCode", "FiscalYear", "AccountingDocument", "LedgerGLLineItem").select(
    F.col("CompanyCode").alias("company_code"),
    F.col("FiscalYear").cast("int").alias("fiscal_year"),
    F.col("AccountingDocument").alias("document_no"),
    F.col("LedgerGLLineItem").alias("line_no"),
    F.col("AccountingDocumentType").alias("document_type"),
    sap_date("PostingDate").alias("posting_date"),
    F.col("FiscalPeriod").alias("period"),
    short_id("GLAccount").alias("gl_account"),
    short_id("CostCenter").alias("cost_center"),
    F.nullif(F.trim("Plant"), F.lit("")).alias("plant"),
    short_id("Supplier").alias("supplier_id"),
    short_id("Material").alias("material_id"),
    short_id("OrderID").alias("order_no"),
    short_id("PurchasingDocument").alias("po_no"),
    F.nullif(F.col("PurchasingDocumentItem").cast("int"), F.lit(0)).alias("po_item"),
    F.col("DebitCreditCode").alias("debit_credit"),
    F.col("AmountInCompanyCodeCurrency").cast("decimal(18,2)").alias("amount_local"),
    F.col("CompanyCodeCurrency").alias("currency_local"),
    F.col("AmountInGlobalCurrency").cast("decimal(18,2)").alias("amount_usd"),
    F.trim("DocumentItemText").alias("item_text"),
)
write_table(journal, "silver.journal")

rates = bronze("sap_exchange_rate").select(
    F.col("SourceCurrency").alias("currency"),
    F.to_date((F.lit(99999999) - F.col("InvertedValidityDate").cast("int")).cast("string"), "yyyyMMdd").alias("valid_from"),
    F.col("AbsoluteExchangeRate").cast("decimal(12,5)").alias("usd_per_unit"),
)
write_table(rates, "silver.exchange_rate")

write_table(bronze("sap_control_total").select(
    F.trim("ExtractionObject").alias("object"), F.col("OrganizationalUnit").alias("org_unit"), F.col("FiscalYear").cast("int").alias("fiscal_year"),
    F.col("FiscalPeriod").alias("period"), F.col("NumberOfRows").cast("long").alias("row_count"),
    F.col("DebitInCompanyCodeCurrency").cast("decimal(20,2)").alias("debit_local"), F.col("DebitInGlobalCurrency").cast("decimal(20,2)").alias("debit_usd")), "silver.control_total")

write_table(bronze("other_budget").select(F.col("MONTH").alias("month_start"), F.col("PLANT").alias("plant"), short_id("RACCT").alias("gl_account"),
                                          F.col("BUDGET_USD").cast("decimal(18,2)").alias("budget_usd")), "silver.budget")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Purchasing
# Two delivery dates are kept on purpose. `promised_date` is what the supplier first committed to
# (`EKET-SLFDT`). `rescheduled_date` is what the order shows today (`EKET-EINDT`).

# CELL ********************

write_table(latest(bronze("sap_purchase_order_item"), "PurchaseOrder", "PurchaseOrderItem").select(
    short_id("PurchaseOrder").alias("po_no"), F.col("PurchaseOrderItem").cast("int").alias("po_item"), F.col("CompanyCode").alias("company_code"),
    F.trim("PurchaseOrderType").alias("po_type"), sap_date("PurchaseOrderDate").alias("po_date"), short_id("Supplier").alias("supplier_id"),
    F.when(F.col("PurchaseOrderItemCategory") == "9", "Service").otherwise("Stock").alias("line_type"),
    short_id("Material").alias("material_id"), F.trim("PurchaseOrderItemText").alias("item_text"), F.trim("MaterialGroup").alias("material_group"),
    F.col("Plant").alias("plant"), F.col("OrderQuantity").cast("decimal(13,3)").alias("order_qty"), F.col("NetAmount").cast("decimal(18,2)").alias("net_amount"),
    F.col("DocumentCurrency").alias("currency"), (F.trim("IsCompletelyDelivered") == "X").alias("is_delivered")), "silver.purchase_order_item")

write_table(latest(bronze("sap_po_schedule_line"), "PurchaseOrder", "PurchaseOrderItem", "ScheduleLine").select(
    short_id("PurchaseOrder").alias("po_no"), F.col("PurchaseOrderItem").cast("int").alias("po_item"),
    sap_date("SchedLineStscDeliveryDate").alias("promised_date"), sap_date("ScheduleLineDeliveryDate").alias("rescheduled_date")), "silver.po_schedule")

write_table(latest(bronze("sap_po_history"), "PurchaseOrder", "PurchaseOrderItem", "AccountAssignmentNumber", "PurchasingHistoryDocumentType",
                   "PurchasingHistoryDocumentYear", "PurchasingHistoryDocument", "PurchasingHistoryDocumentItem").select(
    short_id("PurchaseOrder").alias("po_no"), F.col("PurchaseOrderItem").cast("int").alias("po_item"),
    F.when(F.col("PurchasingHistoryDocumentType") == "1", "Goods receipt").otherwise("Invoice").alias("event"),
    F.col("PurchasingHistoryDocumentYear").cast("int").alias("fiscal_year"), F.col("PurchasingHistoryDocument").alias("document_no"), F.col("Plant").alias("plant"),
    sap_date("PostingDate").alias("posting_date"), F.col("Quantity").cast("decimal(13,3)").alias("quantity"),
    F.col("AmountInCompanyCodeCurrency").cast("decimal(18,2)").alias("amount_local")), "silver.po_history")

write_table(latest(bronze("sap_requirement"), "Reservation", "ReservationItem").select(
    short_id("PurchaseOrder").alias("po_no"), F.col("PurchaseOrderItem").cast("int").alias("po_item"), short_id("MaintenanceOrder").alias("order_no"),
    sap_date("MatlCompRequirementDate").alias("need_by_date")), "silver.requirement")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Maintenance and master data

# CELL ********************

write_table(latest(bronze("sap_maintenance_order"), "MaintenanceOrder").select(
    short_id("MaintenanceOrder").alias("order_no"), F.trim("MaintenanceOrderType").alias("order_type"), F.trim("MaintenanceOrderDesc").alias("order_text"),
    F.col("MaintenancePlant").alias("plant"), short_id("Equipment").alias("equipment_id"), sap_date("CreationDate").alias("created_date"),
    sap_date("OrdBasicEndDate").alias("due_date"), sap_date("TechnicalCompletionDate").alias("completed_date")), "silver.maintenance_order")

write_table(latest(bronze("sap_malfunction"), "MaintenanceNotification").select(
    short_id("MaintenanceNotification").alias("notification_no"), short_id("MaintenanceOrder").alias("order_no"), short_id("Equipment").alias("equipment_id"),
    F.trim("NotificationText").alias("notification_text"), sap_date("NotificationCreationDate").alias("reported_date"), sap_date("MalfunctionStartDate").alias("down_from"),
    sap_date("MalfunctionEndDate").alias("down_to"), F.col("MaintNotificationDowntimeDuration").cast("decimal(9,2)").alias("downtime_hours")), "silver.malfunction")

write_table(bronze("sap_equipment").select(
    short_id("Equipment").alias("equipment_id"), F.trim("TechnicalTag").alias("tag"), F.initcap(F.trim("EquipmentName")).alias("equipment"),
    F.initcap(F.trim("TechnicalObjectType")).alias("equipment_class"), F.trim("FunctionalLocation").alias("functional_location"),
    F.col("MaintenancePlant").alias("plant"), F.trim("ABCIndicator").alias("criticality")), "silver.equipment")

critical = bronze("sap_material_plant").groupBy("Material").agg(F.min("ABCIndicator").alias("abc"), F.max("PlannedDeliveryDurationInDays").alias("planned_days"))
write_table(bronze("sap_material").join(critical, "Material", "left").select(
    short_id("Material").alias("material_id"), F.trim("MaterialName").alias("material"), F.trim("MaterialGroup").alias("material_group"),
    (F.col("abc") == "A").alias("is_critical"), F.col("planned_days").cast("int").alias("planned_days")), "silver.material")

write_table(bronze("sap_supplier").select(short_id("Supplier").alias("supplier_id"), F.trim("SupplierName").alias("supplier"), F.trim("Country").alias("country"),
                                          F.trim("Industry").alias("industry")), "silver.supplier")
write_table(bronze("sap_cost_center").select(short_id("CostCenter").alias("cost_center"), F.trim("CostCenterName").alias("cost_center_name"), F.trim("Department").alias("department"),
                                             F.col("Plant").alias("plant")), "silver.cost_center")
write_table(bronze("sap_plant").select(F.col("Plant").alias("plant"), F.trim("PlantName").alias("site"), F.col("CompanyCode").alias("company_code"),
                                       F.trim("CompanyCodeName").alias("company"), F.col("CompanyCodeCurrency").alias("company_currency")), "silver.plant")
# reporting lines belong to Finance, so they come from a maintained table and not from a CASE statement
write_table(bronze("sap_gl_account").join(bronze("other_gl_reporting_map"), F.col("GLAccount") == F.col("RACCT"), "left").select(
    short_id("GLAccount").alias("gl_account"), F.trim("GLAccountLongName").alias("account"), F.col("CATEGORY").alias("category"), F.col("STATEMENT").alias("statement")), "silver.gl_account")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Operations
# Three repairs happen here and each one is recorded:
# flare volumes logged in thousand scf, equipment tags typed without their dash, and truck tickets whose weights do not add up.

# CELL ********************

factor = bronze("other_conversion_factor").select("PRODUCT", F.col("BOE_PER_UNIT").alias("boe_per_unit"))
production = bronze("other_production_daily").join(factor, "PRODUCT", "left").select(
    F.col("PROD_DATE").alias("prod_date"), F.col("PLANT").alias("plant"), F.col("PRODUCT").alias("product"), F.col("UOM").alias("uom"),
    F.col("VOLUME").alias("volume"), F.col("DEFERRED").alias("deferred_volume"), F.col("boe_per_unit"),
    # no site can flare 100 MMscf in a day, so such a value is in thousand scf
    F.when(F.col("FLARED_MMSCF") > 100, F.col("FLARED_MMSCF") / 1000).otherwise(F.col("FLARED_MMSCF")).alias("flared_mmscf"),
    (F.col("FLARED_MMSCF") > 100).alias("unit_repaired"))
write_table(production, "silver.production")

tags = spark.table("silver.equipment").select(F.col("tag").alias("known_tag"), "equipment_id")
deferment = (bronze("other_deferment_log")
             .withColumn("tag", F.regexp_replace("EQUIPMENT_TAG", r"^([A-Z]+)(\d+)$", "$1-$2"))
             .join(tags, F.col("tag") == F.col("known_tag"), "left"))
deferment = set_aside(deferment, F.col("equipment_id").isNull(), "deferment_log", "equipment tag does not exist", "EQUIPMENT_TAG")
write_table(deferment.select(F.col("DEFER_DATE").alias("defer_date"), F.col("PLANT").alias("plant"), F.col("REASON").alias("reason"), "tag", "equipment_id",
                             F.col("GAS_MMSCF").alias("gas_mmscf"), (F.col("tag") != F.col("EQUIPMENT_TAG")).alias("tag_repaired")), "silver.deferment")

tickets = bronze("other_truck_tickets").dropDuplicates(["TICKET"])
tickets = set_aside(tickets, F.abs(F.col("GROSS_T") - F.col("TARE_T") - F.col("NET_T")) > 0.011, "truck_tickets", "net weight does not equal gross minus tare", "TICKET")
write_table(tickets.select(F.col("TICKET").alias("ticket_no"), F.col("LOAD_DATE").alias("load_date"), F.col("BAY").alias("bay"), F.col("GROSS_T").alias("gross_t"),
                           F.col("TARE_T").alias("tare_t"), F.col("NET_T").alias("net_t")), "silver.truck_ticket")

write_table(bronze("other_meter_daily").select(F.col("READ_DATE").alias("read_date"), F.col("METER").alias("meter"), F.col("STREAM").alias("stream"),
                                               F.col("TONNES").alias("tonnes"), F.col("UNCERTAINTY").alias("uncertainty")), "silver.meter_reading")
write_table(bronze("other_meter_calibration").select(F.col("METER").alias("meter"), F.col("CALIBRATED_ON").alias("calibrated_on"),
                                                     F.col("FOUND_ERROR_PCT").alias("found_error_pct")), "silver.meter_calibration")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Safety and people
# Hours worked are the denominator of every safety rate. A typo there moves the rate for a whole site, so a
# correction needs a named approver and is applied from `steward_correction`, not edited in place.

# CELL ********************

fix = bronze("other_steward_correction").filter("SOURCE = 'hse_hours'").select("ROW_KEY", "VALUE_TO")
hours = (bronze("other_hse_hours").withColumn("ROW_KEY", F.concat_ws("/", "PLANT", "WORKFORCE", F.col("MONTH").cast("string"))).join(fix, "ROW_KEY", "left"))
write_table(hours.select(F.col("MONTH").alias("month_start"), F.col("PLANT").alias("plant"), F.col("WORKFORCE").alias("workforce"),
                         F.coalesce("VALUE_TO", F.col("HOURS").cast("double")).alias("hours"), F.col("VALUE_TO").isNotNull().alias("is_corrected")), "silver.hse_hours")

write_table(bronze("other_hse_events").select(F.col("INCIDENT").alias("incident_no"), F.col("EVENT_DATE").alias("event_date"), F.col("PLANT").alias("plant"),
                                              F.col("TYPE").alias("event_type"), F.col("WORKFORCE").alias("workforce")), "silver.hse_event")

write_table(bronze("other_employees").dropDuplicates(["PERNR"]).select(
    short_id("PERNR").alias("person_id"), F.col("PLANT").alias("plant"), F.col("JOB_FAMILY").alias("job_family"), F.col("UAE_NATIONAL").alias("is_uae_national"),
    F.col("HIRE_DATE").alias("hire_date"), F.col("LEAVE_DATE").alias("leave_date"), F.col("BASE_SALARY_USD").alias("base_salary_usd")), "silver.employee")
write_table(bronze("other_overtime").select(short_id("PERNR").alias("person_id"), F.col("MONTH").alias("month_start"), F.col("OVERTIME_HOURS").alias("overtime_hours")), "silver.overtime")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

print(spark.table("quarantine.rejected").groupBy("source", "reason").count().collect())

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
