/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#ifndef CUSTOM_ENCOUNTER_TELEGRAPH_H
#define CUSTOM_ENCOUNTER_TELEGRAPH_H

#include "ObjectGuid.h"
#include "Position.h"
#include "TelegraphGeometry.h"

#include <array>
#include <string_view>
#include <vector>

class WorldObject;

namespace EncounterTelegraph
{
    struct Definition
    {
        std::string_view Name;
        Geometry Shape;
        Purpose Intent;
        Theme School;
        uint32 DisplayId;
        uint32 SpellId;
        float BaseExtent;
        float BaseWidth;
        float ConeDegrees;
    };

    constexpr uint32 HELPER_ENTRY = 972800;
    constexpr uint32 DEFAULT_DURATION_MS = 5000;
    constexpr uint32 MIN_DURATION_MS = 250;
    constexpr uint32 MAX_DURATION_MS = 120000;
    constexpr float MIN_EXTENT = 0.5f;
    constexpr float MAX_EXTENT = 100.0f;
    constexpr std::size_t LIBRARY_SIZE = 42;

    std::array<Definition, LIBRARY_SIZE> const& GetDefinitions();
    Definition const* GetDefinition(Geometry geometry, Purpose purpose, Theme theme);
    Definition const* GetDefinition(std::string_view name);
    Definition const* GetDefinitionForSpell(uint32 spellId);

    // Extent is circle radius, forward line length, or cone reach in world yards.
    // Position Z is the caller's chosen floor height. Geometry stays in a horizontal plane.
    // Directional models start at position and extend along its orientation (+X at orientation 0).
    // Returns an owned temporary creature GUID; never deals damage or puts its owner in combat.
    ObjectGuid SpawnTelegraph(WorldObject& owner, Position const& position, Geometry geometry, Purpose purpose,
        Theme theme, float extent, uint32 durationMs);

    // Cancellation checks the helper entry and summoner GUID before removing anything.
    bool DespawnTelegraph(WorldObject& owner, ObjectGuid guid);

    // Shared 2D geometry only: a gameplay spell may use this independently of cosmetic lifetime.
    // It deliberately makes no decisions about height, line of sight, immunity, or damage.
    bool ContainsPoint2D(Position const& origin, Position const& point, Definition const& definition, float extent);

    // Keep this as an encounter AI member and call Clear(*me) on reset, evade, death and cast cancellation.
    // It stores GUIDs, not Creature pointers, and prunes expired helpers when adding another warning.
    class Collection
    {
    public:
        ObjectGuid Spawn(WorldObject& owner, Position const& position, Geometry geometry, Purpose purpose,
            Theme theme, float extent, uint32 durationMs);
        void Clear(WorldObject& owner);
        void Prune(WorldObject const& owner);
        std::vector<ObjectGuid> const& GetGuids() const { return _guids; }

    private:
        std::vector<ObjectGuid> _guids;
    };
}

#endif
