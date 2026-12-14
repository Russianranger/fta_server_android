using System.Buffers.Binary;
using System.Text;

namespace Dinklepack.RebuildClient.Formats;

/// <summary>Defensive dependency readers for the dependency-bearing WoW 3.3.5a client formats.</summary>
public static class FormatParsers
{
    private static readonly Encoding PathEncoding = new UTF8Encoding(false, true);

    private const int M2AnimationStride = 0x40;
    private const int M2TextureStride = 0x10;
    private const int AdtMddfStride = 36;
    private const int AdtModfStride = 64;
    private const int WmoMaterialStride = 0x40;
    private const int WmoDoodadStride = 0x28;
    private const int MaximumGeneratedCompanions = 4096;

    public static FormatParseResult Parse(
        string logicalPath,
        byte[]? data,
        IReadOnlySet<WorldTile>? activeTiles = null)
    {
        if (data is null)
            return Failed("invalid-null-input", "The binary input is null.");
        return Parse(logicalPath, data.AsSpan(), activeTiles);
    }

    public static FormatParseResult Parse(
        string logicalPath,
        ReadOnlySpan<byte> data,
        IReadOnlySet<WorldTile>? activeTiles = null)
    {
        try
        {
            string extension = Path.GetExtension(logicalPath) ?? string.Empty;
            if (extension.Equals(".m2", StringComparison.OrdinalIgnoreCase) ||
                extension.Equals(".mdx", StringComparison.OrdinalIgnoreCase))
            {
                return ParseM2Core(logicalPath, data);
            }
            if (extension.Equals(".wdt", StringComparison.OrdinalIgnoreCase))
                return ParseWdtCore(logicalPath, data, activeTiles);
            if (extension.Equals(".adt", StringComparison.OrdinalIgnoreCase))
                return ParseAdtCore(logicalPath, data);
            if (extension.Equals(".wmo", StringComparison.OrdinalIgnoreCase))
                return ParseWmoCore(logicalPath, data);
            if (extension.Equals(".dbc", StringComparison.OrdinalIgnoreCase))
            {
                WdbcParseResult dbc = WdbcReader.Parse(data);
                var result = new FormatParseResult();
                result.Diagnostics.AddRange(dbc.Diagnostics);
                return result;
            }

            return new FormatParseResult();
        }
        catch (Exception exception) when (exception is not OutOfMemoryException)
        {
            return Failed("invalid-format-input", exception.Message);
        }
    }

    public static FormatParseResult ParseM2(string logicalPath, ReadOnlySpan<byte> data)
    {
        try
        {
            return ParseM2Core(logicalPath, data);
        }
        catch (Exception exception) when (exception is not OutOfMemoryException)
        {
            return Failed("invalid-m2-input", exception.Message);
        }
    }

    public static FormatParseResult ParseWdt(
        string logicalPath,
        ReadOnlySpan<byte> data,
        IReadOnlySet<WorldTile>? activeTiles = null)
    {
        try
        {
            return ParseWdtCore(logicalPath, data, activeTiles);
        }
        catch (Exception exception) when (exception is not OutOfMemoryException)
        {
            return Failed("invalid-wdt-input", exception.Message);
        }
    }

    public static FormatParseResult ParseAdt(string logicalPath, ReadOnlySpan<byte> data)
    {
        try
        {
            return ParseAdtCore(logicalPath, data);
        }
        catch (Exception exception) when (exception is not OutOfMemoryException)
        {
            return Failed("invalid-adt-input", exception.Message);
        }
    }

    public static FormatParseResult ParseWmo(string logicalPath, ReadOnlySpan<byte> data)
    {
        try
        {
            return ParseWmoCore(logicalPath, data);
        }
        catch (Exception exception) when (exception is not OutOfMemoryException)
        {
            return Failed("invalid-wmo-input", exception.Message);
        }
    }

