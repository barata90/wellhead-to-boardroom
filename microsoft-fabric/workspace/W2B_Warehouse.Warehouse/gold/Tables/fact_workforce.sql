CREATE TABLE [gold].[fact_workforce] (
    [month_start] DATE NOT NULL,
    [site_id] VARCHAR(3) NOT NULL,
    [job_family] VARCHAR(30) NOT NULL,
    [is_uae_national] BIT NOT NULL,
    [headcount] INT NOT NULL,
    [base_salary_usd] FLOAT,
    [overtime_hours] FLOAT
);
GO

ALTER TABLE [gold].[fact_workforce] ADD CONSTRAINT pk_workforce PRIMARY KEY NONCLUSTERED (month_start, site_id, job_family, is_uae_national) NOT ENFORCED;
GO
