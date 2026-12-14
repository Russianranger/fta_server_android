#include "Chat.h"
#include "Config.h"
#include "Define.h"
#include "GameTime.h"
#include "Log.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "Tokenize.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <cctype>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

namespace AuraTimers
{
namespace
{
    constexpr char const* LOG_CATEGORY = "module.AuraTimers";
    constexpr char const* DEFAULT_PREFIX = "ATMR1";

    struct Config
    {
        bool Enabled = true;
        bool Debug = false;
        bool SendOnLogin = true;
        bool SendOnMapChanged = true;
        uint32 MaxMessagesPerPlayerPerMinute = 30;
        std::string Prefix = DEFAULT_PREFIX;
        uint32 Serial = 0;
    };

    struct TimerRecord
    {
        uint32 Id = 0;
        std::vector<uint32> SpellIds;
        std::vector<uint32> MapIds;
        std::string SpellIdsText;
        std::string MapIdsText;
        std::string Label;
        std::string Color;
        uint32 Priority = 0;
        bool ShowIcon = true;
        uint32 MinDurationSeconds = 1;
        uint32 MaxDurationSeconds = 0;
    };

    struct ThrottleState
    {
        uint32 WindowStartMs = 0;
        uint32 SentInWindow = 0;
    };

    Config s_config;
    std::vector<TimerRecord> s_records;
    std::unordered_map<uint64, ThrottleState> s_throttle;

    std::string Trim(std::string value)
    {
        auto const notSpace = [](unsigned char ch) { return !std::isspace(ch); };
        value.erase(value.begin(), std::find_if(value.begin(), value.end(), notSpace));
        value.erase(std::find_if(value.rbegin(), value.rend(), notSpace).base(), value.end());
        return value;
    }

    std::string SanitizePrefix(std::string prefix)
    {
        prefix = Trim(std::move(prefix));
        if (prefix.empty())
            prefix = DEFAULT_PREFIX;

        for (char& ch : prefix)
        {
            if (ch == '\t' || ch == '\r' || ch == '\n' || ch == '|')
                ch = '_';
        }

        if (prefix.size() > 16)
            prefix.resize(16);

        return prefix;
    }

    std::string SanitizeField(std::string value, std::string fallback = "")
    {
        value = Trim(std::move(value));
        if (value.empty())
            value = std::move(fallback);

        for (char& ch : value)
        {
            if (ch == '|' || ch == '\t' || ch == '\r' || ch == '\n')
                ch = ' ';
        }

        return Trim(std::move(value));
    }

    std::vector<uint32> ParseUIntList(std::string const& text)
    {
        std::vector<uint32> values;

        for (std::string_view tokenView : Acore::Tokenize(text, ',', false))
        {
            std::string token = Trim(std::string(tokenView));
            if (token.empty())
                continue;

            char* end = nullptr;
            unsigned long value = std::strtoul(token.c_str(), &end, 10);
            if (!end || *end != '\0' || value == 0 || value > UINT32_MAX)
                continue;

            values.push_back(static_cast<uint32>(value));
        }

        return values;
    }

    std::string JoinUIntList(std::vector<uint32> const& values)
    {
        std::string output;
        for (uint32 value : values)
        {
            if (!output.empty())
                output += ",";
            output += std::to_string(value);
        }
        return output;
    }

    bool Contains(std::vector<uint32> const& values, uint32 needle)
    {
        return std::find(values.begin(), values.end(), needle) != values.end();
    }

    bool RecordMatchesMap(TimerRecord const& record, uint32 mapId)
    {
        return record.MapIds.empty() || Contains(record.MapIds, mapId);
    }

    char const* DefaultSpellIds(uint32 index)
    {
        switch (index)
        {
            case 1:
                return "27861";
            case 2:
                return "39288,39289,39290";
            default:
                return "";
        }
    }

    char const* DefaultMapIds(uint32 index)
    {
        switch (index)
        {
            case 1:
                return "329";
            case 2:
                return "540";
            default:
                return "";
        }
    }

    char const* DefaultLabel(uint32 index)
    {
        switch (index)
        {
            case 1:
                return "Time until sacrifice: {time}";
            case 2:
                return "Time until execution: {time}";
            default:
                return "Aura timer: {time}";
        }
    }

    char const* DefaultColor(uint32 index)
    {
        switch (index)
        {
            case 1:
                return "0.85,0.12,0.12";
            case 2:
                return "0.95,0.55,0.10";
            default:
                return "0.20,0.60,1.00";
        }
    }

