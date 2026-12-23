@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'PO schedule line with both delivery dates'
@ObjectModel.usageType: { serviceQuality: #C, sizeCategory: #L, dataClass: #TRANSACTIONAL }
@Analytics.dataExtraction: { enabled: true, delta.changeDataCapture.automatic: true }
define view entity ZI_W2B_POScheduleLine
  as select from eket as Schedule
    inner join   ekpo as Item on  Item.ebeln = Schedule.ebeln
                              and Item.ebelp = Schedule.ebelp
{
  key Schedule.ebeln as PurchaseOrder,
  key Schedule.ebelp as PurchaseOrderItem,
  key Schedule.etenr as ScheduleLine,

      Item.werks     as Plant,

      // EINDT moves when a buyer reschedules. SLFDT keeps the date the supplier promised.
      // On-time delivery is measured on SLFDT, see docs/kpi-catalog.md
      Schedule.eindt as ScheduleLineDeliveryDate,
      Schedule.slfdt as SchedLineStscDeliveryDate,

      Schedule.menge as ScheduleLineOrderQuantity,
      Schedule.wemng as RoughGoodsReceiptQty,
      Item.meins     as OrderQuantityUnit
}
