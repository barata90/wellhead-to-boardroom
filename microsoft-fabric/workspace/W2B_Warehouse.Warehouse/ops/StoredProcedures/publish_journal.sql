-- Moves gold from the lakehouse into the warehouse. Called by the pipeline after the quality gate.
--   * the last @months are replaced in one transaction, so a reader never sees half a month
--   * the ledger is compared with SAP's own control totals before the commit; a difference rolls everything back
--   * every outcome is written to ops.publish_log, also the failures

CREATE PROCEDURE [ops].[publish_journal] @run_id VARCHAR(40), @from DATE AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @rows BIGINT, @differences INT, @message VARCHAR(1000);

    BEGIN TRY
        BEGIN TRANSACTION;

        DELETE FROM gold.fact_journal WHERE posting_date >= @from;

        INSERT INTO gold.fact_journal (posting_date, site_id, company_code, fiscal_year, period, document_no, line_no, document_type, gl_account, cost_center,
                                       supplier_id, material_id, order_no, po_no, po_item, debit_credit, amount_usd, amount_local, currency_local, item_text)
        SELECT posting_date, site_id, company_code, fiscal_year, period, document_no, line_no, document_type, gl_account, cost_center,
               supplier_id, material_id, order_no, po_no, po_item, debit_credit, amount_usd, amount_local, currency_local, item_text
        FROM W2B_Lakehouse.gold.fact_journal
        WHERE posting_date >= @from;
        SET @rows = @@ROWCOUNT;

        -- SAP counted the same lines itself (ABAP class ZCL_W2B_CONTROL_TOTALS). Debits only: a balanced ledger always nets to zero.
        SELECT @differences = COUNT(*)
        FROM ops.control_total s
        FULL OUTER JOIN (SELECT company_code, fiscal_year, period, COUNT_BIG(*) AS row_count, SUM(CASE WHEN debit_credit = 'S' THEN amount_usd ELSE 0 END) AS debit_usd
                         FROM gold.fact_journal GROUP BY company_code, fiscal_year, period) w
            ON w.company_code = s.company_code AND w.fiscal_year = s.fiscal_year AND w.period = s.period
        WHERE s.company_code IS NULL OR w.company_code IS NULL OR s.row_count <> w.row_count OR s.debit_usd <> w.debit_usd;

        IF @differences > 0
        BEGIN
            SET @message = CONCAT(@differences, ' company code periods differ from the SAP control totals');
            THROW 51000, @message, 1;
        END;

        COMMIT TRANSACTION;
        INSERT INTO ops.publish_log VALUES (@run_id, 'fact_journal', 'Success', @rows, NULL, SYSUTCDATETIME());
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        SET @message = LEFT(ERROR_MESSAGE(), 1000);
        INSERT INTO ops.publish_log VALUES (@run_id, 'fact_journal', 'Failed', 0, @message, SYSUTCDATETIME());
        THROW;   -- the pipeline must see the failure too
    END CATCH;
END;
GO
