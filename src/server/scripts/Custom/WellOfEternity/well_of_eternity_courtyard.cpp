#include "well_of_eternity_raid.h"
#include "bot_ai.h"
#include "botmgr.h"
#include "bpet_ai.h"
#include "Creature.h"
#include "CreatureScript.h"
#include "InstanceScript.h"
#include "Map.h"
#include "MotionMaster.h"
#include "ObjectAccessor.h"
#include "Pet.h"
#include "Player.h"
#include "ScriptedCreature.h"
#include "SpellAuras.h"
#include "TemporarySummon.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <unordered_set>
#include <vector>

using namespace FTAWell;

namespace
{
    // Formation coordinates and portal routing: Project-Neltharion-4.3.4/boss_perotharn.cpp.
    // The palace trunk plus three outgoing portal arms form the courtyard's four visible arms.
    constexpr uint32 MarchingDemonEntry = 939033;
    constexpr uint32 GuardianEntry = 939034;
    enum CourtyardData : uint32
    {
        CourtyardHeldData = 1002,
        CourtyardPortalData,
        CourtyardNodeData,
        CourtyardHoldAlongData,
        CourtyardTrackData
    };

    constexpr float CloakRadius = 25.0f;
    constexpr int32 ShadowInvisibilityDetection = 1000;
    constexpr float ContactRadius = 2.6f;
    constexpr float GuardianRadius = 8.0f;
    constexpr float ContactHeight = 3.0f;
    constexpr float GuardianHeight = 5.0f;
    constexpr float MarchSpeed = 7.0f;
    constexpr float ApproachRadius = 32.0f;
    constexpr float AssistRadius = 50.0f;
    constexpr float EscortLeash = 110.0f;
    constexpr float Pi = 3.14159265358979323846f;
    constexpr uint32 TrafficSlotMs = 333;
    constexpr uint32 HoldAlongScale = 1000000;

    enum CourtyardSpells : uint32
    {
        SPELL_WHITE_SMOKE_FLARE = 30262
    };

    enum CourtyardEvents : uint32
    {
        EVENT_COURTYARD_PULSE = 1,
        EVENT_TRAFFIC_PAIR,
        EVENT_WALL_BEGIN,
        EVENT_WALL_END,
        EVENT_WALL_READY,
        EVENT_CONTACT_CHECK,
        EVENT_MARCH_NEXT,
        EVENT_APPROACH_CHECK,
        EVENT_ESCORT_CHECK,
        EVENT_ESCORT_ABANDON
    };

    enum CourtyardPoints : uint32
    {
        POINT_ILLIDAN_INTERCEPT = 1
    };

    enum IllidanTexts : uint8
    {
        SAY_SHADOWCLOAK = 2,
        SAY_GUARDIAN_WARNING = 4,
        SAY_HOLD_THEM_BACK = 5,
        SAY_MAGIC_FADING = 6
    };

    // A common centerline keeps both columns parallel. The five stair points use the player's
    // measured top and bottom; short direct splines avoid detours through the converted stair navmesh.
    std::array<Position, 8> const MarchTrunk =
    {{
        {3425.973511f, -5036.379150f, 196.783f},
        {3406.935181f, -5003.596680f, 196.783f},
        {3391.26f, -4977.66f, 196.78f},
        {3387.5225f, -4972.0525f, 192.855f},
        {3383.785f, -4966.445f, 188.93f},
        {3380.0475f, -4960.8375f, 185.005f},
        {3376.31f, -4955.23f, 181.08f},
        {3342.861816f, -4902.816406f, 181.078f}
    }};
    constexpr uint32 TrunkNodeCount = uint32(MarchTrunk.size());
    constexpr uint32 CrossingNode = TrunkNodeCount + 2;
    constexpr uint32 MarchNodeCount = TrunkNodeCount + 4;
    std::array<std::array<Position, 4>, 3> const MarchRoutes =
    {{
        {{{3334.526733f, -4897.056641f, 181.078f}, {3323.735962f, -4899.107910f, 181.078f},
            {3282.26f, -4919.24f, 181.08f},
            {3259.882813f, -4940.121094f, 181.68f}}},
        {{{3339.591431f, -4893.200684f, 181.078f}, {3344.866821f, -4885.416992f, 181.078f},
            {3378.090454f, -4864.707642f, 181.3915f},
            {3411.314087f, -4843.998291f, 181.705f}}},
        {{{3333.692871f, -4888.826660f, 181.078f}, {3311.006470f, -4853.836426f, 181.078f},
            {3300.339905f, -4837.159912f, 181.2745f},
            {3289.673340f, -4820.483398f, 181.471f}}}
    }};

    // CPP/TDB434.22011 map-939 placements for original Guardian Demon entry 54927.
    std::array<Position, 4> const GuardianPositions =
    {{
        {3330.55f, -4916.11f, 184.508f, 1.53589f},
        {3257.82f, -4867.4f, 183.356f, 6.16101f},
        {3358.83f, -4897.36f, 183.356f, 3.03687f},
        {3343.92f, -4811.94f, 185.154f, 4.38078f}
    }};

    Position const& MarchCenter(uint32 branch, uint32 node)
    {
        return node < TrunkNodeCount ? MarchTrunk[node] : MarchRoutes[branch][node - TrunkNodeCount];
    }

    Position MarchNode(uint32 branch, uint32 track, uint32 node)
    {
        Position position = MarchCenter(branch, node);
        // Shared nodes have identical coordinates for every destination, allowing diversion at the fork.
        uint32 next = node + 1 < (node < TrunkNodeCount ? TrunkNodeCount : MarchNodeCount) ? node + 1 : node;
        uint32 previous = node ? node - 1 : node;
        float direction = MarchCenter(branch, previous).GetAbsoluteAngle(MarchCenter(branch, next));
        float offset = track ? -2.0f : 2.0f;
        position.m_positionX -= std::sin(direction) * offset;
        position.m_positionY += std::cos(direction) * offset;
        return position;
    }

