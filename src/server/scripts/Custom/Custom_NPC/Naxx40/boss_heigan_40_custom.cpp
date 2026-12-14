/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * AGPLv3+ – see LICENSE
 *
 * Custom Heigan 40 with NPCBot dance director and boss-local GO-driven eruptions.
 *
 * Key behavior:
 *  - Does NOT call instance->SetData(DATA_HEIGAN_ERUPTION, ...)
 *  - Scans nearby Heigan eruption trigger gameobjects locally in the boss script
 *  - Groups them into the same 4 sections as stock
 *  - On each eruption tick, sends the stock GO animation and has the GOs cast SPELL_ERUPTION
 *
 * This preserves the stock visual + damage path while removing the broken instance dependency.
 */

#include "Player.h"
#include "ScriptMgr.h"
#include "ScriptedCreature.h"
#include "SpellAuraEffects.h"
#include "SpellInfo.h"
#include "SpellScript.h"
#include "SpellScriptLoader.h"
#include "Config.h"
#include "Map.h"
#include "Unit.h"
#include "ObjectGuid.h"
#include "CellImpl.h"
#include "GridNotifiersImpl.h"
#include "Log.h"

 // NPCBots
#include "bot_ai.h"
#include "botmgr.h"
#include "bot_GridNotifiers.h"

#include "../../modules/mod-individual-progression/src/naxx40Scripts/naxxramas.h"

#include <array>
#include <list>
#include <set>
#include <vector>
#include <algorithm>

using namespace std::chrono_literals;

enum Says
{
    SAY_AGGRO = 0,
    SAY_SLAY = 1,
    SAY_TAUNT = 2,
    EMOTE_DEATH = 3,
    EMOTE_DANCE = 4,
    EMOTE_DANCE_END = 5,
    SAY_DANCE = 6
};

enum Spells
{
    // SPELL_DISRUPTION = 29310,
    SPELL_DECREPIT_FEVER_10 = 29998,
    SPELL_DECREPIT_FEVER_25 = 55011,
    SPELL_PLAGUE_CLOUD = 29350,
    SPELL_TELEPORT_SELF = 30211,
    SPELL_TELEPORT_PLAYERS = 29273,
    SPELL_SUMMON_PLAYER = 25104,

    // Stock Heigan eruption spell used by eruption trigger GOs
    SPELL_ERUPTION_LOCAL = 29371
};

enum Events
{
    EVENT_DISRUPTION = 1,
    EVENT_DECEPIT_FEVER = 2,
    EVENT_ERUPT_SECTION = 3,
    EVENT_SWITCH_PHASE = 4,
    EVENT_SAFETY_DANCE = 5,
    EVENT_PLAGUE_CLOUD = 6,
    EVENT_TELEPORT_PLAYER = 7,

    // Director-only (internal)
    EVENT_DIR_FAST_STEP = 1001,
    EVENT_DIR_PLATFORM_NUDGE = 1002
};

enum Misc
{
    PHASE_SLOW_DANCE = 0,
    PHASE_FAST_DANCE = 1
};

// -------------------------- Dance geometry --------------------------
static Position const kPlatformSafe = { 2789.22f, -3702.82f, 276.47f, 0.0f };
static Position const kQuadrant[4] =
{
    { 2802.16f, -3672.01f, 273.67f, 0.0f }, // Q1
    { 2774.36f, -3671.39f, 273.67f, 0.0f }, // Q2
    { 2761.89f, -3683.06f, 273.67f, 0.0f }, // Q3
    { 2753.92f, -3708.70f, 273.67f, 0.0f }  // Q4
};

// -------------------------- Stock Heigan section classifier --------------------------
// This mirrors the logic from instance_naxxramas.cpp so the same GOs end up in the same section.
namespace HeiganLocalEruption
{
    static constexpr uint8 SectionCount = 4;

    static constexpr float HeiganPosX = 2796.0f;
    static constexpr float HeiganPosY = -3707.0f;

    static constexpr float HeiganEruptionSlope[3] =
    {
        (-3685.0f - HeiganPosY) / (2724.0f - HeiganPosX),
        (-3647.0f - HeiganPosY) / (2749.0f - HeiganPosX),
        (-3637.0f - HeiganPosY) / (2771.0f - HeiganPosX)
    };

    static constexpr float ScanRange = 200.0f;

