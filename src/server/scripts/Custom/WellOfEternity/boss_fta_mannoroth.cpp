/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#include "well_of_eternity_raid.h"
#include "MannorothFirestorm.h"
#include "bot_ai.h"
#include "CreatureScript.h"
#include "DBCStores.h"
#include "GameObject.h"
#include "Group.h"
#include "InstanceScript.h"
#include "Log.h"
#include "MotionMaster.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "ScriptedCreature.h"
#include "ScriptedGossip.h"
#include "ScriptMgr.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"
#include "TemporarySummon.h"
#include "ThreatManager.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

using namespace FTAWell;

namespace
{
    using EncounterTelegraph::Geometry;
    using EncounterTelegraph::Purpose;
    using EncounterTelegraph::Theme;

    enum Events : uint32
    {
        EVENT_WATCH_ENCOUNTER = 1,
        EVENT_FIRESTORM,
        EVENT_RESOLVE_FIRESTORM,
        EVENT_FEL_CLEAVE,
        EVENT_PORTAL_WAVE,
        EVENT_FEL_NOVA_SOAK,
        EVENT_RESOLVE_FEL_NOVA_SOAK,
        EVENT_BERSERK,
        EVENT_BLADE_REMINDER,
        EVENT_MAGISTRIKE,
        EVENT_RESOLVE_MAGISTRIKE,
        EVENT_DEMON_STRIKE,
        EVENT_PORTAL_BACKLASH,
        EVENT_RESOLVE_BACKLASH,
        EVENT_ILLIDAN_CHALLENGE,
        EVENT_TYRANDE_DEFENSE,
        EVENT_BLADE_DIALOGUE,
        EVENT_PORTAL_DIALOGUE,
        EVENT_PORTAL_HELP,
        EVENT_ALLY_SHOT,
        EVENT_ALLY_CHANNEL,
        EVENT_BLADE_FLIGHT_TIMEOUT,
        EVENT_BLADE_GUIDE,
        EVENT_PORTAL_OVERRUN,
        EVENT_FINALE_TIMEOUT,
        EVENT_WITHERING_FLAMES,
        EVENT_PREPARE_FINALE,
        EVENT_BAT_RIDER_SHOT
    };

    enum Phase : uint32
    {
        PHASE_READY,
        PHASE_CAPTAIN,
        PHASE_BLADE,
        PHASE_EXPOSED,
        PHASE_PORTAL,
        PHASE_COMPLETE
    };

    enum LocalData : uint32
    {
        DATA_BLADE_READY = 100,
        DATA_EMBED_BLADE,
        DATA_FINALE_ACTIVE,
        DATA_ALLY_OPPONENT,
        DATA_BLADE_FLYING,
        DATA_BLADE_IMPACT,
        DATA_ALLY_PORTAL,
        DATA_FINALE_STAGED
    };

    enum LocalActions : int32
    {
        ACTION_STOP_FINALE_COMBAT = 100,
        ACTION_FAIL_FINALE,
        ACTION_LAUNCH_BLADE,
        ACTION_START_BAT_RIDER_COMBAT
    };

    enum BladePoints : uint32
    {
        POINT_BLADE_APEX = 1,
        POINT_BLADE_IMPACT
    };

    enum MannorothTexts : uint8
    {
        SAY_MANNOROTH_INTRO = 0,
        SAY_MANNOROTH_NETHER_PORTAL = 3,
        SAY_MANNOROTH_BLADE = 4,
        SAY_MANNOROTH_STAGE_THREE = 5,
        SAY_MANNOROTH_BURNING_EYES = 7,
        SAY_MANNOROTH_DEATH_THROES = 9
    };

    enum VarothenTexts : uint8
    {
        SAY_VAROTHEN_AGGRO = 1,
        SAY_VAROTHEN_DEATH = 2
    };

    enum AllyTexts : uint8
    {
        SAY_ILLIDAN_HANDLE_VAROTHEN = 10,
        SAY_ILLIDAN_SWORD_PIERCED = 11,
        SAY_ILLIDAN_STILL_CONNECTED = 13,
        SAY_TYRANDE_HANDLE_DEMONS = 4,
        SAY_TYRANDE_HOLD_THEM = 8,
        SAY_MALFURION_CANNOT_BREAK = 1
    };

    constexpr float ArenaRange = 125.0f;
    constexpr float FelNovaSoakRadius = 10.0f;
    constexpr float FelNovaMinimumDistance = 20.0f;
    constexpr float FelNovaMaximumDistance = 40.0f;
    constexpr float FelNovaMinimumSeparation = 18.0f;
    constexpr uint32 FelNovaSoakDurationMs = 6000;
    constexpr uint32 PortalBacklashWarningMs = 3500;
    constexpr int32 PortalBacklashDamage = 6750;
    constexpr uint32 MagistrikeWarningMs = 2000;
    constexpr int32 MagistrikeDamage = 5375;
    constexpr float MagistrikeRadius = 6.0f;
    constexpr float PortalBacklashRadius = 8.0f;
    // Native escort faction 1665 is friendly to both player factions and hostile to faction 14 demons.
    constexpr uint32 FinaleCombatFaction = 1665;
    constexpr float IllidanOpeningThreat = 100000.0f;
    constexpr float DefenderOpeningThreat = 10000.0f;
    constexpr float BladeFlightSpeed = 24.0f;
    constexpr float BladeImpactHeight = 6.0f;
    constexpr float BladeImpactDistance = 3.0f;
    constexpr uint32 PortalDemonCap = 9;
    constexpr uint32 AchievementWithoutTheBlade = 60107;
    constexpr float AllyShotRange = 100.0f;

    // CPP map 939 placement for Varo'then; portal/refuge floors derive from ShatterCore's shore staging.
    Position const VarothenPosition = { 3319.67f, -5716.47f, 16.1771f, 2.68781f };
    std::array<Position, 2> const BatRiderPositions = {{
        { 3310.67f, -5710.47f, 20.18f, 2.68781f },
        { 3328.67f, -5710.47f, 20.18f, 2.68781f }
    }};
    Position const SuppressedPortalPosition = { 3314.0f, -5646.0f, 22.06f, 4.2f };
    std::array<Position, 3> const PortalPositions = {{
        { 3339.50f, -5698.00f, 13.00f, 4.60f },
        { 3368.15f, -5740.50f, 14.92f, 2.65f },
        { 3340.35f, -5752.08f, 15.16f, 2.65f }
    }};

    void AllyTalk(Creature& source, uint32 entry, uint8 group)
    {
        if (Creature* actor = GetActor(source, entry))
            if (actor->IsAIEnabled)
                actor->AI()->Talk(group);
    }

    Creature* GetFinaleOwner(Creature* creature)
    {
        if (TempSummon* summon = creature->ToTempSummon())
            if (Creature* owner = summon->GetSummonerCreatureBase())
                if (owner->GetEntry() == NPC_MANNOROTH && owner->IsAIEnabled)
                    return owner;

        return nullptr;
    }

    bool IsFinaleActive(Creature* creature)
    {
        Creature* owner = GetFinaleOwner(creature);
        return owner && owner->IsAlive() && owner->AI()->GetData(DATA_FINALE_ACTIVE);
    }

    Position BladeImpactPosition(Creature const& boss)
    {
        Position position = boss.GetPosition();
        position.m_positionZ += BladeImpactHeight;
        return position;
    }

    Player* RaidDamageOwner(Unit* attacker)
    {
        if (!attacker)
            return nullptr;
        if (Player* player = attacker->GetCharmerOrOwnerPlayerOrPlayerItself())
            return player;
        if (attacker->IsNPCBotOrPet())
        {
            Unit* bot = attacker->IsNPCBotPet() ? attacker->GetCreator() : attacker;
            if (bot && bot->IsNPCBot())
                if (bot_ai* ai = bot->ToCreature()->GetBotAI())
                    return ai->GetBotOwner();
        }
        return nullptr;
    }
}

