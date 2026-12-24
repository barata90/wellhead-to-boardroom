# KPI catalog

Generated from [`kpi/catalog.yml`](../kpi/catalog.yml). The definition, the DAX and the independent SQL check come from the same entry,
so the page cannot drift away from the model.

## Finance

### Revenue

Sales of gas, condensate, LPG and crude oil, before royalty and tax.

- **Rule:** The ledger stores revenue as a negative number. The sign is turned here, once, and nowhere else.
- **Owner:** Financial controller
- **Source:** ACDOCA, accounts 41000100 to 41000400

```dax
Revenue =
-1 * CALCULATE(SUM('Journal'[Amount USD]), KEEPFILTERS('Account'[Statement] = "Revenue"))
```

```sql
SUM(revenue)
```

### Lifting cost

Cash cost of producing at the two sites. Head office, depreciation and royalty are left out.

- **Rule:** Accounts are mapped to reporting lines in one table owned by finance, not inside the report.
- **Owner:** Financial controller
- **Source:** ACDOCA, accounts 65010000 to 65100000

```dax
Lifting cost =
CALCULATE(SUM('Journal'[Amount USD]), KEEPFILTERS('Account'[Statement] = "Lifting cost"))
```

```sql
SUM(lifting_cost)
```

### Head office cost

Salaries, professional fees, IT and travel at head office.

- **Rule:** Posted in dirhams and converted by SAP at the peg of 3.6725.
- **Owner:** Financial controller
- **Source:** ACDOCA, accounts 66010000 to 66040000

```dax
Head office cost =
CALCULATE(SUM('Journal'[Amount USD]), KEEPFILTERS('Account'[Statement] = "G&A"))
```

```sql
SUM(ga_cost)
```

### Operating result

Revenue less lifting cost and head office cost.

- **Rule:** Built from the three measures above, so it can never disagree with them.
- **Owner:** Financial controller
- **Source:** ACDOCA

```dax
Operating result =
[Revenue] - [Lifting cost] - [Head office cost]
```

```sql
COALESCE(SUM(revenue), 0) - COALESCE(SUM(lifting_cost), 0) - COALESCE(SUM(ga_cost), 0)
```

### Lifting cost budget

Approved monthly budget for the same accounts and sites.

- **Rule:** Stored on the first day of the month, so a part of a month shows the whole month's budget or none.
- **Owner:** Financial controller
- **Source:** Planning file, finance

```dax
Lifting cost budget =
CALCULATE(SUM('Budget'[Budget USD]), KEEPFILTERS('Account'[Statement] = "Lifting cost"))
```

```sql
SUM(lifting_budget)
```

### Lifting cost over budget

Actual minus budget. Positive means overspent.

- **Rule:** One sign convention for every cost variance in the report.
- **Owner:** Financial controller
- **Source:** ACDOCA and planning file

```dax
Lifting cost over budget =
[Lifting cost] - [Lifting cost budget]
```

```sql
COALESCE(SUM(lifting_cost), 0) - COALESCE(SUM(lifting_budget), 0)
```

### Lifting cost over budget %

Overspend as a share of budget.

- **Rule:** Blank when there is no budget.
- **Owner:** Financial controller
- **Source:** ACDOCA and planning file

```dax
Lifting cost over budget % =
DIVIDE([Lifting cost over budget], [Lifting cost budget])
```

```sql
((COALESCE(SUM(lifting_cost), 0) - COALESCE(SUM(lifting_budget), 0)) ) / NULLIF( SUM(lifting_budget), 0)
```

### Lifting cost per boe

Lifting cost divided by barrels of oil equivalent produced in the same period.

- **Rule:** 6 Mscf of gas counts as one barrel, one tonne of LPG as 7.6. A total divides the two totals; it is not an average of months.
- **Owner:** Financial controller
- **Source:** ACDOCA over hydrocarbon allocation

```dax
Lifting cost per boe =
DIVIDE([Lifting cost], [Produced boe])
```

