CREATE TABLE [gold].[dim_date] (
    [date] DATE NOT NULL,
    [year] INT NOT NULL,
    [quarter] VARCHAR(7) NOT NULL,
    [month_no] INT NOT NULL,
    [month_start] DATE NOT NULL,
    [year_month] VARCHAR(7) NOT NULL,
    [month] VARCHAR(10) NOT NULL,
    [is_closed_month] BIT NOT NULL
);
GO

ALTER TABLE [gold].[dim_date] ADD CONSTRAINT pk_date PRIMARY KEY NONCLUSTERED (date) NOT ENFORCED;
GO
