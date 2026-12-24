@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'Equipment with functional location'
@Analytics.dataCategory: #DIMENSION
@Analytics.dataExtraction.enabled: true
@ObjectModel.representativeKey: 'Equipment'
define view entity ZI_W2B_Equipment
  as select from    equi as Equipment
    inner join      equz as Segment  on  Segment.equnr = Equipment.equnr
                                     and Segment.datbi = '99991231'
    inner join      iloa as Location on Location.iloan = Segment.iloan
    left outer join eqkt as Text     on  Text.equnr = Equipment.equnr
                                     and Text.spras = 'E'
    left outer join t370k_t as Kind  on  Kind.eqart = Equipment.eqart
                                     and Kind.spras = 'E'
{
      @ObjectModel.text.element: [ 'EquipmentName' ]
  key Equipment.equnr as Equipment,
      @Semantics.text: true
      Text.eqktx      as EquipmentName,
      Equipment.invnr as TechnicalTag,
      @ObjectModel.text.element: [ 'TechnicalObjectTypeDesc' ]
      Equipment.eqart as TechnicalObjectType,
      @Semantics.text: true
      Kind.eartx      as TechnicalObjectTypeDesc,
      Location.tplnr  as FunctionalLocation,
      Location.swerk  as MaintenancePlant,
      Location.abckz  as ABCIndicator
}
