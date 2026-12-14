// SPDX-License-Identifier: AGPL-3.0-or-later
// Gluth micro-director (Mortal Wound control) + Custom Zombie Chow behavior.
//
// Behavior:
//  - Gluth Mortal Wound on an NPCBot tank moves that bot to a reset spot.
//  - NPCBot healers are repositioned toward a fixed heal anchor on each Mortal Wound,
//    but only if they are farther than the configured "skip within" radius and not actively casting.
//  - Optionally removes Mortal Wound at/above configurable stack threshold.
//  - Zombie Chow self-casts 29306 on spawn/reset.
//  - Zombie Chow adds threat to the nearest NPCBot off-tank on spawn/reset and on engage,
//    so fresh chows bias toward the off-tank faster.
//
// Bind in DB (chow):
//   UPDATE creature_template SET ScriptName='custom_zombie_chow_40' WHERE entry IN (16360,30303,351069);

#include "ScriptMgr.h"
#include "SpellScript.h"
#include "Creature.h"
#include "CreatureAI.h"
#include "ScriptedCreature.h"
#include "Unit.h"
#include "Player.h"
#include "Map.h"
#include "Log.h"
#include "Position.h"
#include "ObjectGuid.h"
#include "Object.h"
#include "Config.h"
#include "ObjectAccessor.h"
#include "CellImpl.h"
#include "GridNotifiers.h"

#include "bot_ai.h"
#include "botmgr.h"

#include <chrono>
#include <list>
#include <limits>

using namespace std::chrono_literals;

// ===============================
// Gluth – Mortal Wound director
// ===============================
namespace GluthDirector
{
    constexpr uint32 MAP_NAXX = 533;
    constexpr uint32 SPELL_MORTAL_WOUND = 25646;

    static Position const kTankResetPos = { 3334.1724f, -3107.4817f, 297.79f, 3.811163f };
    static Position const kHealerAnchorPos = { 3301.07f, -3138.98f, 296.71f, 0.0f };

    constexpr float kMaxMoveDistance = 100.0f;
    constexpr auto  kMoveDelay = 100ms;
    constexpr auto  kCheckDelay = 120ms;

    static constexpr char const* CONF_HEAL_ENABLE = "Gluth.HealerAnchor.Enable";
    static constexpr char const* CONF_HEAL_SCAN_RANGE = "Gluth.HealerAnchor.ScanRange";
    static constexpr char const* CONF_HEAL_SKIP_WITHIN = "Gluth.HealerAnchor.SkipWithin";
    static constexpr char const* CONF_HEAL_RETRY_COUNT = "Gluth.HealerAnchor.RetryCount";
    static constexpr char const* CONF_HEAL_RETRY_PERIOD_MS = "Gluth.HealerAnchor.RetryPeriodMs";

    inline bool IsNPCTankBot(Creature* c)
    {
        if (!c || !c->IsAlive() || !c->IsNPCBot())
            return false;

        if (bot_ai* ai = c->GetBotAI())
            return ai->HasRole(BOT_ROLE_TANK);

        return false;
    }

    inline bool IsNPCHealerBot(Creature* c)
    {
        if (!c || !c->IsAlive() || !c->IsNPCBot())
            return false;

        if (bot_ai* ai = c->GetBotAI())
            return ai->HasRole(BOT_ROLE_HEAL);

        return false;
    }

    inline bool IsCastingNow(Unit* u)
    {
        return u && u->HasUnitState(UNIT_STATE_CASTING);
    }

    inline bool HealerAnchorEnabled()
    {
        return sConfigMgr->GetOption<bool>(CONF_HEAL_ENABLE, true);
    }

    inline float HealerScanRange()
    {
        float v = sConfigMgr->GetOption<float>(CONF_HEAL_SCAN_RANGE, 120.0f);
        return std::max(10.0f, v);
    }

    inline float HealerSkipWithin()
    {
        float v = sConfigMgr->GetOption<float>(CONF_HEAL_SKIP_WITHIN, 5.0f);
        return std::max(0.0f, v);
    }

