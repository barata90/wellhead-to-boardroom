-- Generated from the table definitions by `python -m w2b.contract`.
-- Small facts are replaced as a whole, all in one transaction, so two reports never disagree about the same morning.
CREATE PROCEDURE [ops].[publish_facts] @run_id VARCHAR(40) AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @message VARCHAR(1000);
    BEGIN TRY
        BEGIN TRANSACTION;

        DELETE FROM gold.fact_budget;
        INSERT INTO gold.fact_budget ([month_start], [gl_account], [budget_usd], [site_id])
        SELECT [month_start], [gl_account], [budget_usd], [site_id] FROM W2B_Lakehouse.gold.fact_budget;

        DELETE FROM gold.fact_deferment;
        INSERT INTO gold.fact_deferment ([date], [site_id], [reason], [equipment_id], [deferred_boe])
        SELECT [date], [site_id], [reason], [equipment_id], [deferred_boe] FROM W2B_Lakehouse.gold.fact_deferment;

        DELETE FROM gold.fact_exposure_hours;
        INSERT INTO gold.fact_exposure_hours ([month_start], [site_id], [workforce], [hours])
        SELECT [month_start], [site_id], [workforce], [hours] FROM W2B_Lakehouse.gold.fact_exposure_hours;

        DELETE FROM gold.fact_maintenance_order;
        INSERT INTO gold.fact_maintenance_order ([order_no], [order_text], [site_id], [equipment_id], [created_date], [due_date], [completed_date], [order_type], [compliance], [down_from], [down_to], [downtime_hours], [cost_usd])
        SELECT [order_no], [order_text], [site_id], [equipment_id], [created_date], [due_date], [completed_date], [order_type], [compliance], [down_from], [down_to], [downtime_hours], [cost_usd] FROM W2B_Lakehouse.gold.fact_maintenance_order;

        DELETE FROM gold.fact_po_line;
        INSERT INTO gold.fact_po_line ([po_no], [po_item], [line_type], [po_date], [supplier_id], [material_id], [material_group], [item_text], [site_id], [is_critical], [order_qty], [net_value_usd], [promised_date], [rescheduled_date], [need_by_date], [received_date], [order_no], [is_open], [is_due], [days_late], [is_late], [is_late_after_reschedule], [misses_need_by])
        SELECT [po_no], [po_item], [line_type], [po_date], [supplier_id], [material_id], [material_group], [item_text], [site_id], [is_critical], [order_qty], [net_value_usd], [promised_date], [rescheduled_date], [need_by_date], [received_date], [order_no], [is_open], [is_due], [days_late], [is_late], [is_late_after_reschedule], [misses_need_by] FROM W2B_Lakehouse.gold.fact_po_line;

        DELETE FROM gold.fact_production;
        INSERT INTO gold.fact_production ([date], [site_id], [product], [uom], [volume], [produced_boe], [deferred_boe], [flared_mmscf])
        SELECT [date], [site_id], [product], [uom], [volume], [produced_boe], [deferred_boe], [flared_mmscf] FROM W2B_Lakehouse.gold.fact_production;

        DELETE FROM gold.fact_quality_result;
        INSERT INTO gold.fact_quality_result ([run_id], [rule_id], [rule], [severity], [owner], [table_name], [checked_rows], [failed_rows], [status], [examples])
        SELECT [run_id], [rule_id], [rule], [severity], [owner], [table_name], [checked_rows], [failed_rows], [status], [examples] FROM W2B_Lakehouse.gold.fact_quality_result;

        DELETE FROM gold.fact_safety_event;
        INSERT INTO gold.fact_safety_event ([incident_no], [date], [site_id], [event_type], [workforce], [is_recordable], [is_lost_time])
        SELECT [incident_no], [date], [site_id], [event_type], [workforce], [is_recordable], [is_lost_time] FROM W2B_Lakehouse.gold.fact_safety_event;

        DELETE FROM gold.fact_spare_risk;
        INSERT INTO gold.fact_spare_risk ([as_of], [po_no], [po_item], [supplier_id], [material_id], [site_id], [po_date], [promised_date], [need_by_date], [chance_on_time])
        SELECT [as_of], [po_no], [po_item], [supplier_id], [material_id], [site_id], [po_date], [promised_date], [need_by_date], [chance_on_time] FROM W2B_Lakehouse.gold.fact_spare_risk;

        DELETE FROM gold.fact_workforce;
        INSERT INTO gold.fact_workforce ([month_start], [site_id], [job_family], [is_uae_national], [headcount], [base_salary_usd], [overtime_hours])
        SELECT [month_start], [site_id], [job_family], [is_uae_national], [headcount], [base_salary_usd], [overtime_hours] FROM W2B_Lakehouse.gold.fact_workforce;

        COMMIT TRANSACTION;
        INSERT INTO ops.publish_log VALUES (@run_id, 'publish_facts', 'Success', NULL, NULL, SYSUTCDATETIME());
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        SET @message = LEFT(ERROR_MESSAGE(), 1000);
        INSERT INTO ops.publish_log VALUES (@run_id, 'publish_facts', 'Failed', 0, @message, SYSUTCDATETIME());
        THROW;
    END CATCH;
END;
GO
