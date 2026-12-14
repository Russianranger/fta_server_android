/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#include "well_of_eternity_raid.h"
#include "AzsharaRayGeometry.h"
#include "bot_ai.h"
#include "botmgr.h"
#include "InstanceScript.h"
#include "Log.h"
#include "Map.h"
#include "MotionMaster.h"
#include "ObjectAccessor.h"
#include "PassiveAI.h"
#include "Player.h"
#include "ScriptedCreature.h"
#include "ScriptMgr.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "TemporarySummon.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <unordered_set>

using namespace FTAWell;

namespace
{
    enum Events : uint32
    {
        EVENT_COUNCIL_WAVE = 1,
        EVENT_CHECK_PALACE,
        EVENT_PALACE_ENRAGE,
        EVENT_CALL_RIDERS,
        EVENT_ORDER_VAROTHEN,
        EVENT_DEPART,
        EVENT_MAGUS_BOLT,
        EVENT_MAGUS_SPREAD,
        EVENT_MAGUS_BLAST,
        EVENT_MAGUS_BOMB,
        EVENT_MAGUS_ICE_LANCE,
        EVENT_END_MAGUS_EXPOSURE,
        EVENT_GLACIAL_RAY,
        EVENT_FIRE_GLACIAL_RAY,
        EVENT_END_GLACIAL_RAY,
        EVENT_SERVANT,
        EVENT_CHECK_SERVANT,
        EVENT_END_SERVANT,
        EVENT_START_PROJECTILE,
        EVENT_CHECK_PROJECTILE,
        EVENT_END_PROJECTILE,
        EVENT_CHECK_APPROACH
    };

    enum Texts : uint8
    {
        SAY_INTRO = 0,
        SAY_COUNCIL = 1,
        SAY_MAGUS_DEATH = 2,
        SAY_DEFEAT = 6,
        SAY_RIDERS = 7,
        SAY_VAROTHEN = 8,
        SAY_SPLIT = 9
    };

    enum Actions : int32
    {
        ACTION_MAGUS_EXPOSED = 101,
        ACTION_MAGUS_ENRAGE,
        ACTION_RELEASE_SERVANT,
        ACTION_CLEAR_PROJECTILE
    };

    enum HelperGuids : int32
    {
        GUID_SERVANT_TARGET = 1,
        GUID_BOMB_TARGET,
        GUID_BOMB_SLOWED
    };

    enum HelperPoints : uint32
    {
        POINT_ARCANE_BOMB = 1
    };

    struct CouncilSpawn
    {
        uint32 Entry;
        Position Location;
    };

    // These are the authentic terrace spawn coordinates. The order creates three complementary pairs.
    std::array<CouncilSpawn, 6> const CouncilSpawns =
    {{
        { NPC_MAGUS_FIRE,   { 3453.030f, -5282.740f, 230.031f, 4.4505f } },
        { NPC_MAGUS_FROST,  { 3443.540f, -5280.370f, 230.031f, 4.6600f } },
        { NPC_MAGUS_FIRE,   { 3435.590f, -5278.350f, 230.031f, 4.5029f } },
        { NPC_MAGUS_ARCANE, { 3461.139f, -5283.169f, 230.031f, 4.3109f } },
        { NPC_MAGUS_FROST,  { 3469.729f, -5282.430f, 230.031f, 4.5378f } },
        { NPC_MAGUS_ARCANE, { 3428.429f, -5274.589f, 230.031f, 4.2062f } }
    }};

    Position const PalaceCenter = { 3449.10f, -5266.40f, 230.00f, 0.0f };
    std::array<Position, 2> const TeleportPositions = {{
        { 3409.02f, -5238.25f, 229.95f, 6.01016f },
        { 3500.67f, -5257.38f, 229.95f, 2.668f }
    }};
    constexpr uint32 SpellTeleportVisual = 64446;
    constexpr float PalaceRadius = 85.0f;
    constexpr float PalaceApproachRadius = 30.0f;
    constexpr float RayLength = AzsharaRay::Length;
    constexpr uint32 RayCarrierDisplay = 11686;
    constexpr uint32 RayWarningMs = 3000;
    constexpr uint32 RayCleanupGraceMs = 500;
    constexpr float RayMinimumOffset = 0.31415927f;
    constexpr float RayMaximumOffset = 0.34906585f;
    constexpr float SpreadRadius = 4.5f;
    constexpr float BombRadius = 2.5f;
    constexpr float BombSpeed = 4.0f;
    constexpr float BombHeight = 1.0f;
    constexpr uint32 BombCount = 2;

    bool IsMagus(uint32 entry)
    {
        return entry == NPC_MAGUS_FIRE || entry == NPC_MAGUS_FROST || entry == NPC_MAGUS_ARCANE;
    }

    bool IsLocalLiving(Creature const& source, Unit const* target)
    {
        if (!target || !target->IsInWorld() || !target->IsAlive() ||
            target->FindMap() != source.FindMap() || !source.InSamePhase(target))
            return false;
        if (Player const* player = target->ToPlayer())
            return !player->IsGameMaster() && !player->IsBeingTeleported();
        if (target->IsNPCBot())
        {
            bot_ai const* ai = target->ToCreature()->GetBotAI();
            return ai && !ai->IsDuringTeleport();
        }
        return true;
    }

    std::vector<Unit*> PalaceTargets(Creature const& source, float radius = PalaceRadius, bool humansOnly = false,
        float heightTolerance = 5.0f)
    {
        std::vector<Unit*> targets;
        if (!source.IsInWorld() || !source.FindMap())
            return targets;
        std::unordered_set<ObjectGuid> seen;
        auto append = [&](Unit* target)
        {
            if (IsLocalLiving(source, target) && source.GetExactDist(target) <= radius &&
                std::abs(source.GetPositionZ() - target->GetPositionZ()) <= heightTolerance &&
                source.IsWithinLOSInMap(target) && seen.insert(target->GetGUID()).second)
                targets.push_back(target);
        };
        for (auto const& ref : source.FindMap()->GetPlayers())
        {
            Player* player = ref.GetSource();
            if (!player || player->IsGameMaster() || player->IsBeingTeleported())
                continue;
            append(player);
            // A living companion still participates when its owner has died.
            if (!humansOnly && player->HaveBot())
                for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
                    append(bot);
        }
        return targets;
    }

