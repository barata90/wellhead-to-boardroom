-- Generated from the table definitions by `python -m w2b.contract`.
-- Changed rows are updated and new rows added. A supplier deleted in SAP stays, because old orders still point to it.
CREATE PROCEDURE [ops].[publish_dimensions] @run_id VARCHAR(40) AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @message VARCHAR(1000);

    -- Read the lakehouse first, so the transaction below stays short.
    SELECT [gl_account], [account], [category], [statement] INTO #dim_account FROM W2B_Lakehouse.gold.dim_account;
    SELECT [cost_center], [cost_center_name], [department], [cost_center_site] INTO #dim_cost_center FROM W2B_Lakehouse.gold.dim_cost_center;
    SELECT [date], [year], [quarter], [month_no], [month_start], [year_month], [month], [is_closed_month] INTO #dim_date FROM W2B_Lakehouse.gold.dim_date;
    SELECT [equipment_id], [tag], [equipment], [equipment_class], [functional_location], [criticality], [equipment_site] INTO #dim_equipment FROM W2B_Lakehouse.gold.dim_equipment;
    SELECT [material_id], [material], [material_group], [is_critical], [planned_days] INTO #dim_material FROM W2B_Lakehouse.gold.dim_material;
    SELECT [site_id], [site], [plant_code], [company_code], [company] INTO #dim_site FROM W2B_Lakehouse.gold.dim_site;
    SELECT [supplier_id], [supplier], [country], [industry] INTO #dim_supplier FROM W2B_Lakehouse.gold.dim_supplier;

    BEGIN TRY
        BEGIN TRANSACTION;

        UPDATE t SET t.[account] = s.[account], t.[category] = s.[category], t.[statement] = s.[statement]
        FROM gold.dim_account t JOIN #dim_account s ON s.[gl_account] = t.[gl_account];
        INSERT INTO gold.dim_account ([gl_account], [account], [category], [statement])
        SELECT [gl_account], [account], [category], [statement] FROM #dim_account s WHERE NOT EXISTS (SELECT 1 FROM gold.dim_account t WHERE t.[gl_account] = s.[gl_account]);

        UPDATE t SET t.[cost_center_name] = s.[cost_center_name], t.[department] = s.[department], t.[cost_center_site] = s.[cost_center_site]
        FROM gold.dim_cost_center t JOIN #dim_cost_center s ON s.[cost_center] = t.[cost_center];
        INSERT INTO gold.dim_cost_center ([cost_center], [cost_center_name], [department], [cost_center_site])
        SELECT [cost_center], [cost_center_name], [department], [cost_center_site] FROM #dim_cost_center s WHERE NOT EXISTS (SELECT 1 FROM gold.dim_cost_center t WHERE t.[cost_center] = s.[cost_center]);

        UPDATE t SET t.[year] = s.[year], t.[quarter] = s.[quarter], t.[month_no] = s.[month_no], t.[month_start] = s.[month_start], t.[year_month] = s.[year_month], t.[month] = s.[month], t.[is_closed_month] = s.[is_closed_month]
        FROM gold.dim_date t JOIN #dim_date s ON s.[date] = t.[date];
        INSERT INTO gold.dim_date ([date], [year], [quarter], [month_no], [month_start], [year_month], [month], [is_closed_month])
        SELECT [date], [year], [quarter], [month_no], [month_start], [year_month], [month], [is_closed_month] FROM #dim_date s WHERE NOT EXISTS (SELECT 1 FROM gold.dim_date t WHERE t.[date] = s.[date]);

        UPDATE t SET t.[tag] = s.[tag], t.[equipment] = s.[equipment], t.[equipment_class] = s.[equipment_class], t.[functional_location] = s.[functional_location], t.[criticality] = s.[criticality], t.[equipment_site] = s.[equipment_site]
        FROM gold.dim_equipment t JOIN #dim_equipment s ON s.[equipment_id] = t.[equipment_id];
        INSERT INTO gold.dim_equipment ([equipment_id], [tag], [equipment], [equipment_class], [functional_location], [criticality], [equipment_site])
        SELECT [equipment_id], [tag], [equipment], [equipment_class], [functional_location], [criticality], [equipment_site] FROM #dim_equipment s WHERE NOT EXISTS (SELECT 1 FROM gold.dim_equipment t WHERE t.[equipment_id] = s.[equipment_id]);

        UPDATE t SET t.[material] = s.[material], t.[material_group] = s.[material_group], t.[is_critical] = s.[is_critical], t.[planned_days] = s.[planned_days]
        FROM gold.dim_material t JOIN #dim_material s ON s.[material_id] = t.[material_id];
        INSERT INTO gold.dim_material ([material_id], [material], [material_group], [is_critical], [planned_days])
        SELECT [material_id], [material], [material_group], [is_critical], [planned_days] FROM #dim_material s WHERE NOT EXISTS (SELECT 1 FROM gold.dim_material t WHERE t.[material_id] = s.[material_id]);

        UPDATE t SET t.[site] = s.[site], t.[plant_code] = s.[plant_code], t.[company_code] = s.[company_code], t.[company] = s.[company]
        FROM gold.dim_site t JOIN #dim_site s ON s.[site_id] = t.[site_id];
        INSERT INTO gold.dim_site ([site_id], [site], [plant_code], [company_code], [company])
        SELECT [site_id], [site], [plant_code], [company_code], [company] FROM #dim_site s WHERE NOT EXISTS (SELECT 1 FROM gold.dim_site t WHERE t.[site_id] = s.[site_id]);

        UPDATE t SET t.[supplier] = s.[supplier], t.[country] = s.[country], t.[industry] = s.[industry]
        FROM gold.dim_supplier t JOIN #dim_supplier s ON s.[supplier_id] = t.[supplier_id];
        INSERT INTO gold.dim_supplier ([supplier_id], [supplier], [country], [industry])
        SELECT [supplier_id], [supplier], [country], [industry] FROM #dim_supplier s WHERE NOT EXISTS (SELECT 1 FROM gold.dim_supplier t WHERE t.[supplier_id] = s.[supplier_id]);

        COMMIT TRANSACTION;
        INSERT INTO ops.publish_log VALUES (@run_id, 'publish_dimensions', 'Success', NULL, NULL, SYSUTCDATETIME());
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        SET @message = LEFT(ERROR_MESSAGE(), 1000);
        INSERT INTO ops.publish_log VALUES (@run_id, 'publish_dimensions', 'Failed', 0, @message, SYSUTCDATETIME());
        THROW;
    END CATCH;
END;
GO
