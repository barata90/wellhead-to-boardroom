# 001. How data leaves SAP S/4HANA

**Status:** accepted, November 2026. Review when SAP Business Data Cloud Connect for Microsoft Fabric is generally available.

## The situation

Many Fabric and Azure Data Factory pipelines read SAP through the ODP framework over RFC. SAP has closed that door step by step:

- SAP Note 3255746 says that customers and other vendors may not use the RFC modules of ODP.
- Security note 3748819 (June 2026, CVE-2026-44754) makes the system reject callers that are not SAP products.
- Note 3731818 offers a temporary opt-out. It is [reported](https://torck.io/en/sap-odp-rfc-block) to end on **31 December 2026**.
- Note 3439624 helps a customer find out which of their connections are affected.

Microsoft documents that its [SAP CDC connector](https://learn.microsoft.com/en-us/azure/data-factory/sap-change-data-capture-introduction-architecture) uses this interface.

So the question for any SAP reporting platform is which route to take from here, and how much has to change when the route changes again.

## The options

| Route | Changes only | License | Suits | Against it |
|---|---|---|---|---|
| Datasphere replication flow on CDS views, to a lake that Fabric reads | yes, trigger-based | Datasphere, premium outbound volume | large, busy tables | another product to run |
| OData V4 with delta links | yes, if the service supports it | none beyond S/4HANA | small tables | slow above a few hundred thousand rows |
| SAP BDC Connect for Fabric | shares data products without copies | Business Data Cloud | the long term | announced, general availability not confirmed when this was written |
| SAP CDC connector (ODP over RFC) | yes | Fabric capacity | nothing new | blocked, see above |
| A partner tool with its own add-on | yes | separate | a landscape that already has one | another vendor in the change path |
| Nightly files from an ABAP job | no | none | emergencies | nobody notices when a file is missing |

## The decision

1. Seven large objects (ledger, orders, schedule lines, order history, requirements, maintenance orders, malfunctions) go through a **Datasphere replication flow** with change data capture.
2. Small tables go over **OData V4** with delta links.
3. Both read the same **CDS views**. The views are the contract. They carry the names, the units and the access controls, so the transport below them can be replaced without touching a notebook.
4. SAP computes its own **control totals** in ABAP, and they travel with the data. Whatever the route, the totals have to match to the cent.

## What follows from it

- When BDC Connect for Fabric is ready, `replication-flow.yml` goes and the notebooks read a shared data product. Bronze changes, silver does not.
- Datasphere charges for outbound volume. Views without change data capture are loaded in full, so only small ones may skip it.
- A replication flow needs free batch work processes in S/4HANA. The flow is limited to eight threads, agreed with Basis.

## Where to look

`sap-s4hana/src/extraction/`, `sap-business-data-cloud/replication-flow.yml`, `microsoft-fabric/workspace/nb_15_odata_delta.Notebook/`, and `tests/test_sap_bdc.py`, which fails when these three disagree.
