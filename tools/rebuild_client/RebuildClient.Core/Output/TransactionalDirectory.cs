using System.Globalization;

namespace Dinklepack.RebuildClient.Output;

internal sealed record DirectoryCommitResult(string TargetPath, string? RetainedQuarantinePath, string? Warning);

internal static class TransactionalDirectory
{
    public static DirectoryCommitResult PopulateAndCommit(
        string targetPath,
        bool overwriteAuthorized,
        Func<string, bool>? confirmOverwrite,
        Action<string> populate,
        CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(populate);

        ValidatedTarget target = ValidateTarget(targetPath);
        TargetSnapshot initialSnapshot = CaptureTarget(target.FullPath);
        TargetState initialState = initialSnapshot.State;
        if (initialState == TargetState.File)
            throw new RebuildOutputException($"Output path is an existing file, not a directory: {target.FullPath}");
        if (initialState == TargetState.PopulatedDirectory && !overwriteAuthorized)
        {
            if (confirmOverwrite is null)
            {
                throw new OutputAuthorizationException(
                    $"Output directory is populated and overwrite was not authorized: {target.FullPath}");
            }
            if (!confirmOverwrite(target.FullPath))
            {
                throw new OutputDeclinedException(
                    $"Replacement of the populated output was declined: {target.FullPath}");
            }

            overwriteAuthorized = true;
        }

        string stagingPath = AllocateOwnedSibling(target, "staging");
        Directory.CreateDirectory(stagingPath);
        bool stagingOwned = true;

        try
        {
            if (!Directory.Exists(stagingPath) || IsReparsePoint(stagingPath) ||
                Directory.EnumerateFileSystemEntries(stagingPath).Any())
            {
                throw new RebuildOutputException(
                    $"Could not establish an empty, non-reparse staging directory: {stagingPath}");
            }
            cancellationToken.ThrowIfCancellationRequested();
            populate(stagingPath);
            cancellationToken.ThrowIfCancellationRequested();

            ValidatedTarget commitTarget = ValidateTarget(target.FullPath);
            if (!string.Equals(commitTarget.FullPath, target.FullPath, PathComparison) ||
                !string.Equals(commitTarget.ParentPath, target.ParentPath, PathComparison))
            {
                throw new RebuildOutputException("The validated output target changed during the run.");
            }

            TargetSnapshot commitSnapshot = CaptureTarget(target.FullPath);
            TargetState commitState = commitSnapshot.State;
            if (commitState == TargetState.File)
                throw new RebuildOutputException($"Output path became a file during the run: {target.FullPath}");
            if (!overwriteAuthorized && commitState == TargetState.PopulatedDirectory)
            {
                throw new OutputAuthorizationException(
                    "Output directory became populated during the run and overwrite was not authorized: " +
                    target.FullPath);
            }
            if (!SnapshotsEqual(initialSnapshot, commitSnapshot))
            {
                throw new RebuildOutputException(
                    $"Output directory changed while the rebuild plan was being staged; refusing to quarantine it: " +
                    $"{target.FullPath}");
            }

            string? quarantinePath = null;
            if (commitState is TargetState.EmptyDirectory or TargetState.PopulatedDirectory)
            {
                quarantinePath = AllocateOwnedSibling(target, "previous");
                Directory.Move(target.FullPath, quarantinePath);
                TargetSnapshot quarantineSnapshot = CaptureTarget(quarantinePath);
                if (!SnapshotsEqual(initialSnapshot, quarantineSnapshot))
                {
                    if (!Directory.Exists(target.FullPath) && !File.Exists(target.FullPath))
                    {
                        try
                        {
                            Directory.Move(quarantinePath, target.FullPath);
                        }
                        catch (Exception restoreException) when (
                            restoreException is IOException or UnauthorizedAccessException)
                        {
                            throw new RebuildOutputException(
                                $"The output changed during quarantine and restoration failed. " +
                                $"The prior output remains at '{quarantinePath}'.",
                                restoreException);
                        }
                        throw new RebuildOutputException(
                            "The output changed during quarantine; the prior output was restored " +
                            "and publish was aborted.");
                    }
                    throw new RebuildOutputException(
                        $"The output changed during quarantine and its target became occupied. " +
                        $"The prior output remains at '{quarantinePath}'.");
                }
            }

            try
            {
                Directory.Move(stagingPath, target.FullPath);
                stagingOwned = false;
            }
            catch (Exception commitException)
            {
                Exception? rollbackException = null;
                if (quarantinePath is not null && Directory.Exists(quarantinePath))
                {
                    if (Directory.Exists(target.FullPath) || File.Exists(target.FullPath))
                    {
                        rollbackException = new IOException(
                            $"Rollback target was occupied unexpectedly: {target.FullPath}");
                    }
                    else
                    {
                        try
                        {
                            Directory.Move(quarantinePath, target.FullPath);
                        }
                        catch (Exception ex)
                        {
                            rollbackException = ex;
                        }
                    }
                }

                if (rollbackException is not null)
                {
                    throw new RebuildOutputException(
                        $"Could not publish staged output and rollback also failed. " +
                        $"The prior output remains quarantined at '{quarantinePath}'.",
                        new AggregateException(commitException, rollbackException));
                }

                throw new RebuildOutputException("Could not publish the staged output; the prior output was restored.",
                    commitException);
            }

            string? retainedQuarantine = null;
            string? warning = null;
            if (quarantinePath is not null)
            {
                try
                {
                    DeleteOwnedSibling(target, quarantinePath, "previous");
                }
                catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or RebuildOutputException)
                {
                    retainedQuarantine = quarantinePath;
                    warning =
                        "The rebuilt output was published, but the prior output quarantine could not be removed: " +
                        $"{quarantinePath}. {ex.Message}";
                }
            }

            return new DirectoryCommitResult(target.FullPath, retainedQuarantine, warning);
        }
        catch (Exception operationException)
        {
            if (stagingOwned && Directory.Exists(stagingPath))
            {
                try
                {
                    DeleteOwnedSibling(target, stagingPath, "staging");
                }
                catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
                {
                    throw new RebuildOutputException(
                        $"The output operation failed and its staging directory could not be removed: {stagingPath}",
                        new AggregateException(operationException, ex));
                }
            }

            throw;
        }
    }

    public static string CreateUniqueReportRunDirectory(string outputPath, string? reportsRoot)
    {
        ValidatedTarget output = ValidateTarget(outputPath);
        string root = reportsRoot is null
            ? Path.Combine(output.ParentPath, "RebuildClientReports")
            : Path.GetFullPath(reportsRoot);

        string? reportsParent = Path.GetDirectoryName(root);
        if (!string.Equals(reportsParent, output.ParentPath, PathComparison))
        {
            throw new RebuildOutputException(
                $"Dry-run reports root must be a sibling of the output directory. Output: '{output.FullPath}', " +
                $"reports root: '{root}'.");
        }
        if (string.Equals(root, output.FullPath, PathComparison))
            throw new RebuildOutputException("Dry-run reports root cannot be the output directory.");
        if (File.Exists(root))
            throw new RebuildOutputException($"Dry-run reports root is an existing file: {root}");
        if (Directory.Exists(root) && IsReparsePoint(root))
            throw new RebuildOutputException($"Dry-run reports root cannot be a reparse point: {root}");

        Directory.CreateDirectory(root);
        if (IsReparsePoint(root))
            throw new RebuildOutputException($"Dry-run reports root became a reparse point: {root}");
        string timestamp = DateTimeOffset.UtcNow.ToString("yyyyMMdd-HHmmss'Z'", CultureInfo.InvariantCulture);
        for (int suffix = 0; suffix < 10_000; ++suffix)
        {
            string nonce = Guid.NewGuid().ToString("N");
            string leaf = suffix == 0 ? $"{timestamp}-{nonce}" : $"{timestamp}-{suffix:00}-{nonce}";
            string path = Path.Combine(root, leaf);
            if (Directory.Exists(path) || File.Exists(path))
                continue;
            try
            {
                Directory.CreateDirectory(path);
                if (Directory.Exists(path) && !IsReparsePoint(path) &&
                    !Directory.EnumerateFileSystemEntries(path).Any())
                    return path;
            }
            catch (IOException) when (Directory.Exists(path))
            {
                // A concurrent dry run took this name. Try the next stable suffix.
            }
        }

        throw new RebuildOutputException($"Could not allocate a unique dry-run report directory beneath: {root}");
    }

    private static ValidatedTarget ValidateTarget(string targetPath)
    {
        if (string.IsNullOrWhiteSpace(targetPath))
            throw new ArgumentException("Output path is empty.", nameof(targetPath));

        string fullPath = Path.TrimEndingDirectorySeparator(Path.GetFullPath(targetPath));
        string? root = Path.GetPathRoot(fullPath);
        if (root is null || string.Equals(Path.TrimEndingDirectorySeparator(root), fullPath, PathComparison))
            throw new RebuildOutputException($"A filesystem root cannot be used as output: {fullPath}");

        string? parent = Path.GetDirectoryName(fullPath);
        string leaf = Path.GetFileName(fullPath);
        if (parent is null || string.IsNullOrEmpty(leaf))
            throw new RebuildOutputException($"Output path has no validated parent and leaf name: {fullPath}");
        if (leaf.EndsWith(' ') || leaf.EndsWith('.') || leaf.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)
            throw new RebuildOutputException($"Output path has an unsafe directory name: {fullPath}");
        if (!Directory.Exists(parent))
            throw new DirectoryNotFoundException($"Output parent directory does not exist: {parent}");
        EnsureDirectoryChainHasNoReparsePoints(parent);
        if (Directory.Exists(fullPath) && IsReparsePoint(fullPath))
            throw new RebuildOutputException($"Output directory cannot be a reparse point: {fullPath}");

        return new ValidatedTarget(fullPath, parent, leaf);
    }

    private static TargetState InspectTarget(string path)
    {
        if (File.Exists(path))
            return TargetState.File;
        if (!Directory.Exists(path))
            return TargetState.Missing;
        return Directory.EnumerateFileSystemEntries(path).Any()
            ? TargetState.PopulatedDirectory
            : TargetState.EmptyDirectory;
    }

    private static TargetSnapshot CaptureTarget(string path)
    {
        TargetState state = InspectTarget(path);
        if (state is TargetState.Missing or TargetState.File)
            return new TargetSnapshot(state, []);

        var entries = new List<TargetEntrySnapshot>();
        var pending = new Stack<string>();
        pending.Push(path);
        while (pending.Count != 0)
        {
            string directory = pending.Pop();
            foreach (FileSystemInfo entry in new DirectoryInfo(directory).EnumerateFileSystemInfos())
            {
                FileAttributes attributes = entry.Attributes;
                if ((attributes & FileAttributes.ReparsePoint) != 0)
                {
                    throw new RebuildOutputException(
                        $"Existing output contains a reparse point and cannot be safely quarantined: {entry.FullName}");
                }

                bool isDirectory = (attributes & FileAttributes.Directory) != 0;
                long length = isDirectory ? 0 : ((FileInfo)entry).Length;
                entries.Add(new TargetEntrySnapshot(
                    Path.GetRelativePath(path, entry.FullName).Replace('/', '\\'),
                    isDirectory,
                    length,
                    entry.LastWriteTimeUtc.Ticks,
                    attributes));
                if (isDirectory)
                    pending.Push(entry.FullName);
            }
        }

        entries.Sort((left, right) => StringComparer.Ordinal.Compare(left.RelativePath, right.RelativePath));
        return new TargetSnapshot(state, entries);
    }

    private static bool SnapshotsEqual(TargetSnapshot left, TargetSnapshot right) =>
        left.State == right.State && left.Entries.SequenceEqual(right.Entries);

    private static string AllocateOwnedSibling(ValidatedTarget target, string role)
    {
        string prefix = $".{target.LeafName}.{role}-";
        for (int attempt = 0; attempt < 100; ++attempt)
        {
            string candidate = Path.Combine(target.ParentPath, prefix + Guid.NewGuid().ToString("N"));
            EnsureOwnedSibling(target, candidate, role);
            if (!Directory.Exists(candidate) && !File.Exists(candidate))
                return candidate;
        }

        throw new RebuildOutputException($"Could not allocate a unique {role} directory beside: {target.FullPath}");
    }

    private static void DeleteOwnedSibling(ValidatedTarget target, string path, string role)
    {
        EnsureOwnedSibling(target, path, role);
        if (IsReparsePoint(path))
            throw new RebuildOutputException($"Refusing to recursively remove a reparse point: {path}");
        Directory.Delete(path, recursive: true);
    }

    private static void EnsureOwnedSibling(ValidatedTarget target, string path, string role)
    {
        string fullPath = Path.GetFullPath(path);
        string? parent = Path.GetDirectoryName(fullPath);
        string leaf = Path.GetFileName(fullPath);
        string expectedPrefix = $".{target.LeafName}.{role}-";
        if (!string.Equals(parent, target.ParentPath, PathComparison) ||
            !leaf.StartsWith(expectedPrefix, StringComparison.Ordinal) ||
            leaf.Length <= expectedPrefix.Length)
        {
            throw new RebuildOutputException($"Generated {role} directory escaped its validated sibling scope: {path}");
        }
    }

    private static bool IsReparsePoint(string path) =>
        (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;

    private static void EnsureDirectoryChainHasNoReparsePoints(string directory)
    {
        var current = new DirectoryInfo(directory);
        while (true)
        {
            if ((current.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new RebuildOutputException($"Output ancestry cannot contain a reparse point: {current.FullName}");
            if (current.Parent is null)
                break;
            current = current.Parent;
        }
    }

    private static StringComparison PathComparison => OperatingSystem.IsWindows()
        ? StringComparison.OrdinalIgnoreCase
        : StringComparison.Ordinal;

    private sealed record ValidatedTarget(string FullPath, string ParentPath, string LeafName);

    private sealed record TargetSnapshot(TargetState State, IReadOnlyList<TargetEntrySnapshot> Entries);

    private sealed record TargetEntrySnapshot(
        string RelativePath,
        bool IsDirectory,
        long Length,
        long LastWriteTimeUtcTicks,
        FileAttributes Attributes);

    private enum TargetState
    {
        Missing,
        File,
        EmptyDirectory,
        PopulatedDirectory
    }
}
