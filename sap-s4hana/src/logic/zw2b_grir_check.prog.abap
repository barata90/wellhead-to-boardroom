*&---------------------------------------------------------------------*
*& GR/IR clearing against purchase order history
*&
*& Finance sees one balance on the clearing account. This report splits
*& it by order line and compares the ledger with the order history, so
*& an open item has a buyer and a supplier next to it.
*&---------------------------------------------------------------------*
REPORT zw2b_grir_check.

TABLES lfa1.

SELECTION-SCREEN BEGIN OF BLOCK b1 WITH FRAME TITLE TEXT-b01.
  PARAMETERS     p_bukrs TYPE acdoca-rbukrs OBLIGATORY DEFAULT '2000'.
  PARAMETERS     p_date  TYPE acdoca-budat OBLIGATORY DEFAULT sy-datum.
  PARAMETERS     p_racct TYPE acdoca-racct OBLIGATORY DEFAULT '0021120000'.
  SELECT-OPTIONS s_lifnr FOR lfa1-lifnr.
  PARAMETERS     p_diff  AS CHECKBOX DEFAULT 'X'.
SELECTION-SCREEN END OF BLOCK b1.

CLASS lcl_report DEFINITION FINAL.
  PUBLIC SECTION.
    METHODS run.
  PRIVATE SECTION.
    TYPES:
      BEGIN OF ty_row,
        ebeln      TYPE acdoca-ebeln,
        ebelp      TYPE acdoca-ebelp,
        lifnr      TYPE acdoca-lifnr,
        name1      TYPE lfa1-name1,
        ledger     TYPE acdoca-hsl,
        history    TYPE ekbe-dmbtr,
        difference TYPE acdoca-hsl,
        rhcur      TYPE acdoca-rhcur,
      END OF ty_row.
    DATA mt_rows TYPE STANDARD TABLE OF ty_row WITH EMPTY KEY.
    METHODS select_data.
    METHODS display.
ENDCLASS.

CLASS lcl_report IMPLEMENTATION.
  METHOD run.
    select_data( ).
    IF mt_rows IS INITIAL.
      MESSAGE s002(zw2b).
      RETURN.
    ENDIF.
    display( ).
  ENDMETHOD.

  METHOD select_data.
    SELECT a~ebeln, a~ebelp, a~lifnr, v~name1, a~rhcur, SUM( a~hsl ) AS ledger
      FROM acdoca AS a
      LEFT OUTER JOIN lfa1 AS v ON v~lifnr = a~lifnr
      WHERE a~rldnr  = '0L'
        AND a~rbukrs = @p_bukrs
        AND a~racct  = @p_racct
        AND a~budat <= @p_date
        AND a~lifnr IN @s_lifnr
      GROUP BY a~ebeln, a~ebelp, a~lifnr, v~name1, a~rhcur
      HAVING SUM( a~hsl ) <> 0
      ORDER BY a~ebeln, a~ebelp
      INTO CORRESPONDING FIELDS OF TABLE @mt_rows.

    IF mt_rows IS INITIAL.
      RETURN.
    ENDIF.

    " receipts minus invoices, from the order history
    SELECT ebeln, ebelp, vgabe, SUM( dmbtr ) AS amount
      FROM ekbe
      FOR ALL ENTRIES IN @mt_rows
      WHERE ebeln = @mt_rows-ebeln
        AND ebelp = @mt_rows-ebelp
        AND budat <= @p_date
      GROUP BY ebeln, ebelp, vgabe
      INTO TABLE @DATA(lt_history).
    SORT lt_history BY ebeln ebelp vgabe.

    LOOP AT mt_rows ASSIGNING FIELD-SYMBOL(<ls_row>).
      LOOP AT lt_history INTO DATA(ls_history) WHERE ebeln = <ls_row>-ebeln AND ebelp = <ls_row>-ebelp.
        IF ls_history-vgabe = '1'.
          <ls_row>-history = <ls_row>-history - ls_history-amount.
        ELSEIF ls_history-vgabe = '2'.
          <ls_row>-history = <ls_row>-history + ls_history-amount.
        ENDIF.
      ENDLOOP.
      <ls_row>-difference = <ls_row>-ledger - <ls_row>-history.
    ENDLOOP.

    IF p_diff = abap_true.
      DELETE mt_rows WHERE difference = 0.
    ENDIF.
  ENDMETHOD.

  METHOD display.
    TRY.
        cl_salv_table=>factory(
          IMPORTING
            r_salv_table = DATA(lo_alv)
          CHANGING
            t_table      = mt_rows ).
        lo_alv->get_functions( )->set_all( ).
        lo_alv->get_columns( )->set_optimize( ).
        lo_alv->get_aggregations( )->add_aggregation( 'DIFFERENCE' ).
        lo_alv->display( ).
      CATCH cx_salv_msg cx_salv_not_found cx_salv_data_error cx_salv_existing INTO DATA(lx_salv).
        MESSAGE lx_salv TYPE 'E'.
    ENDTRY.
  ENDMETHOD.
ENDCLASS.

AT SELECTION-SCREEN.
  AUTHORITY-CHECK OBJECT 'F_BKPF_BUK'
    ID 'BUKRS' FIELD p_bukrs
    ID 'ACTVT' FIELD '03'.
  IF sy-subrc <> 0.
    " no display authorization for company code &1
    MESSAGE e003(zw2b) WITH p_bukrs.
  ENDIF.

START-OF-SELECTION.
  NEW lcl_report( )->run( ).