    bool IsThrottled(Player* player, std::size_t messageCount)
    {
        if (!player || s_config.MaxMessagesPerPlayerPerMinute == 0)
            return false;

        uint32 const now = GameTime::GetGameTimeMS().count();
        uint64 const key = player->GetGUID().GetCounter();
        ThrottleState& state = s_throttle[key];

        if (!state.WindowStartMs || now - state.WindowStartMs >= 60000)
        {
            state.WindowStartMs = now;
            state.SentInWindow = 0;
        }

        if (state.SentInWindow + messageCount > s_config.MaxMessagesPerPlayerPerMinute)
            return true;

        state.SentInWindow += uint32(messageCount);
        return false;
    }

    void SendAddonMessage(Player* player, std::string const& payload)
    {
        if (!player || !player->GetSession())
            return;

        std::string const message = s_config.Prefix + "\t" + payload;
        WorldPacket data;
        ChatHandler::BuildChatPacket(data, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
        player->GetSession()->SendPacket(&data);
    }

    std::string BuildWatchPayload(TimerRecord const& record)
    {
        return Acore::StringFormat("WATCH|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            record.Id,
            record.SpellIdsText,
            record.MapIdsText.empty() ? "*" : record.MapIdsText,
            record.Priority,
            record.ShowIcon ? 1 : 0,
            record.MinDurationSeconds,
            record.MaxDurationSeconds,
            record.Color,
            record.Label);
    }

    std::size_t CountRecordsForPlayer(Player* player)
    {
        if (!player)
            return 0;

        uint32 const mapId = player->GetMapId();
        std::size_t count = 0;
        for (TimerRecord const& record : s_records)
        {
            if (RecordMatchesMap(record, mapId))
                ++count;
        }

        return count;
    }

}

void LoadConfig()
{
    ++s_config.Serial;
    s_config.Enabled = sConfigMgr->GetOption<bool>("AuraTimers.Enable", true);
    s_config.Debug = sConfigMgr->GetOption<bool>("AuraTimers.Debug", false);
    s_config.Prefix = SanitizePrefix(sConfigMgr->GetOption<std::string>("AuraTimers.Prefix", DEFAULT_PREFIX));
    s_config.SendOnLogin = sConfigMgr->GetOption<bool>("AuraTimers.SendOnLogin", true);
    s_config.SendOnMapChanged = sConfigMgr->GetOption<bool>("AuraTimers.SendOnMapChanged", true);
    s_config.MaxMessagesPerPlayerPerMinute = sConfigMgr->GetOption<uint32>("AuraTimers.MaxMessagesPerPlayerPerMinute", 30u);

    s_records.clear();

    if (s_config.Enabled)
    {
        uint32 const timerCount = sConfigMgr->GetOption<uint32>("AuraTimers.TimerCount", 2u);
        for (uint32 index = 1; index <= timerCount; ++index)
        {
            std::string const baseKey = Acore::StringFormat("AuraTimers.Timer.{}", index);
            if (!sConfigMgr->GetOption<bool>(baseKey + ".Enable", true))
                continue;

            TimerRecord record;
            record.Id = index;
            record.SpellIdsText = SanitizeField(sConfigMgr->GetOption<std::string>(baseKey + ".SpellIds", DefaultSpellIds(index)));
            record.SpellIds = ParseUIntList(record.SpellIdsText);
            if (record.SpellIds.empty())
            {
                if (s_config.Debug)
                    LOG_WARN(LOG_CATEGORY, "Skipping {} because SpellIds is empty or invalid.", baseKey);
                continue;
            }

            record.MapIdsText = SanitizeField(sConfigMgr->GetOption<std::string>(baseKey + ".MapIds", DefaultMapIds(index)));
            record.MapIds = ParseUIntList(record.MapIdsText);
            record.SpellIdsText = JoinUIntList(record.SpellIds);
            record.MapIdsText = JoinUIntList(record.MapIds);
            record.Label = SanitizeField(sConfigMgr->GetOption<std::string>(baseKey + ".Label", DefaultLabel(index)), DefaultLabel(index));
            record.Color = SanitizeField(sConfigMgr->GetOption<std::string>(baseKey + ".Color", DefaultColor(index)), DefaultColor(index));
            record.ShowIcon = sConfigMgr->GetOption<bool>(baseKey + ".ShowIcon", true);
            record.Priority = sConfigMgr->GetOption<uint32>(baseKey + ".Priority", 100u - std::min<uint32>(index, 99u));
            record.MinDurationSeconds = sConfigMgr->GetOption<uint32>(baseKey + ".MinDurationSeconds", 1u);
            record.MaxDurationSeconds = sConfigMgr->GetOption<uint32>(baseKey + ".MaxDurationSeconds", 0u);

            s_records.push_back(std::move(record));
        }
    }

    if (s_config.Debug)
    {
        LOG_INFO(LOG_CATEGORY, "Loaded AuraTimers config. Enabled: {}, Prefix: {}, Records: {}",
            s_config.Enabled ? "yes" : "no", s_config.Prefix, s_records.size());
        for (TimerRecord const& record : s_records)
            LOG_INFO(LOG_CATEGORY, "AuraTimers record {}: spells={}, maps={}, label={}", record.Id, record.SpellIdsText, record.MapIdsText, record.Label);
    }
}

std::size_t SendManifestToPlayer(Player* player, char const* reason)
{
    if (!s_config.Enabled || !player || !player->GetSession())
        return 0;

    std::size_t const selectedCount = CountRecordsForPlayer(player);
    std::size_t const messageCount = selectedCount + 2; // RESET + DONE
    if (IsThrottled(player, messageCount))
    {
        if (s_config.Debug)
            LOG_INFO(LOG_CATEGORY, "Throttled {} AuraTimers messages to {} for {}.", messageCount, player->GetName(), reason ? reason : "unknown");
        return 0;
    }

    uint32 const mapId = player->GetMapId();
    SendAddonMessage(player, Acore::StringFormat("RESET|{}|{}", s_config.Serial, mapId));

    std::size_t sent = 0;
    for (TimerRecord const& record : s_records)
    {
        if (!RecordMatchesMap(record, mapId))
            continue;

        SendAddonMessage(player, BuildWatchPayload(record));
        ++sent;
    }

    SendAddonMessage(player, Acore::StringFormat("DONE|{}|{}", s_config.Serial, sent));

    if (s_config.Debug)
        LOG_INFO(LOG_CATEGORY, "Sent {} AuraTimers record(s) to {} for {}.", sent, player->GetName(), reason ? reason : "unknown");

    return sent;
}

bool GetSendOnLogin()
{
    return s_config.SendOnLogin;
}

bool GetSendOnMapChanged()
{
    return s_config.SendOnMapChanged;
}

std::string const& GetPrefix()
{
    return s_config.Prefix;
}

void HandleAddonRequest(Player* player, std::string_view payload)
{
    if (!player)
        return;

    if (payload == "REQ" || payload == "HELLO" || payload == "STATUS")
        SendManifestToPlayer(player, "addon request");
}
}

class aura_timers_worldscript : public WorldScript
{
public:
    aura_timers_worldscript() : WorldScript("aura_timers_worldscript") { }

