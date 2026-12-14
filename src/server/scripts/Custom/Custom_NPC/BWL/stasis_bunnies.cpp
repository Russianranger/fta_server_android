#include "ScriptMgr.h"
#include "ScriptedCreature.h"
#include "ObjectAccessor.h"
#include "SpellMgr.h"
#include "Creature.h"
#include "Unit.h"
#include "Log.h"
#include "Containers.h"

namespace
{
    static constexpr uint32 SPELL_STASIS_ID = 300334;
    static constexpr uint32 BROODLORD_ENTRY = 12017;
    static constexpr float  SCAN_RADIUS = 220.0f;

    static constexpr uint32 AFFECTED_ENTRIES[] =
    {
        11981, 11983, 12457, 12459, 12460, 12461, 13996, 14601, 14401
    };

    enum BunnyEvents : uint32
    {
        EVENT_CAST_STASIS = 1,
        EVENT_CHECK_BROODLORD = 2,
    };

    inline void CastOnNearbyTargets(Creature* caster)
    {
        for (uint32 entry : AFFECTED_ENTRIES)
        {
            std::list<Creature*> list;
            GetCreatureListWithEntryInGrid(list, caster, entry, SCAN_RADIUS);
            for (Creature* tgt : list)
            {
                if (!tgt || !tgt->IsAlive() || tgt->GetMapId() != caster->GetMapId())
                    continue;

                caster->CastSpell(tgt, SPELL_STASIS_ID, /*triggered*/ true);
            }
        }
    }

    inline bool IsAnyAliveBroodlordNearby(Creature* who)
    {
        std::list<Creature*> list;
        GetCreatureListWithEntryInGrid(list, who, BROODLORD_ENTRY, SCAN_RADIUS);
        for (Creature* c : list)
            if (c && c->IsAlive() && c->GetMapId() == who->GetMapId())
                return true;
        return false;
    }
}

class invisible_stasis_bunny : public CreatureScript
{
public:
    invisible_stasis_bunny() : CreatureScript("invisible_stasis_bunny") {}

    struct invisible_stasis_bunnyAI : public ScriptedAI
    {
        explicit invisible_stasis_bunnyAI(Creature* creature) : ScriptedAI(creature) {}

        void Reset() override
        {
            _events.Reset();

            // Use chrono durations (milliseconds/seconds) instead of integer math.
            _events.ScheduleEvent(EVENT_CAST_STASIS, 10s);
            _events.ScheduleEvent(EVENT_CHECK_BROODLORD, 5s);

            if (!sSpellMgr->GetSpellInfo(SPELL_STASIS_ID))
                LOG_ERROR("scripts", "invisible_stasis_bunny: Spell {} missing; check your DB/DBC.", SPELL_STASIS_ID);
        }

        void UpdateAI(uint32 diff) override
        {
            _events.Update(diff);

            while (uint32 eventId = _events.ExecuteEvent())
            {
                switch (eventId)
                {
                case EVENT_CAST_STASIS:
                    CastOnNearbyTargets(me);
                    _events.ScheduleEvent(EVENT_CAST_STASIS, 10s);
                    break;

                case EVENT_CHECK_BROODLORD:
                    if (!IsAnyAliveBroodlordNearby(me))
                    {
                        LOG_INFO("scripts", "invisible_stasis_bunny [{}]: No alive Broodlord nearby; despawning.",
                            me->GetGUID().ToString());
                        // DespawnOrUnsummon takes chrono durations now.
                        me->DespawnOrUnsummon(1s);
                        return;
                    }
                    _events.ScheduleEvent(EVENT_CHECK_BROODLORD, 5s);
                    break;

                default:
                    break;
                }
            }
        }

    private:
        EventMap _events;
    };

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new invisible_stasis_bunnyAI(creature);
    }
};

void AddSC_invisible_stasis_bunny()
{
    new invisible_stasis_bunny();
}
