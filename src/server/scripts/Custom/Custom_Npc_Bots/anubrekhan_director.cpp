// SPDX-License-Identifier: AGPL-3.0-or-later
// Anub'Rekhan Director: NPCBot tank kiting during Locust Swarm, plus non-tank safe-point handling.
//
// Behavior:
//  - BEFORE CAST of Locust Swarm (10/25), detect current victim.
//  - If the victim is an NPCBot tank, cast Swiftness Potion (2379) on the bot if missing.
//  - Add bonus threat to the rotating victim tank so it holds aggro during the kite.
//  - Move all nearby NON-TANK NPCBots to the safe point during Locust.
//  - Find the nearest of 12 “clock” points for the victim tank.
//  - Move CLOCKWISE through exactly 6 segments (half-circle), using linear interpolation per segment.
//  - When Locust Swarm ends on Anub, release all nearby NON-TANK NPCBots back to FOLLOW.
//
// Build:
//  - Place in: src/server/scripts/Custom/
//  - Ensure your custom loader calls: AddSC_custom_anubrekhan_director()
//  - Rebuild worldserver.

#include "ScriptMgr.h"
#include "SpellScript.h"
#include "SpellAuraEffects.h"
#include "Creature.h"
#include "CreatureAI.h"
#include "Player.h"
#include "Map.h"
#include "Log.h"
#include "Position.h"
#include "ObjectGuid.h"
#include "Object.h"
#include "Config.h"
#include "CellImpl.h"
#include "GridNotifiers.h"
#include "../../Northrend/Naxxramas/naxxramas.h"

#include <cmath>
#include <chrono>
#include <array>
#include <limits>
#include <list>

// NPCBots
#include "botmgr.h"
#include "bot_ai.h"

using namespace std::chrono_literals;

namespace AnubDirector
{
    // -----------------------
    // Map / Entries / Spells
    // -----------------------
    constexpr uint32 MAP_NAXX = 533;

    // NOTE: Keeping user's current IDs unchanged
    constexpr uint32 NPC_ANUB_10N = 15956;
    constexpr uint32 NPC_ANUB_25N = 29249;
    constexpr uint32 NPC_ANUB_OTHER = 351009;

    constexpr uint32 SPELL_LOCUST_10 = 28785;
    constexpr uint32 SPELL_LOCUST_25 = 54021;

    constexpr uint32 SPELL_SWIFTNESS_POTION = 2379;

    inline bool IsAnubEntry(uint32 entry)
    {
        switch (entry)
        {
        case NPC_ANUB_10N:
        case NPC_ANUB_25N:
        case NPC_ANUB_OTHER:
            return true;
        default:
            return false;
        }
    }

    inline bool IsOurLocust(uint32 id)
    {
        return id == SPELL_LOCUST_10 || id == SPELL_LOCUST_25;
    }

    // -----------------------
    // Positions
    // -----------------------
    static Position const kSafePoint = { 3273.82f, -3476.01f, 287.08f, 0.0f };

    // -----------------------
    // Waypoint "clock" (12 points, CCW order starting at 12 o'clock)
    // We START at the nearest point to the bot, then traverse CLOCKWISE (descending index).
    // -----------------------
    static std::array<Position, 12> const kClockPoints = []()
        {
            std::array<Position, 12> pts{};

            auto set = [&](int i, float x, float y, float z)
                {
                    Position p;
                    p.Relocate(x, y, z, 0.0f);
                    pts[i] = p;
                };

            // 12 -> counter-clockwise -> 1
            set(0, 3316.47f, -3476.23f, 287.077f);   // 12
            set(1, 3303.918f, -3446.2097f, 287.077f);   // 11
            set(2, 3290.30f, -3437.026f, 287.077f);   // 10
            set(3, 3273.811f, -3433.188f, 287.077f);   // 9
            set(4, 3257.7568f, -3436.873f, 287.077f);   // 8
            set(5, 3243.574f, -3445.7f, 287.077f);   // 7
            set(6, 3230.6f, -3476.01f, 287.077f);   // 6
            set(7, 3243.2185f, -3506.47f, 287.077f);   // 5
            set(8, 3256.8901f, -3515.273f, 287.077f);   // 4
            set(9, 3273.1543f, -3519.0732f, 287.077f);   // 3
            set(10, 3289.5596f, -3515.2544f, 287.077f);   // 2
            set(11, 3303.6765f, -3506.2654f, 287.077f);   // 1

            return pts;
        }();

    // -----------------------
    // Movement / scan parameters
    // -----------------------
    constexpr int   kSegmentsToRun = 6;       // half circle
    constexpr int   kSubStepsPerSegment = 3;       // linear interpolation steps per segment
    constexpr auto  kStepPeriod = 600ms;   // 6 * 3 * 0.6s = ~10.8s total
    constexpr float kMaxMoveDistance = 80.0f;   // safety guard
    constexpr float kBotScanRange = 120.0f;  // bots affected by safe-point / follow reset

