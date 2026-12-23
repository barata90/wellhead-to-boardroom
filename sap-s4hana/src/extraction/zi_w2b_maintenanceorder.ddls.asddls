@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'Maintenance order for extraction'
@ObjectModel.usageType: { serviceQuality: #C, sizeCategory: #L, dataClass: #TRANSACTIONAL }
@Analytics.dataExtraction: { enabled: true, delta.changeDataCapture.automatic: true }
define view entity ZI_W2B_MaintenanceOrder
  as select from aufk as OrderMaster
    inner join   afih as Maintenance on Maintenance.aufnr = OrderMaster.aufnr
    inner join   afko as Header      on Header.aufnr = OrderMaster.aufnr
{
  key OrderMaster.aufnr as MaintenanceOrder,
      OrderMaster.auart as MaintenanceOrderType,
      OrderMaster.ktext as MaintenanceOrderDesc,
      OrderMaster.werks as MaintenancePlant,
      OrderMaster.erdat as CreationDate,
      OrderMaster.idat2 as TechnicalCompletionDate,
      Maintenance.equnr as Equipment,
      Maintenance.priok as MaintPriority,
      Maintenance.qmnum as MaintenanceNotification,
      Maintenance.warpl as MaintenancePlan,
      Header.gstrp      as OrdBasicStartDate,
      Header.gltrp      as OrdBasicEndDate
}
where
  OrderMaster.autyp = '30'