    inline uint32 HealerRetryCount()
    {
        uint32 v = sConfigMgr->GetOption<uint32>(CONF_HEAL_RETRY_COUNT, 8u);
        if (v > 20u)
            v = 20u;
        return v;
    }

    inline uint32 HealerRetryPeriodMs()
    {
        uint32 v = sConfigMgr->GetOption<uint32>(CONF_HEAL_RETRY_PERIOD_MS, 250u);
        if (v < 100u)
            v = 100u;
        if (v > 2000u)
            v = 2000u;
        return v;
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
        {
            if (ai->HasBotCommandState(BOT_COMMAND_INACTION | BOT_COMMAND_FULLSTOP))
                return;

            if (bot->GetExactDist2d(finalPos.GetPositionX(), finalPos.GetPositionY()) <= 2.5f)
            {
                if (bot->isMoving())
                    bot->BotStopMovement();

                if (!ai->HasBotCommandState(BOT_COMMAND_STAY))
                    ai->SetBotCommandState(BOT_COMMAND_STAY);

                return;
            }

            bot->InterruptNonMeleeSpells(false);
            if (!ai->HasBotCommandState(BOT_COMMAND_STAY))
                ai->SetBotCommandState(BOT_COMMAND_STAY);

            ai->BotMovement(BOT_MOVE_POINT, &finalPos, nullptr, true);
        }
    }

    inline uint8 GetAuraStacks(Unit* u, uint32 spellId)
    {
        if (!u)
            return 0;

        if (Aura* a = u->GetAura(spellId))
            return a->GetStackAmount();

        return 0;
    }

    inline bool IsRemovalEnabled()
    {
        return sConfigMgr->GetOption<bool>("Gluth.MortalWound.Remove.Enabled", true);
    }

    inline uint8 RemovalThreshold()
    {
        uint32 v = sConfigMgr->GetOption<uint32>("Gluth.MortalWound.Remove.AtStacks", 8u);
        if (v > 255u)
            v = 255u;
        return static_cast<uint8>(v);
    }

    inline bool IsEncounterHealerBot(Creature* boss, Creature* bot)
    {
        if (!boss || !bot)
            return false;

        if (!boss->IsInWorld() || !boss->IsAlive() || !boss->IsInCombat() || boss->IsInEvadeMode())
            return false;

        if (!IsNPCHealerBot(bot))
            return false;

        if (!bot->IsInWorld() || bot->GetMap() != boss->GetMap())
            return false;

        if (!bot->IsInCombat())
            return false;

        if (!boss->IsWithinDistInMap(bot, HealerScanRange()))
            return false;

        return true;
    }

    inline void TryMoveHealerToAnchor(Creature* boss, Creature* healer)
    {
        if (!boss || !healer || !healer->IsAlive() || !healer->IsInWorld())
            return;

        if (!IsEncounterHealerBot(boss, healer))
            return;

        if (IsCastingNow(healer))
            return;

        if (healer->GetDistance(kHealerAnchorPos.GetPositionX(), kHealerAnchorPos.GetPositionY(), kHealerAnchorPos.GetPositionZ()) <= HealerSkipWithin())
            return;

        LOG_DEBUG("npcbots.gluth",
            "Director: moving healer bot [{}] toward Gluth heal anchor.",
            healer->GetGUID().ToString());

        SafeMoveBotTo(healer, kHealerAnchorPos);
    }

