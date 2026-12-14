/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "CreatureScript.h"
#include "CellImpl.h"
#include "GridNotifiers.h"
#include "GridNotifiersImpl.h"
#include "Player.h"
#include "ScriptedCreature.h"
#include "SpellScript.h"
#include "SpellScriptLoader.h"
#include "naxxramas.h"
#include "bot_ai.h"
#include "bot_encounter_commands.h"
#include <list>

enum Spells
{
    SPELL_MORTAL_WOUND                  = 25646,
    SPELL_ENRAGE                        = 28371,
    SPELL_DECIMATE                      = 28374,
    SPELL_DECIMATE_DAMAGE               = 28375,
    SPELL_BERSERK                       = 26662,
    SPELL_INFECTED_WOUND                = 29306,
    SPELL_CHOW_SEARCHER                 = 28404
};

enum Events
{
    EVENT_MORTAL_WOUND                  = 1,
    EVENT_ENRAGE                        = 2,
    EVENT_DECIMATE                      = 3,
    EVENT_BERSERK                       = 4,
    EVENT_SUMMON_ZOMBIE                 = 5,
    EVENT_CAN_EAT_ZOMBIE                = 6,
    EVENT_BOT_DIRECTOR                  = 7
};

enum Misc
{
    NPC_ZOMBIE_CHOW                     = 16360
};

enum Emotes
{
    EMOTE_SPOTS_ONE                     = 0,
    EMOTE_DECIMATE                      = 1,
    EMOTE_ENRAGE                        = 2,
    EMOTE_DEVOURS_ALL                   = 3,
    EMOTE_BERSERK                       = 4
};

const Position zombiePos[3] =
{
    {3267.9f, -3172.1f, 297.42f, 0.94f},
    {3253.2f, -3132.3f, 297.42f, 0},
    {3308.3f, -3185.8f, 297.42f, 1.58f}
};

// The first off-tank stages at the middle grate, matching the Naxx40 formation.
static Position const kOfftankSpots[3] =
{
    { 3268.867f, -3170.390f, 297.42f, 0.0f },
    { 3253.200f, -3132.300f, 297.42f, 0.0f },
    { 3308.300f, -3185.800f, 297.42f, 0.0f }
};

class boss_gluth : public CreatureScript
{
public:
    boss_gluth() : CreatureScript("boss_gluth") { }

    CreatureAI* GetAI(Creature* pCreature) const override
    {
        return GetNaxxramasAI<boss_gluthAI>(pCreature);
    }

    struct boss_gluthAI : public BossAI
    {
        explicit boss_gluthAI(Creature* c) : BossAI(c, BOSS_GLUTH)
        {}

        BotEncounterCommands _botCommands;

        void Reset() override
        {
            _botCommands.Release(*me);
            BossAI::Reset();
            me->ApplySpellImmune(SPELL_INFECTED_WOUND, IMMUNITY_ID, SPELL_INFECTED_WOUND, true);
            me->SetReactState(REACT_AGGRESSIVE);
        }

        void JustDied(Unit* killer) override
        {
            _botCommands.Release(*me);
            BossAI::JustDied(killer);
        }

        void MaintainOfftankPositions()
        {
            auto isOfftank = [](Creature const* bot)
            {
                if (!bot || !bot->IsAlive() || !bot->IsNPCBot())
                    return false;

                bot_ai* ai = bot->GetBotAI();
                return ai && !ai->IAmFree() && ai->IsOffTank();
            };

            std::list<Creature*> bots;
            Bcore::CreatureListSearcher searcher(me, bots, isOfftank);
            Cell::VisitObjects(me, searcher, 120.0f);
            bots.sort([](Creature const* left, Creature const* right)
            {
                return left->GetGUID() < right->GetGUID();
            });

            uint8 slot = 0;
            for (Creature* bot : bots)
            {
                if (slot >= 3)
                    break;

                Position destination = kOfftankSpots[slot++];
                bot_ai* ai = bot->GetBotAI();
                if (!bot->IsInWorld() || ai->HasBotCommandState(BOT_COMMAND_INACTION | BOT_COMMAND_FULLSTOP) ||
                    !_botCommands.Capture(bot))
                    continue;

                // Release only the encounter's hold while the bot picks up or kills a chow.
                if (Unit* target = bot->GetVictim(); target && target->IsAlive() &&
                    (target->GetEntry() == NPC_ZOMBIE_CHOW || target->GetEntry() == 30303))
                {
                    if (!_botCommands.HasOriginalCommandState(bot, BOT_COMMAND_STAY))
                    {
                        ai->RemoveBotCommandState(BOT_COMMAND_STAY);
                        _botCommands.Applied(bot);
                    }
                    continue;
                }

                if (!bot->CanFly())
                    bot->UpdateAllowedPositionZ(destination.m_positionX, destination.m_positionY,
                        destination.m_positionZ);
                if (!destination.IsPositionValid() || bot->GetExactDist(destination) > 120.0f)
                    continue;

                destination.SetOrientation(bot->GetAngle(me));
                if (bot->GetExactDist2d(&destination) <= 3.0f)
                {
                    if (bot->isMoving())
                        bot->BotStopMovement();
                    if (!ai->HasBotCommandState(BOT_COMMAND_STAY))
                        ai->SetBotCommandState(BOT_COMMAND_STAY);
                    _botCommands.Applied(bot);
                    continue;
                }

                if (bot->isMoving())
                {
                    Position currentDestination;
                    bot->GetMotionMaster()->GetDestination(currentDestination.m_positionX,
                        currentDestination.m_positionY, currentDestination.m_positionZ);
                    if (currentDestination.GetExactDist2d(&destination) <= 1.0f)
                        continue;
                }

                bot->InterruptNonMeleeSpells(false);
                if (!ai->HasBotCommandState(BOT_COMMAND_STAY))
                    ai->SetBotCommandState(BOT_COMMAND_STAY);
                ai->BotMovement(BOT_MOVE_POINT, &destination, nullptr, true);
                _botCommands.Applied(bot);
            }
        }

