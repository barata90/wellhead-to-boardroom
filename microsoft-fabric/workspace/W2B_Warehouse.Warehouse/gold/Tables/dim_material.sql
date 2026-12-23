CREATE TABLE [gold].[dim_material] (
    [material_id] VARCHAR(18) NOT NULL,
    [material] VARCHAR(80) NOT NULL,
    [material_group] VARCHAR(40),
    [is_critical] BIT,
    [planned_days] INT
);
GO

ALTER TABLE [gold].[dim_material] ADD CONSTRAINT pk_material PRIMARY KEY NONCLUSTERED (material_id) NOT ENFORCED;
GO