struct boss_fta_mannoroth : BossAI
{
    explicit boss_fta_mannoroth(Creature* creature) : BossAI(creature, BOSS_MANNOROTH)
    {
        me->SetCombatMovement(true);
    }

    void Reset() override
    {
        ClearEncounterEffects();
        _phase = PHASE_READY;
        _varothen.Clear();
        _blade.Clear();
        _bladeUser.Clear();
        _emptyChecks = 0;
        _portalWave = 0;
        _failure = false;
        _raidDamageDone = false;
        _swordUsed = false;
        _bladeFlying = false;
        _overrun = false;
        me->SetCombatMovement(true);
        me->SetReactState(REACT_AGGRESSIVE);
        _Reset();
        _batRiders.fill(ObjectGuid::Empty);
        events.ScheduleEvent(EVENT_PREPARE_FINALE, 1s);
    }

    void MoveInLineOfSight(Unit* who) override
    {
        if (instance && instance->GetData(DATA_FINALE_READY) &&
            (_phase != PHASE_READY || (who && (who->IsPlayer() || who->IsNPCBot()))))
            BossAI::MoveInLineOfSight(who);
    }

    void AttackStart(Unit* target) override
    {
        if (!target || !target->IsAlive() || !target->IsInWorld() || target->FindMap() != me->FindMap() ||
            !me->InSamePhase(target) || !me->IsValidAttackTarget(target))
            return;
        if (_phase == PHASE_READY && (!instance || !instance->GetData(DATA_FINALE_READY) ||
            (!target->IsPlayer() && !target->IsNPCBot())))
            return;
        BossAI::AttackStart(target);
    }

    void JustEngagedWith(Unit* /*who*/) override
    {
        if (!instance || !instance->GetData(DATA_FINALE_READY) || !instance->GetData(DATA_SHORE_READY) ||
            instance->GetBossState(BOSS_AZSHARA) != DONE || _phase != PHASE_READY)
        {
            EnterEvadeMode(EVADE_REASON_OTHER);
            return;
        }

        _phase = PHASE_CAPTAIN;
        _JustEngagedWith();
        if (instance->GetBossState(BOSS_MANNOROTH) != IN_PROGRESS)
            return;

        events.CancelEvent(EVENT_PREPARE_FINALE);
        if (!PrepareOpeningForces() || !OpenFelPortals() || !BeginAllyCombat())
        {
            EnterEvadeMode(EVADE_REASON_OTHER);
            return;
        }

        Talk(SAY_MANNOROTH_INTRO);

        if (Creature* captain = ObjectAccessor::GetCreature(*me, _varothen))
            captain->AI()->DoZoneInCombat(captain, ArenaRange);
        for (ObjectGuid guid : _batRiders)
            if (Creature* rider = ObjectAccessor::GetCreature(*me, guid))
                rider->AI()->DoAction(ACTION_START_BAT_RIDER_COMBAT);

        events.ScheduleEvent(EVENT_WATCH_ENCOUNTER, 2s);
        events.ScheduleEvent(EVENT_ILLIDAN_CHALLENGE, 5s);
        events.ScheduleEvent(EVENT_TYRANDE_DEFENSE, 10s);
        events.ScheduleEvent(EVENT_PORTAL_WAVE, 8s);
        events.ScheduleEvent(EVENT_FIRESTORM, 9s);
        events.ScheduleEvent(EVENT_FEL_NOVA_SOAK, 14s);
        events.ScheduleEvent(EVENT_BERSERK, 9min);
        events.ScheduleEvent(EVENT_FINALE_TIMEOUT, 10min);
        events.ScheduleEvent(EVENT_WITHERING_FLAMES, 15s);
    }

    void DamageTaken(Unit* attacker, uint32& damage, DamageEffectType /*damageType*/,
        SpellSchoolMask /*school*/) override
    {
        if ((_phase != PHASE_BLADE && _phase != PHASE_EXPOSED && _phase != PHASE_PORTAL) || _failure ||
            (instance && instance->GetData(DATA_FINALE_WIPE)))
        {
            damage = 0;
            return;
        }

        if (!_raidDamageDone && damage)
            if (Player* player = RaidDamageOwner(attacker))
                if (player->IsInWorld() && player->FindMap() == me->FindMap() && !player->IsGameMaster() &&
                    me->InSamePhase(player) && me->IsWithinDistInMap(player, ArenaRange))
                {
                    _raidDamageDone = true;
                    me->SetLootRecipient(player);
                    // The raid must land a real hit before allied NPC damage can award the kill.
                    me->LowerPlayerDamageReq(me->GetMaxHealth(), true, player->GetLevel());
                }
        if (!_raidDamageDone && damage >= me->GetHealth())
            damage = me->GetHealth() - 1;

        if ((_phase == PHASE_BLADE || _phase == PHASE_EXPOSED) && me->HealthBelowPctDamaged(30, damage))
            OpenNetherTear();
    }

    void JustSummoned(Creature* summon) override
    {
        // The blade and cosmetic telegraphs must never acquire threat or become raid-wipe witnesses.
        if (summon->GetEntry() == NPC_MAGICAL_BLADE)
            summons.Summon(summon);
        else if (summon->GetEntry() != EncounterTelegraph::HELPER_ENTRY)
            BossAI::JustSummoned(summon);
    }

    void SummonedCreatureDies(Creature* summon, Unit* /*killer*/) override
    {
        if (_phase != PHASE_CAPTAIN || summon->GetGUID() != _varothen)
            return;

        _phase = PHASE_BLADE;
        _bladePosition = summon->GetPosition();
        SummonBlade();
        events.ScheduleEvent(EVENT_BLADE_REMINDER, 12s);
        events.ScheduleEvent(EVENT_FEL_CLEAVE, 7s);
    }

    void SummonedCreatureDespawn(Creature* summon) override
    {
        if (summon->GetEntry() == NPC_VAROTHEN && summon->IsAIEnabled)
            summon->AI()->Reset();
        BossAI::SummonedCreatureDespawn(summon);
    }

    uint32 GetData(uint32 type) const override
    {
        if (type == DATA_BOSS_ATTACKABLE)
            return me->IsAlive() && _phase >= PHASE_BLADE && _phase <= PHASE_PORTAL;
        if (type == DATA_BLADE_READY)
            return !_swordUsed && _phase >= PHASE_BLADE && _phase <= PHASE_PORTAL;
        if (type == DATA_BLADE_FLYING)
            return _bladeFlying;
        if (type == DATA_FINALE_ACTIVE)
            return _phase >= PHASE_CAPTAIN && _phase <= PHASE_PORTAL;
        if (type == DATA_FINALE_STAGED)
            return _phase == PHASE_READY && instance && instance->GetData(DATA_FINALE_READY);
        return 0;
    }

