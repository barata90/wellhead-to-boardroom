"! Implementation class for BAdI ME_PROCESS_PO_CUST.
"!
"! Thin on purpose: it reads the order on screen, asks ZCL_W2B_NEED_BY_CHECK and shows a
"! warning. The rule itself has unit tests, this adapter needs a running purchase order.
CLASS zcl_im_w2b_po_cust DEFINITION
  PUBLIC
  FINAL
  CREATE PUBLIC.

  PUBLIC SECTION.
    INTERFACES if_ex_me_process_po_cust.
ENDCLASS.


CLASS zcl_im_w2b_po_cust IMPLEMENTATION.

  METHOD if_ex_me_process_po_cust~process_schedule.
    INCLUDE mm_messages_mac.

    DATA(ls_schedule) = im_schedule->get_data( ).
    DATA(lo_item)     = im_schedule->get_item( ).
    DATA(ls_item)     = lo_item->get_data( ).
    DATA(ls_header)   = lo_item->get_header( )->get_data( ).

    SELECT SINGLE maabc FROM marc
      WHERE matnr = @ls_item-matnr AND werks = @ls_item-werks
      INTO @DATA(lv_abc).
    IF sy-subrc <> 0 OR lv_abc <> 'A'.
      RETURN.
    ENDIF.

    " the earliest open maintenance reservation that waits for this material
    SELECT MIN( bdter ) FROM resb
      WHERE matnr = @ls_item-matnr
        AND werks = @ls_item-werks
        AND aufnr <> ''
        AND kzear = ''
        AND bdter >= @sy-datum
      INTO @DATA(lv_need_by).

    DATA(ls_result) = NEW zcl_w2b_need_by_check( )->check(
      iv_lifnr    = ls_header-lifnr
      iv_promised = ls_schedule-eindt
      iv_need_by  = lv_need_by
      iv_key_date = sy-datum ).

    IF ls_result-at_risk = abap_true.
      mmpur_metafield mmmfd_delivery_date.
      " &1 usually delivers &2 days late: expect &3, needed by &4
      mmpur_message 'W' 'ZW2B' '001' ls_header-lifnr ls_result-median_slip ls_result-projected lv_need_by.
    ENDIF.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~initialize.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~open.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~process_header.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~process_item.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~process_account.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~check.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~post.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~close.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~fieldselection_header.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~fieldselection_header_refkeys.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~fieldselection_item.
    RETURN.
  ENDMETHOD.

  METHOD if_ex_me_process_po_cust~fieldselection_item_refkeys.
    RETURN.
  ENDMETHOD.

ENDCLASS.
