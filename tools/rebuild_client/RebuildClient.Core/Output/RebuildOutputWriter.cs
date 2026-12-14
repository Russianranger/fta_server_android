using System.Diagnostics;
using System.Security.Cryptography;
using Dinklepack.RebuildClient.Graph;

namespace Dinklepack.RebuildClient.Output;

public static class RebuildOutputWriter
{
    private const int CopyBufferSize = 1024 * 1024;
    private const string ReportsDirectoryName = "_rebuild_reports";

    public static RebuildOutputResult Write(
        RebuildPlan plan,
        RebuildOutputOptions options,
        Action<string>? progress = null,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(plan);
        ArgumentNullException.ThrowIfNull(options);

        string outputPath = Path.TrimEndingDirectorySeparator(Path.GetFullPath(options.OutputPath));
        IReadOnlyList<PlannedCopy> copies = FreezeAndValidatePlan(plan, outputPath, cancellationToken);
        long totalBytes = copies.Sum(copy => copy.Fingerprint.Length);

        if (options.DryRun)
        {
            cancellationToken.ThrowIfCancellationRequested();
            progress?.Invoke("Validating the frozen dry-run plan...");
            VerifyAllSourceFingerprints(copies, cancellationToken);

            string reportsPath = TransactionalDirectory.CreateUniqueReportRunDirectory(
                outputPath, options.DryRunReportsRoot);
            progress?.Invoke($"Writing dry-run reports to {reportsPath}...");
            ReportWriter.Write(plan, reportsPath, outputPath, dryRun: true, new Dictionary<int, string>());
            progress?.Invoke(
                $"Dry-run reports complete: {copies.Count:N0} retained assets, " +
                $"{WarehouseCatalog.FormatBytes(totalBytes)}.");
            return new RebuildOutputResult(
                true,
                outputPath,
                reportsPath,
                copies.Count,
                totalBytes,
                []);
        }

        var hashesByNodeId = new Dictionary<int, string>();
        DirectoryCommitResult commit = TransactionalDirectory.PopulateAndCommit(
            outputPath,
            options.OverwriteAuthorized,
            options.ConfirmOverwrite,
            stagingPath =>
            {
                CopyPlanToStaging(copies, stagingPath, hashesByNodeId, progress, cancellationToken);

                string reportsPath = Path.Combine(stagingPath, ReportsDirectoryName);
                Directory.CreateDirectory(reportsPath);
                progress?.Invoke("Writing rebuild reports...");
                ReportWriter.Write(plan, reportsPath, outputPath, dryRun: false, hashesByNodeId);

                // A source copied early in a long run may have changed after its
                // individual before/after check. The final guard keeps the plan
                // frozen until the staged directory is ready to publish.
                VerifyAllSourceFingerprints(copies, cancellationToken);
            },
            cancellationToken);

        var warnings = new List<string>();
        if (commit.Warning is not null)
            warnings.Add(commit.Warning);

        string committedReports = Path.Combine(commit.TargetPath, ReportsDirectoryName);
        progress?.Invoke(
            $"Rebuild complete: {copies.Count:N0} assets, {WarehouseCatalog.FormatBytes(totalBytes)}.");
        return new RebuildOutputResult(
            false,
            commit.TargetPath,
            committedReports,
            copies.Count,
            totalBytes,
            warnings,
            commit.RetainedQuarantinePath);
    }