    void SetGUID(ObjectGuid const& guid, int32 type) override
    {
        if (type == DATA_BLADE_IMPACT)
        {
            EmbedBlade(guid);
            return;
        }
        if (type != DATA_EMBED_BLADE || !GetData(DATA_BLADE_READY) || !instance ||
            instance->GetBossState(BOSS_MANNOROTH) != IN_PROGRESS || _failure ||
            instance->GetData(DATA_FINALE_WIPE))
            return;

        Player* player = ObjectAccessor::GetPlayer(*me, guid);
        Creature* blade = ObjectAccessor::GetCreature(*me, _blade);
        if (!player || !blade || !blade->IsAlive() || !blade->IsAIEnabled || !player->IsAlive() ||
            !player->IsInWorld() ||
            player->IsGameMaster() ||
            player->FindMap() != me->FindMap() || !blade->IsWithinDistInMap(player, 6.0f) ||
            !blade->InSamePhase(player) || !blade->IsWithinLOSInMap(player) ||
            !me->IsWithinDistInMap(player, ArenaRange))
            return;

        // Throwing the sword forfeits the challenge even if Mannoroth dies before it arrives.
        _swordUsed = true;
        _bladeFlying = true;
        _bladeUser = player->GetGUID();
        events.CancelEvent(EVENT_BLADE_REMINDER);
        events.ScheduleEvent(EVENT_BLADE_FLIGHT_TIMEOUT, 12s);
        player->SetFacingToObject(me);
        player->HandleEmoteCommand(EMOTE_ONESHOT_ATTACK_THROWN);
        blade->AI()->DoAction(ACTION_LAUNCH_BLADE);
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_FAIL_FINALE && _phase >= PHASE_CAPTAIN && _phase <= PHASE_PORTAL)
            _failure = true;
    }

    void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
    {
        bool const wasActive = _phase >= PHASE_CAPTAIN && _phase <= PHASE_PORTAL;
        _phase = PHASE_READY;
        ClearEncounterEffects();
        BossAI::EnterEvadeMode(why);
        if (wasActive && instance)
            instance->SetData(DATA_FINALE_RESET, 1);
    }

    void JustDied(Unit* /*killer*/) override
    {
        if (_raidDamageDone && !_swordUsed && !_failure && instance &&
            !instance->GetData(DATA_FINALE_WIPE) && instance->GetBossState(BOSS_MANNOROTH) == IN_PROGRESS)
            if (AchievementEntry const* achievement = sAchievementStore.LookupEntry(AchievementWithoutTheBlade))
                for (auto const& ref : me->GetMap()->GetPlayers())
                    if (Player* player = ref.GetSource())
                        if (!player->IsGameMaster() && player->InSamePhase(me) &&
                            player->IsAtGroupRewardDistance(me) && (player == me->GetLootRecipient() ||
                                (player->GetGroup() && player->GetGroup() == me->GetLootRecipientGroup())))
                            player->CompletedAchievement(achievement);
        _phase = PHASE_COMPLETE;
        ClearEncounterEffects();
        Talk(SAY_MANNOROTH_DEATH_THROES);
        _JustDied();
    }

    void UpdateAI(uint32 diff) override
    {
        if (_phase == PHASE_READY)
        {
            events.Update(diff);
            if (events.ExecuteEvent() == EVENT_PREPARE_FINALE)
            {
                if (instance && instance->GetData(DATA_FINALE_READY))
                    PrepareOpeningForces();
                events.ScheduleEvent(EVENT_PREPARE_FINALE, 1s);
            }
            return;
        }
        if (_phase == PHASE_COMPLETE)
            return;

        if (_failure || (instance && instance->GetData(DATA_FINALE_WIPE)))
        {
            EnterEvadeMode(EVADE_REASON_OTHER);
            return;
        }

        // These timers also run while Illidan occupies Mannoroth and while a raid tank is being replaced.
        events.Update(diff);
        while (uint32 eventId = events.ExecuteEvent())
        {
            switch (eventId)
            {
                case EVENT_WATCH_ENCOUNTER:
                    if (!WatchEncounter())
                        return;
                    events.ScheduleEvent(EVENT_WATCH_ENCOUNTER, 2s);
                    break;
                case EVENT_FIRESTORM:
                    WarnFirestorm();
                    events.ScheduleEvent(EVENT_FIRESTORM, _phase == PHASE_PORTAL ? 13s : 18s);
                    break;
                case EVENT_WITHERING_FLAMES:
                    DoCastAOE(SPELL_MANNOROTH_WITHERING_FLAMES, true);
                    events.ScheduleEvent(EVENT_WITHERING_FLAMES, 15s);
                    break;
                case EVENT_RESOLVE_FIRESTORM:
                    ResolveFirestorm();
                    break;
                case EVENT_FEL_CLEAVE:
                    HitFrontal(*me, 22.0f, SPELL_FEL_IMPACT, 6000);
                    events.ScheduleEvent(EVENT_FEL_CLEAVE, 15s);
                    break;
                case EVENT_PORTAL_WAVE:
                    SummonPortalWave();
                    events.ScheduleEvent(EVENT_PORTAL_WAVE, _phase == PHASE_PORTAL ? 21s : 32s);
                    break;
                case EVENT_FEL_NOVA_SOAK:
                    BeginFelNovaSoak();
                    events.ScheduleEvent(EVENT_FEL_NOVA_SOAK, 20s);
                    break;
                case EVENT_RESOLVE_FEL_NOVA_SOAK:
                    ResolveFelNovaSoak();
                    break;
                case EVENT_BERSERK:
                    Talk(SAY_MANNOROTH_BURNING_EYES);
                    DoCastSelf(SPELL_BERSERK, true);
                    break;
                case EVENT_BLADE_REMINDER:
                    SummonBlade();
                    me->TextEmote("Varo'then's blade lies on the ground. Take it to break Mannoroth's armor!",
                        nullptr, true);
                    events.ScheduleEvent(EVENT_BLADE_REMINDER, 20s);
                    break;
                case EVENT_PORTAL_BACKLASH:
                    WarnPortalBacklash();
                    events.ScheduleEvent(EVENT_PORTAL_BACKLASH, 22s);
                    break;
                case EVENT_RESOLVE_BACKLASH:
                    HitHazard(*me, _backlashPosition, Geometry::Circle, Theme::Void, PortalBacklashRadius,
                        SPELL_SHADOW_IMPACT, PortalBacklashDamage);
                    break;
                case EVENT_BLADE_FLIGHT_TIMEOUT:
                    EnterEvadeMode(EVADE_REASON_OTHER);
                    return;
                case EVENT_PORTAL_OVERRUN:
                    _overrun = false;
                    if (_phase == PHASE_PORTAL && LivingPortalDemons() >= PortalDemonCap)
                    {
                        EnterEvadeMode(EVADE_REASON_OTHER);
                        return;
                    }
                    break;
                case EVENT_FINALE_TIMEOUT:
                    EnterEvadeMode(EVADE_REASON_OTHER);
                    return;
                case EVENT_ILLIDAN_CHALLENGE:
                    AllyTalk(*me, NPC_ILLIDAN_FINALE, SAY_ILLIDAN_HANDLE_VAROTHEN);
                    break;
                case EVENT_TYRANDE_DEFENSE:
                    AllyTalk(*me, NPC_TYRANDE, SAY_TYRANDE_HANDLE_DEMONS);
                    break;
                case EVENT_BLADE_DIALOGUE:
                    AllyTalk(*me, NPC_ILLIDAN_FINALE, SAY_ILLIDAN_SWORD_PIERCED);
                    break;
                case EVENT_PORTAL_DIALOGUE:
                    AllyTalk(*me, NPC_ILLIDAN_FINALE, SAY_ILLIDAN_STILL_CONNECTED);
                    break;
                case EVENT_PORTAL_HELP:
                    AllyTalk(*me, NPC_MALFURION, SAY_MALFURION_CANNOT_BREAK);
                    break;
                default:
                    break;
            }
        }

        if (UpdateVictim())
            DoMeleeAttackIfReady();
    }

