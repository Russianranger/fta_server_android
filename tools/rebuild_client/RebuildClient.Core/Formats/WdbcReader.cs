using System.Buffers.Binary;
using System.Text;

namespace Dinklepack.RebuildClient.Formats;

public readonly record struct WdbcHeader(
    int RecordCount,
    int FieldCount,
    int RecordSize,
    int StringBlockSize);

public sealed class WdbcParseResult
{
    public WdbcFile? File { get; internal set; }
    public List<FormatDiagnostic> Diagnostics { get; } = [];
    public bool Success => File is not null && Diagnostics.All(diagnostic =>
        !diagnostic.Kind.StartsWith("invalid-", StringComparison.Ordinal));
}

/// <summary>An immutable, bounds-checked view of a parsed WDBC table.</summary>
public sealed class WdbcFile
{
    private static readonly Encoding StringEncoding = new UTF8Encoding(false, true);
    private readonly byte[] _data;
    private readonly int _stringsOffset;

    internal WdbcFile(byte[] data, WdbcHeader header)
    {
        _data = data;
        Header = header;
        _stringsOffset = checked(20 + checked(header.RecordCount * header.RecordSize));
    }

    public WdbcHeader Header { get; }
    public int RecordCount => Header.RecordCount;
    public int FieldCount => Header.FieldCount;
    public int RecordSize => Header.RecordSize;
    public int StringBlockSize => Header.StringBlockSize;

    public WdbcRecord GetRecord(int index)
    {
        if ((uint)index >= (uint)RecordCount)
            throw new ArgumentOutOfRangeException(nameof(index));
        return new WdbcRecord(this, index);
    }

    public bool TryGetRecord(int index, out WdbcRecord record)
    {
        if ((uint)index >= (uint)RecordCount)
        {
            record = default;
            return false;
        }

        record = new WdbcRecord(this, index);
        return true;
    }

    public string GetString(uint offset)
    {
        if (!TryGetString(offset, out string value))
        {
            throw new InvalidDataException(
                $"WDBC string offset {offset} is outside the string block, unterminated, or invalid UTF-8.");
        }
        return value;
    }

    public bool TryGetString(uint offset, out string value)
    {
        value = string.Empty;
        if (offset == 0 && StringBlockSize == 0)
            return true;
        if (offset >= (uint)StringBlockSize)
            return false;

        int start = checked(_stringsOffset + (int)offset);
        ReadOnlySpan<byte> remaining = _data.AsSpan(start, StringBlockSize - (int)offset);
        int terminator = remaining.IndexOf((byte)0);
        if (terminator < 0)
            return false;

        try
        {
            value = StringEncoding.GetString(remaining[..terminator]);
            return true;
        }
        catch (DecoderFallbackException)
        {
            return false;
        }
    }

    internal bool TryReadUInt32(int recordIndex, int byteOffset, out uint value)
    {
        value = 0;
        if ((uint)recordIndex >= (uint)RecordCount || byteOffset < 0 || byteOffset > RecordSize - 4)
            return false;

        int absolute = checked(20 + checked(recordIndex * RecordSize) + byteOffset);
        value = BinaryPrimitives.ReadUInt32LittleEndian(_data.AsSpan(absolute, 4));
        return true;
    }

    internal ReadOnlyMemory<byte> GetRecordBytes(int recordIndex)
    {
        int absolute = checked(20 + checked(recordIndex * RecordSize));
        return _data.AsMemory(absolute, RecordSize);
    }
}

/// <summary>A record accessor supporting conventional four-byte fields and arbitrary byte offsets.</summary>
public readonly struct WdbcRecord
{
    private readonly WdbcFile? _file;

    internal WdbcRecord(WdbcFile file, int index)
    {
        _file = file;
        Index = index;
    }

    public int Index { get; }

    public ReadOnlyMemory<byte> Bytes => RequireFile().GetRecordBytes(Index);

    public uint GetUInt32(int fieldIndex)
    {
        if (!TryGetUInt32(fieldIndex, out uint value))
            throw new ArgumentOutOfRangeException(nameof(fieldIndex));
        return value;
    }

    public bool TryGetUInt32(int fieldIndex, out uint value)
    {
        value = 0;
        WdbcFile? file = _file;
        if (file is null || fieldIndex < 0 || fieldIndex >= file.FieldCount || fieldIndex > int.MaxValue / 4)
            return false;
        return file.TryReadUInt32(Index, fieldIndex * 4, out value);
    }

    public int GetInt32(int fieldIndex) => unchecked((int)GetUInt32(fieldIndex));

    public bool TryGetInt32(int fieldIndex, out int value)
    {
        bool success = TryGetUInt32(fieldIndex, out uint raw);
        value = unchecked((int)raw);
        return success;
    }

    public float GetSingle(int fieldIndex) => BitConverter.Int32BitsToSingle(GetInt32(fieldIndex));

    public bool TryGetSingle(int fieldIndex, out float value)
    {
        bool success = TryGetInt32(fieldIndex, out int raw);
        value = BitConverter.Int32BitsToSingle(raw);
        return success;
    }

    public uint GetStringOffset(int fieldIndex) => GetUInt32(fieldIndex);

    public string GetString(int fieldIndex) => RequireFile().GetString(GetStringOffset(fieldIndex));

    public bool TryGetString(int fieldIndex, out string value)
    {
        value = string.Empty;
        return TryGetUInt32(fieldIndex, out uint offset) && RequireFile().TryGetString(offset, out value);
    }

    public uint GetUInt32AtByteOffset(int byteOffset)
    {
        if (!TryGetUInt32AtByteOffset(byteOffset, out uint value))
            throw new ArgumentOutOfRangeException(nameof(byteOffset));
        return value;
    }

    public bool TryGetUInt32AtByteOffset(int byteOffset, out uint value)
    {
        value = 0;
        return _file is not null && _file.TryReadUInt32(Index, byteOffset, out value);
    }

    private WdbcFile RequireFile() => _file ?? throw new InvalidOperationException("The WDBC record is uninitialized.");
}