    private static FormatParseResult ParseM2Core(string logicalPath, ReadOnlySpan<byte> fileData)
    {
        var result = new FormatParseResult();
        var dependencies = new DependencyCollector(result);
        ReadOnlySpan<byte> data = fileData;
        int baseOffset = 0;

        if (HasMagic(data, "MD21"u8) || HasMagic(data, "12DM"u8))
        {
            if (data.Length < 8)
            {
                AddInvalid(result, "invalid-md21-header", "An MD21 wrapper requires an eight-byte header.", 0);
                return result;
            }

            uint payloadSize = BinaryPrimitives.ReadUInt32LittleEndian(data.Slice(4, 4));
            if (payloadSize > int.MaxValue || 8L + payloadSize > data.Length)
            {
                AddInvalid(result, "invalid-md21-size", "The MD21 payload extends beyond the file.", 4);
                return result;
            }

            data = data.Slice(8, (int)payloadSize);
            baseOffset = 8;
        }

        if (!HasMagic(data, "MD20"u8) && !HasMagic(data, "02DM"u8))
        {
            AddInvalid(
                result,
                "invalid-m2-magic",
                "Expected an MD20 model or an MD21 wrapper containing MD20.",
                baseOffset);
            return result;
        }

        if (data.Length < 0x58)
        {
            AddInvalid(
                result,
                "invalid-m2-header",
                $"The model header is truncated at {data.Length:N0} bytes.",
                baseOffset);
            return result;
        }

        string stem = RemoveExtension(logicalPath);
        uint viewCount = ReadUInt32(data, 0x44);
        if (viewCount > MaximumGeneratedCompanions)
        {
            AddInvalid(result, "invalid-m2-view-count",
                $"The model declares {viewCount:N0} views; the defensive limit is {MaximumGeneratedCompanions:N0}.",
                baseOffset + 0x44L);
        }
        else
        {
            for (uint view = 0; view < viewCount; ++view)
            {
                dependencies.Add(
                    $"{stem}{view:D2}.skin",
                    "M2 skin",
                    $"MD20 nViews[{view}]",
                    structuralCompanion: true);
            }
        }

        ParseM2Textures(data, baseOffset, result, dependencies);
        ParseM2Animations(stem, data, baseOffset, result, dependencies);
        return result;
    }

