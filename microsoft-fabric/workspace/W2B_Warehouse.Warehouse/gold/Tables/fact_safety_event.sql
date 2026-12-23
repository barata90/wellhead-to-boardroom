CREATE TABLE [gold].[fact_safety_event] (
    [incident_no] VARCHAR(12) NOT NULL,
    [date] DATE NOT NULL,
    [site_id] VARCHAR(3) NOT NULL,
    [event_type] VARCHAR(30) NOT NULL,
    [workforce] VARCHAR(12) NOT NULL,
    [is_recordable] BIT NOT NULL,
    [is_lost_time] BIT NOT NULL
);
GO

ALTER TABLE [gold].[fact_safety_event] ADD CONSTRAINT pk_safety_event PRIMARY KEY NONCLUSTERED (incident_no) NOT ENFORCED;
GO
