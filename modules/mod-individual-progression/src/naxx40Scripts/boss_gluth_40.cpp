// SPDX-License-Identifier: AGPL-3.0-or-later
/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU Affero General Public License as published by
 * the Free Software Foundation; either version 3 of the License, or (at your
 * option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "CreatureScript.h"
#include "Config.h"
#include "Map.h"
#include "Player.h"
#include "ScriptedCreature.h"
#include "SpellScript.h"
#include "SpellScriptLoader.h"
#include "naxxramas.h"

 // NPCBots (uploaded headers show bot_ai exposes MoveToSendPosition / IsOffTank / HasRole)
#include "bot_ai.h"
#include "bot_encounter_commands.h"
#include "botmgr.h"

// Grid visitors (pattern matches your other scripts, see Creature_Script_Examples.txt)
#include "CellImpl.h"
#include "GridNotifiers.h"
#include "GridNotifiersImpl.h"

#include <algorithm>
#include <chrono>
#include <list>
#include <vector>
#include <limits>

enum Spells
{
    SPELL_MORTAL_WOUND = 25646,
    SPELL_ENRAGE_10 = 28371,
    SPELL_ENRAGE_25 = 54427,
    SPELL_DECIMATE_10 = 28374,
    SPELL_DECIMATE_25 = 54426,
    SPELL_DECIMATE_DAMAGE = 28375,
    SPELL_BERSERK = 26662,
    SPELL_INFECTED_WOUND = 29306,
    SPELL_TERRIFYING_ROAR = 29685,
    SPELL_CHOW_SEARCHER = 28404
};

enum Events
{
    EVENT_MORTAL_WOUND = 1,
    EVENT_ENRAGE = 2,
    EVENT_DECIMATE = 3,
    EVENT_BERSERK = 4,
    EVENT_SUMMON_ZOMBIE = 5,
    EVENT_CAN_EAT_ZOMBIE = 6,
    EVENT_TERRIFYING_ROAR = 7,
    EVENT_BOT_DIRECTOR = 8
};

enum Emotes
{
    EMOTE_SPOTS_ONE = 0,
    EMOTE_DECIMATE = 1,
    EMOTE_ENRAGE = 2,
    EMOTE_DEVOURS_ALL = 3,
    EMOTE_BERSERK = 4
};

// (These were already here for summoning; leaving intact.)
const Position zombiePos[3] =
{
    {3267.9f, -3172.1f, 297.42f, 0.94f},
    {3253.2f, -3132.3f, 297.42f, 0.00f},
    {3308.3f, -3185.8f, 297.42f, 1.58f}
};

// Fill the middle zombie grate first, then the two side grates.
static Position const kOfftankSpots[3] =
{
    { 3268.867f, -3170.390f, 297.42f, 0.0f }, // Middle grate, just clear of its spawn point.
    { 3253.200f, -3132.300f, 297.42f, 0.0f }, // #2
    { 3308.300f, -3185.800f, 297.42f, 0.0f }  // #3
};

static Position const kMainTankDoorSpot = { 3334.1724f, -3107.4817f, 297.79f, 3.811163f };

// How far to scan for offtank NPCBots to command
static constexpr float kScanRadius = 120.0f;
// Sanity guard for scripted bot moves.
static constexpr float kMaxMoveDistance = 120.0f;
static constexpr float kMainTankAnchorTolerance = 2.5f;
static constexpr float kOfftankAnchorTolerance = 3.0f;

static constexpr char const* CONF_CHOW_THR_ENABLE = "ZombieChow.OfftankThreat.Enable";
static constexpr char const* CONF_CHOW_THR_AMOUNT = "ZombieChow.OfftankThreat.Amount";
static constexpr char const* CONF_CHOW_THR_TIMES = "ZombieChow.OfftankThreat.Times";
static constexpr char const* CONF_CHOW_THR_PERIOD_MS = "ZombieChow.OfftankThreat.PeriodMs";
static constexpr char const* CONF_CHOW_THR_RANGE = "ZombieChow.OfftankThreat.Range";
static constexpr char const* CONF_CHOW_THR_ON_SPAWN_ENABLE = "ZombieChow.OfftankThreat.OnSpawn.Enable";
static constexpr char const* CONF_CHOW_THR_ON_SPAWN_DELAY_MS = "ZombieChow.OfftankThreat.OnSpawn.InitialDelayMs";

class boss_gluth_40 : public CreatureScript
{
public:
    boss_gluth_40() : CreatureScript("boss_gluth_40") {}

    CreatureAI* GetAI(Creature* pCreature) const override
    {
        return GetNaxxramasAI<boss_gluth_40AI>(pCreature);
    }

    struct boss_gluth_40AI : public BossAI
    {
        explicit boss_gluth_40AI(Creature* c) : BossAI(c, BOSS_GLUTH), summons(me) {}

        EventMap events;
        SummonList summons;
        BotEncounterCommands _botCommands;

        void Reset() override
        {
            _botCommands.Release(*me);
            BossAI::Reset();
            me->ApplySpellImmune(SPELL_INFECTED_WOUND, IMMUNITY_ID, SPELL_INFECTED_WOUND, true);
            events.Reset();
            summons.DespawnAll();
            me->SetReactState(REACT_AGGRESSIVE);
        }

        void MoveInLineOfSight(Unit* who) override
        {
            if (!me->GetVictim() || me->GetVictim()->GetEntry() != NPC_ZOMBIE_CHOW_40)
            {
                if (who->GetEntry() == NPC_ZOMBIE_CHOW_40 && me->IsWithinDistInMap(who, 6.5f))
                {
                    SetGazeOn(who);
                    Talk(EMOTE_SPOTS_ONE);
                }
                else
                {
                    ScriptedAI::MoveInLineOfSight(who);
                }
            }
        }

        static bool IsControllableBot(Creature const* bot)
        {
            if (!bot || !bot->IsAlive() || !bot->IsNPCBot())
                return false;

            bot_ai* ai = bot->GetBotAI();
            return ai && !ai->IAmFree();
        }

        static bool IsNpcOfftank(Creature const* bot)
        {
            if (!IsControllableBot(bot))
                return false;

            return bot->GetBotAI()->IsOffTank();
        }

        static bool IsNpcMainTank(Creature const* bot)
        {
            if (!IsControllableBot(bot))
                return false;

            bot_ai* ai = bot->GetBotAI();
            return !ai->IsOffTank() && (ai->IsTank() || ai->HasRole(BOT_ROLE_TANK));
        }

        static bool IsMovingToPosition(Creature* bot, Position const& destination)
        {
            if (!bot || !bot->isMoving())
                return false;

            Position currentDestination;
            bot->GetMotionMaster()->GetDestination(currentDestination.m_positionX, currentDestination.m_positionY, currentDestination.m_positionZ);
            return currentDestination.GetExactDist2d(&destination) <= 1.0f;
        }

        bool TryBuildAnchorPosition(Creature* bot, Position const& anchor, Unit const* faceTarget, Position& destination) const
        {
            if (!bot || !bot->IsInWorld() || !bot->IsAlive())
                return false;

            float x = anchor.GetPositionX();
            float y = anchor.GetPositionY();
            float z = anchor.GetPositionZ();
            if (!bot->CanFly())
                bot->UpdateAllowedPositionZ(x, y, z);

            destination.Relocate(x, y, z, faceTarget ? bot->GetAngle(faceTarget) : anchor.GetOrientation());
            return destination.IsPositionValid();
        }

        bool MoveBotToAnchor(Creature* bot, Position const& anchor, float tolerance, Unit* attackTarget = nullptr)
        {
            bot_ai* ai = bot ? bot->GetBotAI() : nullptr;
            if (!ai || ai->HasBotCommandState(BOT_COMMAND_INACTION | BOT_COMMAND_FULLSTOP))
                return false;

            Position destination;
            if (!TryBuildAnchorPosition(bot, anchor, attackTarget ? attackTarget : me, destination))
                return false;

            if (destination.GetExactDist(*bot) > kMaxMoveDistance)
                return false;

            if (!_botCommands.Capture(bot))
                return false;
            if (attackTarget && attackTarget->IsAlive())
            {
                bot->SetInCombatWith(attackTarget);
                if (Creature* targetCreature = attackTarget->ToCreature())
                    targetCreature->SetInCombatWith(bot);
                bot->Attack(attackTarget, true);
            }

            if (bot->GetExactDist2d(destination.GetPositionX(), destination.GetPositionY()) <= tolerance)
            {
                if (bot->isMoving())
                    bot->BotStopMovement();

                if (!ai->HasBotCommandState(BOT_COMMAND_STAY))
                    ai->SetBotCommandState(BOT_COMMAND_STAY);

                _botCommands.Applied(bot);
                return true;
            }

            if (IsMovingToPosition(bot, destination))
                return true;

            bot->InterruptNonMeleeSpells(false);
            if (!ai->HasBotCommandState(BOT_COMMAND_STAY))
                ai->SetBotCommandState(BOT_COMMAND_STAY);

            ai->BotMovement(BOT_MOVE_POINT, &destination, nullptr, true);
            _botCommands.Applied(bot);
            return true;
        }

        Creature* FindMainTankBot()
        {
            auto isNpcMainTank = [](Unit const* u) -> bool
                {
                    if (!u || u->GetTypeId() != TYPEID_UNIT)
                        return false;

                    return IsNpcMainTank(u->ToCreature());
                };

            std::list<Creature*> found;
            Bcore::CreatureListSearcher searcher(me, found, isNpcMainTank);
            Cell::VisitObjects(me, searcher, kScanRadius);

            if (found.empty())
                return nullptr;

            if (Creature* current = me->GetVictim() ? me->GetVictim()->ToCreature() : nullptr)
                if (std::find(found.begin(), found.end(), current) != found.end())
                    return current;

            return *std::min_element(found.begin(), found.end(), [this](Creature* a, Creature* b)
                {
                    float da = me->GetDistance(a);
                    float db = me->GetDistance(b);
                    if (da != db)
                        return da < db;
                    return a->GetGUID() < b->GetGUID();
                });
        }

        std::vector<Creature*> FindOfftankBots()
        {
            auto isNpcOfftank = [](Unit const* u) -> bool
                {
                    if (!u || u->GetTypeId() != TYPEID_UNIT)
                        return false;

                    return IsNpcOfftank(u->ToCreature());
                };

            std::list<Creature*> found;
            Bcore::CreatureListSearcher searcher(me, found, isNpcOfftank);
            Cell::VisitObjects(me, searcher, kScanRadius);

            if (found.empty())
                return {};

            std::vector<Creature*> vec(found.begin(), found.end());
            // Distance changes as bots travel to their grates; it must not reshuffle their assignments.
            std::sort(vec.begin(), vec.end(), [](Creature* a, Creature* b)
                {
                    return a->GetGUID() < b->GetGUID();
                });

            return vec;
        }

        void CommandMainTankToDoor()
        {
            if (Creature* mainTank = FindMainTankBot())
                MoveBotToAnchor(mainTank, kMainTankDoorSpot, kMainTankAnchorTolerance, me);
        }

        // Command up to 3 offtank NPCBots to fixed add-control positions.
        void CommandOfftanksToSpots()
        {
            std::vector<Creature*> vec = FindOfftankBots();
            size_t count = std::min<size_t>(3u, vec.size());
            for (size_t i = 0; i < count; ++i)
            {
                Creature* bot = vec[i];
                if (!bot || !bot->IsInWorld() || !bot->IsAlive())
                    continue;

                bot_ai* ai = bot->GetBotAI();
                if (ai->HasBotCommandState(BOT_COMMAND_INACTION | BOT_COMMAND_FULLSTOP))
                    continue;

                // Stage at the grate between spawns, but allow pursuit of a chow that got loose.
                if (Unit* target = bot->GetVictim(); target && target->IsAlive() &&
                    target->GetEntry() == NPC_ZOMBIE_CHOW_40)
                {
                    if (_botCommands.Capture(bot) && !_botCommands.HasOriginalCommandState(bot, BOT_COMMAND_STAY))
                    {
                        ai->RemoveBotCommandState(BOT_COMMAND_STAY);
                        _botCommands.Applied(bot);
                    }
                    continue;
                }

                MoveBotToAnchor(bot, kOfftankSpots[i], kOfftankAnchorTolerance);
            }
        }

        void MaintainBotPositions()
        {
            CommandMainTankToDoor();
            CommandOfftanksToSpots();
        }

        static bool ChowSpawnThreatEnabled()
        {
            return sConfigMgr->GetOption<bool>(CONF_CHOW_THR_ENABLE, true) &&
                sConfigMgr->GetOption<bool>(CONF_CHOW_THR_ON_SPAWN_ENABLE, true);
        }

        static float ChowOfftankThreatAmount()
        {
            return std::max(0.0f, sConfigMgr->GetOption<float>(CONF_CHOW_THR_AMOUNT, 3500.0f));
        }

        static float ChowGluthThreatAmount()
        {
            return std::max(1.0f, ChowOfftankThreatAmount() * 0.25f);
        }

        static uint32 ChowThreatTimes()
        {
            return std::min<uint32>(10u, sConfigMgr->GetOption<uint32>(CONF_CHOW_THR_TIMES, 4u));
        }

        static uint32 ChowThreatPeriodMs()
        {
            return std::max<uint32>(100u, sConfigMgr->GetOption<uint32>(CONF_CHOW_THR_PERIOD_MS, 750u));
        }

        static uint32 ChowThreatInitialDelayMs()
        {
            return std::min<uint32>(10000u, sConfigMgr->GetOption<uint32>(CONF_CHOW_THR_ON_SPAWN_DELAY_MS, 150u));
        }

        static float ChowThreatRange()
        {
            return std::max(5.0f, sConfigMgr->GetOption<float>(CONF_CHOW_THR_RANGE, 120.0f));
        }

        static Creature* FindNearestOfftankBot(Unit* source, float radius)
        {
            if (!source)
                return nullptr;

            auto isNpcOfftank = [](Unit const* u) -> bool
                {
                    if (!u || u->GetTypeId() != TYPEID_UNIT)
                        return false;

                    return IsNpcOfftank(u->ToCreature());
                };

            std::list<Creature*> found;
            Bcore::CreatureListSearcher searcher(source, found, isNpcOfftank);
            Cell::VisitObjects(source, searcher, radius);

            Creature* best = nullptr;
            float bestDist = std::numeric_limits<float>::max();
            for (Creature* bot : found)
            {
                float const dist = source->GetDistance(bot);
                if (dist < bestDist)
                {
                    bestDist = dist;
                    best = bot;
                }
            }

            return best;
        }

        static bool ShouldApplySpawnChowThreat(Creature* chow)
        {
            return chow && chow->IsAlive() && chow->IsInWorld() &&
                chow->GetEntry() == NPC_ZOMBIE_CHOW_40 &&
                chow->GetReactState() != REACT_PASSIVE &&
                !chow->HealthBelowPct(11);
        }

        static void ApplySpawnChowThreat(Creature* chow, Creature* gluth)
        {
            if (!ShouldApplySpawnChowThreat(chow))
                return;

            if (gluth && gluth->IsAlive() && gluth->IsInWorld())
            {
                chow->SetInCombatWith(gluth);
                gluth->SetInCombatWith(chow);
                chow->AddThreat(gluth, ChowGluthThreatAmount());
            }

            Creature* offtank = FindNearestOfftankBot(chow, ChowThreatRange());
            if (!offtank)
                return;

            chow->SetInCombatWith(offtank);
            offtank->SetInCombatWith(chow);

            float const gluthThreat = gluth && gluth->IsInWorld() ? chow->GetThreatMgr().GetThreat(gluth, true) : 0.0f;
            float const desiredOfftankThreat = gluthThreat + ChowOfftankThreatAmount();
            float const currentOfftankThreat = chow->GetThreatMgr().GetThreat(offtank, true);
            if (currentOfftankThreat < desiredOfftankThreat)
                chow->GetThreatMgr().AddThreat(offtank, desiredOfftankThreat - currentOfftankThreat, nullptr, true, true);

            if (chow->GetVictim() != offtank && ShouldApplySpawnChowThreat(chow))
                chow->AI()->AttackStart(offtank);
        }

        static void ScheduleSpawnChowThreat(Creature* chow, Creature* gluth)
        {
            if (!chow || !gluth || !ChowSpawnThreatEnabled() || ChowOfftankThreatAmount() <= 0.0f)
                return;

            uint32 const times = ChowThreatTimes();
            if (!times)
                return;

            uint32 const initialDelayMs = ChowThreatInitialDelayMs();
            uint32 const periodMs = ChowThreatPeriodMs();
            ObjectGuid const gluthGuid = gluth->GetGUID();
            uint32 const mapId = gluth->GetMapId();
            uint32 const instanceId = gluth->GetInstanceId();
            for (uint32 i = 0; i < times; ++i)
            {
                uint32 const delayMs = initialDelayMs + periodMs * i;
                chow->m_Events.AddEventAtOffset([chow, gluthGuid, mapId, instanceId]()
                    {
                        if (!chow->IsInWorld() || chow->GetMapId() != mapId ||
                            chow->GetInstanceId() != instanceId)
                            return;

                        Creature* currentGluth = chow->GetMap()->GetCreature(gluthGuid);
                        if (!currentGluth || !currentGluth->IsInWorld() || !currentGluth->IsAlive() ||
                            !currentGluth->IsInCombat() || currentGluth->IsInEvadeMode())
                            return;

                        ApplySpawnChowThreat(chow, currentGluth);
                    }, std::chrono::milliseconds(delayMs));
            }
        }

        void JustEngagedWith(Unit* who) override
        {
            BossAI::JustEngagedWith(who);
            me->SetInCombatWithZone();

            MaintainBotPositions();

            events.ScheduleEvent(EVENT_MORTAL_WOUND, 10s);
            events.ScheduleEvent(EVENT_ENRAGE, 10s); // VMangos value
            events.ScheduleEvent(EVENT_DECIMATE, RAID_MODE(110s, 90s, 110s, 90s));
            events.ScheduleEvent(EVENT_BERSERK, 6min);
            events.ScheduleEvent(EVENT_SUMMON_ZOMBIE, 6s);    // VMangos value
            events.ScheduleEvent(EVENT_CAN_EAT_ZOMBIE, 3s);   // VMangos value
            events.ScheduleEvent(EVENT_TERRIFYING_ROAR, 20s); // VMangos value
            events.ScheduleEvent(EVENT_BOT_DIRECTOR, 2s);
        }

        void JustSummoned(Creature* summon) override
        {
            if (summon->GetEntry() == NPC_ZOMBIE_CHOW_40)
            {
                summon->AI()->AttackStart(me);
                ScheduleSpawnChowThreat(summon, me);
            }
            summons.Summon(summon);
        }

        void SummonedCreatureDies(Creature* cr, Unit*) override { summons.Despawn(cr); }

        void KilledUnit(Unit* who) override
        {
            if (me->IsAlive() && who->GetEntry() == NPC_ZOMBIE_CHOW_40)
                me->ModifyHealth(int32(me->GetMaxHealth() * 0.05f));

            if (who->IsPlayer())
                instance->StorePersistentData(PERSISTENT_DATA_IMMORTAL_FAIL, 1);
        }

        void JustDied(Unit* killer) override
        {
            _botCommands.Release(*me);
            BossAI::JustDied(killer);
            summons.DespawnAll();
        }

        bool SelectPlayerInRoom()
        {
            if (me->IsInCombat())
                return false;

            Map::PlayerList const& pList = me->GetMap()->GetPlayers();
            for (auto const& itr : pList)
            {
                Player* player = itr.GetSource();
                if (!player || !player->IsAlive())
                    continue;

                if (player->GetPositionZ() > 300.0f || me->GetExactDist(player) > 50.0f)
                    continue;

                AttackStart(player);
                return true;
            }
            return false;
        }

        void UpdateAI(uint32 diff) override
        {
            if (!UpdateVictimWithGaze() && !SelectPlayerInRoom())
                return;

            events.Update(diff);
            if (me->HasUnitState(UNIT_STATE_CASTING))
                return;

            switch (events.ExecuteEvent())
            {
            case EVENT_BERSERK:
                me->CastSpell(me, SPELL_BERSERK, true);
                break;

            case EVENT_ENRAGE:
            {
                Talk(EMOTE_ENRAGE);
                int32 bp1 = 99; // Enrage melee haste
                int32 bp2 = 49; // Enrage damage percent
                if (me->CastCustomSpell(me, SPELL_ENRAGE_10, &bp1, &bp2, 0, true) == SPELL_CAST_OK)
                    events.Repeat(10s);
                else
                    events.Repeat(100ms);
                break;
            }

            case EVENT_MORTAL_WOUND:
                me->CastSpell(me->GetVictim(), SPELL_MORTAL_WOUND, false);
                MaintainBotPositions();
                events.Repeat(10s);
                break;

            case EVENT_BOT_DIRECTOR:
                MaintainBotPositions();
                events.Repeat(2s);
                break;

            case EVENT_DECIMATE:
                Talk(EMOTE_DECIMATE);
                me->CastSpell(me, SPELL_DECIMATE_10, false);
                // Apply Decimate effect to zombies
                {
                    std::list<Creature*> zombies;
                    me->GetCreatureListWithEntryInGrid(zombies, NPC_ZOMBIE_CHOW_40, 150.0f);
                    for (Creature* zombie : zombies)
                    {
                        if (zombie->IsAlive())
                        {
                            uint32 reduceHp = uint32(zombie->GetMaxHealth() * 0.05f);
                            if (zombie->GetHealth() > reduceHp)
                                zombie->SetHealth(reduceHp); // Reduce HP to 5%
                            zombie->SetWalk(true);           // Set to walk
                            zombie->GetMotionMaster()->MoveFollow(me, 0.0f, 0.0f, MOTION_SLOT_CONTROLLED);
                            zombie->SetReactState(REACT_PASSIVE);
                        }
                    }
                }
                events.Repeat(105s);
                break;

            case EVENT_SUMMON_ZOMBIE:
            {
                uint8 rand = urand(0, 2);
                for (int32 i = 0; i < RAID_MODE(1, 2, 2, 2); ++i)
                {
                    if (me->GetMap()->GetDifficulty() == RAID_DIFFICULTY_10MAN_NORMAL)
                        me->SummonCreature(NPC_ZOMBIE_CHOW_40, zombiePos[0]);
                    else
                        me->SummonCreature(NPC_ZOMBIE_CHOW_40, zombiePos[urand(0, 2)]);
                    (rand == 2 ? rand = 0 : rand++);
                }
                events.Repeat(6s);
                break;
            }

            case EVENT_CAN_EAT_ZOMBIE:
                events.Repeat(1s);
                if (me->GetVictim()->GetEntry() == NPC_ZOMBIE_CHOW_40 && me->IsWithinMeleeRange(me->GetVictim()))
                {
                    me->CastCustomSpell(SPELL_CHOW_SEARCHER, SPELLVALUE_RADIUS_MOD, 20000, me, true);
                    Talk(EMOTE_DEVOURS_ALL);

                    Unit* unitTarget = me->GetVictim();
                    int32 damage = int32(unitTarget->GetHealth());
                    Unit::DealDamage(me, unitTarget, damage);

                    uint32 hp = uint32(me->GetMaxHealth() * 0.05f);
                    me->SetHealth(me->GetHealth() + hp);
                    return; // skip DoMeleeAttackIfReady
                }
                break;

            case EVENT_TERRIFYING_ROAR:
                if (me->CastSpell(me, SPELL_TERRIFYING_ROAR, true) == SPELL_CAST_OK)
                    events.Repeat(20s);
                else
                    events.Repeat(100ms);
                break;
            }

            DoMeleeAttackIfReady();
        }
    };
};

class spell_gluth_decimate : public SpellScript
{
    PrepareSpellScript(spell_gluth_decimate);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_DECIMATE_DAMAGE });
    }

    void HandleScriptEffect(SpellEffIndex /*effIndex*/)
    {
        if (Unit* unitTarget = GetHitUnit())
        {
            int32 damage = int32(unitTarget->GetHealth()) - int32(unitTarget->CountPctFromMaxHealth(5));
            if (damage <= 0)
                return;

            if (Creature* cTarget = unitTarget->ToCreature())
            {
                cTarget->SetWalk(true);
                cTarget->GetMotionMaster()->MoveFollow(GetCaster(), 0.0f, 0.0f, MOTION_SLOT_CONTROLLED);
                cTarget->SetReactState(REACT_PASSIVE);
                Unit::DealDamage(GetCaster(), cTarget, damage);
                return;
            }
            GetCaster()->CastCustomSpell(SPELL_DECIMATE_DAMAGE, SPELLVALUE_BASE_POINT0, damage, unitTarget);
        }
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_gluth_decimate::HandleScriptEffect, EFFECT_0, SPELL_EFFECT_SCRIPT_EFFECT);
    }
};

void AddSC_boss_gluth_40()
{
    new boss_gluth_40();
    RegisterSpellScript(spell_gluth_decimate);
}