```sql
1.0 * (SUM(lifting_cost)) / NULLIF(SUM(produced_boe), 0)
```

### Unit cost change

Lifting cost per boe minus the month before.

- **Rule:** Compares with the previous calendar month, whatever period is on the page.
- **Owner:** Financial controller
- **Source:** ACDOCA over hydrocarbon allocation

```dax
Unit cost change =
VAR Before = CALCULATE([Lifting cost per boe], DATEADD('Date'[Date], -1, MONTH))
RETURN IF(ISBLANK(Before) || ISBLANK([Lifting cost per boe]), BLANK(), [Lifting cost per boe] - Before)
```

### Unit cost change from spending

The part of the change caused by spending more or less, at this month's volume.

- **Rule:** Spending part plus volume part equals the whole change, with nothing left over.
- **Owner:** Financial controller
- **Source:** ACDOCA over hydrocarbon allocation

```dax
Unit cost change from spending =
VAR CostBefore = CALCULATE([Lifting cost], DATEADD('Date'[Date], -1, MONTH))
RETURN IF(ISBLANK(CostBefore), BLANK(), DIVIDE([Lifting cost] - CostBefore, [Produced boe]))
```

### Unit cost change from volume

The part caused by spreading last month's cost over more or fewer barrels.

- **Rule:** A shutdown raises unit cost even when nobody spends a dollar more. This measure shows how much.
- **Owner:** Financial controller
- **Source:** ACDOCA over hydrocarbon allocation

```dax
Unit cost change from volume =
VAR CostBefore = CALCULATE([Lifting cost], DATEADD('Date'[Date], -1, MONTH))
VAR VolumeBefore = CALCULATE([Produced boe], DATEADD('Date'[Date], -1, MONTH))
RETURN IF(ISBLANK(CostBefore) || ISBLANK([Produced boe]), BLANK(), DIVIDE(CostBefore, [Produced boe]) - DIVIDE(CostBefore, VolumeBefore))
```

### Revenue year to date

Revenue from 1 January to the end of the last closed month in view.

- **Rule:** The financial year is the calendar year. Closed months only, so a line on a chart stops where the ledger stops.
- **Owner:** Financial controller
- **Source:** ACDOCA

```dax
Revenue year to date =
CALCULATE(TOTALYTD([Revenue], 'Date'[Date]), 'Date'[Closed month] = TRUE())
```

## Operations

### Produced boe

Gas, condensate, LPG and crude oil in barrels of oil equivalent.

- **Rule:** Conversion factors live in one table with a validity date.
- **Owner:** Hydrocarbon accounting
- **Source:** Hydrocarbon allocation, daily

```dax
Produced boe =
SUM('Production'[Produced boe quantity])
```

```sql
SUM(produced_boe)
```

### Production per day

Produced boe divided by the days with a production report.

- **Rule:** A shut-in day counts as a day. A day not reported yet does not.
- **Owner:** Hydrocarbon accounting
- **Source:** Hydrocarbon allocation, daily

```dax
Production per day =
DIVIDE([Produced boe], DISTINCTCOUNT('Production'[Production date]))
```

### Deferred boe

Production that was possible and did not happen, from the deferment log.

- **Rule:** The log records gas. Condensate and LPG lost with it are added in proportion.
- **Owner:** Hydrocarbon accounting
- **Source:** Deferment log and hydrocarbon allocation

```dax
Deferred boe =
SUM('Deferment'[Deferred boe quantity])
```

```sql
SUM(deferred_boe)
```

### Production efficiency

Produced boe as a share of what could have been produced.

- **Rule:** Planned and unplanned losses both count.
- **Owner:** Operations manager
- **Source:** Hydrocarbon allocation and deferment log

```dax
Production efficiency =
DIVIDE([Produced boe], [Produced boe] + [Deferred boe])
```

```sql
1.0 * (SUM(produced_boe)) / NULLIF(COALESCE(SUM(produced_boe), 0) + COALESCE(SUM(deferred_boe), 0), 0)
```

### Flared gas

Gas burned at the flare, million standard cubic feet.

