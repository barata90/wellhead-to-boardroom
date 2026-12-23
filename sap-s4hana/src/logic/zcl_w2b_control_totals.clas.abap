"! Control totals taken inside SAP at extraction time.
"!
"! They are stored in ZW2B_CTRL and replicated with the data. Every later layer has to
"! reproduce them, so a lost or doubled record shows up as a difference and not as a rumour.
CLASS zcl_w2b_control_totals DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    TYPES ty_totals TYPE STANDARD TABLE OF zw2b_ctrl WITH EMPTY KEY.

    "! Journal lines of the leading ledger by company code and period
    METHODS journal
      IMPORTING
        iv_gjahr         TYPE acdoca-gjahr
      RETURNING
        VALUE(rt_totals) TYPE ty_totals.

    "! Purchase order history by plant and posting year
    METHODS purchase_history
      IMPORTING
        iv_gjahr         TYPE ekbe-gjahr
      RETURNING
        VALUE(rt_totals) TYPE ty_totals.

    METHODS save
      IMPORTING
        it_totals TYPE ty_totals.

  PRIVATE SECTION.
    CONSTANTS c_leading_ledger TYPE acdoca-rldnr VALUE '0L'.

    TYPES:
      BEGIN OF ty_sum,
        org_unit     TYPE zw2b_ctrl-org_unit,
        poper        TYPE zw2b_ctrl-poper,
        row_count    TYPE zw2b_ctrl-row_count,
        amount_local TYPE zw2b_ctrl-debit_local,
        amount_group TYPE zw2b_ctrl-debit_group,
      END OF ty_sum,
      ty_sums TYPE STANDARD TABLE OF ty_sum WITH EMPTY KEY.
ENDCLASS.


CLASS zcl_w2b_control_totals IMPLEMENTATION.

  METHOD journal.
    DATA lt_all   TYPE ty_sums.
    DATA lt_debit TYPE ty_sums.
    DATA ls_debit TYPE ty_sum.

    SELECT rbukrs AS org_unit, poper, COUNT( * ) AS row_count
      FROM acdoca
      WHERE rldnr = @c_leading_ledger
        AND gjahr = @iv_gjahr
      GROUP BY rbukrs, poper
      ORDER BY rbukrs, poper
      INTO CORRESPONDING FIELDS OF TABLE @lt_all.

    " debits only: a balanced ledger sums to zero, which would hide every loss
    SELECT rbukrs AS org_unit, poper, SUM( hsl ) AS amount_local, SUM( ksl ) AS amount_group
      FROM acdoca
      WHERE rldnr = @c_leading_ledger
        AND gjahr = @iv_gjahr
        AND drcrk = 'S'
      GROUP BY rbukrs, poper
      ORDER BY rbukrs, poper
      INTO CORRESPONDING FIELDS OF TABLE @lt_debit.

    LOOP AT lt_all INTO DATA(ls_all).
      CLEAR ls_debit.
      READ TABLE lt_debit INTO ls_debit WITH KEY org_unit = ls_all-org_unit poper = ls_all-poper.
      APPEND VALUE #( object      = 'JOURNAL_ITEM'
                      org_unit    = ls_all-org_unit
                      gjahr       = iv_gjahr
                      poper       = ls_all-poper
                      row_count   = ls_all-row_count
                      debit_local = ls_debit-amount_local
                      debit_group = ls_debit-amount_group
                      currency    = 'USD' ) TO rt_totals.
    ENDLOOP.
  ENDMETHOD.


  METHOD purchase_history.
    DATA lt_history TYPE ty_sums.

    SELECT p~werks AS org_unit, COUNT( * ) AS row_count, SUM( e~dmbtr ) AS amount_local
      FROM ekbe AS e
      INNER JOIN ekpo AS p ON p~ebeln = e~ebeln AND p~ebelp = e~ebelp
      WHERE e~gjahr = @iv_gjahr
      GROUP BY p~werks
      ORDER BY p~werks
      INTO CORRESPONDING FIELDS OF TABLE @lt_history.

    LOOP AT lt_history INTO DATA(ls_history).
      APPEND VALUE #( object      = 'PO_HISTORY'
                      org_unit    = ls_history-org_unit
                      gjahr       = iv_gjahr
                      poper       = '000'
                      row_count   = ls_history-row_count
                      debit_local = ls_history-amount_local
                      debit_group = ls_history-amount_local
                      currency    = 'USD' ) TO rt_totals.
    ENDLOOP.
  ENDMETHOD.


  METHOD save.
    MODIFY zw2b_ctrl FROM TABLE @it_totals.
  ENDMETHOD.

ENDCLASS.
