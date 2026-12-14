using Dinklepack.RebuildClient.Dbc;
using Dinklepack.RebuildClient.Graph;
using Dinklepack.RebuildClient.Output;

namespace Dinklepack.RebuildClient;

internal static class Program
{
    private const int ExitSuccess = 0;
    private const int ExitUsage = 2;
    private const int ExitValidation = 3;
    private const int ExitDeclined = 4;
    private const int ExitCancelled = 5;
    private const int ExitAnalysisFailure = 10;
    private const int ExitOutputFailure = 20;

    public static int Main(string[] args)
    {
        CliOptions? options = null;
        int exitCode;
        try
        {
            CliParseResult parsed = CliOptions.Parse(args);
            if (parsed.Error is not null)
            {
                Console.Error.WriteLine($"Error: {parsed.Error}");
                Console.Error.WriteLine("Run RebuildClient --help for usage.");
                PauseOnParseFailure(args);
                return ExitUsage;
            }

            options = parsed.Options!;
            if (options.Help)
            {
                PrintHelp();
                return ExitSuccess;
            }

            PrintConfiguration(options);
            ValidateConfiguration(options);
            exitCode = Run(options);
        }
        catch (CliValidationException exception)
        {
            Console.Error.WriteLine($"Configuration error: {exception.Message}");
            exitCode = ExitValidation;
        }
        catch (OperationCanceledException)
        {
            Console.Error.WriteLine("Rebuild cancelled. Source data was not modified.");
            exitCode = ExitCancelled;
        }
        catch (OutputDeclinedException)
        {
            Console.WriteLine("Rebuild cancelled. The existing output was not changed.");
            exitCode = ExitDeclined;
        }
        catch (OutputAuthorizationException exception)
        {
            Console.Error.WriteLine($"Output authorization error: {exception.Message}");
            exitCode = ExitValidation;
        }
        catch (RebuildOutputException exception)
        {
            Console.Error.WriteLine($"Output error: {exception.Message}");
            exitCode = ExitOutputFailure;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine($"Analysis failed: {exception.Message}");
            exitCode = ExitAnalysisFailure;
        }

        PauseIfRequested(options);
        return exitCode;
    }

