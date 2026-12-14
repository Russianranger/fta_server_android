/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#include "Player.h"
#include "ScriptMgr.h"
#include "Spell.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"

namespace
{
enum WraithWalkSpells
{
    SPELL_DK_WRAITH_WALK = 979600
};
}

class spell_dk_wraith_walk : public SpellScript
{
    PrepareSpellScript(spell_dk_wraith_walk);

    SpellCastResult CheckCast()
    {
        Player* player = GetCaster()->ToPlayer();
        if (!player || player->getClass() != CLASS_DEATH_KNIGHT)
            return SPELL_FAILED_BAD_TARGETS;

        if (player->HasAura(SPELL_DK_WRAITH_WALK))
            return SPELL_FAILED_SPELL_IN_PROGRESS;

        if (player->IsInFlight())
            return SPELL_FAILED_NOT_ON_TAXI;

        if (player->IsMounted() || player->GetVehicle() || player->GetVehicleKit())
            return SPELL_FAILED_NOT_ON_MOUNTED;

        return SPELL_CAST_OK;
    }

    void Start()
    {
        // A previously enabled autoattack must not immediately cancel the new channel.
        GetCaster()->AttackStop();
        GetCaster()->InterruptSpell(CURRENT_AUTOREPEAT_SPELL);
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_dk_wraith_walk::CheckCast);
        BeforeCast += SpellCastFn(spell_dk_wraith_walk::Start);
    }
};

class spell_dk_wraith_walk_aura : public AuraScript
{
    PrepareAuraScript(spell_dk_wraith_walk_aura);

    void Apply(AuraEffect const*, AuraEffectHandleModes)
    {
        Unit* target = GetTarget();
        // Root removal is unconditional. Do not dispel slows or grant ongoing root immunity.
        target->RemoveAurasWithMechanic(1ULL << MECHANIC_ROOT, AURA_REMOVE_BY_DEFAULT, GetId());
        target->RemoveAurasByType(SPELL_AURA_MOD_ROOT);
    }

    void CheckAction(AuraEffect const*)
    {
        Unit* target = GetTarget();
        Spell* cast = target->GetCurrentSpell(CURRENT_GENERIC_SPELL);
        // Includes starting autoattack out of range and casts which do not break stealth.
        if (target->GetVictim() || (cast && !cast->IsTriggered() && cast->getState() != SPELL_STATE_FINISHED))
            Remove();
    }

    void Finish(AuraEffect const*, AuraEffectHandleModes)
    {
        if (GetTargetApplication()->GetRemoveMode() == AURA_REMOVE_BY_EXPIRE)
            return;

        Unit* target = GetTarget();
        Spell* channel = target->GetCurrentSpell(CURRENT_CHANNELED_SPELL);
        // Spell::cancel marks itself finished before removing its aura; avoid reentering it.
        if (channel && channel->GetSpellInfo()->Id == SPELL_DK_WRAITH_WALK &&
            channel->getState() != SPELL_STATE_FINISHED)
            target->InterruptSpell(CURRENT_CHANNELED_SPELL, false);
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(spell_dk_wraith_walk_aura::Apply,
            EFFECT_0, SPELL_AURA_MOD_INCREASE_SPEED, AURA_EFFECT_HANDLE_REAL);
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_dk_wraith_walk_aura::CheckAction,
            EFFECT_2, SPELL_AURA_PERIODIC_DUMMY);
        AfterEffectRemove += AuraEffectRemoveFn(spell_dk_wraith_walk_aura::Finish,
            EFFECT_0, SPELL_AURA_MOD_INCREASE_SPEED, AURA_EFFECT_HANDLE_REAL);
    }
};

class dk_wraith_walk_player : public PlayerScript
{
public:
    dk_wraith_walk_player() : PlayerScript("dk_wraith_walk_player",
        { PLAYERHOOK_ON_LOGIN, PLAYERHOOK_ON_SPELL_CAST }) { }

    void OnPlayerLogin(Player* player) override
    {
        if (player->getClass() == CLASS_DEATH_KNIGHT && !player->HasSpell(SPELL_DK_WRAITH_WALK))
            player->learnSpell(SPELL_DK_WRAITH_WALK);
    }

    void OnPlayerSpellCast(Player* player, Spell* spell, bool) override
    {
        // Passive procs and item equip effects are not player actions.
        if (!spell->IsTriggered() && spell->GetSpellInfo()->Id != SPELL_DK_WRAITH_WALK)
            player->RemoveAurasDueToSpell(SPELL_DK_WRAITH_WALK);
    }
};

void AddSC_dk_wraith_walk()
{
    RegisterSpellAndAuraScriptPair(spell_dk_wraith_walk, spell_dk_wraith_walk_aura);
    new dk_wraith_walk_player();
}
