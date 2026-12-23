"! Stub of the SAP BAdI interface, signatures only. Used by the linter, never imported.
INTERFACE if_ex_me_process_po_cust PUBLIC.
  METHODS initialize.
  METHODS open
    IMPORTING im_header TYPE REF TO if_purchase_order_mm im_trtyp TYPE trtyp.
  METHODS process_header
    IMPORTING im_header TYPE REF TO if_purchase_order_mm.
  METHODS process_item
    IMPORTING im_item TYPE REF TO if_purchase_order_item_mm.
  METHODS process_schedule
    IMPORTING im_schedule TYPE REF TO if_purchase_order_schedule_mm.
  METHODS process_account
    IMPORTING im_account TYPE REF TO if_purchase_order_account_mm.
  METHODS check
    IMPORTING im_header TYPE REF TO if_purchase_order_mm
    CHANGING ch_failed TYPE mmpur_bool.
  METHODS post
    IMPORTING im_header TYPE REF TO if_purchase_order_mm im_ebeln TYPE ebeln.
  METHODS close
    IMPORTING im_header TYPE REF TO if_purchase_order_mm.
  METHODS fieldselection_header
    IMPORTING im_header TYPE REF TO if_purchase_order_mm.
  METHODS fieldselection_header_refkeys
    IMPORTING im_header TYPE REF TO if_purchase_order_mm.
  METHODS fieldselection_item
    IMPORTING im_header TYPE REF TO if_purchase_order_mm im_item TYPE REF TO if_purchase_order_item_mm.
  METHODS fieldselection_item_refkeys
    IMPORTING im_header TYPE REF TO if_purchase_order_mm im_item TYPE REF TO if_purchase_order_item_mm.
ENDINTERFACE.
