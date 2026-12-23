CLASS ltcl_check DEFINITION FINAL FOR TESTING DURATION SHORT RISK LEVEL HARMLESS.
  PRIVATE SECTION.
    CONSTANTS c_supplier TYPE ekko-lifnr VALUE '0000999901'.
    DATA mo_cut TYPE REF TO zcl_w2b_need_by_check.
    DATA mv_number TYPE n LENGTH 8.
    METHODS setup.
    METHODS teardown.
    METHODS given_receipts IMPORTING iv_count TYPE i iv_slip TYPE i.
    METHODS check_seal
      IMPORTING iv_need_by       TYPE d DEFAULT '20260220'
      RETURNING VALUE(rs_result) TYPE zcl_w2b_need_by_check=>ty_result.
    METHODS slow_supplier_is_flagged  FOR TESTING.
    METHODS median_of_mixed_history   FOR TESTING.
    METHODS reliable_supplier_passes  FOR TESTING.
    METHODS short_history_is_not_used FOR TESTING.
    METHODS no_need_by_no_warning     FOR TESTING.
ENDCLASS.

CLASS ltcl_check IMPLEMENTATION.
  METHOD setup.
    mo_cut = NEW #( ).
  ENDMETHOD.

  METHOD teardown.
    DELETE FROM ekbe WHERE ebeln LIKE '46%'.
    DELETE FROM eket WHERE ebeln LIKE '46%'.
    DELETE FROM ekpo WHERE ebeln LIKE '46%'.
    DELETE FROM ekko WHERE ebeln LIKE '46%'.
  ENDMETHOD.

  METHOD given_receipts.
    DATA lv_ebeln TYPE ekko-ebeln.
    DATA lv_budat TYPE d.
    DATA ls_ekko TYPE ekko.
    DATA ls_ekpo TYPE ekpo.
    DATA ls_eket TYPE eket.
    DATA ls_ekbe TYPE ekbe.

    lv_budat = '20250801'.
    lv_budat = lv_budat + iv_slip.
    DO iv_count TIMES.
      mv_number = mv_number + 1.
      CONCATENATE '46' mv_number INTO lv_ebeln.
      ls_ekko = VALUE #( ebeln = lv_ebeln lifnr = c_supplier bedat = '20250501' ).
      INSERT ekko FROM @ls_ekko.
      ls_ekpo = VALUE #( ebeln = lv_ebeln ebelp = '00010' pstyp = '0' elikz = 'X' ).
      INSERT ekpo FROM @ls_ekpo.
      ls_eket = VALUE #( ebeln = lv_ebeln ebelp = '00010' etenr = '0001' slfdt = '20250801' eindt = '20250801' ).
      INSERT eket FROM @ls_eket.
      ls_ekbe = VALUE #( ebeln = lv_ebeln ebelp = '00010' vgabe = '1' gjahr = '2025' belnr = lv_ebeln
                         buzei = '0001' budat = lv_budat ).
      INSERT ekbe FROM @ls_ekbe.
    ENDDO.
  ENDMETHOD.

  METHOD check_seal.
    rs_result = mo_cut->check( iv_lifnr    = c_supplier
                               iv_promised = '20260206'
                               iv_need_by  = iv_need_by
                               iv_key_date = '20251028' ).
  ENDMETHOD.

  METHOD slow_supplier_is_flagged.
    given_receipts( iv_count = 11 iv_slip = 21 ).
    DATA(ls_result) = check_seal( ).
    cl_abap_unit_assert=>assert_equals( act = ls_result-median_slip exp = 21 ).
    cl_abap_unit_assert=>assert_equals( act = ls_result-projected exp = '20260227' ).
    cl_abap_unit_assert=>assert_equals( act = ls_result-days_short exp = 7 ).
    cl_abap_unit_assert=>assert_equals( act = ls_result-at_risk exp = abap_true ).
  ENDMETHOD.

  METHOD median_of_mixed_history.
    " receipts are posted in no useful order, the median must not depend on it
    given_receipts( iv_count = 6 iv_slip = 40 ).
    given_receipts( iv_count = 5 iv_slip = 2 ).
    given_receipts( iv_count = 2 iv_slip = 20 ).
    cl_abap_unit_assert=>assert_equals( act = check_seal( )-median_slip exp = 20 ).
  ENDMETHOD.

  METHOD reliable_supplier_passes.
    given_receipts( iv_count = 12 iv_slip = 3 ).
    DATA(ls_result) = check_seal( ).
    cl_abap_unit_assert=>assert_equals( act = ls_result-at_risk exp = abap_false ).
  ENDMETHOD.

  METHOD short_history_is_not_used.
    given_receipts( iv_count = 4 iv_slip = 60 ).
    DATA(ls_result) = check_seal( ).
    cl_abap_unit_assert=>assert_equals( act = ls_result-lines_observed exp = 4 ).
    cl_abap_unit_assert=>assert_equals( act = ls_result-median_slip exp = 0 ).
    cl_abap_unit_assert=>assert_equals( act = ls_result-at_risk exp = abap_false ).
  ENDMETHOD.

  METHOD no_need_by_no_warning.
    given_receipts( iv_count = 11 iv_slip = 21 ).
    DATA(ls_result) = check_seal( '00000000' ).
    cl_abap_unit_assert=>assert_equals( act = ls_result-at_risk exp = abap_false ).
  ENDMETHOD.
ENDCLASS.
