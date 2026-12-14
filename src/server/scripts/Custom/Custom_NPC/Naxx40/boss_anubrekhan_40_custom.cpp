/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU Affero General Public License as published by the
 * Free Software Foundation; either version 3 of the License, or (at your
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
#include "ScriptedCreature.h"
#include "../../modules/mod-individual-progression/src/naxx40Scripts/naxxramas.h"
enum Says
{
    SAY_AGGRO = 0,
    SAY_GREET = 1,
    SAY_SLAY = 2,
    EMOTE_LOCUST = 3
};

enum GuardSays
{
    EMOTE_SPAWN = 1,
    EMOTE_SCARAB = 2
};

enum Spells
{
    SPELL_IMPALE_10 = 28783,
    SPELL_IMPALE_25 = 56090,
    SPELL_LOCUST_SWARM_10 = 28785,
    SPELL_LOCUST_SWARM_25 = 54021,
    // SPELL_SUMMON_CORPSE_SCRABS_5    = 29105,
    // SPELL_SUMMON_CORPSE_SCRABS_10   = 28864,
    SPELL_BERSERK = 26662
};

enum Misc
{
    // NPC_CORPSE_SCARAB               = 16698,
    // NPC_CRYPT_GUARD                 = 16573,

    ACHIEV_TIMED_START_EVENT = 9891
};

class boss_anubrekhan_40 : public CreatureScript
{
public:
    boss_anubrekhan_40() : CreatureScript("boss_anubrekhan_40") {}

    CreatureAI* GetAI(Creature* pCreature) const override
    {
        return GetNaxxramasAI<boss_anubrekhan_40AI>(pCreature);
    }

    struct boss_anubrekhan_40AI : public BossAI
    {
        boss_anubrekhan_40AI(Creature* c) : BossAI(c, BOSS_ANUB)
        {
            sayGreet = false;
        }

        void SummonCryptGuards()
        {
            // if (Is25ManRaid())
            {
                me->SummonCreature(NPC_CRYPT_GUARD_40, 3299.732f, -3502.489f, 287.077f, 2.378f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 60000);
                me->SummonCreature(NPC_CRYPT_GUARD_40, 3299.086f, -3450.929f, 287.077f, 3.999f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 60000);
            }
        }

        void Reset() override
        {
            BossAI::Reset();
            SummonCryptGuards();
            me->m_Events.KillAllEvents(false);
        }

        void JustSummoned(Creature* cr) override
        {
            if (me->IsInCombat())
            {
                cr->SetInCombatWithZone();
                if (cr->GetEntry() == NPC_CRYPT_GUARD_40)
                    cr->AI()->Talk(EMOTE_SPAWN, me);
            }
            summons.Summon(cr);
        }

        void SummonedCreatureDies(Creature* cr, Unit*) override
        {
            if (cr->GetEntry() == NPC_CRYPT_GUARD_40)
            {
                cr->CastSpell(cr, SPELL_SUMMON_CORPSE_SCRABS_10, true, nullptr, nullptr, me->GetGUID());
                cr->AI()->Talk(EMOTE_SCARAB);
            }
        }

        /* void JustDied(Unit*  killer) override
        {
            BossAI::JustDied(killer);
            instance->DoStartTimedAchievement(ACHIEVEMENT_TIMED_TYPE_EVENT, ACHIEV_TIMED_START_EVENT);
        } */

        void KilledUnit(Unit* victim) override
        {
            if (!victim->IsPlayer())
                return;

            Talk(SAY_SLAY);
            victim->CastSpell(victim, SPELL_SUMMON_CORPSE_SCRABS_5, true, nullptr, nullptr, me->GetGUID());
            instance->StorePersistentData(PERSISTENT_DATA_IMMORTAL_FAIL, 1);
        }

        void JustEngagedWith(Unit* who) override
        {
            BossAI::JustEngagedWith(who);
            me->CallForHelp(30.0f);
            Talk(SAY_AGGRO);

            if (!summons.HasEntry(NPC_CRYPT_GUARD_40))
                SummonCryptGuards();
            if (!Is25ManRaid())
            {
                me->m_Events.AddEventAtOffset([&]
                    {
                        me->SummonCreature(NPC_CRYPT_GUARD_40, 3331.217f, -3476.607f, 287.074f, 3.269f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 60000);
                    }, Milliseconds(urand(15000, 20000)));
            }

            ScheduleTimedEvent(15s, [&] {
                int32 bp1 = 3937;
                int32 bp2 = 299;
                if (Unit* target = SelectTarget(SelectTargetMethod::Random, 0, 0.0f, true, true))
                    me->CastCustomSpell(target, 28783, 0, &bp1, &bp2, false, nullptr, nullptr, ObjectGuid::Empty);
                }, 20s);

            ScheduleTimedEvent(70s, 2min, [&] {
                Talk(EMOTE_LOCUST);
                DoCastSelf(RAID_MODE(SPELL_LOCUST_SWARM_10, SPELL_LOCUST_SWARM_25, SPELL_LOCUST_SWARM_10, SPELL_LOCUST_SWARM_25));

                me->m_Events.AddEventAtOffset([&]
                    {
                        me->SummonCreature(NPC_CRYPT_GUARD_40, 3331.217f, -3476.607f, 287.074f, 3.269f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 60000);
                    }, 3s);

                }, 90s);

            me->m_Events.AddEventAtOffset([&]
                {
                    DoCastSelf(SPELL_BERSERK, true);
                }, 10min);
        }

        void MoveInLineOfSight(Unit* who) override
        {
            if (!sayGreet && who->IsPlayer())
            {
                Talk(SAY_GREET);
                sayGreet = true;
            }
            ScriptedAI::MoveInLineOfSight(who);
        }

    private:
        bool sayGreet;
    };
};

namespace CryptGuard40
{
    // Entries
    constexpr uint32 ENTRY_CRYPT_GUARD = 351082;        // this script's entry (and "other" guards to pull)
    constexpr uint32 ENTRY_ANUB_OTHER = 351009;

    // Spells
    constexpr uint32 SPELL_CLEAVE = 19632;
    constexpr uint32 SPELL_ACID_SPIT = 28969;
    constexpr uint32 SPELL_FRENZY = 8269;

    // Events
    enum Events : uint32
    {
        EVENT_NONE = 0,
        EVENT_ROTATE_CLEAVE,
        EVENT_ROTATE_ACID,
        EVENT_CHECK_ANUB,
        EVENT_FRENZY_EMOTE_GUARD // internal debounce after frenzy fires
    };

    inline bool IsAnubEntry(uint32 entry)
    {
        switch (entry)
        {
        case ENTRY_ANUB_OTHER:
            return true;
        default:
            return false;
        }
    }
}

struct crypt_guard_40 : public ScriptedAI
{
    explicit crypt_guard_40(Creature* c) : ScriptedAI(c) {}

    EventMap events;
    bool frenzyDone = false;

    Creature* FindNearestAnub(float range = 120.0f)
    {
        std::list<Creature*> list;
        me->GetCreatureListWithEntryInGrid(list, CryptGuard40::ENTRY_ANUB_OTHER, range);

        Creature* best = nullptr;
        float bestDist = std::numeric_limits<float>::max();

        for (Creature* c : list)
        {
            if (!c || !c->IsAlive())
                continue;

            float d = me->GetExactDist2d(c);
            if (d < bestDist)
            {
                best = c;
                bestDist = d;
            }
        }
        return best;
    }

    void PullAnubAndGuardsIntoCombat(Unit* target)
    {
        // Pull Anub if nearby
        if (Creature* anub = FindNearestAnub(150.0f))
        {
            if (!anub->IsInCombat())
                anub->SetInCombatWithZone();

            if (target && anub->IsAlive())
                anub->AI()->AttackStart(target);
        }

        // Pull sibling Crypt Guards
        std::list<Creature*> guards;
        me->GetCreatureListWithEntryInGrid(guards, CryptGuard40::ENTRY_CRYPT_GUARD, 150.0f);
        for (Creature* g : guards)
        {
            if (!g || g == me || !g->IsAlive())
                continue;

            if (!g->IsInCombat())
                g->SetInCombatWithZone();

            if (target)
                g->AI()->AttackStart(target);
        }
    }

    void Reset() override
    {
        events.Reset();
        frenzyDone = false;

        // Rotation scheduling
        events.ScheduleEvent(CryptGuard40::EVENT_ROTATE_ACID, 400ms); // initial fast spit
        events.ScheduleEvent(CryptGuard40::EVENT_ROTATE_CLEAVE, 3s);  // small opener delay

        // Environment checks
        events.ScheduleEvent(CryptGuard40::EVENT_CHECK_ANUB, 1s);

        LOG_DEBUG("scripts", "crypt_guard_40 [{}] Reset.", me->GetGUID().ToString().c_str());
    }

    void JustEngagedWith(Unit* who) override
    {
        ScriptedAI::JustEngagedWith(who);
        me->SetInCombatWithZone(); // wake nearby trash consistently (zone flag)
        PullAnubAndGuardsIntoCombat(who);
    }

    void EnterEvadeMode(EvadeReason /*why*/) override
    {
        ScriptedAI::EnterEvadeMode();
        events.Reset();
    }

    void UpdateAI(uint32 diff) override
    {
        if (!UpdateVictim())
        {
            // Even if idle, continue checking for Anub’s combat so we can hop in mid-fight.
            events.Update(diff);
            while (uint32 eId = events.ExecuteEvent())
            {
                if (eId == CryptGuard40::EVENT_CHECK_ANUB)
                {
                    TickCheckAnub();
                    events.Repeat(1s);
                }
            }
            return;
        }

        // Health-triggered Frenzy (once)
        if (!frenzyDone && HealthBelowPct(30))
        {
            me->CastSpell(me, CryptGuard40::SPELL_FRENZY, true);

            me->TextEmote(fmt::format("{} goes into a frenzy!", me->GetName()));

            frenzyDone = true;
            events.ScheduleEvent(CryptGuard40::EVENT_FRENZY_EMOTE_GUARD, 500ms);
        }

        events.Update(diff);

        // Don’t try to cast while already casting (avoids queue collisions)
        if (me->HasUnitState(UNIT_STATE_CASTING))
            return;

        while (uint32 eId = events.ExecuteEvent())
        {
            switch (eId)
            {
            case CryptGuard40::EVENT_ROTATE_CLEAVE:
            {
                if (Unit* target = me->GetVictim())
                    me->CastSpell(target, CryptGuard40::SPELL_CLEAVE, false);

                events.Repeat(7s);
                break;
            }
            case CryptGuard40::EVENT_ROTATE_ACID:
            {
                if (Unit* target = SelectTarget(SelectTargetMethod::Random, 0, 40.0f, true))
                    me->CastSpell(target, CryptGuard40::SPELL_ACID_SPIT, false);
                else if (Unit* v = me->GetVictim())
                    me->CastSpell(v, CryptGuard40::SPELL_ACID_SPIT, false);

                events.Repeat(4s, 7s);
                break;
            }
            case CryptGuard40::EVENT_CHECK_ANUB:
            {
                TickCheckAnub();
                events.Repeat(1s);
                break;
            }
            case CryptGuard40::EVENT_FRENZY_EMOTE_GUARD:
            {
                break;
            }
            default:
                break;
            }
        }

        DoMeleeAttackIfReady();
    }

    // If Anub is fighting and we aren't, jump in.
    void TickCheckAnub()
    {
        if (me->IsInCombat())
            return;

        if (Creature* anub = FindNearestAnub(150.0f))
        {
            if (anub->IsInCombat())
            {
                me->SetInCombatWithZone();
                // Attack Anub’s current target if possible; else just aggro.
                if (Unit* tgt = anub->GetVictim())
                    AttackStart(tgt);

                LOG_INFO("scripts", "crypt_guard_40 [{}] auto-engaging due to Anub in combat.",
                    me->GetGUID().ToString().c_str());
            }
        }
    }
};

void AddSC_boss_custom_anubrekhan_40()
{
    new boss_anubrekhan_40();
    RegisterCreatureAI(crypt_guard_40);

}
