/*
 * Custom commands:
 *   .npcbot unbindnonparty
 *       Unbinds all owned npcbots that are NOT in the player's current party (group).
 *
 *   .npcbot rebindall
 *       Option A-style behaviour:
 *
 *       Re-binds all of the player's OWNED npcbots that are currently not attached
 *       to the player's BotMgr, based on DB ownership (BotDataMgr::GetNPCBotGuidsByOwner).
 *
 */

#include "bot_ai.h"
#include "botmgr.h"
#include "botdatamgr.h"
#include "Chat.h"
#include "Creature.h"
#include "Group.h"
#include "Log.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "World.h"
#include "WorldSession.h"

#include <vector>

using namespace Bcore::ChatCommands;

namespace
{
    // -------------------------------------------------------------------------
    // Helpers
    // -------------------------------------------------------------------------

    // Safe helper to fetch the owning player.
    static Player* GetActivePlayer(ChatHandler* handler)
    {
        if (!handler)
            return nullptr;

        if (WorldSession* session = handler->GetSession())
            return session->GetPlayer();

        return nullptr;
    }

    // -------------------------------------------------------------------------
    // .npcbot unbindnonparty
    //
    // Unbind all bots currently controlled by the player but NOT in the same
    // party. This operates only on the player's current BotMgr::_bots map.
    // -------------------------------------------------------------------------
    static bool HandleNpcBotUnbindNonPartyCommand(ChatHandler* handler)
    {
        Player* owner = GetActivePlayer(handler);
        if (!owner)
            return false;

        // Global guard: do not touch bot structures while they are still loading.
        if (!BotDataMgr::AllBotsLoaded())
        {
            handler->SendSysMessage(".npcbot unbindnonparty");
            handler->SendSysMessage("NpcBots are still initializing after login. Please try again in a moment.");
            handler->SetSentErrorMessage(true);
            return false;
        }

        BotMgr* mgr = owner->GetBotMgr();
        // Player can have npcbots in DB while BotMgr/_bots are not yet created.
        if (!mgr || !mgr->HaveBot())
        {
            handler->SendSysMessage(".npcbot unbindnonparty");
            handler->SendSysMessage("You do not have any active npcbots in the world.");
            handler->SetSentErrorMessage(true);
            return false;
        }

        Group* ownerGroup = owner->GetGroup();

        BotMap const* map = mgr->GetBotMap();
        if (!map || map->empty())
        {
            handler->SendSysMessage("You do not have any active npcbots in the world.");
            handler->SetSentErrorMessage(true);
            return false;
        }

        // IMPORTANT:
        // Do NOT modify BotMgr::_bots while iterating it directly.
        // We first collect the GUIDs to unbind, then perform the unbinds
        // in a separate pass so that any internal erases / cleanups
        // inside BotMgr::UnbindBot() cannot invalidate iterators here.
        std::vector<ObjectGuid> toUnbind;
        toUnbind.reserve(map->size());

        for (BotMap::const_iterator it = map->begin(); it != map->end(); ++it)
        {
            Creature* bot = it->second;
            if (!bot)
                continue;

            // Only touch fully in-world creatures; a half-loaded or being-removed
            // bot is not a good candidate here.
            if (!bot->IsInWorld())
                continue;

            // Only care about actual NPCBots.
            if (!bot->IsNPCBot())
                continue;

            // Cache AI pointer first, and never call through it if null.
            bot_ai* ai = bot->GetBotAI();
            if (!ai)
                continue;

            // Temporary bots (BG helpers, DF helpers, etc.) should be ignored.
            if (ai->IsTempBot())
                continue;

            Group* botGroup = bot->GetBotGroup();
            if (ownerGroup && botGroup == ownerGroup)
                continue; // Bot is already in the same group; do not unbind.

            // Only unbind if the bot is not already in "unbound" state.
            if (!ai->HasBotCommandState(BOT_COMMAND_UNBIND))
                toUnbind.push_back(bot->GetGUID());
        }

        if (toUnbind.empty())
        {
            handler->SendSysMessage("No eligible npcbots to unbind (all of your bots are in your party or already unbound).");
            handler->SetSentErrorMessage(true);
            return false;
        }

        uint32 count = 0;
        for (ObjectGuid const& guid : toUnbind)
        {
            // Re-validate the bot pointer – something could have changed
            // between the initial scan and this action.
            Creature* bot = mgr->GetBot(guid);
            if (!bot)
                continue;

            if (!bot->IsInWorld())
                continue;

            bot_ai* ai = bot->GetBotAI();
            if (!ai)
                continue;

            if (ai->IsTempBot())
                continue;

            // If the bot somehow became "unbound" between the scan and now, skip it.
            if (ai->HasBotCommandState(BOT_COMMAND_UNBIND))
                continue;

            mgr->UnbindBot(guid);
            ++count;
        }

        if (count == 0)
        {
            handler->SendSysMessage("No eligible npcbots to unbind (all of your bots are in your party or already unbound).");
            handler->SetSentErrorMessage(true);
            return false;
        }

        handler->PSendSysMessage("Successfully unbound {} bot(s) that were not in your party.", count);
        return true;
    }

