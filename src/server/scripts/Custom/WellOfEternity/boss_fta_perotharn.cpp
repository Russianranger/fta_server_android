/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#include "well_of_eternity_raid.h"
#include "bot_ai.h"
#include "botmgr.h"
#include "bpet_ai.h"
#include "GlobalScript.h"
#include "InstanceScript.h"
#include "Log.h"
#include "Map.h"
#include "MotionMaster.h"
#include "MoveSpline.h"
#include "MoveSplineInit.h"
#include "ObjectAccessor.h"
#include "PathGenerator.h"
#include "Pet.h"
#include "Player.h"
#include "PlayerScript.h"
#include "ScriptedCreature.h"
#include "ScriptMgr.h"
#include "SpellAuraDefines.h"
#include "SpellInfo.h"
#include "SpellMgr.h"

#include <algorithm>
#include <cmath>
#include <unordered_set>

using namespace FTAWell;

namespace
{
    enum Events : uint32
    {
        EVENT_FEL_ERUPTION = 1,
        EVENT_SHADOW_CLEAVE,
        EVENT_CORRUPTING_TOUCH,
        EVENT_ILLIDAN_SWOOP,
        EVENT_END_DRAIN,
        EVENT_END_HUNT,
        EVENT_CHECK_ARENA,
        EVENT_BERSERK,
        EVENT_SHADOW_CLEAVE_IMPACT,
        EVENT_EYE_CHECK,
        EVENT_EYE_MOVE,
        EVENT_END_EASY_PREY,
        EVENT_SHADOW_WORD_PAIN,
        EVENT_SUMMON_EYES
    };

    enum LocalSpells : uint32
    {
        SPELL_PEROTHARN_SHADOW_WORD_PAIN = 939134,
        SPELL_PEROTHARN_DRAIN_LINK = 939133
    };

    struct DrainLink
    {
        ObjectGuid Caster;
        ObjectGuid Target;
    };

    enum Texts : uint8
    {
        SAY_AGGRO = 5,
        SAY_DRAIN_ESSENCE = 6,
        SAY_SHADOWS = 7,
        SAY_SPOTTED = 10,
        SAY_FRENZY = 12,
        SAY_DEATH = 13,
        SAY_ILLIDAN_INTERRUPT = 23,
        SAY_ILLIDAN_HIDE = 24,
        SAY_ILLIDAN_HUNTER_PREY = 26
    };

    enum class Phase : uint8
    {
        Combat,
        Drain,
        Hiding
    };

    Position const ArenaCenter = { 3335.07f, -4891.54f, 181.16f, 5.2883f };
    constexpr uint8 EyeCount = 8;
    constexpr float ArenaRadius = 65.0f;
    constexpr float EyeDetectionRadius = 4.0f;
    constexpr float EyeSearchRadius = ArenaRadius - EyeDetectionRadius - 1.0f;
    constexpr float EyeSearchSpeed = 7.0f;
    constexpr float EyeMinSearchLeg = 10.0f;
    constexpr float EyeMaxSearchLeg = 50.0f;
    constexpr float EyeMinDispersalRadius = 40.0f;
    constexpr float EyeMaxDispersalRadius = 50.0f;
    constexpr Seconds EyeSpawnDelay = 2s;
    constexpr Seconds EyeActivationDelay = 3s;
    constexpr int32 ShadowInvisibilityDetection = 1000;
    constexpr uint32 DrainDuration = 7000;
    constexpr uint32 HuntDuration = 20000;
    constexpr uint32 FelEruptionWarningMs = 3000;
    constexpr uint32 FrenziedFelEruptionWarningMs = 2000;
    constexpr int32 FelEruptionDamage = 4625;
    constexpr uint32 ShadowCleaveWarningMs = 1500;
    constexpr int32 ShadowCleaveDamage = 5625;
    constexpr float ShadowCleaveRange = 18.0f;
    constexpr float ShadowWordPainRange = 130.0f;
    constexpr uint32 InvisibleTriggerDisplay = 11686;

    // Roster pointers are used only in the current map update. Pets share their owner's hiding spell.
    std::vector<Unit*> HuntParticipants(Creature& source)
    {
        // The boss can enter this phase away from the arena center. A boss-centered scan would
        // otherwise exclude concealed participants on the opposite side from eye detection.
        std::vector<Unit*> targets = GetRaidTargets(&source, ArenaRadius * 2.0f);
        std::erase_if(targets, [](Unit const* target)
        {
            return target->GetExactDist2d(ArenaCenter) > ArenaRadius;
        });
        std::unordered_set<ObjectGuid> seen;
        for (Unit* target : targets)
            seen.insert(target->GetGUID());
        std::vector<Unit*> owners = targets;
        for (Unit* owner : owners)
        {
            Unit* pet = nullptr;
            if (Player* player = owner->ToPlayer())
                pet = player->GetPet();
            else if (owner->IsNPCBot())
                if (bot_ai* ai = owner->ToCreature()->GetBotAI())
                    pet = ai->GetBotsPet();
            if (pet && pet->IsInWorld() && pet->FindMap() == source.FindMap() && pet->IsAlive() &&
                source.InSamePhase(pet) && pet->GetExactDist2d(ArenaCenter) <= ArenaRadius &&
                seen.insert(pet->GetGUID()).second)
                targets.push_back(pet);
        }
        return targets;
    }

