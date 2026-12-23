# From a change to production

One repository, three environments. Development, test and production share nothing: separate Fabric workspaces, Key Vaults, Power Platform environments and SAP systems.

## The route of a change

1. **Branch.** One change, one branch, one description of what a user will notice.
2. **Pull request.** The pipeline lints and tests the ABAP, rebuilds the data, compares DAX with SQL on every measure, compiles the warehouse and packs the flows. A KPI definition is reviewed by its owner, not only by a developer.
3. **Merge.** The same commit is released to test.
4. **Acceptance.** The department runs its part of `docs/acceptance-test.md` in test and signs it in the work item.
5. **Production.** An approval on the environment `w2b-prod` starts the release, inside the change window of the maintenance calendar and never on a closing day.
6. **The morning after.** The run at 05:30 is watched, and three figures are compared with the day before.

## Who carries which part

| Part | Carried by | Changed on the way |
|---|---|---|
| CDS views, ABAP | SAP transport, development to quality to production | nothing, the object names are the same |
| Replication flow, view, data product | Datasphere transport (package `W2B`) | connection names |
| Lakehouse, notebooks, dataflow, pipeline | `microsoft-fabric/deploy.py` with fabric-cicd | ids, looked up in the target workspace by `parameter.yml` |
| Warehouse | `sqlpackage` with the compiled dacpac | nothing |
| Semantic model, report, board pack | `microsoft-fabric/deploy.py` | the data source |
| Flows | `pac solution import`, managed | addresses and connections in `settings.<environment>.json` |

SAP goes first, because a view may gain a field that Fabric does not read yet, and that is harmless. The other way round, the night run fails.

## Transports

- One workbench request per change, with the number of the work item in its text.
- Views and access controls travel together. A view without its DCL role would be open to everyone who can read it.
- Import to quality after the syntax check and ABAP Unit. Import to production with the approval of the SAP owner.
- After import, the control totals of the last closed period are recomputed and compared before the flow restarts.

## Going back

| Part | How | How long |
|---|---|---|
| Notebooks, pipeline, model, report | release the previous commit | minutes |
| Warehouse | a new migration, because a table is never dropped by a release (`BlockOnPossibleDataLoss`) | an hour |
| Data | Delta time travel to the last good run, then publish again | minutes |
| Flows | import the previous managed solution | minutes |
| SAP | a corrective transport, never a deleted one | the next import window |