public static class WdbcReader
{
    public static WdbcParseResult Parse(byte[]? data)
    {
        if (data is null)
        {
            var result = new WdbcParseResult();
            result.Diagnostics.Add(new FormatDiagnostic("invalid-null-input", "The WDBC input is null."));
            return result;
        }
        return Parse(data.AsSpan());
    }

    public static WdbcParseResult Parse(ReadOnlySpan<byte> data)
    {
        var result = new WdbcParseResult();
        if (data.Length < 20)
        {
            result.Diagnostics.Add(new FormatDiagnostic(
                "invalid-wdbc-header", $"A WDBC header requires 20 bytes; only {data.Length} are available.", 0));
            return result;
        }

        if (!data[..4].SequenceEqual("WDBC"u8))
        {
            result.Diagnostics.Add(new FormatDiagnostic("invalid-wdbc-magic", "Expected WDBC file magic.", 0));
            return result;
        }

        uint recordCount = BinaryPrimitives.ReadUInt32LittleEndian(data.Slice(4, 4));
        uint fieldCount = BinaryPrimitives.ReadUInt32LittleEndian(data.Slice(8, 4));
        uint recordSize = BinaryPrimitives.ReadUInt32LittleEndian(data.Slice(12, 4));
        uint stringBlockSize = BinaryPrimitives.ReadUInt32LittleEndian(data.Slice(16, 4));
        if (recordCount > int.MaxValue || fieldCount > int.MaxValue || recordSize > int.MaxValue ||
            stringBlockSize > int.MaxValue)
        {
            result.Diagnostics.Add(new FormatDiagnostic(
                "invalid-wdbc-range", "One or more WDBC header counts exceed the supported address range.", 4));
            return result;
        }

        long recordsBytes = (long)recordCount * recordSize;
        long requiredLength = 20L + recordsBytes + stringBlockSize;
        if (requiredLength > data.Length)
        {
            result.Diagnostics.Add(new FormatDiagnostic(
                "invalid-wdbc-length",
                $"The header requires {requiredLength:N0} bytes, but the file contains {data.Length:N0}.",
                4));
            return result;
        }

        if (recordCount != 0 && recordSize == 0)
        {
            result.Diagnostics.Add(new FormatDiagnostic(
                "invalid-wdbc-record-size", "A non-empty WDBC table cannot have zero-byte records.", 12));
            return result;
        }

        if (fieldCount != 0 && (long)fieldCount * 4 > recordSize)
        {
            result.Diagnostics.Add(new FormatDiagnostic(
                "unusual-wdbc-layout",
                $"{fieldCount:N0} conventional four-byte fields do not fit in a {recordSize:N0}-byte record; " +
                "use byte-offset access.",
                8));
        }

        if (stringBlockSize != 0 && data[(int)(requiredLength - 1)] != 0)
        {
            result.Diagnostics.Add(new FormatDiagnostic(
                "invalid-wdbc-string-block",
                "The declared WDBC string block is not terminated by a NUL byte.",
                requiredLength - 1));
        }

        if (requiredLength < data.Length)
        {
            result.Diagnostics.Add(new FormatDiagnostic(
                "trailing-wdbc-data",
                $"{data.Length - requiredLength:N0} trailing byte(s) follow the declared string block.",
                requiredLength));
        }

        var header = new WdbcHeader((int)recordCount, (int)fieldCount, (int)recordSize, (int)stringBlockSize);
        result.File = new WdbcFile(data[..(int)requiredLength].ToArray(), header);
        return result;
    }
}