    inline float GetVictimThreatBonus()
    {
        float value = sConfigMgr->GetOption<float>("Anubrekhan.Locust.VictimThreatBonus", 5000.0f);
        return std::max(0.0f, value);
    }

    // -----------------------
    // Helpers
    // -----------------------
    inline float Dist2D(Position const& a, Position const& b)
    {
        float dx = a.GetPositionX() - b.GetPositionX();
        float dy = a.GetPositionY() - b.GetPositionY();
        return std::sqrt(dx * dx + dy * dy);
    }

    inline int FindNearestClockPoint(Position const& from)
    {
        float best = std::numeric_limits<float>::max();
        int idx = 0;

        for (int i = 0; i < 12; ++i)
        {
            float d = Dist2D(from, kClockPoints[i]);
            if (d < best)
            {
                best = d;
                idx = i;
            }
        }

        return idx;
    }

    inline Position Lerp(Position const& a, Position const& b, float t)
    {
        Position out;
        out.Relocate(
            a.GetPositionX() + (b.GetPositionX() - a.GetPositionX()) * t,
            a.GetPositionY() + (b.GetPositionY() - a.GetPositionY()) * t,
            a.GetPositionZ() + (b.GetPositionZ() - a.GetPositionZ()) * t,
            0.0f
        );
        return out;
    }

    inline void SafeMoveBotTo(Creature* bot, Position const& dest)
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

        if (finalPos.GetExactDist(*bot) > kMaxMoveDistance)
            return;

        if (bot_ai* ai = bot->GetBotAI())
            ai->MoveToSendPosition(finalPos);
    }

    inline bool IsNPCBot(Creature* c)
    {
        return c && c->IsAlive() && c->IsNPCBot();
    }

    inline bool IsNPCTankBot(Creature* c)
    {
        if (!IsNPCBot(c))
            return false;

        if (bot_ai* ai = c->GetBotAI())
            return ai->HasRole(BOT_ROLE_TANK);

        return false;
    }

    inline bool IsNonTankBot(Creature* c)
    {
        if (!IsNPCBot(c))
            return false;

        if (bot_ai* ai = c->GetBotAI())
            return !ai->HasRole(BOT_ROLE_TANK);

        return false;
    }

    inline void CollectNearbyNPCBots(Creature* center, std::list<Creature*>& outBots)
    {
        if (!center || !center->IsInWorld())
            return;

        std::list<Unit*> units;
        Acore::AnyUnitInObjectRangeCheck checker(center, kBotScanRange);
        Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(center, units, checker);
        Cell::VisitObjects(center, searcher, kBotScanRange);

        for (Unit* unit : units)
        {
            Creature* c = unit ? unit->ToCreature() : nullptr;
            if (!IsNPCBot(c))
                continue;

            if (!c->IsInWorld() || c->GetMap() != center->GetMap())
                continue;

            outBots.push_back(c);
        }
    }

    inline void MoveNonTankBotsToSafePoint(Creature* boss)
    {
        std::list<Creature*> bots;
        CollectNearbyNPCBots(boss, bots);

        for (Creature* bot : bots)
        {
            if (!IsNonTankBot(bot))
                continue;

            LOG_DEBUG("npcbots.anub",
                "Anub director: moving non-tank bot [{}] to safe point during Locust.",
                bot->GetGUID().ToString().c_str());

            SafeMoveBotTo(bot, kSafePoint);
        }
    }

    inline void ReleaseNonTankBotsToFollow(Creature* boss)
    {
        std::list<Creature*> bots;
        CollectNearbyNPCBots(boss, bots);

        for (Creature* bot : bots)
        {
            if (!IsNonTankBot(bot))
                continue;

            if (bot_ai* ai = bot->GetBotAI())
            {
                ai->SetBotCommandState(BOT_COMMAND_FOLLOW, true);

                LOG_DEBUG("npcbots.anub",
                    "Anub director: releasing non-tank bot [{}] back to FOLLOW after Locust.",
                    bot->GetGUID().ToString().c_str());
            }
        }
    }

    inline void AddThreatToRotatingTank(Creature* boss, Unit* victim)
    {
        if (!boss || !victim || !victim->IsAlive())
            return;

        float threat = GetVictimThreatBonus();
        if (threat <= 0.0f)
            return;

        boss->AddThreat(victim, threat);

        LOG_DEBUG("npcbots.anub",
            "Anub director: added {:.1f} threat to rotating victim [{}] before Locust.",
            threat, victim->GetGUID().ToString().c_str());
    }

    // Schedule exactly 6 CLOCKWISE segments starting from 'startIdx' (inclusive).
    inline void ScheduleClockwiseHalfLap(Creature* boss, Creature* bot, int startIdx)
    {
        if (!boss || !bot || !bot->IsInWorld() || !bot->GetBotAI())
            return;

        uint64 const sequence = bot->GetBotAI()->BeginMovementSequence();
        for (int seg = 0; seg < kSegmentsToRun; ++seg)
        {
            int fromIdx = (startIdx - seg + 12) % 12;
            int toIdx = (fromIdx - 1 + 12) % 12;

            Position const from = kClockPoints[fromIdx];
            Position const to = kClockPoints[toIdx];

            for (int s = 1; s <= kSubStepsPerSegment; ++s)
            {
                float t = float(s) / float(kSubStepsPerSegment);
                Position stepPos = Lerp(from, to, t);

                auto at = kStepPeriod * (seg * kSubStepsPerSegment + (s - 1) + 1);

                bot->GetBotAI()->QueueMovementStep(stepPos, uint32(at.count()), sequence,
                    boss, BOSS_ANUB, kMaxMoveDistance);
            }
        }
    }
}

