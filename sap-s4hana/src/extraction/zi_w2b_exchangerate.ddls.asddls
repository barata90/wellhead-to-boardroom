@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'Exchange rate, date still inverted'
@Analytics.dataExtraction.enabled: true
define view entity ZI_W2B_ExchangeRate
  as select from tcurr as Rate
{
  key Rate.kurst as ExchangeRateType,
  key Rate.fcurr as SourceCurrency,
  key Rate.tcurr as TargetCurrency,
      // GDATU is stored as 99999999 - yyyymmdd. The silver layer turns it back.
  key Rate.gdatu as InvertedValidityDate,
      Rate.ukurs as AbsoluteExchangeRate
}
where
  Rate.kurst = 'M'
