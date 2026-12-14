#include "Chat.h"
#include "Config.h"
#include "IndividualProgression.h"
#include "ObjectMgr.h"
#include "ScriptMgr.h"
#include "StringConvert.h"
#include "StringFormat.h"
#include "Tokenize.h"
#include "WorldPacket.h"
#include <algorithm>
#include <cctype>
#include <string>
#include <string_view>
#include <vector>

using namespace Acore::ChatCommands;

namespace
{
constexpr char const* IPP_ADDON_PREFIX = "DinkleIP";

std::string SanitizeForAddon(std::string value, size_t maxLength = 180)
{
    for (char& c : value)
    {
        unsigned char u = static_cast<unsigned char>(c);
        if (c == '|' || c == '\t' || u < 0x20)
            c = ' ';
    }

    if (value.size() > maxLength)
        value.resize(maxLength);

    return value;
}

std::string ToLower(std::string_view text)
{
    std::string lowered(text);
    std::transform(lowered.begin(), lowered.end(), lowered.begin(), [](unsigned char c)
    {
        return char(std::tolower(c));
    });
    return lowered;
}

char const* GetProgressionName(uint8 progressionLevel)
{
    switch (progressionLevel)
    {
    case PROGRESSION_START:
        return "Molten Core / Onyxia";
    case PROGRESSION_MOLTEN_CORE:
        return "Blackwing Lair / Onyxia";
    case PROGRESSION_ONYXIA:
        return "Blackwing Lair";
    case PROGRESSION_BLACKWING_LAIR:
        return "Pre-AQ";
    case PROGRESSION_PRE_AQ:
        return "AQ War";
    case PROGRESSION_AQ_WAR:
        return "Ahn'Qiraj";
    case PROGRESSION_AQ:
        return "Naxxramas 40";
    case PROGRESSION_NAXX40:
        return "Pre-TBC";
    case PROGRESSION_PRE_TBC:
        return "Karazhan / Gruul / Magtheridon";
    case PROGRESSION_TBC_TIER_1:
        return "SSC / Tempest Keep";
    case PROGRESSION_TBC_TIER_2:
        return "Hyjal / Black Temple";
    case PROGRESSION_TBC_TIER_4:
        return "Sunwell Plateau";
    case PROGRESSION_TBC_TIER_5:
        return "WotLK Naxx/EoE/OS";
    case PROGRESSION_WOTLK_TIER_1:
        return "Ulduar";
    case PROGRESSION_WOTLK_TIER_2:
        return "Trial of the Crusader";
    case PROGRESSION_WOTLK_TIER_3:
        return "Icecrown Citadel";
    case PROGRESSION_WOTLK_TIER_4:
        return "Ruby Sanctum";
    case PROGRESSION_WOTLK_TIER_5:
        return "Progression Complete";
    default:
        return "Unknown";
    }
}

uint8 GetProgressionCap()
{
    uint8 cap = PROGRESSION_WOTLK_TIER_5;
    if (sIndividualProgression->progressionLimit > 0)
        cap = static_cast<uint8>(std::min<int>(cap, sIndividualProgression->progressionLimit));

    return cap == 11 ? PROGRESSION_TBC_TIER_2 : cap;
}

uint8 GetMaxSelectableProgression(Player* player)
{
    uint8 cap = GetProgressionCap();
    uint8 current = sIndividualProgression->GetPlayerProgressionFromQuests(player);

    if (!sIndividualProgression->EnablePlayerProgressionChanges)
        return std::min<uint8>(current, cap);

    if (sIndividualProgression->PlayerProgressionAllowUnearned)
        return cap;

    uint8 stored = sIndividualProgression->GetStoredMaxProgression(player);
    uint8 earned = std::max<uint8>(current, stored);

    if (earned == 11)
        earned = PROGRESSION_TBC_TIER_2;

    return std::min<uint8>(earned, cap);
}

bool HasCurrencyCost()
{
    return sIndividualProgression->PlayerProgressionRequireCurrency &&
        sIndividualProgression->PlayerProgressionCurrencyItem &&
        sIndividualProgression->PlayerProgressionCurrencyCount;
}

std::string GetCurrencyName()
{
    uint32 itemId = sIndividualProgression->PlayerProgressionCurrencyItem;
    if (!itemId)
        return "currency";

    if (ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(itemId))
        return itemTemplate->Name1;

    return Acore::StringFormat("item {}", itemId);
}

bool ValidatePlayerProgressionChange(Player* player, std::string& error)
{
    if (!player || !player->IsInWorld())
    {
        error = "Player not found.";
        return false;
    }

    if (!sIndividualProgression->enabled)
    {
        error = "Individual Progression is disabled.";
        return false;
    }

    if (!sIndividualProgression->EnablePlayerProgressionChanges)
    {
        error = "Player progression changes are disabled.";
        return false;
    }

    if (!sIndividualProgression->isNormalAccount(player))
    {
        error = "This account cannot use player progression changes.";
        return false;
    }

    if (sIndividualProgression->PlayerProgressionRequireCurrency &&
        (!sIndividualProgression->PlayerProgressionCurrencyItem || !sIndividualProgression->PlayerProgressionCurrencyCount))
    {
        error = "Player progression currency is not configured.";
        return false;
    }

    return true;
}

bool TryChangeProgression(Player* player, uint8 targetProgression, std::string& error)
{
    if (!ValidatePlayerProgressionChange(player, error))
        return false;

    if (!IndividualProgression::IsValidProgressionState(targetProgression))
    {
        error = "That progression stage is not available.";
        return false;
    }

    uint8 cap = GetProgressionCap();
    if (targetProgression > cap)
    {
        error = Acore::StringFormat("Progression is currently capped at stage {}.", cap);
        return false;
    }

    uint8 maxSelectable = GetMaxSelectableProgression(player);
    if (targetProgression > maxSelectable)
    {
        error = Acore::StringFormat("You have not unlocked progression stage {}.", targetProgression);
        return false;
    }

    uint8 currentProgression = sIndividualProgression->GetPlayerProgressionFromQuests(player);
    bool const chargeCurrency = targetProgression != currentProgression && HasCurrencyCost();
    if (chargeCurrency)
    {
        uint32 itemId = sIndividualProgression->PlayerProgressionCurrencyItem;
        uint32 count = sIndividualProgression->PlayerProgressionCurrencyCount;

        if (!player->HasItemCount(itemId, count, true))
        {
            error = Acore::StringFormat("You need {} x {}.", count, GetCurrencyName());
            return false;
        }
    }

    if (!sIndividualProgression->SetProgressionState(player, targetProgression, true))
    {
        error = "Could not update progression.";
        return false;
    }

    if (chargeCurrency)
    {
        player->DestroyItemCount(sIndividualProgression->PlayerProgressionCurrencyItem,
            sIndividualProgression->PlayerProgressionCurrencyCount, true);
        player->SaveToDB(false, false);
    }

    return true;
}

bool ParseProgressionLevel(std::string_view value, uint8& progressionLevel)
{
    Optional<uint32> parsed = Acore::StringTo<uint32>(value);
    if (!parsed || *parsed > PROGRESSION_WOTLK_TIER_5)
        return false;

    progressionLevel = static_cast<uint8>(*parsed);
    return IndividualProgression::IsValidProgressionState(progressionLevel);
}

void SendAddonMessage(Player* player, std::string const& payload)
{
    if (!player || !player->GetSession())
        return;

    std::string message = std::string(IPP_ADDON_PREFIX) + "\t" + payload;
    WorldPacket data;
    ChatHandler::BuildChatPacket(data, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
    player->GetSession()->SendPacket(&data);
}

void SendAddonError(Player* player, uint32 requestId, std::string const& error)
{
    SendAddonMessage(player, Acore::StringFormat("ERR|{}|{}", requestId, SanitizeForAddon(error)));
}

void SendAddonState(Player* player, uint32 requestId)
{
    if (!player)
        return;

    uint8 current = sIndividualProgression->GetPlayerProgressionFromQuests(player);
    uint8 maxSelectable = GetMaxSelectableProgression(player);
    uint32 currencyItem = sIndividualProgression->PlayerProgressionCurrencyItem;
    uint32 currencyCount = HasCurrencyCost() ? sIndividualProgression->PlayerProgressionCurrencyCount : 0;

    SendAddonMessage(player, Acore::StringFormat(
        "STATE|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        requestId,
        sIndividualProgression->EnablePlayerProgressionChanges ? 1 : 0,
        current,
        maxSelectable,
        sIndividualProgression->PlayerProgressionAllowUnearned ? 1 : 0,
        currencyItem,
        currencyCount,
        SanitizeForAddon(GetProgressionName(current)),
        SanitizeForAddon(GetCurrencyName()),
        sIndividualProgression->RequiredZulGurubProgression,
        sIndividualProgression->RequiredZulAmanProgression));
}

void HandleAddonRequest(Player* player, std::string_view payload)
{
    std::vector<std::string_view> fields = Acore::Tokenize(payload, '|', false);
    if (fields.empty())
        return;

    uint32 requestId = 0;
    if (fields.size() > 1)
        requestId = Acore::StringTo<uint32>(fields[1]).value_or(0);

    std::string command = ToLower(fields[0]);
    if (command == "hello" || command == "status" || command == "refresh")
    {
        SendAddonState(player, requestId);
        return;
    }

    if (command == "set" || command == "change")
    {
        if (fields.size() < 3)
        {
            SendAddonError(player, requestId, "Missing progression stage.");
            SendAddonState(player, requestId);
            return;
        }

        uint8 progressionLevel = 0;
        if (!ParseProgressionLevel(fields[2], progressionLevel))
        {
            SendAddonError(player, requestId, "Invalid progression stage.");
            SendAddonState(player, requestId);
            return;
        }

        std::string error;
        if (!TryChangeProgression(player, progressionLevel, error))
        {
            SendAddonError(player, requestId, error);
            SendAddonState(player, requestId);
            return;
        }

        SendAddonMessage(player, Acore::StringFormat("OK|{}|{}|{}", requestId, progressionLevel, SanitizeForAddon(GetProgressionName(progressionLevel))));
        SendAddonState(player, requestId);
        return;
    }

    SendAddonError(player, requestId, "Unknown progression request.");
}
}

void IndividualProgression::NotifyProgressionChanged(Player* player) const
{
    if (enabled && player && player->IsInWorld() && player->GetSession()
        && sIndividualProgression->isNormalAccount(player))
        SendAddonState(player, 0);
}

class individualProgression_player_control_commandscript : public CommandScript
{
public:
    individualProgression_player_control_commandscript() : CommandScript("individualProgression_player_control_commandscript") { }

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable ipStageTable =
        {
            { "get",  HandleGetProgressionCommand, SEC_PLAYER, Console::No },
            { "set",  HandleSetProgressionCommand, SEC_PLAYER, Console::No },
            { "cost", HandleProgressionCostCommand, SEC_PLAYER, Console::No },
        };

