using System.Buffers.Binary;
using System.Collections.ObjectModel;
using System.Text;

namespace Dinklepack.RebuildClient.Dbc;

public sealed class WdbcFile
{
    private readonly byte[] _data;
    private readonly int _recordsOffset = 20;
    private readonly int _stringsOffset;

    private WdbcFile(string path, byte[] data, int recordCount, int fieldCount, int recordSize, int stringBlockSize)
    {
        Path = path;
        _data = data;
        RecordCount = recordCount;
        FieldCount = fieldCount;
        RecordSize = recordSize;
        StringBlockSize = stringBlockSize;
        _stringsOffset = checked(_recordsOffset + checked(recordCount * recordSize));
    }

    public string Path { get; }
    public int RecordCount { get; }
    public int FieldCount { get; }
    public int RecordSize { get; }
    public int StringBlockSize { get; }

    public static WdbcFile Load(string path, int? expectedFieldCount = null)
    {
        byte[] data = File.ReadAllBytes(path);
        if (data.Length < 20 || !data.AsSpan(0, 4).SequenceEqual("WDBC"u8))
            throw new InvalidDataException($"{path} is not a WDBC file.");

        int records = CheckedInt(ReadUInt(data, 4), "record count", path);
        int fields = CheckedInt(ReadUInt(data, 8), "field count", path);
        int recordSize = CheckedInt(ReadUInt(data, 12), "record size", path);
        int strings = CheckedInt(ReadUInt(data, 16), "string block size", path);
        if (expectedFieldCount is not null && fields != expectedFieldCount)
            throw new InvalidDataException(
                $"{System.IO.Path.GetFileName(path)} has {fields} fields; expected {expectedFieldCount} " +
                "for WotLK 3.3.5 build 12340.");
        if (recordSize != checked(fields * 4))
            throw new InvalidDataException(
                $"{path} has record size {recordSize}, but {fields} fields require {fields * 4} bytes.");
        long expected = 20L + (long)records * recordSize + strings;
        if (expected != data.LongLength)
            throw new InvalidDataException(
                $"{path} length is {data.LongLength:N0}; WDBC header requires {expected:N0} bytes.");

        return new WdbcFile(path, data, records, fields, recordSize, strings);
    }

    public uint UInt32(int row, int field)
    {
        ValidateCell(row, field);
        return ReadUInt(_data, checked(_recordsOffset + checked(row * RecordSize) + checked(field * 4)));
    }

    public int Int32(int row, int field) => unchecked((int)UInt32(row, field));

    public float Single(int row, int field) => BitConverter.Int32BitsToSingle(Int32(row, field));

    public string String(int row, int field)
    {
        uint offset = UInt32(row, field);
        if (offset == 0)
            return string.Empty;
        if (offset >= StringBlockSize)
            throw new InvalidDataException(
                $"{Path}: row {row}, field {field} has string offset {offset}, " +
                $"outside {StringBlockSize}-byte block.");

        int start = checked(_stringsOffset + (int)offset);
        int end = Array.IndexOf(_data, (byte)0, start, _data.Length - start);
        if (end < 0)
            throw new InvalidDataException($"{Path}: row {row}, field {field} string is not NUL terminated.");
        return Encoding.UTF8.GetString(_data, start, end - start);
    }

    public Dictionary<uint, int> IndexById(int idField = 0)
    {
        var result = new Dictionary<uint, int>();
        for (int row = 0; row < RecordCount; ++row)
            result[UInt32(row, idField)] = row;
        return result;
    }

    private void ValidateCell(int row, int field)
    {
        if ((uint)row >= (uint)RecordCount)
            throw new ArgumentOutOfRangeException(nameof(row));
        if ((uint)field >= (uint)FieldCount)
            throw new ArgumentOutOfRangeException(nameof(field));
    }

    private static uint ReadUInt(byte[] data, int offset) =>
        BinaryPrimitives.ReadUInt32LittleEndian(data.AsSpan(offset, 4));

    private static int CheckedInt(uint value, string field, string path)
    {
        if (value > int.MaxValue)
            throw new InvalidDataException($"{path}: {field} exceeds supported range.");
        return (int)value;
    }
}

public sealed record DbcDiagnostic(string Table, string Kind, string Detail, int? Row = null, int? Field = null);

public sealed class DbcRootResult
{
    public Collection<ResolutionRequest> AssetRequests { get; } = [];
    public Collection<DbcDiagnostic> Diagnostics { get; } = [];
    public Collection<MapDecision> MapDecisions { get; } = [];
}

public sealed record MapTile(int X, int Y, string Evidence);

public sealed record MapDecision(
    uint MapId,
    string InternalName,
    IReadOnlyList<string> Evidence,
    IReadOnlyList<MapTile> Tiles,
    string WdtLogicalPath,
    string Decision);