    bool HasLivingArenaPlayer(Creature const& source)
    {
        for (auto const& reference : source.GetMap()->GetPlayers())
            if (Player const* player = reference.GetSource())
                if (player->IsAlive() && !player->IsGameMaster() && source.InSamePhase(player) &&
                    player->GetExactDist2d(ArenaCenter) <= ArenaRadius)
                    return true;
        return false;
    }
}

struct boss_fta_perotharn : BossAI
{
    explicit boss_fta_perotharn(Creature* creature) : BossAI(creature, BOSS_PEROTHARN)
    {
        scheduler.SetValidator([] { return true; });
    }

    void Reset() override
    {
        CleanupEncounter();
        _Reset();
        _phase = Phase::Combat;
        _huntPerformed = false;
        _frenzied = false;
        me->SetVisible(true);
        me->SetCombatMovement(true);
        me->SetReactState(REACT_AGGRESSIVE);
        me->SetImmuneToAll(false);
    }

    void JustEngagedWith(Unit* /*who*/) override
    {
        if (!instance || !instance->CheckRequiredBosses(BOSS_PEROTHARN))
        {
            EnterEvadeMode(EVADE_REASON_SEQUENCE_BREAK);
            return;
        }
        _JustEngagedWith();
        Talk(SAY_AGGRO);
        ScheduleCombat();
        events.ScheduleEvent(EVENT_CHECK_ARENA, 2s);
        events.ScheduleEvent(EVENT_BERSERK, 8min);
    }

    uint32 GetData(uint32 type) const override
    {
        if (type == DATA_PEROTHARN_CLEAVE_WARNING)
            return _cleaving;
        if (type == DATA_PEROTHARN_HIDING)
            return _phase == Phase::Hiding && me->IsAlive() && me->IsEngaged();
        return type == DATA_BOSS_ATTACKABLE && _phase == Phase::Combat && me->IsAlive() && me->IsEngaged();
    }

    void SetGUID(ObjectGuid const& guid, int32 type) override
    {
        if (type != DATA_PEROTHARN_DISCOVERED || _phase != Phase::Hiding)
            return;
        Unit* target = ObjectAccessor::GetUnit(*me, guid);
        if (target && target->IsAlive() && target->IsInWorld() && target->FindMap() == me->FindMap())
            EndHunt(target);
    }

    void SpellHit(Unit* caster, SpellInfo const* spell) override
    {
        if (_phase == Phase::Drain && spell->Id == SPELL_ILLIDAN_ESSENCE_INTERRUPT &&
            caster && caster->GetEntry() == NPC_ILLIDAN)
            BeginHunt();
    }

    void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
    {
        CleanupEncounter();
        _phase = Phase::Combat;
        summons.DespawnAll();
        _EnterEvadeMode(why);
    }

    void JustDied(Unit* /*killer*/) override
    {
        CleanupEncounter();
        _phase = Phase::Combat;
        Talk(SAY_DEATH);
        _JustDied();
    }

    void JustSummoned(Creature* summon) override
    {
        if (summon->GetEntry() == EncounterTelegraph::HELPER_ENTRY)
            return;
        if (summon->GetEntry() == NPC_HUNTING_EYE || summon->GetEntry() == WORLD_TRIGGER)
            summons.Summon(summon);
        else
            BossAI::JustSummoned(summon);
        // Hunting eyes patrol by proximity without entering combat or becoming bot attack targets.
    }

