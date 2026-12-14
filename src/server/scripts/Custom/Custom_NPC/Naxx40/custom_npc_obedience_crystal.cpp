#include "ScriptMgr.h"
#include "Creature.h"
#include "Player.h"
#include "Chat.h"
#include "ScriptedGossip.h"
#include "Log.h"

namespace
{
    // Spell and entries
    constexpr uint32 SPELL_FORCE_OBEDIENCE = 300349;

    constexpr uint32 NPC_UNDERSTUDY_OLD = 16803;
    constexpr uint32 NPC_UNDERSTUDY_WOTLK = 29941;
    constexpr uint32 NPC_UNDERSTUDY_CUSTOM = 351084;

    // Search range
    constexpr float SEARCH_RADIUS = 60.0f;

    static Creature* FindNearestFreeUnderstudy(Creature* me)
    {
        Creature* best = nullptr;
        float bestDist = SEARCH_RADIUS;

        auto considerList = [&](uint32 entry)
            {
                std::list<Creature*> list;
                me->GetCreatureListWithEntryInGrid(list, entry, SEARCH_RADIUS);
                for (Creature* c : list)
                {
                    if (!c || !c->IsAlive())
                        continue;

                    // Skip if already controlled by Force Obedience
                    if (c->HasAura(SPELL_FORCE_OBEDIENCE))
                        continue;

                    float dist = me->GetDistance(c);
                    if (dist < bestDist)
                    {
                        best = c;
                        bestDist = dist;
                    }
                }
            };

        considerList(NPC_UNDERSTUDY_OLD);
        considerList(NPC_UNDERSTUDY_WOTLK);
        considerList(NPC_UNDERSTUDY_CUSTOM);

        return best;
    }
}

class custom_npc_obedience_crystal : public CreatureScript
{
public:
    custom_npc_obedience_crystal() : CreatureScript("custom_npc_obedience_crystal") {}

    // Right-click on the crystal
    bool OnGossipHello(Player* player, Creature* me) override
    {
        // Find the nearest understudy that is NOT already under Force Obedience
        Creature* target = FindNearestFreeUnderstudy(me);

        if (!target)
        {
            ChatHandler(player->GetSession()).SendSysMessage("All nearby Deathknight Understudies are already controlled.");
            LOG_DEBUG("scripts", "Obedience Crystal: No free Understudy in range near ({}, {}).",
                me->GetPositionX(), me->GetPositionY());
            return true; 
        }

        // PLAYER casts the spell on the Understudy (not the crystal).
        player->CastSpell(target, SPELL_FORCE_OBEDIENCE);

        LOG_INFO("scripts",
            "Obedience Crystal: Player {} cast Force Obedience ({}) on Understudy [{}:{}]",
            player->GetName(), SPELL_FORCE_OBEDIENCE, target->GetEntry(), target->GetGUID().ToString());

        return true; 
    }
};

void AddSC_custom_npc_obedience_crystal()
{
    new custom_npc_obedience_crystal();
}