    Unit* RandomPalaceTarget(Creature const& source, float radius = PalaceRadius, bool humansOnly = false)
    {
        std::vector<Unit*> targets = PalaceTargets(source, radius, humansOnly);
        return targets.empty() ? nullptr : targets[urand(0, uint32(targets.size() - 1))];
    }

    void RemoveLocalAura(Creature const& source, ObjectGuid targetGuid, uint32 spellId, ObjectGuid casterGuid)
    {
        if (!source.IsInWorld() || !source.FindMap())
            return;
        if (Unit* target = ObjectAccessor::GetUnit(source, targetGuid))
            if (target->IsInWorld() && target->FindMap() == source.FindMap())
                target->RemoveAurasDueToSpell(spellId, casterGuid);
    }
}

// The council is the objective. Azshara survives while casting only Glacial Ray and spectral hands.
// A hand applies four seconds of native fear, released early by its destruction; no mind control.
struct boss_fta_azshara : BossAI
{
    explicit boss_fta_azshara(Creature* creature) : BossAI(creature, BOSS_AZSHARA)
    {
        scheduler.SetValidator([] { return true; });
        me->SetCombatMovement(false);
        // Native Shroud of Luminosity protects her from incoming damage without blocking her hostile spells.
        me->ApplySpellImmune(0, IMMUNITY_DAMAGE, SPELL_SCHOOL_MASK_ALL, true);
    }

    void Reset() override
    {
        Cleanup();
        _approachEvents.Reset();
        if (instance && instance->GetBossState(BOSS_AZSHARA) == DONE)
        {
            _finished = true;
            me->DespawnOrUnsummon();
            return;
        }

        _Reset();
        _finished = false;
        _enraged = false;
        _wave = 0;
        _councilDeaths = 0;
        _magi.clear();
        me->SetReactState(REACT_PASSIVE);
        me->SetImmuneToAll(false, true);
        me->SetVisible(true);
        _approachEvents.ScheduleEvent(EVENT_CHECK_APPROACH, 1s);
    }

    void AttackStart(Unit* target) override
    {
        AttackStartNoMove(target);
    }

    void MoveInLineOfSight(Unit* who) override
    {
        TryStartEncounter(who);
    }