    // -------------------------------------------------------------------------
    // .npcbot rebindall
    //
    // Option A-style behaviour:
    //   - Operates from DB ownership via BotDataMgr::GetNPCBotGuidsByOwner.
    //   - Does NOT require BOT_COMMAND_UNBIND. Any DB-owned npcbot that:
    //       * has a live Creature registered in BotDataMgr (FindBot != nullptr),
    //       * is not already in this player's BotMgr, and
    //       * is not temp / helper, and still belongs to this owner in DB,
    //     is considered eligible and will be passed to BotMgr::RebindBot().
    //
    // CHANGE FOR HIDE/RESOURCE MODES:
    //   Bots that are temporarily out-of-world (IsInWorld() == false) due to
    //   HideBotSpawns/resource optimisation are now treated as "found" and
    //   can be rebound, as long as their Creature* is still in the registry.
    // -------------------------------------------------------------------------
    static bool HandleNpcBotRebindAllCommand(ChatHandler* handler)
    {
        Player* owner = GetActivePlayer(handler);
        if (!owner)
            return false;

        // Same global guard as above – do not touch the global bot registry
        // until it reports itself as fully loaded.
        if (!BotDataMgr::AllBotsLoaded())
        {
            handler->SendSysMessage(".npcbot rebindall");
            handler->SendSysMessage("NpcBots are still initializing after login. Please try again in a moment.");
            handler->SetSentErrorMessage(true);
            return false;
        }

        BotMgr* mgr = owner->GetBotMgr();
        if (!mgr)
        {
            handler->SendSysMessage(".npcbot rebindall");
            handler->SendSysMessage("You do not have a bot manager attached yet (no npcbots can be re-bound).");
            handler->SetSentErrorMessage(true);
            return false;
        }

        std::vector<ObjectGuid> ownedGuids;
        BotDataMgr::GetNPCBotGuidsByOwner(ownedGuids, owner->GetGUID());

        if (ownedGuids.empty())
        {
            handler->SendSysMessage(".npcbot rebindall");
            handler->SendSysMessage("You do not own any npcbots in the database.");
            handler->SetSentErrorMessage(true);
            return false;
        }

        uint32 rebindCount = 0;
        uint32 skippedAlreadyBound = 0;
        uint32 skippedNotFound = 0;
        uint32 skippedIneligible = 0;

        for (ObjectGuid const& guid : ownedGuids)
        {
            // If this GUID is already bound in the player's BotMgr, skip it.
            if (mgr->GetBot(guid))
            {
                ++skippedAlreadyBound;
                continue;
            }

            // Try to find a registered bot instance for this entry.
            // NOTE: we deliberately do NOT require IsInWorld() here, because
            // HideBotSpawns / teleportation may temporarily pull the bot
            // out of the world while keeping it in the registry.
            Creature const* bot = BotDataMgr::FindBot(guid.GetEntry());
            if (!bot)
            {
                ++skippedNotFound;
                continue;
            }

            if (!bot->IsNPCBot())
            {
                ++skippedIneligible;
                continue;
            }

            bot_ai* ai = bot->GetBotAI();
            if (!ai)
            {
                ++skippedIneligible;
                continue;
            }

            if (ai->IsTempBot())
            {
                ++skippedIneligible;
                continue;
            }

            // Double-check DB ownership matches the current player.
            NpcBotData const* data = BotDataMgr::SelectNpcBotData(bot->GetEntry());
            if (!data || data->owner != owner->GetGUID().GetCounter())
            {
                ++skippedIneligible;
                continue;
            }

            // At this point:
            //  - bot is an NPCBot
            //  - not temp
            //  - DB owner matches
            //  - not already bound to this player's BotMgr
            //
            // It might be hidden or even out-of-world; RebindBot is expected
            // to deal with teleporting it to the owner / making it visible
            // again according to the mod's normal rules.
            BotAddResult result = mgr->RebindBot(const_cast<Creature*>(bot));
            if (result == BOT_ADD_SUCCESS)
                ++rebindCount;
            else
                ++skippedIneligible;
        }

        if (rebindCount == 0)
        {
            // Be a bit more descriptive so the player understands *why* nothing happened.
            handler->PSendSysMessage(
                "No eligible owned npcbots were re-bound. Owned in DB: {}. Skipped: {} already active, {} not found/registered, {} ineligible.",
                uint32(ownedGuids.size()), skippedAlreadyBound, skippedNotFound, skippedIneligible);
            handler->SetSentErrorMessage(true);
            return false;
        }

        handler->PSendSysMessage(
            "Successfully re-bound {} bot(s). Skipped: {} already active, {} not found/registered, {} ineligible.",
            rebindCount, skippedAlreadyBound, skippedNotFound, skippedIneligible);

        return true;
    }
} // namespace

class npcbot_unbind_nonparty_commands : public CommandScript
{
public:
    npcbot_unbind_nonparty_commands() : CommandScript("npcbot_unbind_nonparty_commands") {}

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable npcbotCommandTable =
        {
            { "unbindnonparty", HandleNpcBotUnbindNonPartyCommand, SEC_PLAYER, Console::No },
            { "rebindall",      HandleNpcBotRebindAllCommand,      SEC_PLAYER, Console::No },
        };

        static ChatCommandTable root =
        {
            { "npcbot", npcbotCommandTable }
        };

        return root;
    }
};

void AddSC_npcbot_unbind_nonparty()
{
    new npcbot_unbind_nonparty_commands();
}