    private static IReadOnlyList<PlannedCopy> FreezeAndValidatePlan(
        RebuildPlan plan,
        string outputPath,
        CancellationToken cancellationToken)
    {
        var copies = new List<PlannedCopy>(plan.Nodes.Count);
        var logicalPaths = new Dictionary<string, PlannedCopy>(StringComparer.OrdinalIgnoreCase);
        var nodeIds = new HashSet<int>();

        if (IsSameOrDescendant(outputPath, plan.WarehouseRootPath) ||
            IsSameOrDescendant(plan.WarehouseRootPath, outputPath))
        {
            throw new RebuildOutputException(
                $"The output and warehouse trees cannot be equal, parents, or children: " +
                $"'{outputPath}' and '{plan.WarehouseRootPath}'.");
        }

        foreach (FileCandidate warehouseFile in plan.WarehouseFiles)
        {
            if (IsSameOrDescendant(warehouseFile.PhysicalPath, outputPath))
            {
                throw new RebuildOutputException(
                    $"The output tree contains warehouse source material and cannot be replaced safely: " +
                    $"{warehouseFile.PhysicalPath}");
            }
        }

        foreach (RebuildNode node in plan.Nodes
                     .OrderBy(item => item.LogicalPath, StringComparer.OrdinalIgnoreCase)
                     .ThenBy(item => item.LogicalPath, StringComparer.Ordinal))
        {
            cancellationToken.ThrowIfCancellationRequested();
            string logicalPath;
            try
            {
                logicalPath = LogicalPath.NormalizeReference(node.LogicalPath, translateMdx: false);
            }
            catch (ArgumentException ex)
            {
                throw new OutputCollisionException(
                    $"Graph node {node.Id} has an unsafe output path '{node.LogicalPath}': {ex.Message}");
            }

            if (logicalPath.Equals(ReportsDirectoryName, StringComparison.OrdinalIgnoreCase) ||
                logicalPath.StartsWith(ReportsDirectoryName + "\\", StringComparison.OrdinalIgnoreCase))
            {
                throw new OutputCollisionException(
                    $"Graph node {node.Id} collides with the reserved report directory: {logicalPath}");
            }

            if (!nodeIds.Add(node.Id))
                throw new OutputCollisionException($"The frozen graph contains duplicate node ID {node.Id}.");

            string sourcePath = Path.GetFullPath(node.SourcePhysicalPath);
            if (IsSameOrDescendant(sourcePath, outputPath))
            {
                throw new RebuildOutputException(
                    "A selected source is inside the replaceable output tree and cannot be copied safely: " +
                    sourcePath);
            }

            var copy = new PlannedCopy(node, logicalPath, sourcePath, node.SourceFingerprint);
            if (logicalPaths.TryGetValue(logicalPath, out PlannedCopy? existing))
            {
                throw new OutputCollisionException(
                    $"Case-insensitive output collision for '{logicalPath}' between graph nodes " +
                    $"{existing.Node.Id} and {node.Id}.");
            }

            logicalPaths.Add(logicalPath, copy);
            copies.Add(copy);
        }

        foreach (PlannedCopy copy in copies)
        {
            int separator = copy.LogicalPath.IndexOf('\\');
            while (separator >= 0)
            {
                string prefix = copy.LogicalPath[..separator];
                if (logicalPaths.TryGetValue(prefix, out PlannedCopy? fileAtDirectoryPath))
                {
                    throw new OutputCollisionException(
                        $"Output path '{fileAtDirectoryPath.LogicalPath}' is a file but is also required as a " +
                        $"directory by '{copy.LogicalPath}'.");
                }

                separator = copy.LogicalPath.IndexOf('\\', separator + 1);
            }
        }

        VerifyAllSourceFingerprints(copies, cancellationToken);
        return copies;
    }

    private static void CopyPlanToStaging(
        IReadOnlyList<PlannedCopy> copies,
        string stagingPath,
        Dictionary<int, string> hashesByNodeId,
        Action<string>? progress,
        CancellationToken cancellationToken)
    {
        string fullStagingPath = Path.TrimEndingDirectorySeparator(Path.GetFullPath(stagingPath));
        long totalBytes = copies.Sum(copy => copy.Fingerprint.Length);
        long copiedBytes = 0;
        int copiedFiles = 0;
        var timer = Stopwatch.StartNew();
        byte[] buffer = GC.AllocateUninitializedArray<byte>(CopyBufferSize);

        foreach (PlannedCopy copy in copies)
        {
            cancellationToken.ThrowIfCancellationRequested();
            string destinationPath = Path.GetFullPath(Path.Combine(
                fullStagingPath,
                copy.LogicalPath.Replace('\\', Path.DirectorySeparatorChar)));
            if (!IsSameOrDescendant(destinationPath, fullStagingPath) ||
                string.Equals(destinationPath, fullStagingPath, PathComparison))
            {
                throw new OutputCollisionException(
                    $"Logical output path escaped the staging directory: {copy.LogicalPath}");
            }

            string? destinationDirectory = Path.GetDirectoryName(destinationPath);
            if (destinationDirectory is null)
            {
                throw new OutputCollisionException(
                    $"Logical output path has no destination directory: {copy.LogicalPath}");
            }
            Directory.CreateDirectory(destinationDirectory);

            string sha256 = CopyOne(copy, destinationPath, buffer, cancellationToken);
            hashesByNodeId.Add(copy.Node.Id, sha256);
            ++copiedFiles;
            copiedBytes += copy.Fingerprint.Length;

            if (progress is not null && timer.ElapsedMilliseconds >= 1000)
            {
                progress(
                    $"Writing Rebuilt... {copiedFiles:N0}/{copies.Count:N0} assets, " +
                    $"{WarehouseCatalog.FormatBytes(copiedBytes)}/{WarehouseCatalog.FormatBytes(totalBytes)}");
                timer.Restart();
            }
        }
    }

