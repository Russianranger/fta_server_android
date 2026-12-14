/*
 * NPCBot Creator bridge v4.0.0
 *
 * NPCBOT-ONLY.
 *
 * Commands:
 *   .npcbotcreator status
 *   .npcbotcreator create <native createnew args>
 *   .npcbotcreator list
 *   .npcbotcreator spawn <entry>
 *
 * Creation persists a new NPCBot template through Trickerer's native command.
 * The new template becomes available to the runtime caches after worldserver
 * restart. This bridge never writes NPCBot database rows itself.
 */

#include "botconfig.h"
#include "botdatamgr.h"
#include "Chat.h"
#include "CommandScript.h"
#include "ObjectMgr.h"
#include "WorldSession.h"

#include <algorithm>
#include <string>
#include <vector>

namespace
{
    constexpr char const* NPCBOT_CREATOR_PROTOCOL = "NPCBOTCREATOR";

    bool SendProtocolError(ChatHandler* handler, char const* errorCode)
    {
        if (handler)
        {
            handler->PSendSysMessage("{}|ERROR|{}", NPCBOT_CREATOR_PROTOCOL, errorCode);
            handler->SetSentErrorMessage(true);
        }

        return false;
    }

    bool SendProtocolError(ChatHandler* handler, char const* errorCode, uint32 entry)
    {
        if (handler)
        {
            handler->PSendSysMessage("{}|ERROR|{}|{}", NPCBOT_CREATOR_PROTOCOL, errorCode, entry);
            handler->SetSentErrorMessage(true);
        }

        return false;
    }

    bool RequireGM(ChatHandler* handler)
    {
        if (!handler || !handler->GetSession() ||
            handler->GetSession()->GetSecurity() < SEC_GAMEMASTER)
        {
            if (handler)
            {
                handler->PSendSysMessage(
                    "{}|ERROR|GM_REQUIRED",
                    NPCBOT_CREATOR_PROTOCOL);
                handler->SetSentErrorMessage(true);
            }
            return false;
        }

        return true;
    }

    std::string SanitizeProtocolField(std::string value)
    {
        std::replace_if(value.begin(), value.end(), [](char character)
        {
            return character == '|' || character == '\r' || character == '\n';
        }, ' ');
        return value;
    }
}

class npcbot_creator_bridge_commandscript : public CommandScript
{
public:
    npcbot_creator_bridge_commandscript()
        : CommandScript("npcbot_creator_bridge_commandscript")
    {
    }

    std::vector<Acore::ChatCommands::ChatCommandBuilder> GetCommands() const override
    {
        static Acore::ChatCommands::ChatCommandTable creatorTable =
        {
            { "status", HandleStatus, SEC_GAMEMASTER, Acore::ChatCommands::Console::No },
            { "create", HandleCreate, SEC_GAMEMASTER, Acore::ChatCommands::Console::No },
            { "list",   HandleList,   SEC_GAMEMASTER, Acore::ChatCommands::Console::No },
            { "spawn",  HandleSpawn,  SEC_GAMEMASTER, Acore::ChatCommands::Console::No },
        };

        static Acore::ChatCommands::ChatCommandTable commandTable =
        {
            { "npcbotcreator", creatorTable },
        };

        return commandTable;
    }

private:
    static bool HandleStatus(ChatHandler* handler)
    {
        if (!RequireGM(handler))
            return false;

        bool const spawnEnabled = BotCfg::IsNpcBotSpawnCommandEnabled();

        handler->SetSentErrorMessage(false);
        handler->PSendSysMessage("{}|STATUS|2|1|1|{}|POST_RESTART", NPCBOT_CREATOR_PROTOCOL,
            uint32(spawnEnabled));
        return true;
    }

    static bool HandleCreate(ChatHandler* handler, char const* args)
    {
        if (!RequireGM(handler))
            return false;

        if (!args || !*args)
            return SendProtocolError(handler, "CREATE_ARGS_REQUIRED");

        // IMPORTANT:
        // Do NOT call handler->ParseCommands() here. When this bridge is reached
        // through AzerothCore's addon command transport, `handler` is an
        // AddonChannelCommandHandler and its ParseCommands() expects another
        // addon-protocol envelope. TryExecuteCommand is the already-decoded
        // command dispatcher we actually want.
        handler->SetSentErrorMessage(false);

        bool const dispatched = Acore::ChatCommands::TryExecuteCommand(
            *handler, "npcbot createnew " + std::string(args));

        if (!dispatched || handler->HasSentErrorMessage())
            return SendProtocolError(handler, "NATIVE_CREATE_REJECTED");

        handler->SetSentErrorMessage(false);
        handler->PSendSysMessage("{}|CREATE_OK", NPCBOT_CREATOR_PROTOCOL);
        return true;
    }

