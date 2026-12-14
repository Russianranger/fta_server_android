namespace Dinklepack.RebuildClient.Output;

public sealed record RebuildOutputOptions(
    string OutputPath,
    bool DryRun,
    bool OverwriteAuthorized,
    string? DryRunReportsRoot = null,
    Func<string, bool>? ConfirmOverwrite = null);

public sealed record RebuildOutputResult(
    bool DryRun,
    string OutputPath,
    string ReportsPath,
    int AssetCount,
    long AssetBytes,
    IReadOnlyList<string> Warnings,
    string? RetainedQuarantinePath = null);

public class RebuildOutputException : IOException
{
    public RebuildOutputException(string message)
        : base(message)
    {
    }

    public RebuildOutputException(string message, Exception innerException)
        : base(message, innerException)
    {
    }
}

public sealed class OutputAuthorizationException : RebuildOutputException
{
    public OutputAuthorizationException(string message)
        : base(message)
    {
    }
}

public sealed class OutputDeclinedException : RebuildOutputException
{
    public OutputDeclinedException(string message)
        : base(message)
    {
    }
}

public sealed class SourceChangedException : RebuildOutputException
{
    public SourceChangedException(string message)
        : base(message)
    {
    }
}

public sealed class OutputCollisionException : RebuildOutputException
{
    public OutputCollisionException(string message)
        : base(message)
    {
    }
}
