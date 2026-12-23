CREATE TABLE [gold].[fact_budget] (
    [month_start] DATE NOT NULL,
    [gl_account] VARCHAR(10) NOT NULL,
    [budget_usd] DECIMAL(18, 2) NOT NULL,
    [site_id] VARCHAR(3) NOT NULL
);
GO

ALTER TABLE [gold].[fact_budget] ADD CONSTRAINT pk_budget PRIMARY KEY NONCLUSTERED (month_start, site_id, gl_account) NOT ENFORCED;
GO