    void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*type*/,
        SpellSchoolMask /*school*/) override
    {
        damage = 0;
    }

    uint32 GetData(uint32 type) const override
    {
        if (type == DATA_AZSHARA_RAY)
            return _ray && !_finished;
        return 0;
    }

    void FilterRayTargets(ObjectGuid beamGuid, std::list<WorldObject*>& targets) const
    {
        auto beam = std::find(_rayBeams.begin(), _rayBeams.end(), beamGuid);
        if (!_rayCasting || _finished || !me->IsEngaged() || beam == _rayBeams.end())
        {
            targets.clear();
            return;
        }
        std::size_t const index = std::distance(_rayBeams.begin(), beam);
        Creature* carrier = me->GetMap()->GetCreature(beamGuid);
        if (!carrier)
        {
            targets.clear();
            return;
        }
        std::vector<Unit*> participants = PalaceTargets(*carrier, RayLength + AzsharaRay::Width,
            false, AzsharaRay::HeightTolerance);
        targets.remove_if([&](WorldObject const* target)
        {
            if (std::find(participants.begin(), participants.end(), target) == participants.end())
                return true;
            // Only the first matching lane owns a target, for every effect in the triggered spell.
            for (std::size_t lane = 0; lane < _rayOrigins.size(); ++lane)
            {
                Position const& origin = _rayOrigins[lane];
                if (AzsharaRay::Contains(target->GetPositionX() - origin.GetPositionX(),
                    target->GetPositionY() - origin.GetPositionY(), target->GetPositionZ() - origin.GetPositionZ(),
                    origin.GetOrientation()))
                    return lane != index;
            }
            return true;
        });
    }

    void JustEngagedWith(Unit* /*who*/) override
    {
        if (_finished)
            return;

        if (!instance || !instance->CheckRequiredBosses(BOSS_AZSHARA))
        {
            EnterEvadeMode(EVADE_REASON_SEQUENCE_BREAK);
            return;
        }

        _JustEngagedWith();
        _approachEvents.Reset();
        // Her shroud preserves the Queen while the raid battles the attackable council and spectral hands.
        me->SetImmuneToAll(false, true);
        me->AttackStop();
        me->StopMoving();
        Talk(SAY_INTRO);
        Talk(SAY_COUNCIL, 8s);
        events.ScheduleEvent(EVENT_COUNCIL_WAVE, 10s);
        events.ScheduleEvent(EVENT_GLACIAL_RAY, 19s);
        events.ScheduleEvent(EVENT_SERVANT, 48s);
        events.ScheduleEvent(EVENT_CHECK_PALACE, 2s);
        events.ScheduleEvent(EVENT_PALACE_ENRAGE, 9min);
    }

    void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
    {
        if (_finished)
            return;

        Cleanup();
        events.Reset();
        _magi.clear();
        summons.DespawnAll();
        _EnterEvadeMode(why);
    }

    void JustDied(Unit* /*killer*/) override
    {
        Cleanup();
        _finished = true;
        _magi.clear();
        _JustDied();
    }

    void JustSummoned(Creature* summon) override
    {
        if (summon->GetEntry() == EncounterTelegraph::HELPER_ENTRY)
            return;

        if (summon->GetEntry() == NPC_SERVANT_HAND || summon->GetEntry() == NPC_AZSHARA_IMAGE)
        {
            // These actors manage their own state without zone-wide helper threat.
            summons.Summon(summon);
            return;
        }
        BossAI::JustSummoned(summon);
        for (Unit* target : PalaceTargets(*me))
            summon->EngageWithTarget(target);
    }

    void SummonedCreatureDespawn(Creature* summon) override
    {
        if (summon->GetEntry() == NPC_SERVANT_HAND && summon->IsAIEnabled)
            summon->AI()->DoAction(ACTION_RELEASE_SERVANT);
        BossAI::SummonedCreatureDespawn(summon);
    }

    void SummonedCreatureDies(Creature* summon, Unit* /*killer*/) override
    {
        if (_finished)
            return;

        if (!IsMagus(summon->GetEntry()))
            return;

        auto itr = std::find(_magi.begin(), _magi.end(), summon->GetGUID());
        if (itr == _magi.end())
            return;

        _magi.erase(itr);
        ++_councilDeaths;
        if (std::size_t(_councilDeaths) == CouncilSpawns.size())
        {
            CompleteEncounter();
            return;
        }

        if (_magi.empty())
        {
            Talk(SAY_MAGUS_DEATH);
            events.ScheduleEvent(EVENT_COUNCIL_WAVE, 7s);
            if (ObjectGuid powerUp = SpawnRaidPowerUp(*me, PowerUps::Type::LifeOrb, PalaceCenter))
                _powerUps.push_back(powerUp);
        }
    }

    void SetGUID(ObjectGuid const& guid, int32 type) override
    {
        if (type == GUID_BOMB_SLOWED)
            _slowed.insert(guid);
    }

    void UpdateAI(uint32 diff) override
    {
        if (!_finished && !me->IsEngaged())
        {
            _approachEvents.Update(diff);
            while (uint32 eventId = _approachEvents.ExecuteEvent())
                if (eventId == EVENT_CHECK_APPROACH)
                {
                    for (Unit* target : PalaceTargets(*me, PalaceApproachRadius, true))
                    {
                        TryStartEncounter(target);
                        if (me->IsEngaged())
                            break;
                    }
                    if (!me->IsEngaged())
                        _approachEvents.ScheduleEvent(EVENT_CHECK_APPROACH, 1s);
                }
            return;
        }

        if (!_finished && !UpdateVictim())
            return;
        if (_ray)
        {
            // The moving target and ordinary threat updates cannot rotate the snapshot ray.
            if (std::abs(me->GetOrientation() - _rayOrigins.front().GetOrientation()) > 0.001f)
            {
                me->SetOrientation(_rayOrigins.front().GetOrientation());
                me->SetFacingTo(_rayOrigins.front().GetOrientation());
            }
            if (!me->IsStopped())
                me->StopMoving();
        }

        events.Update(diff);
        scheduler.Update(diff);
        while (uint32 eventId = events.ExecuteEvent())
        {
            switch (eventId)
            {
                case EVENT_COUNCIL_WAVE:
                    SummonCouncil();
                    break;
                case EVENT_GLACIAL_RAY:
                    if (_ray || me->HasUnitState(UNIT_STATE_CASTING))
                        events.ScheduleEvent(EVENT_GLACIAL_RAY, 1s);
                    else
                    {
                        BeginRay();
                        events.ScheduleEvent(EVENT_GLACIAL_RAY, 24s);
                    }
                    break;
                case EVENT_FIRE_GLACIAL_RAY:
                    FireRay();
                    break;
                case EVENT_END_GLACIAL_RAY:
                    EndRay();
                    break;
                case EVENT_SERVANT:
                    SummonServant();
                    events.ScheduleEvent(EVENT_SERVANT, 35s);
                    break;
                case EVENT_CHECK_PALACE:
                    if (!HasPalacePlayer()
                        || me->GetDistance2d(PalaceCenter.GetPositionX(), PalaceCenter.GetPositionY()) > PalaceRadius)
                    {
                        EnterEvadeMode(EVADE_REASON_BOUNDARY);
                        return;
                    }
                    events.ScheduleEvent(EVENT_CHECK_PALACE, 2s);
                    break;
                case EVENT_PALACE_ENRAGE:
                    _enraged = true;
                    for (ObjectGuid guid : _magi)
                        if (Creature* magus = me->GetMap()->GetCreature(guid))
                            magus->AI()->DoAction(ACTION_MAGUS_ENRAGE);
                    break;
                case EVENT_CALL_RIDERS:
                    Talk(SAY_RIDERS);
                    break;
                case EVENT_ORDER_VAROTHEN:
                    Talk(SAY_VAROTHEN);
                    break;
                case EVENT_DEPART:
                    me->SetVisible(false);
                    me->DespawnOrUnsummon(1s);
                    break;
                default:
                    break;
            }
        }
    }

