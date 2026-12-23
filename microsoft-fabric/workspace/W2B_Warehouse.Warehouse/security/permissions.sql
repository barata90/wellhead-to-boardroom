-- Base salary is readable by HR business partners only. People data is closed to supply chain altogether.
GRANT SELECT ON SCHEMA::rpt TO report_reader;
GO
GRANT SELECT ON SCHEMA::gold TO report_reader;
GO
DENY SELECT ON gold.fact_workforce (base_salary_usd) TO report_reader;
GO
GRANT SELECT ON SCHEMA::rpt TO site_manager;
GO
GRANT SELECT ON SCHEMA::gold TO site_manager;
GO
DENY SELECT ON gold.fact_workforce (base_salary_usd) TO site_manager;
GO
GRANT SELECT ON SCHEMA::gold TO supply_chain;
GO
DENY SELECT ON gold.fact_workforce TO supply_chain;
GO
GRANT SELECT ON gold.fact_workforce TO hr_business_partner;
GO
GRANT SELECT ON gold.dim_date TO hr_business_partner;
GO
GRANT SELECT ON gold.dim_site TO hr_business_partner;
GO