private:
    void ClearEncounterEffects()
    {
        me->RemoveAurasDueToSpell(SPELL_MANNOROTH_PIERCED_ARMOR);
        if (instance)
        {
            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_MANNOROTH_WITHERING_FLAMES);
            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_MANNOROTH_FIRE_NOVA);
        }
        events.Reset();
        scheduler.CancelAll();
        _warnings.Clear(*me);
        _soakWarning.Clear();
        _hasSoakPosition = false;
        _firestorm.clear();
        _firestormStep = 0;
        for (uint32 entry : { NPC_ILLIDAN_FINALE, NPC_TYRANDE, NPC_MALFURION })
            if (Creature* actor = GetActor(*me, entry))
                if (actor->IsAIEnabled)
                    actor->AI()->DoAction(ACTION_STOP_FINALE_COMBAT);
        for (ObjectGuid guid : _portals)
            if (GameObject* portal = ObjectAccessor::GetGameObject(*me, guid))
                portal->Delete();
        _portals.fill(ObjectGuid::Empty);
        if (GameObject* portal = ObjectAccessor::GetGameObject(*me, _suppressedPortal))
            portal->Delete();
        _suppressedPortal.Clear();
        for (ObjectGuid guid : _powerUps)
            PowerUps::DespawnPowerUp(*me, guid);
        _powerUps.clear();
        _bladeFlying = false;
        _failure = false;
        _overrun = false;
    }

    bool WatchEncounter()
    {
        if (!instance || instance->GetBossState(BOSS_MANNOROTH) != IN_PROGRESS ||
            instance->GetData(DATA_FINALE_WIPE) || _failure ||
            me->GetExactDist2d(me->GetHomePosition()) > 75.0f)
        {
            EnterEvadeMode(EVADE_REASON_BOUNDARY);
            return false;
        }

        for (uint32 entry : { NPC_ILLIDAN_FINALE, NPC_TYRANDE, NPC_MALFURION })
        {
            Creature* actor = GetActor(*me, entry);
            if (!actor || !actor->IsAlive())
            {
                EnterEvadeMode(EVADE_REASON_OTHER);
                return false;
            }
        }

        if (HasLivingPlayer(*me, ArenaRange))
            _emptyChecks = 0;
        else if (++_emptyChecks >= 3)
        {
            EnterEvadeMode(EVADE_REASON_NO_HOSTILES);
            return false;
        }

        if (_phase == PHASE_CAPTAIN)
        {
            Creature* captain = ObjectAccessor::GetCreature(*me, _varothen);
            if (!captain || !captain->IsAlive())
            {
                EnterEvadeMode(EVADE_REASON_OTHER);
                return false;
            }
        }
        if (_bladeFlying && !ObjectAccessor::GetCreature(*me, _blade))
        {
            EnterEvadeMode(EVADE_REASON_OTHER);
            return false;
        }
        if (_phase == PHASE_PORTAL)
        {
            if (LivingPortalDemons() < PortalDemonCap)
            {
                events.CancelEvent(EVENT_PORTAL_OVERRUN);
                _overrun = false;
            }
            else if (!_overrun)
            {
                _overrun = true;
                events.ScheduleEvent(EVENT_PORTAL_OVERRUN, 20s);
            }
        }
        return true;
    }

    bool PrepareOpeningForces()
    {
        if (!ObjectAccessor::GetCreature(*me, _varothen))
        {
            Creature* captain = me->SummonCreature(NPC_VAROTHEN, VarothenPosition,
                TEMPSUMMON_CORPSE_TIMED_DESPAWN, 10000);
            if (!captain)
                return false;
            _varothen = captain->GetGUID();
        }
        for (size_t i = 0; i < BatRiderPositions.size(); ++i)
            if (!ObjectAccessor::GetCreature(*me, _batRiders[i]))
            {
                Creature* rider = me->SummonCreature(NPC_FINALE_BAT_RIDER, BatRiderPositions[i],
                    TEMPSUMMON_CORPSE_TIMED_DESPAWN, 10000);
                if (!rider)
                    return false;
                _batRiders[i] = rider->GetGUID();
            }
        return true;
    }

    bool OpenFelPortals()
    {
        for (size_t i = 0; i < PortalPositions.size(); ++i)
        {
            Position const& position = PortalPositions[i];
            GameObject* portal = me->SummonGameObject(GO_FINALE_FEL_PORTAL,
                position.GetPositionX(), position.GetPositionY(), position.GetPositionZ(),
                position.GetOrientation(), 0.0f, 0.0f, std::sin(position.GetOrientation() / 2.0f),
                std::cos(position.GetOrientation() / 2.0f), 0);
            if (!portal)
                return false;
            _portals[i] = portal->GetGUID();
        }
        Position const& position = SuppressedPortalPosition;
        GameObject* portal = me->SummonGameObject(GO_MALFURION_FEL_PORTAL,
            position.GetPositionX(), position.GetPositionY(), position.GetPositionZ(),
            position.GetOrientation(), 0.0f, 0.0f, std::sin(position.GetOrientation() / 2.0f),
            std::cos(position.GetOrientation() / 2.0f), 0);
        if (!portal)
            return false;
        _suppressedPortal = portal->GetGUID();
        return true;
    }

    bool BeginAllyCombat()
    {
        for (uint32 entry : { NPC_ILLIDAN_FINALE, NPC_TYRANDE, NPC_MALFURION })
        {
            Creature* actor = GetActor(*me, entry);
            if (!actor || !actor->IsAlive() || !actor->IsAIEnabled || !me->InSamePhase(actor))
                return false;
            if (entry == NPC_MALFURION)
                actor->AI()->SetGUID(_suppressedPortal, DATA_ALLY_PORTAL);
            actor->AI()->SetGUID(me->GetGUID(), DATA_ALLY_OPPONENT);
        }
        Creature* illidan = GetActor(*me, NPC_ILLIDAN_FINALE);
        if (!illidan || !me->IsValidAttackTarget(illidan) || !illidan->IsValidAttackTarget(me))
            return false;
        me->GetThreatMgr().AddThreat(illidan, IllidanOpeningThreat, nullptr, true, true);
        BossAI::AttackStart(illidan);
        return true;
    }

    void EmbedBlade(ObjectGuid guid)
    {
        if (!_bladeFlying || guid != _blade || !instance || _failure ||
            instance->GetData(DATA_FINALE_WIPE) || instance->GetBossState(BOSS_MANNOROTH) != IN_PROGRESS)
            return;
        Creature* blade = ObjectAccessor::GetCreature(*me, guid);
        if (!blade || !blade->IsAlive() || blade->FindMap() != me->FindMap() || !me->InSamePhase(blade) ||
            blade->GetExactDist(BladeImpactPosition(*me)) > BladeImpactDistance)
            return;

        _bladeFlying = false;
        if (_phase == PHASE_BLADE)
            _phase = PHASE_EXPOSED;
        events.CancelEvent(EVENT_BLADE_FLIGHT_TIMEOUT);
        Talk(SAY_MANNOROTH_BLADE);
        events.ScheduleEvent(EVENT_BLADE_DIALOGUE, 3s);
        blade->CastCustomSpell(SPELL_FEL_IMPACT, SPELLVALUE_BASE_POINT0, int32(me->GetMaxHealth() / 10), me, true);
        // Credit the player who threw the blade, including normal player-owned debuff display filters.
        // Its damage bonus, duration and negative aura flag remain entirely in the native DBC.
        Unit* caster = ObjectAccessor::GetPlayer(*me, _bladeUser);
        if (!caster || caster->FindMap() != me->FindMap())
            caster = me;
        if (!caster->AddAura(SPELL_MANNOROTH_PIERCED_ARMOR, me))
            LOG_ERROR("scripts.well", "Mannoroth {} could not apply Pierced Armor after blade impact",
                me->GetGUID().ToString());
        _bladeUser.Clear();
        blade->DespawnOrUnsummon(2s);
        _blade.Clear();
        SpawnAid(PowerUps::Type::BerserkerBlade, _bladePosition);
    }

    void SummonBlade()
    {
        if (!GetData(DATA_BLADE_READY) || ObjectAccessor::GetCreature(*me, _blade))
            return;

        if (Creature* blade = me->SummonCreature(NPC_MAGICAL_BLADE, _bladePosition,
            TEMPSUMMON_MANUAL_DESPAWN))
        {
            _blade = blade->GetGUID();
            blade->TextEmote("Varo'then's magical blade falls to the ground! Click it to strike Mannoroth.",
                nullptr, true);
        }
    }

    void WarnFirestorm()
    {
        if (GetRaidTargets(me, ArenaRange).empty())
            return;

        events.CancelEvent(EVENT_RESOLVE_FIRESTORM);
        for (FirestormCircle const& circle : _firestorm)
            EncounterTelegraph::DespawnTelegraph(*me, circle.Warning);
        _firestorm.clear();
        _firestormStep = 0;
        _firestormSpell = _phase == PHASE_PORTAL ? SPELL_MANNOROTH_PORTAL_FIRESTORM : SPELL_MANNOROTH_FIRESTORM;
        Position const origin = me->GetPosition();
        float const heading = frand(0.0f, 2.0f * float(M_PI));
        for (unsigned step = 0; step < Firestorm::Steps; ++step)
        {
            for (unsigned arm = 0; arm < Firestorm::Arms; ++arm)
            {
                auto const offset = Firestorm::CircleOffset(arm, step, heading);
                Position position = origin;
                position.m_positionX += offset.X;
                position.m_positionY += offset.Y;
                me->UpdateAllowedPositionZ(position.GetPositionX(), position.GetPositionY(), position.m_positionZ);
                ObjectGuid const warning = _warnings.Spawn(*me, position, Geometry::Circle, Purpose::Danger,
                    Theme::Fel, Firestorm::Radius, Firestorm::WarningMs + step * Firestorm::StepDelayMs + 1000);
                _firestorm.push_back({ position, warning });
            }
        }
        events.ScheduleEvent(EVENT_RESOLVE_FIRESTORM, Milliseconds(Firestorm::WarningMs));
    }

    void ResolveFirestorm()
    {
        if (_firestorm.empty() || _firestormStep >= Firestorm::Steps)
            return;

        // Each wave shares the captured floor positions, even if Mannoroth has moved since warning.
        for (unsigned arm = 0; arm < Firestorm::Arms; ++arm)
        {
            FirestormCircle const& circle = _firestorm[_firestormStep * Firestorm::Arms + arm];
            if (circle.Warning.IsEmpty())
                continue;
            EncounterTelegraph::DespawnTelegraph(*me, circle.Warning);
            me->CastSpell(circle.Location.GetPositionX(), circle.Location.GetPositionY(),
                circle.Location.GetPositionZ(), _firestormSpell, true);
        }
        if (++_firestormStep < Firestorm::Steps)
            events.ScheduleEvent(EVENT_RESOLVE_FIRESTORM, Milliseconds(Firestorm::StepDelayMs));
        else
            _firestorm.clear();
    }

    bool ChooseFelNovaPosition()
    {
        for (unsigned attempt = 0; attempt < 16; ++attempt)
        {
            Position const position = me->GetFirstCollisionPosition(
                frand(FelNovaMinimumDistance, FelNovaMaximumDistance), frand(0.0f, 2.0f * float(M_PI)));
            float const distance = me->GetExactDist2d(position);
            if (distance < FelNovaMinimumDistance || distance > FelNovaMaximumDistance + 0.1f ||
                std::abs(position.GetPositionZ() - me->GetPositionZ()) > 5.0f ||
                (_hasSoakPosition && position.GetExactDist2d(_soakPosition) < FelNovaMinimumSeparation))
                continue;
            _soakPosition = position;
            _hasSoakPosition = true;
            return true;
        }
        return false;
    }

    void BeginFelNovaSoak()
    {
        EncounterTelegraph::DespawnTelegraph(*me, _soakWarning);
        _soakWarning.Clear();
        events.CancelEvent(EVENT_RESOLVE_FEL_NOVA_SOAK);
        if (!ChooseFelNovaPosition())
            return;
        _soakWarning = _warnings.Spawn(*me, _soakPosition, Geometry::Circle, Purpose::Soak, Theme::Nature,
            FelNovaSoakRadius, FelNovaSoakDurationMs);
        // Never punish the raid for a failed warning summon.
        if (!_soakWarning.IsEmpty())
        {
            me->Talk("Fel Nova! Enter the green circle within six seconds!", CHAT_MSG_RAID_BOSS_EMOTE,
                LANG_UNIVERSAL, ArenaRange, nullptr);
            events.RescheduleEvent(EVENT_RESOLVE_FEL_NOVA_SOAK, Milliseconds(FelNovaSoakDurationMs));
        }
    }

    void ResolveFelNovaSoak()
    {
        if (_soakWarning.IsEmpty())
            return;
        EncounterTelegraph::DespawnTelegraph(*me, _soakWarning);
        _soakWarning.Clear();

        for (Unit* target : GetRaidTargets(me, ArenaRange))
            if (target->IsPlayer() && !target->ToPlayer()->IsBeingTeleported() &&
                target->GetExactDist2d(_soakPosition) <= FelNovaSoakRadius &&
                std::abs(target->GetPositionZ() - _soakPosition.GetPositionZ()) <= 4.0f)
                return;

        // Both casts use the failed circle's destination. Cast-linked spells discard that destination.
        me->CastSpell(_soakPosition.GetPositionX(), _soakPosition.GetPositionY(),
            _soakPosition.GetPositionZ(), SPELL_MANNOROTH_FIRE_NOVA_VISUAL, true);
        me->CastSpell(_soakPosition.GetPositionX(), _soakPosition.GetPositionY(),
            _soakPosition.GetPositionZ(), SPELL_MANNOROTH_FIRE_NOVA, true);
    }

    void SpawnAid(PowerUps::Type type, Position const& position)
    {
        ObjectGuid guid = SpawnRaidPowerUp(*me, type, position);
        if (!guid.IsEmpty())
            _powerUps.push_back(guid);
    }

    void OpenNetherTear()
    {
        _phase = PHASE_PORTAL;
        Talk(SAY_MANNOROTH_STAGE_THREE);
        events.RescheduleEvent(EVENT_PORTAL_WAVE, 2s);
        events.ScheduleEvent(EVENT_PORTAL_BACKLASH, 8s);
        events.ScheduleEvent(EVENT_PORTAL_DIALOGUE, 11s);
        events.ScheduleEvent(EVENT_PORTAL_HELP, 18s);
    }

    uint32 LivingPortalDemons() const
    {
        uint32 alive = 0;
        for (ObjectGuid guid : summons)
            if (Creature* demon = ObjectAccessor::GetCreature(*me, guid))
                if (demon->GetEntry() == NPC_FINALE_DEMON && demon->IsAlive())
                    ++alive;
        return alive;
    }

    void SummonPortalWave()
    {
        uint32 const alive = LivingPortalDemons();
        uint32 const cap = _phase == PHASE_PORTAL ? PortalDemonCap : 6;
        uint32 const desired = _phase == PHASE_PORTAL ? 3 : 2;
        if (alive >= cap)
            return;

        if (_portalWave++ == 0)
            Talk(SAY_MANNOROTH_NETHER_PORTAL);

        for (uint32 i = 0; i < std::min(desired, cap - alive); ++i)
        {
            size_t const index = (_portalWave + i) % PortalPositions.size();
            if (!ObjectAccessor::GetGameObject(*me, _portals[index]))
                continue;
            Position const& position = PortalPositions[index];
            if (Creature* demon = me->SummonCreature(NPC_FINALE_DEMON, position,
                TEMPSUMMON_CORPSE_TIMED_DESPAWN, 3000))
            {
                demon->AI()->DoZoneInCombat(demon, ArenaRange);
                uint32 const defenderEntry = _phase == PHASE_PORTAL ? NPC_MALFURION : NPC_TYRANDE;
                if (Creature* defender = GetActor(*me, defenderEntry))
                    if (defender->IsAlive() && demon->IsValidAttackTarget(defender))
                    {
                        demon->GetThreatMgr().AddThreat(defender, DefenderOpeningThreat, nullptr, true, true);
                        demon->AI()->AttackStart(defender);
                    }
            }
        }
    }

    void WarnPortalBacklash()
    {
        std::vector<Unit*> const targets = GetRaidTargets(me, ArenaRange);
        if (targets.empty())
            return;

        Unit* target = targets[urand(0, static_cast<uint32>(targets.size() - 1))];
        _backlashPosition = target->GetPosition();
        WarnHazard(*me, _warnings, _backlashPosition, Geometry::Circle, Theme::Void,
            PortalBacklashRadius, PortalBacklashWarningMs);
        events.ScheduleEvent(EVENT_RESOLVE_BACKLASH, Milliseconds(PortalBacklashWarningMs));
    }

    EncounterTelegraph::Collection _warnings;
    struct FirestormCircle
    {
        Position Location;
        ObjectGuid Warning;
    };

    std::vector<FirestormCircle> _firestorm;
    unsigned _firestormStep = 0;
    uint32 _firestormSpell = SPELL_MANNOROTH_FIRESTORM;
    std::vector<ObjectGuid> _powerUps;
    std::array<ObjectGuid, PortalPositions.size()> _portals{};
    std::array<ObjectGuid, BatRiderPositions.size()> _batRiders{};
    ObjectGuid _suppressedPortal;
    ObjectGuid _soakWarning;
    ObjectGuid _varothen;
    ObjectGuid _blade;
    ObjectGuid _bladeUser;
    Position _bladePosition;
    Position _backlashPosition;
    Position _soakPosition;
    Phase _phase = PHASE_READY;
    uint32 _emptyChecks = 0;
    uint32 _portalWave = 0;
    bool _failure = false;
    bool _raidDamageDone = false;
    bool _swordUsed = false;
    bool _bladeFlying = false;
    bool _overrun = false;
    bool _hasSoakPosition = false;
};