private:
    bool HasPalacePlayer() const
    {
        // The room boundary stays fixed when the Queen changes sides of the terrace.
        for (auto const& ref : me->GetMap()->GetPlayers())
            if (Player* player = ref.GetSource())
                if (IsLocalLiving(*me, player) && player->GetExactDist2d(PalaceCenter) <= PalaceRadius &&
                    std::abs(player->GetPositionZ() - PalaceCenter.GetPositionZ()) <= 8.0f)
                    return true;
        return false;
    }

    void TryTeleport()
    {
        if (_split || _ray || !roll_chance_i(25))
            return;

        std::array<Position, 3> const destinations =
            { me->GetHomePosition(), TeleportPositions[0], TeleportPositions[1] };
        std::vector<Position> available;
        for (Position const& destination : destinations)
            if (me->GetExactDist2d(destination) > 5.0f)
                available.push_back(destination);
        if (available.empty())
            return;

        Position const& destination = available[urand(0, static_cast<uint32>(available.size() - 1))];
        me->StopMoving();
        me->GetMotionMaster()->Clear();
        me->NearTeleportTo(destination.GetPositionX(), destination.GetPositionY(), destination.GetPositionZ(),
            destination.GetOrientation());
        me->CastSpell(me, SpellTeleportVisual, true);
    }

    void TryStartEncounter(Unit* who)
    {
        if (_finished || me->IsEngaged() || me->HasUnitState(UNIT_STATE_EVADE) ||
            !who || !who->IsPlayer() || !IsLocalLiving(*me, who) ||
            me->GetExactDist(who) > PalaceApproachRadius ||
            std::abs(me->GetPositionZ() - who->GetPositionZ()) > 5.0f ||
            !me->IsWithinLOSInMap(who) || !instance || !instance->CheckRequiredBosses(BOSS_AZSHARA))
            return;

        me->EngageWithTarget(who);
        // The protected council encounter can start even if no attackable threat victim is selected.
        if (!me->IsEngaged() && me->IsInCombatWith(who))
            EngagementStart(who);
    }

    void Cleanup()
    {
        scheduler.CancelAll();
        events.CancelEvent(EVENT_FIRE_GLACIAL_RAY);
        events.CancelEvent(EVENT_END_GLACIAL_RAY);
        me->InterruptNonMeleeSpells(true);
        EndRay();
        if (me->FindMap())
            if (Creature* image = me->GetMap()->GetCreature(_mirrorImage))
                image->DespawnOrUnsummon();
        _mirrorImage.Clear();
        _split = false;
        for (ObjectGuid guid : _slowed)
            RemoveLocalAura(*me, guid, SPELL_MAGUS_ARCANE_BOMB_SLOW, ObjectGuid::Empty);
        _slowed.clear();
        // The owned hand's despawn callback releases only its own target/caster fear.
        summons.DespawnEntry(NPC_SERVANT_HAND);
        _warnings.Clear(*me);
        for (ObjectGuid guid : _powerUps)
            PowerUps::DespawnPowerUp(*me, guid);
        _powerUps.clear();
    }

    void SummonCouncil()
    {
        if (_finished || _wave >= 3 || !_magi.empty())
            return;

        uint32 first = _wave * 2;
        ++_wave;
        for (uint32 i = first; i < first + 2; ++i)
        {
            CouncilSpawn const& spawn = CouncilSpawns[i];
            if (Creature* magus = me->SummonCreature(spawn.Entry, spawn.Location,
                TEMPSUMMON_CORPSE_TIMED_DESPAWN, 30000))
            {
                _magi.push_back(magus->GetGUID());
                magus->AI()->Talk(_wave - 1);
                if (_enraged)
                    magus->AI()->DoAction(ACTION_MAGUS_ENRAGE);
            }
        }

        if (_magi.size() != 2)
        {
            EnterEvadeMode(EVADE_REASON_OTHER);
            return;
        }
        if (_wave == 3)
            BeginSplit();
    }

    void BeginSplit()
    {
        EndRay();
        me->StopMoving();
        me->GetMotionMaster()->Clear();
        Position const& position = TeleportPositions[0];
        me->NearTeleportTo(position.GetPositionX(), position.GetPositionY(), position.GetPositionZ(),
            position.GetOrientation());
        me->CastSpell(me, SpellTeleportVisual, true);
        Creature* image = me->SummonCreature(NPC_AZSHARA_IMAGE, TeleportPositions[1], TEMPSUMMON_MANUAL_DESPAWN);
        if (!image)
        {
            EnterEvadeMode(EVADE_REASON_OTHER);
            return;
        }
        _mirrorImage = image->GetGUID();
        image->SetDisplayId(me->GetDisplayId(), me->GetNativeObjectScale());
        image->SetObjectScale(me->GetObjectScale());
        image->CastSpell(image, SpellTeleportVisual, true);
        _split = true;
        Talk(SAY_SPLIT);
        me->Talk("Queen Azshara creates a mirror image of herself!", CHAT_MSG_RAID_BOSS_EMOTE,
            LANG_UNIVERSAL, 2.0f * PalaceRadius, nullptr);
        events.RescheduleEvent(EVENT_GLACIAL_RAY, 5s);
    }

    void BeginRay()
    {
        SpellInfo const* ray = sSpellMgr->GetSpellInfo(SPELL_AZSHARA_GLACIAL_RAY);
        if (!ray || ray->GetDuration() <= 0)
            return;
        _rayDurationMs = static_cast<uint32>(ray->GetDuration());
        TryTeleport();
        Unit* target = RandomPalaceTarget(*me, RayLength, true);
        if (!target)
            return;
        Creature* image = _split ? me->GetMap()->GetCreature(_mirrorImage) : nullptr;
        if (_split && !image)
        {
            EnterEvadeMode(EVADE_REASON_OTHER);
            return;
        }
        _rayOrigins.clear();
        for (Creature* source : { me, image })
        {
            if (!source)
                continue;
            float const direction = source->GetAbsoluteAngle(target);
            float const spacing = frand(RayMinimumOffset, RayMaximumOffset);
            for (unsigned index = 0; index < AzsharaRay::Count; ++index)
            {
                Position origin = source->GetPosition();
                origin.SetOrientation(Position::NormalizeOrientation(direction +
                    AzsharaRay::DirectionOffset(index, spacing)));
                _rayOrigins.push_back(origin);
            }
            source->StopMoving();
            source->GetMotionMaster()->Clear();
            source->SetFacingTo(direction);
            source->SetOrientation(direction);
            source->SetEmoteState(EMOTE_STATE_SPELL_PRECAST);
        }
        _rayWarnings.resize(_rayOrigins.size() * AzsharaRay::WarningSegments);
        _rayBeams.resize(_rayOrigins.size());
        _ray = true;
        _rayCasting = false;
        _rayTarget = target->GetGUID();
        me->CastSpell(target, SPELL_AZSHARA_GLACIAL_RAY_MARK, true);
        me->Talk(_split ? "Ten Glacial Rays! Leave the marked lines within three seconds!" :
            "Five Glacial Rays! Leave the marked lines within three seconds!", CHAT_MSG_RAID_BOSS_EMOTE,
            LANG_UNIVERSAL, 2.0f * PalaceRadius, target);
        // Four 25 x 5 markers retain the reach at five yards wide. NPCBots read the same 1.25 marker scale.
        for (std::size_t index = 0; index < _rayOrigins.size(); ++index)
            for (std::size_t segment = 0; segment < AzsharaRay::WarningSegments; ++segment)
            {
                Position origin = _rayOrigins[index];
                origin.m_positionX += segment * AzsharaRay::WarningSegmentLength * std::cos(origin.GetOrientation());
                origin.m_positionY += segment * AzsharaRay::WarningSegmentLength * std::sin(origin.GetOrientation());
                _rayWarnings[index * AzsharaRay::WarningSegments + segment] = _warnings.Spawn(*me, origin,
                    EncounterTelegraph::Geometry::Line,
                    EncounterTelegraph::Purpose::Danger, EncounterTelegraph::Theme::Frost,
                    AzsharaRay::WarningSegmentLength, RayWarningMs + _rayDurationMs + RayCleanupGraceMs * 2);
            }
        if (std::any_of(_rayWarnings.begin(), _rayWarnings.end(), [](ObjectGuid guid) { return !guid; }))
        {
            EndRay();
            return;
        }
        events.ScheduleEvent(EVENT_FIRE_GLACIAL_RAY, Milliseconds(RayWarningMs));
    }

    void FireRay()
    {
        if (!_ray || _finished)
            return;
        RemoveLocalAura(*me, _rayTarget, SPELL_AZSHARA_GLACIAL_RAY_MARK, me->GetGUID());
        me->SetOrientation(_rayOrigins.front().GetOrientation());
        me->SetFacingTo(_rayOrigins.front().GetOrientation());
        me->SetEmoteState(EMOTE_STATE_SPELL_CHANNEL_OMNI);
        if (Creature* image = me->GetMap()->GetCreature(_mirrorImage))
            image->SetEmoteState(EMOTE_STATE_SPELL_CHANNEL_OMNI);
        _rayCasting = true;
        for (std::size_t index = 0; index < _rayOrigins.size(); ++index)
        {
            Position origin = _rayOrigins[index];
            if (TempSummon* beam = me->SummonCreature(EncounterTelegraph::HELPER_ENTRY, origin,
                TEMPSUMMON_TIMED_DESPAWN, _rayDurationMs + RayCleanupGraceMs * 2))
            {
                // Use the complete native 920089 -> 920090 channel, including visual 950003.
                beam->SetDisplayId(RayCarrierDisplay, 1.0f);
                beam->SetObjectScale(1.0f);
                beam->SetFaction(me->GetFaction());
                beam->SetLevel(me->GetLevel());
                // Cosmetic helpers are immune to players/NPCs, which also rejects outgoing hostile targets.
                // Keep the template's non-attackable/not-selectable flags, but allow the ray casters to hit.
                beam->SetImmuneToAll(false, true);
                // CONE_LINE preselection uses combat reach. Include the full lane before the strict script filter.
                beam->SetFloatValue(UNIT_FIELD_COMBATREACH, AzsharaRay::Width / 2.0f);
                beam->SetFacingTo(origin.GetOrientation());
                beam->SetOrientation(origin.GetOrientation());
                _rayBeams[index] = beam->GetGUID();
                // The warning supplies the windup. Triggered casting skips cast time, retaining the native channel.
                if (beam->CastSpell(beam, SPELL_AZSHARA_GLACIAL_RAY, true) != SPELL_CAST_OK)
                {
                    EndRay();
                    return;
                }
            }
        }
        if (std::any_of(_rayBeams.begin(), _rayBeams.end(), [](ObjectGuid guid) { return !guid; }))
        {
            EndRay();
            return;
        }
        events.ScheduleEvent(EVENT_END_GLACIAL_RAY, Milliseconds(_rayDurationMs + RayCleanupGraceMs));
    }

    void EndRay()
    {
        _rayCasting = false;
        events.CancelEvent(EVENT_FIRE_GLACIAL_RAY);
        events.CancelEvent(EVENT_END_GLACIAL_RAY);
        RemoveLocalAura(*me, _rayTarget, SPELL_AZSHARA_GLACIAL_RAY_MARK, me->GetGUID());
        for (ObjectGuid& warning : _rayWarnings)
        {
            if (me->IsInWorld() && me->FindMap())
                EncounterTelegraph::DespawnTelegraph(*me, warning);
            warning.Clear();
        }
        for (ObjectGuid& beam : _rayBeams)
        {
            if (me->IsInWorld() && me->FindMap())
                EncounterTelegraph::DespawnTelegraph(*me, beam);
            beam.Clear();
        }
        _rayTarget.Clear();
        _rayWarnings.clear();
        _rayBeams.clear();
        _rayOrigins.clear();
        me->SetEmoteState(EMOTE_STATE_NONE);
        if (me->IsInWorld() && me->FindMap())
            if (Creature* image = me->GetMap()->GetCreature(_mirrorImage))
                image->SetEmoteState(EMOTE_STATE_NONE);
        _ray = false;
        _rayCasting = false;
    }

    void SummonServant()
    {
        std::vector<Unit*> targets = PalaceTargets(*me);
        std::erase_if(targets, [](Unit* target) { return target->HasAura(SPELL_AZSHARA_SERVANT_FEAR); });
        if (targets.empty())
            return;
        Unit* target = targets[urand(0, uint32(targets.size() - 1))];
        Position position = target->GetFirstCollisionPosition(2.0f, 0.0f);
        if (Creature* hand = me->SummonCreature(NPC_SERVANT_HAND, position, TEMPSUMMON_MANUAL_DESPAWN))
            hand->AI()->SetGUID(target->GetGUID(), GUID_SERVANT_TARGET);
    }

    void CompleteEncounter()
    {
        _finished = true;
        Cleanup();
        events.Reset();
        _magi.clear();
        summons.DespawnAll();
        me->InterruptNonMeleeSpells(true);
        me->SetReactState(REACT_PASSIVE);
        me->AttackStop();
        me->CombatStop(true);
        me->GetThreatMgr().ClearAllThreat();
        Talk(SAY_DEFEAT);
        instance->SetBossState(BOSS_AZSHARA, DONE);
        instance->SaveToDB();
        events.ScheduleEvent(EVENT_CALL_RIDERS, 7s);
        events.ScheduleEvent(EVENT_ORDER_VAROTHEN, 10s);
        events.ScheduleEvent(EVENT_DEPART, 18s);
    }

    EncounterTelegraph::Collection _warnings;
    EventMap _approachEvents;
    std::vector<ObjectGuid> _magi;
    std::vector<ObjectGuid> _powerUps;
    std::unordered_set<ObjectGuid> _slowed;
    ObjectGuid _rayTarget;
    ObjectGuid _mirrorImage;
    std::vector<ObjectGuid> _rayWarnings;
    std::vector<ObjectGuid> _rayBeams;
    std::vector<Position> _rayOrigins;
    uint32 _rayDurationMs = 0;
    uint8 _wave = 0;
    uint8 _councilDeaths = 0;
    bool _ray = false;
    bool _rayCasting = false;
    bool _finished = false;
    bool _enraged = false;
    bool _split = false;
};

