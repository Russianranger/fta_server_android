namespace Dinklepack.RebuildClient.Dbc;

public sealed class DbcAnalyzer
{
    private static readonly IReadOnlyDictionary<string, int> SchemaFieldCounts =
        new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase)
    {
        ["Map"] = 66,
        ["LoadingScreens"] = 4,
        ["Item"] = 8,
        ["ItemDisplayInfo"] = 25,
        ["ItemVisuals"] = 6,
        ["ItemVisualEffects"] = 2,
        ["CreatureDisplayInfo"] = 16,
        ["CreatureDisplayInfoExtra"] = 21,
        ["CreatureModelData"] = 28,
        ["CreatureSoundData"] = 38,
        ["NPCSounds"] = 5,
        ["FootprintTextures"] = 2,
        ["GameObjectDisplayInfo"] = 19,
        ["GameObjectArtKit"] = 8,
        ["Spell"] = 234,
        ["SpellVisual"] = 32,
        ["SpellVisualKit"] = 38,
        ["SpellVisualEffectName"] = 7,
        ["SpellVisualKitModelAttach"] = 10,
        ["GroundEffectDoodad"] = 3,
        ["GroundEffectTexture"] = 11,
        ["ItemGroupSounds"] = 5,
        ["CharSections"] = 10,
        ["ChrRaces"] = 69,
        ["Light"] = 15,
        ["LightParams"] = 9,
        ["LightSkybox"] = 3,
        ["SoundEntries"] = 30,
        ["CinematicCamera"] = 7,
        ["CinematicSequences"] = 10,
        ["LiquidType"] = 45,
        ["SpellIcon"] = 2
    };

    private readonly string _dbcRoot;
    private readonly Dictionary<string, WdbcFile> _tables = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, Dictionary<uint, int>> _indices = new(StringComparer.OrdinalIgnoreCase);
    private readonly DbcRootResult _result = new();
    private readonly HashSet<(string Table, uint Id)> _visited = new();
    private Dictionary<uint, IReadOnlyList<uint>>? _spellVisualAttachEffects;

    public DbcAnalyzer(string dbcRoot)
    {
        _dbcRoot = Path.GetFullPath(dbcRoot);
    }

    public DbcRootResult Analyze(ProjectMapEvidence mapEvidence)
    {
        AnalyzeMaps(mapEvidence);
        AnalyzeBroadItems();
        AnalyzeBroadSpells();
        AnalyzeCharacterAppearance();
        AnalyzeBroadCreatureDisplays();
        AnalyzeBroadGameObjects();
        AnalyzeGroundEffectsFallback();
        AnalyzeLights(mapEvidence.StrongMapIds.Concat(mapEvidence.RootOnlyMapIds).ToHashSet());
        AnalyzeLiquidFallback();
        AnalyzeCinematicCameraFallback();
        return _result;
    }

    private void AnalyzeMaps(ProjectMapEvidence evidence)
    {
        WdbcFile table = Table("Map");
        Dictionary<uint, int> rows = Index("Map");
        foreach (uint mapId in evidence.StrongMapIds.Concat(evidence.RootOnlyMapIds).Order())
        {
            if (!rows.TryGetValue(mapId, out int row))
            {
                _result.Diagnostics.Add(new DbcDiagnostic("Map", "missing-id",
                    $"Authoritative project data establishes map {mapId}, but Map.dbc has no matching row."));
                continue;
            }

            string internalName = SafeString(table, row, 1);
            if (string.IsNullOrWhiteSpace(internalName))
            {
                _result.Diagnostics.Add(new DbcDiagnostic("Map", "invalid-path",
                    $"Map {mapId} has no internal directory name.", row, 1));
                continue;
            }

            string wdt = $"World\\Maps\\{internalName}\\{internalName}.wdt";
            IReadOnlyList<MapTile> tiles = evidence.TilesByMap.GetValueOrDefault(mapId) ?? [];
            IReadOnlyList<string> sources = evidence.SourcesByMap.GetValueOrDefault(mapId) ?? [];
            string mapDecision = evidence.StrongMapIds.Contains(mapId)
                ? "tile-backed authoritative map root"
                : "root-only conservative map root";
            _result.MapDecisions.Add(new MapDecision(mapId, internalName, sources, tiles, wdt, mapDecision));
            EvidenceConfidence confidence = evidence.StrongMapIds.Contains(mapId)
                ? EvidenceConfidence.Authoritative
                : EvidenceConfidence.Conservative;
            AddAsset(wdt, "map-wdt", $"Map.dbc map {mapId}", "Map.dbc", row, 1,
                confidence);

            uint loadingId = table.UInt32(row, 57);
            if (loadingId != 0)
                VisitLoadingScreen(loadingId, $"Map.dbc map {mapId}");
        }
    }

    private void VisitLoadingScreen(uint id, string parent)
    {
        if (!_visited.Add(("LoadingScreens", id)))
            return;
        if (!TryRow("LoadingScreens", id, parent, out WdbcFile? table, out int row))
            return;
        string path = SafeString(table, row, 2);
        if (string.IsNullOrEmpty(path))
            return;
        AddTexture(path, "loading-screen", parent, "LoadingScreens.dbc", row, 2);
        if (table.UInt32(row, 3) != 0 && path.EndsWith(".blp", StringComparison.OrdinalIgnoreCase))
            AddAsset(path[..^4] + "Wide.blp", "loading-screen-wide", parent, "LoadingScreens.dbc", row, 3,
                EvidenceConfidence.Conservative);
    }

    private void AnalyzeBroadItems()
    {
        WdbcFile items = Table("Item");
        for (int row = 0; row < items.RecordCount; ++row)
        {
            uint itemId = items.UInt32(row, 0);
            uint displayId = items.UInt32(row, 5);
            uint inventoryType = items.UInt32(row, 6);
            if (displayId != 0)
                VisitItemDisplay(displayId, inventoryType, $"Item.dbc item {itemId} (broad authoritative catalog)");
        }
        _result.Diagnostics.Add(new DbcDiagnostic("Item", "broad-catalog-fallback",
            "No provably complete used-item ID set is available, so every authoritative Item.dbc row " +
            "seeds its display chain."));
    }

    private void VisitItemDisplay(uint id, uint inventoryType, string parent)
    {
        if (!_visited.Add(("ItemDisplayInfo", id)))
            return;
        if (!TryRow("ItemDisplayInfo", id, parent, out WdbcFile? table, out int row))
            return;

        string[] models = [SafeString(table, row, 1), SafeString(table, row, 2)];
        string[] modelTextures = [SafeString(table, row, 3), SafeString(table, row, 4)];
        for (int side = 0; side < models.Length; ++side)
        {
            if (string.IsNullOrWhiteSpace(models[side]))
                continue;
            string modelRequest = BuildItemModelRequest(models[side], inventoryType);
            AddAsset(modelRequest, "dbc-item-model", parent, "ItemDisplayInfo.dbc", row, 1 + side,
                EvidenceConfidence.Authoritative);
            if (!string.IsNullOrWhiteSpace(modelTextures[side]))
            {
                string? directory = Path.GetDirectoryName(modelRequest)?.Replace('/', '\\');
                string texture = (string.IsNullOrEmpty(directory) ? string.Empty : directory + "\\") +
                                 EnsureSuffix(modelTextures[side], ".blp");
                AddAsset(texture, "dbc-item-model-texture", parent, "ItemDisplayInfo.dbc", row, 3 + side,
                    EvidenceConfidence.Structural);
            }
        }

        for (int field = 5; field <= 6; ++field)
        {
            string icon = SafeString(table, row, field);
            if (!string.IsNullOrWhiteSpace(icon))
                AddTexture(icon.Contains('\\') ? icon : $"Interface\\Icons\\{icon}", "dbc-item-icon", parent,
                    "ItemDisplayInfo.dbc", row, field);
        }

        string[] components =
        [
            "ArmUpperTexture", "ArmLowerTexture", "HandTexture", "TorsoUpperTexture",
            "TorsoLowerTexture", "LegUpperTexture", "LegLowerTexture", "FootTexture"
        ];
        for (int i = 0; i < components.Length; ++i)
        {
            string texture = SafeString(table, row, 15 + i);
            if (!string.IsNullOrWhiteSpace(texture))
                AddTexture($"Item\\TextureComponents\\{components[i]}\\{texture}", "dbc-item-component-texture",
                    parent, "ItemDisplayInfo.dbc", row, 15 + i);
        }

        uint spellVisualId = table.UInt32(row, 11);
        if (spellVisualId != 0)
            VisitSpellVisual(spellVisualId, parent);
        uint groupSoundId = table.UInt32(row, 12);
        if (groupSoundId != 0)
            VisitItemGroupSounds(groupSoundId, parent);
        uint itemVisualId = table.UInt32(row, 23);
        if (itemVisualId != 0)
            VisitItemVisual(itemVisualId, parent);
    }

    private void VisitItemGroupSounds(uint id, string parent)
    {
        if (!_visited.Add(("ItemGroupSounds", id)) ||
            !TryRow("ItemGroupSounds", id, parent, out WdbcFile table, out int row))
            return;
        for (int field = 1; field <= 4; ++field)
        {
            uint soundId = table.UInt32(row, field);
            if (soundId != 0)
                VisitSoundEntry(soundId, $"{parent} -> ItemGroupSounds {id}");
        }
    }

    private void VisitItemVisual(uint id, string parent)
    {
        if (!_visited.Add(("ItemVisuals", id)) || !TryRow("ItemVisuals", id, parent, out WdbcFile? table, out int row))
            return;
        for (int field = 1; field <= 5; ++field)
        {
            uint effectId = table.UInt32(row, field);
            if (effectId == 0 || !_visited.Add(("ItemVisualEffects", effectId)) ||
                !TryRow("ItemVisualEffects", effectId, parent, out WdbcFile? effects, out int effectRow))
                continue;
            string model = SafeString(effects, effectRow, 1);
            if (!string.IsNullOrWhiteSpace(model))
                AddAsset(model, "dbc-item-visual-effect", parent, "ItemVisualEffects.dbc", effectRow, 1,
                    EvidenceConfidence.Authoritative);
        }
    }

    private void AnalyzeBroadSpells()
    {
        WdbcFile spells = Table("Spell");
        for (int row = 0; row < spells.RecordCount; ++row)
        {
            uint spellId = spells.UInt32(row, 0);
            string parent = $"Spell.dbc spell {spellId} (broad authoritative catalog)";
            foreach (int field in new[] { 131, 132 })
            {
                uint visual = spells.UInt32(row, field);
                if (visual != 0)
                    VisitSpellVisual(visual, parent);
            }
            foreach (int field in new[] { 133, 134 })
            {
                uint icon = spells.UInt32(row, field);
                if (icon != 0)
                    VisitSpellIcon(icon, parent);
            }
        }
        _result.Diagnostics.Add(new DbcDiagnostic("Spell", "broad-catalog-fallback",
            "No provably complete used-spell ID set is available, so every authoritative Spell.dbc row " +
            "seeds its visual/icon chain."));
    }

    private void VisitSpellVisual(uint id, string parent)
    {
        if (!_visited.Add(("SpellVisual", id)) || !TryRow("SpellVisual", id, parent, out WdbcFile? table, out int row))
            return;
        foreach (int field in new[] { 1, 2, 3, 4, 5, 6, 14, 15, 22, 23, 24, 25 })
        {
            uint kit = table.UInt32(row, field);
            if (kit != 0)
                VisitSpellVisualKit(kit, $"{parent} -> SpellVisual {id}");
        }
        uint effect = table.UInt32(row, 8);
        if (effect != 0)
            VisitSpellVisualEffect(effect, $"{parent} -> SpellVisual {id}");
        foreach (int field in new[] { 11, 12 })
        {
            uint soundId = table.UInt32(row, field);
            if (soundId != 0)
                VisitSoundEntry(soundId, $"{parent} -> SpellVisual {id}");
        }
    }

    private void VisitSpellVisualKit(uint id, string parent)
    {
        if (!_visited.Add(("SpellVisualKit", id)) ||
            !TryRow("SpellVisualKit", id, parent, out WdbcFile? table, out int row))
            return;
        for (int field = 3; field <= 14; ++field)
        {
            uint effect = table.UInt32(row, field);
            if (effect != 0)
                VisitSpellVisualEffect(effect, $"{parent} -> kit {id}");
        }

        uint soundId = table.UInt32(row, 15);
        if (soundId != 0)
            VisitSoundEntry(soundId, $"{parent} -> kit {id}");

        if (SpellVisualAttachEffects().TryGetValue(id, out IReadOnlyList<uint>? attachedEffects))
        {
            foreach (uint effect in attachedEffects)
                VisitSpellVisualEffect(effect, $"{parent} -> kit {id} model attach");
        }
    }

    private Dictionary<uint, IReadOnlyList<uint>> SpellVisualAttachEffects()
    {
        if (_spellVisualAttachEffects is not null)
            return _spellVisualAttachEffects;

        WdbcFile table = Table("SpellVisualKitModelAttach");
        var mutable = new Dictionary<uint, List<uint>>();
        for (int row = 0; row < table.RecordCount; ++row)
        {
            uint kitId = table.UInt32(row, 1);
            uint effectId = table.UInt32(row, 2);
            if (kitId == 0 || effectId == 0)
                continue;
            if (!mutable.TryGetValue(kitId, out List<uint>? values))
                mutable.Add(kitId, values = []);
            values.Add(effectId);
        }

        _spellVisualAttachEffects = mutable.ToDictionary(
            pair => pair.Key,
            pair => (IReadOnlyList<uint>)pair.Value.Distinct().Order().ToArray());
        return _spellVisualAttachEffects;
    }

    private void VisitSpellVisualEffect(uint id, string parent)
    {
        if (!_visited.Add(("SpellVisualEffectName", id)) ||
            !TryRow("SpellVisualEffectName", id, parent, out WdbcFile? table, out int row))
            return;
        string model = SafeString(table, row, 2);
        if (!string.IsNullOrWhiteSpace(model))
            AddAsset(model, "dbc-spell-visual-effect", parent, "SpellVisualEffectName.dbc", row, 2,
                EvidenceConfidence.Authoritative);
    }

    private void VisitSpellIcon(uint id, string parent)
    {
        if (!_visited.Add(("SpellIcon", id)) || !TryRow("SpellIcon", id, parent, out WdbcFile? table, out int row))
            return;
        string icon = SafeString(table, row, 1);
        if (string.IsNullOrWhiteSpace(icon) || icon.EndsWith(".txt", StringComparison.OrdinalIgnoreCase))
            return;
        AddTexture(icon.Contains('\\') ? icon : $"Interface\\Icons\\{icon}", "dbc-spell-icon", parent,
            "SpellIcon.dbc", row, 1);
    }

    private void AnalyzeCharacterAppearance()
    {
        WdbcFile races = Table("ChrRaces");
        var playableRaceIds = new HashSet<uint>();
        for (int row = 0; row < races.RecordCount; ++row)
        {
            uint id = races.UInt32(row, 0);
            int flags = races.Int32(row, 1);
            // AzerothCore's CHRRACES_FLAGS_NOT_PLAYABLE is bit 0.  The playable
            // WotLK races therefore have this bit clear (not set).
            if ((flags & 0x1) != 0)
                continue;
            playableRaceIds.Add(id);
            foreach (int field in new[] { 3, 10 })
            {
                uint soundId = races.UInt32(row, field);
                if (soundId != 0)
                    VisitSoundEntry(soundId, $"ChrRaces.dbc playable race {id}");
            }
            foreach (int field in new[] { 4, 5 })
            {
                uint display = races.UInt32(row, field);
                if (display != 0)
                    VisitCreatureDisplay(display, $"ChrRaces.dbc playable race {id}");
            }
            uint cinematicId = races.UInt32(row, 12);
            if (cinematicId != 0)
                VisitCinematicSequence(cinematicId, $"ChrRaces.dbc playable race {id}");
        }

        WdbcFile sections = Table("CharSections");
        for (int row = 0; row < sections.RecordCount; ++row)
        {
            if (!playableRaceIds.Contains(sections.UInt32(row, 1)))
                continue;
            for (int field = 4; field <= 6; ++field)
            {
                string texture = SafeString(sections, row, field);
                if (!string.IsNullOrWhiteSpace(texture))
                    AddTexture(texture, "dbc-character-section", $"playable race {sections.UInt32(row, 1)}",
                        "CharSections.dbc", row, field);
            }
        }
    }

    private void VisitCreatureDisplay(uint id, string parent)
    {
        if (!TryRow("CreatureDisplayInfo", id, parent, out WdbcFile? display, out int row))
            return;
        uint modelId = display.UInt32(row, 1);
        if (!TryRow("CreatureModelData", modelId, parent, out WdbcFile? models, out int modelRow))
            return;
        string model = SafeString(models, modelRow, 2);
        if (string.IsNullOrWhiteSpace(model))
            return;

        if (_visited.Add(("CreatureDisplayInfo", id)))
        {
            AddAsset(model, "dbc-creature-model", parent, "CreatureModelData.dbc", modelRow, 2,
                EvidenceConfidence.Authoritative);
            VisitCreatureDisplayDetails(display, row, models, modelRow, model, id, parent);
            return;
        }

        // A display may be reached first through a broad catalog and later as a
        // playable race. Re-emit only its direct model with the stronger root so
        // provenance retains the authoritative playable-race chain.
        AddAsset(model, "dbc-creature-model", parent, "CreatureModelData.dbc", modelRow, 2,
            EvidenceConfidence.Authoritative);
    }

    private void VisitCreatureDisplayDetails(WdbcFile display, int row, WdbcFile models, int modelRow,
        string model, uint id, string parent)
    {
        uint displaySound = display.UInt32(row, 2);
        if (displaySound != 0)
            VisitCreatureSoundData(displaySound, parent);
        uint modelSound = models.UInt32(modelRow, 13);
        if (modelSound != 0)
            VisitCreatureSoundData(modelSound, parent);
        uint footprintId = models.UInt32(modelRow, 6);
        if (footprintId != 0 && TryRow("FootprintTextures", footprintId, parent,
                out WdbcFile footprintTable, out int footprintRow))
        {
            string footprint = SafeString(footprintTable, footprintRow, 1);
            if (!string.IsNullOrWhiteSpace(footprint))
                AddTexture(footprint, "dbc-creature-footprint", parent,
                    "FootprintTextures.dbc", footprintRow, 1, EvidenceConfidence.Conservative);
        }
        string? directory = Path.GetDirectoryName(LogicalPath.NormalizeReference(model))?.Replace('/', '\\');
        for (int field = 6; field <= 8; ++field)
        {
            string texture = SafeString(display, row, field);
            if (!string.IsNullOrWhiteSpace(texture))
                AddTexture($"{directory}\\{texture}", "dbc-creature-texture", parent,
                    "CreatureDisplayInfo.dbc", row, field);
        }
        string portrait = SafeString(display, row, 9);
        if (!string.IsNullOrWhiteSpace(portrait))
            AddTexture(portrait.Contains('\\') ? portrait : $"Interface\\Icons\\{portrait}",
                "dbc-creature-portrait", parent, "CreatureDisplayInfo.dbc", row, 9);

        uint npcSound = display.UInt32(row, 12);
        if (npcSound != 0)
            VisitNpcSounds(npcSound, parent);

        uint extraId = display.UInt32(row, 3);
        if (extraId != 0 && TryRow("CreatureDisplayInfoExtra", extraId, parent,
                out WdbcFile extraTable, out int extraRow))
        {
            for (int field = 8; field <= 18; ++field)
            {
                uint itemDisplayId = extraTable.UInt32(extraRow, field);
                if (itemDisplayId != 0)
                    VisitItemDisplay(itemDisplayId, 0, $"{parent} -> CreatureDisplayInfoExtra {extraId}");
            }
            string bakeName = SafeString(extraTable, extraRow, 20);
            if (!string.IsNullOrWhiteSpace(bakeName))
                AddTexture($"Textures\\BakedNpcTextures\\{bakeName}", "dbc-baked-npc-texture", parent,
                    "CreatureDisplayInfoExtra.dbc", extraRow, 20, EvidenceConfidence.Conservative);
        }
    }

    private void AnalyzeBroadCreatureDisplays()
    {
        WdbcFile table = Table("CreatureDisplayInfo");
        for (int row = 0; row < table.RecordCount; ++row)
            VisitCreatureDisplay(table.UInt32(row, 0), "CreatureDisplayInfo.dbc broad authoritative catalog");
        _result.Diagnostics.Add(new DbcDiagnostic("CreatureDisplayInfo", "broad-catalog-fallback",
            "No provably complete server-used creature display set is available; all authoritative display rows " +
            "are retained conservatively."));
    }

    private void VisitCreatureSoundData(uint id, string parent)
    {
        if (!_visited.Add(("CreatureSoundData", id)) ||
            !TryRow("CreatureSoundData", id, parent, out WdbcFile table, out int row))
            return;

        for (int field = 1; field <= 22; ++field)
            VisitSoundCell(table, row, field, $"{parent} -> CreatureSoundData {id}");
        VisitNpcSounds(table.UInt32(row, 23), $"{parent} -> CreatureSoundData {id}");
        VisitSoundCell(table, row, 24, $"{parent} -> CreatureSoundData {id}");
        for (int field = 26; field <= 30; ++field)
            VisitSoundCell(table, row, field, $"{parent} -> CreatureSoundData {id}");
        for (int field = 33; field <= 36; ++field)
            VisitSoundCell(table, row, field, $"{parent} -> CreatureSoundData {id}");
        uint petId = table.UInt32(row, 37);
        if (petId != 0)
            VisitCreatureSoundData(petId, $"{parent} -> CreatureSoundData {id} pet");
    }

    private void VisitNpcSounds(uint id, string parent)
    {
        if (id == 0 || !_visited.Add(("NPCSounds", id)) ||
            !TryRow("NPCSounds", id, parent, out WdbcFile table, out int row))
            return;
        for (int field = 1; field <= 4; ++field)
            VisitSoundCell(table, row, field, $"{parent} -> NPCSounds {id}");
    }

    private void AnalyzeBroadGameObjects()
    {
        WdbcFile displays = Table("GameObjectDisplayInfo");
        for (int row = 0; row < displays.RecordCount; ++row)
        {
            uint id = displays.UInt32(row, 0);
            string parent = $"GameObjectDisplayInfo.dbc {id} broad authoritative catalog";
            string model = SafeString(displays, row, 1);
            if (!string.IsNullOrWhiteSpace(model))
                AddAsset(model, "dbc-gameobject-model", parent,
                    "GameObjectDisplayInfo.dbc", row, 1, EvidenceConfidence.Conservative);
            for (int field = 2; field <= 11; ++field)
                VisitSoundCell(displays, row, field, parent);
        }

        WdbcFile artKits = Table("GameObjectArtKit");
        for (int row = 0; row < artKits.RecordCount; ++row)
        {
            uint id = artKits.UInt32(row, 0);
            string parent = $"GameObjectArtKit.dbc {id} small conservative catalog";
            for (int field = 1; field <= 3; ++field)
            {
                string texture = SafeString(artKits, row, field);
                if (string.IsNullOrWhiteSpace(texture))
                    continue;
                if (texture.Contains('\\') || texture.Contains('/'))
                    AddTexture(texture, "dbc-gameobject-art-texture", parent,
                        "GameObjectArtKit.dbc", row, field, EvidenceConfidence.Conservative);
                else
                    _result.Diagnostics.Add(new DbcDiagnostic(
                        "GameObjectArtKit",
                        "unresolved-bare-texture",
                        $"Art kit {id} has bare texture '{texture}'; unrestricted basename guessing is disabled.",
                        row,
                        field));
            }
            for (int field = 4; field <= 7; ++field)
            {
                string model = SafeString(artKits, row, field);
                if (!string.IsNullOrWhiteSpace(model))
                    AddAsset(model, "dbc-gameobject-art-model", parent,
                        "GameObjectArtKit.dbc", row, field, EvidenceConfidence.Conservative);
            }
        }

        _result.Diagnostics.Add(new DbcDiagnostic("GameObjectDisplayInfo", "broad-catalog-fallback",
            "No provably complete server-used game-object display set is available; all authoritative display " +
            "rows are retained conservatively."));
    }

    private void AnalyzeGroundEffectsFallback()
    {
        WdbcFile textures = Table("GroundEffectTexture");
        for (int row = 0; row < textures.RecordCount; ++row)
        {
            uint textureId = textures.UInt32(row, 0);
            for (int field = 1; field <= 4; ++field)
            {
                uint doodadId = textures.UInt32(row, field);
                if (doodadId != 0)
                    VisitGroundEffectDoodad(doodadId, $"GroundEffectTexture.dbc {textureId}");
            }
        }
        _result.Diagnostics.Add(new DbcDiagnostic("GroundEffectTexture", "conservative-all-records",
            "The warehouse has no ADTs from which to derive used ground-effect IDs; all authoritative " +
            "ground-effect rows seed their doodads."));
    }

    private void VisitGroundEffectDoodad(uint id, string parent)
    {
        if (!_visited.Add(("GroundEffectDoodad", id)) ||
            !TryRow("GroundEffectDoodad", id, parent, out WdbcFile table, out int row))
            return;
        string path = SafeString(table, row, 1);
        if (!string.IsNullOrWhiteSpace(path))
            AddAsset($"World\\NoDXT\\Detail\\{path}", "dbc-ground-effect-doodad", parent,
                "GroundEffectDoodad.dbc", row, 1, EvidenceConfidence.Conservative);
    }

    private void AnalyzeLights(HashSet<uint> activeMaps)
    {
        WdbcFile light = Table("Light");
        for (int row = 0; row < light.RecordCount; ++row)
        {
            uint mapId = light.UInt32(row, 1);
            if (!activeMaps.Contains(mapId))
                continue;
            for (int field = 7; field <= 14; ++field)
            {
                uint param = light.UInt32(row, field);
                if (param != 0)
                    VisitLightParams(param, $"Light.dbc active map {mapId}");
            }
        }
    }

    private void VisitLightParams(uint id, string parent)
    {
        if (!_visited.Add(("LightParams", id)) || !TryRow("LightParams", id, parent, out WdbcFile? table, out int row))
            return;
        uint skybox = table.UInt32(row, 2);
        if (skybox == 0 || !_visited.Add(("LightSkybox", skybox)) ||
            !TryRow("LightSkybox", skybox, parent, out WdbcFile? boxes, out int boxRow))
            return;
        string path = SafeString(boxes, boxRow, 1);
        if (!string.IsNullOrWhiteSpace(path))
            AddAsset(path, "dbc-light-skybox", parent, "LightSkybox.dbc", boxRow, 1,
                EvidenceConfidence.Authoritative);
    }

    private void AnalyzeLiquidFallback()
    {
        WdbcFile table = Table("LiquidType");
        for (int row = 0; row < table.RecordCount; ++row)
        {
            uint id = table.UInt32(row, 0);
            VisitSoundCell(table, row, 4, $"LiquidType.dbc {id} conservative fallback");
            for (int field = 15; field <= 20; ++field)
            {
                string texture = SafeString(table, row, field);
                if (string.IsNullOrWhiteSpace(texture) ||
                    texture.StartsWith("procedural", StringComparison.OrdinalIgnoreCase))
                    continue;
                if (texture.Contains("%d", StringComparison.Ordinal))
                {
                    _result.AssetRequests.Add(new ResolutionRequest(texture, "dbc-liquid-texture-template",
                        $"LiquidType.dbc {id} conservative fallback", $"LiquidType.dbc row {row} field {field}",
                        EvidenceConfidence.Conservative, AllowUniqueBasenameFallback: false));
                }
                else
                {
                    AddTexture(texture, "dbc-liquid-texture", $"LiquidType.dbc {id} conservative fallback",
                        "LiquidType.dbc", row, field, EvidenceConfidence.Conservative);
                }
            }
        }
        _result.Diagnostics.Add(new DbcDiagnostic("LiquidType", "conservative-all-records",
            "The warehouse has no ADTs from which to derive used liquid IDs; all LiquidType texture rows are " +
            "a small conservative fallback."));
    }

    private void AnalyzeCinematicCameraFallback()
    {
        WdbcFile table = Table("CinematicCamera");
        for (int row = 0; row < table.RecordCount; ++row)
        {
            uint id = table.UInt32(row, 0);
            if (!_visited.Add(("CinematicCamera", id)))
                continue;
            string path = SafeString(table, row, 1);
            if (!string.IsNullOrWhiteSpace(path))
                AddAsset(path, "dbc-cinematic-camera", "small conservative all-camera fallback",
                    "CinematicCamera.dbc", row, 1, EvidenceConfidence.Conservative);
            VisitSoundCell(table, row, 2, $"CinematicCamera.dbc {id} conservative fallback");
        }
    }

    private void VisitCinematicSequence(uint id, string parent)
    {
        if (!_visited.Add(("CinematicSequences", id)) ||
            !TryRow("CinematicSequences", id, parent, out WdbcFile table, out int row))
            return;
        VisitSoundCell(table, row, 1, $"{parent} -> CinematicSequences {id}");
        WdbcFile cameras = Table("CinematicCamera");
        Dictionary<uint, int> cameraRows = Index("CinematicCamera");
        for (int field = 2; field <= 9; ++field)
        {
            uint cameraId = table.UInt32(row, field);
            if (cameraId == 0 || !cameraRows.TryGetValue(cameraId, out int cameraRow))
                continue;
            string path = SafeString(cameras, cameraRow, 1);
            if (!string.IsNullOrWhiteSpace(path))
                AddAsset(path, "dbc-cinematic-camera", $"{parent} -> CinematicSequences {id}",
                    "CinematicCamera.dbc", cameraRow, 1, EvidenceConfidence.Authoritative);
            VisitSoundCell(cameras, cameraRow, 2, $"{parent} -> CinematicSequences {id} camera {cameraId}");
        }
    }

    private void VisitSoundCell(WdbcFile table, int row, int field, string parent)
    {
        uint id = table.UInt32(row, field);
        if (id != 0)
            VisitSoundEntry(id, parent);
    }

    private void VisitSoundEntry(uint id, string parent)
    {
        if (!_visited.Add(("SoundEntries", id)) ||
            !TryRow("SoundEntries", id, parent, out WdbcFile table, out int row))
            return;

        string directory = SafeString(table, row, 23).Trim('\\', '/');
        for (int field = 3; field <= 12; ++field)
        {
            string file = SafeString(table, row, field).TrimStart('\\', '/');
            if (string.IsNullOrWhiteSpace(file))
                continue;
            string path = string.IsNullOrWhiteSpace(directory) ? file : $"{directory}\\{file}";
            AddAsset(path, "dbc-sound", $"{parent} -> SoundEntries {id}",
                "SoundEntries.dbc", row, field, EvidenceConfidence.Authoritative);
        }
    }

    private WdbcFile Table(string name)
    {
        if (_tables.TryGetValue(name, out WdbcFile? value))
            return value;
        string path = Path.Combine(_dbcRoot, name + ".dbc");
        value = WdbcFile.Load(path, SchemaFieldCounts[name]);
        _tables.Add(name, value);
        return value;
    }

    private Dictionary<uint, int> Index(string name)
    {
        if (!_indices.TryGetValue(name, out Dictionary<uint, int>? value))
            _indices.Add(name, value = Table(name).IndexById());
        return value;
    }

    private bool TryRow(string tableName, uint id, string parent, out WdbcFile table, out int row)
    {
        table = Table(tableName);
        if (Index(tableName).TryGetValue(id, out row))
            return true;
        _result.Diagnostics.Add(new DbcDiagnostic(tableName, "missing-id",
            $"{parent} references missing {tableName} ID {id}."));
        return false;
    }

    private string SafeString(WdbcFile table, int row, int field)
    {
        try
        {
            string value = table.String(row, field);
            string trimmed = value.TrimEnd();
            if (!trimmed.Equals(value, StringComparison.Ordinal))
                _result.Diagnostics.Add(new DbcDiagnostic(Path.GetFileNameWithoutExtension(table.Path), "trimmed-path",
                    "Trailing whitespace/control characters were removed from an asset field.", row, field));
            return trimmed;
        }
        catch (InvalidDataException ex)
        {
            _result.Diagnostics.Add(new DbcDiagnostic(Path.GetFileNameWithoutExtension(table.Path), "invalid-string",
                ex.Message, row, field));
            return string.Empty;
        }
    }

    private void AddTexture(string value, string kind, string reason, string table, int row, int field,
        EvidenceConfidence confidence = EvidenceConfidence.Authoritative)
    {
        string path = Path.HasExtension(value) ? value : value + ".blp";
        AddAsset(path, kind, reason, table, row, field, confidence);
    }

    private void AddAsset(string value, string kind, string reason, string table, int row, int field,
        EvidenceConfidence confidence)
    {
        if (value.Contains("<empty>", StringComparison.OrdinalIgnoreCase))
        {
            _result.Diagnostics.Add(new DbcDiagnostic(table, "invalid-sentinel-path", value, row, field));
            return;
        }
        _result.AssetRequests.Add(new ResolutionRequest(value, kind, reason,
            $"{table} row {row} field {field}", confidence));
    }

    private static string EnsureSuffix(string value, string suffix) =>
        Path.HasExtension(value) ? value : value + suffix;

    private static string BuildItemModelRequest(string model, uint inventoryType)
    {
        if (model.Contains('\\') || model.Contains('/'))
            return model;
        if (inventoryType == 0)
            return model;
        string component = inventoryType switch
        {
            1 => "Head",
            3 => "Shoulder",
            14 => "Shield",
            16 => "Cape",
            24 => "Ammo",
            _ => "Weapon"
        };
        return $"Item\\ObjectComponents\\{component}\\{model}";
    }
}
