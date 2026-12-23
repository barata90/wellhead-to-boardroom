-- Generated from kpi/catalog.yml by `python -m w2b.contract`. Change the catalog, not this file.
-- One row per KPI and site for a period, plus the total of the sites the reader may see: row-level security on
-- the gold tables applies before anything is added up. Ratios divide two sums and never average averages.
CREATE FUNCTION [rpt].[kpi_for_period] (@from DATE, @to DATE)
RETURNS TABLE AS RETURN
SELECT COALESCE(t.site_id, 'ALL') AS site_id, v.folder, v.kpi, v.format, v.value
FROM (SELECT site_id, SUM(revenue) AS revenue, SUM(lifting_cost) AS lifting_cost, SUM(ga_cost) AS ga_cost, SUM(lifting_budget) AS lifting_budget, SUM(maintenance_cost) AS maintenance_cost, SUM(produced_boe) AS produced_boe, SUM(deferred_boe) AS deferred_boe, SUM(flared_mmscf) AS flared_mmscf, SUM(pm_due) AS pm_due, SUM(pm_on_time) AS pm_on_time, SUM(breakdowns) AS breakdowns, SUM(breakdowns_down) AS breakdowns_down, SUM(downtime_hours) AS downtime_hours, SUM(po_due) AS po_due, SUM(po_on_time) AS po_on_time, SUM(po_on_time_moved) AS po_on_time_moved, SUM(po_late) AS po_late, SUM(days_late) AS days_late, SUM(open_po_value) AS open_po_value, SUM(ordered_value) AS ordered_value, SUM(critical_missing) AS critical_missing, SUM(exposure_hours) AS exposure_hours, SUM(recordables) AS recordables, SUM(lost_time) AS lost_time, SUM(near_misses) AS near_misses, SUM(headcount) AS headcount, SUM(uae_nationals) AS uae_nationals, SUM(overtime_hours) AS overtime_hours, SUM(base_salary) AS base_salary
      FROM rpt.component_wide WHERE month_start BETWEEN @from AND @to
      GROUP BY GROUPING SETS ((site_id), ())) t
CROSS APPLY (VALUES
    ('Finance', 'Revenue', 'usd', CAST(t.revenue AS FLOAT)),
    ('Finance', 'Lifting cost', 'usd', CAST(t.lifting_cost AS FLOAT)),
    ('Finance', 'Head office cost', 'usd', CAST(t.ga_cost AS FLOAT)),
    ('Finance', 'Operating result', 'usd', CAST(COALESCE(t.revenue, 0) - COALESCE(t.lifting_cost, 0) - COALESCE(t.ga_cost, 0) AS FLOAT)),
    ('Finance', 'Lifting cost budget', 'usd', CAST(t.lifting_budget AS FLOAT)),
    ('Finance', 'Lifting cost over budget', 'usd', CAST(COALESCE(t.lifting_cost, 0) - COALESCE(t.lifting_budget, 0) AS FLOAT)),
    ('Finance', 'Lifting cost over budget %', 'percent', CAST(((COALESCE(t.lifting_cost, 0) - COALESCE(t.lifting_budget, 0)) ) / NULLIF( t.lifting_budget, 0) AS FLOAT)),
    ('Finance', 'Lifting cost per boe', 'usd2', CAST(1.0 * (t.lifting_cost) / NULLIF(t.produced_boe, 0) AS FLOAT)),
    ('Operations', 'Produced boe', 'number', CAST(t.produced_boe AS FLOAT)),
    ('Operations', 'Deferred boe', 'number', CAST(t.deferred_boe AS FLOAT)),
    ('Operations', 'Production efficiency', 'percent', CAST(1.0 * (t.produced_boe) / NULLIF(COALESCE(t.produced_boe, 0) + COALESCE(t.deferred_boe, 0), 0) AS FLOAT)),
    ('Operations', 'Flared gas', 'number1', CAST(t.flared_mmscf AS FLOAT)),
    ('Operations', 'Flaring intensity', 'number1', CAST(1.0 * (1000000 * t.flared_mmscf) / NULLIF(t.produced_boe, 0) AS FLOAT)),
    ('Maintenance', 'Preventive maintenance compliance', 'percent', CAST(1.0 * (COALESCE(t.pm_on_time, 0)) / NULLIF(t.pm_due, 0) AS FLOAT)),
    ('Maintenance', 'Breakdown orders', 'number', CAST(t.breakdowns AS FLOAT)),
    ('Maintenance', 'Downtime hours', 'number', CAST(t.downtime_hours AS FLOAT)),
    ('Maintenance', 'Mean time to repair', 'number1', CAST(1.0 * (t.downtime_hours) / NULLIF(t.breakdowns_down, 0) AS FLOAT)),
    ('Maintenance', 'Maintenance cost', 'usd', CAST(t.maintenance_cost AS FLOAT)),
    ('Supply chain', 'On-time delivery', 'percent', CAST(1.0 * (COALESCE(t.po_on_time, 0)) / NULLIF(t.po_due, 0) AS FLOAT)),
    ('Supply chain', 'On-time delivery after rescheduling', 'percent', CAST(1.0 * (COALESCE(t.po_on_time_moved, 0)) / NULLIF(t.po_due, 0) AS FLOAT)),
    ('Supply chain', 'Average days late', 'number1', CAST(1.0 * (t.days_late) / NULLIF(t.po_late, 0) AS FLOAT)),
    ('Supply chain', 'Open order value', 'usd', CAST(t.open_po_value AS FLOAT)),
    ('Supply chain', 'Ordered value', 'usd', CAST(t.ordered_value AS FLOAT)),
    ('Supply chain', 'Critical spares past need-by date', 'number', CAST(t.critical_missing AS FLOAT)),
    ('HSE', 'Hours worked', 'number', CAST(t.exposure_hours AS FLOAT)),
    ('HSE', 'Recordable injuries', 'number', CAST(t.recordables AS FLOAT)),
    ('HSE', 'TRIR', 'number2', CAST(1.0 * (1000000 * COALESCE(t.recordables, 0)) / NULLIF(t.exposure_hours, 0) AS FLOAT)),
    ('HSE', 'Near misses per million hours', 'number1', CAST(1.0 * (1000000 * COALESCE(t.near_misses, 0)) / NULLIF(t.exposure_hours, 0) AS FLOAT)),
    ('People', 'Overtime hours', 'number', CAST(t.overtime_hours AS FLOAT))
) v (folder, kpi, format, value);
GO
