@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'Material in plant: criticality and lead time'
@Analytics.dataExtraction.enabled: true
define view entity ZI_W2B_MaterialPlant
  as select from marc as Plant
{
  key Plant.matnr as Material,
  key Plant.werks as Plant,
      Plant.dismm as MRPType,
      Plant.plifz as PlannedDeliveryDurationInDays,
      Plant.maabc as ABCIndicator
}
