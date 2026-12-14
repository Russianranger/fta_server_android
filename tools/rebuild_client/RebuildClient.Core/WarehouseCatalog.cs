using System.Collections.ObjectModel;
using System.Diagnostics;

namespace Dinklepack.RebuildClient;

public sealed class WarehouseCatalog
{
    private readonly Dictionary<string, List<FileCandidate>> _byRelative = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, List<FileCandidate>> _byBaseName = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<int, FileCandidate> _byId = [];
    private readonly List<FileCandidate> _files = [];

    private WarehouseCatalog(string rootPath)
    {
        RootPath = rootPath;
    }

    public string RootPath { get; }
    public IReadOnlyList<FileCandidate> Files => _files;
    public Collection<CatalogIssue> Issues { get; } = [];
    public long TotalBytes { get; private set; }

    public static WarehouseCatalog Build(
        string rootPath,
        Action<string>? progress = null,
        CancellationToken cancellationToken = default)
    {
        string fullRoot = Path.GetFullPath(rootPath);
        if (!Directory.Exists(fullRoot))
            throw new DirectoryNotFoundException($"Client asset warehouse not found: {fullRoot}");

        var catalog = new WarehouseCatalog(fullRoot);
        var pending = new Stack<string>();
        pending.Push(fullRoot);
        var timer = Stopwatch.StartNew();

        while (pending.Count != 0)
        {
            cancellationToken.ThrowIfCancellationRequested();
            string directory = pending.Pop();
            IEnumerable<FileSystemInfo> entries;
            try
            {
                entries = new DirectoryInfo(directory).EnumerateFileSystemInfos();
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                catalog.Issues.Add(new CatalogIssue(directory, "unreadable-directory", ex.Message));
                continue;
            }

            try
            {
                foreach (FileSystemInfo entry in entries)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    FileAttributes attributes;
                    try
                    {
                        attributes = entry.Attributes;
                    }
                    catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
                    {
                        catalog.Issues.Add(new CatalogIssue(entry.FullName, "unreadable-entry", ex.Message));
                        continue;
                    }

                    if ((attributes & FileAttributes.ReparsePoint) != 0)
                    {
                        catalog.Issues.Add(new CatalogIssue(entry.FullName, "skipped-reparse-point",
                            "Reparse points are never followed while indexing the read-only warehouse."));
                        continue;
                    }

                    if ((attributes & FileAttributes.Directory) != 0)
                    {
                        pending.Push(entry.FullName);
                        continue;
                    }

                    if (entry is not FileInfo file)
                        continue;

                    try
                    {
                        string relative = Path.GetRelativePath(fullRoot, file.FullName).Replace('/', '\\');
                        var candidate = new FileCandidate(
                            catalog._files.Count,
                            file.FullName,
                            relative,
                            LogicalPath.FindCanonicalClientSuffix(relative),
                            file.Length,
                            file.LastWriteTimeUtc,
                            attributes);
                        catalog._files.Add(candidate);
                        catalog._byId.Add(candidate.Id, candidate);
                        catalog.TotalBytes += candidate.Length;
                        Add(catalog._byRelative, relative, candidate);
                        Add(catalog._byBaseName, candidate.BaseName, candidate);
                    }
                    catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException)
                    {
                        catalog.Issues.Add(new CatalogIssue(entry.FullName, "unreadable-file", ex.Message));
                    }

                    if (progress is not null && timer.ElapsedMilliseconds >= 1000)
                    {
                        progress(
                            $"Indexing Work... {catalog._files.Count:N0} files, " +
                            $"{FormatBytes(catalog.TotalBytes)}");
                        timer.Restart();
                    }
                }
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                catalog.Issues.Add(new CatalogIssue(directory, "enumeration-failure", ex.Message));
            }
        }

        catalog._files.Sort((left, right) =>
        {
            int comparison = StringComparer.OrdinalIgnoreCase.Compare(left.RelativePath, right.RelativePath);
            return comparison != 0 ? comparison : StringComparer.Ordinal.Compare(left.RelativePath, right.RelativePath);
        });
        progress?.Invoke(
            $"Indexing Work complete: {catalog._files.Count:N0} files, " +
            $"{FormatBytes(catalog.TotalBytes)}.");
        return catalog;
    }

    public IReadOnlyList<FileCandidate> FindByBaseName(string baseName) =>
        _byBaseName.TryGetValue(baseName, out List<FileCandidate>? values) ? values : [];

    public IReadOnlyList<FileCandidate> FindByRelativePath(string relativePath) =>
        _byRelative.TryGetValue(relativePath, out List<FileCandidate>? values) ? values : [];

    public FileCandidate GetById(int id) =>
        _byId.TryGetValue(id, out FileCandidate? value)
            ? value
            : throw new KeyNotFoundException($"Warehouse file ID {id} is not present in this catalog.");

    public IReadOnlyList<FileCandidate> FindByComponentSuffix(string logicalPath)
    {
        string normalized = LogicalPath.NormalizeReference(logicalPath);
        return FindByBaseName(Path.GetFileName(normalized))
            .Where(candidate => LogicalPath.ComponentSuffixMatches(candidate.RelativePath, normalized))
            .OrderBy(candidate => candidate.PhysicalPath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(candidate => candidate.PhysicalPath, StringComparer.Ordinal)
            .ToArray();
    }

    public SourceFingerprint GetCurrentFingerprint(FileCandidate candidate)
    {
        var info = new FileInfo(candidate.PhysicalPath);
        return SourceFingerprint.From(info);
    }

    public static string FormatBytes(long bytes)
    {
        string[] units = ["B", "KiB", "MiB", "GiB", "TiB"];
        double value = bytes;
        int unit = 0;
        while (value >= 1024 && unit < units.Length - 1)
        {
            value /= 1024;
            ++unit;
        }

        return $"{value:0.##} {units[unit]}";
    }

    private static void Add(Dictionary<string, List<FileCandidate>> index, string key, FileCandidate candidate)
    {
        if (!index.TryGetValue(key, out List<FileCandidate>? values))
        {
            values = [];
            index.Add(key, values);
        }
        values.Add(candidate);
    }
}