struct npc_fta_varothen : ScriptedAI
{
    explicit npc_fta_varothen(Creature* creature) : ScriptedAI(creature) { }

    void Reset() override
    {
        events.Reset();
        _warnings.Clear(*me);
    }

    void JustEngagedWith(Unit* who) override
    {
        if (Creature* owner = GetFinaleOwner(me))
            if (!owner->AI()->GetData(DATA_FINALE_ACTIVE))
                owner->AI()->AttackStart(who);
        Talk(SAY_VAROTHEN_AGGRO);
        events.ScheduleEvent(EVENT_MAGISTRIKE, 8s);
    }

    void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
    {
        events.Reset();
        _warnings.Clear(*me);
        if (Creature* owner = GetFinaleOwner(me))
            if (owner->AI()->GetData(DATA_FINALE_ACTIVE))
            {
                owner->AI()->EnterEvadeMode(why);
                return;
            }
        ScriptedAI::EnterEvadeMode(why);
    }

    void JustDied(Unit* /*killer*/) override
    {
        events.Reset();
        _warnings.Clear(*me);
        Talk(SAY_VAROTHEN_DEATH);
    }

    void UpdateAI(uint32 diff) override
    {
        if (!IsFinaleActive(me))
        {
            if (Creature* owner = GetFinaleOwner(me))
                if (owner->AI()->GetData(DATA_FINALE_STAGED))
                    return;
            me->DespawnOrUnsummon();
            return;
        }

        if (!UpdateVictim())
            return;

        events.Update(diff);
        while (uint32 eventId = events.ExecuteEvent())
        {
            if (eventId == EVENT_MAGISTRIKE)
            {
                if (Unit* victim = me->GetVictim())
                {
                    _strikePosition = victim->GetPosition();
                    WarnHazard(*me, _warnings, _strikePosition, Geometry::Circle, Theme::Arcane,
                        MagistrikeRadius, MagistrikeWarningMs);
                    events.ScheduleEvent(EVENT_RESOLVE_MAGISTRIKE, Milliseconds(MagistrikeWarningMs));
                }
                events.ScheduleEvent(EVENT_MAGISTRIKE, 13s);
            }
            else if (eventId == EVENT_RESOLVE_MAGISTRIKE)
                HitHazard(*me, _strikePosition, Geometry::Circle, Theme::Arcane, MagistrikeRadius,
                    SPELL_ARCANE_IMPACT, MagistrikeDamage);
        }
        DoMeleeAttackIfReady();
    }

private:
    EncounterTelegraph::Collection _warnings;
    Position _strikePosition;
};