    static inline uint8 GetEruptionSection(float x, float y)
    {
        y -= HeiganPosY;
        if (y < 1.0f)
            return 0;

        x -= HeiganPosX;
        if (x > -1.0f)
            return 3;

        float slope = y / x;
        for (uint32 i = 0; i < 3; ++i)
            if (slope > HeiganEruptionSlope[i])
                return i;

        return 3;
    }

    static inline bool IsHeiganEruptionDisplayId(uint32 displayId)
    {
        return displayId == GO_DISPLAY_ID_HEIGAN_ERUPTION1 || displayId == GO_DISPLAY_ID_HEIGAN_ERUPTION2;
    }
}

// Utility: safe MoveTo for bots (ground snap + distance sanity)
static inline void BotSafeMoveTo(Creature* bot, Position const& dest, float maxDist = 120.0f)
{
    if (!bot || !bot->IsAlive())
        return;

    float x = dest.GetPositionX();
    float y = dest.GetPositionY();
    float z = dest.GetPositionZ();
    if (!bot->CanFly())
        bot->UpdateAllowedPositionZ(x, y, z);

    Position finalPos;
    finalPos.Relocate(x, y, z, dest.GetOrientation());

    if (finalPos.GetExactDist(*bot) > maxDist)
        return;

    if (bot_ai* ai = bot->GetBotAI())
        ai->MoveToSendPosition(finalPos);
}

// Fetch all NPCBots in radius that satisfy `want()` predicate
template <class WantFunc>
static void ForEachBotAround(Creature* center, float radius, WantFunc&& want, std::vector<Creature*>& out)
{
    out.clear();

    auto wantCreature = [&](Creature const* c) -> bool
        {
            if (!c || !c->IsAlive() || !c->IsNPCBot())
                return false;

            return want(const_cast<Creature*>(c));
        };

    std::list<Creature*> found;
    Bcore::CreatureListSearcher<decltype(wantCreature)> searcher(center, found, wantCreature);
    Cell::VisitObjects(center, searcher, radius);

    for (Creature* c : found)
        out.push_back(c);
}

class boss_heigan_40 : public CreatureScript
{
public:
    boss_heigan_40() : CreatureScript("boss_heigan_40") {}

    CreatureAI* GetAI(Creature* creature) const override
    {
        return GetNaxxramasAI<boss_heigan_40AI>(creature);
    }

    struct boss_heigan_40AI : public BossAI
    {
        explicit boss_heigan_40AI(Creature* c) : BossAI(c, BOSS_HEIGAN) {}

        using EruptionSectionSets = std::array<std::set<GameObject*>, HeiganLocalEruption::SectionCount>;

        EventMap events;
        uint8 currentPhase{};
        uint8 currentSection{};
        bool moveRight{};

        GuidList portedPlayersThisPhase;

        // Nudge settings
        uint8  platformNudges = 4;
        uint32 platformNudgeGapMs = 2000;
        float  platformNearDist = 3.0f;
        uint8  platformNudgesLeft = 0;

        uint32 mtInitThreat = 1500;
        float  mtInitThreatRadius = 120.0f;

        // Config cache
        bool teleportEnabled = true;
        bool directorEnabled = true;
        uint32 fastStepMs = 1500;

        // Director state
        int8 slowQ = 0;
        int8 slowDir = +1;
        int8 fastQ = 0;
        int8 fastDir = +1;

        // Local GO eruption cache
        EruptionSectionSets eruptionGOs{};

        void ClearLocalEruptionCache()
        {
            for (auto& section : eruptionGOs)
                section.clear();
        }

        uint32 GetTotalCachedEruptionGOs() const
        {
            uint32 total = 0;
            for (auto const& section : eruptionGOs)
                total += uint32(section.size());
            return total;
        }

        void BuildLocalEruptionCache()
        {
            ClearLocalEruptionCache();

            auto goCheck = [](GameObject const* go) -> bool
                {
                    if (!go || !go->GetGOInfo())
                        return false;

                    return HeiganLocalEruption::IsHeiganEruptionDisplayId(go->GetGOInfo()->displayId);
                };

            std::list<GameObject*> found;
            Bcore::GameObjectListSearcher<decltype(goCheck)> searcher(me, found, goCheck);
            Cell::VisitObjects(me, searcher, HeiganLocalEruption::ScanRange);

            for (GameObject* go : found)
            {
                if (!go || !go->GetGOInfo())
                    continue;

                uint8 section = HeiganLocalEruption::GetEruptionSection(go->GetPositionX(), go->GetPositionY());
                eruptionGOs[section].insert(go);
            }

            LOG_INFO("scripts.ai",
                "Heigan40 local eruption GO cache built: total={}, S0={}, S1={}, S2={}, S3={}",
                GetTotalCachedEruptionGOs(),
                uint32(eruptionGOs[0].size()),
                uint32(eruptionGOs[1].size()),
                uint32(eruptionGOs[2].size()),
                uint32(eruptionGOs[3].size()));
        }

