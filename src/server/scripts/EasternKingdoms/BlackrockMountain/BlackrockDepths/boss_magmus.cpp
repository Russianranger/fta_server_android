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
#include "ScriptedCreature.h"
#include "blackrock_depths.h"

enum Spells
{
    SPELL_FIERYBURST                                       = 15668,
    SPELL_WARSTOMP                                         = 15593
};

struct boss_magmus : public BossAI
{
    boss_magmus(Creature* creature) : BossAI(creature, TYPE_IRON_HALL) {}

    void JustEngagedWith(Unit* /*who*/) override
    {
        if (instance)
            instance->SetData(TYPE_IRON_HALL, IN_PROGRESS);

        _JustEngagedWith();

        if (instance)
        {
            instance->HandleGameObject(instance->GetGuidData(DATA_GOLEM_DOOR_N), false);
            instance->HandleGameObject(instance->GetGuidData(DATA_GOLEM_DOOR_S), false);
        }

        events.ScheduleEvent(SPELL_WARSTOMP, 8s, 12s);
        events.ScheduleEvent(SPELL_FIERYBURST, 4s, 8s);
    }

    void JustDied(Unit* /*killer*/) override
    {
        if (instance)
        {
            instance->HandleGameObject(instance->GetGuidData(DATA_GOLEM_DOOR_N), true);
            instance->HandleGameObject(instance->GetGuidData(DATA_GOLEM_DOOR_S), true);
        }
    }

    void Reset() override
    {
        if (!instance)
            return;

        // Open or close the bossroom doors depending on the previous event state.
        if (instance->GetData(TYPE_LYCEUM) == DONE)
        {
            // Previous event completed: open the doors so players can leave the boss room.
            instance->HandleGameObject(instance->GetGuidData(DATA_GOLEM_DOOR_N), true);
            instance->HandleGameObject(instance->GetGuidData(DATA_GOLEM_DOOR_S), true);
        }
        else
        {
            // Previous event not completed: keep the doors closed.
            instance->HandleGameObject(instance->GetGuidData(DATA_GOLEM_DOOR_N), false);
            instance->HandleGameObject(instance->GetGuidData(DATA_GOLEM_DOOR_S), false);
        }
    }

    void UpdateAI(uint32 diff) override
    {
        //Return since we have no target
        if (!UpdateVictim())
            return;

        events.Update(diff);

        while (uint32 eventId = events.ExecuteEvent())
        {
            switch (eventId)
            {
            case SPELL_WARSTOMP:
                DoCastVictim(SPELL_WARSTOMP);
                events.ScheduleEvent(SPELL_WARSTOMP, 8s, 12s);
                break;
            case SPELL_FIERYBURST:
                DoCastVictim(SPELL_FIERYBURST);
                events.ScheduleEvent(SPELL_FIERYBURST, 4s, 8s);
                break;
            default:
                break;
            }
        }

        DoMeleeAttackIfReady();
    }
};

void AddSC_boss_magmus()
{
    RegisterBlackrockDepthsCreatureAI(boss_magmus);
}