    static bool HandleList(ChatHandler* handler)
    {
        if (!RequireGM(handler))
            return false;

        if (!BotDataMgr::AllBotsLoaded())
            return SendProtocolError(handler, "NPCBOT_CACHE_NOT_READY");

        CreatureTemplateContainer const* creatureTemplates = sObjectMgr->GetCreatureTemplates();
        std::vector<uint32> entries;
        entries.reserve(creatureTemplates->size());

        for (auto const& [entry, creatureTemplate] : *creatureTemplates)
        {
            if (entry >= BOT_ENTRY_CREATE_BEGIN && creatureTemplate.IsNPCBot() &&
                BotDataMgr::SelectNpcBotExtras(entry))
            {
                entries.push_back(entry);
            }
        }

        std::sort(entries.begin(), entries.end());

        handler->SetSentErrorMessage(false);
        handler->PSendSysMessage("{}|LIST_BEGIN", NPCBOT_CREATOR_PROTOCOL);

        for (uint32 entry : entries)
        {
            CreatureTemplate const& creatureTemplate = creatureTemplates->at(entry);
            NpcBotExtras const* extras = BotDataMgr::SelectNpcBotExtras(entry);
            if (!extras)
                continue;

            bool const spawned = BotDataMgr::SelectNpcBotData(entry) != nullptr;
            handler->PSendSysMessage("{}|LIST_ITEM|{}|{}|{}|{}", NPCBOT_CREATOR_PROTOCOL, entry,
                SanitizeProtocolField(creatureTemplate.Name), uint32(extras->bclass), uint32(spawned));
        }

        handler->PSendSysMessage("{}|LIST_DONE|{}", NPCBOT_CREATOR_PROTOCOL, uint32(entries.size()));
        return true;
    }

    static bool HandleSpawn(ChatHandler* handler, uint32 entry)
    {
        if (!RequireGM(handler))
            return false;

        if (!entry || entry < BOT_ENTRY_CREATE_BEGIN)
            return SendProtocolError(handler, "INVALID_NPCBOT_ENTRY", entry);

        if (!BotCfg::IsNpcBotSpawnCommandEnabled())
            return SendProtocolError(handler, "SPAWN_DISABLED", entry);

        if (!BotDataMgr::AllBotsLoaded())
            return SendProtocolError(handler, "NPCBOT_CACHE_NOT_READY", entry);

        CreatureTemplateContainer const* creatureTemplates = sObjectMgr->GetCreatureTemplates();
        auto const creatureTemplateItr = creatureTemplates->find(entry);
        if (creatureTemplateItr == creatureTemplates->end())
            return SendProtocolError(handler, "WORLD_RESTART_REQUIRED", entry);

        CreatureTemplate const& creatureTemplate = creatureTemplateItr->second;
        if (!creatureTemplate.IsNPCBot())
            return SendProtocolError(handler, "INVALID_NPCBOT_ENTRY", entry);

        NpcBotExtras const* extras = BotDataMgr::SelectNpcBotExtras(entry);
        if (!extras)
            return SendProtocolError(handler, "NPCBOT_EXTRAS_CACHE_MISSING", entry);

        if (BotDataMgr::SelectNpcBotData(entry))
            return SendProtocolError(handler, "ALREADY_SPAWNED", entry);

        if (!creatureTemplate.GetFirstValidModel())
            return SendProtocolError(handler, "CREATURE_TEMPLATE_MODEL_CACHE_MISSING", entry);

        if (!BotDataMgr::GetBotEquipmentInfo(entry))
            return SendProtocolError(handler, "NPCBOT_EQUIPMENT_CACHE_MISSING", entry);

        bool const requiresAppearance =
            extras->bclass < BOT_CLASS_EX_START || extras->bclass == BOT_CLASS_ARCHMAGE;
        if (requiresAppearance && !BotDataMgr::SelectNpcBotAppearance(entry))
            return SendProtocolError(handler, "NPCBOT_APPEARANCE_CACHE_MISSING", entry);

        handler->SetSentErrorMessage(false);

        bool const dispatched = Acore::ChatCommands::TryExecuteCommand(
            *handler, "npcbot spawn " + std::to_string(entry));

        if (!dispatched || handler->HasSentErrorMessage())
            return SendProtocolError(handler, "NATIVE_SPAWN_REJECTED", entry);

        handler->SetSentErrorMessage(false);
        handler->PSendSysMessage("{}|SPAWNED|{}", NPCBOT_CREATOR_PROTOCOL, entry);
        return true;
    }
};

void AddSC_npc_creator_bridge()
{
    new npcbot_creator_bridge_commandscript();
}
