CREATE TABLE [gold].[dim_equipment] (
    [equipment_id] VARCHAR(18) NOT NULL,
    [tag] VARCHAR(25),
    [equipment] VARCHAR(80),
    [equipment_class] VARCHAR(40),
    [functional_location] VARCHAR(40),
    [criticality] VARCHAR(20),
    [equipment_site] VARCHAR(3)
);
GO

ALTER TABLE [gold].[dim_equipment] ADD CONSTRAINT pk_equipment PRIMARY KEY NONCLUSTERED (equipment_id) NOT ENFORCED;
GO
