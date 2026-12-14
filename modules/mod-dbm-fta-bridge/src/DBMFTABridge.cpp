#include "DBMFTABridge.h"

#include "DBMFTABotCallouts.h"

#include "Chat.h"
#include "ChatCommand.h"
#include "CommandScript.h"
#include "Config.h"
#include "GameTime.h"
#include "Log.h"
#include "Player.h"
#include "RBAC.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <cstdint>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace DBMFTABridge
{
namespace
{
    constexpr uint32 MAP_SSC_SERVER = 548;
    constexpr uint32 MAP_SSC_DBM = 781;
    constexpr uint32 MAP_ZULAMAN_SERVER = 568;
    constexpr uint32 MAP_ZULAMAN_DBM = 782;
    constexpr uint32 MAP_BWL_SERVER = 469;
    constexpr uint32 MAP_BWL_DBM = 756;
    constexpr uint32 MAP_AQ40_SERVER = 531;
    constexpr uint32 MAP_AQ40_DBM = 767;
    constexpr uint32 MAP_BLACK_MORASS_SERVER = 269;
    constexpr uint32 MAP_BLACK_MORASS_DBM = 730;
    constexpr uint32 MAP_MECHANAR_SERVER = 554;
    constexpr uint32 MAP_MECHANAR_DBM = 731;

    constexpr uint32 NPC_LADY_VASHJ = 21212;
    constexpr uint32 NPC_LEOTHERAS = 21215;
    constexpr uint32 NPC_HEX_LORD_MALACRASS = 24239;
    constexpr uint32 NPC_NEFARIAN = 11583;
    constexpr uint32 NPC_PROPHET_SKERAM = 15263;
    constexpr uint32 NPC_PATHALEON = 19220;
    constexpr uint32 NPC_INSTANCE_TIMERS = 0;

    constexpr uint32 SPELL_DBM_PHASE_TIMER = 39088;
    constexpr uint32 SPELL_DBM_TAINTED_ELEMENTAL_TIMER = 39088;
    constexpr uint32 SPELL_HEXLORD_MIND_CONTROL = 43550;
    constexpr uint32 SPELL_HEXLORD_PSYCHIC_SCREAM = 43432;
    constexpr uint32 SPELL_NEFARIAN_SHADOW_COMMAND = 22667;
    constexpr uint32 SPELL_SKERAM_TRUE_FULFILLMENT = 785;
    constexpr uint32 SPELL_SKERAM_CYCLONE = 300359;
    constexpr uint32 SPELL_BLACK_MORASS_NEXT_PORTAL = 33404;
    constexpr uint32 SPELL_PATHALEON_DOMINATION = 35280;
    constexpr uint32 SPELL_PATHALEON_POLYMORPH = 118;

    constexpr char const* KEY_LEOTHERAS_DEMON_PHASE_DELAY = "SerpentShrine.Leotheras.DemonPhaseDelayMs";
    constexpr char const* KEY_VASHJ_TAINTED_ELEMENTAL_INTERVAL = "SerpentShrine.LadyVashj.TaintedElemental.SpawnIntervalMs";
    constexpr char const* KEY_HEXLORD_REPLACEMENT_ENABLED = "HexLord.MindControlReplacement.Enabled";
    constexpr char const* KEY_HEXLORD_REPLACEMENT_SPELL = "HexLord.MindControlReplacement.SpellId";
    constexpr char const* KEY_HEXLORD_REPLACEMENT_COOLDOWN = "HexLord.MindControlReplacement.CooldownMs";
    constexpr char const* KEY_NEFARIAN_DISABLE_MIND_CONTROL = "BlackwingLair.Nefarian.DisableMindControl";
    constexpr char const* KEY_SKERAM_USE_CYCLONE = "TempleOfAQ.Skeram.UseCyclone";
    constexpr char const* KEY_SKERAM_CYCLONE_SPELL = "TempleOfAQ.Skeram.CycloneSpell";
    constexpr char const* KEY_BLACK_MORASS_GATE_RESPAWN = "BlackMorass.GateRespawnDelayMs";
    constexpr char const* KEY_PATHALEON_REPLACEMENT_ENABLED = "Pathaleon.MindControlReplacement.Enabled";
    constexpr char const* KEY_PATHALEON_REPLACEMENT_SPELL = "Pathaleon.MindControlReplacement.SpellId";

    struct BridgeConfig
    {
        bool Enabled = true;
        bool Debug = false;
        bool SendOnLogin = true;
        bool SendOnMapChanged = true;
        bool SendLeotheras = true;
        bool SendVashj = true;
        bool SendMalacrass = true;
        bool SendNefarian = true;
        bool SendSkeram = true;
        bool SendBlackMorass = true;
        bool SendPathaleon = true;
        uint32 MaxMessagesPerPlayerPerMinute = 30;
        std::string Prefix = "FTA1";
    };

    struct PayloadRecord
    {
        uint32 ServerMapId = 0;
        uint32 ClientMapId = 0;
        uint32 BossEntry = 0;
        std::string ModuleFolder;
        std::string ModuleId;
        std::string Payload;
    };

    struct ThrottleState
    {
        uint32 WindowStartMs = 0;
        uint32 SentInWindow = 0;
    };

    BridgeConfig s_config;
    std::vector<PayloadRecord> s_payloads;
    std::unordered_map<uint64, ThrottleState> s_throttle;

    std::string MillisecondsToSecondsString(uint32 milliseconds)
    {
        uint32 whole = milliseconds / 1000;
        uint32 hundredths = (milliseconds % 1000) / 10;
        return Acore::StringFormat("{}.{:02}", whole, hundredths);
    }

    std::string SanitizePrefix(std::string prefix)
    {
        if (prefix.empty())
            prefix = "FTA1";

        for (char& ch : prefix)
        {
            if (ch == '\t' || ch == '\r' || ch == '\n')
                ch = '_';
        }

        if (prefix.size() > 16)
            prefix.resize(16);

        return prefix;
    }

    void AddPayload(uint32 serverMapId, uint32 clientMapId, uint32 bossEntry, char const* moduleFolder, char const* moduleId, std::string payload)
    {
        s_payloads.push_back({ serverMapId, clientMapId, bossEntry, moduleFolder, moduleId, std::move(payload) });
    }

    void AddClassification(uint32 serverMapId, uint32 clientMapId, uint32 bossEntry, char const* moduleFolder, char const* moduleId, char const* classification, bool replacementModule, char const* source)
    {
        AddPayload(serverMapId, clientMapId, bossEntry, moduleFolder, moduleId,
            Acore::StringFormat("CLASSIFY|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                clientMapId, bossEntry, moduleFolder, moduleId, classification, replacementModule ? "true" : "false", source, serverMapId, clientMapId));
    }

    void AddTimer(uint32 serverMapId, uint32 clientMapId, uint32 bossEntry, char const* moduleFolder, char const* moduleId, uint32 spellId,
        uint32 firstMs, uint32 cooldownMs, char const* spellName, char const* timerType, char const* visibility, char const* sourceConfigKey, uint32 sourceValueMs)
    {
        AddPayload(serverMapId, clientMapId, bossEntry, moduleFolder, moduleId,
            Acore::StringFormat("TIMER|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|ms|{}|{}",
                clientMapId, bossEntry, moduleFolder, moduleId, spellId,
                MillisecondsToSecondsString(firstMs), MillisecondsToSecondsString(cooldownMs),
                spellName, timerType, visibility, sourceConfigKey, sourceValueMs, serverMapId, clientMapId));
    }

    void AddReplacement(uint32 serverMapId, uint32 clientMapId, uint32 bossEntry, char const* moduleFolder, char const* moduleId,
        uint32 oldSpellId, uint32 newSpellId, char const* visibility, char const* sourceConfigKey, uint32 sourceValue)
    {
        AddPayload(serverMapId, clientMapId, bossEntry, moduleFolder, moduleId,
            Acore::StringFormat("REPLACE|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                clientMapId, bossEntry, moduleFolder, moduleId, oldSpellId, newSpellId, visibility, sourceConfigKey, sourceValue, serverMapId, clientMapId));
    }

    void AddDisabledSpell(uint32 serverMapId, uint32 clientMapId, uint32 bossEntry, char const* moduleFolder, char const* moduleId,
        uint32 spellId, char const* visibility, char const* sourceConfigKey, bool sourceValue)
    {
        AddPayload(serverMapId, clientMapId, bossEntry, moduleFolder, moduleId,
            Acore::StringFormat("DISABLE|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                clientMapId, bossEntry, moduleFolder, moduleId, spellId, visibility, sourceConfigKey, sourceValue ? 1 : 0, serverMapId, clientMapId));
    }

    void AddAddedSeconds(uint32 serverMapId, uint32 clientMapId, uint32 bossEntry, char const* moduleFolder, char const* moduleId,
        uint32 spellId, char const* firstSeconds, char const* cooldownSeconds, char const* spellName, char const* timerType,
        char const* visibility, char const* sourceConfigKey, uint32 sourceValue, char const* sourceUnits)
    {
        AddPayload(serverMapId, clientMapId, bossEntry, moduleFolder, moduleId,
            Acore::StringFormat("ADDED|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                clientMapId, bossEntry, moduleFolder, moduleId, spellId, firstSeconds, cooldownSeconds,
                spellName, timerType, visibility, sourceConfigKey, sourceValue, sourceUnits, serverMapId, clientMapId));
    }

    bool PayloadHasType(PayloadRecord const& payload, char const* payloadType)
    {
        std::string const prefix = std::string(payloadType) + "|";
        return payload.Payload.rfind(prefix, 0) == 0;
    }

    void RebuildPayloads()
    {
        s_payloads.clear();

        if (!s_config.Enabled)
            return;

        if (s_config.SendLeotheras)
        {
            uint32 demonPhaseDelayMs = sConfigMgr->GetOption<uint32>(KEY_LEOTHERAS_DEMON_PHASE_DELAY, 60350u);
            AddClassification(MAP_SSC_SERVER, MAP_SSC_DBM, NPC_LEOTHERAS, "DBM-Serpentshrine", "Leotheras", "TIMER_TUNED", false, KEY_LEOTHERAS_DEMON_PHASE_DELAY);
            AddTimer(MAP_SSC_SERVER, MAP_SSC_DBM, NPC_LEOTHERAS, "DBM-Serpentshrine", "Leotheras", SPELL_DBM_PHASE_TIMER,
                demonPhaseDelayMs, demonPhaseDelayMs, "Demon Phase", "phase", "timer", KEY_LEOTHERAS_DEMON_PHASE_DELAY, demonPhaseDelayMs);
        }

        if (s_config.SendVashj)
        {
            uint32 taintedIntervalMs = std::max<uint32>(1, sConfigMgr->GetOption<uint32>(KEY_VASHJ_TAINTED_ELEMENTAL_INTERVAL, 50000u));
            AddClassification(MAP_SSC_SERVER, MAP_SSC_DBM, NPC_LADY_VASHJ, "DBM-Serpentshrine", "Vashj", "TIMER_TUNED", false, KEY_VASHJ_TAINTED_ELEMENTAL_INTERVAL);
            AddTimer(MAP_SSC_SERVER, MAP_SSC_DBM, NPC_LADY_VASHJ, "DBM-Serpentshrine", "Vashj", SPELL_DBM_TAINTED_ELEMENTAL_TIMER,
                taintedIntervalMs, taintedIntervalMs, "Tainted Elemental", "next", "timer_warning", KEY_VASHJ_TAINTED_ELEMENTAL_INTERVAL, taintedIntervalMs);
        }

        if (s_config.SendMalacrass)
        {
            bool replacementEnabled = sConfigMgr->GetOption<bool>(KEY_HEXLORD_REPLACEMENT_ENABLED, true);
            uint32 replacementSpell = sConfigMgr->GetOption<uint32>(KEY_HEXLORD_REPLACEMENT_SPELL, SPELL_HEXLORD_PSYCHIC_SCREAM);
            uint32 replacementCooldownMs = std::clamp<uint32>(sConfigMgr->GetOption<uint32>(KEY_HEXLORD_REPLACEMENT_COOLDOWN, 15000u), 1000u, 120000u);

            AddClassification(MAP_ZULAMAN_SERVER, MAP_ZULAMAN_DBM, NPC_HEX_LORD_MALACRASS, "DBM-ZulAman", "Malacrass", replacementEnabled ? "SPELL_TUNED" : "STOCK_MATCH", false, KEY_HEXLORD_REPLACEMENT_ENABLED);

            if (replacementEnabled)
            {
                AddReplacement(MAP_ZULAMAN_SERVER, MAP_ZULAMAN_DBM, NPC_HEX_LORD_MALACRASS, "DBM-ZulAman", "Malacrass",
                    SPELL_HEXLORD_MIND_CONTROL, replacementSpell, "suppress_or_replace", KEY_HEXLORD_REPLACEMENT_SPELL, replacementSpell);
                AddTimer(MAP_ZULAMAN_SERVER, MAP_ZULAMAN_DBM, NPC_HEX_LORD_MALACRASS, "DBM-ZulAman", "Malacrass", replacementSpell,
                    replacementCooldownMs, replacementCooldownMs, "Mind Control Replacement", "cd", "timer_warning", KEY_HEXLORD_REPLACEMENT_COOLDOWN, replacementCooldownMs);
            }
        }

        if (s_config.SendNefarian)
        {
            bool mindControlDisabled = sConfigMgr->GetOption<bool>(KEY_NEFARIAN_DISABLE_MIND_CONTROL, false);
            AddClassification(MAP_BWL_SERVER, MAP_BWL_DBM, NPC_NEFARIAN, "DBM-BWL", "Nefarian-Classic", mindControlDisabled ? "MECHANIC_REMOVED" : "STOCK_MATCH", false, KEY_NEFARIAN_DISABLE_MIND_CONTROL);
            if (mindControlDisabled)
                AddDisabledSpell(MAP_BWL_SERVER, MAP_BWL_DBM, NPC_NEFARIAN, "DBM-BWL", "Nefarian-Classic", SPELL_NEFARIAN_SHADOW_COMMAND,
                    "suppress_or_replace", KEY_NEFARIAN_DISABLE_MIND_CONTROL, mindControlDisabled);
        }

        if (s_config.SendSkeram)
        {
            bool useCyclone = sConfigMgr->GetOption<bool>(KEY_SKERAM_USE_CYCLONE, true);
            uint32 cycloneSpell = sConfigMgr->GetOption<uint32>(KEY_SKERAM_CYCLONE_SPELL, SPELL_SKERAM_CYCLONE);
            AddClassification(MAP_AQ40_SERVER, MAP_AQ40_DBM, NPC_PROPHET_SKERAM, "DBM-AQ40", "Skeram", useCyclone ? "SPELL_TUNED" : "STOCK_MATCH", false, KEY_SKERAM_USE_CYCLONE);
            if (useCyclone && cycloneSpell)
                AddReplacement(MAP_AQ40_SERVER, MAP_AQ40_DBM, NPC_PROPHET_SKERAM, "DBM-AQ40", "Skeram",
                    SPELL_SKERAM_TRUE_FULFILLMENT, cycloneSpell, "suppress_or_replace", KEY_SKERAM_CYCLONE_SPELL, cycloneSpell);
        }

        if (s_config.SendBlackMorass)
        {
            uint32 respawnDelayMs = std::min<uint32>(sConfigMgr->GetOption<uint32>(KEY_BLACK_MORASS_GATE_RESPAWN, 150000u), 30u * 60u * 1000u);
            AddClassification(MAP_BLACK_MORASS_SERVER, MAP_BLACK_MORASS_DBM, NPC_INSTANCE_TIMERS, "DBM-Party-BC", "PT", "TIMER_TUNED", false, KEY_BLACK_MORASS_GATE_RESPAWN);
            AddTimer(MAP_BLACK_MORASS_SERVER, MAP_BLACK_MORASS_DBM, NPC_INSTANCE_TIMERS, "DBM-Party-BC", "PT", SPELL_BLACK_MORASS_NEXT_PORTAL,
                respawnDelayMs, respawnDelayMs, "Next Portal", "cd", "timer", KEY_BLACK_MORASS_GATE_RESPAWN, respawnDelayMs);
        }

        if (s_config.SendPathaleon)
        {
            bool replacementEnabled = sConfigMgr->GetOption<bool>(KEY_PATHALEON_REPLACEMENT_ENABLED, false);
            uint32 replacementSpell = sConfigMgr->GetOption<uint32>(KEY_PATHALEON_REPLACEMENT_SPELL, SPELL_PATHALEON_POLYMORPH);
            AddClassification(MAP_MECHANAR_SERVER, MAP_MECHANAR_DBM, NPC_PATHALEON, "DBM-Party-BC", "565", replacementEnabled ? "SPELL_TUNED" : "STOCK_MATCH", false, KEY_PATHALEON_REPLACEMENT_ENABLED);
            if (replacementEnabled && replacementSpell)
            {
                AddReplacement(MAP_MECHANAR_SERVER, MAP_MECHANAR_DBM, NPC_PATHALEON, "DBM-Party-BC", "565",
                    SPELL_PATHALEON_DOMINATION, replacementSpell, "suppress_or_replace", KEY_PATHALEON_REPLACEMENT_SPELL, replacementSpell);
                AddAddedSeconds(MAP_MECHANAR_SERVER, MAP_MECHANAR_DBM, NPC_PATHALEON, "DBM-Party-BC", "565", replacementSpell,
                    "10.00", "27.00", "Mind Control Replacement", "cd", "timer_warning", KEY_PATHALEON_REPLACEMENT_SPELL, replacementSpell, "spellId");
            }
        }
    }

    bool IsThrottled(Player* player, std::size_t count)
    {
        if (!player || s_config.MaxMessagesPerPlayerPerMinute == 0)
            return false;

        uint32 now = GameTime::GetGameTimeMS().count();
        uint64 key = player->GetGUID().GetCounter();
        ThrottleState& state = s_throttle[key];

        if (!state.WindowStartMs || now - state.WindowStartMs >= 60000)
        {
            state.WindowStartMs = now;
            state.SentInWindow = 0;
        }

        if (state.SentInWindow + count > s_config.MaxMessagesPerPlayerPerMinute)
            return true;

        state.SentInWindow += uint32(count);
        return false;
    }

    void SendAddonMessage(Player* player, std::string const& payload)
    {
        if (!player || !player->GetSession())
            return;

        std::string message = s_config.Prefix + "\t" + payload;
        WorldPacket data;
        ChatHandler::BuildChatPacket(data, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
        player->GetSession()->SendPacket(&data);
    }

    bool PayloadMatchesPlayerMap(PayloadRecord const& payload, uint32 currentMap, bool allMaps)
    {
        return allMaps || payload.ServerMapId == currentMap;
    }

    std::size_t CountPayloadsForPlayer(Player* player, bool allMaps)
    {
        if (!player)
            return 0;

        std::size_t count = 0;
        uint32 const currentMap = player->GetMapId();
        for (PayloadRecord const& payload : s_payloads)
        {
            if (PayloadMatchesPlayerMap(payload, currentMap, allMaps))
                ++count;
        }

        return count;
    }
}

void LoadConfig()
{
    s_config.Enabled = sConfigMgr->GetOption<bool>("DBMFTABridge.Enable", true);
    s_config.Debug = sConfigMgr->GetOption<bool>("DBMFTABridge.Debug", false);
    s_config.SendOnLogin = sConfigMgr->GetOption<bool>("DBMFTABridge.SendOnLogin", true);
    s_config.SendOnMapChanged = sConfigMgr->GetOption<bool>("DBMFTABridge.SendOnMapChanged", true);
    s_config.MaxMessagesPerPlayerPerMinute = sConfigMgr->GetOption<uint32>("DBMFTABridge.MaxMessagesPerPlayerPerMinute", 30u);
    s_config.Prefix = SanitizePrefix(sConfigMgr->GetOption<std::string>("DBMFTABridge.Prefix", "FTA1"));
    s_config.SendLeotheras = sConfigMgr->GetOption<bool>("DBMFTABridge.SendLeotheras", true);
    s_config.SendVashj = sConfigMgr->GetOption<bool>("DBMFTABridge.SendVashj", true);
    s_config.SendMalacrass = sConfigMgr->GetOption<bool>("DBMFTABridge.SendMalacrass", true);
    s_config.SendNefarian = sConfigMgr->GetOption<bool>("DBMFTABridge.SendNefarian", true);
    s_config.SendSkeram = sConfigMgr->GetOption<bool>("DBMFTABridge.SendSkeram", true);
    s_config.SendBlackMorass = sConfigMgr->GetOption<bool>("DBMFTABridge.SendBlackMorass", true);
    s_config.SendPathaleon = sConfigMgr->GetOption<bool>("DBMFTABridge.SendPathaleon", true);
    DBMFTABotCallouts::LoadConfig();

    RebuildPayloads();

    if (s_config.Debug)
    {
        LOG_INFO("module", "DBM-FTA Bridge config loaded. Enabled: {}, Prefix: {}, Payloads: {}",
            s_config.Enabled ? "yes" : "no", s_config.Prefix, s_payloads.size());

        for (PayloadRecord const& payload : s_payloads)
            LOG_INFO("module", "DBM-FTA Bridge manifest payload: {}", payload.Payload);
    }
}

std::size_t GetPayloadCount()
{
    return s_payloads.size();
}

bool IsEnabled()
{
    return s_config.Enabled;
}

bool IsDebugEnabled()
{
    return s_config.Debug;
}

bool GetSendOnLogin()
{
    return s_config.SendOnLogin;
}

bool GetSendOnMapChanged()
{
    return s_config.SendOnMapChanged;
}

bool GetSendLeotheras()
{
    return s_config.SendLeotheras;
}

bool GetSendVashj()
{
    return s_config.SendVashj;
}

bool GetSendMalacrass()
{
    return s_config.SendMalacrass;
}

bool GetSendNefarian()
{
    return s_config.SendNefarian;
}

bool GetSendSkeram()
{
    return s_config.SendSkeram;
}

bool GetSendBlackMorass()
{
    return s_config.SendBlackMorass;
}

bool GetSendPathaleon()
{
    return s_config.SendPathaleon;
}

uint32 GetMaxMessagesPerPlayerPerMinute()
{
    return s_config.MaxMessagesPerPlayerPerMinute;
}

std::string const& GetPrefix()
{
    return s_config.Prefix;
}

std::string GetPayloadTypeSummary()
{
    std::size_t classify = 0;
    std::size_t timer = 0;
    std::size_t replace = 0;
    std::size_t disable = 0;
    std::size_t added = 0;
    std::size_t module = 0;

    for (PayloadRecord const& payload : s_payloads)
    {
        if (PayloadHasType(payload, "CLASSIFY"))
            ++classify;
        else if (PayloadHasType(payload, "TIMER"))
            ++timer;
        else if (PayloadHasType(payload, "REPLACE"))
            ++replace;
        else if (PayloadHasType(payload, "DISABLE"))
            ++disable;
        else if (PayloadHasType(payload, "ADDED"))
            ++added;
        else if (PayloadHasType(payload, "MODULE"))
            ++module;
    }

    return Acore::StringFormat("CLASSIFY={}, TIMER={}, REPLACE={}, DISABLE={}, ADDED={}, MODULE={}", classify, timer, replace, disable, added, module);
}

bool SendPayloadToPlayer(Player* player, std::string const& payload)
{
    if (!s_config.Enabled || !player || !player->GetSession())
        return false;

    SendAddonMessage(player, payload);
    return true;
}

std::size_t SendManifestToPlayer(Player* player, bool allMaps, char const* reason)
{
    if (!s_config.Enabled || !player || !player->GetSession())
        return 0;

    std::size_t const selectedCount = CountPayloadsForPlayer(player, allMaps);
    if (!selectedCount)
        return 0;

    if (IsThrottled(player, selectedCount))
    {
        if (s_config.Debug)
            LOG_INFO("module", "DBM-FTA Bridge throttled {} payload(s) to {} for {}.", selectedCount, player->GetName(), reason ? reason : "unknown");
        return 0;
    }

    uint32 const currentMap = player->GetMapId();
    for (PayloadRecord const& payload : s_payloads)
    {
        if (!PayloadMatchesPlayerMap(payload, currentMap, allMaps))
            continue;

        if (s_config.Debug)
            LOG_INFO("module", "DBM-FTA Bridge payload to {} for {}: {}", player->GetName(), reason ? reason : "unknown", payload.Payload);

        SendAddonMessage(player, payload.Payload);
    }

    if (s_config.Debug)
        LOG_INFO("module", "DBM-FTA Bridge sent {} payload(s) to {} for {}.", selectedCount, player->GetName(), reason ? reason : "unknown");

    return selectedCount;
}
}

class dbm_fta_bridge_worldscript : public WorldScript
{
public:
    dbm_fta_bridge_worldscript() : WorldScript("dbm_fta_bridge_worldscript") { }

    void OnAfterConfigLoad(bool reload) override
    {
        DBMFTABridge::LoadConfig();

        if (reload)
            LOG_INFO("module", "DBM-FTA Bridge config reloaded. Payloads: {}", DBMFTABridge::GetPayloadCount());
    }

    void OnStartup() override
    {
        DBMFTABridge::LoadConfig();
        LOG_INFO("module", "DBM-FTA Bridge module loaded. Payloads: {}", DBMFTABridge::GetPayloadCount());
    }
};

class dbm_fta_bridge_playerscript : public PlayerScript
{
public:
    dbm_fta_bridge_playerscript() : PlayerScript("dbm_fta_bridge_playerscript") { }

    void OnPlayerLogin(Player* player) override
    {
        if (DBMFTABridge::GetSendOnLogin())
            DBMFTABridge::SendManifestToPlayer(player, true, "login");
    }

    void OnPlayerMapChanged(Player* player) override
    {
        if (DBMFTABridge::GetSendOnMapChanged())
            DBMFTABridge::SendManifestToPlayer(player, false, "map change");
    }
};

using namespace Acore::ChatCommands;

class dbm_fta_bridge_commandscript : public CommandScript
{
public:
    dbm_fta_bridge_commandscript() : CommandScript("dbm_fta_bridge_commandscript") { }

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable dbmFtaCommandTable =
        {
            { "status", HandleStatusCommand, rbac::RBAC_PERM_COMMAND_DEBUG, Console::Yes },
            { "reload", HandleReloadCommand, rbac::RBAC_PERM_COMMAND_DEBUG, Console::Yes },
            { "send",   HandleSendCommand,   rbac::RBAC_PERM_COMMAND_DEBUG, Console::No  }
        };

        static ChatCommandTable commandTable =
        {
            { "dbmfta", dbmFtaCommandTable }
        };
        return commandTable;
    }

    static bool HandleStatusCommand(ChatHandler* handler)
    {
        handler->PSendSysMessage("DBM-FTA Bridge payloads: {}", DBMFTABridge::GetPayloadCount());
        handler->PSendSysMessage("DBM-FTA Bridge payload types: {}", DBMFTABridge::GetPayloadTypeSummary());
        handler->PSendSysMessage("DBM-FTA Bridge enabled: {}, debug: {}, prefix: {}, throttle: {}/min",
            DBMFTABridge::IsEnabled() ? "true" : "false",
            DBMFTABridge::IsDebugEnabled() ? "true" : "false",
            DBMFTABridge::GetPrefix(),
            DBMFTABridge::GetMaxMessagesPerPlayerPerMinute());
        handler->PSendSysMessage("DBM-FTA Bridge send on login: {}, send on map change: {}",
            DBMFTABridge::GetSendOnLogin() ? "true" : "false",
            DBMFTABridge::GetSendOnMapChanged() ? "true" : "false");
        handler->PSendSysMessage("DBM-FTA Bridge targets: Leotheras={}, Vashj={}, Malacrass={}",
            DBMFTABridge::GetSendLeotheras() ? "true" : "false",
            DBMFTABridge::GetSendVashj() ? "true" : "false",
            DBMFTABridge::GetSendMalacrass() ? "true" : "false");
        handler->PSendSysMessage("DBM-FTA Bridge target batch 2: Nefarian={}, Skeram={}, BlackMorass={}, Pathaleon={}",
            DBMFTABridge::GetSendNefarian() ? "true" : "false",
            DBMFTABridge::GetSendSkeram() ? "true" : "false",
            DBMFTABridge::GetSendBlackMorass() ? "true" : "false",
            DBMFTABridge::GetSendPathaleon() ? "true" : "false");
        handler->PSendSysMessage("DBM-FTA Bot callouts: enabled={}, debug={}, say={}, yell={}, mirror={}, cooldown={}ms, bot cap {}/min, encounter cap {}/min",
            DBMFTABotCallouts::IsEnabled() ? "true" : "false",
            DBMFTABotCallouts::IsDebugEnabled() ? "true" : "false",
            DBMFTABotCallouts::GetUseSay() ? "true" : "false",
            DBMFTABotCallouts::GetUseYell() ? "true" : "false",
            DBMFTABotCallouts::GetSendAddonMirror() ? "true" : "false",
            DBMFTABotCallouts::GetCooldownMs(),
            DBMFTABotCallouts::GetMaxPerBotPerMinute(),
            DBMFTABotCallouts::GetMaxPerEncounterPerMinute());
        handler->PSendSysMessage("DBM-FTA Bridge sends passive FTA1 manifest payloads and whitelisted server-side bot callout mirrors; no broad live timer sync is active.");
        return true;
    }

    static bool HandleReloadCommand(ChatHandler* handler)
    {
        DBMFTABridge::LoadConfig();
        handler->PSendSysMessage("DBM-FTA Bridge config reloaded. Payloads: {}", DBMFTABridge::GetPayloadCount());
        return true;
    }

    static bool HandleSendCommand(ChatHandler* handler)
    {
        Player* player = handler->GetPlayer();
        if (!player)
        {
            handler->SendSysMessage("DBM-FTA Bridge send must be used in game.");
            return false;
        }

        std::size_t sent = DBMFTABridge::SendManifestToPlayer(player, true, "gm command");
        handler->PSendSysMessage("DBM-FTA Bridge sent {} payload(s).", sent);
        return true;
    }
};

void AddSC_mod_dbm_fta_bridge()
{
    new dbm_fta_bridge_worldscript();
    new dbm_fta_bridge_playerscript();
    new dbm_fta_bridge_commandscript();
}


