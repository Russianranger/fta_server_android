// SPDX-License-Identifier: AGPL-3.0-or-later
//
// Custom Auction House command for AzerothCore 3.3.5
//
// Command:
//   .ah
//
// Behavior:
// - Can be disabled with CustomAuctionCommand.Enable.
// - Can be restricted to GM accounts with CustomAuctionCommand.GMOnly.
// - Summons a temporary Auctioneer Kresky helper (entry 889858).
// - If the player already has one summoned by this command, unsummons it first.
// - Applies an invisible display, passive/non-attackable state, and follow behavior.
// - Opens the AH through the stock auction hello path using the helper's valid creature GUID.
// - Keeps the helper following the player so later AH requests still reference a real nearby auctioneer.
//
// Notes:
// - We intentionally do NOT change faction; AH routing depends on the creature's faction template.
// - We intentionally do NOT set UNIT_FLAG_NOT_SELECTABLE by default. The helper is already effectively
//   hidden via invisible display and non-attackable/passive flags. Keeping it interactable is safer
//   for the stock AH flow.
// - CREATURE_TYPE_FLAG_NO_NAME_PLATE is a creature_template.type_flags DB bit, not a runtime unit flag.
//   If you want that exact bit, set the DB flag on entry 889858.
//
// Build:
// - Place in: src/server/scripts/Custom/
// - Ensure your custom loader calls: AddSC_custom_auction_command();
// - Re-run cmake if needed, then rebuild worldserver.

#include "ScriptMgr.h"
#include "Chat.h"
#include "ChatCommand.h"
#include "Config.h"
#include "Creature.h"
#include "Log.h"
#include "MotionMaster.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "TemporarySummon.h"
#include "WorldSession.h"
#include "WorldPacket.h"

#include <atomic>

#include <mutex>
#include <unordered_map>

using Acore::ChatCommands::ChatCommandTable;
using Acore::ChatCommands::Console;

namespace CustomAuctionCommand
{
    using PlayerGuidLow = ObjectGuid::LowType;

    constexpr uint32 NPC_AUCTIONEER_KRESKY = 889858;
    constexpr uint32 DISPLAY_INVISIBLE = 7804;
    constexpr uint32 HELPER_DESPAWN_MS = 10u * 60u * 1000u; // 10 minutes
    constexpr float  FOLLOW_DIST = 0.25f;
    constexpr float  FOLLOW_ANGLE = 3.14159265f;       // behind the player
    constexpr char const* CONFIG_ENABLE = "CustomAuctionCommand.Enable";
    constexpr char const* CONFIG_GM_ONLY = "CustomAuctionCommand.GMOnly";
    constexpr char const* DISABLED_MESSAGE = "This action is disabled by the server administrator.";
    constexpr char const* GM_ONLY_MESSAGE = "This action is restricted to game masters by the server administrator.";

    static std::unordered_map<PlayerGuidLow, ObjectGuid> s_playerAuctionHelpers;
    static std::mutex s_playerAuctionHelpersLock;
    static std::atomic<bool> s_enabled{true};
    static std::atomic<bool> s_gmOnly{false};

    static ObjectGuid GetTrackedHelperGuid(Player* player)
    {
        if (!player)
            return ObjectGuid::Empty;

        std::lock_guard<std::mutex> guard(s_playerAuctionHelpersLock);

        auto itr = s_playerAuctionHelpers.find(player->GetGUID().GetCounter());
        if (itr == s_playerAuctionHelpers.end())
            return ObjectGuid::Empty;

        return itr->second;
    }

    static void SetTrackedHelperGuid(Player* player, ObjectGuid guid)
    {
        if (!player)
            return;

        std::lock_guard<std::mutex> guard(s_playerAuctionHelpersLock);
        s_playerAuctionHelpers[player->GetGUID().GetCounter()] = guid;
    }

    static void ClearTrackedHelperGuid(Player* player)
    {
        if (!player)
            return;

        std::lock_guard<std::mutex> guard(s_playerAuctionHelpersLock);
        s_playerAuctionHelpers.erase(player->GetGUID().GetCounter());
    }

    static Creature* GetTrackedHelper(Player* player)
    {
        if (!player)
            return nullptr;

        ObjectGuid guid = GetTrackedHelperGuid(player);
        if (guid.IsEmpty())
            return nullptr;

        Creature* creature = ObjectAccessor::GetCreature(*player, guid);
        if (!creature)
            ClearTrackedHelperGuid(player);

        return creature;
    }

