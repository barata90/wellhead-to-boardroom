@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'Journal entry item for extraction'
@ObjectModel.usageType: { serviceQuality: #D, sizeCategory: #XXL, dataClass: #TRANSACTIONAL }
@Analytics.dataCategory: #FACT
@Analytics.dataExtraction: { enabled: true, delta.changeDataCapture.automatic: true }
define view entity ZI_W2B_JournalItem
  as select from acdoca as Item

  association [1..1] to ZI_W2B_GLAccount  as _GLAccount  on  $projection.GLAccount = _GLAccount.GLAccount
  association [0..1] to ZI_W2B_CostCenter as _CostCenter on  $projection.CostCenter = _CostCenter.CostCenter
  association [0..1] to ZI_W2B_Supplier   as _Supplier   on  $projection.Supplier = _Supplier.Supplier
  association [0..1] to ZI_W2B_Plant      as _Plant      on  $projection.Plant = _Plant.Plant
{
  key Item.rldnr     as Ledger,
  key Item.rbukrs    as CompanyCode,
  key Item.gjahr     as FiscalYear,
  key Item.belnr     as AccountingDocument,
  key Item.docln     as LedgerGLLineItem,

      Item.blart     as AccountingDocumentType,
      Item.budat     as PostingDate,
      Item.poper     as FiscalPeriod,
      Item.racct     as GLAccount,
      Item.rcntr     as CostCenter,
      Item.werks     as Plant,
      Item.lifnr     as Supplier,
      Item.matnr     as Material,
      Item.aufnr     as OrderID,
      Item.ebeln     as PurchasingDocument,
      Item.ebelp     as PurchasingDocumentItem,
      Item.drcrk     as DebitCreditCode,

      @Semantics.amount.currencyCode: 'CompanyCodeCurrency'
      Item.hsl       as AmountInCompanyCodeCurrency,
      Item.rhcur     as CompanyCodeCurrency,

      @Semantics.amount.currencyCode: 'GlobalCurrency'
      Item.ksl       as AmountInGlobalCurrency,
      Item.rkcur     as GlobalCurrency,

      Item.sgtxt     as DocumentItemText,

      @Semantics.systemDateTime.lastChangedAt: true
      Item.timestamp as LastChangeDateTime,

      _GLAccount,
      _CostCenter,
      _Supplier,
      _Plant
}
where
  Item.rldnr = '0L'