    void OnAfterConfigLoad(bool reload) override
    {
        AuraTimers::LoadConfig();

        if (reload)
            LOG_INFO("module.AuraTimers", "AuraTimers config reloaded.");
    }

    void OnStartup() override
    {
        AuraTimers::LoadConfig();
        LOG_INFO("module.AuraTimers", "AuraTimers module loaded.");
    }
};

class aura_timers_playerscript : public PlayerScript
{
public:
    aura_timers_playerscript() : PlayerScript("aura_timers_playerscript", {
        PLAYERHOOK_ON_LOGIN,
        PLAYERHOOK_ON_MAP_CHANGED,
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT
    }) { }

    void OnPlayerLogin(Player* player) override
    {
        if (AuraTimers::GetSendOnLogin())
            AuraTimers::SendManifestToPlayer(player, "login");
    }

    void OnPlayerMapChanged(Player* player) override
    {
        if (AuraTimers::GetSendOnMapChanged())
            AuraTimers::SendManifestToPlayer(player, "map change");
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;

        std::string_view raw(msg);
        std::string_view prefix(AuraTimers::GetPrefix());
        if (raw.size() <= prefix.size() || raw.substr(0, prefix.size()) != prefix || raw[prefix.size()] != '\t')
            return true;

        AuraTimers::HandleAddonRequest(player, raw.substr(prefix.size() + 1));
        return false;
    }
};

void AddSC_mod_aura_timers()
{
    new aura_timers_worldscript();
    new aura_timers_playerscript();
}