    void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*type*/,
        SpellSchoolMask /*school*/) override
    {
        if (_phase != Phase::Combat)
        {
            damage = 0;
            return;
        }
        if (!_huntPerformed && me->HealthBelowPctDamaged(60, damage))
        {
            uint32 gateHealth = me->CountPctFromMaxHealth(60);
            damage = me->GetHealth() > gateHealth ? me->GetHealth() - gateHealth : 0;
            BeginDrain();
            return;
        }
        if (!_frenzied && me->HealthBelowPctDamaged(20, damage))
        {
            _frenzied = true;
            Talk(SAY_FRENZY);
            DoCastSelf(SPELL_PEROTHARN_ENDLESS_FRENZY, true);
        }
    }

    void UpdateAI(uint32 diff) override
    {
        if (!me->IsEngaged())
            return;
        if (!_preyGuid.IsEmpty() && (!ValidVictim() || me->GetVictim()->GetGUID() != _preyGuid))
            EndEasyPrey();
        if (_cleaving && (!ValidVictim() || me->HasUnitState(UNIT_STATE_LOST_CONTROL)))
            EndShadowCleave();
        if (_cleaving)
        {
            me->SetOrientation(_cleavePosition.GetOrientation());
            me->SetFacingTo(_cleavePosition.GetOrientation());
        }
        if (_phase == Phase::Combat && !_cleaving && !UpdateVictimWithGaze())
        {
            EndShadowCleave();
            return;
        }
        events.Update(diff);
        scheduler.Update(diff);
        while (uint32 eventId = events.ExecuteEvent())
        {
            switch (eventId)
            {
                case EVENT_FEL_ERUPTION:
                    FelEruption();
                    events.ScheduleEvent(EVENT_FEL_ERUPTION, _frenzied ? 7s : 10s);
                    break;
                case EVENT_SHADOW_CLEAVE:
                    ShadowCleave();
                    events.ScheduleEvent(EVENT_SHADOW_CLEAVE, 15s);
                    break;
                case EVENT_SHADOW_CLEAVE_IMPACT:
                    if (_cleaving && _phase == Phase::Combat && me->IsAlive() &&
                        !me->HasUnitState(UNIT_STATE_LOST_CONTROL))
                    {
                        me->SendPlaySpellVisual(SPELL_VISUAL_KIT_FTA_FEL_BOSS_SHOCKWAVE);
                        HitHazard(*me, _cleavePosition, EncounterTelegraph::Geometry::Cone,
                            EncounterTelegraph::Theme::Fel, ShadowCleaveRange, SPELL_FEL_IMPACT, ShadowCleaveDamage);
                    }
                    EndShadowCleave();
                    break;
                case EVENT_CORRUPTING_TOUCH:
                    if (Unit* victim = ValidVictim())
                        me->CastSpell(victim, SPELL_PEROTHARN_CORRUPTING_TOUCH, true);
                    events.ScheduleEvent(EVENT_CORRUPTING_TOUCH, 9s);
                    break;
                case EVENT_SHADOW_WORD_PAIN:
                    if (_phase == Phase::Combat)
                    {
                        for (Unit* target : GetRaidTargets(me, ShadowWordPainRange))
                            if (me->IsWithinLOSInMap(target) &&
                                me->CastSpell(target, SPELL_PEROTHARN_SHADOW_WORD_PAIN, true) == SPELL_CAST_OK)
                                _painGuids.insert(target->GetGUID());
                        events.ScheduleEvent(EVENT_SHADOW_WORD_PAIN, 26s);
                    }
                    break;
                case EVENT_END_DRAIN:
                    InterruptDrain();
                    break;
                case EVENT_ILLIDAN_SWOOP:
                    IllidanSwoop();
                    break;
                case EVENT_SUMMON_EYES:
                    SummonEyes();
                    break;
                case EVENT_END_HUNT:
                    EndHunt(nullptr);
                    break;
                case EVENT_END_EASY_PREY:
                    EndEasyPrey();
                    break;
                case EVENT_CHECK_ARENA:
                    if (me->GetDistance2d(ArenaCenter.GetPositionX(), ArenaCenter.GetPositionY()) > ArenaRadius ||
                        !HasLivingArenaPlayer(*me))
                    {
                        EnterEvadeMode(EVADE_REASON_BOUNDARY);
                        return;
                    }
                    events.ScheduleEvent(EVENT_CHECK_ARENA, 2s);
                    break;
                case EVENT_BERSERK:
                    DoCastSelf(SPELL_BERSERK, true);
                    break;
                default:
                    break;
            }
        }
        if (_phase == Phase::Combat && !_cleaving && !me->HasUnitState(UNIT_STATE_CASTING))
            DoMeleeAttackIfReady();
    }

