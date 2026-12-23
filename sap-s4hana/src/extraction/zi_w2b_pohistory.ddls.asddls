@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'PO history: goods receipts and invoices'
@ObjectModel.usageType: { serviceQuality: #C, sizeCategory: #L, dataClass: #TRANSACTIONAL }
@Analytics.dataExtraction: { enabled: true, delta.changeDataCapture.automatic: true }
define view entity ZI_W2B_POHistory
  as select from ekbe as History
    inner join   ekpo as Item on  Item.ebeln = History.ebeln
                              and Item.ebelp = History.ebelp
{
  key History.ebeln as PurchaseOrder,
  key History.ebelp as PurchaseOrderItem,
  key History.zekkn as AccountAssignmentNumber,
  key History.vgabe as PurchasingHistoryDocumentType,
  key History.gjahr as PurchasingHistoryDocumentYear,
  key History.belnr as PurchasingHistoryDocument,
  key History.buzei as PurchasingHistoryDocumentItem,

      Item.werks    as Plant,
      History.bwart as GoodsMovementType,
      History.budat as PostingDate,
      History.menge as Quantity,
      Item.meins    as OrderQuantityUnit,
      History.dmbtr as AmountInCompanyCodeCurrency,
      History.wrbtr as PurOrdAmountInDocCurrency,
      History.waers as DocumentCurrency,
      History.shkzg as DebitCreditCode
}
