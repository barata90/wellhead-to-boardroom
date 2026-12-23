CREATE TABLE [gold].[dim_account] (
    [gl_account] VARCHAR(10) NOT NULL,
    [account] VARCHAR(60) NOT NULL,
    [category] VARCHAR(40) NOT NULL,
    [statement] VARCHAR(20) NOT NULL
);
GO

ALTER TABLE [gold].[dim_account] ADD CONSTRAINT pk_account PRIMARY KEY NONCLUSTERED (gl_account) NOT ENFORCED;
GO
