CREATE TABLE [ops].[publish_log] (
    [run_id] VARCHAR(40) NOT NULL,
    [step] VARCHAR(60) NOT NULL,
    [status] VARCHAR(10) NOT NULL,
    [rows_written] BIGINT,
    [message] VARCHAR(1000),
    [finished_at] DATETIME2(3) NOT NULL
);
GO