    inline void ScheduleHealerAnchorReposition(Creature* boss)
    {
        if (!boss || !boss->IsInWorld() || !HealerAnchorEnabled())
            return;

        std::list<Unit*> units;
        float scanRange = HealerScanRange();
        Acore::AnyUnitInObjectRangeCheck checker(boss, scanRange);
        Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(boss, units, checker);
        Cell::VisitObjects(boss, searcher, scanRange);

        uint32 retryCount = HealerRetryCount();
        uint32 retryPeriodMs = HealerRetryPeriodMs();
        ObjectGuid const bossGuid = boss->GetGUID();
        uint32 const instanceId = boss->GetInstanceId();

        for (Unit* unit : units)
        {
            Creature* healer = unit ? unit->ToCreature() : nullptr;
            if (!IsEncounterHealerBot(boss, healer))
                continue;

            if (healer->GetDistance(kHealerAnchorPos.GetPositionX(), kHealerAnchorPos.GetPositionY(), kHealerAnchorPos.GetPositionZ()) <= HealerSkipWithin())
                continue;

            for (uint32 i = 0; i < retryCount; ++i)
            {
                auto when = std::chrono::milliseconds(retryPeriodMs * i);
                healer->m_Events.AddEventAtOffset([bossGuid, instanceId, healer]()
                    {
                        // The healer owns this event, but Gluth can reset or unload before it runs.
                        if (!healer->IsInWorld() || healer->GetMapId() != MAP_NAXX ||
                            healer->GetInstanceId() != instanceId)
                            return;

                        if (Creature* currentBoss = healer->GetMap()->GetCreature(bossGuid))
                            TryMoveHealerToAnchor(currentBoss, healer);
                    }, when);
            }
        }
    }
}

class spell_gluth_mortal_wound_director : public SpellScript
{
    PrepareSpellScript(spell_gluth_mortal_wound_director);

    void HandleHit(SpellEffIndex /*effIndex*/)
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!caster || !target)
            return;

        if (caster->GetMapId() != GluthDirector::MAP_NAXX)
            return;

        uint32 spellId = GetSpellInfo() ? GetSpellInfo()->Id : 0;
        if (spellId != GluthDirector::SPELL_MORTAL_WOUND)
            return;

        Creature* boss = caster->ToCreature();
        Creature* botTank = target->ToCreature();
        if (!boss || !GluthDirector::IsNPCTankBot(botTank))
            return;

        LOG_INFO("npcbots.gluth",
            "Director: Mortal Wound on NPCBot tank [{}] -> moving tank to reset and checking healer anchor.",
            botTank->GetGUID().ToString());

        botTank->m_Events.AddEventAtOffset([botTank]()
            {
                if (!botTank || !botTank->IsAlive() || !botTank->IsInWorld())
                    return;

                GluthDirector::SafeMoveBotTo(botTank, GluthDirector::kTankResetPos);
            }, GluthDirector::kMoveDelay);

        GluthDirector::ScheduleHealerAnchorReposition(boss);

        if (!GluthDirector::IsRemovalEnabled())
            return;

        uint8 threshold = GluthDirector::RemovalThreshold();

        botTank->m_Events.AddEventAtOffset([botTank, threshold]()
            {
                if (!botTank || !botTank->IsAlive() || !botTank->IsInWorld())
                    return;

                uint8 stacks = GluthDirector::GetAuraStacks(botTank, GluthDirector::SPELL_MORTAL_WOUND);
                if (stacks < threshold)
                    return;

                if (Aura* a = botTank->GetAura(GluthDirector::SPELL_MORTAL_WOUND))
                {
                    LOG_INFO("npcbots.gluth",
                        "Director: Mortal Wound stacks {} >= {} -> removing from bot {}.",
                        stacks, threshold, botTank->GetGUID().ToString());
                    a->Remove();
                }
            }, GluthDirector::kCheckDelay);
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_gluth_mortal_wound_director::HandleHit,
            EFFECT_0, SPELL_EFFECT_APPLY_AURA);
    }
};

// ========================================
// Custom Zombie Chow (spawn + engage logic)
// ========================================
namespace ZombieChow
{
    static constexpr uint32 CHOW_1 = 16360;
    static constexpr uint32 CHOW_2 = 30303;
    static constexpr uint32 CHOW_3 = 351069;

    static constexpr uint32 SPELL_SELF_ON_SPAWN = 3815; // 29306 originally but 3815 makes more sense for npcbots for various reasons.

