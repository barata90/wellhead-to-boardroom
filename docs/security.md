# Who may see what, and where that is enforced

The same three rules hold at every layer. A tool that connects lower down meets the same answer.

1. A person sees the sites they are responsible for.
2. Base salary is for HR business partners only.
3. Supply chain works without people data.

## The rules, layer by layer

| Layer | Rows | Columns and objects | File |
|---|---|---|---|
| S/4HANA | CDS access controls (DCL) on PFCG objects | extraction views leave out what nobody asked for | `sap-s4hana/src/extraction/*.dcls.asdcls` |
| Datasphere | data access control `DAC_PLANT`, filled from `M_BEST_WRK` | the data product has no people data | `sap-business-data-cloud/data-access-control.yml` |
| Lakehouse | engineers and the pipeline identity only | same | workspace roles |
| Warehouse | security policy `security.site_policy` on ten tables | `DENY SELECT` on `base_salary_usd` and on `fact_workforce` | `microsoft-fabric/workspace/W2B_Warehouse.Warehouse/security/` |
| Semantic model | row-level security through the table `Access` | object-level security on `Workforce` and `Base salary USD` | `kpi/model.yml`, generated into TMDL |
| Snowflake share | row access policy by reader account | secure views, never a table | `snowflake/partner_share.sql` |
| MCP server | all sites | refuses pay by name, and the data file does not hold pay by job family | `site/src/lib/tools.ts` |

## Authorization objects behind the CDS views

| View | Object | Checked on |
|---|---|---|
| `ZI_W2B_JournalItem` | `F_BKPF_BUK` | company code |
| `ZI_W2B_CostCenter` | `K_CSKS` | controlling area |
| `ZI_W2B_PurchaseOrderItem` | `M_BEST_WRK`, `M_BEST_BSA` | plant, order type |
| `ZI_W2B_POScheduleLine`, `ZI_W2B_POHistory` | `M_BEST_WRK` | plant |
| `ZI_W2B_Requirement` | `M_MRES_WWA` | plant |
| `ZI_W2B_MaterialPlant` | `M_MATE_WRK` | plant |
| `ZI_W2B_MaintenanceOrder`, `ZI_W2B_Malfunction`, `ZI_W2B_Equipment` | `I_SWERK` | maintenance plant |
| `ZC_W2B_CriticalSpareRisk` | inherits from the views below it | plant |

The replication user needs `S_DHCDCACT` and `S_DHCDCCDS` for the flow and display rights on the objects above for every plant. It is a technical user of type system, cannot log on with a dialog, and has no change rights.

## Roles in the report

| Role | Sites | Pay | People data | Members come from |
|---|---|---|---|---|
| Executive | all | no | yes | a Microsoft Entra group |
| Site manager | from the table `Access` | no | own site | the table `Access`, one row per person and site |
| Supply chain | all | no | no | a Microsoft Entra group |
| HR business partner | all | by job family | yes | a Microsoft Entra group |

Workspace permissions are separate from these roles. Readers get the app. Only the platform team has a role in the workspace, because a workspace member with edit rights sees the model without row-level security.

## Secrets

- Nothing secret is in Git. `W2B_Variables` holds the address of the Key Vault, and notebooks read secrets at run time with `get_secret()`.
- Azure DevOps signs in with workload identity federation, so there is no password to rotate.
- The HTTP trigger of the flow `PipelineResult` checks a shared key and answers 401 without it.

## How it was tested

- `tests/test_warehouse.py` impersonates a member of each role on SQL Server and counts what comes back.
- `tests/test_sap_bdc.py` compares the rule in Datasphere with the DCL roles and with the model.
- `tests/test_site.py` fails when a column with pay reaches the public site.

Not tested: activation of the DCL roles in a real system, and sign-in through Microsoft Entra.