struct npc_fta_finale_bat_rider : ScriptedAI
{
    explicit npc_fta_finale_bat_rider(Creature* creature) : ScriptedAI(creature) { }

    void Reset() override
    {
        events.Reset();
        _acquireTimer = 0;
    }

    void AttackStart(Unit* who) override
    {
        if (who && me->IsValidAttackTarget(who))
            AttackStartCaster(who, 30.0f);
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_START_BAT_RIDER_COMBAT && IsFinaleActive(me))
        {
            AcquireTarget();
            events.RescheduleEvent(EVENT_BAT_RIDER_SHOT, 2s);
        }
    }

    void JustEngagedWith(Unit* who) override
    {
        if (Creature* owner = GetFinaleOwner(me))
            if (!owner->AI()->GetData(DATA_FINALE_ACTIVE))
                owner->AI()->AttackStart(who);
        events.RescheduleEvent(EVENT_BAT_RIDER_SHOT, 2s);
    }

    void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
    {
        // Losing one airborne add's target must not reset the whole raid. The boss owns wipe detection.
        if (IsFinaleActive(me))
        {
            me->AttackStop();
            _acquireTimer = 0;
            return;
        }
        ScriptedAI::EnterEvadeMode(why);
    }

    void UpdateAI(uint32 diff) override
    {
        if (!IsFinaleActive(me))
        {
            if (Creature* owner = GetFinaleOwner(me))
                if (owner->AI()->GetData(DATA_FINALE_STAGED))
                    return;
            me->DespawnOrUnsummon();
            return;
        }
        events.Update(diff);
        if (_acquireTimer <= diff)
        {
            if (!me->GetVictim() || !me->GetVictim()->IsAlive())
                AcquireTarget();
            _acquireTimer = 1000;
        }
        else
            _acquireTimer -= diff;
        if (!UpdateVictim())
            return;
        if (me->HasUnitState(UNIT_STATE_CASTING))
            return;
        if (events.ExecuteEvent() == EVENT_BAT_RIDER_SHOT)
        {
            SpellCastResult const result = DoCastVictim(SPELL_BAT_RIDER_FLAME);
            // Caster chase restores range/line of sight; retry a failed shot without losing the event.
            events.ScheduleEvent(EVENT_BAT_RIDER_SHOT, result == SPELL_CAST_OK ? 4s : 1s);
        }
    }

private:
    void AcquireTarget()
    {
        Unit* nearest = nullptr;
        for (Unit* target : GetRaidTargets(me, ArenaRange))
            if (me->IsValidAttackTarget(target))
            {
                me->EngageWithTarget(target);
                if (!nearest || me->GetExactDist(target) < me->GetExactDist(nearest))
                    nearest = target;
            }
        // Tyrande is already fighting the portal forces. This also gives the staged riders an
        // opponent when the pull begins with allies before the raid has entered their threat lists.
        if (!nearest)
            if (Creature* defender = GetActor(*me, NPC_TYRANDE))
                if (defender->IsAlive() && me->InSamePhase(defender) &&
                    me->IsWithinDistInMap(defender, ArenaRange) && me->IsValidAttackTarget(defender))
                    nearest = defender;
        if (nearest)
            AttackStart(nearest);
    }

    uint32 _acquireTimer = 0;
};

struct npc_fta_finale_demon : ScriptedAI
{
    explicit npc_fta_finale_demon(Creature* creature) : ScriptedAI(creature) { }

    void Reset() override
    {
        events.Reset();
    }