    private static int Run(CliOptions options)
    {
        using var cancellation = new CancellationTokenSource();
        int cancellationSignals = 0;
        ConsoleCancelEventHandler cancelHandler = (_, eventArgs) =>
        {
            if (Interlocked.Increment(ref cancellationSignals) == 1)
            {
                eventArgs.Cancel = true;
                Console.Error.WriteLine("Cancellation requested; finishing the current safe operation...");
                cancellation.Cancel();
                return;
            }

            eventArgs.Cancel = false;
            Console.Error.WriteLine("Second cancellation received; terminating immediately.");
        };

        Console.CancelKeyPress += cancelHandler;
        try
        {
            CancellationToken token = cancellation.Token;
            token.ThrowIfCancellationRequested();

            Console.WriteLine();
            Console.WriteLine("Indexing client asset warehouse...");
            WarehouseCatalog catalog = WarehouseCatalog.Build(options.WarehousePath, WriteProgress, token);

            token.ThrowIfCancellationRequested();
            Console.WriteLine("Reading authoritative project map evidence...");
            ProjectMapEvidence mapEvidence = ProjectMapEvidence.Scan(
                options.MapsPath,
                options.VmapsPath,
                options.MmapsPath);
            Console.WriteLine(
                $"Authoritative project maps: {mapEvidence.StrongMapIds.Count:N0} tile-backed, " +
                $"{mapEvidence.RootOnlyMapIds.Count:N0} root-only.");

            token.ThrowIfCancellationRequested();
            Console.WriteLine("Analyzing authoritative DBC relationships...");
            DbcRootResult dbcRoots = new DbcAnalyzer(options.DbcPath).Analyze(mapEvidence);
            Console.WriteLine(
                $"DBC analysis: {dbcRoots.AssetRequests.Count:N0} asset requests, " +
                $"{dbcRoots.MapDecisions.Count:N0} map decisions, {dbcRoots.Diagnostics.Count:N0} diagnostics.");

            token.ThrowIfCancellationRequested();
            var diagnostics = new RunDiagnostics();
            foreach (CatalogIssue issue in catalog.Issues)
                diagnostics.CatalogIssues.Add(issue);
            var resolver = new AssetResolver(catalog, diagnostics);

            RebuildPlan plan = BuildGraph(
                options,
                catalog,
                resolver,
                dbcRoots,
                mapEvidence,
                diagnostics,
                token);

            token.ThrowIfCancellationRequested();
            Console.WriteLine(options.DryRun
                ? "Writing analysis reports (no rebuilt client assets will be written)..."
                : "Writing rebuilt client and reports transactionally...");
            Func<string, bool>? confirmOverwrite = !options.DryRun && !options.Yes
                ? ConfirmOverwrite
                : null;
            var outputOptions = new RebuildOutputOptions(
                options.OutputPath,
                options.DryRun,
                options.Yes,
                options.ReportsPath,
                confirmOverwrite);
            RebuildOutputResult output = RebuildOutputWriter.Write(plan, outputOptions, WriteProgress, token);

            Console.WriteLine();
            Console.WriteLine(options.DryRun ? "Analysis complete." : "Rebuild complete.");
            Console.WriteLine($"Retained assets: {output.AssetCount:N0}");
            Console.WriteLine($"Retained size:   {WarehouseCatalog.FormatBytes(output.AssetBytes)}");
            Console.WriteLine($"Reports:         {output.ReportsPath}");
            if (!options.DryRun)
                Console.WriteLine($"Output:          {output.OutputPath}");
            foreach (string warning in output.Warnings)
                Console.Error.WriteLine($"Warning: {warning}");
            if (output.RetainedQuarantinePath is not null)
            {
                Console.Error.WriteLine(
                    $"Warning: prior output quarantine retained at {output.RetainedQuarantinePath}");
            }

            return ExitSuccess;
        }
        finally
        {
            Console.CancelKeyPress -= cancelHandler;
        }
    }

    private static RebuildPlan BuildGraph(
        CliOptions options,
        WarehouseCatalog catalog,
        AssetResolver resolver,
        DbcRootResult dbcRoots,
        ProjectMapEvidence mapEvidence,
        RunDiagnostics diagnostics,
        CancellationToken cancellationToken)
    {
        // Kept in one method so the CLI remains a thin policy shell around the graph API.
        var request = new GraphBuildRequest(
            catalog,
            resolver,
            dbcRoots,
            mapEvidence,
            options.DbcPath,
            diagnostics);
        var builder = new ReachabilityGraphBuilder(request, WriteProgress);
        return builder.Build(cancellationToken);
    }

    private static void ValidateConfiguration(CliOptions options)
    {
        ValidateDirectory(options.WarehousePath, "client asset warehouse");
        ValidateDirectory(options.DataPath, "project data root");
        ValidateDirectory(options.DbcPath, "authoritative DBC directory");
        ValidateDirectory(options.MapsPath, "authoritative maps directory");
        ValidateDirectory(options.VmapsPath, "authoritative vmaps directory");
        ValidateDirectory(options.MmapsPath, "authoritative mmaps directory");

        string outputRoot = ValidateOutputPath(options.OutputPath, "output");
        string[] sourcePaths =
        [
            options.WarehousePath,
            options.DataPath,
            options.DbcPath,
            options.MapsPath,
            options.VmapsPath,
            options.MmapsPath
        ];
        foreach (string source in sourcePaths)
            EnsureSeparateTrees(outputRoot, source, "output", "source");

        if (options.ReportsPath is not null)
        {
            string reportsRoot = ValidateOutputPath(options.ReportsPath, "reports");
            foreach (string source in sourcePaths)
                EnsureSeparateTrees(reportsRoot, source, "reports", "source");
            EnsureSeparateTrees(reportsRoot, outputRoot, "reports", "output");

            if (!options.DryRun)
            {
                throw new CliValidationException(
                    "--reports is a dry-run reports-root override. Normal rebuild reports are always written " +
                    "inside the transactional output at _rebuild_reports.");
            }

            string? reportsParent = Path.GetDirectoryName(reportsRoot);
            string? outputParent = Path.GetDirectoryName(outputRoot);
            if (!PathEquals(reportsParent, outputParent))
                throw new CliValidationException("The dry-run reports root must be a sibling of the output directory.");
        }

        if (File.Exists(outputRoot))
            throw new CliValidationException($"Output path is an existing file: {outputRoot}");
        if (Directory.Exists(outputRoot) && IsReparsePoint(outputRoot))
            throw new CliValidationException($"Output path cannot be a reparse point: {outputRoot}");
    }

