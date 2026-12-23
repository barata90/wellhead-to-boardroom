@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'Need-by date from the maintenance reservation'
@ObjectModel.usageType: { serviceQuality: #C, sizeCategory: #L, dataClass: #TRANSACTIONAL }
@Analytics.dataExtraction: { enabled: true, delta.changeDataCapture.automatic: true }
define view entity ZI_W2B_Requirement
  as select from resb as Reservation
{
  key Reservation.rsnum as Reservation,
  key Reservation.rspos as ReservationItem,
      Reservation.ebeln as PurchaseOrder,
      Reservation.ebelp as PurchaseOrderItem,
      Reservation.matnr as Material,
      Reservation.werks as Plant,
      Reservation.aufnr as MaintenanceOrder,
      Reservation.bdter as MatlCompRequirementDate,
      Reservation.bdmng as RequiredQuantity
}