private:
    Unit* ResolveParticipant(ObjectGuid guid) const
    {
        if (Unit* target = ObjectAccessor::GetUnit(*me, guid))
            return target;
        return guid.IsPlayer() ? ObjectAccessor::FindConnectedPlayer(guid) : nullptr;
    }

    void RemoveShadowWordPain()
    {
        for (ObjectGuid guid : _painGuids)
            if (Unit* target = ResolveParticipant(guid))
                target->RemoveAurasDueToSpell(SPELL_PEROTHARN_SHADOW_WORD_PAIN, me->GetGUID());
        _painGuids.clear();
    }

    void RemoveDrainLinks()
    {
        for (DrainLink const& link : _drainLinks)
        {
            if (Unit* target = ResolveParticipant(link.Target))
                target->RemoveAurasDueToSpell(SPELL_PEROTHARN_DRAIN_LINK, link.Caster);
            if (Creature* caster = ObjectAccessor::GetCreature(*me, link.Caster))
            {
                caster->InterruptNonMeleeSpells(true, SPELL_PEROTHARN_DRAIN_LINK);
                caster->DespawnOrUnsummon();
            }
        }
        _drainLinks.clear();
    }

    Unit* ValidVictim() const
    {
        Unit* victim = me->GetVictim();
        return victim && victim->IsAlive() && victim->IsInWorld() && victim->FindMap() == me->FindMap() &&
            me->InSamePhase(victim) ? victim : nullptr;
    }

    void CancelWarnings()
    {
        EndShadowCleave();
        scheduler.CancelAll();
        _warnings.Clear(*me);
    }

    void RemoveParticipantAuras()
    {
        RemoveDrainLinks();
        std::unordered_set<ObjectGuid> targets(_cloakedGuids.begin(), _cloakedGuids.end());
        for (Unit* target : HuntParticipants(*me))
            targets.insert(target->GetGUID());
        for (ObjectGuid guid : targets)
        {
            Unit* target = ObjectAccessor::GetUnit(*me, guid);
            // A tracked human may have transferred or started logging out before encounter cleanup.
            if (!target && guid.IsPlayer() &&
                std::find(_cloakedGuids.begin(), _cloakedGuids.end(), guid) != _cloakedGuids.end())
                target = ObjectAccessor::FindConnectedPlayer(guid);
            if (target)
            {
                target->RemoveAurasDueToSpell(SPELL_PEROTHARN_DRAIN_ESSENCE);
                target->RemoveAurasDueToSpell(SPELL_PEROTHARN_SHADOWCLOAK);
                target->RemoveAurasDueToSpell(SPELL_PEROTHARN_EASY_PREY);
            }
        }
        _cloakedGuids.clear();
    }

    void CleanupEncounter()
    {
        events.CancelEvent(EVENT_SUMMON_EYES);
        EndEasyPrey();
        CancelWarnings();
        RemoveShadowWordPain();
        RemoveParticipantAuras();
        for (Unit* target : HuntParticipants(*me))
            target->RemoveAurasDueToSpell(SPELL_PEROTHARN_CORRUPTING_TOUCH);
        me->InterruptNonMeleeSpells(true);
        me->RemoveAurasDueToSpell(SPELL_PEROTHARN_DRAIN_CHANNEL);
        me->RemoveAurasDueToSpell(SPELL_PEROTHARN_ENFEEBLED);
        me->RemoveAurasDueToSpell(SPELL_PEROTHARN_FEL_QUICKENING);
        me->RemoveAurasDueToSpell(SPELL_PEROTHARN_ENDLESS_FRENZY);
        me->RemoveAurasDueToSpell(SPELL_BERSERK);
        me->SetVisible(true);
        me->SetImmuneToAll(false);
        me->SetCombatMovement(true);
    }

    void ScheduleCombat()
    {
        events.ScheduleEvent(EVENT_FEL_ERUPTION, 5s);
        events.ScheduleEvent(EVENT_SHADOW_CLEAVE, 10s);
        events.ScheduleEvent(EVENT_CORRUPTING_TOUCH, 7s);
        events.ScheduleEvent(EVENT_SHADOW_WORD_PAIN, 12s);
    }

    void FelEruption()
    {
        std::vector<Unit*> targets = GetRaidTargets(me, ArenaRadius);
        uint32 count = std::min<uint32>(_frenzied ? 3 : 2, uint32(targets.size()));
        for (uint32 i = 0; i < count; ++i)
        {
            std::size_t index = urand(0, uint32(targets.size() - 1));
            Position impact = targets[index]->GetPosition();
            targets.erase(targets.begin() + index);
            uint32 const delay = _frenzied ? FrenziedFelEruptionWarningMs : FelEruptionWarningMs;
            WarnHazard(*me, _warnings, impact, EncounterTelegraph::Geometry::Circle,
                EncounterTelegraph::Theme::Void, 5.5f, delay);
            scheduler.Schedule(Milliseconds(delay), [this, impact](TaskContext)
            {
                if (me->IsAlive() && me->IsEngaged() && _phase == Phase::Combat)
                {
                    // The scaled explosion is cosmetic; damage is applied exactly once below.
                    me->CastSpell(impact.GetPositionX(), impact.GetPositionY(), impact.GetPositionZ(),
                        SPELL_PEROTHARN_VOID_ERUPTION, true);
                    HitHazard(*me, impact, EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Theme::Void,
                        5.5f, SPELL_SHADOW_IMPACT, FelEruptionDamage);
                }
            });
        }
    }

    void ShadowCleave()
    {
        Unit* victim = ValidVictim();
        if (_cleaving || _phase != Phase::Combat || !victim ||
            me->HasUnitState(UNIT_STATE_LOST_CONTROL | UNIT_STATE_CASTING))
            return;
        _cleavePosition = me->GetPosition();
        _cleavePosition.SetOrientation(me->GetAngle(victim));
        _cleaving = true;
        me->SetCombatMovement(false);
        me->StopMoving();
        me->GetMotionMaster()->MoveIdle();
        me->SetOrientation(_cleavePosition.GetOrientation());
        me->SetFacingTo(_cleavePosition.GetOrientation());
        _cleaveRootApplied = !me->HasUnitState(UNIT_STATE_ROOT);
        if (_cleaveRootApplied)
            me->SetControlled(true, UNIT_STATE_ROOT);
        WarnHazard(*me, _cleaveWarnings, _cleavePosition, EncounterTelegraph::Geometry::Cone,
            EncounterTelegraph::Theme::Fel, ShadowCleaveRange, ShadowCleaveWarningMs);
        events.ScheduleEvent(EVENT_SHADOW_CLEAVE_IMPACT, Milliseconds(ShadowCleaveWarningMs));
    }

    void EndShadowCleave()
    {
        events.CancelEvent(EVENT_SHADOW_CLEAVE_IMPACT);
        _cleaveWarnings.Clear(*me);
        if (!_cleaving)
            return;
        _cleaving = false;
        if (_cleaveRootApplied)
        {
            _cleaveRootApplied = false;
            me->SetControlled(false, UNIT_STATE_ROOT);
        }
        me->SetCombatMovement(true);
        if (me->IsAlive() && me->IsEngaged() && _phase == Phase::Combat &&
            !me->HasUnitState(UNIT_STATE_LOST_CONTROL))
            if (Unit* victim = ValidVictim())
                me->GetMotionMaster()->MoveChase(victim);
    }

    void BeginDrain()
    {
        _phase = Phase::Drain;
        _huntPerformed = true;
        CancelWarnings();
        events.CancelEvent(EVENT_FEL_ERUPTION);
        events.CancelEvent(EVENT_SHADOW_CLEAVE);
        events.CancelEvent(EVENT_CORRUPTING_TOUCH);
        events.CancelEvent(EVENT_SHADOW_WORD_PAIN);
        // Combat damage must stop before Illidan conceals the raid.
        RemoveShadowWordPain();
        me->InterruptNonMeleeSpells(true);
        me->SetReactState(REACT_PASSIVE);
        me->SetImmuneToAll(true, true);
        me->SetCombatMovement(false);
        me->AttackStop();
        me->StopMoving();
        me->GetMotionMaster()->MoveIdle();
        Talk(SAY_DRAIN_ESSENCE);
        for (Unit* target : HuntParticipants(*me))
        {
            me->AddAura(SPELL_PEROTHARN_DRAIN_ESSENCE, target);
            _cloakedGuids.push_back(target->GetGUID());
            // Each invisible caster provides one native beam endpoint. The boss-owned aura
            // remains the only source of Drain's stun and periodic damage.
            if (Creature* beam = me->SummonCreature(WORLD_TRIGGER, me->GetPosition(),
                TEMPSUMMON_TIMED_DESPAWN, DrainDuration + 1000))
            {
                beam->SetDisplayId(InvisibleTriggerDisplay);
                beam->SetFaction(me->GetFaction());
                beam->SetReactState(REACT_PASSIVE);
                beam->SetImmuneToAll(true);
                beam->SetIsCombatDisallowed(true);
                beam->GetMotionMaster()->MoveIdle();
                beam->SetFacingToObject(target);
                _drainLinks.push_back({ beam->GetGUID(), target->GetGUID() });
                beam->CastSpell(target, SPELL_PEROTHARN_DRAIN_LINK, true);
            }
        }
        DoCastSelf(SPELL_PEROTHARN_DRAIN_CHANNEL);
        events.ScheduleEvent(EVENT_ILLIDAN_SWOOP, 6s);
        events.ScheduleEvent(EVENT_END_DRAIN, Milliseconds(DrainDuration));
    }

    void IllidanSwoop()
    {
        if (_phase != Phase::Drain)
            return;
        if (Creature* illidan = GetActor(*me, NPC_ILLIDAN))
        {
            illidan->AI()->Talk(SAY_ILLIDAN_INTERRUPT);
            if (illidan->IsAlive() && me->IsWithinLOSInMap(illidan))
            {
                Position landing = me->GetFirstCollisionPosition(4.0f,
                    me->GetAngle(illidan) - me->GetOrientation());
                illidan->GetMotionMaster()->MoveJump(landing, 25.0f, 12.0f);
            }
        }
    }

    void InterruptDrain()
    {
        if (_phase != Phase::Drain)
            return;
        if (Creature* illidan = GetActor(*me, NPC_ILLIDAN))
        {
            // The phase's DamageTaken guard remains active during this synchronous friendly action.
            // Native INTERRUPT_CAST ends the still-running channel before its eight-second duration expires.
            me->SetImmuneToAll(false);
            illidan->CastSpell(me, SPELL_ILLIDAN_ESSENCE_INTERRUPT, true);
        }
        if (_phase == Phase::Drain)
        {
            LOG_WARN("scripts.woe", "Peroth'arn's Illidan interrupt did not land; recovering the hide sequence.");
            BeginHunt();
        }
    }

    void BeginHunt()
    {
        if (_phase != Phase::Drain)
            return;
        me->SetImmuneToAll(true, true);
        if (Creature* illidan = GetActor(*me, NPC_ILLIDAN))
            illidan->AI()->Talk(SAY_ILLIDAN_HIDE);
        me->InterruptNonMeleeSpells(true);
        me->RemoveAurasDueToSpell(SPELL_PEROTHARN_DRAIN_CHANNEL);
        RemoveParticipantAuras();
        _phase = Phase::Hiding;
        for (Unit* target : HuntParticipants(*me))
        {
            target->AddAura(SPELL_PEROTHARN_SHADOWCLOAK, target);
            _cloakedGuids.push_back(target->GetGUID());
        }
        Talk(SAY_SHADOWS);
        me->SetVisible(false);
        events.ScheduleEvent(EVENT_SUMMON_EYES, EyeSpawnDelay);
        me->TextEmote("Avoid the hunting eyes. Illidan's shadows conceal the raid for twenty seconds.",
            nullptr, true);
        events.ScheduleEvent(EVENT_END_HUNT, Milliseconds(HuntDuration));
    }

    void SummonEyes()
    {
        if (!GetData(DATA_PEROTHARN_HIDING))
            return;
        // The whole raid is concealed before the eyes appear together and fan out from the center.
        float const firstAngle = frand(0.0f, float(M_PI) * 2.0f);
        uint32 eyes = 0;
        for (uint8 i = 0; i < EyeCount; ++i)
        {
            Position position = ArenaCenter;
            position.SetOrientation(firstAngle + float(M_PI) * 2.0f * i / EyeCount);
            if (me->SummonCreature(NPC_HUNTING_EYE, position, TEMPSUMMON_TIMED_DESPAWN, HuntDuration + 1000))
                ++eyes;
        }
        if (eyes != EyeCount)
            EnterEvadeMode(EVADE_REASON_OTHER);
    }

    void EndHunt(Unit* discovered)
    {
        if (_phase != Phase::Hiding)
            return;
        _phase = Phase::Combat;
        events.CancelEvent(EVENT_SUMMON_EYES);
        events.CancelEvent(EVENT_END_HUNT);
        RemoveParticipantAuras();
        summons.DespawnAll();
        me->SetVisible(true);
        me->SetImmuneToAll(false);
        me->SetReactState(REACT_AGGRESSIVE);
        me->SetCombatMovement(true);
        if (discovered)
        {
            Talk(SAY_SPOTTED);
            // Easy Prey exposes its target even if another stealth or invisibility spell remains.
            // AddAura does not run the hostile-spell hit path that normally removes class stealth.
            discovered->RemoveAurasByType(SPELL_AURA_MOD_STEALTH);
            discovered->RemoveAurasByType(SPELL_AURA_MOD_INVISIBILITY);
            me->AddAura(SPELL_PEROTHARN_EASY_PREY, discovered);
            DoCastSelf(SPELL_PEROTHARN_FEL_QUICKENING, true);
            Position landing = discovered->GetPosition();
            _preyGuid = discovered->GetGUID();
            me->EngageWithTarget(discovered);
            // Keep attacking the discovered participant while stunned instead of immediately
            // selecting the previous tank's higher threat on the next update.
            SetGazeOn(discovered);
            SpellInfo const* preySpell = sSpellMgr->GetSpellInfo(SPELL_PEROTHARN_EASY_PREY);
            uint32 const preyDuration = preySpell && preySpell->GetMaxDuration() > 0 ?
                uint32(preySpell->GetMaxDuration()) : 6000;
            events.ScheduleEvent(EVENT_END_EASY_PREY, Milliseconds(preyDuration));
            me->TextEmote("An eye has discovered its prey! Peroth'arn leaps from the shadows to attack!",
                discovered, true);
            // Eye detection uses native LOS; native jump movement then overrides the initial chase.
            me->GetMotionMaster()->MoveJump(landing, 22.0f, 10.0f);
        }
        else
        {
            DoCastSelf(SPELL_PEROTHARN_ENFEEBLED, true);
            if (Creature* illidan = GetActor(*me, NPC_ILLIDAN))
                illidan->AI()->Talk(SAY_ILLIDAN_HUNTER_PREY);
            me->TextEmote("The hunter became the prey! Peroth'arn is enfeebled for fifteen seconds.",
                nullptr, true);
            if (Unit* victim = me->SelectVictim())
                AttackStart(victim);
        }
        ScheduleCombat();
    }

    void EndEasyPrey()
    {
        events.CancelEvent(EVENT_END_EASY_PREY);
        if (_preyGuid.IsEmpty())
            return;
        _preyGuid.Clear();
        me->SetReactState(REACT_AGGRESSIVE);
    }

    EncounterTelegraph::Collection _warnings;
    EncounterTelegraph::Collection _cleaveWarnings;
    std::vector<ObjectGuid> _cloakedGuids;
    std::vector<DrainLink> _drainLinks;
    std::unordered_set<ObjectGuid> _painGuids;
    ObjectGuid _preyGuid;
    Position _cleavePosition;
    Phase _phase = Phase::Combat;
    bool _cleaving = false;
    bool _cleaveRootApplied = false;
    bool _huntPerformed = false;
    bool _frenzied = false;
};

