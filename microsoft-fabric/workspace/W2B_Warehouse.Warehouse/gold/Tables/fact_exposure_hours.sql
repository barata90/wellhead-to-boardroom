CREATE TABLE [gold].[fact_exposure_hours] (
    [month_start] DATE NOT NULL,
    [site_id] VARCHAR(3) NOT NULL,
    [workforce] VARCHAR(12) NOT NULL,
    [hours] FLOAT NOT NULL
);
GO

ALTER TABLE [gold].[fact_exposure_hours] ADD CONSTRAINT pk_exposure_hours PRIMARY KEY NONCLUSTERED (month_start, site_id, workforce) NOT ENFORCED;
GO
