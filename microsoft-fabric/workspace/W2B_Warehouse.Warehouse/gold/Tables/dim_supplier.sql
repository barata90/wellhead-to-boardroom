CREATE TABLE [gold].[dim_supplier] (
    [supplier_id] VARCHAR(10) NOT NULL,
    [supplier] VARCHAR(80) NOT NULL,
    [country] VARCHAR(3),
    [industry] VARCHAR(40)
);
GO

ALTER TABLE [gold].[dim_supplier] ADD CONSTRAINT pk_supplier PRIMARY KEY NONCLUSTERED (supplier_id) NOT ENFORCED;
GO