struct npc_fta_hunting_eye : ScriptedAI
{
    explicit npc_fta_hunting_eye(Creature* creature) : ScriptedAI(creature) { }

    void Reset() override
    {
        events.Reset();
        _dispersing = true;
        // Invisible participants can see Units only when those Units also detect their invisibility.
        me->m_invisibilityDetect.AddFlag(INVISIBILITY_GENERAL);
        me->m_invisibilityDetect.SetValue(INVISIBILITY_GENERAL, ShadowInvisibilityDetection);
        // Drain-stunned participants need time to react when an Eye appears beside them.
        events.ScheduleEvent(EVENT_EYE_CHECK, EyeActivationDelay);
        events.ScheduleEvent(EVENT_EYE_MOVE, 1ms);
        me->SetReactState(REACT_PASSIVE);
        me->SetImmuneToAll(true, true);
        me->SetUnitFlag(UNIT_FLAG_NON_ATTACKABLE);
        me->GetMotionMaster()->MoveIdle();
    }

    void AttackStart(Unit* /*target*/) override { }

    uint32 GetData(uint32 type) const override
    {
        if (type != DATA_PEROTHARN_HIDING)
            return 0;
        Creature* boss = GetActor(*me, NPC_PEROTHARN);
        return boss && boss->AI()->GetData(DATA_PEROTHARN_HIDING);
    }