    private static void ValidateDirectory(string path, string description)
    {
        if (!Directory.Exists(path))
            throw new CliValidationException($"Missing {description}: {path}");
        if (IsReparsePoint(path))
            throw new CliValidationException($"The {description} cannot be a reparse point: {path}");
    }

    private static string ValidateOutputPath(string path, string description)
    {
        string fullPath = NormalizeDirectory(path);
        string? root = Path.GetPathRoot(fullPath);
        if (root is null || PathEquals(fullPath, root))
            throw new CliValidationException($"A filesystem root cannot be used as {description}: {fullPath}");

        string? parent = Path.GetDirectoryName(fullPath);
        if (parent is null || !Directory.Exists(parent))
            throw new CliValidationException($"The {description} parent directory does not exist: {parent}");
        if (IsReparsePoint(parent))
            throw new CliValidationException($"The {description} parent cannot be a reparse point: {parent}");
        return fullPath;
    }

    private static void EnsureSeparateTrees(string left, string right, string leftName, string rightName)
    {
        string normalizedLeft = NormalizeDirectory(left);
        string normalizedRight = NormalizeDirectory(right);
        if (PathEquals(normalizedLeft, normalizedRight) ||
            IsDescendant(normalizedLeft, normalizedRight) ||
            IsDescendant(normalizedRight, normalizedLeft))
        {
            throw new CliValidationException(
                $"The {leftName} and {rightName} trees cannot be equal, parents, or children of one another: " +
                $"'{normalizedLeft}' and '{normalizedRight}'.");
        }
    }

    private static bool IsDescendant(string candidate, string parent)
    {
        string normalizedParent = NormalizeDirectory(parent);
        string parentWithSeparator = normalizedParent.EndsWith(Path.DirectorySeparatorChar) ||
                                     normalizedParent.EndsWith(Path.AltDirectorySeparatorChar)
            ? normalizedParent
            : normalizedParent + Path.DirectorySeparatorChar;
        return NormalizeDirectory(candidate).StartsWith(parentWithSeparator, PathComparison);
    }

    private static bool ConfirmOverwrite(string outputPath)
    {
        Console.WriteLine();
        Console.WriteLine($"The output directory is populated: {outputPath}");
        Console.WriteLine("A successful rebuild will transactionally replace its contents.");
        if (Console.IsInputRedirected)
        {
            throw new CliValidationException(
                "Cannot request overwrite confirmation with redirected input. Re-run with --yes to authorize it.");
        }

        Console.Write("Continue? [y/N]: ");
        string? answer = Console.ReadLine()?.Trim();
        return answer is not null &&
               (answer.Equals("y", StringComparison.OrdinalIgnoreCase) ||
                answer.Equals("yes", StringComparison.OrdinalIgnoreCase));
    }

