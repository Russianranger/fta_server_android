using System.Collections.ObjectModel;

namespace Dinklepack.RebuildClient;

public enum EvidenceConfidence
{
    Explicit,
    Authoritative,
    Structural,
    Conservative,
    Heuristic
}

public enum ResolutionStatus
{
    Resolved,
    Missing,
    Ambiguous,
    Invalid
}

public sealed record FileCandidate(
    int Id,
    string PhysicalPath,
    string RelativePath,
    string? CanonicalLogicalPath,
    long Length,
    DateTime LastWriteTimeUtc,
    FileAttributes Attributes)
{
    public string BaseName => Path.GetFileName(RelativePath);
}

public sealed record CatalogIssue(string PhysicalPath, string Kind, string Detail);

public sealed record ResolutionRequest(
    string RequestedPath,
    string DependencyKind,
    string Reason,
    string Locator,
    EvidenceConfidence Confidence,
    string? RequestingLogicalPath = null,
    string? PreferredWrapperPrefix = null,
    bool AllowUniqueBasenameFallback = true);

public sealed record ResolutionResult(
    ResolutionStatus Status,
    ResolutionRequest Request,
    string? LogicalPath,
    FileCandidate? Selected,
    string Method,
    IReadOnlyList<FileCandidate> Candidates,
    string? Detail = null);

public sealed record DuplicateDecision(
    string LogicalPath,
    string SelectedPhysicalPath,
    string Rule,
    bool ContentConflict,
    IReadOnlyList<string> CandidatePhysicalPaths,
    IReadOnlyDictionary<string, string>? Sha256ByPhysicalPath = null);

public sealed record SourceFingerprint(long Length, DateTime LastWriteTimeUtc, FileAttributes Attributes)
{
    public static SourceFingerprint From(FileInfo info) =>
        new(info.Length, info.LastWriteTimeUtc, info.Attributes);
}

public sealed class RunDiagnostics
{
    public Collection<CatalogIssue> CatalogIssues { get; } = [];
    public Collection<DuplicateDecision> DuplicateDecisions { get; } = [];
    public Collection<ResolutionResult> MissingDependencies { get; } = [];
    public Collection<ResolutionResult> AmbiguousDependencies { get; } = [];
    public Collection<string> Warnings { get; } = [];
}