    static constexpr char const* CONF_THR_ENABLE = "ZombieChow.OfftankThreat.Enable";
    static constexpr char const* CONF_THR_AMOUNT = "ZombieChow.OfftankThreat.Amount";
    static constexpr char const* CONF_THR_TIMES = "ZombieChow.OfftankThreat.Times";
    static constexpr char const* CONF_THR_PERIOD_MS = "ZombieChow.OfftankThreat.PeriodMs";
    static constexpr char const* CONF_THR_RANGE = "ZombieChow.OfftankThreat.Range";
    static constexpr char const* CONF_THR_ON_SPAWN_ENABLE = "ZombieChow.OfftankThreat.OnSpawn.Enable";
    static constexpr char const* CONF_THR_ON_SPAWN_DELAY_MS = "ZombieChow.OfftankThreat.OnSpawn.InitialDelayMs";
    static constexpr char const* CONF_THR_ON_ENGAGE_ENABLE = "ZombieChow.OfftankThreat.OnEngage.Enable";

    inline bool IsZombieChowEntry(uint32 entry)
    {
        return entry == CHOW_1 || entry == CHOW_2 || entry == CHOW_3;
    }

    struct Settings
    {
        bool   thrEnable = true;
        float  thrAmount = 3500.0f;
        uint32 thrTimes = 4;
        uint32 thrPeriodMs = 750;
        float  thrRange = 120.0f;

        bool   spawnEnable = true;
        uint32 spawnInitialDelayMs = 150;

        bool   engageEnable = true;

        void Load()
        {
            thrEnable = sConfigMgr->GetOption<bool>(CONF_THR_ENABLE, true);
            thrAmount = sConfigMgr->GetOption<float>(CONF_THR_AMOUNT, 3500.0f);
            thrTimes = sConfigMgr->GetOption<uint32>(CONF_THR_TIMES, 4u);
            thrPeriodMs = sConfigMgr->GetOption<uint32>(CONF_THR_PERIOD_MS, 750u);
            thrRange = sConfigMgr->GetOption<float>(CONF_THR_RANGE, 120.0f);

            spawnEnable = sConfigMgr->GetOption<bool>(CONF_THR_ON_SPAWN_ENABLE, true);
            spawnInitialDelayMs = sConfigMgr->GetOption<uint32>(CONF_THR_ON_SPAWN_DELAY_MS, 150u);

            engageEnable = sConfigMgr->GetOption<bool>(CONF_THR_ON_ENGAGE_ENABLE, true);

            if (thrAmount < 0.0f)
                thrAmount = 0.0f;
            if (thrTimes > 10u)
                thrTimes = 10u;
            if (thrPeriodMs < 100u)
                thrPeriodMs = 100u;
            if (thrRange < 5.0f)
                thrRange = 5.0f;
            if (spawnInitialDelayMs > 10000u)
                spawnInitialDelayMs = 10000u;
        }
    };

    static Settings gSettings;

    struct Loader : public WorldScript
    {
        Loader() : WorldScript("ZombieChow_ConfigLoader_40") {}

        void OnAfterConfigLoad(bool /*reload*/) override
        {
            gSettings.Load();
            LOG_INFO("custom.zombiechow",
                "OfftankThreat: enable={} amount={:.1f} times={} period={}ms range={:.1f} spawnEnable={} spawnDelay={}ms engageEnable={}",
                gSettings.thrEnable ? "true" : "false",
                gSettings.thrAmount,
                gSettings.thrTimes,
                gSettings.thrPeriodMs,
                gSettings.thrRange,
                gSettings.spawnEnable ? "true" : "false",
                gSettings.spawnInitialDelayMs,
                gSettings.engageEnable ? "true" : "false");
        }
    };
}

class custom_zombie_chow_40 : public CreatureScript
{
public:
    custom_zombie_chow_40() : CreatureScript("custom_zombie_chow_40") {}

    struct custom_zombie_chow_40AI : public ScriptedAI
    {
        explicit custom_zombie_chow_40AI(Creature* creature) : ScriptedAI(creature) {}

