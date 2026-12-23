import type { Copy } from '@/components/order-slip';
import { at, story } from './data';
import { day, dec, int, pct, usd, usd2 } from './format';

const { part, cost, ids, warning, on_time } = story;
const [feb, mar] = ['2026-02', '2026-03'] as const;
const change = (name: string) => at(name, mar) / at(name, feb) - 1;

export const copies: Copy[] = [
  {
    id: 'procurement',
    name: 'Procurement',
    paper: 'canary',
    tables: 'SAP tables EKKO, EKPO, EKET, EKBE',
    fields: [
      ['Ordered', day(part.ordered)],
      ['Promised', day(part.promised)],
      ['Needed by', day(part.need_by)],
      ['Received', day(part.received)],
      ['Days late', int(part.days_late)],
      ['Chance on the order day', pct(warning.first_day[1] as number)],
    ],
    reading: `Reports measured against the last promise showed ${pct(on_time.rescheduled)} of orders on time. Measured against the supplier's first promise it was ${pct(on_time.first_promise)}, and this order was one of the misses.`,
  },
  {
    id: 'maintenance',
    name: 'Maintenance',
    paper: 'goldenrod',
    tables: 'SAP tables AUFK, AFIH, QMEL, EQUI',
    fields: [
      ['Maintenance order', ids.maintenance_order],
      ['Equipment', 'Compressor K-301'],
      ['Tripped', day(part.trip)],
      ['Back online', day(part.back_online)],
      ['Hours down', dec(part.hours_down)],
      ['Days waiting for the seal', `${cost.waiting_days} of ${cost.outage_days}`],
    ],
    reading: `The repair took ${cost.outage_days - cost.waiting_days} days. The other ${cost.waiting_days} went by with the compressor open and the part still on its way.`,
  },
  {
    id: 'operations',
    name: 'Operations',
    paper: 'pink',
    tables: 'Daily production report, deferment log',
    fields: [
      ['February, boe per day', int(at('Production per day', feb))],
      ['March, boe per day', int(at('Production per day', mar))],
      ['Deferred while waiting', `${int(cost.deferred_boe_waiting)} boe`],
      ['Efficiency in February', pct(at('Production efficiency', feb), 1)],
      ['Efficiency in March', pct(at('Production efficiency', mar), 1)],
      ['Gas flared in March', `${dec(at('Flared gas', mar))} MMscf`],
    ],
    reading: `The gas is still in the reservoir, so it counts as deferred, and the revenue comes later. The flaring does not wait: it rose ${pct(change('Flared gas'))} in the month of the trip.`,
  },
  {
    id: 'finance',
    name: 'Finance',
    paper: 'green',
    tables: 'SAP table ACDOCA',
    fields: [
      ['Value of this order', usd(part.value_usd)],
      ['Extra repair cost', usd(cost.extra_cost_usd)],
      ['Revenue held back', usd(cost.deferred_revenue_waiting_usd)],
      ['Unit cost in March', `${usd2(at('Lifting cost per boe', mar))} per boe`],
      ['Without the outage', `${usd2(cost.march_unit_cost_without_outage)} per boe`],
      ['Rented compressor', usd(cost.extra_cost_by_category.Rental)],
    ],
    reading: `Every dollar of the seal held back ${int(cost.deferred_revenue_waiting_usd / part.value_usd)} dollars of revenue. The ledger shows the ${usd(part.value_usd)} on one line and never connects it to the rest.`,
  },
  {
    id: 'hse',
    name: 'HSE',
    paper: 'salmon',
    tables: 'Incident register, contractor hours',
    fields: [
      ['Hours worked in March', int(at('Hours worked', mar))],
      ['Recordable injuries', int(at('Recordable injuries', mar))],
      ['TRIR, last 12 months', dec(at('TRIR last 12 months', mar), 2)],
      ['Near misses, February', `${dec(at('Near misses per million hours', feb))} per M hours`],
      ['Near misses, March', `${dec(at('Near misses per million hours', mar))} per M hours`],
      ['Flaring intensity', `${dec(at('Flaring intensity', mar))} scf/boe`],
    ],
    reading: `Near misses per hour worked rose ${pct(change('Near misses per million hours'))} in the month of the repair. Two injuries are too few to call a trend, so the report puts near misses next to the injury rate.`,
  },
  {
    id: 'hr',
    name: 'HR',
    paper: 'blue',
    tables: 'Employee master, time records',
    fields: [
      ['Headcount', int(at('Headcount', mar))],
      ['Overtime, February', `${int(at('Overtime hours', feb))} h`],
      ['Overtime, March', `${int(at('Overtime hours', mar))} h`],
      ['Overtime on this repair', usd(cost.extra_cost_by_category.Overtime)],
      ['Emiratisation rate', pct(at('Emiratisation rate', mar), 1)],
      ['Pay by job family', 'HR only'],
    ],
    reading: `Overtime rose ${pct(change('Overtime hours'))} in one month. Pay exists in the same model, but every role except HR opens it without that column.`,
  },
  {
    id: 'board',
    name: 'Board',
    paper: 'white',
    tables: 'Board pack for March 2026',
    fields: [
      ['Operating result', `$${dec(at('Operating result', mar) / 1e6)} M`],
      ['Production', `${int(at('Production per day', mar))} boe/d`],
      ['Unit cost', `${usd2(at('Lifting cost per boe', mar))} per boe`],
      ['Held back by one part', `$${dec(cost.deferred_revenue_waiting_usd / 1e6)} M`],
      ['Production efficiency', pct(at('Production efficiency', mar), 1)],
      ['Orders on time', pct(at('On-time delivery', mar), 1)],
    ],
    reading: 'One late part explains the month. Since then, every critical order with less than an even chance of arriving in time reaches the maintenance manager by seven in the morning.',
  },
];
