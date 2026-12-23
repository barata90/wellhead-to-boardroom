@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'Open critical spares against need-by date'
@ObjectModel.usageType: { serviceQuality: #D, sizeCategory: #M, dataClass: #MIXED }
@Metadata.allowExtensions: true
@Search.searchable: true
define view entity ZC_W2B_CriticalSpareRisk
  with parameters
    @Environment.systemField: #SYSTEM_DATE
    P_KeyDate : abap.dats
  as select from           ZI_W2B_PurchaseOrderItem as Item
    inner join             ZI_W2B_POScheduleLine    as Schedule    on  Schedule.PurchaseOrder     = Item.PurchaseOrder
                                                                   and Schedule.PurchaseOrderItem = Item.PurchaseOrderItem
    inner join             ZI_W2B_MaterialPlant     as Planning    on  Planning.Material = Item.Material
                                                                   and Planning.Plant    = Item.Plant
    left outer to one join ZI_W2B_Requirement       as Requirement on  Requirement.PurchaseOrder     = Item.PurchaseOrder
                                                                   and Requirement.PurchaseOrderItem = Item.PurchaseOrderItem
{
      @Search.defaultSearchElement: true
  key Item.PurchaseOrder,
  key Item.PurchaseOrderItem,
      Item.Plant,
      @ObjectModel.text.element: [ 'MaterialName' ]
      Item.Material,
      Item._Material.MaterialName                 as MaterialName,
      @ObjectModel.text.element: [ 'SupplierName' ]
      Item.Supplier,
      Item._Supplier.SupplierName                 as SupplierName,
      Requirement.MaintenanceOrder,

      Schedule.SchedLineStscDeliveryDate          as PromisedDate,
      Schedule.ScheduleLineDeliveryDate           as RescheduledDate,
      Requirement.MatlCompRequirementDate         as NeedByDate,

      dats_days_between( Schedule.SchedLineStscDeliveryDate, $parameters.P_KeyDate )  as DaysPastPromise,
      dats_days_between( $parameters.P_KeyDate, Requirement.MatlCompRequirementDate ) as DaysUntilNeeded,

      case
        when Requirement.MatlCompRequirementDate < $parameters.P_KeyDate             then 1
        when Schedule.ScheduleLineDeliveryDate   > Requirement.MatlCompRequirementDate then 1
        when Schedule.SchedLineStscDeliveryDate  < $parameters.P_KeyDate             then 2
        else 3
      end                                         as DeliveryCriticality,

      @Semantics.amount.currencyCode: 'DocumentCurrency'
      Item.NetAmount,
      Item.DocumentCurrency,

      /* Associations */
      Item._History,
      Item._Material,
      Item._Supplier
}
where
      Planning.ABCIndicator               = 'A'
  and Item.IsCompletelyDelivered          = ''
  and Item.PurchasingDocumentDeletionCode = ''
  and Item.PurchaseOrderDate              <= $parameters.P_KeyDate
