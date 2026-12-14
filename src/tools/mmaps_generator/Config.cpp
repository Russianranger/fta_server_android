/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "Config.h"
#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <initializer_list>
#include <iostream>
#include <limits>
#include <memory>
#include <fkYAML/node.hpp>
#include "PathCommon.h"
#include "TerrainBuilder.h"

namespace MMAP
{
    namespace
    {
        bool ConfigError(std::string_view scope, std::string const& message)
        {
            std::cerr << "Invalid mmap config at " << scope << ": " << message << '\n';
            return false;
        }

        bool ValidateKnownKeys(fkyaml::node const& node, std::initializer_list<std::string_view> allowedKeys,
                               std::string_view scope)
        {
            if (!node.is_mapping())
                return ConfigError(scope, "expected a mapping");

            for (auto const& entry : node.as_map())
            {
                if (!entry.first.is_string())
                    return ConfigError(scope, "all keys must be strings");

                std::string const& key = entry.first.as_str();
                if (std::find(allowedKeys.begin(), allowedKeys.end(), key) == allowedKeys.end())
                    return ConfigError(scope, "unknown key '" + key + "'");
            }

            return true;
        }

        bool ParseUInt32(std::string_view value, uint32& result)
        {
            if (value.empty())
                return false;

            auto const parseResult = std::from_chars(value.data(), value.data() + value.size(), result);
            return parseResult.ec == std::errc{} && parseResult.ptr == value.data() + value.size();
        }

        bool ParseTileKey(std::string_view value, uint32& tileX, uint32& tileY)
        {
            std::size_t const comma = value.find(',');
            if (comma == std::string_view::npos || comma == 0 || comma + 1 == value.size() ||
                value.find(',', comma + 1) != std::string_view::npos)
                return false;

            return ParseUInt32(value.substr(0, comma), tileX) && ParseUInt32(value.substr(comma + 1), tileY) &&
                   tileX < MAX_NUMBER_OF_GRIDS && tileY < MAX_NUMBER_OF_GRIDS;
        }

        bool IsPositiveFinite(float value)
        {
            return std::isfinite(value) && value > 0.0f;
        }
    }

    float ComputeBaseUnitDim(int vertexPerMapEdge)
    {
        return GRID_SIZE / static_cast<float>(vertexPerMapEdge);
    }

    std::pair<uint32, uint32> MakeTileKey(uint32 x, uint32 y)
    {
        return {x, y};
    }

    bool isCurrentDirectory(std::string const& pathStr) {
        try {
            const std::filesystem::path givenPath = std::filesystem::canonical(std::filesystem::absolute(pathStr));
            const std::filesystem::path currentPath = std::filesystem::canonical(std::filesystem::current_path());
            return givenPath == currentPath;
        } catch (std::filesystem::filesystem_error const& e) {
            std::cerr << "Filesystem error: " << e.what() << "\n";
            return false;
        }
    }

    MmapTileRecastConfig ResolvedMeshConfig::toMMAPTileRecastConfig() const {
        MmapTileRecastConfig config;
        config.walkableSlopeAngle = walkableSlopeAngle;
        config.walkableHeight = walkableHeight;
        config.walkableClimb = walkableClimb;
        config.walkableRadius = walkableRadius;
        config.maxSimplificationError = maxSimplificationError;
        config.cellSizeHorizontal = cellSizeHorizontal;
        config.cellSizeVertical = cellSizeVertical;
        config.baseUnitDim = baseUnitDim;
        config.vertexPerMapEdge = vertexPerMapEdge;
        config.vertexPerTileEdge = vertexPerTileEdge;
        config.tilesPerMapEdge = tilesPerMapEdge;
        return config;
    }

    std::optional<Config> Config::FromFile(std::string_view configFile) {
        Config config;
        if (!config.LoadConfig(configFile))
            return std::nullopt;

        return config;
    }

    Config::Config()
    {
    }

