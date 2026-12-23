"! Lateness of purchase order lines against the date the supplier first promised.
"!
"! The date a buyer sees in the order (EKET-EINDT) is moved when a delivery slips, so a
"! line can look on time and still be weeks late. This class measures against EKET-SLFDT.
CLASS zcl_w2b_late_spares DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    TYPES:
      BEGIN OF ty_line,
        ebeln            TYPE ekpo-ebeln,
        ebelp            TYPE ekpo-ebelp,
        matnr            TYPE ekpo-matnr,
        werks            TYPE ekpo-werks,
        lifnr            TYPE ekko-lifnr,
        promised         TYPE eket-slfdt,
        rescheduled      TYPE eket-eindt,
        need_by          TYPE resb-bdter,
        received         TYPE ekbe-budat,
        days_late        TYPE i,
        hidden_days_late TYPE i,
        misses_need_by   TYPE abap_bool,
      END OF ty_line,
      ty_lines TYPE STANDARD TABLE OF ty_line WITH EMPTY KEY.

    "! Critical lines (MARC-MAABC = 'A') of one plant as they stood on a key date
    METHODS read
      IMPORTING
        iv_werks        TYPE ekpo-werks
        iv_key_date     TYPE d
      RETURNING
        VALUE(rt_lines) TYPE ty_lines.

    "! Days past a date. Not received yet counts up to the key date. Never negative.
    CLASS-METHODS days_past
      IMPORTING
        iv_target      TYPE d
        iv_received    TYPE d
        iv_key_date    TYPE d
      RETURNING
        VALUE(rv_days) TYPE i.

  PRIVATE SECTION.
    CONSTANTS:
      c_goods_receipt TYPE ekbe-vgabe VALUE '1',
      c_critical      TYPE marc-maabc VALUE 'A'.
ENDCLASS.


CLASS zcl_w2b_late_spares IMPLEMENTATION.

  METHOD read.
    TYPES:
      BEGIN OF ty_receipt,
        ebeln TYPE ekbe-ebeln,
        ebelp TYPE ekbe-ebelp,
        budat TYPE ekbe-budat,
      END OF ty_receipt.
    DATA lt_receipts TYPE SORTED TABLE OF ty_receipt WITH NON-UNIQUE KEY ebeln ebelp budat.

    SELECT p~ebeln, p~ebelp, p~matnr, p~werks, k~lifnr,
           t~slfdt AS promised, t~eindt AS rescheduled, r~bdter AS need_by
      FROM ekpo AS p
      INNER JOIN ekko AS k ON k~ebeln = p~ebeln
      INNER JOIN eket AS t ON t~ebeln = p~ebeln AND t~ebelp = p~ebelp
      INNER JOIN marc AS c ON c~matnr = p~matnr AND c~werks = p~werks
      LEFT OUTER JOIN resb AS r ON r~ebeln = p~ebeln AND r~ebelp = p~ebelp
      WHERE p~werks = @iv_werks
        AND p~loekz = ''
        AND c~maabc = @c_critical
        AND k~bedat <= @iv_key_date
      ORDER BY p~ebeln, p~ebelp
      INTO CORRESPONDING FIELDS OF TABLE @rt_lines.

    IF rt_lines IS INITIAL.
      RETURN.
    ENDIF.

    SELECT e~ebeln, e~ebelp, e~budat
      FROM ekbe AS e
      INNER JOIN ekpo AS p ON p~ebeln = e~ebeln AND p~ebelp = e~ebelp
      WHERE p~werks = @iv_werks
        AND e~vgabe = @c_goods_receipt
        AND e~budat <= @iv_key_date
      INTO CORRESPONDING FIELDS OF TABLE @lt_receipts.

    LOOP AT rt_lines ASSIGNING FIELD-SYMBOL(<ls_line>).
      " the last receipt completes the line
      LOOP AT lt_receipts INTO DATA(ls_receipt) WHERE ebeln = <ls_line>-ebeln AND ebelp = <ls_line>-ebelp.
        <ls_line>-received = ls_receipt-budat.
      ENDLOOP.

      <ls_line>-days_late = days_past( iv_target   = <ls_line>-promised
                                       iv_received = <ls_line>-received
                                       iv_key_date = iv_key_date ).
      <ls_line>-hidden_days_late = <ls_line>-days_late - days_past( iv_target   = <ls_line>-rescheduled
                                                                   iv_received = <ls_line>-received
                                                                   iv_key_date = iv_key_date ).
      IF <ls_line>-need_by IS NOT INITIAL
          AND days_past( iv_target   = <ls_line>-need_by
                         iv_received = <ls_line>-received
                         iv_key_date = iv_key_date ) > 0.
        <ls_line>-misses_need_by = abap_true.
      ENDIF.
    ENDLOOP.
  ENDMETHOD.


  METHOD days_past.
    DATA(lv_end) = iv_received.
    IF lv_end IS INITIAL.
      lv_end = iv_key_date.
    ENDIF.
    rv_days = lv_end - iv_target.
    IF rv_days < 0.
      rv_days = 0.
    ENDIF.
  ENDMETHOD.

ENDCLASS.
