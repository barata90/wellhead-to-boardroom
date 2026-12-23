CREATE TABLE [gold].[fact_deferment] (
    [date] DATE NOT NULL,
    [site_id] VARCHAR(3) NOT NULL,
    [reason] VARCHAR(60) NOT NULL,
    [equipment_id] VARCHAR(18),
    [deferred_boe] FLOAT
);
GO

ALTER TABLE [gold].[fact_deferment] ADD CONSTRAINT fk_deferment_equipment FOREIGN KEY (equipment_id) REFERENCES gold.dim_equipment (equipment_id) NOT ENFORCED;
GO