    ResolvedMeshConfig Config::GetConfigForTile(uint32 mapID, uint32 tileX, uint32 tileY) const
    {
        MapOverride const* mapOverride = nullptr;
        TileOverride const* tileOverride = nullptr;

        // Lookup map and tile overrides
        if (auto mapIt = _maps.find(mapID); mapIt != _maps.end())
        {
            mapOverride = &mapIt->second;

            auto tileIt = mapOverride->tileOverrides.find(MakeTileKey(tileX, tileY));
            if (tileIt != mapOverride->tileOverrides.end())
                tileOverride = &tileIt->second;
        }

        // Helper lambdas to resolve values in order: tile -> map -> global
        auto resolveFloat = [&](auto TileField, auto MapField, float GlobalValue) -> float {
            if (tileOverride && TileField(tileOverride)) return *TileField(tileOverride);
            if (mapOverride && MapField(mapOverride)) return *MapField(mapOverride);
            return GlobalValue;
        };

        auto resolveInt = [&](auto TileField, auto MapField, int GlobalValue) -> int {
            if (tileOverride && TileField(tileOverride)) return *TileField(tileOverride);
            if (mapOverride && MapField(mapOverride)) return *MapField(mapOverride);
            return GlobalValue;
        };

        // Resolve vertex settings
        int vertexPerMap = resolveInt(
            [](TileOverride const*) { return std::optional<int>{}; },
            [](MapOverride const* m) { return m->vertexPerMapEdge; },
            _global.vertexPerMapEdge
        );

        int vertexPerTile = resolveInt(
            [](TileOverride const*) { return std::optional<int>{}; },
            [](MapOverride const* m) { return m->vertexPerTileEdge; },
            _global.vertexPerTileEdge
        );

        ResolvedMeshConfig config;
        config.walkableSlopeAngle = resolveFloat(
            [](TileOverride const* t) { return t->walkableSlopeAngle; },
            [](MapOverride const* m) { return m->walkableSlopeAngle; },
            _global.walkableSlopeAngle
        );

        config.walkableRadius = resolveInt(
            [](TileOverride const* t) { return t->walkableRadius; },
            [](MapOverride const* m) { return m->walkableRadius; },
            _global.walkableRadius
        );

        config.walkableHeight = resolveInt(
            [](TileOverride const* t) { return t->walkableHeight; },
            [](MapOverride const* m) { return m->walkableHeight; },
            _global.walkableHeight
        );

        config.walkableClimb = resolveInt(
            [](TileOverride const* t) { return t->walkableClimb; },
            [](MapOverride const* m) { return m->walkableClimb; },
            _global.walkableClimb
        );

        config.vertexPerMapEdge = vertexPerMap;
        config.vertexPerTileEdge = vertexPerTile;
        config.baseUnitDim = ComputeBaseUnitDim(vertexPerMap);
        config.tilesPerMapEdge = vertexPerMap / vertexPerTile;
        config.maxSimplificationError = resolveFloat(
            [](TileOverride const* t) { return t->maxSimplificationError; },
            [](MapOverride const* m) { return m->maxSimplificationError; },
            _global.maxSimplificationError
        );
        config.cellSizeHorizontal = config.baseUnitDim;
        config.cellSizeVertical = config.baseUnitDim;

        if (mapOverride && mapOverride->cellSizeHorizontal.has_value())
            config.cellSizeHorizontal = *mapOverride->cellSizeHorizontal;

        if (mapOverride && mapOverride->cellSizeVertical.has_value())
            config.cellSizeVertical = *mapOverride->cellSizeVertical;

        return config;
    }

