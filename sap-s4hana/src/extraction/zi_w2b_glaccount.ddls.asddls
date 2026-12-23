@AccessControl.authorizationCheck: #NOT_REQUIRED
@EndUserText.label: 'G/L account with English text'
@Analytics.dataCategory: #DIMENSION
@Analytics.dataExtraction.enabled: true
@ObjectModel.representativeKey: 'GLAccount'
define view entity ZI_W2B_GLAccount
  as select from    ska1 as Account
    left outer join skat as Text on  Text.ktopl = Account.ktopl
                                 and Text.saknr = Account.saknr
                                 and Text.spras = 'E'
{
      @ObjectModel.text.element: [ 'GLAccountLongName' ]
  key Account.saknr as GLAccount,
      Account.ktopl as ChartOfAccounts,
      @Semantics.text: true
      Text.txt50    as GLAccountLongName,
      Account.xbilk as IsBalanceSheetAccount,
      Account.ktoks as GLAccountGroup
}