    private static void ParseM2Textures(
        ReadOnlySpan<byte> data,
        int baseOffset,
        FormatParseResult result,
        DependencyCollector dependencies)
    {
        uint textureCount = ReadUInt32(data, 0x50);
        uint texturesOffset = ReadUInt32(data, 0x54);
        if (!TryGetArray(data, textureCount, texturesOffset, M2TextureStride, out ReadOnlySpan<byte> textures))
        {
            AddInvalid(result, "invalid-m2-texture-array",
                $"The {textureCount:N0}-entry texture array at 0x{texturesOffset:X} is outside the MD20 payload.",
                baseOffset + 0x50L);
            return;
        }

        for (uint index = 0; index < textureCount; ++index)
        {
            int entryOffset = checked((int)index * M2TextureStride);
            ReadOnlySpan<byte> entry = textures.Slice(entryOffset, M2TextureStride);
            uint type = ReadUInt32(entry, 0);
            if (type != 0)
                continue;

            uint pathLength = ReadUInt32(entry, 8);
            uint pathOffset = ReadUInt32(entry, 12);
            if (pathLength == 0)
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "empty-m2-texture", $"Hardcoded texture {index} has no pathname.",
                    baseOffset + texturesOffset + (long)entryOffset));
                continue;
            }

            if (!TryGetBytes(data, pathOffset, pathLength, out ReadOnlySpan<byte> pathBytes))
            {
                AddInvalid(
                    result,
                    "invalid-m2-texture-path",
                    $"Texture {index} points outside the MD20 payload " +
                    $"(offset 0x{pathOffset:X}, length {pathLength:N0}).",
                    baseOffset + texturesOffset + entryOffset + 8L);
                continue;
            }

            string locator = $"MD20 textures[{index}] @ 0x{pathOffset:X}";
            if (TryDecodeFixedPath(pathBytes, out string path, out string? problem))
                dependencies.Add(path, "M2 texture", locator);
            else
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "invalid-m2-texture-path", problem!, baseOffset + pathOffset));
            }
        }
    }

    private static void ParseM2Animations(
        string stem,
        ReadOnlySpan<byte> data,
        int baseOffset,
        FormatParseResult result,
        DependencyCollector dependencies)
    {
        uint animationCount = ReadUInt32(data, 0x1c);
        uint animationsOffset = ReadUInt32(data, 0x20);
        if (!TryGetArray(data, animationCount, animationsOffset, M2AnimationStride, out ReadOnlySpan<byte> animations))
        {
            AddInvalid(result, "invalid-m2-animation-array",
                $"The {animationCount:N0}-entry animation array at 0x{animationsOffset:X} is outside the MD20 payload.",
                baseOffset + 0x1cL);
            return;
        }

        for (uint index = 0; index < animationCount; ++index)
        {
            int entryOffset = checked((int)index * M2AnimationStride);
            ReadOnlySpan<byte> entry = animations.Slice(entryOffset, M2AnimationStride);
            ushort animationId = ReadUInt16(entry, 0);
            ushort variationId = ReadUInt16(entry, 2);
            uint flags = ReadUInt32(entry, 0x0c);
            ushort aliasNext = ReadUInt16(entry, 0x3e);

            // 0x20 means animation data is embedded; 0x40 marks an alias rather than an external sequence.
            if ((flags & 0x20) != 0 || (flags & 0x40) != 0)
                continue;

            dependencies.Add(
                $"{stem}{animationId:D4}-{variationId:D2}.anim",
                "M2 external animation",
                $"MD20 animations[{index}] (id {animationId}, variation {variationId}, aliasNext {aliasNext})",
                structuralCompanion: true);
        }
    }

    private static FormatParseResult ParseWdtCore(
        string logicalPath,
        ReadOnlySpan<byte> data,
        IReadOnlySet<WorldTile>? activeTiles)
    {
        var result = new FormatParseResult();
        var dependencies = new DependencyCollector(result);
        List<FormatChunk> chunks = ReadChunks(data, result);
        FormatChunk? main = FirstChunk(chunks, "MAIN", result);
        if (main is null)
        {
            AddInvalid(result, "invalid-wdt-main", "The WDT has no MAIN tile table.");
            return result;
        }

        const int requiredSize = 64 * 64 * 8;
        if (main.Value.Size < requiredSize)
        {
            AddInvalid(result, "invalid-wdt-main",
                $"MAIN contains {main.Value.Size:N0} bytes; 4,096 tile records require {requiredSize:N0}.",
                main.Value.PayloadOffset);
            return result;
        }
        if (main.Value.Size > requiredSize)
        {
            result.Diagnostics.Add(new FormatDiagnostic(
                "oversized-wdt-main", $"MAIN has {main.Value.Size - requiredSize:N0} trailing byte(s).",
                main.Value.PayloadOffset + requiredSize));
        }

        ReadOnlySpan<byte> payload = data.Slice(main.Value.PayloadOffset, requiredSize);
        string directory = GetDirectory(logicalPath);
        string mapName = GetFileNameWithoutExtension(logicalPath);
        for (int y = 0; y < 64; ++y)
        {
            for (int x = 0; x < 64; ++x)
            {
                var tile = new WorldTile(x, y);
                int entryOffset = (y * 64 + x) * 8;
                uint flags = ReadUInt32(payload, entryOffset);
                if ((flags & 1) == 0 || (activeTiles is not null && !activeTiles.Contains(tile)))
                    continue;

                string filename = $"{mapName}_{x}_{y}.adt";
                dependencies.Add(
                    CombineLogical(directory, filename),
                    "WDT active tile",
                    $"MAIN[{x},{y}] flags 0x{flags:X8}");
            }
        }

        if (activeTiles is not null)
        {
            foreach (WorldTile tile in activeTiles.OrderBy(tile => tile.Y).ThenBy(tile => tile.X))
            {
                if (tile.X is < 0 or >= 64 || tile.Y is < 0 or >= 64)
                {
                    result.Diagnostics.Add(new FormatDiagnostic(
                        "invalid-active-tile", $"Requested active tile ({tile.X},{tile.Y}) is outside the WDT grid."));
                    continue;
                }

                int entryOffset = (tile.Y * 64 + tile.X) * 8;
                if ((ReadUInt32(payload, entryOffset) & 1) == 0)
                {
                    result.Diagnostics.Add(new FormatDiagnostic(
                        "inactive-wdt-tile",
                        $"Authoritative evidence selected tile ({tile.X},{tile.Y}), but MAIN does not mark it present.",
                        main.Value.PayloadOffset + entryOffset));
                }
            }
        }

        ParsePlacedWmos(data, chunks, result, dependencies, "WDT");
        return result;
    }

    private static FormatParseResult ParseAdtCore(string logicalPath, ReadOnlySpan<byte> data)
    {
        _ = logicalPath;
        var result = new FormatParseResult();
        var dependencies = new DependencyCollector(result);
        List<FormatChunk> chunks = ReadChunks(data, result);

        FormatChunk? textures = FirstChunk(chunks, "MTEX", result);
        if (textures is not null)
        {
            foreach ((uint offset, string path) in ReadStringBlock(data, textures.Value, result))
                dependencies.Add(path, "ADT terrain texture", $"MTEX+0x{offset:X}");
        }

        ParsePlacedModels(data, chunks, result, dependencies);
        ParsePlacedWmos(data, chunks, result, dependencies, "ADT");
        return result;
    }

    private static void ParsePlacedModels(
        ReadOnlySpan<byte> data,
        List<FormatChunk> chunks,
        FormatParseResult result,
        DependencyCollector dependencies)
    {
        FormatChunk? placements = FirstChunk(chunks, "MDDF", result);
        if (placements is null || placements.Value.Size == 0)
            return;

        FormatChunk? offsets = FirstChunk(chunks, "MMID", result);
        FormatChunk? names = FirstChunk(chunks, "MMDX", result);
        if (offsets is null || names is null)
        {
            AddInvalid(result, "invalid-adt-model-tables", "MDDF placements require both MMID and MMDX chunks.",
                placements.Value.HeaderOffset);
            return;
        }

        if (offsets.Value.Size % 4 != 0)
        {
            AddInvalid(
                result,
                "invalid-mmid-size",
                "MMID size is not a multiple of four bytes.",
                offsets.Value.HeaderOffset);
        }
        WarnPartialRecord(result, placements.Value, AdtMddfStride);
        int offsetCount = offsets.Value.Size / 4;
        int placementCount = placements.Value.Size / AdtMddfStride;
        ReadOnlySpan<byte> offsetsData = ChunkPayload(data, offsets.Value);
        ReadOnlySpan<byte> placementData = ChunkPayload(data, placements.Value);

        for (int placement = 0; placement < placementCount; ++placement)
        {
            uint nameIndex = ReadUInt32(placementData, placement * AdtMddfStride);
            if (nameIndex >= (uint)offsetCount)
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "invalid-mddf-name-index",
                    $"MDDF[{placement}] selects MMID[{nameIndex}], but MMID has {offsetCount:N0} entries.",
                    placements.Value.PayloadOffset + (long)placement * AdtMddfStride));
                continue;
            }

            uint nameOffset = ReadUInt32(offsetsData, checked((int)nameIndex * 4));
            if (!TryReadPathAtOffset(data, names.Value, nameOffset, out string path, out string? problem))
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "invalid-mmdx-offset",
                    $"MDDF[{placement}] -> MMID[{nameIndex}] -> MMDX+0x{nameOffset:X}: {problem}",
                    offsets.Value.PayloadOffset + (long)nameIndex * 4));
                continue;
            }

            dependencies.Add(
                path,
                "ADT placed M2",
                $"MDDF[{placement}] -> MMID[{nameIndex}] -> MMDX+0x{nameOffset:X}");
        }
    }

    private static void ParsePlacedWmos(
        ReadOnlySpan<byte> data,
        List<FormatChunk> chunks,
        FormatParseResult result,
        DependencyCollector dependencies,
        string containerKind)
    {
        FormatChunk? placements = FirstChunk(chunks, "MODF", result);
        if (placements is null || placements.Value.Size == 0)
            return;

        FormatChunk? names = FirstChunk(chunks, "MWMO", result);
        if (names is null)
        {
            AddInvalid(result, $"invalid-{containerKind.ToLowerInvariant()}-wmo-tables",
                "MODF placements require an MWMO name block.", placements.Value.HeaderOffset);
            return;
        }

        FormatChunk? offsets = FirstChunk(chunks, "MWID", result);
        WarnPartialRecord(result, placements.Value, AdtModfStride);
        int placementCount = placements.Value.Size / AdtModfStride;
        ReadOnlySpan<byte> placementData = ChunkPayload(data, placements.Value);
        ReadOnlySpan<byte> offsetsData = offsets is null ? default : ChunkPayload(data, offsets.Value);
        List<(uint Offset, string Path)> ordinalNames = offsets is null
            ? ReadStringBlock(data, names.Value, result).ToList()
            : [];

        if (offsets is not null && offsets.Value.Size % 4 != 0)
        {
            AddInvalid(
                result,
                "invalid-mwid-size",
                "MWID size is not a multiple of four bytes.",
                offsets.Value.HeaderOffset);
        }

        for (int placement = 0; placement < placementCount; ++placement)
        {
            uint nameIndex = ReadUInt32(placementData, placement * AdtModfStride);
            uint nameOffset;
            string path;
            string locator;

            if (offsets is null)
            {
                // Global-object WDTs commonly omit MWID and use an ordinal into MWMO.
                if (nameIndex >= (uint)ordinalNames.Count)
                {
                    result.Diagnostics.Add(new FormatDiagnostic(
                        "invalid-modf-name-index",
                        $"MODF[{placement}] selects MWMO name {nameIndex}, but only " +
                        $"{ordinalNames.Count:N0} names exist.",
                        placements.Value.PayloadOffset + (long)placement * AdtModfStride));
                    continue;
                }

                (nameOffset, path) = ordinalNames[(int)nameIndex];
                locator = $"MODF[{placement}] -> MWMO name {nameIndex} (+0x{nameOffset:X})";
            }
            else
            {
                int offsetCount = offsets.Value.Size / 4;
                if (nameIndex >= (uint)offsetCount)
                {
                    result.Diagnostics.Add(new FormatDiagnostic(
                        "invalid-modf-name-index",
                        $"MODF[{placement}] selects MWID[{nameIndex}], but MWID has {offsetCount:N0} entries.",
                        placements.Value.PayloadOffset + (long)placement * AdtModfStride));
                    continue;
                }

                nameOffset = ReadUInt32(offsetsData, checked((int)nameIndex * 4));
                if (!TryReadPathAtOffset(data, names.Value, nameOffset, out path, out string? problem))
                {
                    result.Diagnostics.Add(new FormatDiagnostic(
                        "invalid-mwmo-offset",
                        $"MODF[{placement}] -> MWID[{nameIndex}] -> MWMO+0x{nameOffset:X}: {problem}",
                        offsets.Value.PayloadOffset + (long)nameIndex * 4));
                    continue;
                }
                locator = $"MODF[{placement}] -> MWID[{nameIndex}] -> MWMO+0x{nameOffset:X}";
            }

            dependencies.Add(path, $"{containerKind} placed WMO", locator);
        }
    }

    private static FormatParseResult ParseWmoCore(string logicalPath, ReadOnlySpan<byte> data)
    {
        var result = new FormatParseResult();
        var dependencies = new DependencyCollector(result);
        List<FormatChunk> chunks = ReadChunks(data, result);
        FormatChunk? header = FirstChunk(chunks, "MOHD", result);
        if (header is null)
        {
            if (chunks.Any(chunk => chunk.Id == "MOGP"))
                return result; // Group WMOs draw from their root's material/name tables.

            AddInvalid(
                result,
                "invalid-wmo-root",
                "The WMO contains neither an MOHD root header nor an MOGP group header.");
            return result;
        }

        if (header.Value.Size < 8)
        {
            AddInvalid(
                result,
                "invalid-mohd-size",
                "MOHD is too small to contain the group count.",
                header.Value.PayloadOffset);
            return result;
        }

        ReadOnlySpan<byte> headerData = ChunkPayload(data, header.Value);
        uint groupCount = ReadUInt32(headerData, 4);
        if (groupCount > MaximumGeneratedCompanions)
        {
            AddInvalid(result, "invalid-wmo-group-count",
                $"MOHD declares {groupCount:N0} groups; the defensive limit is {MaximumGeneratedCompanions:N0}.",
                header.Value.PayloadOffset + 4L);
        }
        else
        {
            string stem = RemoveExtension(logicalPath);
            for (uint group = 0; group < groupCount; ++group)
            {
                dependencies.Add(
                    $"{stem}_{group:D3}.wmo",
                    "WMO group",
                    $"MOHD nGroups[{group}]",
                    structuralCompanion: true);
            }
        }

        ParseWmoMaterials(data, chunks, result, dependencies);
        ParseWmoSkybox(data, chunks, result, dependencies);
        ParseWmoDoodads(data, chunks, result, dependencies);
        return result;
    }

    private static void ParseWmoMaterials(
        ReadOnlySpan<byte> data,
        List<FormatChunk> chunks,
        FormatParseResult result,
        DependencyCollector dependencies)
    {
        FormatChunk? materials = FirstChunk(chunks, "MOMT", result);
        if (materials is null || materials.Value.Size == 0)
            return;

        FormatChunk? textures = FirstChunk(chunks, "MOTX", result);
        if (textures is null)
        {
            AddInvalid(result, "invalid-wmo-materials", "MOMT materials require a MOTX texture-name block.",
                materials.Value.HeaderOffset);
            return;
        }

        WarnPartialRecord(result, materials.Value, WmoMaterialStride);
        int count = materials.Value.Size / WmoMaterialStride;
        ReadOnlySpan<byte> materialData = ChunkPayload(data, materials.Value);
        int[] textureFields = [0x0c, 0x18];
        for (int material = 0; material < count; ++material)
        {
            foreach (int textureField in textureFields)
            {
                uint textureOffset = ReadUInt32(materialData, material * WmoMaterialStride + textureField);
                if (textureOffset < (uint)textures.Value.Size &&
                    data[textures.Value.PayloadOffset + (int)textureOffset] == 0)
                {
                    continue; // Empty MOTX entry means that optional material texture is unused.
                }
                if (!TryReadPathAtOffset(data, textures.Value, textureOffset, out string path, out string? problem))
                {
                    result.Diagnostics.Add(new FormatDiagnostic(
                        "invalid-motx-offset",
                        $"MOMT[{material}]+0x{textureField:X} -> MOTX+0x{textureOffset:X}: {problem}",
                        materials.Value.PayloadOffset + (long)material * WmoMaterialStride + textureField));
                    continue;
                }

                dependencies.Add(
                    path,
                    "WMO texture",
                    $"MOMT[{material}]+0x{textureField:X} -> MOTX+0x{textureOffset:X}");
            }
        }
    }

    private static void ParseWmoSkybox(
        ReadOnlySpan<byte> data,
        List<FormatChunk> chunks,
        FormatParseResult result,
        DependencyCollector dependencies)
    {
        FormatChunk? skybox = FirstChunk(chunks, "MOSB", result);
        if (skybox is null || skybox.Value.Size == 0)
            return;

        ReadOnlySpan<byte> payload = ChunkPayload(data, skybox.Value);
        if (payload[0] == 0)
            return;
        if (!TryDecodeNullTerminatedPath(payload, out string path, out string? problem))
        {
            result.Diagnostics.Add(new FormatDiagnostic("invalid-mosb-path", problem!, skybox.Value.PayloadOffset));
            return;
        }

        if (path.Length != 0)
            dependencies.Add(path, "WMO skybox M2", "MOSB");
    }

    private static void ParseWmoDoodads(
        ReadOnlySpan<byte> data,
        List<FormatChunk> chunks,
        FormatParseResult result,
        DependencyCollector dependencies)
    {
        FormatChunk? doodads = FirstChunk(chunks, "MODD", result);
        if (doodads is null || doodads.Value.Size == 0)
            return;

        FormatChunk? names = FirstChunk(chunks, "MODN", result);
        if (names is null)
        {
            AddInvalid(result, "invalid-wmo-doodads", "MODD placements require a MODN model-name block.",
                doodads.Value.HeaderOffset);
            return;
        }

        WarnPartialRecord(result, doodads.Value, WmoDoodadStride);
        int count = doodads.Value.Size / WmoDoodadStride;
        ReadOnlySpan<byte> doodadData = ChunkPayload(data, doodads.Value);
        for (int doodad = 0; doodad < count; ++doodad)
        {
            uint packedName = ReadUInt32(doodadData, doodad * WmoDoodadStride);
            uint nameOffset = packedName & 0x00ff_ffff;
            if (!TryReadPathAtOffset(data, names.Value, nameOffset, out string path, out string? problem))
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "invalid-modn-offset",
                    $"MODD[{doodad}] -> MODN+0x{nameOffset:X}: {problem}",
                    doodads.Value.PayloadOffset + (long)doodad * WmoDoodadStride));
                continue;
            }

            dependencies.Add(path, "WMO doodad M2", $"MODD[{doodad}] -> MODN+0x{nameOffset:X}");
        }
    }

    private static List<FormatChunk> ReadChunks(ReadOnlySpan<byte> data, FormatParseResult result)
    {
        ChunkParseResult parsed = ChunkReader.Parse(data);
        result.Diagnostics.AddRange(parsed.Diagnostics);
        return parsed.Chunks;
    }

    private static FormatChunk? FirstChunk(
        List<FormatChunk> chunks,
        string id,
        FormatParseResult result)
    {
        FormatChunk? first = null;
        foreach (FormatChunk chunk in chunks)
        {
            if (chunk.Id != id)
                continue;
            if (first is null)
                first = chunk;
            else
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "duplicate-chunk", $"A second {id} chunk was ignored.", chunk.HeaderOffset));
            }
        }
        return first;
    }

    private static IEnumerable<(uint Offset, string Path)> ReadStringBlock(
        ReadOnlySpan<byte> data,
        FormatChunk chunk,
        FormatParseResult result)
    {
        // A span cannot cross an iterator boundary; copy only the comparatively small pathname table.
        byte[] block = ChunkPayload(data, chunk).ToArray();
        var values = new List<(uint Offset, string Path)>();
        int offset = 0;
        while (offset < block.Length)
        {
            int terminator = Array.IndexOf(block, (byte)0, offset);
            if (terminator < 0)
            {
                result.Diagnostics.Add(new FormatDiagnostic(
                    "unterminated-string-block",
                    $"{chunk.Id} has an unterminated string beginning at +0x{offset:X}.",
                    chunk.PayloadOffset + offset));
                break;
            }

            if (terminator != offset)
            {
                ReadOnlySpan<byte> encoded = block.AsSpan(offset, terminator - offset);
                if (TryDecodeFixedPath(encoded, out string path, out string? problem))
                    values.Add(((uint)offset, path));
                else
                {
                    result.Diagnostics.Add(new FormatDiagnostic(
                        $"invalid-{chunk.Id.ToLowerInvariant()}-path", problem!, chunk.PayloadOffset + offset));
                }
            }
            offset = terminator + 1;
        }

        return values;
    }

    private static bool TryReadPathAtOffset(
        ReadOnlySpan<byte> data,
        FormatChunk stringBlock,
        uint offset,
        out string path,
        out string? problem)
    {
        path = string.Empty;
        problem = null;
        if (offset >= (uint)stringBlock.Size)
        {
            problem = $"offset exceeds the {stringBlock.Size:N0}-byte name block";
            return false;
        }

        ReadOnlySpan<byte> remaining = data.Slice(
            checked(stringBlock.PayloadOffset + (int)offset),
            stringBlock.Size - (int)offset);
        return TryDecodeNullTerminatedPath(remaining, out path, out problem);
    }

    private static bool TryDecodeNullTerminatedPath(
        ReadOnlySpan<byte> bytes,
        out string path,
        out string? problem)
    {
        int terminator = bytes.IndexOf((byte)0);
        if (terminator < 0)
        {
            path = string.Empty;
            problem = "pathname is not NUL terminated within its chunk";
            return false;
        }
        return TryDecodeFixedPath(bytes[..terminator], out path, out problem);
    }

    private static bool TryDecodeFixedPath(
        ReadOnlySpan<byte> bytes,
        out string path,
        out string? problem)
    {
        path = string.Empty;
        problem = null;
        int terminator = bytes.IndexOf((byte)0);
        if (terminator >= 0)
            bytes = bytes[..terminator];
        if (bytes.IsEmpty)
        {
            problem = "pathname is empty";
            return false;
        }

        try
        {
            path = PathEncoding.GetString(bytes);
            path = LogicalPath.NormalizeReference(path);
            return true;
        }
        catch (Exception exception) when (exception is DecoderFallbackException or ArgumentException)
        {
            path = string.Empty;
            problem = exception.Message;
            return false;
        }
    }

    private static void WarnPartialRecord(FormatParseResult result, FormatChunk chunk, int stride)
    {
        int remainder = chunk.Size % stride;
        if (remainder != 0)
        {
            result.Diagnostics.Add(new FormatDiagnostic(
                "partial-record",
                $"{chunk.Id} has {remainder:N0} trailing byte(s) beyond its {stride:N0}-byte records.",
                chunk.PayloadOffset + chunk.Size - remainder));
        }
    }

    private static bool TryGetArray(
        ReadOnlySpan<byte> data,
        uint count,
        uint offset,
        int stride,
        out ReadOnlySpan<byte> values)
    {
        values = default;
        if (count == 0)
        {
            values = ReadOnlySpan<byte>.Empty;
            return true;
        }
        long byteCount = (long)count * stride;
        long end = (long)offset + byteCount;
        if (offset > int.MaxValue || byteCount > int.MaxValue || end > data.Length)
            return false;

        values = data.Slice((int)offset, (int)byteCount);
        return true;
    }

    private static bool TryGetBytes(
        ReadOnlySpan<byte> data,
        uint offset,
        uint count,
        out ReadOnlySpan<byte> values)
    {
        values = default;
        long end = (long)offset + count;
        if (offset > int.MaxValue || count > int.MaxValue || end > data.Length)
            return false;
        values = data.Slice((int)offset, (int)count);
        return true;
    }

    private static ReadOnlySpan<byte> ChunkPayload(ReadOnlySpan<byte> data, FormatChunk chunk) =>
        data.Slice(chunk.PayloadOffset, chunk.Size);

    private static ushort ReadUInt16(ReadOnlySpan<byte> data, int offset) =>
        BinaryPrimitives.ReadUInt16LittleEndian(data.Slice(offset, 2));

    private static uint ReadUInt32(ReadOnlySpan<byte> data, int offset) =>
        BinaryPrimitives.ReadUInt32LittleEndian(data.Slice(offset, 4));

    private static bool HasMagic(ReadOnlySpan<byte> data, ReadOnlySpan<byte> magic) =>
        data.Length >= magic.Length && data[..magic.Length].SequenceEqual(magic);

    private static string RemoveExtension(string logicalPath)
    {
        int slash = Math.Max(logicalPath.LastIndexOf('\\'), logicalPath.LastIndexOf('/'));
        int dot = logicalPath.LastIndexOf('.');
        return dot > slash ? logicalPath[..dot] : logicalPath;
    }

    private static string GetDirectory(string logicalPath)
    {
        string normalized = logicalPath.Replace('/', '\\');
        int slash = normalized.LastIndexOf('\\');
        return slash < 0 ? string.Empty : normalized[..slash];
    }

    private static string GetFileNameWithoutExtension(string logicalPath)
    {
        string normalized = logicalPath.Replace('/', '\\');
        int slash = normalized.LastIndexOf('\\');
        string filename = slash < 0 ? normalized : normalized[(slash + 1)..];
        int dot = filename.LastIndexOf('.');
        return dot > 0 ? filename[..dot] : filename;
    }

    private static string CombineLogical(string directory, string filename) =>
        directory.Length == 0 ? filename : $"{directory}\\{filename}";

    private static void AddInvalid(FormatParseResult result, string kind, string detail, long? offset = null) =>
        result.Diagnostics.Add(new FormatDiagnostic(kind, detail, offset));

    private static FormatParseResult Failed(string kind, string detail)
    {
        var result = new FormatParseResult();
        result.Diagnostics.Add(new FormatDiagnostic(kind, detail));
        return result;
    }

    private sealed class DependencyCollector
    {
        private readonly HashSet<(string Path, string Kind, bool Structural)> _seen = new();
        private readonly FormatParseResult _result;

        public DependencyCollector(FormatParseResult result)
        {
            _result = result;
        }

        public void Add(string requestedPath, string kind, string locator, bool structuralCompanion = false)
        {
            string normalized;
            try
            {
                normalized = LogicalPath.NormalizeReference(requestedPath);
            }
            catch (ArgumentException exception)
            {
                _result.Diagnostics.Add(new FormatDiagnostic(
                    "invalid-dependency-path", $"{locator}: {exception.Message}"));
                return;
            }

            var key = (normalized.ToUpperInvariant(), kind, structuralCompanion);
            if (!_seen.Add(key))
                return;

            _result.Dependencies.Add(new DependencyReference(
                normalized,
                kind,
                locator,
                EvidenceConfidence.Structural,
                structuralCompanion));
        }
    }
}