    private static void PrintConfiguration(CliOptions options)
    {
        Console.WriteLine("RebuildClient - WoW 3.3.5a positive asset rebuild");
        Console.WriteLine();
        PrintPath("CLIENT ASSET WAREHOUSE", options.WarehousePath);
        PrintPath("PROJECT DATA ROOT", options.DataPath);
        PrintPath("AUTHORITATIVE DBC", options.DbcPath);
        PrintPath("AUTHORITATIVE MAPS", options.MapsPath);
        PrintPath("AUTHORITATIVE VMAPS", options.VmapsPath);
        PrintPath("AUTHORITATIVE MMAPS", options.MmapsPath);
        PrintPath("OUTPUT", options.OutputPath);
        PrintPath("REPORTS", options.ReportsPath ??
            (options.DryRun ? "<auto: sibling RebuildClientReports run>" : "<output>\\_rebuild_reports"));
        Console.WriteLine($"  {"MODE",-24} {(options.DryRun ? "ANALYZE ONLY (dry run)" : "REBUILD")}");
        Console.WriteLine();
        Console.WriteLine(
            "Warehouse and project-data sources are read-only. Only the output/report targets may be written.");
    }

    private static void PrintPath(string label, string value) =>
        Console.WriteLine($"  {label,-24} {value}");

    private static void WriteProgress(string message)
    {
        if (!string.IsNullOrWhiteSpace(message))
            Console.WriteLine(message);
    }

    private static void PauseIfRequested(CliOptions? options)
    {
        if (options is null || options.NoPause || Console.IsInputRedirected)
            return;

        Console.WriteLine();
        Console.Write("Press Enter to close...");
        Console.ReadLine();
    }

    private static void PauseOnParseFailure(IEnumerable<string> args)
    {
        if (args.Any(argument => argument.Equals("--no-pause", StringComparison.OrdinalIgnoreCase)) ||
            Console.IsInputRedirected)
        {
            return;
        }

        Console.WriteLine();
        Console.Write("Press Enter to close...");
        Console.ReadLine();
    }

    private static void PrintHelp()
    {
        Console.WriteLine(
            """
            RebuildClient - reconstruct a provenance-tracked WoW 3.3.5a loose client asset tree

            Usage:
              RebuildClient [options]

            Options:
              --warehouse <path>  Client asset warehouse (default: G:\WoW Stuff\Work)
              --data <path>       Project data root (default: F:\Desktop\Dinklepack\Data)
              --dbc <path>        Authoritative DBC directory (default: <data>\dbc)
              --maps <path>       Authoritative maps directory (default: <data>\maps)
              --vmaps <path>      Authoritative vmaps directory (default: <data>\vmaps)
              --mmaps <path>      Authoritative mmaps directory (default: <data>\mmaps)
              --output <path>     Rebuilt client output (default: G:\WoW Stuff\Rebuilt)
              --reports <path>    Dry-run report root; must be a sibling of --output
              --dry-run           Analyze fully and write reports, but do not replace the client output
              --yes               Authorize replacing an already populated output without prompting
              --no-pause          Do not wait for Enter after completion or failure
              --help              Show this help and exit

            Both '--option value' and '--option=value' forms are accepted. Source trees are never modified.
            """);
    }

