// Builds the Power BI semantic model from kpi/contract.json with Microsoft's Tabular Object Model and saves it as TMDL.
//
//   dotnet run --project power-bi/tools/ModelBuilder -- build     writes the TMDL folder
//   dotnet run --project power-bi/tools/ModelBuilder -- check     reads it back and validates it
//
// Letting the library write the files means the TMDL is always well formed, and a review of a change to the
// catalog shows one measure, not a reshuffled file.

using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.AnalysisServices.Tabular;

var root = new DirectoryInfo(AppContext.BaseDirectory);
while (root != null && !File.Exists(Path.Combine(root.FullName, "kpi", "contract.json"))) root = root.Parent;
if (root == null) throw new InvalidOperationException("run this inside the repository");
var definition = Path.Combine(root.FullName, "power-bi", "Sambuk Upstream.SemanticModel", "definition");

switch (args.FirstOrDefault())
{
    case "build":
        var contract = JsonNode.Parse(File.ReadAllText(Path.Combine(root.FullName, "kpi", "contract.json")))!;
        if (Directory.Exists(definition)) Directory.Delete(definition, true);
        TmdlSerializer.SerializeDatabaseToFolder(new Builder(contract).Build(), definition);
        return Check(definition);
    case "check":
        return Check(definition);
    default:
        Console.Error.WriteLine("build or check");
        return 2;
}

static int Check(string folder)
{
    var db = TmdlSerializer.DeserializeDatabaseFromFolder(folder);
    var result = db.Model.Validate();
    foreach (var e in result.Errors) Console.Error.WriteLine(e.Message);
    var measures = db.Model.Tables.SelectMany(t => t.Measures).ToList();
    Console.WriteLine($"{db.Model.Tables.Count} tables, {db.Model.Relationships.Count} relationships, {measures.Count} measures, {db.Model.Roles.Count} roles, {result.Errors.Count} errors");
    return result.Errors.Count == 0 ? 0 : 1;
}

sealed class Builder(JsonNode contract)
{
    // Stable ids, so building twice gives the same files.
    static string Id(string name) => new Guid(MD5.HashData(Encoding.UTF8.GetBytes("w2b/" + name))).ToString();
    static string Text(JsonNode? n) => n!.GetValue<string>();

    readonly Model model = new()
    {
        Name = "Model",
        Culture = "en-US",
        SourceQueryCulture = "en-US",
        DefaultPowerBIDataSourceVersion = PowerBIDataSourceVersion.PowerBI_V3,
        DiscourageImplicitMeasures = true,
    };

    public Database Build()
    {
        model.Annotations.Add(new Annotation { Name = "__PBI_TimeIntelligenceEnabled", Value = "0" });
        Parameters();
        foreach (var t in contract["tables"]!.AsArray()) AddTable(t!);
        AddAccess();
        foreach (var r in contract["relationships"]!.AsArray()) AddRelationship(r!);
        AddMeasures();
        AddTimeView();
        foreach (var r in contract["roles"]!.AsArray()) AddRole(r!);
        return new Database("Sambuk Upstream") { CompatibilityLevel = 1604, Model = model };
    }

    void Parameters()
    {
        Shared("SqlEndpoint", "\"dev-endpoint.datawarehouse.fabric.microsoft.com\" meta [IsParameterQuery = true, IsParameterQueryRequired = true, Type = \"Text\"]", "SQL endpoint of W2B_Warehouse. Set per environment by the release pipeline.");
        Shared("Warehouse", "\"W2B_Warehouse\" meta [IsParameterQuery = true, IsParameterQueryRequired = true, Type = \"Text\"]", "Database name.");
        Shared("RangeStart", "#datetime(2025, 1, 1, 0, 0, 0) meta [IsParameterQuery = true, IsParameterQueryRequired = true, Type = \"DateTime\"]", "Incremental refresh fills this in.");
        Shared("RangeEnd", "#datetime(2027, 1, 1, 0, 0, 0) meta [IsParameterQuery = true, IsParameterQueryRequired = true, Type = \"DateTime\"]", "Incremental refresh fills this in.");
        void Shared(string name, string m, string about) =>
            model.Expressions.Add(new NamedExpression { Name = name, Kind = ExpressionKind.M, Expression = m, Description = about, LineageTag = Id("expression/" + name) });
    }

