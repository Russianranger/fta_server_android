/*
 * Spell Shade - Karazhan
 * NPC: 16525
 *
 * Handles:
 * - Periodic out-of-combat phasing using spell 29921
 * - Removing phasing immediately on combat
 * - Fireball / Frostbolt / Shadow Bolt combat casting
 */

#include "ScriptMgr.h"
#include "ScriptedCreature.h"

#include <chrono>

using namespace std::chrono_literals;

enum SpellShadeSpells
{
    SPELL_PHASING_INVISIBILITY = 29921,

    SPELL_FIREBALL = 29925,
    SPELL_FROSTBOLT = 29926,
    SPELL_SHADOW_BOLT = 29927
};

enum SpellShadeEvents
{
    EVENT_PHASE_OUT = 1,
    EVENT_PHASE_IN,
    EVENT_FIREBALL,
    EVENT_FROSTBOLT,
    EVENT_SHADOW_BOLT
};

class npc_spell_shade : public CreatureScript
{
public:
    npc_spell_shade() : CreatureScript("npc_spell_shade") {}

    struct npc_spell_shadeAI : public ScriptedAI
    {
        npc_spell_shadeAI(Creature* creature) : ScriptedAI(creature) {}

        EventMap _events;

        void ScheduleEvent(uint32 eventId, uint32 minMs, uint32 maxMs)
        {
            _events.ScheduleEvent(eventId, std::chrono::milliseconds(urand(minMs, maxMs)));
        }

        void Reset() override
        {
            _events.Reset();

            RemovePhasing();

            // Start visible, then fade out after a short randomized delay.
            ScheduleEvent(EVENT_PHASE_OUT, 3000, 7000);
        }

        void JustReachedHome() override
        {
            _events.Reset();

            RemovePhasing();

            // Resume out-of-combat phasing after evading.
            ScheduleEvent(EVENT_PHASE_OUT, 3000, 7000);
        }

        void JustEngagedWith(Unit* /*who*/) override
        {
            _events.Reset();

            RemovePhasing();

            ScheduleEvent(EVENT_FROSTBOLT, 9000, 12000);
            ScheduleEvent(EVENT_SHADOW_BOLT, 15000, 20000);
            ScheduleEvent(EVENT_FIREBALL, 20000, 22000);
        }

        void JustDied(Unit* /*killer*/) override
        {
            _events.Reset();
            RemovePhasing();
        }

        void RemovePhasing()
        {
            me->RemoveAurasDueToSpell(SPELL_PHASING_INVISIBILITY);
        }

        void ApplyPhasing()
        {
            if (!me->HasAura(SPELL_PHASING_INVISIBILITY))
                DoCastSelf(SPELL_PHASING_INVISIBILITY, true);
        }

        void TryCastVictim(uint32 spellId, uint8 chance)
        {
            if (!me->GetVictim())
                return;

            if (urand(1, 100) > chance)
                return;

            DoCastVictim(spellId);
        }

        void UpdateOutOfCombatAI(uint32 diff)
        {
            _events.Update(diff);

            while (uint32 eventId = _events.ExecuteEvent())
            {
                switch (eventId)
                {
                case EVENT_PHASE_OUT:
                {
                    if (!me->IsAlive() || me->IsInCombat())
                        return;

                    ApplyPhasing();

                    // Stay phased for a bit, then reappear.
                    ScheduleEvent(EVENT_PHASE_IN, 5000, 9000);
                    break;
                }
                case EVENT_PHASE_IN:
                {
                    if (!me->IsAlive() || me->IsInCombat())
                        return;

                    RemovePhasing();

                    // Stay visible for a bit, then vanish again.
                    ScheduleEvent(EVENT_PHASE_OUT, 5000, 10000);
                    break;
                }
                default:
                    break;
                }
            }
        }

        void UpdateCombatAI(uint32 diff)
        {
            _events.Update(diff);

            if (me->HasUnitState(UNIT_STATE_CASTING))
                return;

            while (uint32 eventId = _events.ExecuteEvent())
            {
                switch (eventId)
                {
                case EVENT_FROSTBOLT:
                    TryCastVictim(SPELL_FROSTBOLT, 75);
                    ScheduleEvent(EVENT_FROSTBOLT, 9000, 12000);
                    return;

                case EVENT_SHADOW_BOLT:
                    TryCastVictim(SPELL_SHADOW_BOLT, 80);
                    ScheduleEvent(EVENT_SHADOW_BOLT, 15000, 20000);
                    return;

                case EVENT_FIREBALL:
                    TryCastVictim(SPELL_FIREBALL, 75);
                    ScheduleEvent(EVENT_FIREBALL, 20000, 22000);
                    return;

                default:
                    break;
                }
            }

            DoMeleeAttackIfReady();
        }

        void UpdateAI(uint32 diff) override
        {
            if (!UpdateVictim())
            {
                UpdateOutOfCombatAI(diff);
                return;
            }

            UpdateCombatAI(diff);
        }
    };

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new npc_spell_shadeAI(creature);
    }
};

void AddSC_custom_karazhan()
{
    new npc_spell_shade();
}
