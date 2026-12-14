/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#include "DBCStores.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"

namespace
{
enum PaladinTraversalSpells
{
    SPELL_PALADIN_WARHORSE = 13819,
    SPELL_PALADIN_BLOOD_ELF_WARHORSE = 34769,
    SPELL_FESTIVE_HOLIDAY_MOUNT = 62061,
    SPELL_PALADIN_DIVINE_STEED = 940304,
    DISPLAY_ALLIANCE_CHARGER = 14584,
    DISPLAY_HORDE_CHARGER = 19085,
    DISPLAY_FORSAKEN_WARHORSE = 999120,
    DISPLAY_FORSAKEN_CHARGER = 999121,
    DIVINE_STEED_REQUIRED_LEVEL = 60
};

bool IsForsakenPaladin(Player const* player)
{
    return player && player->getClass() == CLASS_PALADIN && player->getRace(true) == RACE_UNDEAD_PLAYER;
}

void RemoveDivineSteed(Unit* unit)
{
    unit->RemoveAurasDueToSpell(SPELL_PALADIN_DIVINE_STEED);
}
}

class spell_pal_forsaken_mount : public AuraScript
{
    PrepareAuraScript(spell_pal_forsaken_mount);

    bool Validate(SpellInfo const*) override
    {
        return sCreatureDisplayInfoStore.LookupEntry(DISPLAY_FORSAKEN_WARHORSE) &&
            sCreatureDisplayInfoStore.LookupEntry(DISPLAY_FORSAKEN_CHARGER);
    }

    bool Load() override
    {
        return IsForsakenPaladin(GetUnitOwner()->ToPlayer());
    }

    void Apply(AuraEffect const* effect, AuraEffectHandleModes)
    {
        if (GetTarget()->HasAura(SPELL_FESTIVE_HOLIDAY_MOUNT) || GetTarget()->HasAura(FRESH_BREWFEST_HOPS))
            return;

        uint32 const spellId = GetSpellInfo()->Id;
        uint32 const displayId = spellId == SPELL_PALADIN_WARHORSE ||
            spellId == SPELL_PALADIN_BLOOD_ELF_WARHORSE ? DISPLAY_FORSAKEN_WARHORSE : DISPLAY_FORSAKEN_CHARGER;

        // Keep native mount flags, collision updates, pet handling and challenge restrictions.
        PreventDefaultAction();
        GetTarget()->Mount(displayId, 0, effect->GetMiscValue());
    }

    void Register() override
    {
        OnEffectApply += AuraEffectApplyFn(spell_pal_forsaken_mount::Apply, EFFECT_0, SPELL_AURA_MOUNTED,
            AURA_EFFECT_HANDLE_SEND_FOR_CLIENT_MASK);
    }
};

// A temporary Charger uses the native rider display and run-speed aura. Leaving the ordinary
// mount flag unset allows the 3.3.5 client to send attacks/casts and retains normal combat physics.
class spell_pal_divine_steed : public SpellScript
{
    PrepareSpellScript(spell_pal_divine_steed);

    SpellCastResult CheckCast()
    {
        Player* player = GetCaster()->ToPlayer();
        if (!player || player->getClass() != CLASS_PALADIN)
            return SPELL_FAILED_BAD_TARGETS;

        if (player->GetLevel() < DIVINE_STEED_REQUIRED_LEVEL)
            return SPELL_FAILED_LOWLEVEL;

        if (player->HasAura(SPELL_PALADIN_DIVINE_STEED))
            return SPELL_FAILED_AURA_BOUNCED;

        if (player->IsInFlight())
            return SPELL_FAILED_NOT_ON_TAXI;

        if (player->IsMounted() || player->GetVehicle() || player->GetVehicleKit() ||
            player->GetUInt32Value(UNIT_FIELD_MOUNTDISPLAYID))
            return SPELL_FAILED_NOT_ON_MOUNTED;

        if (player->IsInWater())
            return SPELL_FAILED_ONLY_ABOVEWATER;

        return SPELL_CAST_OK;
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_pal_divine_steed::CheckCast);
    }
};

class spell_pal_divine_steed_aura : public AuraScript
{
    PrepareAuraScript(spell_pal_divine_steed_aura);

    uint32 _displayId = 0;

    void Apply(AuraEffect const*, AuraEffectHandleModes)
    {
        Player* player = GetTarget()->ToPlayer();
        if (!player)
            return;

        _displayId = IsForsakenPaladin(player) ? DISPLAY_FORSAKEN_CHARGER :
            (player->GetTeamId() == TEAM_HORDE ? DISPLAY_HORDE_CHARGER : DISPLAY_ALLIANCE_CHARGER);
        player->SetUInt32Value(UNIT_FIELD_MOUNTDISPLAYID, _displayId);
    }

    void Remove(AuraEffect const*, AuraEffectHandleModes)
    {
        Unit* target = GetTarget();
        // A later real mount owns its display; never clear that mount's visual during cleanup.
        if (_displayId && !target->IsMounted() && target->GetUInt32Value(UNIT_FIELD_MOUNTDISPLAYID) == _displayId)
            target->SetUInt32Value(UNIT_FIELD_MOUNTDISPLAYID, 0);
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(spell_pal_divine_steed_aura::Apply, EFFECT_1, SPELL_AURA_DUMMY,
            AURA_EFFECT_HANDLE_REAL);
        AfterEffectRemove += AuraEffectRemoveFn(spell_pal_divine_steed_aura::Remove, EFFECT_1, SPELL_AURA_DUMMY,
            AURA_EFFECT_HANDLE_REAL);
    }
};

class paladin_divine_steed_player : public PlayerScript
{
public:
    paladin_divine_steed_player() : PlayerScript("paladin_divine_steed_player", {
        PLAYERHOOK_ON_BEFORE_LOGOUT, PLAYERHOOK_ON_BEFORE_TELEPORT, PLAYERHOOK_ON_MAP_CHANGED }) { }

    void OnPlayerBeforeLogout(Player* player) override
    {
        RemoveDivineSteed(player);
    }

    bool OnPlayerBeforeTeleport(Player* player, uint32, float, float, float, float, uint32, Unit*) override
    {
        RemoveDivineSteed(player);
        return true;
    }

    void OnPlayerMapChanged(Player* player) override
    {
        RemoveDivineSteed(player);
    }
};

class paladin_divine_steed_unit : public UnitScript
{
public:
    paladin_divine_steed_unit() : UnitScript("paladin_divine_steed_unit", true, {
        UNITHOOK_ON_BEFORE_MOUNT, UNITHOOK_ON_BEFORE_ENTER_VEHICLE, UNITHOOK_ON_UNIT_DEATH,
        UNITHOOK_ON_UNIT_SET_SHAPESHIFT_FORM }) { }

    void OnBeforeMount(Unit* unit) override
    {
        RemoveDivineSteed(unit);
    }

    void OnBeforeEnterVehicle(Unit* unit) override
    {
        RemoveDivineSteed(unit);
    }

    void OnUnitDeath(Unit* unit, Unit*) override
    {
        RemoveDivineSteed(unit);
    }

    void OnUnitSetShapeshiftForm(Unit* unit, uint8) override
    {
        RemoveDivineSteed(unit);
    }
};

void AddSC_paladin_traversal()
{
    RegisterSpellScript(spell_pal_forsaken_mount);
    RegisterSpellAndAuraScriptPair(spell_pal_divine_steed, spell_pal_divine_steed_aura);
    new paladin_divine_steed_player();
    new paladin_divine_steed_unit();
}
