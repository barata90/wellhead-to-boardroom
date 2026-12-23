@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'Control totals that travel with the data'
@Analytics.dataExtraction.enabled: true
define view entity ZI_W2B_ControlTotal
  as select from zw2b_ctrl as Control
{
  key Control.object      as ExtractionObject,
  key Control.org_unit    as OrganizationalUnit,
  key Control.gjahr       as FiscalYear,
  key Control.poper       as FiscalPeriod,
      Control.row_count   as NumberOfRows,
      Control.debit_local as DebitInCompanyCodeCurrency,
      Control.debit_group as DebitInGlobalCurrency,
      Control.currency    as GlobalCurrency
}
