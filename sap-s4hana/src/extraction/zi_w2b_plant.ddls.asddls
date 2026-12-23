@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'Plant with its company code'
@Analytics.dataCategory: #DIMENSION
@Analytics.dataExtraction.enabled: true
@ObjectModel.representativeKey: 'Plant'
define view entity ZI_W2B_Plant
  as select from t001w as Plant
    inner join   t001k as Valuation on Valuation.bwkey = Plant.bwkey
    inner join   t001  as Company   on Company.bukrs = Valuation.bukrs
{
      @ObjectModel.text.element: [ 'PlantName' ]
  key Plant.werks   as Plant,
      @Semantics.text: true
      Plant.name1   as PlantName,
      Plant.land1   as Country,
      Company.bukrs as CompanyCode,
      Company.butxt as CompanyCodeName,
      Company.waers as CompanyCodeCurrency
}