    private static string CopyOne(
        PlannedCopy copy,
        string destinationPath,
        byte[] buffer,
        CancellationToken cancellationToken)
    {
        VerifySourceFingerprint(copy);

        byte[] sourceHash;
        long bytesCopied = 0;
        try
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            using (var source = new FileStream(
                       copy.SourcePath,
                       FileMode.Open,
                       FileAccess.Read,
                       FileShare.Read,
                       CopyBufferSize,
                       FileOptions.SequentialScan))
            using (var destination = new FileStream(
                       destinationPath,
                       FileMode.CreateNew,
                       FileAccess.Write,
                       FileShare.None,
                       CopyBufferSize,
                       FileOptions.SequentialScan))
            {
                while (true)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    int read = source.Read(buffer, 0, buffer.Length);
                    if (read == 0)
                        break;
                    destination.Write(buffer, 0, read);
                    hash.AppendData(buffer, 0, read);
                    bytesCopied += read;
                }

                destination.Flush(flushToDisk: true);
            }
            sourceHash = hash.GetHashAndReset();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            throw new RebuildOutputException(
                $"Could not copy '{copy.SourcePath}' to logical path '{copy.LogicalPath}'.", ex);
        }

        if (bytesCopied != copy.Fingerprint.Length)
        {
            throw new SourceChangedException(
                $"Source length changed while copying '{copy.SourcePath}': expected {copy.Fingerprint.Length}, " +
                $"read {bytesCopied}.");
        }

        VerifySourceFingerprint(copy);

        byte[] destinationHash;
        try
        {
            using var destination = new FileStream(
                destinationPath,
                FileMode.Open,
                FileAccess.Read,
                FileShare.Read,
                CopyBufferSize,
                FileOptions.SequentialScan);
            destinationHash = SHA256.HashData(destination);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            throw new RebuildOutputException(
                $"Could not verify the staged copy for logical path '{copy.LogicalPath}'.", ex);
        }

        if (!CryptographicOperations.FixedTimeEquals(sourceHash, destinationHash))
        {
            throw new RebuildOutputException(
                $"Byte-for-byte verification failed for staged logical path '{copy.LogicalPath}'.");
        }

        return Convert.ToHexString(sourceHash).ToLowerInvariant();
    }

    private static void VerifyAllSourceFingerprints(
        IEnumerable<PlannedCopy> copies,
        CancellationToken cancellationToken)
    {
        foreach (PlannedCopy copy in copies)
        {
            cancellationToken.ThrowIfCancellationRequested();
            VerifySourceFingerprint(copy);
        }
    }

    private static void VerifySourceFingerprint(PlannedCopy copy)
    {
        SourceFingerprint current;
        try
        {
            var info = new FileInfo(copy.SourcePath);
            info.Refresh();
            if (!info.Exists)
                throw new FileNotFoundException("Selected source file no longer exists.", copy.SourcePath);
            if ((info.Attributes & FileAttributes.Directory) != 0)
                throw new IOException("Selected source path became a directory.");
            if ((info.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new IOException("Selected source path is a reparse point.");
            current = SourceFingerprint.From(info);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            throw new SourceChangedException(
                $"Could not validate frozen source '{copy.SourcePath}': {ex.Message}");
        }

        if (current != copy.Fingerprint)
        {
            throw new SourceChangedException(
                $"Frozen source changed before output commit: '{copy.SourcePath}'. " +
                $"Expected {Describe(copy.Fingerprint)}; current {Describe(current)}.");
        }
    }

    private static string Describe(SourceFingerprint fingerprint) =>
        $"length={fingerprint.Length}, lastWriteUtc={fingerprint.LastWriteTimeUtc:O}, " +
        $"attributes={fingerprint.Attributes}";

    private static bool IsSameOrDescendant(string candidatePath, string directoryPath)
    {
        string candidate = Path.TrimEndingDirectorySeparator(Path.GetFullPath(candidatePath));
        string directory = Path.TrimEndingDirectorySeparator(Path.GetFullPath(directoryPath));
        if (string.Equals(candidate, directory, PathComparison))
            return true;
        string prefix = directory + Path.DirectorySeparatorChar;
        return candidate.StartsWith(prefix, PathComparison);
    }

    private static StringComparison PathComparison => OperatingSystem.IsWindows()
        ? StringComparison.OrdinalIgnoreCase
        : StringComparison.Ordinal;

    private sealed record PlannedCopy(
        RebuildNode Node,
        string LogicalPath,
        string SourcePath,
        SourceFingerprint Fingerprint);
}