struct npc_fta_azshara_image : PassiveAI
{
    explicit npc_fta_azshara_image(Creature* creature) : PassiveAI(creature)
    {
        me->SetImmuneToAll(true);
        me->SetIsCombatDisallowed(true);
    }
};

class spell_fta_azshara_glacial_ray : public SpellScript
{
    PrepareSpellScript(spell_fta_azshara_glacial_ray);

    bool Load() override
    {
        Creature* caster = GetCaster()->ToCreature();
        TempSummon* beam = caster ? caster->ToTempSummon() : nullptr;
        Creature* owner = beam ? beam->GetSummonerCreatureBase() : nullptr;
        return owner && owner->GetEntry() == NPC_AZSHARA &&
            beam->GetEntry() == EncounterTelegraph::HELPER_ENTRY && owner->GetMapId() == MAP_ID;
    }

    void FilterTargets(std::list<WorldObject*>& targets)
    {
        Creature* caster = GetCaster()->ToCreature();
        TempSummon* beam = caster ? caster->ToTempSummon() : nullptr;
        Creature* owner = beam ? beam->GetSummonerCreatureBase() : nullptr;
        if (owner && owner->IsAIEnabled)
            if (boss_fta_azshara* ai = dynamic_cast<boss_fta_azshara*>(owner->AI()))
            {
                ai->FilterRayTargets(caster->GetGUID(), targets);
                return;
            }
        targets.clear();
    }

