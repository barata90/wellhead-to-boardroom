@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'Cost center, currently valid'
@Analytics.dataCategory: #DIMENSION
@Analytics.dataExtraction.enabled: true
@ObjectModel.representativeKey: 'CostCenter'
define view entity ZI_W2B_CostCenter
  as select from    csks as Center
    left outer join cskt as Text on  Text.kokrs = Center.kokrs
                                 and Text.kostl = Center.kostl
                                 and Text.datbi = Center.datbi
                                 and Text.spras = 'E'
{
      @ObjectModel.text.element: [ 'CostCenterName' ]
  key Center.kostl as CostCenter,
      Center.kokrs as ControllingArea,
      Center.bukrs as CompanyCode,
      Center.werks as Plant,
      Center.abtei as Department,
      @Semantics.text: true
      Text.ltext   as CostCenterName
}
where
  Center.datbi = '99991231'
