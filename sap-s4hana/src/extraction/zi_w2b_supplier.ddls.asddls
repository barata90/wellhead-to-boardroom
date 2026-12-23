@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'Supplier'
@Analytics.dataCategory: #DIMENSION
@Analytics.dataExtraction.enabled: true
@ObjectModel.representativeKey: 'Supplier'
define view entity ZI_W2B_Supplier
  as select from lfa1 as Supplier
{
      @ObjectModel.text.element: [ 'SupplierName' ]
  key Supplier.lifnr as Supplier,
      @Semantics.text: true
      Supplier.name1 as SupplierName,
      Supplier.land1 as Country,
      Supplier.brsch as Industry
}
