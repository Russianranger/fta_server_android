using System.Text.Json;
using Dinklepack.RebuildClient.Graph;

namespace Dinklepack.RebuildClient.Output;

internal static class ReportWriter
{
    public static void Write(RebuildPlan plan, string reportsPath, string outputPath, bool dryRun,
        IReadOnlyDictionary<int, string> hashesByNodeId)
    {
        Directory.CreateDirectory(reportsPath);
        WriteSummary(plan, reportsPath, outputPath, dryRun);
        WriteRoots(plan, reportsPath);
        WriteManifest(plan, reportsPath, hashesByNodeId);
        WriteDependencies(plan, reportsPath);
        WriteUnresolved(Path.Combine(reportsPath, "missing.csv"), plan.Missing);
        WriteUnresolved(Path.Combine(reportsPath, "ambiguous.csv"), plan.Ambiguous);
        WriteDuplicates(plan, reportsPath);
        WriteUnused(plan, reportsPath);
        WriteMaps(plan, reportsPath);
        WriteDiagnostics(plan, reportsPath);
    }

    private static void WriteSummary(RebuildPlan plan, string root, string output, bool dryRun)
    {
        long bytes = plan.Nodes.Sum(node => node.SourceFingerprint.Length);
        DateTimeOffset generatedAtUtc = DateTimeOffset.UtcNow;
        var summary = new
        {
            generatedAtUtc,
            mode = dryRun ? "dry-run" : "rebuild",
            output,
            retainedAssets = plan.Nodes.Count,
            retainedBytes = bytes,
            retainedSize = WarehouseCatalog.FormatBytes(bytes),
            roots = plan.Roots.Count,
            dependencyEdges = plan.Edges.Count,
            missingDependencies = plan.Missing.Count,
            ambiguousDependencies = plan.Ambiguous.Count,
            duplicateDecisions = plan.DuplicateDecisions.Count,
            warehouseFiles = plan.WarehouseFiles.Count,
            unusedWarehouseFiles = plan.WarehouseFiles.Count - plan.SelectedPhysicalFileIds.Count,
            formatDiagnostics = plan.FormatDiagnostics.Count,
            dbcDiagnostics = plan.DbcDiagnostics.Count,
            warnings = plan.Warnings
        };
        var options = new JsonSerializerOptions { WriteIndented = true };
        File.WriteAllText(Path.Combine(root, "summary.json"), JsonSerializer.Serialize(summary, options) + "\n");
        string[] lines =
        [
            "RebuildClient summary",
            $"Mode: {(dryRun ? "dry-run" : "rebuild")}",
            $"Retained assets: {plan.Nodes.Count:N0}",
            $"Retained bytes: {bytes:N0} ({WarehouseCatalog.FormatBytes(bytes)})",
            $"Roots: {plan.Roots.Count:N0}",
            $"Dependency edges: {plan.Edges.Count:N0}",
            $"Missing dependencies: {plan.Missing.Count:N0}",
            $"Ambiguous dependencies: {plan.Ambiguous.Count:N0}",
            $"Unused warehouse files: {plan.WarehouseFiles.Count - plan.SelectedPhysicalFileIds.Count:N0}",
            $"Reports generated (UTC): {generatedAtUtc:O}"
        ];
        File.WriteAllLines(Path.Combine(root, "summary.txt"), lines);
    }

