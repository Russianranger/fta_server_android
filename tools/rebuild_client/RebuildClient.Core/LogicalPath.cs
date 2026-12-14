namespace Dinklepack.RebuildClient;

public static class LogicalPath
{
    private static readonly HashSet<string> ClientRoots = new(StringComparer.OrdinalIgnoreCase)
    {
        "AchievementFrame", "Buttons", "Cameras", "Character", "Creature", "DBFilesClient", "Dungeons",
        "Environments", "Fonts", "Generic", "Interface", "Item", "MerchantFrame", "Particles",
        "Sound", "Spells", "Textures", "TileSet", "World", "XTextures"
    };

    private static readonly HashSet<string> ReservedNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "CON", "PRN", "AUX", "NUL", "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7",
        "COM8", "COM9", "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
    };

    public static string NormalizeReference(string path, bool translateMdx = true)
    {
        if (string.IsNullOrWhiteSpace(path))
            throw new ArgumentException("The logical asset path is empty.", nameof(path));

        string value = path.Trim().Replace('/', '\\');
        while (value.Contains("\\\\", StringComparison.Ordinal))
            value = value.Replace("\\\\", "\\", StringComparison.Ordinal);

        if (value.IndexOf('\0') >= 0 || Path.IsPathRooted(value) || value.Contains(':', StringComparison.Ordinal))
            throw new ArgumentException($"Unsafe rooted logical asset path: {path}", nameof(path));

        string[] parts = value.Split('\\', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length == 0)
            throw new ArgumentException("The logical asset path has no components.", nameof(path));

        foreach (string part in parts)
        {
            if (part is "." or ".." || part.EndsWith(' ') || part.EndsWith('.') ||
                part.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 ||
                ReservedNames.Contains(Path.GetFileNameWithoutExtension(part)))
            {
                throw new ArgumentException($"Unsafe logical asset component '{part}' in '{path}'.", nameof(path));
            }
        }

        value = string.Join('\\', parts);
        if (translateMdx && (value.EndsWith(".mdx", StringComparison.OrdinalIgnoreCase) ||
                             value.EndsWith(".mdl", StringComparison.OrdinalIgnoreCase)))
            value = value[..^4] + ".m2";
        return value;
    }

    public static string EnsureExtension(string value, string extension)
    {
        string normalized = NormalizeReference(value);
        return Path.HasExtension(normalized) ? normalized : normalized + extension;
    }

    public static string Key(string path) => NormalizeReference(path).ToUpperInvariant();

    public static bool ComponentSuffixMatches(string relativePath, string requestedPath)
    {
        string relative = NormalizeReference(relativePath, translateMdx: false);
        string requested = NormalizeReference(requestedPath, translateMdx: false);
        return relative.Equals(requested, StringComparison.OrdinalIgnoreCase) ||
               (relative.Length > requested.Length &&
                relative.EndsWith(requested, StringComparison.OrdinalIgnoreCase) &&
                relative[relative.Length - requested.Length - 1] == '\\');
    }

    public static string? FindCanonicalClientSuffix(string relativePath)
    {
        string normalized;
        try
        {
            normalized = NormalizeReference(relativePath, translateMdx: false);
        }
        catch (ArgumentException)
        {
            return null;
        }

        string[] parts = normalized.Split('\\');
        for (int i = 0; i < parts.Length; ++i)
        {
            if (ClientRoots.Contains(parts[i]))
                return string.Join('\\', parts.AsSpan(i).ToArray());
        }

        return null;
    }

    public static string? GetWrapperPrefix(string physicalRelativePath, string logicalPath)
    {
        string relative = NormalizeReference(physicalRelativePath, translateMdx: false);
        string logical = NormalizeReference(logicalPath, translateMdx: false);
        if (relative.Equals(logical, StringComparison.OrdinalIgnoreCase))
            return string.Empty;
        if (!ComponentSuffixMatches(relative, logical))
            return null;
        return relative[..(relative.Length - logical.Length)].TrimEnd('\\');
    }
}
