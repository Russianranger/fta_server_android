#include "HolidayEncounterScaling.h"

#include "Creature.h"
#include "DataMap.h"
#include "Map.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "UnitScript.h"
#include "World.h"
#include <algorithm>
#include <cmath>
#include <limits>

namespace HolidayEncounter
{
    namespace
    {
        constexpr char STATE_KEY[] = "HolidayEncounterScaling";

        enum HolidayCreatures : uint32
        {
            NPC_COREN = 23872,
            NPC_ANTAGONIST = 23795,
            NPC_ILSA = 26764,
            NPC_MINION = 26776,
            NPC_URSULA = 26822,
            NPC_HORSEMAN = 23682,
            NPC_HORSEMAN_HEAD = 23775,
            NPC_PULSING_PUMPKIN = 23694,
            NPC_PUMPKIN_FIEND = 23545,
            NPC_AHUNE = 25740,
            NPC_AHUNE_HEROIC = 26338,
            NPC_FROZEN_CORE = 25865,
            NPC_HAILSTONE = 25755,
            NPC_COLDWAVE = 25756,
            NPC_FROSTWIND = 25757
        };

        struct ScalingState : DataMap::Base
        {
            uint8 Bracket = 0;
            float SpellMultiplier = 1.0f;
            float NativeSpellCompensation = 1.0f;
        };

        uint8 LevelOffset(uint32 entry)
        {
            switch (entry)
            {
                case NPC_COREN:
                    return 3;
                case NPC_HORSEMAN:
                case NPC_HORSEMAN_HEAD:
                case NPC_AHUNE:
                case NPC_AHUNE_HEROIC:
                case NPC_FROZEN_CORE:
                    return 2;
                default:
                    return 0;
            }
        }

        float HealthRate(uint32 rank)
        {
            switch (rank)
            {
                case CREATURE_ELITE_NORMAL:
                    return sWorld->getRate(RATE_CREATURE_NORMAL_HP);
                case CREATURE_ELITE_RAREELITE:
                    return sWorld->getRate(RATE_CREATURE_ELITE_RAREELITE_HP);
                case CREATURE_ELITE_WORLDBOSS:
                    return sWorld->getRate(RATE_CREATURE_ELITE_WORLDBOSS_HP);
                case CREATURE_ELITE_RARE:
                    return sWorld->getRate(RATE_CREATURE_ELITE_RARE_HP);
                default:
                    return sWorld->getRate(RATE_CREATURE_ELITE_ELITE_HP);
            }
        }

        uint32 BracketHealth(uint32 entry, uint8 bracket, uint32 health)
        {
            if (bracket != 60 && bracket != 70)
                return health;

            switch (entry)
            {
                case NPC_COREN:
                case NPC_HORSEMAN:
                case NPC_HORSEMAN_HEAD:
                    // Keep the detached head's phase health in step with the body.
                    return uint32(std::min<uint64>((uint64(health) * 115 + 99) / 100,
                        std::numeric_limits<uint32>::max()));
                default:
                    return health;
            }
        }

        bool ScalesNumericSpell(SpellInfo const* spell)
        {
            if (!spell)
                return false;

            // Weapon effects already use the selected level's melee stats. Percentage damage
            // remains relative to the victim's health at every bracket.
            return !spell->HasEffect(SPELL_EFFECT_WEAPON_DAMAGE_NOSCHOOL)
                && !spell->HasEffect(SPELL_EFFECT_WEAPON_DAMAGE)
                && !spell->HasEffect(SPELL_EFFECT_NORMALIZED_WEAPON_DMG)
                && !spell->HasEffect(SPELL_EFFECT_WEAPON_PERCENT_DAMAGE)
                && !spell->HasAura(SPELL_AURA_PERIODIC_DAMAGE_PERCENT);
        }