    void Register() override
    {
        // Retain C'Thun's EFFECT_ALL filter as well; this adds encounter ownership and strict five-yard lanes.
        OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(spell_fta_azshara_glacial_ray::FilterTargets,
            EFFECT_ALL, TARGET_UNIT_CONE_ENEMY_24);
    }
};

struct npc_fta_enchanted_magus : ScriptedAI
{
    explicit npc_fta_enchanted_magus(Creature* creature) : ScriptedAI(creature), _summons(creature) { }

    void IsSummonedBy(WorldObject* /*summoner*/) override
    {
        LOG_INFO("scripts.well.palace", "Summoned magus {}: display {}, native {}, mirror outfit flag {}",
            me->GetEntry(), me->GetDisplayId(), me->GetNativeDisplayId(), me->HasUnitFlag2(UNIT_FLAG2_MIRROR_IMAGE));
        // Send the authored outfit once after the summon becomes visible, even if its initial request was missed.
        scheduler.Schedule(1s, [this](TaskContext /*context*/) { RefreshOutfit(); });
    }

    void Reset() override
    {
        Cleanup();
        events.Reset();
        _exposed = false;
        me->RemoveAurasDueToSpell(SPELL_BERSERK);
    }

    void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
    {
        Cleanup();
        ScriptedAI::EnterEvadeMode(why);
    }

    void JustDied(Unit* /*killer*/) override
    {
        Cleanup();
        events.Reset();
    }

    void JustEngagedWith(Unit* /*who*/) override
    {
        events.ScheduleEvent(EVENT_MAGUS_BOLT, 2s);
        events.ScheduleEvent(EVENT_MAGUS_SPREAD, 7s);
        events.ScheduleEvent(EVENT_MAGUS_BLAST, 14s);
        if (me->GetEntry() == NPC_MAGUS_ARCANE)
            events.ScheduleEvent(EVENT_MAGUS_BOMB, 9s);
        if (me->GetEntry() == NPC_MAGUS_FROST)
            events.ScheduleEvent(EVENT_MAGUS_ICE_LANCE, 18s);
        events.ScheduleEvent(EVENT_CHECK_PALACE, 2s);
    }

    void JustSummoned(Creature* summon) override
    {
        if (summon->GetEntry() == NPC_ARCANE_BOMB)
            _summons.Summon(summon);
    }

    void SummonedCreatureDespawn(Creature* summon) override
    {
        if (summon->GetEntry() == NPC_ARCANE_BOMB && summon->IsAIEnabled)
            summon->AI()->DoAction(ACTION_CLEAR_PROJECTILE);
        _summons.Despawn(summon);
    }

    void SpellHitTarget(Unit* target, SpellInfo const* spell) override
    {
        if (!IsLocalLiving(*me, target) ||
            (spell->Id != SPELL_MAGUS_FIREBOMB && spell->Id != SPELL_MAGUS_BLADES_ICE))
            return;
        // The native hit damages its primary once. Only neighbors get the separate splash spell.
        for (Unit* neighbor : PalaceTargets(*me))
            if (neighbor != target && target->GetExactDist(neighbor) <= SpreadRadius &&
                std::abs(target->GetPositionZ() - neighbor->GetPositionZ()) <= 5.0f)
                me->CastSpell(neighbor,
                    spell->Id == SPELL_MAGUS_FIREBOMB ? SPELL_MAGUS_FIRE_SPLASH : SPELL_MAGUS_FROST_SPLASH, true);
    }