    private static void WriteManifest(RebuildPlan plan, string root, IReadOnlyDictionary<int, string> hashes)
    {
        Dictionary<int, RebuildRoot> roots = plan.Roots.ToDictionary(value => value.Id);
        Dictionary<(int Node, int Root), DependencyChain> chains = plan.Chains.ToDictionary(
            value => (value.NodeId, value.RootId));
        using var csv = new CsvReportWriter(Path.Combine(root, "manifest.csv"),
            "node_id", "logical_path", "source_physical_path", "bytes", "last_write_utc", "sha256", "authoritative",
            "root_ids", "root_kinds", "dependency_chains", "dependency_chain_edge_ids");
        foreach (RebuildNode node in plan.Nodes.OrderBy(value => value.LogicalPath, StringComparer.OrdinalIgnoreCase)
                     .ThenBy(value => value.LogicalPath, StringComparer.Ordinal))
        {
            string kinds = string.Join(
                "|",
                node.RootIds.Where(roots.ContainsKey).Select(id => roots[id].Kind).Distinct());
            string chainText = string.Join(" || ", node.RootIds.Where(id => chains.ContainsKey((node.Id, id)))
                .Select(id => string.Join(" -> ", chains[(node.Id, id)].LogicalPaths)));
            string chainEdges = string.Join(" || ", node.RootIds.Where(id => chains.ContainsKey((node.Id, id)))
                .Select(id => $"root {id}:" + string.Join("|", chains[(node.Id, id)].EdgeIds)));
            csv.WriteRow(node.Id, node.LogicalPath, node.SourcePhysicalPath, node.SourceFingerprint.Length,
                node.SourceFingerprint.LastWriteTimeUtc, hashes.GetValueOrDefault(node.Id), node.IsAuthoritative,
                string.Join("|", node.RootIds), kinds, chainText, chainEdges);
        }
    }

    private static void WriteRoots(RebuildPlan plan, string root)
    {
        using var csv = new CsvReportWriter(Path.Combine(root, "roots.csv"), "root_id", "kind", "locator",
            "logical_path", "detail", "confidence");
        foreach (RebuildRoot value in plan.Roots.OrderBy(item => item.Id))
            csv.WriteRow(value.Id, value.Kind, value.Locator, value.LogicalPath, value.Detail, value.Confidence);
    }

    private static void WriteDependencies(RebuildPlan plan, string root)
    {
        using var csv = new CsvReportWriter(Path.Combine(root, "dependencies.csv"), "edge_id", "parent_node_id",
            "child_node_id", "requested_path", "kind", "reason", "locator", "confidence", "structural",
            "status", "method", "root_ids", "detail");
        foreach (RebuildEdge edge in plan.Edges.OrderBy(value => value.Id))
            csv.WriteRow(edge.Id, edge.ParentNodeId, edge.ChildNodeId, edge.RequestedPath, edge.DependencyKind,
                edge.Reason, edge.Locator, edge.Confidence, edge.StructuralCompanion, edge.ResolutionStatus,
                edge.ResolutionMethod, string.Join("|", edge.RootIds), edge.Detail);
    }

    private static void WriteUnresolved(string path, IReadOnlyList<UnresolvedDependency> values)
    {
        using var csv = new CsvReportWriter(path, "edge_id", "parent_node_id", "requested_path", "kind",
            "reason", "locator", "confidence", "status", "method", "detail", "root_ids", "candidates");
        foreach (UnresolvedDependency value in values
                     .OrderBy(item => item.RequestedPath, StringComparer.OrdinalIgnoreCase)
                     .ThenBy(item => item.EdgeId))
            csv.WriteRow(value.EdgeId, value.ParentNodeId, value.RequestedPath, value.DependencyKind, value.Reason,
                value.Locator, value.Confidence, value.Status, value.Method, value.Detail,
                string.Join("|", value.RootIds), string.Join("|", value.CandidatePhysicalPaths
                    .Order(StringComparer.OrdinalIgnoreCase).ThenBy(item => item, StringComparer.Ordinal)));
    }

