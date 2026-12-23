"! Will this part arrive before the job that needs it?
"!
"! Adds the supplier's usual slip to the promised date and compares the result with the
"! need-by date of the maintenance reservation. Called from the purchase order BAdI, so the
"! buyer sees the answer while the order is still being written.
CLASS zcl_w2b_need_by_check DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    TYPES:
      BEGIN OF ty_result,
        lines_observed TYPE i,
        median_slip    TYPE i,
        projected      TYPE d,
        days_short     TYPE i,
        at_risk        TYPE abap_bool,
      END OF ty_result.

    CONSTANTS:
      c_history_days TYPE i VALUE 365,
      c_min_lines    TYPE i VALUE 10.

    METHODS check
      IMPORTING
        iv_lifnr         TYPE ekko-lifnr
        iv_promised      TYPE d
        iv_need_by       TYPE d
        iv_key_date      TYPE d
      RETURNING
        VALUE(rs_result) TYPE ty_result.

  PRIVATE SECTION.
    TYPES ty_slips TYPE STANDARD TABLE OF i WITH EMPTY KEY.

    METHODS read_slips
      IMPORTING
        iv_lifnr        TYPE ekko-lifnr
        iv_key_date     TYPE d
      RETURNING
        VALUE(rt_slips) TYPE ty_slips.
ENDCLASS.


CLASS zcl_w2b_need_by_check IMPLEMENTATION.

  METHOD check.
    DATA(lt_slips) = read_slips( iv_lifnr    = iv_lifnr
                                 iv_key_date = iv_key_date ).
    rs_result-lines_observed = lines( lt_slips ).

    " too little history: trust the promise and say so through lines_observed
    IF rs_result-lines_observed >= c_min_lines.
      " BY is needed: SORT without it uses the table key, and an empty key sorts nothing
      SORT lt_slips BY table_line.
      DATA(lv_middle) = ( rs_result-lines_observed + 1 ) DIV 2.
      READ TABLE lt_slips INTO rs_result-median_slip INDEX lv_middle.
    ENDIF.

    rs_result-projected = iv_promised + rs_result-median_slip.
    IF iv_need_by IS NOT INITIAL AND rs_result-projected > iv_need_by.
      rs_result-at_risk    = abap_true.
      rs_result-days_short = rs_result-projected - iv_need_by.
    ENDIF.
  ENDMETHOD.


  METHOD read_slips.
    TYPES:
      BEGIN OF ty_received,
        promised TYPE eket-slfdt,
        received TYPE ekbe-budat,
      END OF ty_received.
    DATA lt_received TYPE STANDARD TABLE OF ty_received WITH EMPTY KEY.
    DATA lv_from TYPE d.
    DATA lv_slip TYPE i.

    lv_from = iv_key_date - c_history_days.

    SELECT t~slfdt AS promised, e~budat AS received
      FROM ekbe AS e
      INNER JOIN ekko AS k ON k~ebeln = e~ebeln
      INNER JOIN eket AS t ON t~ebeln = e~ebeln AND t~ebelp = e~ebelp
      INNER JOIN ekpo AS p ON p~ebeln = e~ebeln AND p~ebelp = e~ebelp
      WHERE k~lifnr = @iv_lifnr
        AND e~vgabe = '1'
        AND e~budat BETWEEN @lv_from AND @iv_key_date
        AND p~pstyp = '0'
        AND p~elikz = 'X'
      INTO CORRESPONDING FIELDS OF TABLE @lt_received.

    LOOP AT lt_received INTO DATA(ls_received).
      lv_slip = ls_received-received - ls_received-promised.
      APPEND lv_slip TO rt_slips.
    ENDLOOP.
  ENDMETHOD.

ENDCLASS.