public sealed record ProjectMapEvidence(
    IReadOnlySet<uint> StrongMapIds,
    IReadOnlySet<uint> RootOnlyMapIds,
    IReadOnlyDictionary<uint, IReadOnlyList<MapTile>> TilesByMap,
    IReadOnlyDictionary<uint, IReadOnlyList<string>> SourcesByMap)
{
    public static ProjectMapEvidence Scan(string mapsPath, string vmapsPath, string mmapsPath)
    {
        var strong = new HashSet<uint>();
        var rootOnly = new HashSet<uint>();
        var tiles = new Dictionary<uint, Dictionary<(int X, int Y), HashSet<string>>>();
        var sources = new Dictionary<uint, HashSet<string>>();

        ScanMaps(mapsPath, strong, tiles, sources);
        ScanVmaps(vmapsPath, strong, rootOnly, tiles, sources);
        ScanMmaps(mmapsPath, strong, rootOnly, tiles, sources);
        rootOnly.ExceptWith(strong);

        return new ProjectMapEvidence(
            strong,
            rootOnly,
            tiles.ToDictionary(
                pair => pair.Key,
                pair => (IReadOnlyList<MapTile>)pair.Value
                    .OrderBy(tile => tile.Key.X).ThenBy(tile => tile.Key.Y)
                    .Select(tile => new MapTile(tile.Key.X, tile.Key.Y, string.Join("+", tile.Value.Order())))
                    .ToArray()),
            sources.ToDictionary(pair => pair.Key,
                pair => (IReadOnlyList<string>)pair.Value.Order(StringComparer.OrdinalIgnoreCase).ToArray()));
    }

    private static void ScanMaps(string root, HashSet<uint> strong,
        Dictionary<uint, Dictionary<(int X, int Y), HashSet<string>>> tiles,
        Dictionary<uint, HashSet<string>> sources)
    {
        if (!Directory.Exists(root))
            throw new DirectoryNotFoundException($"Authoritative maps directory not found: {root}");
        foreach (string path in Directory.EnumerateFiles(root, "*.map", SearchOption.TopDirectoryOnly))
        {
            ValidateEvidenceFile(path, ".map");
            string stem = Path.GetFileNameWithoutExtension(path);
            if (stem.Length != 7 || !uint.TryParse(stem.AsSpan(0, 3), out uint mapId) ||
                !int.TryParse(stem.AsSpan(3, 2), out int y) || !int.TryParse(stem.AsSpan(5, 2), out int x))
                continue;
            strong.Add(mapId);
            AddTile(tiles, mapId, x, y, "map");
            AddSource(sources, mapId, "maps tile");
        }
    }

    private static void ScanVmaps(string root, HashSet<uint> strong, HashSet<uint> rootOnly,
        Dictionary<uint, Dictionary<(int X, int Y), HashSet<string>>> tiles,
        Dictionary<uint, HashSet<string>> sources)
    {
        if (!Directory.Exists(root))
            throw new DirectoryNotFoundException($"Authoritative vmaps directory not found: {root}");
        foreach (string path in Directory.EnumerateFiles(root, "*.vmtree", SearchOption.TopDirectoryOnly))
        {
            ValidateEvidenceFile(path, ".vmtree");
            if (TryMapId(Path.GetFileName(path), out uint mapId))
            {
                rootOnly.Add(mapId);
                AddSource(sources, mapId, "vmtree root");
            }
        }
        foreach (string path in Directory.EnumerateFiles(root, "*.vmtile", SearchOption.TopDirectoryOnly))
        {
            ValidateEvidenceFile(path, ".vmtile");
            string name = Path.GetFileNameWithoutExtension(path);
            string[] parts = name.Split('_');
            if (parts.Length != 3 || !uint.TryParse(parts[0], out uint mapId) ||
                !int.TryParse(parts[1], out int y) || !int.TryParse(parts[2], out int x))
                continue;
            strong.Add(mapId);
            AddTile(tiles, mapId, x, y, "vmap");
            AddSource(sources, mapId, "vmap tile");
        }
    }

    private static void ScanMmaps(string root, HashSet<uint> strong, HashSet<uint> rootOnly,
        Dictionary<uint, Dictionary<(int X, int Y), HashSet<string>>> tiles,
        Dictionary<uint, HashSet<string>> sources)
    {
        if (!Directory.Exists(root))
            throw new DirectoryNotFoundException($"Authoritative mmaps directory not found: {root}");
        foreach (string path in Directory.EnumerateFiles(root, "*.mmap", SearchOption.TopDirectoryOnly))
        {
            ValidateEvidenceFile(path, ".mmap");
            if (TryMapId(Path.GetFileName(path), out uint mapId))
            {
                rootOnly.Add(mapId);
                AddSource(sources, mapId, "mmap root");
            }
        }
        foreach (string path in Directory.EnumerateFiles(root, "*.mmtile", SearchOption.TopDirectoryOnly))
        {
            ValidateEvidenceFile(path, ".mmtile");
            string stem = Path.GetFileNameWithoutExtension(path);
            if (stem.Length != 7 || !uint.TryParse(stem.AsSpan(0, 3), out uint mapId) ||
                !int.TryParse(stem.AsSpan(3, 2), out int x) || !int.TryParse(stem.AsSpan(5, 2), out int y))
                continue;
            strong.Add(mapId);
            AddTile(tiles, mapId, x, y, "mmap");
            AddSource(sources, mapId, "mmap tile");
        }
    }

    private static bool TryMapId(string name, out uint mapId)
    {
        mapId = 0;
        return name.Length >= 3 && uint.TryParse(name.AsSpan(0, 3), out mapId);
    }

    private static FileInfo ValidateEvidenceFile(string path, string kind)
    {
        var info = new FileInfo(path);
        if ((info.Attributes & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException($"Authoritative {kind} evidence cannot be a reparse point: {path}");
        return info;
    }

    private static void AddTile(Dictionary<uint, Dictionary<(int X, int Y), HashSet<string>>> all,
        uint mapId, int x, int y, string source)
    {
        if (!all.TryGetValue(mapId, out Dictionary<(int X, int Y), HashSet<string>>? mapTiles))
            all.Add(mapId, mapTiles = []);
        if (!mapTiles.TryGetValue((x, y), out HashSet<string>? evidence))
            mapTiles.Add((x, y), evidence = new(StringComparer.OrdinalIgnoreCase));
        evidence.Add(source);
    }

    private static void AddSource(Dictionary<uint, HashSet<string>> all, uint mapId, string source)
    {
        if (!all.TryGetValue(mapId, out HashSet<string>? values))
            all.Add(mapId, values = new(StringComparer.OrdinalIgnoreCase));
        values.Add(source);
    }
}