        bool UsesNativeLevelScaling(SpellInfo const* spell, bool periodic)
        {
            if (!spell->SpellLevel || !spell->HasAttribute(SPELL_ATTR0_SCALES_WITH_CREATURE_LEVEL))
                return false;

            bool hasDamageEffect = false;
            for (SpellEffectInfo const& effect : spell->Effects)
            {
                bool const numericDamage = periodic
                    ? effect.ApplyAuraName == SPELL_AURA_PERIODIC_DAMAGE ||
                        effect.ApplyAuraName == SPELL_AURA_PERIODIC_LEECH
                    : effect.Effect == SPELL_EFFECT_SCHOOL_DAMAGE || effect.Effect == SPELL_EFFECT_HEALTH_LEECH ||
                        effect.Effect == SPELL_EFFECT_POWER_BURN || effect.ApplyAuraName == SPELL_AURA_DAMAGE_SHIELD ||
                        effect.ApplyAuraName == SPELL_AURA_PROC_TRIGGER_DAMAGE;
                if (!numericDamage)
                    continue;

                // Match SpellEffectInfo::CalcValue: explicit per-level values and a second
                // level-scaled trigger suppress its automatic creature-level multiplier.
                if (effect.RealPointsPerLevel != 0.0f)
                    return false;
                if (SpellInfo const* triggered = sSpellMgr->GetSpellInfo(effect.TriggerSpell))
                    if (triggered->HasAttribute(SPELL_ATTR0_SCALES_WITH_CREATURE_LEVEL))
                        return false;

                hasDamageEffect = true;
            }

            return hasDamageEffect;
        }

        float SpellMultiplier(Unit const* attacker, SpellInfo const* spell, bool periodic)
        {
            Creature const* creature = attacker ? attacker->ToCreature() : nullptr;
            if (!creature || !IsManagedEntry(creature->GetEntry()) || !ScalesNumericSpell(spell))
                return 1.0f;

            if (ScalingState const* state = creature->CustomData.Get<ScalingState>(STATE_KEY))
            {
                float multiplier = state->SpellMultiplier;
                if (!creature->IsControlledByPlayer() && UsesNativeLevelScaling(spell, periodic))
                    multiplier *= state->NativeSpellCompensation;
                return multiplier;
            }

            return 1.0f;
        }
    }

    bool IsManagedEntry(uint32 entry)
    {
        switch (entry)
        {
            case NPC_COREN:
            case NPC_ANTAGONIST:
            case NPC_ILSA:
            case NPC_MINION:
            case NPC_URSULA:
            case NPC_HORSEMAN:
            case NPC_HORSEMAN_HEAD:
            case NPC_PULSING_PUMPKIN:
            case NPC_PUMPKIN_FIEND:
            case NPC_AHUNE:
            case NPC_AHUNE_HEROIC:
            case NPC_FROZEN_CORE:
            case NPC_HAILSTONE:
            case NPC_COLDWAVE:
            case NPC_FROSTWIND:
                return true;
            default:
                return false;
        }
    }

    uint8 SelectBracket(Player* starter, WorldObject const* source, uint8 minimum)
    {
        if (!starter || !source || starter->GetLevel() < minimum || !source->FindMap()
            || starter->FindMap() != source->FindMap())
            return 0;

        uint8 highestLevel = starter->GetLevel();
        for (auto const& reference : source->GetMap()->GetPlayers())
            if (Player const* player = reference.GetSource())
                if (!player->IsGameMaster())
                    highestLevel = std::max(highestLevel, player->GetLevel());

        if (highestLevel >= 80)
            return 80;
        if (highestLevel >= 70)
            return 70;
        return 60;
    }

    uint16 LootMode(uint8 bracket)
    {
        switch (bracket)
        {
            case 60:
                return 4;
            case 70:
                return 2;
            case 80:
                return 1;
            default:
                return 0;
        }
    }

    uint8 GetBracket(Creature const* creature)
    {
        if (creature)
            if (ScalingState const* state = creature->CustomData.Get<ScalingState>(STATE_KEY))
                return state->Bracket;
        return 0;
    }