    static void UnsummonTrackedHelper(Player* player)
    {
        if (!player)
            return;

        Creature* helper = GetTrackedHelper(player);
        ClearTrackedHelperGuid(player);

        if (!helper)
            return;

        if (TempSummon* summon = helper->ToTempSummon())
            summon->UnSummon();
        else
            helper->DespawnOrUnsummon();
    }

    static void ConfigureAuctionHelper(Creature* helper, Player* owner)
    {
        if (!helper || !owner)
            return;

        helper->SetReactState(REACT_PASSIVE);
        helper->CombatStop(true);
        helper->SetNoCallAssistance(true);

        helper->SetDisplayId(DISPLAY_INVISIBLE);

        helper->SetName("");
        helper->SetUnitFlag(UNIT_FLAG_NON_ATTACKABLE | UNIT_FLAG_IMMUNE_TO_PC | UNIT_FLAG_IMMUNE_TO_NPC);
        helper->GetMotionMaster()->Clear();
        helper->GetMotionMaster()->MoveFollow(owner, FOLLOW_DIST, FOLLOW_ANGLE);
    }

    static bool OpenAuctionHouse(ChatHandler* handler, Player* player)
    {
        if (!handler || !player)
            return false;

        WorldSession* session = player->GetSession();
        if (!session)
            return false;

        if (!s_enabled.load())
        {
            handler->SendSysMessage(DISABLED_MESSAGE);
            return true;
        }

        if (s_gmOnly.load() && session->GetSecurity() < SEC_GAMEMASTER)
        {
            handler->SendSysMessage(GM_ONLY_MESSAGE);
            return true;
        }

        // Enforce exactly one helper per player from this command.
        UnsummonTrackedHelper(player);

        TempSummon* helper = player->SummonCreature(
            NPC_AUCTIONEER_KRESKY,
            player->GetPositionX(),
            player->GetPositionY(),
            player->GetPositionZ(),
            player->GetOrientation(),
            TEMPSUMMON_TIMED_DESPAWN,
            HELPER_DESPAWN_MS
        );

        if (!helper)
        {
            handler->SendSysMessage("Failed to summon the auction helper.");
            LOG_ERROR("scripts",
                "custom_auction_command: failed to summon helper entry {} for player '{}' ({})",
                NPC_AUCTIONEER_KRESKY, player->GetName(), player->GetGUID().ToString());
            return false;
        }

        ConfigureAuctionHelper(helper, player);
        SetTrackedHelperGuid(player, helper->GetGUID());

        session->SendAuctionHello(helper->GetGUID(), helper);

        LOG_INFO("scripts",
            "custom_auction_command: requested AH open for player '{}' ({}) using helper {} ({})",
            player->GetName(),
            player->GetGUID().ToString(),
            helper->GetEntry(),
            helper->GetGUID().ToString());

        return true;
    }
}

class custom_auction_config : public WorldScript
{
public:
    custom_auction_config() : WorldScript("custom_auction_config") {}

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        CustomAuctionCommand::s_enabled = sConfigMgr->GetOption<bool>(CustomAuctionCommand::CONFIG_ENABLE, true);
        CustomAuctionCommand::s_gmOnly = sConfigMgr->GetOption<bool>(CustomAuctionCommand::CONFIG_GM_ONLY, false);
    }
};

class custom_auction_addon : public PlayerScript
{
public:
    custom_auction_addon() : PlayerScript("custom_auction_addon") {}

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language,
        std::string& message, Player* receiver) override
    {
        if (!player || player != receiver || type != CHAT_MSG_WHISPER || language != LANG_ADDON
            || message != "PDAH\tSTATUS")
            return true;

        bool allowed = CustomAuctionCommand::s_enabled.load()
            && (!CustomAuctionCommand::s_gmOnly.load() || player->GetSession()->GetSecurity() >= SEC_GAMEMASTER);
        if (!allowed)
            CustomAuctionCommand::UnsummonTrackedHelper(player);

        WorldPacket packet;
        ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player,
            allowed ? "PDAH\tENABLED" : "PDAH\tDISABLED");
        player->GetSession()->SendPacket(&packet);
        return false;
    }
};

class custom_auction_command : public CommandScript
{
public:
    custom_auction_command() : CommandScript("custom_auction_command") {}

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable commandTable =
        {
            { "ah", HandleAuctionHouseCommand, SEC_PLAYER, Console::No }
        };

        return commandTable;
    }

    static bool HandleAuctionHouseCommand(ChatHandler* handler, const char* /*args*/)
    {
        Player* player = handler && handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
        if (!player)
            return false;

        return CustomAuctionCommand::OpenAuctionHouse(handler, player);
    }
};

void AddSC_custom_auction_command()
{
    new custom_auction_config();
    new custom_auction_addon();
    new custom_auction_command();
}