// BEFORE CAST hook:
// - move all non-tank bots to safe point
// - add threat to the rotating tank
// - if victim is NPC tank bot, schedule clockwise half-lap
class spell_anub_locust_kite_director : public SpellScript
{
    PrepareSpellScript(spell_anub_locust_kite_director);

    void HandleBeforeCast()
    {
        Unit* caster = GetCaster();
        if (!caster || caster->GetMapId() != AnubDirector::MAP_NAXX)
            return;

        Creature* boss = caster->ToCreature();
        if (!boss || !boss->IsAlive())
            return;

        if (!AnubDirector::IsAnubEntry(boss->GetEntry()))
            return;

        uint32 spellId = GetSpellInfo() ? GetSpellInfo()->Id : 0;
        if (!AnubDirector::IsOurLocust(spellId))
            return;

        Unit* victim = boss->GetVictim();

        // Park non-tanks first so they get out immediately for the swarm.
        AnubDirector::MoveNonTankBotsToSafePoint(boss);

        // Reinforce threat on the tank doing the rotation.
        AnubDirector::AddThreatToRotatingTank(boss, victim);

        Creature* botTank = victim ? victim->ToCreature() : nullptr;
        if (!AnubDirector::IsNPCTankBot(botTank))
        {
            LOG_DEBUG("npcbots.anub",
                "Locust (BeforeCast): victim is not an NPCBot tank; non-tanks parked, no rotation scheduled.");
            return;
        }

        if (!botTank->HasAura(AnubDirector::SPELL_SWIFTNESS_POTION))
        {
            botTank->CastSpell(botTank, AnubDirector::SPELL_SWIFTNESS_POTION, true);
            LOG_INFO("npcbots.anub",
                "Anub director: cast Swiftness Potion (2379) on bot [{}].",
                botTank->GetGUID().ToString().c_str());
        }

        int startIdx = AnubDirector::FindNearestClockPoint(botTank->GetPosition());

        LOG_INFO("npcbots.anub",
            "Anub director: BEFORE CAST Locust -> bot [{}] startIdx={} (clockwise HALF-LAP).",
            botTank->GetGUID().ToString().c_str(), startIdx);

        AnubDirector::ScheduleClockwiseHalfLap(boss, botTank, startIdx);
    }

    void Register() override
    {
        BeforeCast += SpellCastFn(spell_anub_locust_kite_director::HandleBeforeCast);
    }
};

// Aura hook on Locust Swarm ending on Anub:
// - release all non-tank bots back to FOLLOW
class spell_anub_locust_end_follow_reset : public AuraScript
{
    PrepareAuraScript(spell_anub_locust_end_follow_reset);

    void HandleRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        Unit* owner = GetTarget();
        if (!owner || owner->GetMapId() != AnubDirector::MAP_NAXX)
            return;

        Creature* boss = owner->ToCreature();
        if (!boss || !boss->IsAlive())
            return;

        if (!AnubDirector::IsAnubEntry(boss->GetEntry()))
            return;

        uint32 spellId = GetSpellInfo() ? GetSpellInfo()->Id : 0;
        if (!AnubDirector::IsOurLocust(spellId))
            return;

        LOG_INFO("npcbots.anub",
            "Anub director: Locust ended on boss [{}] -> releasing non-tank bots to FOLLOW.",
            boss->GetGUID().ToString().c_str());

        AnubDirector::ReleaseNonTankBotsToFollow(boss);
    }

    void Register() override
    {
        AfterEffectRemove += AuraEffectRemoveFn(
            spell_anub_locust_end_follow_reset::HandleRemove,
            EFFECT_0,
            SPELL_AURA_PERIODIC_TRIGGER_SPELL,
            AURA_EFFECT_HANDLE_REAL
        );
    }
};

void AddSC_custom_anubrekhan_director()
{
    RegisterSpellScript(spell_anub_locust_kite_director);
    RegisterSpellScript(spell_anub_locust_end_follow_reset);
}