    /// Every table is one folded query: choose the table, keep the columns the model uses, give them their report names.
    static string Query(string schema, string table, IEnumerable<(string From, string To)> columns, string? incremental = null)
    {
        var list = columns.ToList();
        var lines = new List<string>
        {
            "Source = Sql.Database(SqlEndpoint, Warehouse)",
            $"Data = Source{{[Schema = \"{schema}\", Item = \"{table}\"]}}[Data]",
        };
        var last = "Data";
        if (incremental != null)
        {
            lines.Add($"InRange = Table.SelectRows(Data, each [{incremental}] >= Date.From(RangeStart) and [{incremental}] < Date.From(RangeEnd))");
            last = "InRange";
        }
        lines.Add($"Chosen = Table.SelectColumns({last}, {{{string.Join(", ", list.Select(c => $"\"{c.From}\""))}}})");
        lines.Add($"Named = Table.RenameColumns(Chosen, {{{string.Join(", ", list.Where(c => c.From != c.To).Select(c => $"{{\"{c.From}\", \"{c.To}\"}}"))}}})");
        return "let\n    " + string.Join(",\n    ", lines) + "\nin\n    Named";
    }

    void AddTable(JsonNode t)
    {
        var name = Text(t["name"]);
        var table = new Table { Name = name, Description = Text(t["about"]), LineageTag = Id("table/" + name) };
        var columns = t["columns"]!.AsArray().Select(c => c!).ToList();
        foreach (var c in columns)
        {
            var label = Text(c["name"]);
            var column = new DataColumn
            {
                Name = label,
                SourceColumn = label,
                DataType = Text(c["type"]) switch { "date" => DataType.DateTime, "int" => DataType.Int64, "decimal" => DataType.Double, "bool" => DataType.Boolean, _ => DataType.String },
                IsHidden = c["hidden"]!.GetValue<bool>(),
                IsKey = c["key"]!.GetValue<bool>(),
                SummarizeBy = AggregateFunction.None,
                LineageTag = Id($"column/{name}/{label}"),
            };
            if (Text(c["type"]) == "date") column.FormatString = "dd mmm yyyy";
            if (Text(c["type"]) == "int") column.FormatString = "0";
            if (c["format"] != null) column.FormatString = Text(c["format"]);
            if (label == "Country") column.DataCategory = "Country";
            if (c["confidential"]!.GetValue<bool>()) column.Description = "Confidential. Removed from every role except HR business partner by object-level security.";
            table.Columns.Add(column);
        }
        foreach (var c in columns.Where(c => c["sort"] != null)) table.Columns[Text(c["name"])].SortByColumn = table.Columns[Text(c["sort"])];
        foreach (var h in t["hierarchies"]!.AsObject())
        {
            var hierarchy = new Hierarchy { Name = h.Key, LineageTag = Id($"hierarchy/{name}/{h.Key}") };
            var level = 0;
            foreach (var l in h.Value!.AsArray()) hierarchy.Levels.Add(new Level { Name = Text(l), Column = table.Columns[Text(l)], Ordinal = level++, LineageTag = Id($"level/{name}/{h.Key}/{Text(l)}") });
            table.Hierarchies.Add(hierarchy);
        }
        if (t["dateColumn"] != null) table.DataCategory = "Time";

        var source = Text(t["source"]);
        var pairs = columns.Select(c => (Text(c["source"]), Text(c["name"])));
        if (source == "fact_journal")
        {
            // The ledger only grows. Old years stay as they are, the last two months are read again every morning.
            table.RefreshPolicy = new BasicRefreshPolicy
            {
                RollingWindowGranularity = RefreshGranularityType.Year, RollingWindowPeriods = 5,
                IncrementalGranularity = RefreshGranularityType.Month, IncrementalPeriods = 2,
                SourceExpression = Query("gold", source, pairs, "posting_date"),
            };
            table.Partitions.Add(new Partition { Name = name, Mode = ModeType.Import, Source = new MPartitionSource { Expression = Query("gold", source, pairs, "posting_date") } });
        }
        else table.Partitions.Add(new Partition { Name = name, Mode = ModeType.Import, Source = new MPartitionSource { Expression = Query("gold", source, pairs) } });
        model.Tables.Add(table);
    }

    void AddAccess()
    {
        var table = new Table { Name = "Access", IsHidden = true, Description = "Which sign-in name may see which site. The warehouse uses the same table for its own row-level security.", LineageTag = Id("table/Access") };
        foreach (var c in new[] { "User", "Site id" })
            table.Columns.Add(new DataColumn { Name = c, SourceColumn = c, DataType = DataType.String, IsHidden = true, SummarizeBy = AggregateFunction.None, LineageTag = Id("column/Access/" + c) });
        table.Partitions.Add(new Partition { Name = "Access", Mode = ModeType.Import, Source = new MPartitionSource { Expression = Query("security", "user_site", [("user_name", "User"), ("site_id", "Site id")]) } });
        model.Tables.Add(table);
    }

    void AddRelationship(JsonNode r)
    {
        string many = Text(r["many_table"]), manyColumn = Text(r["many_column"]), one = Text(r["one_table"]), oneColumn = Text(r["one_column"]);
        model.Relationships.Add(new SingleColumnRelationship
        {
            Name = Id($"relationship/{many}/{manyColumn}/{one}"),
            FromColumn = model.Tables[many].Columns[manyColumn],
            ToColumn = model.Tables[one].Columns[oneColumn],
            FromCardinality = RelationshipEndCardinality.Many,
            ToCardinality = RelationshipEndCardinality.One,
            CrossFilteringBehavior = CrossFilteringBehavior.OneDirection,
            IsActive = r["active"]!.GetValue<bool>(),
        });
    }

    void AddMeasures()
    {
        var table = new Table { Name = "Key measures", Description = "Every number people see. Defined once in kpi/catalog.yml.", LineageTag = Id("table/Key measures") };
        table.Columns.Add(new DataColumn { Name = "Placeholder", SourceColumn = "Placeholder", DataType = DataType.String, IsHidden = true, SummarizeBy = AggregateFunction.None, LineageTag = Id("column/Key measures/Placeholder") });
        table.Partitions.Add(new Partition { Name = "Key measures", Mode = ModeType.Import, Source = new MPartitionSource { Expression = "#table(type table [Placeholder = text], {})" } });
        foreach (var k in contract["kpis"]!.AsArray().Select(k => k!))
        {
            var name = Text(k["name"]);
            table.Measures.Add(new Measure
            {
                Name = name,
                Expression = Text(k["dax"]),
                Description = $"{Text(k["definition"])} {Text(k["rule"])} Owner: {Text(k["owner"])}. Source: {Text(k["source"])}.",
                DisplayFolder = Text(k["folder"]),
                FormatString = Text(k["formatString"]),
                LineageTag = Id("measure/" + name),
            });
        }
        model.Tables.Add(table);
    }

    /// A calculation group: one set of time comparisons that works on every measure, instead of five copies of each.
    void AddTimeView()
    {
        var table = new Table { Name = "Time view", Description = "Put this on columns to compare any measure with another period.", LineageTag = Id("table/Time view"), CalculationGroup = new CalculationGroup { Precedence = 10 } };
        var column = new DataColumn { Name = "View", SourceColumn = "Name", DataType = DataType.String, SummarizeBy = AggregateFunction.None, LineageTag = Id("column/Time view/View") };
        var ordinal = new DataColumn { Name = "Order", SourceColumn = "Ordinal", DataType = DataType.Int64, IsHidden = true, SummarizeBy = AggregateFunction.None, LineageTag = Id("column/Time view/Order") };
        table.Columns.Add(column);
        table.Columns.Add(ordinal);
        column.SortByColumn = ordinal;
        table.Partitions.Add(new Partition { Name = "Time view", Mode = ModeType.Import, Source = new CalculationGroupSource() });
        const string percent = "\"0.0%\"";
        (string Name, string Dax, string? Format)[] items =
        [
            ("Selected period", "SELECTEDMEASURE()", null),
            ("Previous month", "CALCULATE(SELECTEDMEASURE(), DATEADD('Date'[Date], -1, MONTH))", null),
            ("Same period last year", "CALCULATE(SELECTEDMEASURE(), SAMEPERIODLASTYEAR('Date'[Date]))", null),
            ("Year to date", "CALCULATE(CALCULATE(SELECTEDMEASURE(), DATESYTD('Date'[Date])), 'Date'[Closed month] = TRUE())", null),
            ("Change from previous month", "VAR Now = SELECTEDMEASURE()\nVAR Before = CALCULATE(SELECTEDMEASURE(), DATEADD('Date'[Date], -1, MONTH))\nRETURN IF(ISBLANK(Now) || ISBLANK(Before), BLANK(), DIVIDE(Now - Before, Before))", percent),
        ];
        for (var i = 0; i < items.Length; i++)
        {
            var item = new CalculationItem { Name = items[i].Name, Expression = items[i].Dax, Ordinal = i };
            if (items[i].Format != null) item.FormatStringDefinition = new FormatStringDefinition { Expression = items[i].Format };
            table.CalculationGroup.CalculationItems.Add(item);
        }
        model.Tables.Add(table);
    }

    void AddRole(JsonNode r)
    {
        var role = new ModelRole { Name = Text(r["name"]), ModelPermission = ModelPermission.Read, Description = Text(r["about"]) };
        var rows = Text(r["rows"]);
        if (rows != "TRUE()")
        {
            role.TablePermissions.Add(new TablePermission { Table = model.Tables["Site"], FilterExpression = rows });
            role.TablePermissions.Add(new TablePermission { Table = model.Tables["Access"], FilterExpression = "'Access'[User] = USERPRINCIPALNAME()" });
        }
        foreach (var hidden in r["hide"]!.AsArray().Select(h => Text(h)))
        {
            var bracket = hidden.IndexOf('[');
            var table = model.Tables[bracket < 0 ? hidden : hidden[..bracket]];
            var permission = new TablePermission { Table = table };
            if (bracket < 0) permission.MetadataPermission = MetadataPermission.None;
            else permission.ColumnPermissions.Add(new ColumnPermission { Column = table.Columns[hidden[(bracket + 1)..^1]], MetadataPermission = MetadataPermission.None });
            role.TablePermissions.Add(permission);
        }
        model.Roles.Add(role);
    }
}