    void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*type*/,
        SpellSchoolMask /*school*/) override
    {
        if (_exposed)
            damage += damage / 3;
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_MAGUS_EXPOSED)
        {
            _exposed = true;
            events.RescheduleEvent(EVENT_END_MAGUS_EXPOSURE, 10s);
        }
        else if (action == ACTION_MAGUS_ENRAGE)
            DoCastSelf(SPELL_BERSERK, true);
    }

    void UpdateAI(uint32 diff) override
    {
        scheduler.Update(diff);
        if (!UpdateVictim())
            return;

        events.Update(diff);
        if (me->HasUnitState(UNIT_STATE_CASTING))
            return;
        while (uint32 eventId = events.ExecuteEvent())
        {
            switch (eventId)
            {
                case EVENT_MAGUS_BOLT:
                    if (me->GetEntry() != NPC_MAGUS_ARCANE)
                        if (Unit* target = RandomPalaceTarget(*me, 45.0f))
                            me->CastSpell(target, me->GetEntry() == NPC_MAGUS_FIRE
                                ? SPELL_MAGUS_FIREBALL : SPELL_MAGUS_ICE_FLING, false);
                    events.ScheduleEvent(EVENT_MAGUS_BOLT, Milliseconds(urand(4500, 6500)));
                    break;
                case EVENT_MAGUS_SPREAD:
                    if (me->GetEntry() != NPC_MAGUS_ARCANE)
                        if (Unit* target = RandomPalaceTarget(*me, 45.0f))
                            me->CastSpell(target, me->GetEntry() == NPC_MAGUS_FIRE
                                ? SPELL_MAGUS_FIREBOMB : SPELL_MAGUS_BLADES_ICE, false);
                    events.ScheduleEvent(EVENT_MAGUS_SPREAD, Milliseconds(urand(11000, 16000)));
                    break;
                case EVENT_MAGUS_BLAST:
                    if (me->GetEntry() != NPC_MAGUS_FROST)
                        DoCastAOE(me->GetEntry() == NPC_MAGUS_FIRE
                            ? SPELL_MAGUS_BLAST_WAVE : SPELL_MAGUS_ARCANE_SHOCK);
                    events.ScheduleEvent(EVENT_MAGUS_BLAST, Milliseconds(urand(15000, 20000)));
                    break;
                case EVENT_MAGUS_ICE_LANCE:
                    if (Unit* target = RandomPalaceTarget(*me, 45.0f))
                        me->CastSpell(target, SPELL_MAGUS_ICE_LANCE, false);
                    events.ScheduleEvent(EVENT_MAGUS_ICE_LANCE, Milliseconds(urand(18000, 22000)));
                    break;
                case EVENT_MAGUS_BOMB:
                    LaunchBomb();
                    events.ScheduleEvent(EVENT_MAGUS_BOMB, Milliseconds(urand(14000, 18000)));
                    break;
                case EVENT_END_MAGUS_EXPOSURE:
                    _exposed = false;
                    break;
                case EVENT_CHECK_PALACE:
                    if (me->GetDistance2d(PalaceCenter.GetPositionX(), PalaceCenter.GetPositionY()) > PalaceRadius)
                    {
                        if (Creature* queen = GetActor(*me, NPC_AZSHARA))
                            queen->AI()->EnterEvadeMode(EVADE_REASON_BOUNDARY);
                        return;
                    }
                    events.ScheduleEvent(EVENT_CHECK_PALACE, 2s);
                    break;
                default:
                    break;
            }
            if (me->HasUnitState(UNIT_STATE_CASTING))
                break;
        }

        if (!me->HasUnitState(UNIT_STATE_CASTING))
            DoMeleeAttackIfReady();
    }

private:
    void Cleanup()
    {
        scheduler.CancelAll();
        _summons.DespawnAll();
    }

    void RefreshOutfit()
    {
        uint32 recipients = 0;
        for (auto const& reference : me->GetMap()->GetPlayers())
            if (Player* player = reference.GetSource())
                if (player->IsInWorld() && player->InSamePhase(me) && player->HaveAtClient(me))
                    if (sScriptMgr->OnBeforeMirrorImageDataRequest(player->GetSession(), me, me->GetGUID()))
                        ++recipients;
        LOG_INFO("scripts.well.palace", "Magus {}: refreshed dressed appearance for {} visible clients",
            me->GetEntry(), recipients);
    }

    void LaunchBomb()
    {
        std::vector<Unit*> targets = PalaceTargets(*me, 45.0f);
        if (targets.empty())
            return;
        for (uint32 index = 0; index < BombCount; ++index)
        {
            std::size_t const targetIndex = urand(0, uint32(targets.size() - 1));
            Unit* target = targets[targetIndex];
            // Separate the two visible spheres at launch, including when only one target remains.
            float const side = index % 2 ? -1.57079633f : 1.57079633f;
            Position position = me->GetFirstCollisionPosition(1.5f, me->GetRelativeAngle(target) + side);
            position.m_positionZ += BombHeight;
            position.SetOrientation(me->GetAbsoluteAngle(target));
            if (Creature* bomb = me->SummonCreature(NPC_ARCANE_BOMB, position, TEMPSUMMON_MANUAL_DESPAWN))
                bomb->AI()->SetGUID(target->GetGUID(), GUID_BOMB_TARGET);
            if (targets.size() > 1)
                targets.erase(targets.begin() + targetIndex);
        }
    }

    SummonList _summons;
    bool _exposed = false;
};

struct npc_fta_servant_hand : ScriptedAI
{
    explicit npc_fta_servant_hand(Creature* creature) : ScriptedAI(creature) { }

    void Reset() override
    {
        ReleaseTarget();
        _events.Reset();
        me->SetReactState(REACT_PASSIVE);
    }

    void AttackStart(Unit* /*target*/) override { }
    void MoveInLineOfSight(Unit* /*target*/) override { }

