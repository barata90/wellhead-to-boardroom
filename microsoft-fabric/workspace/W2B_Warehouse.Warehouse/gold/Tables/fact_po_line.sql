CREATE TABLE [gold].[fact_po_line] (
    [po_no] VARCHAR(10) NOT NULL,
    [po_item] VARCHAR(5) NOT NULL,
    [line_type] VARCHAR(10) NOT NULL,
    [po_date] DATE NOT NULL,
    [supplier_id] VARCHAR(10) NOT NULL,
    [material_id] VARCHAR(18),
    [material_group] VARCHAR(40),
    [item_text] VARCHAR(100),
    [site_id] VARCHAR(3) NOT NULL,
    [is_critical] BIT NOT NULL,
    [order_qty] DECIMAL(13, 3),
    [net_value_usd] DECIMAL(18, 2),
    [promised_date] DATE NOT NULL,
    [rescheduled_date] DATE,
    [need_by_date] DATE,
    [received_date] DATE,
    [order_no] VARCHAR(12),
    [is_open] BIT NOT NULL,
    [is_due] BIT NOT NULL,
    [days_late] INT NOT NULL,
    [is_late] BIT NOT NULL,
    [is_late_after_reschedule] BIT NOT NULL,
    [misses_need_by] BIT NOT NULL
);
GO

ALTER TABLE [gold].[fact_po_line] ADD CONSTRAINT pk_po_line PRIMARY KEY NONCLUSTERED (po_no, po_item) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_po_line] ADD CONSTRAINT fk_po_line_date FOREIGN KEY (promised_date) REFERENCES gold.dim_date (date) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_po_line] ADD CONSTRAINT fk_po_line_supplier FOREIGN KEY (supplier_id) REFERENCES gold.dim_supplier (supplier_id) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_po_line] ADD CONSTRAINT fk_po_line_material FOREIGN KEY (material_id) REFERENCES gold.dim_material (material_id) NOT ENFORCED;
GO
