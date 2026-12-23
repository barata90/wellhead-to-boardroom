-- SQL view in SAP Datasphere, space W2B_PRODUCTS. Semantic usage: fact. Exposed for consumption.
-- One row per open or delivered purchase order item, with the three dates that decide whether it is late.
-- tests/test_sap_bdc.py runs this text and compares it line by line with gold.fact_po_line from Fabric.

WITH receipt AS (
    SELECT "PurchaseOrder", "PurchaseOrderItem", MAX("PostingDate") AS "LastReceiptDate"
    FROM "ZI_W2B_POHistory"
    WHERE "PurchasingHistoryDocumentType" = '1'
    GROUP BY "PurchaseOrder", "PurchaseOrderItem"
),
need AS (
    SELECT "PurchaseOrder", "PurchaseOrderItem", MIN("MatlCompRequirementDate") AS "NeedByDate"
    FROM "ZI_W2B_Requirement"
    GROUP BY "PurchaseOrder", "PurchaseOrderItem"
),
item AS (
    SELECT i."PurchaseOrder", i."PurchaseOrderItem", i."Plant", i."Supplier", i."Material", i."PurchaseOrderDate", i."NetAmount", i."DocumentCurrency",
           s."SchedLineStscDeliveryDate" AS "FirstPromisedDate",
           s."ScheduleLineDeliveryDate" AS "RescheduledDate",
           n."NeedByDate",
           CASE WHEN i."IsCompletelyDelivered" = 'X' THEN r."LastReceiptDate" END AS "DeliveredDate"
    FROM "ZI_W2B_PurchaseOrderItem" i
    JOIN "ZI_W2B_POScheduleLine" s ON s."PurchaseOrder" = i."PurchaseOrder" AND s."PurchaseOrderItem" = i."PurchaseOrderItem"
    LEFT JOIN receipt r ON r."PurchaseOrder" = i."PurchaseOrder" AND r."PurchaseOrderItem" = i."PurchaseOrderItem"
    LEFT JOIN need n ON n."PurchaseOrder" = i."PurchaseOrder" AND n."PurchaseOrderItem" = i."PurchaseOrderItem"
    WHERE i."PurchasingDocumentDeletionCode" = ''
)
SELECT "PurchaseOrder", "PurchaseOrderItem", "Plant", "Supplier", "Material", "PurchaseOrderDate", "NetAmount", "DocumentCurrency",
       "FirstPromisedDate", "RescheduledDate", "NeedByDate", "DeliveredDate",
       CASE WHEN "DeliveredDate" IS NULL THEN 'X' ELSE '' END AS "IsOpen",
       CASE WHEN COALESCE("DeliveredDate", :P_KEY_DATE) > "FirstPromisedDate"
            THEN DAYS_BETWEEN(TO_DATE("FirstPromisedDate", 'YYYYMMDD'), TO_DATE(COALESCE("DeliveredDate", :P_KEY_DATE), 'YYYYMMDD')) ELSE 0 END AS "DaysLate",
       CASE WHEN "NeedByDate" IS NOT NULL AND COALESCE("DeliveredDate", :P_KEY_DATE) > "NeedByDate" THEN 'X' ELSE '' END AS "MissesNeedByDate"
FROM item
