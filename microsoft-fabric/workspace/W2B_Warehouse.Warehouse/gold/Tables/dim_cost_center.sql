CREATE TABLE [gold].[dim_cost_center] (
    [cost_center] VARCHAR(10) NOT NULL,
    [cost_center_name] VARCHAR(60) NOT NULL,
    [department] VARCHAR(40) NOT NULL,
    [cost_center_site] VARCHAR(3) NOT NULL
);
GO

ALTER TABLE [gold].[dim_cost_center] ADD CONSTRAINT pk_cost_center PRIMARY KEY NONCLUSTERED (cost_center) NOT ENFORCED;
GO