    private static void WriteDuplicates(RebuildPlan plan, string root)
    {
        using var csv = new CsvReportWriter(Path.Combine(root, "duplicates.csv"), "logical_path",
            "selected_physical_path", "rule", "content_conflict", "candidates", "sha256_by_path");
        foreach (DuplicateDecision value in plan.DuplicateDecisions.OrderBy(item => item.LogicalPath,
                     StringComparer.OrdinalIgnoreCase).ThenBy(item => item.SelectedPhysicalPath,
                     StringComparer.OrdinalIgnoreCase).ThenBy(item => item.Rule, StringComparer.Ordinal))
        {
            string? hashesByPath = value.Sha256ByPhysicalPath is null
                ? null
                : string.Join(
                    "|",
                    value.Sha256ByPhysicalPath.OrderBy(pair => pair.Key, StringComparer.OrdinalIgnoreCase)
                        .ThenBy(pair => pair.Key, StringComparer.Ordinal)
                        .Select(pair => $"{pair.Key}={pair.Value}"));
            csv.WriteRow(
                value.LogicalPath,
                value.SelectedPhysicalPath,
                value.Rule,
                value.ContentConflict,
                string.Join("|", value.CandidatePhysicalPaths.Order(StringComparer.OrdinalIgnoreCase)
                    .ThenBy(item => item, StringComparer.Ordinal)),
                hashesByPath);
        }
    }

    private static void WriteUnused(RebuildPlan plan, string root)
    {
        var selected = plan.SelectedPhysicalFileIds.ToHashSet();
        using var csv = new CsvReportWriter(Path.Combine(root, "unused.csv"),
            "physical_path", "warehouse_relative_path", "canonical_logical_path", "bytes", "last_write_utc");
        foreach (FileCandidate file in plan.WarehouseFiles.Where(value => !selected.Contains(value.Id))
                     .OrderBy(value => value.RelativePath, StringComparer.OrdinalIgnoreCase)
                     .ThenBy(value => value.RelativePath, StringComparer.Ordinal))
            csv.WriteRow(
                file.PhysicalPath,
                file.RelativePath,
                file.CanonicalLogicalPath,
                file.Length,
                file.LastWriteTimeUtc);
    }

    private static void WriteMaps(RebuildPlan plan, string root)
    {
        using var csv = new CsvReportWriter(Path.Combine(root, "map_roots.csv"), "map_id", "internal_name",
            "decision", "wdt_logical_path", "evidence", "tiles");
        foreach (var map in plan.MapDecisions.OrderBy(value => value.MapId))
            csv.WriteRow(map.MapId, map.InternalName, map.Decision, map.WdtLogicalPath,
                string.Join("|", map.Evidence),
                string.Join("|", map.Tiles.Select(tile => $"{tile.X}_{tile.Y}:{tile.Evidence}")));
    }

    private static void WriteDiagnostics(RebuildPlan plan, string root)
    {
        using (var csv = new CsvReportWriter(Path.Combine(root, "format_diagnostics.csv"), "node_id",
                   "logical_path", "source_physical_path", "kind", "detail", "offset"))
            foreach (GraphFormatDiagnostic value in plan.FormatDiagnostics.OrderBy(item => item.NodeId))
                csv.WriteRow(
                    value.NodeId,
                    value.LogicalPath,
                    value.SourcePhysicalPath,
                    value.Kind,
                    value.Detail,
                    value.Offset);

        using (var csv = new CsvReportWriter(Path.Combine(root, "dbc_diagnostics.csv"), "table", "kind",
                   "detail", "row", "field"))
            foreach (var value in plan.DbcDiagnostics.OrderBy(item => item.Table, StringComparer.OrdinalIgnoreCase)
                         .ThenBy(item => item.Kind, StringComparer.Ordinal)
                         .ThenBy(item => item.Row)
                         .ThenBy(item => item.Field))
                csv.WriteRow(value.Table, value.Kind, value.Detail, value.Row, value.Field);

        using (var csv = new CsvReportWriter(
                   Path.Combine(root, "catalog_issues.csv"), "physical_path", "kind", "detail"))
            foreach (CatalogIssue value in plan.CatalogIssues.OrderBy(item => item.PhysicalPath,
                         StringComparer.OrdinalIgnoreCase).ThenBy(item => item.Kind, StringComparer.Ordinal))
                csv.WriteRow(value.PhysicalPath, value.Kind, value.Detail);
    }
}
