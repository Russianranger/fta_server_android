using System.Buffers.Binary;

namespace Dinklepack.RebuildClient.Formats;

/// <summary>Location of a top-level IFF-style WoW chunk.</summary>
public readonly record struct FormatChunk(
    string Id,
    int HeaderOffset,
    int PayloadOffset,
    int Size,
    bool FourCcWasReversed);

public sealed class ChunkParseResult
{
    public List<FormatChunk> Chunks { get; } = [];
    public List<FormatDiagnostic> Diagnostics { get; } = [];
}

/// <summary>
/// Iterates WotLK chunks without assuming whether a producer wrote raw (MVER) or byte-reversed (REVM) FourCCs.
/// </summary>
public static class ChunkReader
{
    private static readonly HashSet<string> KnownChunkIds = new(StringComparer.Ordinal)
    {
        "MVER", "MPHD", "MAIN", "MWMO", "MODF",
        "MHDR", "MCIN", "MTEX", "MMDX", "MMID", "MWID", "MDDF", "MH2O", "MFBO", "MCNK",
        "MOHD", "MOTX", "MOMT", "MOGN", "MOGI", "MOSB", "MOPV", "MOPT", "MOPR", "MOVV", "MOVB",
        "MOLT", "MODS", "MODN", "MODD", "MFOG", "MCVP", "MOGP", "MOPY", "MOVI", "MOVT", "MONR",
        "MOTV", "MOBA", "MOLR", "MODR", "MOBN", "MOBR", "MOCV", "MLIQ"
    };

    public static ChunkParseResult Parse(byte[]? data)
    {
        if (data is null)
        {
            var result = new ChunkParseResult();
            result.Diagnostics.Add(new FormatDiagnostic("invalid-null-input", "The chunk input is null."));
            return result;
        }
        return Parse(data.AsSpan());
    }

    public static ChunkParseResult Parse(ReadOnlySpan<byte> data)
    {
        var result = new ChunkParseResult();
        bool? reversedFile = DetectOrientation(data);
        int offset = 0;

        while (offset < data.Length)
        {
            int remaining = data.Length - offset;
            if (remaining < 8)
            {
                if (!IsAllZero(data[offset..]))
                {
                    result.Diagnostics.Add(new FormatDiagnostic(
                        "invalid-trailing-bytes",
                        $"{remaining} non-padding byte(s) remain after the last complete chunk header.",
                        offset));
                }
                break;
            }

            ReadOnlySpan<byte> fourCcBytes = data.Slice(offset, 4);
            if (!IsPrintableFourCc(fourCcBytes))
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "invalid-fourcc",
                    "The chunk identifier contains non-printable bytes.",
                    offset));
                break;
            }

            string raw = FourCc(fourCcBytes);
            string reversed = Reverse(raw);
            bool reverseThis = ResolveOrientation(raw, reversed, reversedFile);
            string id = reverseThis ? reversed : raw;
            uint unsignedSize = BinaryPrimitives.ReadUInt32LittleEndian(data.Slice(offset + 4, 4));
            if (unsignedSize > int.MaxValue)
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "invalid-chunk-size",
                    $"Chunk {id} declares an unsupported {unsignedSize:N0}-byte payload.",
                    offset + 4L));
                break;
            }

            int size = (int)unsignedSize;
            long payloadEnd = (long)offset + 8L + size;
            if (payloadEnd > data.Length)
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "invalid-truncated-chunk",
                    $"Chunk {id} declares {size:N0} payload bytes, but only {data.Length - offset - 8:N0} remain.",
                    offset));
                break;
            }

            result.Chunks.Add(new FormatChunk(id, offset, offset + 8, size, reverseThis));
            offset = (int)payloadEnd;
        }

        return result;
    }

    private static bool? DetectOrientation(ReadOnlySpan<byte> data)
    {
        int offset = 0;
        for (int inspected = 0; inspected < 8 && data.Length - offset >= 8; ++inspected)
        {
            ReadOnlySpan<byte> bytes = data.Slice(offset, 4);
            if (!IsPrintableFourCc(bytes))
                return null;

            string raw = FourCc(bytes);
            string reversed = Reverse(raw);
            bool rawKnown = KnownChunkIds.Contains(raw);
            bool reversedKnown = KnownChunkIds.Contains(reversed);
            if (rawKnown != reversedKnown)
                return reversedKnown;

            uint size = BinaryPrimitives.ReadUInt32LittleEndian(data.Slice(offset + 4, 4));
            long next = (long)offset + 8L + size;
            if (next > data.Length)
                return null;
            offset = (int)next;
        }

        return null;
    }

    private static bool ResolveOrientation(string raw, string reversed, bool? reversedFile)
    {
        bool rawKnown = KnownChunkIds.Contains(raw);
        bool reversedKnown = KnownChunkIds.Contains(reversed);
        if (rawKnown != reversedKnown)
            return reversedKnown;
        return reversedFile ?? false;
    }

    private static bool IsPrintableFourCc(ReadOnlySpan<byte> bytes)
    {
        foreach (byte value in bytes)
        {
            if (value is < 0x20 or > 0x7e)
                return false;
        }
        return true;
    }

    private static bool IsAllZero(ReadOnlySpan<byte> bytes)
    {
        foreach (byte value in bytes)
        {
            if (value != 0)
                return false;
        }
        return true;
    }

    private static string FourCc(ReadOnlySpan<byte> bytes) =>
        string.Create(4, bytes.ToArray(), static (characters, values) =>
        {
            for (int i = 0; i < 4; ++i)
                characters[i] = (char)values[i];
        });

    private static string Reverse(string value) => string.Create(4, value, static (characters, source) =>
    {
        characters[0] = source[3];
        characters[1] = source[2];
        characters[2] = source[1];
        characters[3] = source[0];
    });
}
