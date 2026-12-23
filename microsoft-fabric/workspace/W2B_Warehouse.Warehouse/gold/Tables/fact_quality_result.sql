CREATE TABLE [gold].[fact_quality_result] (
    [run_id] VARCHAR(40) NOT NULL,
    [rule_id] VARCHAR(5) NOT NULL,
    [rule] VARCHAR(100) NOT NULL,
    [severity] VARCHAR(10) NOT NULL,
    [owner] VARCHAR(60) NOT NULL,
    [table_name] VARCHAR(60) NOT NULL,
    [checked_rows] BIGINT NOT NULL,
    [failed_rows] BIGINT NOT NULL,
    [status] VARCHAR(10) NOT NULL,
    [examples] VARCHAR(500)
);
GO

ALTER TABLE [gold].[fact_quality_result] ADD CONSTRAINT pk_quality_result PRIMARY KEY NONCLUSTERED (rule_id) NOT ENFORCED;
GO
