CLASS ltcl_days_past DEFINITION FINAL FOR TESTING DURATION SHORT RISK LEVEL HARMLESS.
  PRIVATE SECTION.
    METHODS received_late       FOR TESTING.
    METHODS received_early      FOR TESTING.
    METHODS open_counts_to_date FOR TESTING.
    METHODS across_leap_day     FOR TESTING.
ENDCLASS.

CLASS ltcl_days_past IMPLEMENTATION.
  METHOD received_late.
    cl_abap_unit_assert=>assert_equals(
      act = zcl_w2b_late_spares=>days_past( iv_target = '20260206' iv_received = '20260319' iv_key_date = '20260331' )
      exp = 41 ).
  ENDMETHOD.

  METHOD received_early.
    cl_abap_unit_assert=>assert_equals(
      act = zcl_w2b_late_spares=>days_past( iv_target = '20260206' iv_received = '20260130' iv_key_date = '20260331' )
      exp = 0 ).
  ENDMETHOD.

  METHOD open_counts_to_date.
    cl_abap_unit_assert=>assert_equals(
      act = zcl_w2b_late_spares=>days_past( iv_target = '20260206' iv_received = '00000000' iv_key_date = '20260227' )
      exp = 21 ).
  ENDMETHOD.

  METHOD across_leap_day.
    cl_abap_unit_assert=>assert_equals(
      act = zcl_w2b_late_spares=>days_past( iv_target = '20280228' iv_received = '20280301' iv_key_date = '20280331' )
      exp = 2 ).
  ENDMETHOD.
ENDCLASS.


CLASS ltcl_read DEFINITION FINAL FOR TESTING DURATION SHORT RISK LEVEL HARMLESS.
  PRIVATE SECTION.
    METHODS setup.
    METHODS teardown.
    METHODS rescheduling_hides_lateness FOR TESTING.
    METHODS non_critical_is_ignored     FOR TESTING.
    METHODS state_on_key_date           FOR TESTING.
ENDCLASS.

CLASS ltcl_read IMPLEMENTATION.
  METHOD setup.
    " two lines on one order: a critical seal and a gasket nobody is waiting for
    DATA lt_ekpo TYPE STANDARD TABLE OF ekpo WITH EMPTY KEY.
    DATA lt_eket TYPE STANDARD TABLE OF eket WITH EMPTY KEY.
    DATA lt_marc TYPE STANDARD TABLE OF marc WITH EMPTY KEY.
    DATA ls_ekko TYPE ekko.
    DATA ls_resb TYPE resb.
    DATA ls_ekbe TYPE ekbe.

    ls_ekko = VALUE #( ebeln = '4599999901' bukrs = '2000' bedat = '20251028' lifnr = '0000100017' waers = 'USD' ).
    INSERT ekko FROM @ls_ekko.
    lt_ekpo = VALUE #( ebeln = '4599999901' werks = 'T100'
      ( ebelp = '00010' matnr = 'TEST-SEAL'   menge = 1 )
      ( ebelp = '00020' matnr = 'TEST-GASKET' menge = 5 ) ).
    INSERT ekpo FROM TABLE @lt_ekpo.
    lt_eket = VALUE #( ebeln = '4599999901' etenr = '0001' slfdt = '20260206'
      ( ebelp = '00010' eindt = '20260315' )
      ( ebelp = '00020' eindt = '20260206' ) ).
    INSERT eket FROM TABLE @lt_eket.
    lt_marc = VALUE #( werks = 'T100'
      ( matnr = 'TEST-SEAL'   maabc = 'A' )
      ( matnr = 'TEST-GASKET' maabc = 'C' ) ).
    INSERT marc FROM TABLE @lt_marc.
    ls_resb = VALUE #( rsnum = '9999999901' rspos = '0001' ebeln = '4599999901' ebelp = '00010'
                       matnr = 'TEST-SEAL' werks = 'T100' bdter = '20260220' ).
    INSERT resb FROM @ls_resb.
    ls_ekbe = VALUE #( ebeln = '4599999901' ebelp = '00010' vgabe = '1' gjahr = '2026' belnr = '5099999901'
                       buzei = '0001' budat = '20260319' menge = 1 ).
    INSERT ekbe FROM @ls_ekbe.
  ENDMETHOD.

  METHOD teardown.
    DELETE FROM ekko WHERE ebeln = '4599999901'.
    DELETE FROM ekpo WHERE ebeln = '4599999901'.
    DELETE FROM eket WHERE ebeln = '4599999901'.
    DELETE FROM ekbe WHERE ebeln = '4599999901'.
    DELETE FROM resb WHERE ebeln = '4599999901'.
    DELETE FROM marc WHERE werks = 'T100'.
  ENDMETHOD.

  METHOD rescheduling_hides_lateness.
    DATA(lt_lines) = NEW zcl_w2b_late_spares( )->read( iv_werks = 'T100' iv_key_date = '20260331' ).
    READ TABLE lt_lines INTO DATA(ls_line) INDEX 1.
    cl_abap_unit_assert=>assert_subrc( ).
    cl_abap_unit_assert=>assert_equals( act = ls_line-days_late exp = 41 ).
    " the buyer moved the date to 15 March, so the order screen shows only 4 days
    cl_abap_unit_assert=>assert_equals( act = ls_line-hidden_days_late exp = 37 ).
    cl_abap_unit_assert=>assert_equals( act = ls_line-misses_need_by exp = abap_true ).
  ENDMETHOD.

  METHOD non_critical_is_ignored.
    DATA(lt_lines) = NEW zcl_w2b_late_spares( )->read( iv_werks = 'T100' iv_key_date = '20260331' ).
    cl_abap_unit_assert=>assert_equals( act = lines( lt_lines ) exp = 1 ).
  ENDMETHOD.

  METHOD state_on_key_date.
    " on 1 March the receipt of 19 March must not be visible
    DATA(lt_lines) = NEW zcl_w2b_late_spares( )->read( iv_werks = 'T100' iv_key_date = '20260301' ).
    READ TABLE lt_lines INTO DATA(ls_line) INDEX 1.
    cl_abap_unit_assert=>assert_subrc( ).
    cl_abap_unit_assert=>assert_initial( ls_line-received ).
    cl_abap_unit_assert=>assert_equals( act = ls_line-days_late exp = 23 ).
  ENDMETHOD.
ENDCLASS.