    bool Config::Validate() const
    {
        constexpr int MaxSerializedAgentValue = std::numeric_limits<uint8>::max();

        auto validateDimensions = [](int vertexPerMapEdge, int vertexPerTileEdge,
                                     std::string const& scope) -> bool
        {
            if (vertexPerMapEdge <= 0)
                return ConfigError(scope, "verticesPerMapEdge must be positive");
            if (vertexPerTileEdge <= 0)
                return ConfigError(scope, "verticesPerTileEdge must be positive");
            if (vertexPerMapEdge % vertexPerTileEdge != 0)
            {
                return ConfigError(scope, "verticesPerMapEdge (" + std::to_string(vertexPerMapEdge) +
                    ") must be divisible by verticesPerTileEdge (" + std::to_string(vertexPerTileEdge) + ")");
            }

            return true;
        };

        auto validateAgentSettings = [=](float slope, int radius, int height, int climb, float simplificationError,
                                          std::string const& scope) -> bool
        {
            if (!std::isfinite(slope) || slope < 0.0f || slope > 90.0f)
                return ConfigError(scope, "walkableSlopeAngle must be finite and between 0 and 90");
            if (radius < 0 || radius > MaxSerializedAgentValue)
                return ConfigError(scope, "walkableRadius must fit in an unsigned 8-bit value");
            if (height <= 0 || height > MaxSerializedAgentValue)
                return ConfigError(scope, "walkableHeight must be between 1 and 255");
            if (climb < 0 || climb > MaxSerializedAgentValue)
                return ConfigError(scope, "walkableClimb must fit in an unsigned 8-bit value");
            if (climb > height)
                return ConfigError(scope, "walkableClimb must not exceed walkableHeight");
            if (!IsPositiveFinite(simplificationError))
                return ConfigError(scope, "maxSimplificationError must be finite and positive");

            return true;
        };

        std::string const globalScope = "mmapsConfig.meshSettings";
        if (!validateDimensions(_global.vertexPerMapEdge, _global.vertexPerTileEdge, globalScope) ||
            !validateAgentSettings(_global.walkableSlopeAngle, _global.walkableRadius, _global.walkableHeight,
                _global.walkableClimb, _global.maxSimplificationError, globalScope))
            return false;

        for (auto const& [mapId, mapOverride] : _maps)
        {
            std::string const mapScope = globalScope + ".mapsOverrides." + std::to_string(mapId);
            int const vertexPerMapEdge = mapOverride.vertexPerMapEdge.value_or(_global.vertexPerMapEdge);
            int const vertexPerTileEdge = mapOverride.vertexPerTileEdge.value_or(_global.vertexPerTileEdge);
            if (!validateDimensions(vertexPerMapEdge, vertexPerTileEdge, mapScope))
                return false;

            float const slope = mapOverride.walkableSlopeAngle.value_or(_global.walkableSlopeAngle);
            int const radius = mapOverride.walkableRadius.value_or(_global.walkableRadius);
            int const height = mapOverride.walkableHeight.value_or(_global.walkableHeight);
            int const climb = mapOverride.walkableClimb.value_or(_global.walkableClimb);
            float const simplificationError =
                mapOverride.maxSimplificationError.value_or(_global.maxSimplificationError);
            if (!validateAgentSettings(slope, radius, height, climb, simplificationError, mapScope))
                return false;

            if (mapOverride.cellSizeHorizontal)
            {
                float const cellSize = *mapOverride.cellSizeHorizontal;
                if (!IsPositiveFinite(cellSize))
                    return ConfigError(mapScope, "cellSizeHorizontal must be finite and positive");

                float const expectedCellSize = ComputeBaseUnitDim(vertexPerMapEdge);
                float const tolerance = std::numeric_limits<float>::epsilon() *
                    std::max(1.0f, std::fabs(expectedCellSize)) * 8.0f;
                if (std::fabs(cellSize - expectedCellSize) > tolerance)
                {
                    return ConfigError(mapScope, "cellSizeHorizontal must equal GRID_SIZE / verticesPerMapEdge (" +
                        std::to_string(expectedCellSize) + ") to preserve complete map coverage");
                }
            }

            if (mapOverride.cellSizeVertical && !IsPositiveFinite(*mapOverride.cellSizeVertical))
                return ConfigError(mapScope, "cellSizeVertical must be finite and positive");

            for (auto const& [tileKey, tileOverride] : mapOverride.tileOverrides)
            {
                std::string const tileScope = mapScope + ".tilesOverrides." +
                    std::to_string(tileKey.first) + "," + std::to_string(tileKey.second);
                float const tileSlope = tileOverride.walkableSlopeAngle.value_or(slope);
                int const tileRadius = tileOverride.walkableRadius.value_or(radius);
                int const tileHeight = tileOverride.walkableHeight.value_or(height);
                int const tileClimb = tileOverride.walkableClimb.value_or(climb);
                float const tileSimplificationError =
                    tileOverride.maxSimplificationError.value_or(simplificationError);
                if (!validateAgentSettings(tileSlope, tileRadius, tileHeight, tileClimb,
                        tileSimplificationError, tileScope))
                    return false;
            }
        }

        return true;
    }