    float NearestCrossing(Position const& position, uint32 activeBranches, Position& crossing,
        float& direction, uint32& crossingBranch)
    {
        float distance = std::numeric_limits<float>::max();
        for (uint32 branch = 0; branch < MarchRoutes.size(); ++branch)
        {
            if (!(activeBranches & (1u << branch)))
                continue;
            Position const& point = MarchCenter(branch, CrossingNode);
            if (std::abs(position.GetPositionZ() - point.GetPositionZ()) > GuardianHeight)
                continue;
            float candidate = position.GetExactDist2d(&point);
            if (candidate < distance)
            {
                distance = candidate;
                crossing = point;
                direction = MarchCenter(branch, CrossingNode - 1).GetAbsoluteAngle(point);
                crossingBranch = branch;
            }
        }
        return distance;
    }

    float NearestLane(Position const& position, uint32 activeBranches, Position& nearest, float& direction,
        uint32* laneBranch = nullptr, uint32* laneNode = nullptr, float* laneAlong = nullptr,
        bool outgoingOnly = false)
    {
        float distance = std::numeric_limits<float>::max();
        for (uint32 branch = 0; branch < MarchRoutes.size(); ++branch)
        {
            if (!(activeBranches & (1u << branch)))
                continue;
            for (uint32 track = 0; track < 2; ++track)
                for (uint32 node = outgoingOnly ? TrunkNodeCount : 1; node < MarchNodeCount; ++node)
                {
                    Position const& start = MarchNode(branch, track, node - 1);
                    Position const& end = MarchNode(branch, track, node);
                    float dx = end.GetPositionX() - start.GetPositionX();
                    float dy = end.GetPositionY() - start.GetPositionY();
                    float lengthSquared = dx * dx + dy * dy;
                    if (lengthSquared < 0.01f)
                        continue;
                    float along = std::clamp(((position.GetPositionX() - start.GetPositionX()) * dx +
                        (position.GetPositionY() - start.GetPositionY()) * dy) / lengthSquared, 0.0f, 1.0f);
                    Position point(start.GetPositionX() + dx * along, start.GetPositionY() + dy * along,
                        start.GetPositionZ() + (end.GetPositionZ() - start.GetPositionZ()) * along);
                    if (std::abs(position.GetPositionZ() - point.GetPositionZ()) > GuardianHeight)
                        continue;
                    float candidate = position.GetExactDist2d(&point);
                    if (candidate < distance)
                    {
                        distance = candidate;
                        nearest = point;
                        direction = std::atan2(dy, dx);
                        if (laneBranch)
                            *laneBranch = branch;
                        if (laneNode)
                            *laneNode = node;
                        if (laneAlong)
                            *laneAlong = along;
                    }
                }
        }
        return distance;
    }

