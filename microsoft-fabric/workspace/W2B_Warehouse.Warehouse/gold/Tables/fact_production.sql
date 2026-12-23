CREATE TABLE [gold].[fact_production] (
    [date] DATE NOT NULL,
    [site_id] VARCHAR(3) NOT NULL,
    [product] VARCHAR(20) NOT NULL,
    [uom] VARCHAR(8) NOT NULL,
    [volume] FLOAT,
    [produced_boe] FLOAT,
    [deferred_boe] FLOAT,
    [flared_mmscf] FLOAT
);
GO

ALTER TABLE [gold].[fact_production] ADD CONSTRAINT pk_production PRIMARY KEY NONCLUSTERED (date, site_id, product) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_production] ADD CONSTRAINT fk_production_date FOREIGN KEY (date) REFERENCES gold.dim_date (date) NOT ENFORCED;
GO