    void JustEngagedWith(Unit* /*who*/) override
    {
        events.ScheduleEvent(EVENT_DEMON_STRIKE, 7s);
    }

    void UpdateAI(uint32 diff) override
    {
        if (!IsFinaleActive(me))
        {
            me->DespawnOrUnsummon();
            return;
        }
        if (!UpdateVictim())
            return;

        events.Update(diff);
        if (events.ExecuteEvent() == EVENT_DEMON_STRIKE)
        {
            if (Unit* victim = me->GetVictim())
                me->CastCustomSpell(SPELL_FEL_IMPACT, SPELLVALUE_BASE_POINT0, 1800, victim, true);
            events.ScheduleEvent(EVENT_DEMON_STRIKE, 9s);
        }
        DoMeleeAttackIfReady();
    }
};

struct npc_fta_finale_ally : ScriptedAI
{
    explicit npc_fta_finale_ally(Creature* creature) : ScriptedAI(creature)
    {
        me->SetReactState(REACT_PASSIVE);
        me->SetCombatMovement(true);
    }

    void Reset() override
    {
        StopFinaleCombat();
    }

    void MoveInLineOfSight(Unit* /*who*/) override { }

    void AttackStart(Unit* target) override
    {
        Creature* boss = Opponent();
        if (me->GetEntry() == NPC_ILLIDAN_FINALE && boss && target == boss &&
            me->IsValidAttackTarget(target))
            ScriptedAI::AttackStart(target);
    }

    void SetGUID(ObjectGuid const& guid, int32 type) override
    {
        if (type == DATA_ALLY_PORTAL)
        {
            _portal = guid;
            return;
        }
        if (type != DATA_ALLY_OPPONENT)
            return;
        _opponent = guid;
        if (Creature* boss = Opponent())
        {
            me->SetFaction(FinaleCombatFaction);
            if (me->GetEntry() == NPC_ILLIDAN_FINALE)
            {
                me->SetReactState(REACT_DEFENSIVE);
                AttackStart(boss);
            }
            else if (me->GetEntry() == NPC_TYRANDE)
            {
                me->SetSheath(SHEATH_STATE_RANGED);
                events.RescheduleEvent(EVENT_ALLY_SHOT, 1s);
            }
            else if (me->GetEntry() == NPC_MALFURION)
                events.RescheduleEvent(EVENT_ALLY_CHANNEL, 1s);
        }
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_STOP_FINALE_COMBAT)
            StopFinaleCombat();
    }

    void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*damageType*/,
        SpellSchoolMask /*school*/) override
    {
        // The shared story actors are protected while travelling, and take ordinary damage in this encounter.
        if (!Opponent())
            damage = 0;
    }

    void JustDied(Unit* /*killer*/) override
    {
        FailFinale();
    }

    void EnterEvadeMode(EvadeReason /*why*/ = EVADE_REASON_OTHER) override
    {
        FailFinale();
        StopFinaleCombat();
    }

    void UpdateAI(uint32 diff) override
    {
        if (_opponent.IsEmpty())
            return;
        Creature* boss = Opponent();
        if (!boss)
        {
            StopFinaleCombat();
            return;
        }
        events.Update(diff);
        while (uint32 eventId = events.ExecuteEvent())
        {
            if (eventId == EVENT_ALLY_SHOT)
            {
                ShootPortalDemon(boss);
                events.ScheduleEvent(EVENT_ALLY_SHOT, 3s);
            }
            else if (eventId == EVENT_ALLY_CHANNEL)
            {
                MaintainPortalChannel();
                events.ScheduleEvent(EVENT_ALLY_CHANNEL, 1s);
            }
        }
        if (me->GetEntry() == NPC_ILLIDAN_FINALE)
        {
            if (me->GetVictim() != boss)
                AttackStart(boss);
            if (UpdateVictim())
                DoMeleeAttackIfReady();
        }
    }

private:
    void ShootPortalDemon(Creature* boss)
    {
        if (me->HasUnitState(UNIT_STATE_CASTING))
            return;
        std::list<Creature*> demons;
        me->GetCreatureListWithEntryInGrid(demons, NPC_FINALE_DEMON, AllyShotRange);
        me->GetCreatureListWithEntryInGrid(demons, NPC_FINALE_BAT_RIDER, AllyShotRange);
        Creature* target = nullptr;
        for (Creature* demon : demons)
            if (demon->IsAlive() && GetFinaleOwner(demon) == boss && me->InSamePhase(demon) &&
                me->IsValidAttackTarget(demon) && me->IsWithinLOSInMap(demon) &&
                (!target || me->GetExactDist2d(demon) < me->GetExactDist2d(target)))
                target = demon;
        if (!target)
        {
            me->SetTarget(ObjectGuid::Empty);
            return;
        }
        me->SetTarget(target->GetGUID());
        me->SetFacingToObject(target);
        DoCast(target, SPELL_TYRANDE_LUNAR_SHOT);
    }

    void MaintainPortalChannel()
    {
        GameObject* portal = ObjectAccessor::GetGameObject(*me, _portal);
        if (!portal || !me->InSamePhase(portal) || !me->IsWithinDistInMap(portal, AllyShotRange))
        {
            me->InterruptNonMeleeSpells(true);
            return;
        }
        if (!me->HasUnitState(UNIT_STATE_CASTING))
        {
            me->SetFacingToObject(portal);
            me->CastSpell(portal, SPELL_MALFURION_SEAL_PORTAL, false);
        }
    }

    Creature* Opponent() const
    {
        Creature* boss = ObjectAccessor::GetCreature(*me, _opponent);
        if (!boss || !boss->IsAlive() || boss->GetEntry() != NPC_MANNOROTH || !boss->IsAIEnabled ||
            !me->InSamePhase(boss) || !boss->AI()->GetData(DATA_FINALE_ACTIVE))
            return nullptr;
        return boss;
    }

    void FailFinale()
    {
        // Defer the reset until the boss update; respawning this actor inside its death callback is unsafe.
        if (Creature* boss = Opponent())
            boss->AI()->DoAction(ACTION_FAIL_FINALE);
    }

    void StopFinaleCombat()
    {
        events.Reset();
        if (!_opponent.IsEmpty())
        {
            me->InterruptNonMeleeSpells(true);
            me->CombatStop(true);
            me->GetThreatMgr().ClearAllThreat();
            if (me->IsEngaged())
                EngagementOver();
            me->GetMotionMaster()->Clear();
            me->StopMoving();
            me->SetEmoteState(EMOTE_STATE_NONE);
            me->SetTarget(ObjectGuid::Empty);
            me->SetSheath(SHEATH_STATE_UNARMED);
        }
        _opponent.Clear();
        _portal.Clear();
        me->SetFaction(me->GetCreatureTemplate()->faction);
        me->SetReactState(REACT_PASSIVE);
    }

    ObjectGuid _opponent;
    ObjectGuid _portal;
};

CreatureAI* CreateFTAWellFinaleAllyAI(Creature* creature)
{
    return new npc_fta_finale_ally(creature);
}

class npc_fta_magical_blade : public CreatureScript
{
public:
    npc_fta_magical_blade() : CreatureScript("npc_fta_magical_blade") { }

    struct BladeAI : ScriptedAI
    {
        explicit BladeAI(Creature* creature) : ScriptedAI(creature)
        {
            me->SetReactState(REACT_PASSIVE);
            me->SetIsCombatDisallowed(true);
        }

        void Reset() override
        {
            events.Reset();
            _flying = false;
            me->SetFaction(me->GetCreatureTemplate()->faction);
            me->SetCanFly(false);
            me->SetDisableGravity(false);
        }

        void AttackStart(Unit* /*who*/) override { }
        void MoveInLineOfSight(Unit* /*who*/) override { }
        void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*damageType*/,
            SpellSchoolMask /*school*/) override { damage = 0; }

