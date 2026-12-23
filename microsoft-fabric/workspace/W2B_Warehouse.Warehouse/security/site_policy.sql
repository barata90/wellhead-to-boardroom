-- Decided in the database, so it holds for every tool that connects. The Power BI model has the same rule.
CREATE SECURITY POLICY security.site_policy
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.dim_site,
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.fact_journal,
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.fact_budget,
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.fact_po_line,
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.fact_production,
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.fact_deferment,
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.fact_maintenance_order,
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.fact_safety_event,
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.fact_exposure_hours,
    ADD FILTER PREDICATE security.can_read_site(site_id) ON gold.fact_workforce
WITH (STATE = ON);
GO