    void UpdateAI(uint32 diff) override
    {
        events.Update(diff);
        Creature* boss = GetActor(*me, NPC_PEROTHARN);
        if (!boss || !boss->AI()->GetData(DATA_PEROTHARN_HIDING))
            return;
        while (uint32 eventId = events.ExecuteEvent())
        {
            if (eventId == EVENT_EYE_MOVE)
            {
                if (me->movespline->Finalized())
                    SearchArena();
                events.ScheduleEvent(EVENT_EYE_MOVE, 200ms);
            }
            else if (eventId == EVENT_EYE_CHECK)
            {
                events.ScheduleEvent(EVENT_EYE_CHECK, 200ms);
                for (Unit* target : HuntParticipants(*boss))
                    if (me->GetExactDist2d(target) <= EyeDetectionRadius &&
                        std::abs(me->GetPositionZ() - target->GetPositionZ()) <= 5.0f &&
                        me->IsWithinLOSInMap(target))
                    {
                        if (target->IsNPCBotPet())
                        {
                            bot_pet_ai* ai = target->ToCreature()->GetBotPetAI();
                            if (Creature* owner = ai ? ai->GetPetsOwner() : nullptr)
                                target = owner;
                        }
                        else if (target->IsPet())
                            if (Unit* owner = target->GetCharmerOrOwner())
                                target = owner;
                        boss->AI()->SetGUID(target->GetGUID(), DATA_PEROTHARN_DISCOVERED);
                        return;
                    }
            }
        }
    }

private:
    void SearchArena()
    {
        // Native random movement walks between a fixed ring of points and pauses for 4-8 seconds.
        // Choose fresh arena destinations and keep sweeping, with collision/path checks for pillars.
        for (uint8 attempt = 0; attempt < 12; ++attempt)
        {
            // Each eye starts in its own sector; later patrols remain randomized across the arena.
            float const angle = _dispersing ? me->GetOrientation() + frand(-float(M_PI) / 16.0f,
                float(M_PI) / 16.0f) : frand(0.0f, float(M_PI) * 2.0f);
            float const radius = _dispersing ? frand(EyeMinDispersalRadius, EyeMaxDispersalRadius) :
                EyeSearchRadius * std::sqrt(frand(0.0f, 1.0f));
            Position destination = ArenaCenter;
            destination.m_positionX += radius * std::cos(angle);
            destination.m_positionY += radius * std::sin(angle);
            float const distance = me->GetExactDist2d(destination);
            if (distance < EyeMinSearchLeg || distance > EyeMaxSearchLeg)
                continue;
            me->UpdateAllowedPositionZ(destination.m_positionX, destination.m_positionY, destination.m_positionZ);
            if (std::abs(destination.GetPositionZ() - ArenaCenter.GetPositionZ()) > 5.0f)
                continue;
            PathGenerator path(me);
            path.SetPathLengthLimit(EyeMaxSearchLeg * 1.5f);
            if (!path.CalculatePath(destination.GetPositionX(), destination.GetPositionY(),
                destination.GetPositionZ(), false) ||
                path.GetPathType() & (PATHFIND_NOPATH | PATHFIND_INCOMPLETE | PATHFIND_SHORT | PATHFIND_FARFROMPOLY))
                continue;
            auto const& points = path.GetPath();
            if (points.size() < 2)
                continue;
            bool blocked = false;
            for (std::size_t i = 1; i < points.size(); ++i)
                if (std::abs(points[i].z - ArenaCenter.GetPositionZ()) > 5.0f ||
                    ArenaCenter.GetExactDist2d(points[i].x, points[i].y) > ArenaRadius ||
                    !me->GetMap()->isInLineOfSight(points[i - 1].x, points[i - 1].y, points[i - 1].z + 2.0f,
                        points[i].x, points[i].y, points[i].z + 2.0f, me->GetPhaseMask(),
                        LINEOFSIGHT_ALL_CHECKS, VMAP::ModelIgnoreFlags::Nothing))
                {
                    blocked = true;
                    break;
                }
            if (blocked)
                continue;
            Movement::MoveSplineInit movement(me);
            movement.MovebyPath(points);
            movement.SetWalk(false);
            movement.SetVelocity(EyeSearchSpeed);
            movement.Launch();
            _dispersing = false;
            return;
        }
    }