        void DoAction(int32 action) override
        {
            if (action != ACTION_LAUNCH_BLADE || _flying)
                return;
            Creature* boss = GetFinaleOwner(me);
            if (!boss || !boss->AI()->GetData(DATA_BLADE_FLYING))
                return;

            _flying = true;
            me->RemoveNpcFlag(UNIT_NPC_FLAG_GOSSIP);
            me->RemoveAurasDueToSpell(SPELL_BLADE_SPARKLES);
            me->SetFaction(FinaleCombatFaction);
            me->SetCanFly(true);
            me->SetDisableGravity(true);
            Position apex = me->GetPosition();
            apex.m_positionX = (apex.m_positionX + boss->GetPositionX()) * 0.5f;
            apex.m_positionY = (apex.m_positionY + boss->GetPositionY()) * 0.5f;
            apex.m_positionZ = std::max(apex.m_positionZ, boss->GetPositionZ()) + 10.0f;
            me->SetFacingToObject(boss);
            me->GetMotionMaster()->MoveJump(apex, BladeFlightSpeed, 12.0f, POINT_BLADE_APEX);
        }

        void MovementInform(uint32 type, uint32 id) override
        {
            if (_flying && ((type == EFFECT_MOTION_TYPE && id == POINT_BLADE_APEX) ||
                (type == POINT_MOTION_TYPE && id == POINT_BLADE_IMPACT)))
                events.RescheduleEvent(EVENT_BLADE_GUIDE, 1ms);
        }

        void UpdateAI(uint32 diff) override
        {
            if (!_flying)
                return;
            events.Update(diff);
            if (events.ExecuteEvent() != EVENT_BLADE_GUIDE)
                return;
            Creature* boss = GetFinaleOwner(me);
            if (!boss || !boss->IsAlive() || !boss->AI()->GetData(DATA_BLADE_FLYING))
            {
                _flying = false;
                events.Reset();
                return;
            }

            Position const impact = BladeImpactPosition(*boss);
            if (me->GetExactDist(impact) <= BladeImpactDistance)
            {
                boss->AI()->SetGUID(me->GetGUID(), DATA_BLADE_IMPACT);
                _flying = false;
                events.Reset();
                me->GetMotionMaster()->Clear();
                me->StopMoving();
                return;
            }
            me->SetFacingToObject(boss);
            me->GetMotionMaster()->MovePoint(POINT_BLADE_IMPACT, impact, FORCED_MOVEMENT_RUN,
                BladeFlightSpeed, false);
            events.ScheduleEvent(EVENT_BLADE_GUIDE, 150ms);
        }

    private:
        bool _flying = false;
    };

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new BladeAI(creature);
    }

    bool OnGossipHello(Player* player, Creature* creature) override
    {
        ClearGossipMenuFor(player);
        CloseGossipMenuFor(player);
        if (!player->IsAlive() || player->IsGameMaster() || creature->GetMapId() != MAP_ID ||
            !creature->IsWithinDistInMap(player, 6.0f))
            return true;

        if (Creature* owner = GetFinaleOwner(creature))
            if (owner->AI()->GetData(DATA_BLADE_READY))
                owner->AI()->SetGUID(player->GetGUID(), DATA_EMBED_BLADE);
        return true;
    }
};

class spell_fta_mannoroth_raid_pulse : public SpellScript
{
    PrepareSpellScript(spell_fta_mannoroth_raid_pulse);

    void FilterTargets(std::list<WorldObject*>& targets)
    {
        Creature* caster = GetCaster()->ToCreature();
        if (!caster || caster->GetEntry() != NPC_MANNOROTH || !caster->IsAIEnabled ||
            !caster->AI()->GetData(DATA_FINALE_ACTIVE))
        {
            targets.clear();
            return;
        }

        // The native destination area limits Nova's range. Moving the boss must not clip that circle.
        float searchRange = ArenaRange;
        if (m_scriptSpellId == SPELL_MANNOROTH_FIRE_NOVA)
            if (WorldLocation const* origin = GetExplTargetDest())
                searchRange += caster->GetExactDist(origin);

        // Keep players and their NPCBots, excluding the three allied story characters.
        auto const raid = GetRaidTargets(caster, searchRange);
        targets.remove_if([&](WorldObject const* target)
        {
            return std::find(raid.begin(), raid.end(), target) == raid.end();
        });
    }

    void FilterFirestormTargets(std::list<WorldObject*>& targets)
    {
        FilterTargets(targets);
        WorldLocation const* origin = GetExplTargetDest();
        targets.remove_if([origin](WorldObject const* target)
        {
            return !origin || target->GetExactDist2d(*origin) > Firestorm::Radius;
        });
    }

    void Register() override
    {
        if (m_scriptSpellId == SPELL_MANNOROTH_FIRESTORM || m_scriptSpellId == SPELL_MANNOROTH_PORTAL_FIRESTORM)
            OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(
                spell_fta_mannoroth_raid_pulse::FilterFirestormTargets, EFFECT_ALL, TARGET_UNIT_DEST_AREA_ENEMY);
        else if (m_scriptSpellId == SPELL_MANNOROTH_FIRE_NOVA)
            OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(spell_fta_mannoroth_raid_pulse::FilterTargets,
                EFFECT_ALL, TARGET_UNIT_DEST_AREA_ENEMY);
        else
            OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(spell_fta_mannoroth_raid_pulse::FilterTargets,
                EFFECT_ALL, TARGET_UNIT_SRC_AREA_ENEMY);
    }
};

class spell_fta_mannoroth_withering_flames : public AuraScript
{
    PrepareAuraScript(spell_fta_mannoroth_withering_flames);

    void CheckEncounter(AuraEffect const* /*effect*/)
    {
        Unit* caster = GetCaster();
        Creature* boss = caster ? caster->ToCreature() : nullptr;
        // Also clear detached bots, players leaving the map, and auras restored after logging out.
        if (!boss || !boss->IsAlive() || !boss->IsAIEnabled || boss->GetEntry() != NPC_MANNOROTH ||
            boss->FindMap() != GetTarget()->FindMap() || !boss->InSamePhase(GetTarget()) ||
            !boss->AI()->GetData(DATA_FINALE_ACTIVE))
            Remove();
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_fta_mannoroth_withering_flames::CheckEncounter,
            EFFECT_1, SPELL_AURA_PERIODIC_DUMMY);
    }
};

class spell_fta_mannoroth_fel_burn : public AuraScript
{
    PrepareAuraScript(spell_fta_mannoroth_fel_burn);

    void CheckEncounter(AuraEffect const* /*effect*/)
    {
        Unit* caster = GetCaster();
        Creature* boss = caster ? caster->ToCreature() : nullptr;
        if (!boss || !boss->IsAlive() || !boss->IsAIEnabled || boss->GetEntry() != NPC_MANNOROTH ||
            boss->FindMap() != GetTarget()->FindMap() || !boss->InSamePhase(GetTarget()) ||
            !boss->AI()->GetData(DATA_FINALE_ACTIVE))
        {
            PreventDefaultAction();
            Remove();
        }
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_fta_mannoroth_fel_burn::CheckEncounter,
            EFFECT_1, SPELL_AURA_PERIODIC_DAMAGE);
    }
};

void AddSC_boss_fta_mannoroth()
{
    RegisterCreatureAI(boss_fta_mannoroth);
    RegisterCreatureAI(npc_fta_varothen);
    RegisterCreatureAI(npc_fta_finale_bat_rider);
    RegisterCreatureAI(npc_fta_finale_demon);
    RegisterSpellScript(spell_fta_mannoroth_raid_pulse);
    RegisterSpellScript(spell_fta_mannoroth_withering_flames);
    RegisterSpellScript(spell_fta_mannoroth_fel_burn);
    new npc_fta_magical_blade();
}