- **Rule:** Readings that arrive in thousand scf are converted by a logged steward correction.
- **Owner:** HSE data steward
- **Source:** Production report, daily

```dax
Flared gas =
SUM('Production'[Flared gas MMscf])
```

```sql
SUM(flared_mmscf)
```

### Flaring intensity

Standard cubic feet flared for each boe produced.

- **Rule:** Makes a small and a large site comparable.
- **Owner:** HSE data steward
- **Source:** Production report, daily

```dax
Flaring intensity =
DIVIDE([Flared gas] * 1000000, [Produced boe])
```

```sql
1.0 * (1000000 * SUM(flared_mmscf)) / NULLIF(SUM(produced_boe), 0)
```

## Maintenance

### Preventive maintenance compliance

Share of preventive orders completed no later than seven days after the due date.

- **Rule:** Counted in the month they were due. Orders still inside the seven days are left out.
- **Owner:** Maintenance planning
- **Source:** AUFK, AFIH, AFKO

```dax
Preventive maintenance compliance =
VAR OnTime = CALCULATE(COUNTROWS('Maintenance order'), 'Maintenance order'[Compliance] = "On time", USERELATIONSHIP('Maintenance order'[Due date], 'Date'[Date]))
VAR Judged = CALCULATE(COUNTROWS('Maintenance order'), 'Maintenance order'[Compliance] IN {"On time", "Late"}, USERELATIONSHIP('Maintenance order'[Due date], 'Date'[Date]))
RETURN DIVIDE(OnTime + 0, Judged)
```

```sql
1.0 * (COALESCE(SUM(pm_on_time), 0)) / NULLIF(SUM(pm_due), 0)
```

### Breakdown orders

Corrective orders raised after a failure.

- **Rule:** Counted in the month the order was created.
- **Owner:** Maintenance planning
- **Source:** AUFK, QMEL

```dax
Breakdown orders =
CALCULATE(COUNTROWS('Maintenance order'), KEEPFILTERS('Maintenance order'[Order type] = "Breakdown"))
```

```sql
SUM(breakdowns)
```

### Downtime hours

Hours a machine stood still, from the malfunction start and end in the notification.

- **Rule:** Hours belong to the month the breakdown order was created.
- **Owner:** Maintenance planning
- **Source:** QMEL, QMIH

```dax
Downtime hours =
CALCULATE(SUM('Maintenance order'[Hours down]), KEEPFILTERS('Maintenance order'[Order type] = "Breakdown"))
```

```sql
SUM(downtime_hours)
```

### Mean time to repair

Downtime hours per breakdown that stopped the machine.

- **Rule:** Breakdowns without downtime are left out, otherwise small defects hide long repairs.
- **Owner:** Maintenance planning
- **Source:** QMEL, QMIH

```dax
Mean time to repair =
DIVIDE([Downtime hours], CALCULATE([Breakdown orders], 'Maintenance order'[Hours down] > 0))
```

```sql
1.0 * (SUM(downtime_hours)) / NULLIF(SUM(breakdowns_down), 0)
```

### Maintenance cost

Lifting cost posted to a maintenance order.

- **Rule:** Taken from the ledger, not from the order's planned cost.
- **Owner:** Maintenance planning
- **Source:** ACDOCA with order number

```dax
Maintenance cost =
CALCULATE([Lifting cost], FILTER('Journal', NOT ISBLANK('Journal'[Order no])))
```

```sql
SUM(maintenance_cost)
```

## Supply chain

### On-time delivery

Share of stock order lines that arrived by the first promised date.

- **Rule:** Measured on the first promise (SLFDT). An open line past its promise counts as late.
- **Owner:** Procurement
- **Source:** EKPO, EKET, EKBE

```dax
On-time delivery =
VAR Due = CALCULATE(COUNTROWS('PO line'), 'PO line'[Due] = TRUE(), 'PO line'[Line type] = "Stock")
VAR InTime = CALCULATE(COUNTROWS('PO line'), 'PO line'[Due] = TRUE(), 'PO line'[Line type] = "Stock", 'PO line'[Late] = FALSE())
RETURN DIVIDE(InTime + 0, Due)
```

```sql
1.0 * (COALESCE(SUM(po_on_time), 0)) / NULLIF(SUM(po_due), 0)
```

### On-time delivery after rescheduling

The same share measured on the latest agreed date.

- **Rule:** Shown only next to the first one. Moving the date (EINDT) is how a late line stops looking late.
- **Owner:** Procurement
- **Source:** EKPO, EKET, EKBE

```dax
On-time delivery after rescheduling =
VAR Due = CALCULATE(COUNTROWS('PO line'), 'PO line'[Due] = TRUE(), 'PO line'[Line type] = "Stock")
VAR InTime = CALCULATE(COUNTROWS('PO line'), 'PO line'[Due] = TRUE(), 'PO line'[Line type] = "Stock", 'PO line'[Late after rescheduling] = FALSE())
RETURN DIVIDE(InTime + 0, Due)
```

```sql
1.0 * (COALESCE(SUM(po_on_time_moved), 0)) / NULLIF(SUM(po_due), 0)
```

### Average days late

Days past the first promise, for late lines only.

- **Rule:** Lines on time are left out, so early deliveries cannot cancel late ones.
- **Owner:** Procurement
- **Source:** EKET, EKBE

```dax
Average days late =
CALCULATE(AVERAGE('PO line'[Days late]), 'PO line'[Late] = TRUE(), 'PO line'[Due] = TRUE(), 'PO line'[Line type] = "Stock")
```

```sql
1.0 * (SUM(days_late)) / NULLIF(SUM(po_late), 0)
```

### Open order value

Value of order lines that have not been delivered in full.

- **Rule:** Placed in the month of the first promised date.
- **Owner:** Procurement
- **Source:** EKPO, EKBE

```dax
Open order value =
CALCULATE(SUM('PO line'[Net value USD]), 'PO line'[Open] = TRUE())
```

```sql
SUM(open_po_value)
```

### Ordered value

Value of order lines by the date the order was placed.

- **Rule:** Uses the order date instead of the promised date.
- **Owner:** Procurement
- **Source:** EKKO, EKPO

```dax
Ordered value =
CALCULATE(SUM('PO line'[Net value USD]), USERELATIONSHIP('PO line'[PO date], 'Date'[Date]))
```

```sql
SUM(ordered_value)
```

### Critical spares past need-by date

Open order lines for critical spares whose need-by date has passed.

- **Rule:** The need-by date comes from the reservation of the maintenance order, not from the purchase order.
- **Owner:** Maintenance planning
- **Source:** EKPO, RESB, MARC

```dax
Critical spares past need-by date =
CALCULATE(COUNTROWS('PO line'), 'PO line'[Critical] = TRUE(), 'PO line'[Open] = TRUE(), 'PO line'[Misses need-by date] = TRUE())
```

```sql
SUM(critical_missing)
```

## HSE

### Hours worked

Hours worked by employees and contractors together.

- **Rule:** Contractors carry most of the exposure and are always included.
- **Owner:** HSE data steward
- **Source:** HSE monthly return

```dax
Hours worked =
SUM('Exposure hours'[Hours])
```

```sql
SUM(exposure_hours)
```

### Recordable injuries

Medical treatment, restricted work and lost time injuries.

- **Rule:** First aid cases are counted separately.
- **Owner:** HSE data steward
- **Source:** SAP EHS incident log

```dax
Recordable injuries =
CALCULATE(COUNTROWS('Safety event'), 'Safety event'[Recordable] = TRUE())
```

```sql
SUM(recordables)
```

### TRIR

Total recordable injury rate, recordable injuries per million hours worked.

- **Rule:** Per million hours, as IOGP reports it. OSHA uses 200,000 hours, which gives a number five times smaller. A month without injuries shows 0, not an empty cell.
- **Owner:** HSE data steward
- **Source:** SAP EHS incident log and HSE return

