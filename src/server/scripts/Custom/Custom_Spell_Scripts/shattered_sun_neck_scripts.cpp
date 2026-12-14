/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#include "Player.h"
#include "Random.h"
#include "ScriptMgr.h"
#include "SpellAuraEffects.h"

namespace
{
enum ShatteredSunNeckSpells : uint32
{
    SPELL_SUNWELL_EXALTED_CASTER_NECK = 45481,
    SPELL_SUNWELL_EXALTED_MELEE_NECK = 45482,
    SPELL_SUNWELL_EXALTED_TANK_NECK = 45483,
    SPELL_SUNWELL_EXALTED_HEALER_NECK = 45484,

    SPELL_SCRYER_ARCANE_STRIKE = 45428,
    SPELL_SCRYER_ARCANE_BOLT = 45429,
    SPELL_SCRYER_ARCANE_SURGE = 45430,
    SPELL_SCRYER_ARCANE_INSIGHT = 45431,
    SPELL_ALDOR_LIGHTS_WARD = 45432,
    SPELL_ALDOR_LIGHTS_SALVATION = 45478,
    SPELL_ALDOR_LIGHTS_WRATH = 45479,
    SPELL_ALDOR_LIGHTS_STRENGTH = 45480,
};

enum ShattrathFactions : uint32
{
    FACTION_ALDOR = 932,
    FACTION_SCRYERS = 934,
};
}

// 45481-45484 - Sunwell Exalted neck effects
class spell_custom_shattered_sun_exalted_neck : public AuraScript
{
    PrepareAuraScript(spell_custom_shattered_sun_exalted_neck);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({
            SPELL_SCRYER_ARCANE_STRIKE,
            SPELL_SCRYER_ARCANE_BOLT,
            SPELL_SCRYER_ARCANE_SURGE,
            SPELL_SCRYER_ARCANE_INSIGHT,
            SPELL_ALDOR_LIGHTS_WARD,
            SPELL_ALDOR_LIGHTS_SALVATION,
            SPELL_ALDOR_LIGHTS_WRATH,
            SPELL_ALDOR_LIGHTS_STRENGTH,
        });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        Unit* wearer = GetTarget();
        Player* player = wearer->ToPlayer();
        bool const isNpcBot = wearer->IsNPCBot();

        if (!isNpcBot)
        {
            if (!player)
                return false;

            bool const aldorExalted = player->GetReputationRank(FACTION_ALDOR) >= REP_EXALTED;
            bool const scryersExalted = player->GetReputationRank(FACTION_SCRYERS) >= REP_EXALTED;
            if (!aldorExalted && !scryersExalted)
                return false;
        }

        if (GetId() == SPELL_SUNWELL_EXALTED_HEALER_NECK)
        {
            HealInfo const* healInfo = eventInfo.GetHealInfo();
            return healInfo && healInfo->GetHeal() > 0;
        }

        DamageInfo const* damageInfo = eventInfo.GetDamageInfo();
        return damageInfo && damageInfo->GetDamage() > 0;
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();

        Unit* wearer = GetTarget();
        Player* player = wearer->ToPlayer();
        bool const isNpcBot = wearer->IsNPCBot();
        if (!player && !isNpcBot)
            return;

        // NPCBots have no reputation data. Choose between the two effects associated with the
        // equipped neck aura after each successful parent proc.
        bool const useAldorEffect = isNpcBot ? roll_chance_i(50) :
            player->GetReputationRank(FACTION_ALDOR) >= REP_EXALTED;
        uint32 triggerSpell = 0;
        Unit* triggerTarget = wearer;

        switch (GetId())
        {
            case SPELL_SUNWELL_EXALTED_CASTER_NECK:
                triggerSpell = useAldorEffect ? SPELL_ALDOR_LIGHTS_WRATH : SPELL_SCRYER_ARCANE_BOLT;
                if (!useAldorEffect)
                    triggerTarget = eventInfo.GetProcTarget();
                break;
            case SPELL_SUNWELL_EXALTED_MELEE_NECK:
                triggerSpell = useAldorEffect ? SPELL_ALDOR_LIGHTS_STRENGTH : SPELL_SCRYER_ARCANE_STRIKE;
                if (!useAldorEffect)
                    triggerTarget = eventInfo.GetProcTarget();
                break;
            case SPELL_SUNWELL_EXALTED_TANK_NECK:
                triggerSpell = useAldorEffect ? SPELL_ALDOR_LIGHTS_WARD : SPELL_SCRYER_ARCANE_INSIGHT;
                break;
            case SPELL_SUNWELL_EXALTED_HEALER_NECK:
                triggerSpell = useAldorEffect ? SPELL_ALDOR_LIGHTS_SALVATION : SPELL_SCRYER_ARCANE_SURGE;
                if (!useAldorEffect)
                {
                    HealInfo const* healInfo = eventInfo.GetHealInfo();
                    triggerTarget = healInfo ? healInfo->GetTarget() : nullptr;
                }
                break;
            default:
                return;
        }

        if (triggerSpell && triggerTarget)
            wearer->CastSpell(triggerTarget, triggerSpell, true, nullptr, aurEff);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_custom_shattered_sun_exalted_neck::CheckProc);
        OnEffectProc += AuraEffectProcFn(
            spell_custom_shattered_sun_exalted_neck::HandleProc, EFFECT_0, SPELL_AURA_DUMMY);
    }
};

void AddSC_shattered_sun_neck_scripts()
{
    RegisterSpellScript(spell_custom_shattered_sun_exalted_neck);
}
