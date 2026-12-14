#ifndef NPCBOT_ENCHANT_H
#define NPCBOT_ENCHANT_H

#include "Define.h"
#include "SharedDefines.h"

class ChatHandler;
class Creature;
class Item;
class Player;
class SpellInfo;
class SpellCastTargets;
struct SpellItemEnchantmentEntry;

namespace BotEnchant
{
    SpellItemEnchantmentEntry const* GetPermanentEnchant(SpellInfo const* spell, Item const* source);
    Creature* ResolveBot(Player* player, SpellCastTargets const& targets);
    SpellCastResult CheckTarget(Player* player, SpellCastTargets const& targets, SpellInfo const* spell,
        Item const* source);
    bool HandleCommand(ChatHandler* handler, uint32 entry, uint32 slot, uint32 itemGuid,
        uint32 spellId, uint32 castCount, uint32 sourceLow, uint32 sourceHigh);
}

#endif
