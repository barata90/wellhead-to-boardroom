@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'Purchase order item for extraction'
@ObjectModel.usageType: { serviceQuality: #C, sizeCategory: #L, dataClass: #TRANSACTIONAL }
@Analytics.dataCategory: #FACT
@Analytics.dataExtraction: { enabled: true, delta.changeDataCapture.automatic: true }
define view entity ZI_W2B_PurchaseOrderItem
  as select from ekpo as Item
    inner join   ekko as Header on Header.ebeln = Item.ebeln

  association [1..*] to ZI_W2B_POScheduleLine as _ScheduleLine on  $projection.PurchaseOrder     = _ScheduleLine.PurchaseOrder
                                                               and $projection.PurchaseOrderItem = _ScheduleLine.PurchaseOrderItem
  association [0..*] to ZI_W2B_POHistory      as _History      on  $projection.PurchaseOrder     = _History.PurchaseOrder
                                                               and $projection.PurchaseOrderItem = _History.PurchaseOrderItem
  association [0..1] to ZI_W2B_Requirement    as _Requirement  on  $projection.PurchaseOrder     = _Requirement.PurchaseOrder
                                                               and $projection.PurchaseOrderItem = _Requirement.PurchaseOrderItem
  association [1..1] to ZI_W2B_Supplier       as _Supplier     on  $projection.Supplier = _Supplier.Supplier
  association [0..1] to ZI_W2B_Material       as _Material     on  $projection.Material = _Material.Material
{
  key Item.ebeln   as PurchaseOrder,
  key Item.ebelp   as PurchaseOrderItem,

      Header.bukrs as CompanyCode,
      Header.bsart as PurchaseOrderType,
      Header.bedat as PurchaseOrderDate,
      Header.lifnr as Supplier,
      Header.ekgrp as PurchasingGroup,
      Header.inco1 as IncotermsClassification,

      Item.pstyp   as PurchaseOrderItemCategory,
      Item.matnr   as Material,
      Item.txz01   as PurchaseOrderItemText,
      Item.matkl   as MaterialGroup,
      Item.werks   as Plant,

      @Semantics.quantity.unitOfMeasure: 'OrderQuantityUnit'
      Item.menge   as OrderQuantity,
      Item.meins   as OrderQuantityUnit,

      @Semantics.amount.currencyCode: 'DocumentCurrency'
      Item.netwr   as NetAmount,
      Header.waers as DocumentCurrency,

      Item.elikz   as IsCompletelyDelivered,
      Item.loekz   as PurchasingDocumentDeletionCode,

      _ScheduleLine,
      _History,
      _Requirement,
      _Supplier,
      _Material
}
