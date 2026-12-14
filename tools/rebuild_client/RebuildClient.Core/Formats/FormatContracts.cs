namespace Dinklepack.RebuildClient.Formats;

/// <summary>A client-asset edge recovered from the contents or structure of a binary file.</summary>
public sealed record DependencyReference(
    string RequestedPath,
    string Kind,
    string Locator,
    EvidenceConfidence Confidence,
    bool StructuralCompanion = false);

/// <summary>A recoverable format problem. Parsers report bad input instead of reading past it.</summary>
public sealed record FormatDiagnostic(string Kind, string Detail, long? Offset = null);

/// <summary>The dependencies and diagnostics recovered from one client file.</summary>
public sealed class FormatParseResult
{
    public List<DependencyReference> Dependencies { get; } = [];
    public List<FormatDiagnostic> Diagnostics { get; } = [];

    public bool Success => Diagnostics.All(diagnostic =>
        !diagnostic.Kind.StartsWith("invalid-", StringComparison.Ordinal));
}

/// <summary>A coordinate in the 64 by 64 tile grid described by a WDT MAIN chunk.</summary>
public readonly record struct WorldTile(int X, int Y);