        void EnsureLocalEruptionCache()
        {
            if (GetTotalCachedEruptionGOs() == 0)
                BuildLocalEruptionCache();
        }

        void TriggerLocalEruptions(uint8 safeSection)
        {
            EnsureLocalEruptionCache();

            if (GetTotalCachedEruptionGOs() == 0)
            {
                LOG_ERROR("scripts.ai",
                    "Heigan40: no local eruption GOs found in range. Check room spawn data / display IDs.");
                return;
            }

            for (uint8 i = 0; i < HeiganLocalEruption::SectionCount; ++i)
            {
                if (i == safeSection)
                    continue;

                for (GameObject* go : eruptionGOs[i])
                {
                    if (!go)
                        continue;

                    go->SendCustomAnim(go->GetGoAnimProgress());
                    go->CastSpell(nullptr, SPELL_ERUPTION_LOCAL);
                }
            }

            LOG_DEBUG("scripts.ai",
                "Heigan40 local eruption tick: safe section {}, GO counts [S0={}, S1={}, S2={}, S3={}]",
                uint32(safeSection),
                uint32(eruptionGOs[0].size()),
                uint32(eruptionGOs[1].size()),
                uint32(eruptionGOs[2].size()),
                uint32(eruptionGOs[3].size()));
        }

        Creature* FindPrimaryTankBot(float radius)
        {
            Creature* best = nullptr;
            float bestDist = radius;

            std::vector<Creature*> bots;
            ForEachBotAround(me, radius,
                [](Creature* c)
                {
                    if (bot_ai* ai = c->GetBotAI())
                        return ai->HasRole(BOT_ROLE_TANK) && !ai->IsOffTank();
                    return false;
                }, bots);

            for (Creature* c : bots)
            {
                float d = me->GetDistance(c);
                if (d < bestDist)
                {
                    bestDist = d;
                    best = c;
                }
            }

            return best;
        }

        void NudgeRangedAndHealersToPlatform_OnlyIfFar()
        {
            if (!directorEnabled)
                return;

            std::vector<Creature*> bots;
            ForEachBotAround(me, 120.0f,
                [this](Creature* c)
                {
                    if (bot_ai* ai = c->GetBotAI())
                        return ai->HasRole(BOT_ROLE_HEAL) || ai->HasRole(BOT_ROLE_RANGED);
                    return false;
                }, bots);

            for (Creature* b : bots)
            {
                if (b->GetExactDist2d(kPlatformSafe.GetPositionX(), kPlatformSafe.GetPositionY()) > platformNearDist)
                    BotSafeMoveTo(b, kPlatformSafe);
            }
        }

        void Reset() override
        {
            BossAI::Reset();
            events.Reset();
            currentPhase = 0;
            currentSection = 3;
            portedPlayersThisPhase.clear();
            moveRight = true;
            ClearLocalEruptionCache();

            teleportEnabled = sConfigMgr->GetOption<bool>("Heigan.TeleportPlayers.Enabled", true);
            directorEnabled = sConfigMgr->GetOption<bool>("Heigan.Director.Enabled", true);
            if (fastStepMs < 600u)
                fastStepMs = 600u;
            if (fastStepMs > 4000u)
                fastStepMs = 4000u;

            slowQ = 0;
            slowDir = +1;
            fastQ = 0;
            fastDir = +1;

            BuildLocalEruptionCache();
        }

        void KilledUnit(Unit* who) override
        {
            if (who && who->IsPlayer())
            {
                Talk(SAY_SLAY);
                instance->StorePersistentData(PERSISTENT_DATA_IMMORTAL_FAIL, 1);
            }
        }

        void JustDied(Unit* killer) override
        {
            BossAI::JustDied(killer);
            Talk(EMOTE_DEATH);
            CommandBotsToFollow();
        }

        void JustEngagedWith(Unit* who) override
        {
            BossAI::JustEngagedWith(who);
            me->SetInCombatWithZone();
            BuildLocalEruptionCache();

            if (Creature* mt = FindPrimaryTankBot(mtInitThreatRadius))
            {
                me->AddThreat(mt, static_cast<float>(mtInitThreat));
                if (!me->GetVictim())
                    me->AI()->AttackStart(mt);
            }

            Talk(SAY_AGGRO);
            StartFightPhase(PHASE_SLOW_DANCE);
        }