    private static bool IsReparsePoint(string path) =>
        (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;

    private static string NormalizeDirectory(string path)
    {
        string fullPath = Path.GetFullPath(path);
        string? root = Path.GetPathRoot(fullPath);
        return root is not null && string.Equals(fullPath, root, PathComparison)
            ? fullPath
            : Path.TrimEndingDirectorySeparator(fullPath);
    }

    private static bool PathEquals(string? left, string? right) =>
        left is not null && right is not null &&
        string.Equals(NormalizeDirectory(left), NormalizeDirectory(right), PathComparison);

    private static StringComparison PathComparison => OperatingSystem.IsWindows()
        ? StringComparison.OrdinalIgnoreCase
        : StringComparison.Ordinal;
}

internal sealed record CliOptions(
    string WarehousePath,
    string DataPath,
    string DbcPath,
    string MapsPath,
    string VmapsPath,
    string MmapsPath,
    string OutputPath,
    string? ReportsPath,
    bool DryRun,
    bool Yes,
    bool NoPause,
    bool Help)
{
    private const string DefaultWarehouse = @"G:\WoW Stuff\Work";
    private const string DefaultData = @"F:\Desktop\Dinklepack\Data";
    private const string DefaultOutput = @"G:\WoW Stuff\Rebuilt";

    private static readonly HashSet<string> ValueOptions = new(StringComparer.OrdinalIgnoreCase)
    {
        "--warehouse", "--data", "--dbc", "--maps", "--vmaps", "--mmaps", "--output", "--reports"
    };

    private static readonly HashSet<string> FlagOptions = new(StringComparer.OrdinalIgnoreCase)
    {
        "--dry-run", "--yes", "--no-pause", "--help", "-h", "/?"
    };

    public static CliParseResult Parse(string[] args)
    {
        var values = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        var flags = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        for (int index = 0; index < args.Length; ++index)
        {
            string argument = args[index];
            string name = argument;
            string? inlineValue = null;
            int equals = argument.IndexOf('=');
            if (equals >= 0)
            {
                name = argument[..equals];
                inlineValue = argument[(equals + 1)..];
            }

            if (ValueOptions.Contains(name))
            {
                if (values.ContainsKey(name))
                    return CliParseResult.Failure($"Option '{name}' was specified more than once.");
                string? value = inlineValue;
                if (value is null)
                {
                    if (++index >= args.Length)
                        return CliParseResult.Failure($"Option '{name}' requires a path.");
                    value = args[index];
                }
                if (string.IsNullOrWhiteSpace(value) || value.StartsWith("--", StringComparison.Ordinal))
                    return CliParseResult.Failure($"Option '{name}' requires a non-empty path.");
                values.Add(name, value);
                continue;
            }

            if (FlagOptions.Contains(name))
            {
                if (inlineValue is not null)
                    return CliParseResult.Failure($"Flag '{name}' does not take a value.");
                flags.Add(name);
                continue;
            }

            return CliParseResult.Failure($"Unknown option '{argument}'.");
        }

        try
        {
            string data = FullPath(values.GetValueOrDefault("--data") ?? DefaultData);
            string warehouse = FullPath(values.GetValueOrDefault("--warehouse") ?? DefaultWarehouse);
            string dbc = FullPath(values.GetValueOrDefault("--dbc") ?? Path.Combine(data, "dbc"));
            string maps = FullPath(values.GetValueOrDefault("--maps") ?? Path.Combine(data, "maps"));
            string vmaps = FullPath(values.GetValueOrDefault("--vmaps") ?? Path.Combine(data, "vmaps"));
            string mmaps = FullPath(values.GetValueOrDefault("--mmaps") ?? Path.Combine(data, "mmaps"));
            string output = FullPath(values.GetValueOrDefault("--output") ?? DefaultOutput);
            string? reports = values.TryGetValue("--reports", out string? reportsValue)
                ? FullPath(reportsValue)
                : null;
            bool help = flags.Contains("--help") || flags.Contains("-h") || flags.Contains("/?");

            return CliParseResult.Success(new CliOptions(
                warehouse,
                data,
                dbc,
                maps,
                vmaps,
                mmaps,
                output,
                reports,
                flags.Contains("--dry-run"),
                flags.Contains("--yes"),
                flags.Contains("--no-pause"),
                help));
        }
        catch (Exception exception) when (exception is ArgumentException or NotSupportedException or
                                          PathTooLongException)
        {
            return CliParseResult.Failure($"Invalid path: {exception.Message}");
        }
    }

    private static string FullPath(string path) =>
        Path.TrimEndingDirectorySeparator(Path.GetFullPath(Environment.ExpandEnvironmentVariables(path)));
}

internal sealed record CliParseResult(CliOptions? Options, string? Error)
{
    public static CliParseResult Success(CliOptions options) => new(options, null);
    public static CliParseResult Failure(string error) => new(null, error);
}

internal sealed class CliValidationException : Exception
{
    public CliValidationException(string message)
        : base(message)
    {
    }
}
