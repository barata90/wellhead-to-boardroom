# Using the report

For people who read the numbers. Ten minutes.

## Six pages, one question each

| Page | The question it answers |
|---|---|
| The month | How did the month go, and what needs a decision? |
| Cost per barrel | Did we spend more, or produce less? |
| Supply chain | Which parts will be late, and does it matter? |
| Maintenance | Are we fixing machines before or after they fail? |
| Safety and people | Is anyone at risk, and are teams stretched? |
| Can I trust it? | What did the checks find in the last run? |

Pick a month and a site at the top left. The choice stays when you change the page.

## Three things that save time

- **Right-click a number and choose "Show as a table".** That is the quickest way to the rows behind it.
- **Look up the definition.** Every measure has one, with an owner and a source table. They are in the [KPI catalog](kpi-catalog.md), and in Excel or Power BI Desktop they appear when you point at the name of the measure. If the definition does not match how you use the word, tell the owner. Do not build your own version next to it.
- **Start from the last page before a meeting.** If a rule failed last night, you want to know it before somebody asks.

## Words that are easy to misread

| Word | Here it means |
|---|---|
| On time | received by the date the supplier **first** promised |
| Deferred | not produced now, still in the reservoir. It is not lost, and the revenue comes later |
| Lifting cost per boe | cost of operating the field and the plant, divided by barrels produced. No depreciation, no head office |
| boe | six thousand cubic feet of gas count as one barrel of oil |
| TRIR | recordable injuries per million hours, contractors included |
| Critical spare | a part without which a compressor, a pump or a safety system stops |

## Making your own report

You may connect Excel or Power BI Desktop to the model "Sambuk Upstream". You get the same numbers and the same limits as in the report. Two rules keep it that way:

1. Use the measures that exist. If one is missing, ask for it, and everybody gets it.
2. A report that is read by more than your own team moves into the shared workspace, where it gets an owner and a test.

## When a number looks wrong

Write down the page, the month, the site and what you expected. Send it to the owner of the measure and to the data platform team. "It looks wrong" is enough to start.
