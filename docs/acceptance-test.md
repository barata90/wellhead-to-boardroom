# Acceptance test

Each department checks its own figures in the test environment, with its own sign-in. A line is passed when the person in the first column says so, not when the developer does.

Use November 2026 unless a line says otherwise. The numbers below come from the synthetic data of this repository, so anybody can repeat the test.

## Finance

| Who | Do this | Expected | Passed |
|---|---|---|---|
| Financial controller | Open "Cost per barrel", year 2026 | March shows $5.33 per boe | |
| Financial controller | Look at the split below it | March: +$0.58 from spending, -$0.06 from volume, together +$0.53 | |
| Financial controller | Compare lifting cost for August 2026 with table `ACDOCA` in SAP | $13,835,651 on both sides | |
| Financial controller | Ask for the definition of lifting cost | it names the accounts, the owner and the sign rule | |

## Supply chain

| Who | Do this | Expected | Passed |
|---|---|---|---|
| Buyer | Open "Supply chain", March 2026 | 66.5% on time against the first promise, 85.1% after rescheduling | |
| Buyer | Look for purchase order 4500011331 | 41 days late, promised 6 February, received 19 March | |
| Buyer | Look for headcount or overtime | the fields do not exist for this role | |

## Maintenance

| Who | Do this | Expected | Passed |
|---|---|---|---|
| Maintenance planner | Open "Maintenance", list of spares at risk | 41 open lines, 16 of them below 50% | |
| Maintenance manager | Receive an approval for one of them, choose "Expedite the order" and write a comment | the buyer gets a mail with the comment | |
| Maintenance manager | Leave the next one unanswered for two days | the operations manager is told, the list says "Escalated" | |

## Operations and HSE

| Who | Do this | Expected | Passed |
|---|---|---|---|
| Hydrocarbon accountant | Open "The month", March 2026 | 92,570 boe per day, efficiency 90.1% | |
| Hydrocarbon accountant | Open the balance of meter FT-2108 | flagged on 31 July 2026, calibrated on 14 September | |
| HSE data steward | Open "Safety and people", March 2026 | 2 recordable injuries, TRIR of the last twelve months 1.44 | |
| HSE data steward | Enter a correction for contractor hours with a reason | the next run uses it, and the row is marked as corrected | |

## People and access

| Who | Do this | Expected | Passed |
|---|---|---|---|
| HR business partner | Open average base salary by site | a value for each of the three sites | |
| Manager of the gas plant | Open any page | only the gas plant, also in the totals | |
| Manager of the gas plant | Export the data of a visual to Excel | only the gas plant | |
| Board member | Open average base salary | the field does not exist for this role | |

## The night that goes wrong

| Who | Do this | Expected | Passed |
|---|---|---|---|
| Data platform | Post one journal batch twice in test | silver holds each line once, the totals agree with SAP | |
| Data platform | Remove one journal line in bronze | the gate closes at Q02, the report keeps the old figures, a message names the document | |
| Data platform | Let the gate stay closed for a second night | no second message in the channel | |

Signed by, date, work item:
