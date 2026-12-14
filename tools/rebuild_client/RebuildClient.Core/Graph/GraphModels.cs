using Dinklepack.RebuildClient.Dbc;

namespace Dinklepack.RebuildClient.Graph;

public sealed record GraphBuildRequest(
    WarehouseCatalog Warehouse,
    AssetResolver Resolver,
    DbcRootResult DbcRoots,
    ProjectMapEvidence MapEvidence,
    string AuthoritativeDbcPath,
    RunDiagnostics Diagnostics);

public sealed record RebuildRoot(
    int Id,
    string Kind,
    string Locator,
    string LogicalPath,
    string Detail,
    EvidenceConfidence Confidence);

public sealed record RebuildNode(
    int Id,
    string LogicalPath,
    string SourcePhysicalPath,
    SourceFingerprint SourceFingerprint,
    bool IsAuthoritative,
    int? WarehouseFileId,
    IReadOnlyList<int> RootIds,
    IReadOnlyList<int> IncomingEdgeIds,
    IReadOnlyList<int> OutgoingEdgeIds);

public sealed record RebuildEdge(
    int Id,
    int? ParentNodeId,
    int? ChildNodeId,
    string RequestedPath,
    string DependencyKind,
    string Reason,
    string Locator,
    EvidenceConfidence Confidence,
    bool StructuralCompanion,
    IReadOnlyList<int> RootIds,
    ResolutionStatus ResolutionStatus,
    string ResolutionMethod,
    string? Detail);

public sealed record UnresolvedDependency(
    int EdgeId,
    int? ParentNodeId,
    string RequestedPath,
    string DependencyKind,
    string Reason,
    string Locator,
    EvidenceConfidence Confidence,
    ResolutionStatus Status,
    string Method,
    string? Detail,
    IReadOnlyList<int> RootIds,
    IReadOnlyList<string> CandidatePhysicalPaths);

public sealed record DependencyChain(
    int NodeId,
    int RootId,
    IReadOnlyList<int> EdgeIds,
    IReadOnlyList<string> LogicalPaths);

public sealed record GraphFormatDiagnostic(
    int NodeId,
    string LogicalPath,
    string SourcePhysicalPath,
    string Kind,
    string Detail,
    long? Offset);

public sealed record RebuildPlan(
    IReadOnlyList<RebuildNode> Nodes,
    IReadOnlyList<RebuildEdge> Edges,
    IReadOnlyList<RebuildRoot> Roots,
    IReadOnlyList<DependencyChain> Chains,
    IReadOnlyList<UnresolvedDependency> Missing,
    IReadOnlyList<UnresolvedDependency> Ambiguous,
    IReadOnlyList<MapDecision> MapDecisions,
    IReadOnlyList<GraphFormatDiagnostic> FormatDiagnostics,
    IReadOnlyList<DbcDiagnostic> DbcDiagnostics,
    IReadOnlyList<CatalogIssue> CatalogIssues,
    IReadOnlyList<DuplicateDecision> DuplicateDecisions,
    IReadOnlyList<string> Warnings,
    string WarehouseRootPath,
    IReadOnlyList<FileCandidate> WarehouseFiles,
    IReadOnlyList<int> SelectedPhysicalFileIds);