```dax
TRIR =
DIVIDE(([Recordable injuries] + 0) * 1000000, [Hours worked])
```

```sql
1.0 * (1000000 * COALESCE(SUM(recordables), 0)) / NULLIF(SUM(exposure_hours), 0)
```

### TRIR last 12 months

TRIR over the twelve months ending with the last closed month in view.

- **Rule:** One injury moves a monthly rate too much to say anything. Twelve months is the shortest window shown to the board, so the measure stays blank until twelve months of hours are in.
- **Owner:** HSE data steward
- **Source:** SAP EHS incident log and HSE return

```dax
TRIR last 12 months =
CALCULATE(
    VAR Twelve = DATESINPERIOD('Date'[Date], MAX('Date'[Date]), -12, MONTH)
    VAR Months = CALCULATE(DISTINCTCOUNT('Exposure hours'[Month start]), Twelve)
    RETURN IF(Months = 12, CALCULATE([TRIR], Twelve)),
    'Date'[Closed month] = TRUE()
)
```

### Near misses per million hours

Near misses reported per million hours worked.

- **Rule:** More can mean more danger or better reporting, so it has no good or bad color.
- **Owner:** HSE data steward
- **Source:** SAP EHS incident log and HSE return

```dax
Near misses per million hours =
DIVIDE((CALCULATE(COUNTROWS('Safety event'), 'Safety event'[Event type] = "Near miss") + 0) * 1000000, [Hours worked])
```

```sql
1.0 * (1000000 * COALESCE(SUM(near_misses), 0)) / NULLIF(SUM(exposure_hours), 0)
```

## People

### Headcount

Employees on the payroll at the end of the last month in view.

- **Rule:** A quarter shows its last month. Adding three month-ends would count everybody three times.
- **Owner:** HR business partner
- **Source:** SuccessFactors, employee file

```dax
Headcount =
CALCULATE(SUM('Workforce'[People]), LASTDATE('Workforce'[Month start]))
```

```sql
SUM(headcount)
```

### Emiratisation rate

UAE nationals as a share of headcount at month end.

- **Rule:** Same moment as headcount. The month is fixed first and nationals are picked second, otherwise a team without nationals would fall back to an older month.
- **Owner:** HR business partner
- **Source:** SuccessFactors, employee file

```dax
Emiratisation rate =
VAR Nationals = CALCULATE(CALCULATE(SUM('Workforce'[People]), KEEPFILTERS('Workforce'[UAE national] = TRUE())), LASTDATE('Workforce'[Month start]))
RETURN DIVIDE(Nationals + 0, [Headcount])
```

```sql
1.0 * (COALESCE(SUM(uae_nationals), 0)) / NULLIF(SUM(headcount), 0)
```

### Overtime hours

Overtime worked by operations, maintenance and logistics staff.

- **Rule:** Office staff are not paid overtime and are left out.
- **Owner:** HR business partner
- **Source:** Time management export

```dax
Overtime hours =
SUM('Workforce'[Overtime worked])
```

```sql
SUM(overtime_hours)
```

### Average base salary

Monthly base salary per employee at month end.

- **Rule:** Built on a column hidden by object-level security. Outside HR the measure does not exist.
- **Owner:** HR business partner
- **Source:** SuccessFactors, employee file
- **Access:** HR business partners only (object-level security)

```dax
Average base salary =
DIVIDE(CALCULATE(SUM('Workforce'[Base salary USD]), LASTDATE('Workforce'[Month start])), [Headcount])
```

```sql
1.0 * (SUM(base_salary)) / NULLIF(SUM(headcount), 0)
```

## Data quality

### Quality rules passed

Share of data quality rules that found nothing wrong in the last run.

- **Rule:** Shown on every page, so a reader knows how far to trust the numbers above it.
- **Owner:** Data platform
- **Source:** Quality gate notebook

```dax
Quality rules passed =
DIVIDE(CALCULATE(COUNTROWS('Quality rule'), 'Quality rule'[Status] = "Pass") + 0, COUNTROWS('Quality rule'))
```
