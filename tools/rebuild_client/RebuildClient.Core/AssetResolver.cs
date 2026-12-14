using System.Security.Cryptography;

namespace Dinklepack.RebuildClient;

public sealed class AssetResolver
{
    private readonly WarehouseCatalog _catalog;
    private readonly RunDiagnostics _diagnostics;

    public AssetResolver(WarehouseCatalog catalog, RunDiagnostics diagnostics)
    {
        _catalog = catalog;
        _diagnostics = diagnostics;
    }

    public ResolutionResult Resolve(ResolutionRequest request)
    {
        string requested;
        try
        {
            requested = LogicalPath.NormalizeReference(request.RequestedPath);
        }
        catch (ArgumentException ex)
        {
            var invalid = new ResolutionResult(
                ResolutionStatus.Invalid, request, null, null, "invalid-path", [], ex.Message);
            _diagnostics.MissingDependencies.Add(invalid);
            return invalid;
        }

        string baseName = Path.GetFileName(requested);
        List<FileCandidate> allByName = _catalog.FindByBaseName(baseName).ToList();
        List<FileCandidate> suffixMatches = allByName
            .Where(candidate => LogicalPath.ComponentSuffixMatches(candidate.RelativePath, requested))
            .OrderBy(candidate => candidate.PhysicalPath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(candidate => candidate.PhysicalPath, StringComparer.Ordinal)
            .ToList();
        List<FileCandidate> exact = suffixMatches
            .Where(candidate => candidate.RelativePath.Equals(requested, StringComparison.OrdinalIgnoreCase))
            .ToList();

        string logicalPath = requested;
        string method;
        List<FileCandidate> pool;

        if (exact.Count != 0)
        {
            pool = exact;
            method = "exact-logical-path";
        }
        else if (requested.Contains('\\') && suffixMatches.Count != 0)
        {
            pool = suffixMatches;
            method = "component-suffix";
        }
        else if (!requested.Contains('\\') && request.AllowUniqueBasenameFallback && allByName.Count != 0)
        {
            string[] aliases = allByName
                .Select(candidate => candidate.CanonicalLogicalPath)
                .Where(alias => alias is not null)
                .Cast<string>()
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToArray();
            if (aliases.Length == 1)
            {
                logicalPath = aliases[0];
                pool = allByName
                    .Where(candidate => candidate.CanonicalLogicalPath?.Equals(
                        logicalPath, StringComparison.OrdinalIgnoreCase) == true)
                    .ToList();
                method = "unique-logical-basename";
            }
            else if (allByName.Count == 1)
            {
                pool = allByName;
                logicalPath = allByName[0].CanonicalLogicalPath ?? requested;
                method = "unique-physical-basename";
            }
            else
            {
                var ambiguous = new ResolutionResult(ResolutionStatus.Ambiguous, request, null, null,
                    "ambiguous-basename", allByName,
                    $"{allByName.Count:N0} physical candidates represent " +
                    $"{Math.Max(aliases.Length, 1):N0} logical paths.");
                _diagnostics.AmbiguousDependencies.Add(ambiguous);
                return ambiguous;
            }
        }
        else
        {
            var missing = new ResolutionResult(ResolutionStatus.Missing, request, requested, null, "not-found", [],
                "No exact logical, component-suffix, or permitted unique-basename candidate was found.");
            _diagnostics.MissingDependencies.Add(missing);
            return missing;
        }

        if (!string.IsNullOrEmpty(request.PreferredWrapperPrefix) && pool.Count > 1)
        {
            List<FileCandidate> preferred = pool.Where(candidate =>
                string.Equals(LogicalPath.GetWrapperPrefix(candidate.RelativePath, logicalPath),
                    request.PreferredWrapperPrefix, StringComparison.OrdinalIgnoreCase)).ToList();
            if (preferred.Count != 0)
            {
                pool = preferred;
                method += "+same-generation";
            }
        }

        FileCandidate selected = SelectDeterministically(logicalPath, pool, method);

        if (exact.Count != 0 && suffixMatches.Count > exact.Count)
        {
            _diagnostics.DuplicateDecisions.Add(new DuplicateDecision(
                logicalPath,
                selected.PhysicalPath,
                "Exact logical path outranked wrapper-suffix candidates.",
                false,
                suffixMatches.Select(candidate => candidate.PhysicalPath).ToArray()));
        }

        return new ResolutionResult(ResolutionStatus.Resolved, request, logicalPath, selected, method,
            suffixMatches.Count == 0 ? pool : suffixMatches);
    }

    private FileCandidate SelectDeterministically(string logicalPath, List<FileCandidate> candidates, string method)
    {
        if (candidates.Count == 1)
            return candidates[0];

        DateTime newest = candidates.Max(candidate => candidate.LastWriteTimeUtc);
        List<FileCandidate> newestCandidates = candidates
            .Where(candidate => candidate.LastWriteTimeUtc == newest)
            .OrderBy(candidate => candidate.PhysicalPath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(candidate => candidate.PhysicalPath, StringComparer.Ordinal)
            .ToList();
        FileCandidate selected = newestCandidates[0];
        bool conflict = false;
        Dictionary<string, string>? hashes = null;
        string rule = $"Newest LastWriteTimeUtc won ({newest:O}); stable path tie-breaker not needed.";

        if (newestCandidates.Count > 1)
        {
            if (newestCandidates.Select(candidate => candidate.Length).Distinct().Count() != 1)
            {
                conflict = true;
                rule = "Newest timestamps tied but lengths differ; stable ordinal physical path won " +
                       "and conflict was reported.";
            }
            else
            {
                hashes = newestCandidates.ToDictionary(
                    candidate => candidate.PhysicalPath,
                    candidate => ComputeSha256(candidate.PhysicalPath),
                    StringComparer.OrdinalIgnoreCase);
                conflict = hashes.Values.Distinct(StringComparer.OrdinalIgnoreCase).Count() != 1;
                rule = conflict
                    ? "Newest timestamps and lengths tied but SHA-256 differed; stable ordinal physical path won."
                    : "Newest timestamps tied and contents were identical; stable ordinal physical path won.";
            }
        }

        _diagnostics.DuplicateDecisions.Add(new DuplicateDecision(
            logicalPath,
            selected.PhysicalPath,
            $"{method}: {rule}",
            conflict,
            candidates.Select(candidate => candidate.PhysicalPath).ToArray(),
            hashes));
        return selected;
    }

    private static string ComputeSha256(string path)
    {
        using FileStream stream = new(path, FileMode.Open, FileAccess.Read, FileShare.Read,
            1024 * 1024, FileOptions.SequentialScan);
        return Convert.ToHexString(SHA256.HashData(stream));
    }
}