        // ---------- Director helpers ----------
        void MoveRangedAndHealersToPlatform()
        {
            if (!directorEnabled)
                return;

            std::vector<Creature*> bots;
            ForEachBotAround(me, 120.0f,
                [](Creature* c)
                {
                    if (bot_ai* ai = c->GetBotAI())
                        return ai->HasRole(BOT_ROLE_HEAL) || ai->HasRole(BOT_ROLE_RANGED);
                    return false;
                }, bots);

            for (Creature* b : bots)
                BotSafeMoveTo(b, kPlatformSafe);
        }

        void MoveMeleeAndTanksToQuadrant(uint8 qIndex)
        {
            if (!directorEnabled)
                return;

            if (qIndex > 3)
                qIndex = 3;

            std::vector<Creature*> bots;
            ForEachBotAround(me, 120.0f,
                [](Creature* c)
                {
                    if (bot_ai* ai = c->GetBotAI())
                    {
                        bool isRanged = ai->HasRole(BOT_ROLE_RANGED);
                        bool isHealer = ai->HasRole(BOT_ROLE_HEAL);
                        return !isRanged && !isHealer;
                    }
                    return false;
                }, bots);

            for (Creature* b : bots)
                BotSafeMoveTo(b, kQuadrant[qIndex]);
        }

        void MoveMainTankVictimToQuadrant(uint8 qIndex)
        {
            if (!directorEnabled)
                return;

            if (qIndex > 3)
                qIndex = 3;

            Unit* vic = me->GetVictim();
            if (!vic || vic->GetTypeId() != TYPEID_UNIT)
                return;

            Creature* c = vic->ToCreature();
            if (!c || !c->IsNPCBot())
                return;

            if (bot_ai* ai = c->GetBotAI())
            {
                if (ai->HasRole(BOT_ROLE_TANK) && !ai->IsOffTank())
                    BotSafeMoveTo(c, kQuadrant[qIndex]);
            }
        }

        void Director_BeginSlowPhase()
        {
            slowQ = 0;
            slowDir = +1;

            MoveRangedAndHealersToPlatform();
            MoveMeleeAndTanksToQuadrant(slowQ);
            MoveMainTankVictimToQuadrant(slowQ);

            platformNudgesLeft = platformNudges;
            if (platformNudgesLeft > 0)
                events.ScheduleEvent(EVENT_DIR_PLATFORM_NUDGE, 700ms);
        }

        void Director_AdvanceSlowPhase()
        {
            slowQ += slowDir;
            if (slowQ >= 3)
            {
                slowQ = 3;
                slowDir = -1;
            }
            else if (slowQ <= 0)
            {
                slowQ = 0;
                slowDir = +1;
            }

            MoveMeleeAndTanksToQuadrant(slowQ);
            MoveMainTankVictimToQuadrant(slowQ);
        }

        void Director_BeginFastPhase()
        {
            fastQ = 0;
            fastDir = +1;

            std::vector<Creature*> bots;
            ForEachBotAround(me, 120.0f,
                [](Creature* c) { return c && c->IsAlive() && c->IsNPCBot(); }, bots);

            for (Creature* b : bots)
                BotSafeMoveTo(b, kQuadrant[0]);

            events.ScheduleEvent(EVENT_DIR_FAST_STEP, 3800ms);
        }

        void Director_AdvanceFastStep()
        {
            if (!directorEnabled)
                return;

            constexpr float kArrived2D = 1.6f;

            std::vector<Creature*> bots;
            ForEachBotAround(me, 120.0f,
                [](Creature* c) { return c && c->IsAlive() && c->IsNPCBot(); }, bots);

            for (Creature* b : bots)
            {
                if (b->HasUnitState(UNIT_STATE_CASTING))
                    b->InterruptNonMeleeSpells(false);

                Position const& dst = kQuadrant[fastQ];
                if (b->GetExactDist2d(dst.GetPositionX(), dst.GetPositionY()) > kArrived2D)
                    BotSafeMoveTo(b, dst);
            }

            fastQ += fastDir;
            if (fastQ >= 3)
            {
                fastQ = 3;
                fastDir = -1;
            }
            else if (fastQ <= 0)
            {
                fastQ = 0;
                fastDir = +1;
            }
        }

