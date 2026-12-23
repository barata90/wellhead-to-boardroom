CREATE TABLE [gold].[fact_journal] (
    [posting_date] DATE NOT NULL,
    [site_id] VARCHAR(3) NOT NULL,
    [company_code] VARCHAR(4) NOT NULL,
    [fiscal_year] VARCHAR(4) NOT NULL,
    [period] VARCHAR(3) NOT NULL,
    [document_no] VARCHAR(10) NOT NULL,
    [line_no] VARCHAR(6) NOT NULL,
    [document_type] VARCHAR(2),
    [gl_account] VARCHAR(10) NOT NULL,
    [cost_center] VARCHAR(10),
    [supplier_id] VARCHAR(10),
    [material_id] VARCHAR(18),
    [order_no] VARCHAR(12),
    [po_no] VARCHAR(10),
    [po_item] VARCHAR(5),
    [debit_credit] VARCHAR(1) NOT NULL,
    [amount_usd] DECIMAL(18, 2) NOT NULL,
    [amount_local] DECIMAL(18, 2) NOT NULL,
    [currency_local] VARCHAR(3) NOT NULL,
    [item_text] VARCHAR(100)
);
GO

ALTER TABLE [gold].[fact_journal] ADD CONSTRAINT pk_journal PRIMARY KEY NONCLUSTERED (company_code, fiscal_year, document_no, line_no) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_journal] ADD CONSTRAINT fk_journal_date FOREIGN KEY (posting_date) REFERENCES gold.dim_date (date) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_journal] ADD CONSTRAINT fk_journal_site FOREIGN KEY (site_id) REFERENCES gold.dim_site (site_id) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_journal] ADD CONSTRAINT fk_journal_account FOREIGN KEY (gl_account) REFERENCES gold.dim_account (gl_account) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_journal] ADD CONSTRAINT fk_journal_cost_center FOREIGN KEY (cost_center) REFERENCES gold.dim_cost_center (cost_center) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_journal] ADD CONSTRAINT fk_journal_supplier FOREIGN KEY (supplier_id) REFERENCES gold.dim_supplier (supplier_id) NOT ENFORCED;
GO
