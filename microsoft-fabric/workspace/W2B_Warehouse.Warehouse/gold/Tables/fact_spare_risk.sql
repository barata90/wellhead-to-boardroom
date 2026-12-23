CREATE TABLE [gold].[fact_spare_risk] (
    [as_of] DATE NOT NULL,
    [po_no] VARCHAR(10) NOT NULL,
    [po_item] VARCHAR(5) NOT NULL,
    [supplier_id] VARCHAR(10) NOT NULL,
    [material_id] VARCHAR(18) NOT NULL,
    [site_id] VARCHAR(3) NOT NULL,
    [po_date] DATE NOT NULL,
    [promised_date] DATE NOT NULL,
    [need_by_date] DATE NOT NULL,
    [chance_on_time] FLOAT NOT NULL
);
GO

ALTER TABLE [gold].[fact_spare_risk] ADD CONSTRAINT pk_spare_risk PRIMARY KEY NONCLUSTERED (po_no, po_item) NOT ENFORCED;
GO
