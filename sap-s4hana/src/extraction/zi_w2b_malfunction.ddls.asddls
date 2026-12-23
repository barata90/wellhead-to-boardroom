@AccessControl.authorizationCheck: #CHECK
@EndUserText.label: 'Breakdowns with start, end and duration'
@Analytics.dataExtraction: { enabled: true, delta.changeDataCapture.automatic: true }
define view entity ZI_W2B_Malfunction
  as select from qmel as Notification
    inner join   qmih as Detail    on Detail.qmnum = Notification.qmnum
    inner join   equz as Segment   on  Segment.equnr = Detail.equnr
                                   and Segment.datbi = '99991231'
    inner join   iloa as Location  on Location.iloan = Segment.iloan
{
  key Notification.qmnum as MaintenanceNotification,
      Notification.qmart as NotificationType,
      Notification.qmtxt as NotificationText,
      Notification.qmdat as NotificationCreationDate,
      Notification.aufnr as MaintenanceOrder,
      Detail.equnr       as Equipment,
      Location.swerk     as MaintenancePlant,
      Detail.msaus       as MaintenanceObjectIsDown,
      Detail.ausvn       as MalfunctionStartDate,
      Detail.auztv       as MalfunctionStartTime,
      Detail.ausbs       as MalfunctionEndDate,
      Detail.auztb       as MalfunctionEndTime,
      Detail.eauszt      as MaintNotificationDowntimeDuration
}
