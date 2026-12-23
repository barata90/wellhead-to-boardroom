CLASS ltcl_journal DEFINITION FINAL FOR TESTING DURATION SHORT RISK LEVEL HARMLESS.
  PRIVATE SECTION.
    METHODS setup.
    METHODS teardown.
    METHODS counts_lines_and_debits   FOR TESTING.
    METHODS other_ledgers_are_ignored FOR TESTING.
    METHODS lost_line_changes_total   FOR TESTING.
    METHODS sums_debits_only          FOR TESTING.
    METHODS read_total RETURNING VALUE(rs_total) TYPE zw2b_ctrl.
ENDCLASS.

CLASS ltcl_journal IMPLEMENTATION.
  METHOD setup.
    " one balanced document in the leading ledger and the same document in a parallel ledger
    DATA lt_lines TYPE STANDARD TABLE OF acdoca WITH EMPTY KEY.
    lt_lines = VALUE #(
      gjahr = '1999' rbukrs = 'T900' belnr = '0000000001' poper = '003'
      ( rldnr = '0L' docln = '000001' drcrk = 'S' hsl = '100.00'  ksl = '27.23' )
      ( rldnr = '0L' docln = '000002' drcrk = 'H' hsl = '-100.00' ksl = '-27.23' )
      ( rldnr = '2L' docln = '000001' drcrk = 'S' hsl = '100.00'  ksl = '27.23' ) ).
    INSERT acdoca FROM TABLE @lt_lines.
  ENDMETHOD.

  METHOD teardown.
    DELETE FROM acdoca WHERE gjahr = '1999'.
  ENDMETHOD.

  METHOD read_total.
    DATA(lt_totals) = NEW zcl_w2b_control_totals( )->journal( '1999' ).
    READ TABLE lt_totals INTO rs_total WITH KEY org_unit = 'T900' poper = '003'.
    cl_abap_unit_assert=>assert_subrc( ).
  ENDMETHOD.

  METHOD counts_lines_and_debits.
    cl_abap_unit_assert=>assert_equals( act = read_total( )-row_count exp = 2 ).
  ENDMETHOD.

  METHOD sums_debits_only.
    cl_abap_unit_assert=>assert_equals( act = read_total( )-debit_local exp = '100.00' ).
    cl_abap_unit_assert=>assert_equals( act = read_total( )-debit_group exp = '27.23' ).
  ENDMETHOD.

  METHOD other_ledgers_are_ignored.
    DELETE FROM acdoca WHERE gjahr = '1999' AND rldnr = '2L'.
    cl_abap_unit_assert=>assert_equals( act = read_total( )-row_count exp = 2 ).
  ENDMETHOD.

  METHOD lost_line_changes_total.
    DELETE FROM acdoca WHERE gjahr = '1999' AND rldnr = '0L' AND docln = '000001'.
    cl_abap_unit_assert=>assert_equals( act = read_total( )-row_count exp = 1 ).
    cl_abap_unit_assert=>assert_equals( act = read_total( )-debit_local exp = 0 ).
  ENDMETHOD.
ENDCLASS.
