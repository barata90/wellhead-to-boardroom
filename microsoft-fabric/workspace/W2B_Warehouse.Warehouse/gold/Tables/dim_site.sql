CREATE TABLE [gold].[dim_site] (
    [site_id] VARCHAR(3) NOT NULL,
    [site] VARCHAR(40) NOT NULL,
    [plant_code] VARCHAR(4) NOT NULL,
    [company_code] VARCHAR(4) NOT NULL,
    [company] VARCHAR(60) NOT NULL
);
GO

ALTER TABLE [gold].[dim_site] ADD CONSTRAINT pk_site PRIMARY KEY NONCLUSTERED (site_id) NOT ENFORCED;
GO
