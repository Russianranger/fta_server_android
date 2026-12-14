#include "ScriptMgr.h"
#include "ScriptedCreature.h"
#include "SharedDefines.h"

class franclorn_forgewright : public CreatureScript
{
public:
    franclorn_forgewright() : CreatureScript("franclorn_forgewright") {}

    struct franclorn_forgewrightAI : public ScriptedAI
    {
        franclorn_forgewrightAI(Creature* creature) : ScriptedAI(creature)
        {
            ApplyBRDVisibility();
        }

        void Reset() override
        {
            ApplyBRDVisibility();
        }

    private:
        void ApplyBRDVisibility()
        {
            if (me->GetMapId() != 230)
                return;

            /*
             * CREATURE_FLAG_EXTRA_GHOST_VISIBILITY normally causes Creature::Create
             * to set both of these fields to GHOST_VISIBILITY_GHOST.
             *
             * Override only this spawned creature so living players can see it.
             * This is the runtime equivalent of removing 0x400 from flags_extra
             * for the BRD copy while leaving the shared creature_template alone.
             */
            me->m_serverSideVisibility.SetValue(
                SERVERSIDE_VISIBILITY_GHOST,
                GHOST_VISIBILITY_ALIVE);

            me->m_serverSideVisibilityDetect.SetValue(
                SERVERSIDE_VISIBILITY_GHOST,
                GHOST_VISIBILITY_ALIVE);

            // Force nearby clients to immediately reevaluate visibility.
            me->UpdateObjectVisibility();
        }
    };

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new franclorn_forgewrightAI(creature);
    }
};

void AddSC_Misc_NPC()
{
    new franclorn_forgewright();
}
