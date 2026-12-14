/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#include "EncounterTelegraph.h"
#include "Chat.h"
#include "CommandScript.h"
#include "Creature.h"
#include "DBCStores.h"
#include "Log.h"
#include "Map.h"
#include "MotionMaster.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "PassiveAI.h"
#include "Player.h"
#include "RBAC.h"
#include "ScriptMgr.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "TemporarySummon.h"
#include "WorldScript.h"

#include <algorithm>
#include <cmath>
#include <list>

using namespace Acore::ChatCommands;

namespace
{
    std::array<EncounterTelegraph::Definition, EncounterTelegraph::LIBRARY_SIZE> const DEFINITIONS =
    {{
        { "fire-danger-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Fire, 972800, 972800, 5.0f, 0.0f, 0.0f },
        { "frost-danger-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Frost, 972801, 972801, 5.0f, 0.0f, 0.0f },
        { "nature-danger-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Nature, 972802, 972802, 5.0f, 0.0f, 0.0f },
        { "void-danger-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Void, 972803, 972803, 5.0f, 0.0f, 0.0f },
        { "arcane-danger-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Arcane, 972804, 972804, 5.0f, 0.0f, 0.0f },
        { "void-soak-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Void, 972805, 972805, 5.0f, 0.0f, 0.0f },
        { "nature-soak-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Nature, 972806, 972806, 5.0f, 0.0f, 0.0f },
        { "fire-danger-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Fire, 972807, 972807, 20.0f, 4.0f, 0.0f },
        { "frost-danger-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Frost, 972808, 972808, 10.0f, 0.0f, 60.0f },
        { "void-danger-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Void, 972809, 972809, 10.0f, 0.0f, 60.0f },
        { "fire-danger-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Fire, 972810, 972810, 10.0f, 0.0f, 60.0f },
        { "fire-soak-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Fire, 972811, 972811, 5.0f, 0.0f, 0.0f },
        { "fire-soak-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Fire, 972812, 972812, 20.0f, 4.0f, 0.0f },
        { "fire-soak-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Fire, 972813, 972813, 10.0f, 0.0f, 60.0f },
        { "frost-danger-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Frost, 972814, 972814, 20.0f, 4.0f, 0.0f },
        { "frost-soak-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Frost, 972815, 972815, 5.0f, 0.0f, 0.0f },
        { "frost-soak-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Frost, 972816, 972816, 20.0f, 4.0f, 0.0f },
        { "frost-soak-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Frost, 972817, 972817, 10.0f, 0.0f, 60.0f },
        { "nature-danger-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Nature, 972818, 972818, 20.0f, 4.0f, 0.0f },
        { "nature-danger-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Nature, 972819, 972819, 10.0f, 0.0f, 60.0f },
        { "nature-soak-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Nature, 972820, 972820, 20.0f, 4.0f, 0.0f },
        { "nature-soak-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Nature, 972821, 972821, 10.0f, 0.0f, 60.0f },
        { "void-danger-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Void, 972822, 972822, 20.0f, 4.0f, 0.0f },
        { "void-soak-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Void, 972823, 972823, 20.0f, 4.0f, 0.0f },
        { "void-soak-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Void, 972824, 972824, 10.0f, 0.0f, 60.0f },
        { "arcane-danger-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Arcane, 972825, 972825, 20.0f, 4.0f, 0.0f },
        { "arcane-danger-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Arcane, 972826, 972826, 10.0f, 0.0f, 60.0f },
        { "arcane-soak-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Arcane, 972827, 972827, 5.0f, 0.0f, 0.0f },
        { "arcane-soak-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Arcane, 972828, 972828, 20.0f, 4.0f, 0.0f },
        { "arcane-soak-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Arcane, 972829, 972829, 10.0f, 0.0f, 60.0f },
        { "holy-danger-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Holy, 972830, 972830, 5.0f, 0.0f, 0.0f },
        { "holy-danger-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Holy, 972831, 972831, 20.0f, 4.0f, 0.0f },
        { "holy-danger-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Holy, 972832, 972832, 10.0f, 0.0f, 60.0f },
        { "holy-soak-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Holy, 972833, 972833, 5.0f, 0.0f, 0.0f },
        { "holy-soak-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Holy, 972834, 972834, 20.0f, 4.0f, 0.0f },
        { "holy-soak-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Holy, 972835, 972835, 10.0f, 0.0f, 60.0f },
        { "fel-danger-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Fel, 972836, 972836, 5.0f, 0.0f, 0.0f },
        { "fel-danger-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Fel, 972837, 972837, 20.0f, 4.0f, 0.0f },
        { "fel-danger-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Danger,
            EncounterTelegraph::Theme::Fel, 972838, 972838, 10.0f, 0.0f, 60.0f },
        { "fel-soak-circle", EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Fel, 972839, 972839, 5.0f, 0.0f, 0.0f },
        { "fel-soak-line", EncounterTelegraph::Geometry::Line, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Fel, 972840, 972840, 20.0f, 4.0f, 0.0f },
        { "fel-soak-cone", EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Soak,
            EncounterTelegraph::Theme::Fel, 972841, 972841, 10.0f, 0.0f, 60.0f }
    }};

    constexpr float GM_CLEAR_SEARCH_YARDS = 200.0f;
    constexpr uint32 INITIAL_INVISIBLE_DISPLAY = 11686;

    bool IsValidExtent(float extent)
    {
        return std::isfinite(extent) && extent >= EncounterTelegraph::MIN_EXTENT
            && extent <= EncounterTelegraph::MAX_EXTENT;
    }

    bool IsOwnedTelegraph(Creature const* creature, WorldObject const& owner)
    {
        return creature && creature->GetEntry() == EncounterTelegraph::HELPER_ENTRY && creature->IsSummon()
            && creature->ToTempSummon()->GetSummonerGUID() == owner.GetGUID();
    }
}

namespace EncounterTelegraph
{
    std::array<Definition, LIBRARY_SIZE> const& GetDefinitions()
    {
        return DEFINITIONS;
    }

    Definition const* GetDefinition(Geometry geometry, Purpose purpose, Theme theme)
    {
        for (Definition const& definition : DEFINITIONS)
            if (definition.Shape == geometry && definition.Intent == purpose && definition.School == theme)
                return &definition;

        return nullptr;
    }

    Definition const* GetDefinition(std::string_view name)
    {
        for (Definition const& definition : DEFINITIONS)
            if (definition.Name == name)
                return &definition;

        return nullptr;
    }

    Definition const* GetDefinitionForSpell(uint32 spellId)
    {
        for (Definition const& definition : DEFINITIONS)
            if (definition.SpellId == spellId)
                return &definition;

        return nullptr;
    }

    ObjectGuid SpawnTelegraph(WorldObject& owner, Position const& position, Geometry geometry, Purpose purpose,
        Theme theme, float extent, uint32 durationMs)
    {
        Definition const* definition = GetDefinition(geometry, purpose, theme);
        if (!definition || !owner.IsInWorld() || !position.IsPositionValid() || !IsValidExtent(extent)
            || durationMs < MIN_DURATION_MS || durationMs > MAX_DURATION_MS)
            return ObjectGuid::Empty;

        if (owner.IsUnit() && !owner.ToUnit()->IsAlive())
            return ObjectGuid::Empty;

        CreatureDisplayInfoEntry const* display = sCreatureDisplayInfoStore.LookupEntry(definition->DisplayId);
        CreatureModelDataEntry const* model = display ? sCreatureModelDataStore.LookupEntry(display->ModelId) : nullptr;
        CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(HELPER_ENTRY);
        if (!display || display->scale != 1.0f || !model || model->Scale != 1.0f || !creatureTemplate
            || sObjectMgr->GetScriptName(creatureTemplate->ScriptID) != "npc_encounter_telegraph"
            || creatureTemplate->HasFlagsExtra(CREATURE_FLAG_EXTRA_TRIGGER))
        {
            LOG_ERROR("scripts.telegraph", "Telegraph {} cannot spawn: missing/mismatched data or hidden trigger",
                definition->Name);
            return ObjectGuid::Empty;
        }

        TempSummon* visual = owner.SummonCreature(HELPER_ENTRY, position, TEMPSUMMON_TIMED_DESPAWN, durationMs);
        if (!visual)
            return ObjectGuid::Empty;

        visual->SetDisplayId(definition->DisplayId, 1.0f);
        visual->SetObjectScale(extent / definition->BaseExtent);
        visual->SetFacingTo(position.GetOrientation());
        visual->SetReactState(REACT_PASSIVE);
        visual->SetImmuneToAll(true);
        visual->SetIsCombatDisallowed(true);
        visual->SetUnitFlag(UNIT_FLAG_NOT_SELECTABLE);
        visual->GetMotionMaster()->MoveIdle();
        visual->setActive(true);
        return visual->GetGUID();
    }

    bool DespawnTelegraph(WorldObject& owner, ObjectGuid guid)
    {
        if (!owner.IsInWorld() || !guid)
            return false;

        Creature* visual = owner.GetMap()->GetCreature(guid);
        if (!IsOwnedTelegraph(visual, owner))
            return false;

        visual->DespawnOrUnsummon();
        return true;
    }

    bool ContainsPoint2D(Position const& origin, Position const& point, Definition const& definition, float extent)
    {
        if (!origin.IsPositionValid() || !point.IsPositionValid() || !IsValidExtent(extent)
            || definition.BaseExtent <= 0.0f)
            return false;

        float dx = point.GetPositionX() - origin.GetPositionX();
        float dy = point.GetPositionY() - origin.GetPositionY();
        float width = definition.BaseWidth * extent / definition.BaseExtent;
        return ShapeContains2D(definition.Shape, dx, dy, origin.GetOrientation(), extent, width,
            definition.ConeDegrees);
    }

    ObjectGuid Collection::Spawn(WorldObject& owner, Position const& position, Geometry geometry, Purpose purpose,
        Theme theme, float extent, uint32 durationMs)
    {
        Prune(owner);
        ObjectGuid guid = SpawnTelegraph(owner, position, geometry, purpose, theme, extent, durationMs);
        if (guid)
            _guids.push_back(guid);

        return guid;
    }

    void Collection::Clear(WorldObject& owner)
    {
        for (ObjectGuid guid : _guids)
            DespawnTelegraph(owner, guid);

        _guids.clear();
    }

    void Collection::Prune(WorldObject const& owner)
    {
        _guids.erase(std::remove_if(_guids.begin(), _guids.end(), [&owner](ObjectGuid guid)
        {
            return !owner.IsInWorld() || !IsOwnedTelegraph(owner.GetMap()->GetCreature(guid), owner);
        }), _guids.end());
    }
}

struct npc_encounter_telegraph : PassiveAI
{
    explicit npc_encounter_telegraph(Creature* creature) : PassiveAI(creature)
    {
        // SummonCreature sends its create packet before the API sets the selected display and scale.
        // Keep the initial carrier invisible so another combination's default art never flashes first.
        me->SetDisplayId(INITIAL_INVISIBLE_DISPLAY, 1.0f);
        me->SetImmuneToAll(true);
        me->SetIsCombatDisallowed(true);
        // Native 3.3.5a flag: UnitDefines.h and upstream Creature::UpdateEntry for untargetable triggers.
        // This helper must not use the trigger template bit, which substitutes an invisible model for players.
        me->SetUnitFlag(UNIT_FLAG_NOT_SELECTABLE);
    }

    void IsSummonedBy(WorldObject* summoner) override
    {
        if (!summoner)
            return;

        ObjectGuid ownerGuid = summoner->GetGUID();
        scheduler.Schedule(500ms, [this, ownerGuid](TaskContext context)
        {
            WorldObject* owner = ObjectAccessor::GetWorldObject(*me, ownerGuid);
            if (!owner || (owner->IsUnit() && !owner->ToUnit()->IsAlive()))
            {
                me->DespawnOrUnsummon();
                return;
            }

            context.Repeat();
        });
    }

    void UpdateAI(uint32 diff) override
    {
        scheduler.Update(diff);
    }
};

class spell_encounter_telegraph : public SpellScript
{
    PrepareSpellScript(spell_encounter_telegraph);

    bool Load() override
    {
        return EncounterTelegraph::GetDefinitionForSpell(GetSpellInfo()->Id) != nullptr;
    }

    void HandleDummy(SpellEffIndex /*effectIndex*/)
    {
        EncounterTelegraph::Definition const* definition =
            EncounterTelegraph::GetDefinitionForSpell(GetSpellInfo()->Id);
        if (!definition)
            return;

        Unit* caster = GetCaster();
        Position position = caster->GetPosition();
        if (WorldLocation const* destination = GetExplTargetDest())
        {
            position.Relocate(*destination);
            position.SetOrientation(caster->GetOrientation());
        }

        ObjectGuid guid = EncounterTelegraph::SpawnTelegraph(*caster, position, definition->Shape, definition->Intent,
            definition->School, definition->BaseExtent, EncounterTelegraph::DEFAULT_DURATION_MS);
        if (!guid)
            LOG_ERROR("scripts.telegraph", "Cosmetic telegraph spell {} could not spawn {}", GetSpellInfo()->Id,
                definition->Name);
    }

    void Register() override
    {
        OnEffectHit += SpellEffectFn(spell_encounter_telegraph::HandleDummy, EFFECT_0, SPELL_EFFECT_DUMMY);
    }
};

class telegraph_commandscript : public CommandScript
{
public:
    telegraph_commandscript() : CommandScript("telegraph_commandscript") { }

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable const subCommands =
        {
            { "spawn", HandleSpawn, rbac::RBAC_PERM_COMMAND_NPC_ADD_TEMP, Console::No },
            { "clear", HandleClear, rbac::RBAC_PERM_COMMAND_NPC_ADD_TEMP, Console::No },
            { "list", HandleList, rbac::RBAC_PERM_COMMAND_NPC_ADD_TEMP, Console::No }
        };
        static ChatCommandTable const commands = { { "telegraph", subCommands } };
        return commands;
    }

private:
    static bool HandleSpawn(ChatHandler* handler, std::string_view name, float extent, uint32 durationMs)
    {
        Player* player = handler->GetPlayer();
        EncounterTelegraph::Definition const* definition = EncounterTelegraph::GetDefinition(name);
        if (!player || !definition)
        {
            handler->SendSysMessage("Unknown combination. Use .telegraph list for the supported names.");
            handler->SetSentErrorMessage(true);
            return false;
        }

        if (!IsValidExtent(extent) || durationMs < EncounterTelegraph::MIN_DURATION_MS
            || durationMs > EncounterTelegraph::MAX_DURATION_MS)
        {
            handler->PSendSysMessage("Extent must be {}-{} yards; duration must be {}-{} milliseconds.",
                EncounterTelegraph::MIN_EXTENT, EncounterTelegraph::MAX_EXTENT,
                EncounterTelegraph::MIN_DURATION_MS, EncounterTelegraph::MAX_DURATION_MS);
            handler->SetSentErrorMessage(true);
            return false;
        }

        Position position = player->GetPosition();
        if (player->GetTransport() || player->IsFlying() || player->IsLevitating() || player->isSwimming())
        {
            handler->SendSysMessage("Stand on a floor; transport, flight and water are not supported.");
            handler->SetSentErrorMessage(true);
            return false;
        }

        ObjectGuid guid = EncounterTelegraph::SpawnTelegraph(*player, position, definition->Shape, definition->Intent,
            definition->School, extent, durationMs);
        if (!guid)
        {
            handler->SendSysMessage("Telegraph spawn failed. Check the matched creature/DBC data and server log.");
            handler->SetSentErrorMessage(true);
            return false;
        }

        handler->PSendSysMessage("{}: {} yards, {} ms, scale {}, heading {} radians, GUID {}. Cosmetic only.", name,
            extent, durationMs, extent / definition->BaseExtent, position.GetOrientation(), guid.ToString());
        return true;
    }

    static bool HandleClear(ChatHandler* handler)
    {
        Player* player = handler->GetPlayer();
        if (!player)
            return false;

        std::list<Creature*> nearby;
        player->GetCreatureListWithEntryInGrid(nearby, EncounterTelegraph::HELPER_ENTRY, GM_CLEAR_SEARCH_YARDS);
        uint32 cleared = 0;
        for (Creature* visual : nearby)
            if (EncounterTelegraph::DespawnTelegraph(*player, visual->GetGUID()))
                ++cleared;

        handler->PSendSysMessage("Removed {} of your telegraphs within {} yards. Other owners are preserved.", cleared,
            GM_CLEAR_SEARCH_YARDS);
        return true;
    }

    static bool HandleList(ChatHandler* handler)
    {
        handler->SendSysMessage(".telegraph spawn <name> <extentYards> <durationMs>; .telegraph clear");
        for (EncounterTelegraph::Definition const& definition : EncounterTelegraph::GetDefinitions())
            handler->PSendSysMessage("{}: spell {}, display {}, base extent {} yd, width {} yd, cone {} degrees.",
                definition.Name, definition.SpellId, definition.DisplayId, definition.BaseExtent,
                definition.BaseWidth, definition.ConeDegrees);

        return true;
    }
};

class telegraph_worldscript : public WorldScript
{
public:
    telegraph_worldscript() : WorldScript("telegraph_worldscript", { WORLDHOOK_ON_STARTUP }) { }

    void OnStartup() override
    {
        uint32 valid = 0;
        CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(EncounterTelegraph::HELPER_ENTRY);
        bool validTemplate = creatureTemplate && !creatureTemplate->HasFlagsExtra(CREATURE_FLAG_EXTRA_TRIGGER)
            && sObjectMgr->GetScriptName(creatureTemplate->ScriptID) == "npc_encounter_telegraph"
            && sCreatureDisplayInfoStore.LookupEntry(INITIAL_INVISIBLE_DISPLAY);
        for (EncounterTelegraph::Definition const& definition : EncounterTelegraph::GetDefinitions())
        {
            CreatureDisplayInfoEntry const* display = sCreatureDisplayInfoStore.LookupEntry(definition.DisplayId);
            CreatureModelDataEntry const* model =
                display ? sCreatureModelDataStore.LookupEntry(display->ModelId) : nullptr;
            SpellInfo const* spell = sSpellMgr->GetSpellInfo(definition.SpellId);
            SpellScriptsBounds scripts = sObjectMgr->GetSpellScriptsBounds(definition.SpellId);
            bool bound = std::any_of(scripts.first, scripts.second, [](auto const& binding)
            {
                return sObjectMgr->GetScriptName(binding.second) == "spell_encounter_telegraph";
            });
            if (validTemplate && display && display->scale == 1.0f && model && model->Scale == 1.0f && spell && bound
                && spell->Effects[EFFECT_0].Effect == SPELL_EFFECT_DUMMY)
                ++valid;
            else
                LOG_ERROR("scripts.telegraph", "Telegraph {} has missing/mismatched creature, model, spell or binding",
                    definition.Name);
        }

        LOG_INFO("server.loading", "Encounter telegraphs initialized: {}/{} cosmetic combinations, helper {}",
            valid, EncounterTelegraph::LIBRARY_SIZE, EncounterTelegraph::HELPER_ENTRY);
    }
};

void AddSC_encounter_telegraph()
{
    RegisterCreatureAI(npc_encounter_telegraph);
    RegisterSpellScript(spell_encounter_telegraph);
    new telegraph_commandscript();
    new telegraph_worldscript();
}