        void InitializeAI() override
        {
            ScriptedAI::InitializeAI();
            me->m_Events.KillAllEvents(false);
            ApplySpawnResetBehavior();
            ScheduleSpawnThreatBurst();
        }

        void JustRespawned() override
        {
            me->m_Events.KillAllEvents(false);
            ApplySpawnResetBehavior();
            ScheduleSpawnThreatBurst();
        }

        void Reset() override
        {
            me->m_Events.KillAllEvents(false);
            ApplySpawnResetBehavior();
            ScheduleSpawnThreatBurst();
        }

        void JustEngagedWith(Unit* /*who*/) override
        {
            if (!ZombieChow::gSettings.thrEnable || !ZombieChow::gSettings.engageEnable)
                return;

            ScheduleThreatBurst(0u);
        }

        void UpdateAI(uint32 /*diff*/) override
        {
            if (!UpdateVictim())
                return;

            DoMeleeAttackIfReady();
        }

    private:
        void ApplySpawnResetBehavior()
        {
            if (!ZombieChow::IsZombieChowEntry(me->GetEntry()))
                return;

            me->CastSpell(me, ZombieChow::SPELL_SELF_ON_SPAWN, true);
        }

        void ScheduleSpawnThreatBurst()
        {
            if (!ZombieChow::gSettings.thrEnable || !ZombieChow::gSettings.spawnEnable)
                return;

            ScheduleThreatBurst(ZombieChow::gSettings.spawnInitialDelayMs);
        }

        void ScheduleThreatBurst(uint32 initialDelayMs)
        {
            if (!ZombieChow::gSettings.thrEnable)
                return;
            if (ZombieChow::gSettings.thrAmount <= 0.0f)
                return;
            if (ZombieChow::gSettings.thrTimes == 0u)
                return;

            for (uint32 i = 0; i < ZombieChow::gSettings.thrTimes; ++i)
            {
                uint32 delayMs = initialDelayMs + ZombieChow::gSettings.thrPeriodMs * i;
                auto when = std::chrono::milliseconds(delayMs);

                me->m_Events.AddEventAtOffset([this]()
                    {
                        if (!me || !me->IsAlive() || !me->IsInWorld())
                            return;

                        ApplyThreatPingToNearestOfftank();
                    }, when);
            }
        }

        void ApplyThreatPingToNearestOfftank()
        {
            Creature* offtank = FindNearestOfftankBot(ZombieChow::gSettings.thrRange);
            if (!offtank)
                return;

            if (Unit* victim = me->GetVictim())
            {
                if (victim == offtank)
                    return;
            }

            me->AddThreat(offtank, ZombieChow::gSettings.thrAmount);

            if (!me->IsInCombat())
                me->SetInCombatWith(offtank);
            if (!offtank->IsInCombat())
                offtank->SetInCombatWith(me);

            if (!me->GetVictim())
                AttackStart(offtank);
        }

        Creature* FindNearestOfftankBot(float radius) const
        {
            auto anyNpcBot = [](Unit const* u) -> bool
                {
                    if (!u || u->GetTypeId() != TYPEID_UNIT)
                        return false;

                    Creature const* c = u->ToCreature();
                    return c && c->IsAlive() && c->IsNPCBot();
                };

            std::list<Creature*> bots;
            Bcore::CreatureListSearcher searcher(me, bots, anyNpcBot);
            Cell::VisitObjects(me, searcher, radius);

            Creature* best = nullptr;
            float bestDist = std::numeric_limits<float>::max();

            for (Creature* c : bots)
            {
                bot_ai* ai = c->GetBotAI();
                if (!ai || !ai->IsOffTank())
                    continue;

                float dist = me->GetDistance(c);
                if (dist < bestDist)
                {
                    bestDist = dist;
                    best = c;
                }
            }

            return best;
        }
    };

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new custom_zombie_chow_40AI(creature);
    }
};

void AddSC_gluth_director()
{
    RegisterSpellScript(spell_gluth_mortal_wound_director);
    new ZombieChow::Loader();
    new custom_zombie_chow_40();
}