    void SetGUID(ObjectGuid const& guid, int32 type) override
    {
        if (type != GUID_SERVANT_TARGET)
            return;
        Unit* captive = ObjectAccessor::GetUnit(*me, guid);
        if (!IsLocalLiving(*me, captive))
        {
            me->DespawnOrUnsummon();
            return;
        }
        _target = guid;
        me->CastSpell(captive, SPELL_AZSHARA_SERVANT_FEAR, true);
        me->GetMotionMaster()->MoveFollow(captive, 1.0f, 0.0f);
        // Native combat state admits this attackable rescue objective to NPCBot targeting.
        for (Unit* target : PalaceTargets(*me))
            me->EngageWithTarget(target);
        _events.ScheduleEvent(EVENT_CHECK_SERVANT, 200ms);
        _events.ScheduleEvent(EVENT_END_SERVANT, 4s);
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_RELEASE_SERVANT)
            ReleaseTarget();
    }

    void JustDied(Unit* /*killer*/) override { ReleaseTarget(); }

    void UpdateAI(uint32 diff) override
    {
        _events.Update(diff);
        while (uint32 event = _events.ExecuteEvent())
        {
            Unit* captive = ObjectAccessor::GetUnit(*me, _target);
            Creature* queen = GetActor(*me, NPC_AZSHARA);
            if (event == EVENT_END_SERVANT || !IsLocalLiving(*me, captive) ||
                !IsLocalLiving(*me, queen) || !queen->IsEngaged() ||
                !captive->HasAura(SPELL_AZSHARA_SERVANT_FEAR, me->GetGUID()))
            {
                ReleaseTarget();
                me->DespawnOrUnsummon();
                return;
            }
            _events.ScheduleEvent(EVENT_CHECK_SERVANT, 200ms);
        }
    }

private:
    void ReleaseTarget()
    {
        RemoveLocalAura(*me, _target, SPELL_AZSHARA_SERVANT_FEAR, me->GetGUID());
        _target.Clear();
    }

    EventMap _events;
    ObjectGuid _target;
};

struct npc_fta_arcane_bomb : ScriptedAI
{
    explicit npc_fta_arcane_bomb(Creature* creature) : ScriptedAI(creature) { }

    void Reset() override
    {
        Cleanup();
        me->SetReactState(REACT_PASSIVE);
        me->SetImmuneToAll(false, true);
        // The private template inherits stock Arcane Sphere's trigger flags and gravity-free movement.
        me->SetIsCombatDisallowed(true);
        me->SetWalk(false);
    }

    void AttackStart(Unit* /*target*/) override { }
    void MoveInLineOfSight(Unit* /*target*/) override { }

    void SetGUID(ObjectGuid const& guid, int32 type) override
    {
        if (type != GUID_BOMB_TARGET || _active)
            return;
        Unit* target = ObjectAccessor::GetUnit(*me, guid);
        if (!IsLocalLiving(*me, target))
        {
            me->DespawnOrUnsummon();
            return;
        }
        // A visible slow sphere heads to the original position, allowing players to sidestep.
        _active = true;
        _arrived = false;
        _destination = target->GetPosition();
        _destination.m_positionZ += BombHeight;
        // Match stock Arcane Sphere's delayed movement start. Never move the static floor-marker model.
        _events.ScheduleEvent(EVENT_START_PROJECTILE, 200ms);
        _events.ScheduleEvent(EVENT_END_PROJECTILE, 25s);
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_CLEAR_PROJECTILE)
            Cleanup();
    }

    void MovementInform(uint32 type, uint32 id) override
    {
        if (_active && type == POINT_MOTION_TYPE && id == POINT_ARCANE_BOMB)
        {
            // Check the destination before despawning, even if the spline ends between proximity checks.
            _arrived = true;
            _events.RescheduleEvent(EVENT_CHECK_PROJECTILE, 1ms);
        }
    }

    void UpdateAI(uint32 diff) override
    {
        if (!_active)
            return;
        _events.Update(diff);
        while (uint32 event = _events.ExecuteEvent())
        {
            if (event == EVENT_END_PROJECTILE)
            {
                Cleanup();
                me->DespawnOrUnsummon();
                return;
            }
            Creature* queen = GetActor(*me, NPC_AZSHARA);
            if (!IsLocalLiving(*me, queen) || !queen->IsEngaged())
            {
                Cleanup();
                me->DespawnOrUnsummon();
                return;
            }
            if (event == EVENT_START_PROJECTILE)
            {
                me->GetMotionMaster()->MovePoint(POINT_ARCANE_BOMB, _destination,
                    FORCED_MOVEMENT_RUN, BombSpeed, false);
                _events.ScheduleEvent(EVENT_CHECK_PROJECTILE, 100ms);
                continue;
            }
            // The carrier floats above the floor; keep the authored 2.5-yard horizontal collision radius.
            std::vector<Unit*> targets = PalaceTargets(*me, BombRadius + BombHeight);
            std::erase_if(targets, [this](Unit const* target) { return me->GetExactDist2d(target) > BombRadius; });
            if (!targets.empty() || _arrived)
            {
                for (Unit* target : targets)
                {
                    me->CastSpell(target, SPELL_MAGUS_ARCANE_BOMB_IMPACT, true);
                    me->CastSpell(target, SPELL_MAGUS_ARCANE_BOMB_SLOW, true);
                    queen->AI()->SetGUID(target->GetGUID(), GUID_BOMB_SLOWED);
                }
                Cleanup();
                me->DespawnOrUnsummon();
                return;
            }
            _events.ScheduleEvent(EVENT_CHECK_PROJECTILE, 100ms);
        }
    }

private:
    void Cleanup()
    {
        _active = false;
        _arrived = false;
        _events.Reset();
        if (me->IsInWorld())
            me->StopMoving();
    }

    EventMap _events;
    Position _destination;
    bool _active = false;
    bool _arrived = false;
};

// Retain the old template binding; the revised encounter does not summon the royal focus.
struct npc_fta_royal_focus : ScriptedAI
{
    explicit npc_fta_royal_focus(Creature* creature) : ScriptedAI(creature)
    {
        me->SetReactState(REACT_PASSIVE);
    }

    void AttackStart(Unit* /*target*/) override { }
    void UpdateAI(uint32 /*diff*/) override { }
};

void AddSC_boss_fta_azshara()
{
    RegisterCreatureAI(boss_fta_azshara);
    RegisterCreatureAI(npc_fta_azshara_image);
    RegisterSpellScript(spell_fta_azshara_glacial_ray);
    RegisterCreatureAI(npc_fta_enchanted_magus);
    RegisterCreatureAI(npc_fta_servant_hand);
    RegisterCreatureAI(npc_fta_arcane_bomb);
    RegisterCreatureAI(npc_fta_royal_focus);
}