    void Apply(Creature* creature, uint8 bracket)
    {
        if (!creature || !IsManagedEntry(creature->GetEntry()) || !LootMode(bracket))
            return;

        CreatureTemplate const* profile = creature->GetCreatureTemplate();
        // The link copies absolute health both ways. Always share Ahune's health/class/rank
        // profile with his core; using the core's independent template changes boss health.
        bool ahuneHealth = creature->GetEntry() == NPC_AHUNE || creature->GetEntry() == NPC_AHUNE_HEROIC
            || creature->GetEntry() == NPC_FROZEN_CORE;
        if (ahuneHealth)
            if (CreatureTemplate const* ahune = sObjectMgr->GetCreatureTemplate(NPC_AHUNE))
                profile = ahune;

        uint8 const expansion = bracket == 80 ? 2 : bracket == 70 ? 1 : 0;
        uint8 const offset = LevelOffset(creature->GetEntry());
        uint8 const level = bracket + offset;
        CreatureBaseStats const* stats = sObjectMgr->GetCreatureBaseStats(level, profile->unit_class);
        CreatureBaseStats const* reference = sObjectMgr->GetCreatureBaseStats(80 + offset, profile->unit_class);
        uint32 const baseHealth = std::max<uint32>(1,
            uint32(std::ceil(stats->BaseHealth[expansion] * (ahuneHealth ? 40.0f : profile->ModHealth))));
        uint32 const health = BracketHealth(creature->GetEntry(), bracket,
            std::max<uint32>(1, uint32(baseHealth * HealthRate(profile->rank))));
        uint32 const mana = stats->GenerateMana(profile);
        float const baseDamage = stats->BaseDamage[expansion];

        ScalingState* state = creature->CustomData.GetDefault<ScalingState>(STATE_KEY);
        state->Bracket = bracket;
        state->SpellMultiplier = reference->BaseDamage[2] > 0.0f ? baseDamage / reference->BaseDamage[2] : 1.0f;
        // Native spell scaling uses the original template expansion and the unit's actual class,
        // not our selected expansion (nor Ahune's shared health profile). Undo only its extra
        // selected/reference level ratio; the desired expansion conversion above still applies.
        CreatureTemplate const* nativeProfile = creature->GetCreatureTemplate();
        CreatureBaseStats const* nativeStats = sObjectMgr->GetCreatureBaseStats(level, nativeProfile->unit_class);
        CreatureBaseStats const* nativeReference =
            sObjectMgr->GetCreatureBaseStats(80 + offset, nativeProfile->unit_class);
        float const nativeDamage = nativeStats->BaseDamage[nativeProfile->expansion];
        state->NativeSpellCompensation = nativeDamage > 0.0f
            ? nativeReference->BaseDamage[nativeProfile->expansion] / nativeDamage : 1.0f;

        creature->SetLevel(level);
        creature->SetLootMode(LootMode(bracket));
        creature->SetCreateHealth(health);
        creature->SetStatFlatModifier(UNIT_MOD_HEALTH, BASE_VALUE, float(health));
        creature->SetCreateMana(mana);
        creature->SetStatFlatModifier(UNIT_MOD_MANA, BASE_VALUE, float(mana));
        creature->SetStatFlatModifier(UNIT_MOD_ARMOR, BASE_VALUE, stats->GenerateArmor(profile));
        for (WeaponAttackType attack : {BASE_ATTACK, OFF_ATTACK, RANGED_ATTACK})
        {
            creature->SetBaseWeaponDamage(attack, MINDAMAGE, baseDamage);
            creature->SetBaseWeaponDamage(attack, MAXDAMAGE, baseDamage * 1.5f);
        }
        creature->SetStatFlatModifier(UNIT_MOD_ATTACK_POWER, BASE_VALUE, stats->AttackPower);
        creature->SetStatFlatModifier(UNIT_MOD_ATTACK_POWER_RANGED, BASE_VALUE, stats->RangedAttackPower);
        creature->UpdateAllStats();
        creature->SetHealth(creature->GetMaxHealth());
        creature->SetPower(POWER_MANA, creature->GetMaxPower(POWER_MANA));
        creature->ResetPlayerDamageReq();
    }

    class HolidaySpellScaling : public UnitScript
    {
    public:
        HolidaySpellScaling() : UnitScript("HolidaySpellScaling", true, {
            UNITHOOK_MODIFY_SPELL_DAMAGE_TAKEN,
            UNITHOOK_MODIFY_PERIODIC_DAMAGE_AURAS_TICK
        }) { }

        void ModifySpellDamageTaken(Unit* /*target*/, Unit* attacker, int32& damage,
            SpellInfo const* spell) override
        {
            if (damage > 0)
                if (float const multiplier = SpellMultiplier(attacker, spell, false); multiplier != 1.0f)
                    damage = int32(std::max(1.0, double(damage) * multiplier));
        }

        void ModifyPeriodicDamageAurasTick(Unit* /*target*/, Unit* attacker, uint32& damage,
            SpellInfo const* spell) override
        {
            if (damage)
                if (float const multiplier = SpellMultiplier(attacker, spell, true); multiplier != 1.0f)
                    damage = uint32(std::max(1.0, double(damage) * multiplier));
        }
    };
}

void AddSC_holiday_encounter_scaling()
{
    new HolidayEncounter::HolidaySpellScaling();
}
