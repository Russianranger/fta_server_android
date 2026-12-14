/*
 * npcbot_auto_hide_on_logout.cpp
 *
 * Dumb safety script:
 * If a player begins logging out while owning NPCBots, automatically hides the bots first.
 *
 * Purpose:
 * Avoid logout-time crashes where NPCBots / bot pets keep updating auras or hostility checks
 * while their owner Player object is already entering logout teardown.
 */

#include "ScriptMgr.h"
#include "Player.h"
#include "WorldSession.h"
#include "botmgr.h"
#include "Log.h"

namespace
{
    // Set this true if you want players to see a chat message when the script hides their bots.
    constexpr bool ANNOUNCE_TO_PLAYER = false;

    void AutoHideNpcBotsForLogout(Player* player, char const* reason, bool finalLogout)
    {
        if (!player)
            return;

        if (!player->HaveBot())
            return;

        BotMgr* botMgr = player->GetBotMgr();
        if (!botMgr)
            return;

        if (!botMgr->GetBotsHidden())
        {
            botMgr->SetBotsHidden(true);

            LOG_INFO("server.loading", "AutoHideNpcBotsForLogout: hid NPCBots for player '{}' ({}) before logout. Reason: {}",
                player->GetName(),
                player->GetGUID().ToString(),
                reason ? reason : "unknown");

            if constexpr (ANNOUNCE_TO_PLAYER)
            {
                if (WorldSession* session = player->GetSession())
                    ChatHandler(session).SendSysMessage("Your NPCBots were automatically hidden before logout.");
            }
        }
    }
}

class npcbot_auto_hide_on_logout : public PlayerScript
{
public:
    npcbot_auto_hide_on_logout() : PlayerScript("npcbot_auto_hide_on_logout") {}

    void OnPlayerUpdate(Player* player, uint32 /*diff*/) override
    {
        if (!player)
            return;

        WorldSession* session = player->GetSession();
        if (!session)
            return;

        if (!session->isLogingOut())
            return;

        AutoHideNpcBotsForLogout(player, "logout countdown/update", false);
    }

    void OnPlayerLogout(Player* player) override
    {
        AutoHideNpcBotsForLogout(player, "final logout hook", true);
    }
};

void AddSC_npcbot_auto_hide_on_logout()
{
//    new npcbot_auto_hide_on_logout();
}
