#include "ScriptMgr.h"
#include "Chat.h"
#include "ChatCommand.h"   
#include "Player.h"
#include "WorldSession.h"
#include "SpellMgr.h"
#include "SpellAuras.h"
#include "Log.h"

using namespace Acore::ChatCommands; 

namespace
{
    static constexpr uint32 SPEED_AURA_ID = 300333;
    static constexpr uint32 MAX_STACKS_CAP = 25u;

    bool ParseStacks(char const* args, uint32& outStacks)
    {
        outStacks = 0;
        if (!args || !*args)
            return false;

        char* end = nullptr;
        long val = std::strtol(args, &end, 10);
        if (end == args || *end != '\0')
            return false;

        if (val < 0)
            val = 0;

        outStacks = static_cast<uint32>(val);
        return true;
    }

    uint8 ClampToAuraStackCap(uint32 requested)
    {
        if (requested > MAX_STACKS_CAP)
            requested = MAX_STACKS_CAP;
        return static_cast<uint8>(requested);
    }

    bool HandleModSpeedCommand(ChatHandler* handler, char const* args)
    {
        WorldSession* session = handler->GetSession();
        if (!session)
            return false;

        // Require admin; GM mode not required
        if (session->GetSecurity() < SEC_ADMINISTRATOR)
        {
            handler->SendSysMessage("You do not have permission to use this command.");
            handler->SetSentErrorMessage(true);
            return false;
        }

        Player* player = session->GetPlayer();
        if (!player)
            return false;

        uint32 stacksRaw = 0;
        if (!ParseStacks(args, stacksRaw))
        {
            handler->SendSysMessage(".mod speed <stacks> (max 25; 0 removes)");
            handler->SetSentErrorMessage(true);
            return false;
        }

        // 0 => remove
        if (stacksRaw == 0)
        {
            if (player->HasAura(SPEED_AURA_ID))
            {
                player->RemoveAurasDueToSpell(SPEED_AURA_ID);
                handler->SendSysMessage(fmt::format("Removed aura {}.", SPEED_AURA_ID).c_str());
            }
            else
            {
                handler->SendSysMessage(fmt::format("Aura {} was not present.", SPEED_AURA_ID).c_str());
            }
            return true;
        }

        if (!sSpellMgr->GetSpellInfo(SPEED_AURA_ID))
        {
            handler->SendSysMessage(fmt::format("Aura {} is not a valid spell on this server.", SPEED_AURA_ID).c_str());
            handler->SetSentErrorMessage(true);
            return false;
        }

        const uint8 stacks = ClampToAuraStackCap(stacksRaw);

        Aura* aura = player->GetAura(SPEED_AURA_ID);
        if (!aura)
        {
            aura = player->AddAura(SPEED_AURA_ID, player);
            if (!aura)
            {
                handler->SendSysMessage(fmt::format(
                    "Applied aura {} with {} stack(s) (Speed +{}%).",
                    SPEED_AURA_ID,
                    static_cast<uint32>(stacks),
                    stacks * 50
                ).c_str());
                handler->SetSentErrorMessage(true);
                return false;
            }
        }

        aura->SetStackAmount(stacks);
        handler->SendSysMessage(fmt::format("Applied aura {} with {} stack(s).", SPEED_AURA_ID, static_cast<uint32>(stacks)).c_str());
        return true;
    }
}

class mod_speed_commands : public CommandScript
{
public:
    mod_speed_commands() : CommandScript("mod_speed_commands") {}

    ChatCommandTable GetCommands() const override
    {
        // Subtable under ".mod"
        static ChatCommandTable modSpeedSubTable =
        {
            // name, handler,      security,            console?
            { "speed", HandleModSpeedCommand, SEC_ADMINISTRATOR, Console::Yes },
        };

        // Root ".mod" group points to the subtable (no handler here)
        static ChatCommandTable rootTable =
        {
            { "mod", modSpeedSubTable },
        };

        return rootTable;
    }
};

void AddSC_mod_speed_commands()
{
    new mod_speed_commands();
}