        static ChatCommandTable commandTable =
        {
            { "ipstage", ipStageTable },
        };

        return commandTable;
    }

    static bool HandleGetProgressionCommand(ChatHandler* handler)
    {
        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        uint8 current = sIndividualProgression->GetPlayerProgressionFromQuests(player);
        uint8 maxSelectable = GetMaxSelectableProgression(player);

        handler->PSendSysMessage("Current progression: |cff00ffff{}|r ({})", current, GetProgressionName(current));
        handler->PSendSysMessage("Highest selectable progression: |cff00ffff{}|r ({})", maxSelectable, GetProgressionName(maxSelectable));
        return true;
    }

    static bool HandleSetProgressionCommand(ChatHandler* handler, uint32 progressionLevel)
    {
        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        if (progressionLevel > PROGRESSION_WOTLK_TIER_5)
        {
            handler->SendSysMessage("Invalid progression stage.");
            return false;
        }

        std::string error;
        uint8 targetProgression = static_cast<uint8>(progressionLevel);
        if (!TryChangeProgression(player, targetProgression, error))
        {
            handler->PSendSysMessage("{}", error);
            return false;
        }

        handler->PSendSysMessage("Progression set to |cff00ffff{}|r ({}).", targetProgression, GetProgressionName(targetProgression));
        return true;
    }

