CREATE TABLE [gold].[fact_maintenance_order] (
    [order_no] VARCHAR(12) NOT NULL,
    [order_text] VARCHAR(100),
    [site_id] VARCHAR(3) NOT NULL,
    [equipment_id] VARCHAR(18),
    [created_date] DATE NOT NULL,
    [due_date] DATE,
    [completed_date] DATE,
    [order_type] VARCHAR(12) NOT NULL,
    [compliance] VARCHAR(12) NOT NULL,
    [down_from] DATETIME2(0),
    [down_to] DATETIME2(0),
    [downtime_hours] FLOAT NOT NULL,
    [cost_usd] DECIMAL(18, 2) NOT NULL
);
GO

ALTER TABLE [gold].[fact_maintenance_order] ADD CONSTRAINT pk_maintenance_order PRIMARY KEY NONCLUSTERED (order_no) NOT ENFORCED;
GO

ALTER TABLE [gold].[fact_maintenance_order] ADD CONSTRAINT fk_maintenance_order_equipment FOREIGN KEY (equipment_id) REFERENCES gold.dim_equipment (equipment_id) NOT ENFORCED;
GO
