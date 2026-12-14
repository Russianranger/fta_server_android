#include "botenchant.h"
#include "bot_ai.h"
#include "botdatamgr.h"
#include "Chat.h"
#include "Creature.h"
#include "DBCStores.h"
#include "Item.h"
#include "ObjectAccessor.h"
#include "Opcodes.h"
#include "Player.h"
#include "Spell.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "WorldPacket.h"
#include "WorldSession.h"

namespace BotEnchant
{
SpellItemEnchantmentEntry const* GetPermanentEnchant(SpellInfo const* spell, Item const* source)
{
    if (!spell || spell->IsPassive() || spell->IsChanneled() || spell->Speed != 0.0f)
        return nullptr;

    SpellItemEnchantmentEntry const* enchant = nullptr;
    for (SpellEffectInfo const& effect : spell->Effects)
    {
        if (!effect.Effect)
            continue;
        // One ordinary permanent enchant only: no temporary enchants, sockets,
        // triggered effects, vellum conversion targets, or other item operations.
        if (effect.Effect != SPELL_EFFECT_ENCHANT_ITEM || enchant)
            return nullptr;
        enchant = sSpellItemEnchantmentStore.LookupEntry(effect.MiscValue);
        if (!enchant || enchant->requiredSkill || enchant->requiredSkillValue)
            return nullptr;
    }

    if (!enchant)
        return nullptr;
    // Armor kits, spellthreads, arcanums and inscriptions can bind the target
    // without requiring a profession. Only allow these through their use item;
    // learned personal enchants (including those sharing an enchant ID) stay excluded.
    if ((enchant->slot & ENCHANTMENT_CAN_SOULBOUND) && !source)
        return nullptr;
    if (source)
    {
        // Validate here as well as at command dispatch: direct item-use packets
        // and cast completion must satisfy the same single-enchant restriction.
        uint32 uses = 0;
        for (auto const& itemSpell : source->GetTemplate()->Spells)
        {
            if (itemSpell.SpellId <= 0)
                continue;
            if (itemSpell.SpellTrigger != ITEM_SPELLTRIGGER_ON_USE || uint32(itemSpell.SpellId) != spell->Id)
                return nullptr;
            ++uses;
        }
        if (uses != 1)
            return nullptr;
    }
    return enchant;
}

Creature* ResolveBot(Player* player, SpellCastTargets const& targets)
{
    if (!player || !player->IsInWorld() || !targets.GetBotEnchantTargetGUID())
        return nullptr;
    Unit* unit = ObjectAccessor::GetUnit(*player, targets.GetBotEnchantTargetGUID());
    return unit && unit->IsNPCBot() ? unit->ToCreature() : nullptr;
}

SpellCastResult CheckTarget(Player* player, SpellCastTargets const& targets, SpellInfo const* spell, Item const* source)
{
    SpellItemEnchantmentEntry const* enchant = GetPermanentEnchant(spell, source);
    Creature* bot = ResolveBot(player, targets);
    if (!enchant || !bot || !bot->GetBotAI() || !bot->GetBotAI()->CanPlayerChangeEquipment(player))
        return SPELL_FAILED_BAD_TARGETS;
    if (!bot->IsAlive())
        return SPELL_FAILED_TARGETS_DEAD;
    if (player->IsInCombat() || bot->IsInCombat())
        return SPELL_FAILED_AFFECTING_COMBAT;
    // Paperdoll enchants do not require proximity or line of sight. Bot
    // resolution and equipment permissions still require the current map.
    if (!player->InSamePhase(bot))
        return SPELL_FAILED_BAD_TARGETS;
    if (BotDataMgr::IsAltBotPendingDespawn(bot->GetEntry()))
        return SPELL_FAILED_BAD_TARGETS;

    Item* item = targets.GetItemTarget();
    if (!item || bot->GetBotAI()->GetEquipsByGuid(targets.GetItemTargetGUID()) != item)
        return SPELL_FAILED_ITEM_GONE;
    if (item->IsInTrade() || item->IsWeaponVellum() || item->IsArmorVellum())
        return SPELL_FAILED_BAD_TARGETS;
    if (enchant->requiredLevel > bot->GetLevel())
        return SPELL_FAILED_LOWLEVEL;
    for (uint8 slot = 0; slot < BOT_INVENTORY_SIZE; ++slot)
        if (bot->GetBotAI()->GetEquips(slot) == item && bot->GetBotAI()->CanChangeEquip(slot))
            return SPELL_CAST_OK;
    return SPELL_FAILED_BAD_TARGETS;
}

bool HandleCommand(ChatHandler* handler, uint32 entry, uint32 slot, uint32 itemGuid,
    uint32 spellId, uint32 castCount, uint32 sourceLow, uint32 sourceHigh)
{
    Player* player = handler->GetPlayer();
    Creature const* found = BotDataMgr::FindBot(entry);
    Unit* unit = found && player && player->IsInWorld() ? ObjectAccessor::GetUnit(*player, found->GetGUID()) : nullptr;
    Creature* bot = unit && unit->IsNPCBot() ? unit->ToCreature() : nullptr;
    SpellInfo const* info = sSpellMgr->GetSpellInfo(spellId);
    if (!player || !bot || !bot->GetBotAI() || slot >= BOT_INVENTORY_SIZE || castCount > 255 ||
        !bot->GetBotAI()->CanPlayerChangeEquipment(player))
        return false;
    ObjectGuid sourceGuid(uint64(sourceLow) | (uint64(sourceHigh) << 32));
    Item* source = sourceGuid ? player->GetItemByGuid(sourceGuid) : nullptr;
    if (sourceGuid && (!source || source->IsInTrade()))
        return false;
    if (!GetPermanentEnchant(info, source))
    {
        handler->SendSysMessage("Use an ordinary permanent enchant spell or an enchant item "
            "(armor kit, spellthread, arcanum, inscription or scroll). "
            "Profession-only and temporary enchants are excluded.");
        return true;
    }
    Item* target = bot->GetBotAI()->GetEquips(uint8(slot));
    if (!target || target->GetGUID().GetCounter() != itemGuid)
    {
        handler->SendSysMessage("That bot's equipment changed. Refresh the paperdoll and try again.");
        bot->GetBotAI()->PaperdollWhisperEquipment(player);
        return true;
    }
    if (player->m_mover != player || player->isPossessing() || player->IsNonMeleeSpellCast(false) ||
        !player->SpellQueue.empty())
    {
        handler->SendSysMessage("Finish or cancel your current cast before enchanting bot equipment.");
        return true;
    }

    if (!source && !player->HasActiveSpell(spellId))
        return false;

    // Reuse the normal handlers, including source-item ownership, skill checks,
    // charges, reagents, cooldowns, cast time and normal cancellation.
    WorldPacket packet(source ? CMSG_USE_ITEM : CMSG_CAST_SPELL);
    if (source)
        packet << uint8(source->GetBagSlot()) << uint8(source->GetSlot()) << uint8(castCount)
            << spellId << source->GetGUID() << uint32(0) << uint8(0);
    else
        packet << uint8(castCount) << spellId << uint8(0);
    packet << uint32(TARGET_FLAG_UNIT | TARGET_FLAG_ITEM);
    packet << bot->GetPackGUID() << target->GetPackGUID();
    if (source)
        player->GetSession()->HandleUseItemOpcode(packet);
    else
        player->GetSession()->HandleCastSpellOpcode(packet);
    return true;
}
}
