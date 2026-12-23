[StagingDefinition = [Kind = "FastCopy"]]
section Section1;

// One folder on the finance site. Change it here when finance moves it, nowhere else.
shared FinanceSite = "https://sambuk.sharepoint.com/sites/finance" meta [IsParameterQuery = true, IsParameterQueryRequired = true, Type = type text];

shared ReadSheet = (fileName as text, sheetName as text) as table =>
  let
    Files = SharePoint.Files(FinanceSite, [ApiVersion = 15]),
    Matches = Table.SelectRows(Files, each [Name] = fileName and Text.EndsWith([Folder Path], "/Reporting/Approved/")),
    Content = if Table.RowCount(Matches) = 1 then Matches{0}[Content] else error Error.Record("Reference file", fileName & " must exist exactly once in Reporting/Approved", Table.RowCount(Matches)),
    Sheet = Excel.Workbook(Content, null, true){[Item = sheetName, Kind = "Sheet"]}[Data],
    WithHeader = Table.PromoteHeaders(Sheet, [PromoteAllScalars = true])
  in
    WithHeader;

// Finance types the budget with one column per month. The report needs one row per month, site and account.
[DataDestinations = {[Definition = [Kind = "Reference", QueryName = "budget_DataDestination", IsNewTarget = true], Settings = [Kind = "Manual", AllowCreation = true, ColumnSettings = [Mappings = {[SourceColumnName = "MONTH", DestinationColumnName = "MONTH"], [SourceColumnName = "PLANT", DestinationColumnName = "PLANT"], [SourceColumnName = "RACCT", DestinationColumnName = "RACCT"], [SourceColumnName = "BUDGET_USD", DestinationColumnName = "BUDGET_USD"]}], DynamicSchema = false, UpdateMethod = [Kind = "Replace"], TypeSettings = [Kind = "Table"]]]}]
shared budget = let
  Source = ReadSheet("Budget.xlsx", "Budget"),
  Filled = Table.SelectRows(Source, each [Account] <> null and [Plant] <> null),
  Unpivoted = Table.UnpivotOtherColumns(Filled, {"Plant", "Account", "Account name"}, "Month", "Amount"),
  Typed = Table.TransformColumnTypes(Unpivoted, {{"Plant", type text}, {"Account", type text}, {"Month", type date}, {"Amount", Currency.Type}}, "en-US"),
  Keys = Table.TransformColumns(Typed, {{"Account", each Text.PadStart(Text.Trim(_), 10, "0"), type text}, {"Month", Date.StartOfMonth, type date}}),
  NoDuplicates = if Table.IsDistinct(Keys, {"Plant", "Account", "Month"}) then Keys else error Error.Record("Budget", "The same plant, account and month appears twice"),
  Result = Table.RenameColumns(Table.SelectColumns(NoDuplicates, {"Month", "Plant", "Account", "Amount"}), {{"Month", "MONTH"}, {"Plant", "PLANT"}, {"Account", "RACCT"}, {"Amount", "BUDGET_USD"}})
in
  Result;

shared budget_DataDestination = let
  Pattern = Lakehouse.Contents([HierarchicalNavigation = null, CreateNavigationProperties = false, EnableFolding = false]),
  Workspace = Pattern{[workspaceId = "00000000-0000-0000-0000-000000000000"]}[Data],
  Target = Workspace{[lakehouseId = "2071b560-791e-5614-81f9-bd65d32bba03"]}[Data],
  TableNavigation = Target{[Id = "other_budget", ItemKind = "Table"]}?[Data]?
in
  TableNavigation;

// Which account belongs to which line of the cost report. Owned by the financial controller.
[DataDestinations = {[Definition = [Kind = "Reference", QueryName = "reporting_line_DataDestination", IsNewTarget = true], Settings = [Kind = "Manual", AllowCreation = true, ColumnSettings = [Mappings = {[SourceColumnName = "RACCT", DestinationColumnName = "RACCT"], [SourceColumnName = "CATEGORY", DestinationColumnName = "CATEGORY"], [SourceColumnName = "STATEMENT", DestinationColumnName = "STATEMENT"], [SourceColumnName = "OWNER", DestinationColumnName = "OWNER"]}], DynamicSchema = false, UpdateMethod = [Kind = "Replace"], TypeSettings = [Kind = "Table"]]]}]
shared reporting_line = let
  Source = ReadSheet("Reporting lines.xlsx", "Mapping"),
  Typed = Table.TransformColumnTypes(Source, {{"Account", type text}, {"Category", type text}, {"Statement", type text}, {"Owner", type text}}),
  Keys = Table.TransformColumns(Typed, {{"Account", each Text.PadStart(Text.Trim(_), 10, "0"), type text}}),
  Known = {"Revenue", "Lifting cost", "G&A", "Balance sheet"},
  Unknown = Table.SelectRows(Keys, each not List.Contains(Known, [Statement])),
  Checked = if Table.IsEmpty(Unknown) then Keys else error Error.Record("Reporting line", "Unknown statement for account " & Unknown{0}[Account], Unknown{0}[Statement]),
  Result = Table.RenameColumns(Checked, {{"Account", "RACCT"}, {"Category", "CATEGORY"}, {"Statement", "STATEMENT"}, {"Owner", "OWNER"}})
in
  Result;

shared reporting_line_DataDestination = let
  Pattern = Lakehouse.Contents([HierarchicalNavigation = null, CreateNavigationProperties = false, EnableFolding = false]),
  Workspace = Pattern{[workspaceId = "00000000-0000-0000-0000-000000000000"]}[Data],
  Target = Workspace{[lakehouseId = "2071b560-791e-5614-81f9-bd65d32bba03"]}[Data],
  TableNavigation = Target{[Id = "other_gl_reporting_map", ItemKind = "Table"]}?[Data]?
in
  TableNavigation;