    bool IsLocalLivingUnit(Creature const& source, Unit const* target)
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
        if (target->IsNPCBotPet())
        {
            bot_pet_ai const* petAI = target->ToCreature()->GetBotPetAI();
            Creature const* owner = petAI ? petAI->GetPetsOwner() : nullptr;
            if (!owner || !owner->IsInWorld() || owner->FindMap() != source.FindMap() || !owner->IsNPCBot())
                return false;
            bot_ai const* ai = owner->ToCreature()->GetBotAI();
            return ai && !ai->IsDuringTeleport();
        }
        return true;
    }

    // Roster pointers are examined only in the current map update. A transfer can leave an owned
    // bot in its roster after detaching it from the map, so never call its GetMap() before FindMap().
    std::vector<Unit*> CourtyardParticipants(Creature const& source, float range)
    {
        std::vector<Unit*> result;
        std::unordered_set<ObjectGuid> seen;
        auto append = [&](Unit* target)
        {
            if (IsLocalLivingUnit(source, target) && source.IsWithinDistInMap(target, range) &&
                seen.insert(target->GetGUID()).second)
                result.push_back(target);
        };
        if (!source.IsInWorld() || !source.FindMap())
            return result;
        for (auto const& ref : source.FindMap()->GetPlayers())
        {
            Player* player = ref.GetSource();
            if (!IsLocalLivingUnit(source, player))
                continue;
            append(player);
            append(player->GetPet());
            if (!player->HaveBot())
                continue;
            for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
            {
                if (!IsLocalLivingUnit(source, bot))
                    continue;
                append(bot);
                append(bot->GetBotAI()->GetBotsPet());
            }
        }
        return result;
    }

    bool IsCourtyardRunning(Creature const& source)
    {
        InstanceScript* instance = source.GetInstanceScript();
        return instance && instance->GetBossState(BOSS_PEROTHARN) != DONE;
    }

    bool IsTrafficHeld(Creature const& source)
    {
        Creature* illidan = GetActor(source, NPC_ILLIDAN);
        if (!illidan || !illidan->IsAIEnabled || source.GetEntry() != MarchingDemonEntry || !source.IsAIEnabled)
            return false;
        uint32 held = illidan->AI()->GetData(CourtyardHeldData);
        uint32 branch = source.AI()->GetData(CourtyardPortalData);
        if (!held || branch != held - 1)
            return false;
        uint32 node = source.AI()->GetData(CourtyardNodeData);
        // The shared trunk must keep moving. Held destinations divert only on reaching its fork,
        // retaining an assigned stream upstream so that this arm immediately recovers after release.
        if (node < TrunkNodeCount)
            return false;
        uint32 holdNode = illidan->AI()->GetData(CourtyardNodeData);
        if (!holdNode || holdNode >= MarchNodeCount)
            return false;
        if (node != holdNode)
            return node < holdNode;
        uint32 track = source.AI()->GetData(CourtyardTrackData);
        Position start = MarchNode(branch, track, holdNode - 1);
        Position end = MarchNode(branch, track, holdNode);
        float along = float(illidan->AI()->GetData(CourtyardHoldAlongData)) / float(HoldAlongScale);
        float dx = end.GetPositionX() - start.GetPositionX();
        float dy = end.GetPositionY() - start.GetPositionY();
        return (source.GetPositionX() - start.GetPositionX() - dx * along) * dx
            + (source.GetPositionY() - start.GetPositionY() - dy * along) * dy <= 0.0f;
    }

    Player* CompanionOwner(Unit* target)
    {
        if (target->IsPlayer())
            return nullptr;
        if (target->IsNPCBot())
            return target->ToCreature()->GetBotOwner();
        if (target->IsNPCBotPet())
        {
            bot_pet_ai const* ai = target->ToCreature()->GetBotPetAI();
            Creature* owner = ai ? ai->GetPetsOwner() : nullptr;
            return owner && owner->IsInWorld() ? owner->GetBotOwner() : nullptr;
        }
        Unit* owner = target->GetOwner();
        if (!owner)
            return nullptr;
        if (owner->IsNPCBot())
            return owner->ToCreature()->GetBotOwner();
        return owner->ToPlayer();
    }

    bool CorrectCompanionPath(Creature& hazard, Unit& target, float radius)
    {
        Player* owner = CompanionOwner(&target);
        if (!IsLocalLivingUnit(hazard, owner) || !owner->HasAura(SPELL_ILLIDAN_SHADOWCLOAK) ||
            !target.HasAura(SPELL_ILLIDAN_SHADOWCLOAK) ||
            target.IsInCombat() || owner->IsInCombat() || owner->GetExactDist(&target) > CloakRadius ||
            hazard.GetExactDist2d(owner) <= radius + 1.0f)
            return false;
        // A cloaked owner's bots and pets cannot be ordered through Cataclysm traffic precisely.
        // Correct only an idle companion's accidental path; a fighting or distant unit remains lethal.
        target.NearTeleportTo(owner->GetPositionX(), owner->GetPositionY(), owner->GetPositionZ(),
            owner->GetOrientation());
        return true;
    }

    void CheckFatalContact(Creature& hazard, float radius, bool requireUncloaked)
    {
        for (Unit* target : CourtyardParticipants(hazard, radius + 1.0f))
        {
            float height = requireUncloaked ? GuardianHeight : ContactHeight;
            if (std::abs(target->GetPositionZ() - hazard.GetPositionZ()) > height ||
                hazard.GetExactDist2d(target) > radius ||
                (requireUncloaked && (target->HasAura(SPELL_ILLIDAN_SHADOWCLOAK) ||
                    !hazard.IsWithinLOSInMap(target))))
                continue;
            if (!CorrectCompanionPath(hazard, *target, radius))
                Unit::Kill(&hazard, target);
        }
    }

    struct npc_fta_courtyard_demon : ScriptedAI
    {
        explicit npc_fta_courtyard_demon(Creature* creature) : ScriptedAI(creature) { }

        void Reset() override
        {
            _events.Reset();
            me->SetReactState(REACT_PASSIVE);
            // The upstream traffic is passive until hit. As an environmental procession here,
            // immunity prevents NPCBots from turning the visual lane into an ordinary trash pull.
            me->SetImmuneToPC(true);
            me->SetImmuneToNPC(true);
            me->SetWalk(false);
            _events.ScheduleEvent(EVENT_CONTACT_CHECK, 200ms);
        }

        void MoveInLineOfSight(Unit* /*who*/) override { }
        void AttackStart(Unit* /*who*/) override { }

        void SetData(uint32 type, uint32 value) override
        {
            if (type == CourtyardNodeData && _configured && value + 1 < MarchNodeCount)
            {
                _node = value + 1;
                MoveToNode();
                return;
            }
            if (type != CourtyardPortalData || value >= MarchRoutes.size() * 2)
                return;
            _branch = value / 2;
            _track = value % 2;
            _node = 1;
            _configured = true;
            MoveToNode();
        }

        uint32 GetData(uint32 type) const override
        {
            if (type == CourtyardHeldData)
                return IsTrafficHeld(*me);
            if (type == CourtyardPortalData)
                return _branch;
            if (type == CourtyardNodeData)
                return _node;
            if (type == CourtyardTrackData)
                return _track;
            return 0;
        }

        void MovementInform(uint32 type, uint32 id) override
        {
            if (!_configured || type != POINT_MOTION_TYPE || id != _node)
                return;
            // DirectExpire resets the top generator after this callback. Launching the next point
            // here would stop its new spline, so advance only after MotionMaster finishes expiring.
            _events.RescheduleEvent(EVENT_MARCH_NEXT, 1ms);
        }

        void UpdateAI(uint32 diff) override
        {
            _events.Update(diff);
            while (uint32 event = _events.ExecuteEvent())
            {
                if (event == EVENT_MARCH_NEXT)
                {
                    DivertAtTrunk();
                    if (_configured && !IsTrafficHeld(*me))
                    {
                        // StopMoving/Clear can finalize an unfinished point. Only actual arrival
                        // advances the route; the tolerance permits one frame of relocation lag.
                        Position destination = MarchNode(_branch, _track, _node);
                        if (me->GetExactDist(&destination) <= 0.75f)
                        {
                            if (++_node >= MarchNodeCount)
                            {
                                me->DespawnOrUnsummon();
                                return;
                            }
                        }
                        // A cancelled or delayed arrival retries the same destination; it never
                        // skips a segment or leaves a valid procession permanently stalled.
                        MoveToNode();
                    }
                    continue;
                }
                if (event != EVENT_CONTACT_CHECK)
                    continue;
                _events.ScheduleEvent(EVENT_CONTACT_CHECK, 200ms);
                InstanceScript* instance = me->GetInstanceScript();
                if (!IsCourtyardRunning(*me) || !instance ||
                    (instance->GetData(DATA_PORTALS_CLOSED) & (1u << _branch)))
                {
                    me->DespawnOrUnsummon();
                    return;
                }
                DivertAtTrunk();
                bool held = IsTrafficHeld(*me);
                if (held != _held)
                {
                    _held = held;
                    if (held)
                    {
                        me->StopMoving();
                        me->GetMotionMaster()->Clear();
                    }
                    else if (_configured)
                        MoveToNode();
                }
                if (!held)
                    CheckFatalContact(*me, ContactRadius, false);
            }
        }

        void MoveToNode()
        {
            if (_node < MarchNodeCount && !IsTrafficHeld(*me))
                me->GetMotionMaster()->MovePoint(_node, MarchNode(_branch, _track, _node),
                    FORCED_MOVEMENT_RUN, MarchSpeed, false);
        }

        void DivertAtTrunk()
        {
            // Divert only at the fork, preserving destination assignments throughout the trunk.
            // Redirecting palace rows when a hold begins empties the arm for a full trunk transit
            // after release; repeated holds can then prevent that branch from receiving any traffic.
            if (!_configured || _node < TrunkNodeCount - 1 || _node > TrunkNodeCount)
                return;
            Position fork = MarchNode(_branch, _track, TrunkNodeCount - 1);
            if (me->GetExactDist2d(&fork) > 1.0f)
                return;
            Creature* illidan = GetActor(*me, NPC_ILLIDAN);
            uint32 held = illidan && illidan->IsAIEnabled ? illidan->AI()->GetData(CourtyardHeldData) : 0;
            if (held != _branch + 1)
                return;
            uint32 closed = me->GetInstanceScript()->GetData(DATA_PORTALS_CLOSED);
            for (uint32 offset = 1; offset < MarchRoutes.size(); ++offset)
            {
                uint32 branch = (_branch + offset) % MarchRoutes.size();
                if (!(closed & (1u << branch)))
                {
                    _branch = branch;
                    if (_node == TrunkNodeCount)
                    {
                        me->StopMoving();
                        me->GetMotionMaster()->Clear();
                        MoveToNode();
                    }
                    return;
                }
            }
        }

        EventMap _events;
        uint32 _branch = 0;
        uint32 _track = 0;
        uint32 _node = 1;
        bool _configured = false;
        bool _held = false;
    };

    struct npc_fta_courtyard_guardian : ScriptedAI
    {
        explicit npc_fta_courtyard_guardian(Creature* creature) : ScriptedAI(creature) { }

        void Reset() override
        {
            _events.Reset();
            me->SetReactState(REACT_PASSIVE);
            // Original Guardian Demon remains rooted and waits for Demonic Grip, rather than chasing.
            me->AddUnitState(UNIT_STATE_ROOT);
            me->SetImmuneToPC(true);
            me->SetImmuneToNPC(true);
            _events.ScheduleEvent(EVENT_CONTACT_CHECK, 200ms);
        }

        void MoveInLineOfSight(Unit* /*who*/) override { }
        void AttackStart(Unit* /*who*/) override { }

        void UpdateAI(uint32 diff) override
        {
            _events.Update(diff);
            if (!_events.ExecuteEvent())
                return;
            _events.ScheduleEvent(EVENT_CONTACT_CHECK, 200ms);
            InstanceScript* instance = me->GetInstanceScript();
            if (!IsCourtyardRunning(*me) || !instance || instance->GetData(DATA_PORTALS_CLOSED) == 7)
            {
                me->DespawnOrUnsummon();
                return;
            }
            CheckFatalContact(*me, GuardianRadius, true);
        }

        EventMap _events;
    };

    struct npc_fta_courtyard_illidanAI : ScriptedAI
    {
        explicit npc_fta_courtyard_illidanAI(Creature* creature) : ScriptedAI(creature) { }

        void Reset() override
        {
            ClearCourtyard();
            _events.Reset();
            // Keep Illidan visible to participants hidden by his Peroth'arn invisibility spell.
            me->m_invisibilityDetect.AddFlag(INVISIBILITY_GENERAL);
            me->m_invisibilityDetect.SetValue(INVISIBILITY_GENERAL, ShadowInvisibilityDetection);
            me->SetReactState(REACT_PASSIVE);
            // ShatterCore's escort applies these immunities; damage is additionally guarded below.
            me->SetImmuneToPC(true);
            me->SetImmuneToNPC(true);
            _events.ScheduleEvent(EVENT_COURTYARD_PULSE, 1s);
        }

        void MoveInLineOfSight(Unit* /*who*/) override { }
        void AttackStart(Unit* /*who*/) override { }
        void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*type*/,
            SpellSchoolMask /*school*/) override { damage = 0; }

        bool CanAlwaysBeDetectable(WorldObject const* seer) override
        {
            if (!seer || !seer->IsInWorld() || seer->FindMap() != me->FindMap() || !me->InSamePhase(seer))
                return false;
            Unit const* unit = seer->ToUnit();
            if (!unit)
                return false;
            // Keep the real stealth shader/animation without hiding the escort from raid participants.
            // Legion creatures still use normal detection, and cloaked Illidan remains immune to attack.
            if (unit->IsPlayer() || unit->IsNPCBotOrPet())
                return true;
            Unit const* owner = unit->GetCharmerOrOwner();
            return owner && (owner->IsPlayer() || owner->IsNPCBot());
        }

        uint32 GetData(uint32 type) const override
        {
            switch (type)
            {
                case CourtyardHeldData: return _held ? _holdBranch + 1 : 0;
                case CourtyardNodeData: return _holdNode;
                case CourtyardHoldAlongData: return uint32(_holdAlong * float(HoldAlongScale));
                default: return 0;
            }
        }

        void SetGUID(ObjectGuid const& guid, int32 type) override
        {
            if (type == DATA_COURTYARD_LEADER)
                _leader = guid;
        }

        void DoAction(int32 action) override
        {
            if (action == ACTION_RESET_COURTYARD_ESCORT)
            {
                ClearEscort(true);
                return;
            }
            if (action == ACTION_HOLD_COURTYARD_TRAFFIC && _active && _wallReady && !_held && !_intercepting &&
                me->GetInstanceScript()->GetData(DATA_PORTALS_CLOSED) != 7)
            {
                Player* leader = Leader();
                if (!leader)
                    return;
                Position nearest;
                float laneDirection = 0.0f;
                uint32 branch = 0;
                if (NearestCrossing(*leader, ActiveBranches(), nearest, laneDirection, branch) > ApproachRadius)
                    return;
                MoveToIntercept(*leader, nearest, laneDirection);
                PrepareWall(branch, CrossingNode, 1.0f);
                RequestHold(1ms);
            }
        }

        Player* Leader()
        {
            if (!me->IsInWorld() || !me->FindMap())
                return nullptr;
            Player* current = ObjectAccessor::GetPlayer(*me, _leader);
            if (IsEscortParticipant(current))
                return current;
            _leader.Clear();
            Player* nearest = nullptr;
            for (auto const& ref : me->FindMap()->GetPlayers())
            {
                Player* player = ref.GetSource();
                if (!IsEscortParticipant(player))
                    continue;
                if (!nearest || me->GetExactDist2d(player) < me->GetExactDist2d(nearest))
                    nearest = player;
            }
            if (nearest)
                _leader = nearest->GetGUID();
            return nearest;
        }

        bool IsEscortParticipant(Player const* player) const
        {
            return IsLocalLivingUnit(*me, player) && me->IsWithinDistInMap(player, EscortLeash)
                && player->GetPositionX() >= 3120.0f && player->GetPositionX() <= 3540.0f
                && player->GetPositionY() >= -5120.0f && player->GetPositionY() <= -4750.0f
                && player->GetPositionZ() >= 170.0f && player->GetPositionZ() <= 215.0f;
        }

        void MovementInform(uint32 type, uint32 id) override
        {
            if (type == POINT_MOTION_TYPE && id == POINT_ILLIDAN_INTERCEPT && _intercepting)
                me->SetFacingTo(me->GetAbsoluteAngle(_holdPosition));
        }

        void UpdateAI(uint32 diff) override
        {
            _events.Update(diff);
            while (uint32 event = _events.ExecuteEvent())
            {
                switch (event)
                {
                    case EVENT_COURTYARD_PULSE:
                        Pulse();
                        _events.ScheduleEvent(EVENT_COURTYARD_PULSE, 1s);
                        break;
                    case EVENT_TRAFFIC_PAIR:
                        if (_trafficActive)
                            SpawnPair();
                        if (_trafficActive && me->GetInstanceScript()->GetData(DATA_PORTALS_CLOSED) != 7)
                            _events.ScheduleEvent(EVENT_TRAFFIC_PAIR, Milliseconds(TrafficSlotMs));
                        break;
                    case EVENT_APPROACH_CHECK:
                        CheckApproach();
                        if (_active)
                            _events.ScheduleEvent(EVENT_APPROACH_CHECK, 200ms);
                        break;
                    case EVENT_ESCORT_CHECK:
                        if (_active)
                        {
                            Player* leader = Leader();
                            if (leader && !_held && !_intercepting)
                                FollowOrObserve(*leader);
                            else if (!leader && !_followingLeader.IsEmpty())
                                StopFollowing();
                            _events.ScheduleEvent(EVENT_ESCORT_CHECK, 200ms);
                        }
                        break;
                    case EVENT_WALL_BEGIN:
                        if (_active && IsCourtyardRunning(*me) && Leader() &&
                            me->GetInstanceScript()->GetData(DATA_PORTALS_CLOSED) != 7)
                        {
                            _held = true;
                            Talk(SAY_HOLD_THEM_BACK);
                            me->HandleEmoteCommand(EMOTE_ONESHOT_SPELL_CAST_OMNI);
                            SpawnDistractionFlares();
                            UpdateCloak();
                            _events.ScheduleEvent(EVENT_WALL_END, 20s);
                            _events.ScheduleEvent(EVENT_WALL_READY, 30s);
                        }
                        else if (_active)
                        {
                            _intercepting = false;
                            _wallReady = true;
                        }
                        break;
                    case EVENT_WALL_END:
                        _held = false;
                        _intercepting = false;
                        me->RemoveDynObject(SPELL_WHITE_SMOKE_FLARE);
                        if (_active)
                            Talk(SAY_MAGIC_FADING);
                        break;
                    case EVENT_WALL_READY:
                        _wallReady = true;
                        break;
                    case EVENT_ESCORT_ABANDON:
                        if (_active && !Leader())
                            FailEscort();
                        break;
                    default:
                        break;
                }
            }
        }

        void Pulse()
        {
            InstanceScript* instance = me->GetInstanceScript();
            if (!IsCourtyardRunning(*me))
            {
                if (_active || _trafficActive)
                    ClearCourtyard();
                return;
            }
            // Environmental traffic runs even before Nozdormu's speech, and survives escort failure.
            if (!_trafficActive && instance->GetData(DATA_PORTALS_CLOSED) != 7 &&
                !me->FindMap()->GetPlayers().IsEmpty())
            {
                _trafficActive = true;
                SpawnGuardians();
                PrewarmTraffic();
                _events.ScheduleEvent(EVENT_TRAFFIC_PAIR, Milliseconds(TrafficSlotMs));
            }
            RemoveClosedBranches();
            if (!instance->GetData(DATA_COURTYARD_ESCORT))
            {
                if (_active)
                    ClearEscort(instance->GetData(DATA_COURTYARD_RESTART_REQUIRED));
                return;
            }
            if (!_active)
            {
                _active = true;
                _wallReady = true;
                Talk(SAY_SHADOWCLOAK);
                _events.ScheduleEvent(EVENT_APPROACH_CHECK, 200ms);
                _events.ScheduleEvent(EVENT_ESCORT_CHECK, 200ms);
            }
            Player* leader = Leader();
            if (!leader)
            {
                StopFollowing();
                if (!HasLivingPlayer(*me, 5000.0f))
                    FailEscort();
                else if (!_events.HasTimeUntilEvent(EVENT_ESCORT_ABANDON))
                    _events.ScheduleEvent(EVENT_ESCORT_ABANDON, 5s);
                return;
            }
            _events.CancelEvent(EVENT_ESCORT_ABANDON);
            UpdateCloak();
        }

        void FailEscort()
        {
            if (InstanceScript* instance = me->GetInstanceScript())
                instance->SetData(DATA_COURTYARD_RESET, 1);
        }

        void UpdateCloak()
        {
            auto refresh = [&](Unit& target)
            {
                Aura* aura = target.GetAura(SPELL_ILLIDAN_SHADOWCLOAK);
                if (!aura)
                    aura = target.AddAura(SPELL_ILLIDAN_SHADOWCLOAK, &target);
                if (aura)
                {
                    aura->SetMaxDuration(3000);
                    aura->SetDuration(3000);
                    _cloaked.insert(target.GetGUID());
                }
            };
            if (!me->IsInCombat())
            {
                me->SetImmuneToNPC(true);
                refresh(*me);
            }
            else
                me->RemoveAurasDueToSpell(SPELL_ILLIDAN_SHADOWCLOAK);
            for (Unit* target : CourtyardParticipants(*me, CloakRadius))
            {
                if (me->GetExactDist(target) > CloakRadius)
                    continue;
                if (target->IsInCombat())
                {
                    target->RemoveAurasDueToSpell(SPELL_ILLIDAN_SHADOWCLOAK);
                    continue;
                }
                refresh(*target);
            }
        }

        uint32 ActiveBranches() const
        {
            uint32 closed = me->GetInstanceScript()->GetData(DATA_PORTALS_CLOSED);
            return (~closed) & 7u;
        }

        void CheckApproach()
        {
            if (!_active || !_wallReady || _held || _intercepting || !IsCourtyardRunning(*me))
                return;
            uint32 branches = ActiveBranches();
            if (!branches)
                return;
            Player* approaching = nullptr;
            Position lane;
            float direction = 0.0f;
            uint32 branch = 0;
            float closest = ApproachRadius;
            for (auto const& ref : me->FindMap()->GetPlayers())
            {
                Player* player = ref.GetSource();
                if (!IsLocalLivingUnit(*me, player) || me->GetExactDist2d(player) > AssistRadius)
                    continue;
                Position candidate;
                float angle = 0.0f;
                uint32 candidateBranch = 0;
                float distance = NearestCrossing(*player, branches, candidate, angle, candidateBranch);
                if (distance < closest)
                {
                    closest = distance;
                    approaching = player;
                    lane = candidate;
                    direction = angle;
                    branch = candidateBranch;
                }
            }
            if (!approaching)
                return;
            // Checking every 200ms at 32 yards gives the locally observed 8.9-yard/sec cloaked run
            // time for this voiced warning before traffic stops, well outside its fatal 2.6 yards.
            MoveToIntercept(*approaching, lane, direction);
            PrepareWall(branch, CrossingNode, 1.0f);
            Talk(SAY_GUARDIAN_WARNING);
            RequestHold(2s);
        }

        void RequestHold(Milliseconds delay)
        {
            // Recheck both sides after the cooldown, including a raid that waits or doubles back.
            // No retreat to an earlier trigger or new gossip selection is required for another gap.
            _wallReady = false;
            _intercepting = true;
            _events.CancelEvent(EVENT_WALL_BEGIN);
            _events.ScheduleEvent(EVENT_WALL_BEGIN, delay);
        }

        void PrepareWall(uint32 branch, uint32 node, float along)
        {
            _holdBranch = branch;
            _holdNode = node;
            _holdAlong = along;
            Position const& start = MarchCenter(branch, node - 1);
            Position const& end = MarchCenter(branch, node);
            _holdPosition.Relocate(start.GetPositionX() + (end.GetPositionX() - start.GetPositionX()) * along,
                start.GetPositionY() + (end.GetPositionY() - start.GetPositionY()) * along,
                start.GetPositionZ() + (end.GetPositionZ() - start.GetPositionZ()) * along,
                start.GetAbsoluteAngle(end));
        }

        void SpawnDistractionFlares()
        {
            me->RemoveDynObject(SPELL_WHITE_SMOKE_FLARE);
            float normal = _holdPosition.GetOrientation() + Pi / 2.0f;
            for (float offset : {-6.0f, -2.0f, 2.0f, 6.0f})
            {
                Position position(_holdPosition.GetPositionX() + std::cos(normal) * offset,
                    _holdPosition.GetPositionY() + std::sin(normal) * offset, _holdPosition.GetPositionZ());
                me->UpdateAllowedPositionZ(position.m_positionX, position.m_positionY, position.m_positionZ);
                // Native Wrath White Smoke Flare creates one persistent visual at each destination.
                // Illidan owns all four, so hold completion/reset can remove them together immediately.
                me->CastSpell(position.GetPositionX(), position.GetPositionY(), position.GetPositionZ(),
                    SPELL_WHITE_SMOKE_FLARE, true);
            }
        }

        void StopFollowing()
        {
            _followingLeader.Clear();
            me->AttackStop();
            me->CombatStop(true);
            me->StopMoving();
            me->GetMotionMaster()->Clear();
            me->SetImmuneToNPC(true);
        }

        bool IsSafeIntercept(Position const& position, uint32 branches) const
        {
            Position nearest;
            float direction = 0.0f;
            if (NearestLane(position, branches, nearest, direction) < ContactRadius + 3.0f)
                return false;
            for (ObjectGuid guid : _hazards)
                if (Creature* hazard = ObjectAccessor::GetCreature(*me, guid))
                    if (hazard->GetEntry() == GuardianEntry && hazard->IsInWorld() &&
                        std::abs(position.GetPositionZ() - hazard->GetPositionZ()) <= GuardianHeight &&
                        hazard->GetExactDist2d(&position) < GuardianRadius + 2.0f)
                        return false;
            return true;
        }

        void MoveToIntercept(Player const& player, Position const& lane, float direction)
        {
            StopFollowing();
            float side = lane.GetAbsoluteAngle(player);
            if (lane.GetExactDist2d(&player) < 0.1f)
                side = direction + Pi / 2.0f;
            uint32 branches = ActiveBranches();
            for (float offset : {10.0f, 14.0f, 18.0f})
            {
                Position destination(lane.GetPositionX() + std::cos(side) * offset,
                    lane.GetPositionY() + std::sin(side) * offset, lane.GetPositionZ());
                me->UpdateAllowedPositionZ(destination.m_positionX, destination.m_positionY,
                    destination.m_positionZ);
                if (!IsSafeIntercept(destination, branches) ||
                    std::abs(destination.GetPositionZ() - player.GetPositionZ()) > GuardianHeight)
                    continue;
                // Illidan visibly runs ahead onto the participant's side, never onto the hazard.
                // His point motion remains intact when the two-second spoken windup finishes.
                me->SetWalk(false);
                me->GetMotionMaster()->MovePoint(POINT_ILLIDAN_INTERCEPT, destination);
                return;
            }
            // At tightly packed junctions retain his current safe location instead of choosing a
            // point across another live lane or guardian. The hold still protects the crossing.
        }

        void FollowOrObserve(Player& leader)
        {
            // Illidan provides the cloak and crossing windows, then observes combat from his stop.
            // Leave the Peroth'arn script's jump/interrupt movement intact while its encounter runs.
            if (leader.IsInCombat() || me->GetInstanceScript()->GetBossState(BOSS_PEROTHARN) == IN_PROGRESS)
            {
                if (!_followingLeader.IsEmpty())
                    StopFollowing();
                return;
            }
            if (_followingLeader != leader.GetGUID() ||
                me->GetMotionMaster()->GetCurrentMovementGeneratorType() != FOLLOW_MOTION_TYPE)
            {
                _followingLeader = leader.GetGUID();
                me->GetMotionMaster()->MoveFollow(&leader, 3.0f, Pi, MOTION_SLOT_ACTIVE, false, true);
            }
        }

        void SpawnGuardians()
        {
            if (me->GetInstanceScript()->GetData(DATA_PORTALS_CLOSED) == 7)
                return;
            for (Position const& position : GuardianPositions)
                if (Creature* guardian = me->SummonCreature(GuardianEntry, position,
                    TEMPSUMMON_MANUAL_DESPAWN))
                    _hazards.push_back(guardian->GetGUID());
        }

        void SpawnMarcher(uint32 branch, uint32 track, uint32 startNode, float along = 0.0f)
        {
            Position position = MarchNode(branch, track, startNode);
            Position end = MarchNode(branch, track, startNode + 1);
            position.SetOrientation(position.GetAbsoluteAngle(end));
            position.Relocate(position.GetPositionX() + (end.GetPositionX() - position.GetPositionX()) * along,
                position.GetPositionY() + (end.GetPositionY() - position.GetPositionY()) * along,
                position.GetPositionZ() + (end.GetPositionZ() - position.GetPositionZ()) * along);
            if (Creature* demon = me->SummonCreature(MarchingDemonEntry, position,
                TEMPSUMMON_TIMED_DESPAWN, 90000))
            {
                _hazards.push_back(demon->GetGUID());
                demon->AI()->SetData(CourtyardPortalData, branch * 2 + track);
                if (startNode)
                {
                    // Fill the visible lanes immediately after entry/reload rather than waiting
                    // for the first palace pair to travel down the entire staircase.
                    demon->AI()->SetData(CourtyardNodeData, startNode);
                }
            }
        }

        void PrewarmTraffic()
        {
            uint32 closed = me->GetInstanceScript()->GetData(DATA_PORTALS_CLOSED);
            std::vector<uint32> branches;
            for (uint32 branch = 0; branch < MarchRoutes.size(); ++branch)
                if (!(closed & (1u << branch)))
                    branches.push_back(branch);
            if (branches.empty())
                return;
            float spacing = MarchSpeed * float(TrafficSlotMs) / 1000.0f;
            // Fill complete routes at the same density as the arriving formations, including the stairs.
            // There is only one shared procession; outgoing streams split its rows between destinations.
            SeedRoute(branches, 0, TrunkNodeCount - 1, spacing);
            for (uint32 branch : branches)
                SeedRoute({branch}, TrunkNodeCount - 1, MarchNodeCount - 1,
                    spacing * float(branches.size()));
        }

        void SeedRoute(std::vector<uint32> const& branches, uint32 first, uint32 last, float spacing)
        {
            float remaining = spacing;
            uint32 row = 0;
            for (uint32 node = first; node < last; ++node)
            {
                Position const& start = MarchCenter(branches.front(), node);
                Position const& end = MarchCenter(branches.front(), node + 1);
                float length = start.GetExactDist2d(&end);
                while (remaining < length)
                {
                    uint32 branch = branches[row++ % branches.size()];
                    for (uint32 track = 0; track < 2; ++track)
                        SpawnMarcher(branch, track, node, remaining / length);
                    remaining += spacing;
                }
                remaining -= length;
            }
        }

        void SpawnPair()
        {
            uint32 closed = me->GetInstanceScript()->GetData(DATA_PORTALS_CLOSED);
            for (uint32 offset = 0; offset < MarchRoutes.size(); ++offset)
            {
                uint32 branch = _nextBranch++ % MarchRoutes.size();
                if (closed & (1u << branch))
                    continue;
                SpawnMarcher(branch, 0, 0);
                SpawnMarcher(branch, 1, 0);
                return;
            }
        }

        void RemoveClosedBranches()
        {
            uint32 closed = me->GetInstanceScript()->GetData(DATA_PORTALS_CLOSED);
            if ((closed == 7 || (closed & (1u << _holdBranch))) && (_held || _intercepting))
            {
                _events.CancelEvent(EVENT_WALL_BEGIN);
                _events.CancelEvent(EVENT_WALL_END);
                _events.CancelEvent(EVENT_WALL_READY);
                _held = false;
                _intercepting = false;
                _wallReady = true;
                me->RemoveDynObject(SPELL_WHITE_SMOKE_FLARE);
            }
            std::erase_if(_hazards, [&](ObjectGuid guid)
            {
                Creature* hazard = ObjectAccessor::GetCreature(*me, guid);
                if (!hazard || !hazard->IsInWorld())
                    return true;
                bool remove = closed == 7 || (hazard->GetEntry() == MarchingDemonEntry &&
                    (closed & (1u << hazard->AI()->GetData(CourtyardPortalData))));
                if (remove)
                    hazard->DespawnOrUnsummon();
                return remove;
            });
        }

        void ClearEscort(bool returnHome)
        {
            _events.CancelEvent(EVENT_APPROACH_CHECK);
            _events.CancelEvent(EVENT_ESCORT_CHECK);
            _events.CancelEvent(EVENT_WALL_BEGIN);
            _events.CancelEvent(EVENT_WALL_END);
            _events.CancelEvent(EVENT_WALL_READY);
            _events.CancelEvent(EVENT_ESCORT_ABANDON);
            _active = false;
            _held = false;
            _wallReady = true;
            _intercepting = false;
            _leader.Clear();
            _followingLeader.Clear();
            me->RemoveAurasDueToSpell(SPELL_ILLIDAN_SHADOWCLOAK);
            me->RemoveDynObject(SPELL_WHITE_SMOKE_FLARE);
            if (me->IsInWorld() && me->FindMap())
            {
                for (ObjectGuid guid : _cloaked)
                    if (Unit* target = ObjectAccessor::GetUnit(*me, guid))
                        if (target->IsInWorld() && target->FindMap() == me->FindMap())
                            target->RemoveAurasDueToSpell(SPELL_ILLIDAN_SHADOWCLOAK);
                StopFollowing();
                if (returnHome)
                {
                    Position const& home = me->GetHomePosition();
                    me->NearTeleportTo(home.GetPositionX(), home.GetPositionY(), home.GetPositionZ(),
                        home.GetOrientation());
                    me->SetNpcFlag(UNIT_NPC_FLAG_GOSSIP);
                }
            }
            _cloaked.clear();
        }

        void ClearCourtyard()
        {
            ClearEscort(false);
            _events.CancelEvent(EVENT_TRAFFIC_PAIR);
            _trafficActive = false;
            _nextBranch = 0;
            if (me->IsInWorld() && me->FindMap())
                for (ObjectGuid guid : _hazards)
                    if (Creature* hazard = ObjectAccessor::GetCreature(*me, guid))
                        hazard->DespawnOrUnsummon();
            _hazards.clear();
        }

        EventMap _events;
        ObjectGuid _leader;
        ObjectGuid _followingLeader;
        std::vector<ObjectGuid> _hazards;
        std::unordered_set<ObjectGuid> _cloaked;
        Position _holdPosition;
        uint32 _holdBranch = 0;
        uint32 _holdNode = 0;
        float _holdAlong = 0.0f;
        uint32 _nextBranch = 0;
        bool _trafficActive = false;
        bool _active = false;
        bool _held = false;
        bool _wallReady = true;
        bool _intercepting = false;
    };
}

CreatureAI* CreateFTAWellCourtyardIllidanAI(Creature* creature)
{
    return new npc_fta_courtyard_illidanAI(creature);
}

void AddSC_fta_well_of_eternity_courtyard()
{
    RegisterCreatureAI(npc_fta_courtyard_demon);
    RegisterCreatureAI(npc_fta_courtyard_guardian);
}
