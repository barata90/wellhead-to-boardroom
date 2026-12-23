-- Generated from kpi/catalog.yml by `python -m w2b.contract`. Change the catalog, not this file.
-- Every additive building block by month and site.
CREATE VIEW [rpt].[component_month_site] AS
SELECT 'revenue' AS component, d.month_start, f.site_id, -SUM(f.amount_usd) AS value
FROM gold.fact_journal f
JOIN gold.dim_date d ON d.date = f.posting_date
JOIN gold.dim_account a ON a.gl_account = f.gl_account
WHERE a.statement = 'Revenue'
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'lifting_cost' AS component, d.month_start, f.site_id, SUM(f.amount_usd) AS value
FROM gold.fact_journal f
JOIN gold.dim_date d ON d.date = f.posting_date
JOIN gold.dim_account a ON a.gl_account = f.gl_account
WHERE a.statement = 'Lifting cost'
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'ga_cost' AS component, d.month_start, f.site_id, SUM(f.amount_usd) AS value
FROM gold.fact_journal f
JOIN gold.dim_date d ON d.date = f.posting_date
JOIN gold.dim_account a ON a.gl_account = f.gl_account
WHERE a.statement = 'G&A'
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'lifting_budget' AS component, d.month_start, f.site_id, SUM(f.budget_usd) AS value
FROM gold.fact_budget f
JOIN gold.dim_date d ON d.date = f.month_start
JOIN gold.dim_account a ON a.gl_account = f.gl_account
WHERE a.statement = 'Lifting cost'
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'maintenance_cost' AS component, d.month_start, f.site_id, SUM(f.amount_usd) AS value
FROM gold.fact_journal f
JOIN gold.dim_date d ON d.date = f.posting_date
JOIN gold.dim_account a ON a.gl_account = f.gl_account
WHERE a.statement = 'Lifting cost' AND f.order_no IS NOT NULL
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'produced_boe' AS component, d.month_start, f.site_id, SUM(f.produced_boe) AS value
FROM gold.fact_production f
JOIN gold.dim_date d ON d.date = f.date
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'deferred_boe' AS component, d.month_start, f.site_id, SUM(f.deferred_boe) AS value
FROM gold.fact_deferment f
JOIN gold.dim_date d ON d.date = f.date
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'flared_mmscf' AS component, d.month_start, f.site_id, SUM(f.flared_mmscf) AS value
FROM gold.fact_production f
JOIN gold.dim_date d ON d.date = f.date
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'pm_due' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_maintenance_order f
JOIN gold.dim_date d ON d.date = f.due_date
WHERE f.compliance IN ('On time', 'Late')
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'pm_on_time' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_maintenance_order f
JOIN gold.dim_date d ON d.date = f.due_date
WHERE f.compliance = 'On time'
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'breakdowns' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_maintenance_order f
JOIN gold.dim_date d ON d.date = f.created_date
WHERE f.order_type = 'Breakdown'
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'breakdowns_down' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_maintenance_order f
JOIN gold.dim_date d ON d.date = f.created_date
WHERE f.order_type = 'Breakdown' AND f.downtime_hours > 0
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'downtime_hours' AS component, d.month_start, f.site_id, SUM(f.downtime_hours) AS value
FROM gold.fact_maintenance_order f
JOIN gold.dim_date d ON d.date = f.created_date
WHERE f.order_type = 'Breakdown'
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'po_due' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_po_line f
JOIN gold.dim_date d ON d.date = f.promised_date
WHERE f.is_due = 1 AND f.line_type = 'Stock'
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'po_on_time' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_po_line f
JOIN gold.dim_date d ON d.date = f.promised_date
WHERE f.is_due = 1 AND f.line_type = 'Stock' AND f.is_late = 0
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'po_on_time_moved' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_po_line f
JOIN gold.dim_date d ON d.date = f.promised_date
WHERE f.is_due = 1 AND f.line_type = 'Stock' AND f.is_late_after_reschedule = 0
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'po_late' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_po_line f
JOIN gold.dim_date d ON d.date = f.promised_date
WHERE f.is_due = 1 AND f.line_type = 'Stock' AND f.is_late = 1
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'days_late' AS component, d.month_start, f.site_id, SUM(f.days_late) AS value
FROM gold.fact_po_line f
JOIN gold.dim_date d ON d.date = f.promised_date
WHERE f.is_due = 1 AND f.line_type = 'Stock' AND f.is_late = 1
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'open_po_value' AS component, d.month_start, f.site_id, SUM(f.net_value_usd) AS value
FROM gold.fact_po_line f
JOIN gold.dim_date d ON d.date = f.promised_date
WHERE f.is_open = 1
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'ordered_value' AS component, d.month_start, f.site_id, SUM(f.net_value_usd) AS value
FROM gold.fact_po_line f
JOIN gold.dim_date d ON d.date = f.po_date
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'critical_missing' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_po_line f
JOIN gold.dim_date d ON d.date = f.promised_date
WHERE f.is_critical = 1 AND f.is_open = 1 AND f.misses_need_by = 1
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'exposure_hours' AS component, d.month_start, f.site_id, SUM(f.hours) AS value
FROM gold.fact_exposure_hours f
JOIN gold.dim_date d ON d.date = f.month_start
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'recordables' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_safety_event f
JOIN gold.dim_date d ON d.date = f.date
WHERE f.is_recordable = 1
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'lost_time' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_safety_event f
JOIN gold.dim_date d ON d.date = f.date
WHERE f.is_lost_time = 1
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'near_misses' AS component, d.month_start, f.site_id, COUNT(*) AS value
FROM gold.fact_safety_event f
JOIN gold.dim_date d ON d.date = f.date
WHERE f.event_type = 'Near miss'
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'headcount' AS component, d.month_start, f.site_id, SUM(f.headcount) AS value
FROM gold.fact_workforce f
JOIN gold.dim_date d ON d.date = f.month_start
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'uae_nationals' AS component, d.month_start, f.site_id, SUM(f.headcount) AS value
FROM gold.fact_workforce f
JOIN gold.dim_date d ON d.date = f.month_start
WHERE f.is_uae_national = 1
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'overtime_hours' AS component, d.month_start, f.site_id, SUM(f.overtime_hours) AS value
FROM gold.fact_workforce f
JOIN gold.dim_date d ON d.date = f.month_start
GROUP BY d.month_start, f.site_id

UNION ALL

SELECT 'base_salary' AS component, d.month_start, f.site_id, SUM(f.base_salary_usd) AS value
FROM gold.fact_workforce f
JOIN gold.dim_date d ON d.date = f.month_start
GROUP BY d.month_start, f.site_id;
GO
