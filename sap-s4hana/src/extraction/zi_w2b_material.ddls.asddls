@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'Material with English text'
@Analytics.dataCategory: #DIMENSION
@Analytics.dataExtraction.enabled: true
@ObjectModel.representativeKey: 'Material'
define view entity ZI_W2B_Material
  as select from    mara as Material
    left outer join makt as Text on  Text.matnr = Material.matnr
                                 and Text.spras = 'E'
{
      @ObjectModel.text.element: [ 'MaterialName' ]
  key Material.matnr as Material,
      @Semantics.text: true
      Text.maktx     as MaterialName,
      Material.mtart as MaterialType,
      Material.matkl as MaterialGroup,
      Material.meins as MaterialBaseUnit
}
