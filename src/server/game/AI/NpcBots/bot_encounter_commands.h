#ifndef NPCBOT_ENCOUNTER_COMMANDS_H
#define NPCBOT_ENCOUNTER_COMMANDS_H

#include "bot_ai.h"
#include "bpet_ai.h"
#include "ObjectAccessor.h"
#include <map>

// Explicitly released by the encounter, never from a destructor during map teardown.
class BotEncounterCommands
{
public:
    bool Capture(Creature* bot)
    {
        if (!bot || !bot->IsNPCBot() || !bot->GetBotAI())
            return false;

        bot_ai* ai = bot->GetBotAI();
        if (auto it = _states.find(bot->GetGUID()); it != _states.end() &&
            (ai->GetBotCommandState() & ControlMask) != (it->second.Applied & ControlMask))
            return false;
        _states.try_emplace(bot->GetGUID(), State{ ai->GetBotCommandState(), ai->GetBotCommandState() });
        if (Creature* pet = ai->GetBotsPet())
            if (bot_pet_ai* petAI = pet->GetBotPetAI())
                _states.try_emplace(pet->GetGUID(), State{ petAI->GetBotCommandState(), petAI->GetBotCommandState() });
        return true;
    }

    void Applied(Creature* bot)
    {
        if (!bot || !bot->GetBotAI())
            return;

        Record(bot, bot->GetBotAI()->GetBotCommandState());
        if (Creature* pet = bot->GetBotAI()->GetBotsPet())
            if (bot_pet_ai* ai = pet->GetBotPetAI())
                Record(pet, ai->GetBotCommandState());
    }

    bool HasOriginalCommandState(Creature const* bot, uint32 mask) const
    {
        if (!bot)
            return false;

        auto const it = _states.find(bot->GetGUID());
        return it != _states.end() && (it->second.Original & mask);
    }

    void Release(WorldObject const& source)
    {
        for (auto const& [guid, state] : _states)
        {
            if (state.Original == state.Applied)
                continue;
            Creature* unit = ObjectAccessor::GetCreature(source, guid);
            if (!unit)
                continue;

            // A subsequent stop/follow/inaction order supersedes the encounter's hold.
            if (bot_ai* ai = unit->GetBotAI())
            {
                if ((ai->GetBotCommandState() & ControlMask) == (state.Applied & ControlMask))
                    ai->RestoreEncounterCommandState(state.Original);
            }
            else if (bot_pet_ai* ai = unit->GetBotPetAI())
            {
                if ((ai->GetBotCommandState() & ControlMask) == (state.Applied & ControlMask))
                    ai->RestoreEncounterCommandState(state.Original);
            }
        }
        _states.clear();
    }

private:
    static constexpr uint32 ControlMask = BOT_COMMAND_STAY | BOT_COMMAND_FOLLOW | BOT_COMMAND_FULLSTOP |
        BOT_COMMAND_INACTION | BOT_COMMAND_MASK_NOCAST_ANY;
    struct State
    {
        uint32 Original;
        uint32 Applied;
    };

    void Record(Creature* unit, uint32 state)
    {
        if (auto it = _states.find(unit->GetGUID()); it != _states.end())
            it->second.Applied = state;
    }

    std::map<ObjectGuid, State> _states;
};

#endif