    bool _dispersing = true;
};

class global_fta_perotharn_shadowcloak : public GlobalScript
{
public:
    global_fta_perotharn_shadowcloak() : GlobalScript("global_fta_perotharn_shadowcloak",
        { GLOBALHOOK_ON_LOAD_SPELL_CUSTOM_ATTR }) { }

    void OnLoadSpellCustomAttr(SpellInfo* spell) override
    {
        // SpellMgr adds cast interruption to invisibility spells after reading spell_dbc.
        // This encounter's shroud lasts until detection or the hunt ends, including self buffs.
        if (spell && spell->Id == SPELL_PEROTHARN_SHADOWCLOAK)
            spell->AuraInterruptFlags &= ~AURA_INTERRUPT_FLAG_CAST;
    }
};

class player_fta_perotharn_drain_cleanup : public PlayerScript
{
public:
    player_fta_perotharn_drain_cleanup() : PlayerScript("player_fta_perotharn_drain_cleanup",
        { PLAYERHOOK_ON_BEFORE_LOGOUT, PLAYERHOOK_ON_LOGIN, PLAYERHOOK_ON_MAP_CHANGED }) { }

    void OnPlayerBeforeLogout(Player* player) override { RemoveOwnedDrain(player); }
    void OnPlayerLogin(Player* player) override { RemoveOwnedDrain(player); }
    void OnPlayerMapChanged(Player* player) override { RemoveOwnedDrain(player); }

private:
    static void RemoveOwnedDrain(Player* player)
    {
        if (!player)
            return;
        auto remove = [](Unit* target)
        {
            if (!target)
                return;
            // Successful map insertion ends the old encounter; creature GUIDs are map-specific.
            // Explicit aura removal also clears the native stun; never clear another spell's control state.
            target->RemoveAurasDueToSpell(SPELL_PEROTHARN_DRAIN_ESSENCE);
        };
        remove(player);
        if (!player->IsInWorld() || !player->FindMap())
            return;
        if (Pet* pet = player->GetPet())
            if (pet->IsInWorld() && pet->FindMap() && pet->GetOwnerGUID() == player->GetGUID())
                remove(pet);
        if (!player->HaveBot())
            return;
        for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
        {
            if (!bot || bot->GetGUID() != guid || !bot->IsNPCBot() || !bot->IsInWorld() || !bot->FindMap())
                continue;
            bot_ai* ai = bot->GetBotAI();
            if (!ai || ai->GetBotOwner() != player || ai->IsDuringTeleport())
                continue;
            remove(bot);
            if (Creature* pet = ai->GetBotsPet())
                if (pet->IsNPCBotPet() && pet->IsInWorld() && pet->FindMap())
                    if (bot_pet_ai* petAI = pet->GetBotPetAI())
                        if (petAI->GetPetsOwner() == bot)
                            remove(pet);
        }
    }
};

void AddSC_boss_fta_perotharn()
{
    RegisterCreatureAI(boss_fta_perotharn);
    RegisterCreatureAI(npc_fta_hunting_eye);
    new global_fta_perotharn_shadowcloak();
    new player_fta_perotharn_drain_cleanup();
}