        void CommandBotsToFollow()
        {
            std::vector<Creature*> bots;
            ForEachBotAround(me, 120.0f,
                [](Creature* c)
                {
                    return c && c->IsAlive() && c->IsNPCBot();
                }, bots);

            for (Creature* b : bots)
            {
                if (bot_ai* ai = b->GetBotAI())
                    ai->SetBotCommandState(BOT_COMMAND_FOLLOW);
            }

            LOG_DEBUG("scripts.ai", "Heigan40: all nearby bots set to follow after boss death.");
        }

        // ---------- Boss phase logic ----------
        void StartFightPhase(uint8 phase)
        {
            currentSection = 3;
            currentPhase = phase;
            events.Reset();

            teleportEnabled = sConfigMgr->GetOption<bool>("Heigan.TeleportPlayers.Enabled", true);
            directorEnabled = sConfigMgr->GetOption<bool>("Heigan.Director.Enabled", true);
            if (fastStepMs < 600u)
                fastStepMs = 600u;
            if (fastStepMs > 4000u)
                fastStepMs = 4000u;

            if (phase == PHASE_SLOW_DANCE)
            {
                me->RemoveFlag(UNIT_FIELD_FLAGS, UNIT_FLAG_NON_ATTACKABLE | UNIT_FLAG_NOT_SELECTABLE);

                me->CastStop();
                me->SetReactState(REACT_AGGRESSIVE);
                DoZoneInCombat();

                events.ScheduleEvent(EVENT_DISRUPTION, 12s, 15s);
                events.ScheduleEvent(EVENT_DECEPIT_FEVER, 17s);
                events.ScheduleEvent(EVENT_ERUPT_SECTION, 15s);
                events.ScheduleEvent(EVENT_SWITCH_PHASE, 90s);
                if (teleportEnabled)
                    events.ScheduleEvent(EVENT_TELEPORT_PLAYER, 40s);

                portedPlayersThisPhase.clear();
                Director_BeginSlowPhase();
            }
            else // PHASE_FAST_DANCE
            {
                Talk(EMOTE_DANCE);
                Talk(SAY_DANCE);
                me->AttackStop();
                me->StopMoving();
                me->SetReactState(REACT_PASSIVE);
                me->CastSpell(me, SPELL_TELEPORT_SELF, false);
                me->SetFacingTo(2.40f);
                me->SetFlag(UNIT_FIELD_FLAGS, UNIT_FLAG_NON_ATTACKABLE | UNIT_FLAG_NOT_SELECTABLE);

                events.ScheduleEvent(EVENT_PLAGUE_CLOUD, 1s);
                events.ScheduleEvent(EVENT_ERUPT_SECTION, 7s);
                events.ScheduleEvent(EVENT_SWITCH_PHASE, 45s);

                Director_BeginFastPhase();
            }

            events.ScheduleEvent(EVENT_SAFETY_DANCE, 5s);
        }

        bool IsInRoom(Unit* who)
        {
            if (who->GetPositionX() > 2826.0f || who->GetPositionX() < 2723.0f ||
                who->GetPositionY() > -3641.0f || who->GetPositionY() < -3736.0f)
            {
                if (who->GetGUID() == me->GetGUID())
                    EnterEvadeMode();
                return false;
            }

            return true;
        }

        void KillPlayersInTheTunnel()
        {
            Map::PlayerList const& playerList = me->GetMap()->GetPlayers();
            for (auto const& itr : playerList)
            {
                if (Player* player = itr.GetSource())
                {
                    if (player->IsAlive() && !player->IsGameMaster() && player->GetPositionY() <= -3735.0f)
                        player->KillSelf();
                }
            }
        }

        void DoEventTeleportPlayer()
        {
            std::list<Unit*> candidates;
            SelectTargetList(candidates, 3, SelectTargetMethod::Random, 0, [&](Unit* target)
                {
                    if (!target->IsPlayer())
                        return false;
                    if (!target->IsAlive())
                        return false;
                    if (me->GetVictim() == target)
                        return false;
                    if (std::find(portedPlayersThisPhase.begin(), portedPlayersThisPhase.end(), target->GetGUID()) != portedPlayersThisPhase.end())
                        return false;
                    return true;
                });

            if (candidates.empty())
                return;

            for (int i = 0; i < 3; ++i)
            {
                if (candidates.empty())
                    break;

                auto itr = candidates.begin();
                if (candidates.size() > 1)
                    std::advance(itr, urand(0, candidates.size() - 1));

                Unit* target = *itr;
                candidates.erase(itr);

                portedPlayersThisPhase.push_back(target->GetGUID());
                DoModifyThreatByPercent(target, -99);
                target->CastSpell(target, SPELL_TELEPORT_PLAYERS, true);
            }
        }