    static bool HandleProgressionCostCommand(ChatHandler* handler)
    {
        if (HasCurrencyCost())
        {
            handler->PSendSysMessage("Progression changes cost |cff00ffff{} x {}|r.", sIndividualProgression->PlayerProgressionCurrencyCount, GetCurrencyName());
            return true;
        }

        handler->SendSysMessage("Progression changes do not currently require a currency.");
        return true;
    }
};

class individualProgression_player_control_playerscript : public PlayerScript
{
public:
    individualProgression_player_control_playerscript() : PlayerScript("individualProgression_player_control_playerscript", {
        PLAYERHOOK_ON_LOGIN,
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT
    }) { }

    void OnPlayerLogin(Player* player) override
    {
        if (!sIndividualProgression->enabled || !sIndividualProgression->EnablePlayerProgressionChanges || !player || !player->IsInWorld())
            return;

        if (!sIndividualProgression->isNormalAccount(player))
            return;

        sIndividualProgression->SaveMaxProgression(player, sIndividualProgression->GetPlayerProgressionFromQuests(player));
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;

        std::string_view raw(msg);
        std::string_view prefix(IPP_ADDON_PREFIX);

        if (raw.size() <= prefix.size() || raw.compare(0, prefix.size(), prefix) != 0 || raw[prefix.size()] != '\t')
            return true;

        HandleAddonRequest(player, raw.substr(prefix.size() + 1));
        return false;
    }
};

void AddSC_individualProgression_player_control()
{
    new individualProgression_player_control_commandscript();
    new individualProgression_player_control_playerscript();
}
