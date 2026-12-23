CREATE TABLE [ops].[control_total] (
    [company_code] VARCHAR(4) NOT NULL,
    [fiscal_year] VARCHAR(4) NOT NULL,
    [period] VARCHAR(3) NOT NULL,
    [row_count] BIGINT NOT NULL,
    [debit_usd] DECIMAL(18, 2) NOT NULL
);
GO