        void MoveInLineOfSight(Unit* who) override
        {
            if (!me->GetVictim() || me->GetVictim()->GetEntry() != NPC_ZOMBIE_CHOW)
            {
                if (who->GetEntry() == NPC_ZOMBIE_CHOW && me->IsWithinDistInMap(who, 6.5f))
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

        void JustEngagedWith(Unit* who) override
        {
            BossAI::JustEngagedWith(who);
            me->SetInCombatWithZone();
            MaintainOfftankPositions();
            events.ScheduleEvent(EVENT_BOT_DIRECTOR, 2s);
            events.ScheduleEvent(EVENT_MORTAL_WOUND, 10s);
            events.ScheduleEvent(EVENT_ENRAGE, 22s);
            events.ScheduleEvent(EVENT_DECIMATE, RAID_MODE(110s, 90s));
            events.ScheduleEvent(EVENT_BERSERK, 6min);
            events.ScheduleEvent(EVENT_SUMMON_ZOMBIE, 10s);
            events.ScheduleEvent(EVENT_CAN_EAT_ZOMBIE, 1s);
        }

        void JustSummoned(Creature* summon) override
        {
            if (summon->GetEntry() == NPC_ZOMBIE_CHOW)
            {
                summon->AI()->AttackStart(me);
            }
            summons.Summon(summon);
        }

        void SummonedCreatureDies(Creature* cr, Unit*) override { summons.Despawn(cr); }

        void KilledUnit(Unit* who) override
        {
            if (me->IsAlive() && who->GetEntry() == NPC_ZOMBIE_CHOW)
                me->ModifyHealth(int32(me->GetMaxHealth() * 0.05f));

            if (who->IsPlayer())
                instance->StorePersistentData(PERSISTENT_DATA_IMMORTAL_FAIL, 1);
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
                case EVENT_BOT_DIRECTOR:
                    MaintainOfftankPositions();
                    events.Repeat(2s);
                    break;
                case EVENT_BERSERK:
                    me->CastSpell(me, SPELL_BERSERK, true);
                    break;
                case EVENT_ENRAGE:
                    Talk(EMOTE_ENRAGE);
                    me->CastSpell(me, SPELL_ENRAGE, true);
                    events.Repeat(22s);
                    break;
                case EVENT_MORTAL_WOUND:
                    me->CastSpell(me->GetVictim(), SPELL_MORTAL_WOUND, false);
                    events.Repeat(10s);
                    break;
                case EVENT_DECIMATE:
                    Talk(EMOTE_DECIMATE);
                    me->CastSpell(me, SPELL_DECIMATE, false);
                    events.Repeat(RAID_MODE(110s, 90s));
                    break;
                case EVENT_SUMMON_ZOMBIE:
                    {
                        uint8 rand = urand(0, 2);
                        for (int32 i = 0; i < RAID_MODE(1, 2); ++i)
                        {
                            // In 10 man raid, normal mode - should spawn only from mid gate
                            // \1 |0 /2 pos
                            // In 25 man raid - should spawn from all 3 gates
                            if (me->GetMap()->GetDifficulty() == RAID_DIFFICULTY_10MAN_NORMAL)
                            {
                                me->SummonCreature(NPC_ZOMBIE_CHOW, zombiePos[0]);
                            }
                            else
                            {
                                me->SummonCreature(NPC_ZOMBIE_CHOW, zombiePos[urand(0, 2)]);
                            }
                            (rand == 2 ? rand = 0 : rand++);
                        }
                        events.Repeat(10s);
                        break;
                    }
                case EVENT_CAN_EAT_ZOMBIE:
                    events.Repeat(1s);
                    if (me->GetVictim()->GetEntry() == NPC_ZOMBIE_CHOW && me->IsWithinMeleeRange(me->GetVictim()))
                    {
                        me->CastCustomSpell(SPELL_CHOW_SEARCHER, SPELLVALUE_RADIUS_MOD, 20000, me, true);
                        Talk(EMOTE_DEVOURS_ALL);
                        return; // leave it to skip DoMeleeAttackIfReady
                    }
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

            GetCaster()->CastSpell(unitTarget, SPELL_DECIMATE_DAMAGE, true);
        }
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_gluth_decimate::HandleScriptEffect, EFFECT_0, SPELL_EFFECT_SCRIPT_EFFECT);
    }
};

// 28375 - Decimate
class spell_gluth_decimate_damage : public SpellScript
{
    PrepareSpellScript(spell_gluth_decimate_damage)

    void HandleDamage(SpellEffIndex /*effIndex*/)
    {
        Unit* target = GetHitUnit();
        if (!target)
            return;

        int32 targetHealth = int32(target->GetHealth());
        int32 fivePctHealth = int32(target->CountPctFromMaxHealth(5));

        // Damage needed to leave the target at exactly 5%
        int32 damage = targetHealth - fivePctHealth;

        if (damage <= 0)
            damage = 0;

        SetHitDamage(damage);
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_gluth_decimate_damage::HandleDamage, EFFECT_0, SPELL_EFFECT_SCHOOL_DAMAGE);
    }
};

void AddSC_boss_gluth()
{
    new boss_gluth();
    RegisterSpellScript(spell_gluth_decimate);
    RegisterSpellScript(spell_gluth_decimate_damage);
}
