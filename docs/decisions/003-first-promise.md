# 003. "On time" means the supplier's first promise

**Status:** accepted by Procurement, Maintenance planning and Finance (all fictional), November 2026.

## The situation

SAP keeps two dates on a schedule line. `EKET-SLFDT`, the statistics-relevant delivery date, holds the first promise unless somebody overwrites it. `EKET-EINDT` is the current date, and buyers move it when a supplier asks. SAP's own vendor evaluation reads the first one. Reports that join `EKPO`, `EKET` and `EKBE` by hand often read the second.

In 23 months the two definitions differ by 18 points: 70% on time against the first promise, 88% against the current one. The compressor seal that this project follows was never rescheduled, so both definitions count it as late. The other lines are the reason nobody was worried about this supplier.

## The arguments

- **Procurement** preferred the current date. A supplier that warns early is easier to work with, and the KPI should not punish it.
- **Maintenance planning** needs the first date. A shutdown is planned on it.
- **Finance** cares that the definition does not change between two board meetings.

## The decision

- *On-time delivery* compares the receipt with the **first promise** and is the target.
- *On-time delivery after rescheduling* is shown next to it, without a target. The distance between the two says how often dates move.
- A receipt up to and including the promised day counts as on time. There is no tolerance, because a tolerance is a second place to argue.
- An open line past its promise counts as late from the next day. Waiting for the receipt would let the worst cases stay invisible.
- Only stock orders count. A service has no goods receipt that means the same thing.

## Where to look

`kpi/catalog.yml` holds the definition. The DAX, the SQL, the report text and `docs/kpi-catalog.md` are generated from it.