    bool Config::LoadConfig(std::string_view configFile)
    {
        std::string const configPath(configFile);
        std::unique_ptr<FILE, decltype(&std::fclose)> file(std::fopen(configPath.c_str(), "r"), &std::fclose);
        if (!file)
        {
            std::cerr << "Unable to open mmap config '" << configPath << "'\n";
            return false;
        }

        std::string parseScope = "root";
        try
        {
            fkyaml::node root = fkyaml::node::deserialize(file.get());
            if (!ValidateKnownKeys(root, {"mmapsConfig"}, "root"))
                return false;
            if (!root.contains("mmapsConfig"))
                return ConfigError("root", "missing required key 'mmapsConfig'");

            fkyaml::node mmapsNode = root["mmapsConfig"];
            parseScope = "mmapsConfig";
            if (!ValidateKnownKeys(mmapsNode,
                                   {"skipLiquid", "skipContinents", "skipJunkMaps", "skipBattlegrounds", "dataDir",
                                    "offmeshConnections", "meshSettings", "debugOutput"},
                                   "mmapsConfig"))
                return false;

            auto tryFloat = [](fkyaml::node const& n, char const* key, float& out)
            {
                if (n.contains(key))
                    out = n[key].get_value<float>();
            };
            auto tryInt = [](fkyaml::node const& n, char const* key, int& out)
            {
                if (n.contains(key))
                    out = n[key].get_value<int>();
            };
            auto tryBoolean = [](fkyaml::node const& n, char const* key, bool& out)
            {
                if (n.contains(key))
                    out = n[key].get_value<bool>();
            };
            auto tryString = [](fkyaml::node const& n, char const* key, std::string& out)
            {
                if (n.contains(key))
                    out = n[key].get_value<std::string>();
            };

            tryBoolean(mmapsNode, "skipLiquid", _skipLiquid);
            tryBoolean(mmapsNode, "skipContinents", _skipContinents);
            tryBoolean(mmapsNode, "skipJunkMaps", _skipJunkMaps);
            tryBoolean(mmapsNode, "skipBattlegrounds", _skipBattlegrounds);
            tryBoolean(mmapsNode, "debugOutput", _debugOutput);

            if (mmapsNode.contains("offmeshConnections"))
            {
                parseScope = "mmapsConfig.offmeshConnections";
                if (!mmapsNode["offmeshConnections"].is_sequence())
                    return ConfigError("mmapsConfig.offmeshConnections", "expected a sequence");

                _offmeshConnections = mmapsNode["offmeshConnections"].get_value<std::vector<std::string>>();
            }
            else
                _offmeshConnections.clear();

            std::string dataDirPath = "./";
            parseScope = "mmapsConfig.dataDir";
            tryString(mmapsNode, "dataDir", dataDirPath);
            _dataDir = dataDirPath;

            if (!mmapsNode.contains("meshSettings"))
                return ConfigError("mmapsConfig", "missing required key 'meshSettings'");

            mmapsNode = mmapsNode["meshSettings"];
            parseScope = "mmapsConfig.meshSettings";
            if (!ValidateKnownKeys(mmapsNode,
                                   {"walkableSlopeAngle", "walkableHeight", "walkableClimb", "walkableRadius",
                                    "verticesPerMapEdge", "verticesPerTileEdge", "maxSimplificationError",
                                    "mapsOverrides"},
                                   "mmapsConfig.meshSettings"))
                return false;

            // Global config
            tryFloat(mmapsNode, "walkableSlopeAngle", _global.walkableSlopeAngle);
            tryInt(mmapsNode, "walkableHeight", _global.walkableHeight);
            tryInt(mmapsNode, "walkableClimb", _global.walkableClimb);
            tryInt(mmapsNode, "walkableRadius", _global.walkableRadius);
            tryInt(mmapsNode, "verticesPerMapEdge", _global.vertexPerMapEdge);
            tryInt(mmapsNode, "verticesPerTileEdge", _global.vertexPerTileEdge);
            tryFloat(mmapsNode, "maxSimplificationError", _global.maxSimplificationError);

            // Map overrides
            if (mmapsNode.contains("mapsOverrides"))
            {
                fkyaml::node maps = mmapsNode["mapsOverrides"];
                if (!maps.is_mapping())
                    return ConfigError("mmapsConfig.meshSettings.mapsOverrides", "expected a mapping");

                for (auto const& mapEntry : maps.as_map())
                {
                    if (!mapEntry.first.is_string())
                    {
                        return ConfigError("mmapsConfig.meshSettings.mapsOverrides",
                                           "map IDs must be strings containing an unsigned integer");
                    }

                    std::string const& mapKey = mapEntry.first.as_str();
                    std::string const mapScope = "mmapsConfig.meshSettings.mapsOverrides." + mapKey;
                    parseScope = mapScope;
                    uint32 mapId = 0;
                    if (!ParseUInt32(mapKey, mapId))
                        return ConfigError(mapScope, "map ID must be an unsigned 32-bit integer");

                    MapOverride override;
                    fkyaml::node mapNode = mapEntry.second;
                    if (!ValidateKnownKeys(mapNode,
                                           {"walkableSlopeAngle", "walkableRadius", "walkableHeight", "walkableClimb",
                                            "verticesPerMapEdge", "verticesPerTileEdge", "cellSizeHorizontal",
                                            "cellSizeVertical", "maxSimplificationError", "tilesOverrides"},
                                           mapScope))
                        return false;

                    if (mapNode.contains("walkableSlopeAngle"))
                        override.walkableSlopeAngle = mapNode["walkableSlopeAngle"].get_value<float>();
                    if (mapNode.contains("walkableRadius"))
                        override.walkableRadius = mapNode["walkableRadius"].get_value<int>();
                    if (mapNode.contains("walkableHeight"))
                        override.walkableHeight = mapNode["walkableHeight"].get_value<int>();
                    if (mapNode.contains("walkableClimb"))
                        override.walkableClimb = mapNode["walkableClimb"].get_value<int>();
                    if (mapNode.contains("verticesPerMapEdge"))
                        override.vertexPerMapEdge = mapNode["verticesPerMapEdge"].get_value<int>();
                    if (mapNode.contains("verticesPerTileEdge"))
                        override.vertexPerTileEdge = mapNode["verticesPerTileEdge"].get_value<int>();
                    if (mapNode.contains("cellSizeHorizontal"))
                        override.cellSizeHorizontal = mapNode["cellSizeHorizontal"].get_value<float>();
                    if (mapNode.contains("cellSizeVertical"))
                        override.cellSizeVertical = mapNode["cellSizeVertical"].get_value<float>();
                    if (mapNode.contains("maxSimplificationError"))
                        override.maxSimplificationError = mapNode["maxSimplificationError"].get_value<float>();

                    // Tile overrides
                    if (mapNode.contains("tilesOverrides"))
                    {
                        fkyaml::node tiles = mapNode["tilesOverrides"];
                        if (!tiles.is_mapping())
                            return ConfigError(mapScope + ".tilesOverrides", "expected a mapping");

                        for (auto const& tileEntry : tiles.as_map())
                        {
                            if (!tileEntry.first.is_string())
                            {
                                return ConfigError(mapScope + ".tilesOverrides",
                                                   "tile keys must be strings in 'tileX,tileY' format");
                            }

                            std::string const& key = tileEntry.first.as_str();
                            std::string const tileScope = mapScope + ".tilesOverrides." + key;
                            parseScope = tileScope;
                            fkyaml::node tileNode = tileEntry.second;
                            if (!ValidateKnownKeys(tileNode,
                                                   {"walkableSlopeAngle", "walkableRadius", "walkableHeight",
                                                    "walkableClimb", "maxSimplificationError"},
                                                   tileScope))
                                return false;

                            uint32 tileX = 0;
                            uint32 tileY = 0;
                            if (!ParseTileKey(key, tileX, tileY))
                            {
                                return ConfigError(tileScope, "tile key must contain two unsigned coordinates from "
                                                              "0 through 63 in 'tileX,tileY' format");
                            }

                            TileOverride tileOverride;
                            if (tileNode.contains("walkableSlopeAngle"))
                                tileOverride.walkableSlopeAngle = tileNode["walkableSlopeAngle"].get_value<float>();
                            if (tileNode.contains("walkableRadius"))
                                tileOverride.walkableRadius = tileNode["walkableRadius"].get_value<int>();
                            if (tileNode.contains("walkableHeight"))
                                tileOverride.walkableHeight = tileNode["walkableHeight"].get_value<int>();
                            if (tileNode.contains("walkableClimb"))
                                tileOverride.walkableClimb = tileNode["walkableClimb"].get_value<int>();
                            if (tileNode.contains("maxSimplificationError"))
                            {
                                tileOverride.maxSimplificationError =
                                    tileNode["maxSimplificationError"].get_value<float>();
                            }

                            if (!override.tileOverrides.emplace(MakeTileKey(tileX, tileY), std::move(tileOverride))
                                     .second)
                                return ConfigError(tileScope, "duplicate normalized tile key");
                        }
                    }

                    if (!_maps.emplace(mapId, std::move(override)).second)
                        return ConfigError(mapScope, "duplicate normalized map ID");
                }
            }

            if (!Validate())
                return false;

            // Resolve data dir path. Maybe we need to use an executable path
            // instead of the current dir.
            if (isCurrentDirectory(_dataDir.string()) && !std::filesystem::exists(MapsPath()))
            {
                if (auto execPath = std::filesystem::path(executableDirectoryPath());
                    std::filesystem::exists(execPath / "maps"))
                    _dataDir = execPath;
            }

            return true;
        }
        catch (std::exception const& exception)
        {
            return ConfigError(parseScope, exception.what());
        }
    }
    } // namespace MMAP