        void UpdateAI(uint32 diff) override
        {
            if (!IsInRoom(me))
                return;

            bool hasVictim = UpdateVictim();

            // Keep the phase/event machine running during fast dance even if AttackStop()
            // or passive state temporarily clears the victim.
            if (!hasVictim && currentPhase != PHASE_FAST_DANCE)
                return;

            if (hasVictim)
            {
                if (Unit* victim = me->GetVictim())
                {
                    if (!me->IsWithinDistInMap(victim, VISIBILITY_DISTANCE_NORMAL))
                        me->CastSpell(victim, SPELL_SUMMON_PLAYER, true);
                }
            }

            events.Update(diff);

            for (uint32 eventId = events.ExecuteEvent(); eventId != 0; eventId = events.ExecuteEvent())
            {
                switch (eventId)
                {
                case EVENT_DIR_PLATFORM_NUDGE:
                {
                    NudgeRangedAndHealersToPlatform_OnlyIfFar();

                    if (platformNudgesLeft > 1)
                    {
                        --platformNudgesLeft;
                        events.ScheduleEvent(EVENT_DIR_PLATFORM_NUDGE, std::chrono::milliseconds(platformNudgeGapMs));
                    }
                    else
                    {
                        platformNudgesLeft = 0;
                    }
                    break;
                }

                case EVENT_DISRUPTION:
                    me->CastCustomSpell(/*SPELL_DISRUPTION*/ 29310, SPELLVALUE_RADIUS_MOD, 2500, me, false);
                    events.Repeat(10s);
                    break;

                case EVENT_DECEPIT_FEVER:
                {
                    int32 bp1 = 499;
                    me->CastCustomSpell(me, SPELL_DECREPIT_FEVER_10, 0, &bp1, 0, false, nullptr, nullptr, ObjectGuid::Empty);
                    events.Repeat(22s, 25s);
                    break;
                }

                case EVENT_PLAGUE_CLOUD:
                    me->CastSpell(me, SPELL_PLAGUE_CLOUD, false);
                    break;

                case EVENT_SWITCH_PHASE:
                    if (currentPhase == PHASE_SLOW_DANCE)
                        StartFightPhase(PHASE_FAST_DANCE);
                    else
                    {
                        StartFightPhase(PHASE_SLOW_DANCE);
                        Talk(EMOTE_DANCE_END);
                    }
                    break;

                case EVENT_ERUPT_SECTION:
                {
                    // Boss-local stock-style GO eruption handling.
                    TriggerLocalEruptions(currentSection);

                    if (currentSection == 3)
                        moveRight = false;
                    else if (currentSection == 0)
                        moveRight = true;

                    moveRight ? currentSection++ : currentSection--;

                    if (currentPhase == PHASE_SLOW_DANCE)
                    {
                        Talk(SAY_TAUNT);
                        Director_AdvanceSlowPhase();
                    }
                    else
                    {
                        Director_AdvanceFastStep();
                    }

                    events.Repeat(currentPhase == PHASE_SLOW_DANCE ? 10s : 4s);
                    break;
                }

                case EVENT_SAFETY_DANCE:
                {
                    Map::PlayerList const& pList = me->GetMap()->GetPlayers();
                    for (auto const& itr : pList)
                    {
                        Player* player = itr.GetSource();
                        if (!player)
                            continue;

                        if (IsInRoom(player) && !player->IsAlive())
                        {
                            instance->SetData(DATA_DANCE_FAIL, 0);
                            instance->StorePersistentData(PERSISTENT_DATA_IMMORTAL_FAIL, 1);
                            return;
                        }
                    }

                    events.Repeat(5s);
                    break;
                }

                case EVENT_TELEPORT_PLAYER:
                    if (teleportEnabled)
                        DoEventTeleportPlayer();
                    break;

                case EVENT_DIR_FAST_STEP:
                    Director_AdvanceFastStep();
                    break;

                default:
                    break;
                }
            }

            if (hasVictim && currentPhase == PHASE_SLOW_DANCE)
                DoMeleeAttackIfReady();
        }
    };
};

void AddSC_boss_custom_heigan_40()
{
    new boss_heigan_40();
}
