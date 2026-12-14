#include <algorithm>
#include <array>
#include <chrono>
#include <cerrno>
#include <cctype>
#include <cstdlib>
#include <limits>
#include <memory>
#include <mutex>
#include <unordered_set>
#include <sstream>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "Bag.h"
#include "Chat.h"
#include "CommandScript.h"
#include "Creature.h"
#include "CreatureData.h"
#include "Group.h"
#include "DatabaseEnv.h"
#include "Item.h"
#include "Map.h"
#include "ObjectMgr.h"
#include "Opcodes.h"
#include "Player.h"
#include "SharedDefines.h"
#include "ScriptMgr.h"
#include "Errors.h"
#include "Spell.h"
#include "SpellAuras.h"
#include "SpellMgr.h"
#include "StringFormat.h"
#include "WorldPacket.h"
#include "bot_ai.h"
#include "botconfig.h"
#include "botdatamgr.h"
#include "botmgr.h"
#include "botspell.h"
#include "RaceMgr.h"

using namespace Acore::ChatCommands;

namespace
{
    static constexpr std::size_t MAX_NPCBOT_RENAME_BYTES = MAX_PET_NAME * 4;
    static constexpr uint32 PAPERDOLL_BULK_SYNC_STEP_MS = 120;
    static std::unordered_map<uint32, uint32> PaperdollBulkSyncGenerations;

    struct StoredConsumableRow
    {
        uint64 id = 0;
        uint32 ownerGuid = 0;
        uint32 ownerAccount = 0;
        uint32 itemEntry = 0;
        uint32 itemCount = 0;
    };

    static uint32 GetOwnerGuidLow(Player const* player)
    {
        return player ? player->GetGUID().GetCounter() : 0;
    }

    static uint32 GetOwnerAccountId(Player const* player)
    {
        return player && player->GetSession() ? player->GetSession()->GetAccountId() : 0;
    }

    static std::string NormalizeToken(std::string_view token)
    {
        std::string out(token.begin(), token.end());
        for (size_t i = 0; i < out.size(); ++i)
            out[i] = char(std::tolower(static_cast<unsigned char>(out[i])));
        return out;
    }

    static std::vector<std::string> TokenizeCommandArgs(char const* args)
    {
        std::vector<std::string> tokens;

        if (!args)
            return tokens;

        std::istringstream stream(args);
        std::string token;
        while (stream >> token)
            tokens.push_back(token);

        return tokens;
    }

    static bool TryParseUInt32(std::string const& text, uint32& value)
    {
        value = 0;

        if (text.empty())
            return false;

        for (char c : text)
            if (!std::isdigit(static_cast<unsigned char>(c)))
                return false;

        errno = 0;
        char* end = nullptr;
        unsigned long long parsed = std::strtoull(text.c_str(), &end, 10);
        if (errno == ERANGE || !end || *end != '\0' || parsed > std::numeric_limits<uint32>::max())
            return false;

        value = uint32(parsed);
        return true;
    }

    static bool IsBotBuffConsumable(ItemTemplate const* proto)
    {
        return proto && proto->Class == ITEM_CLASS_CONSUMABLE && (proto->SubClass == 2 || proto->SubClass == 3 || proto->SubClass == 4 || proto->SubClass == 5);
    }

    static std::string GetQualityColorHex(uint32 quality)
    {
        switch (quality)
        {
        case ITEM_QUALITY_POOR:      return "ff9d9d9d";
        case ITEM_QUALITY_NORMAL:    return "ffffffff";
        case ITEM_QUALITY_UNCOMMON:  return "ff1eff00";
        case ITEM_QUALITY_RARE:      return "ff0070dd";
        case ITEM_QUALITY_EPIC:      return "ffa335ee";
        case ITEM_QUALITY_LEGENDARY: return "ffff8000";
        case ITEM_QUALITY_ARTIFACT:  return "ffe6cc80";
        case ITEM_QUALITY_HEIRLOOM:  return "ffe6cc80";
        default:                     return "ffffffff";
        }
    }

    static std::string BuildClientItemLink(Player* player, uint32 itemEntry, uint32 quality, std::string const& name)
    {
        uint32 linkLevel = player ? player->GetLevel() : 80;
        return Acore::StringFormat(
            "|c{}|Hitem:{}:0:0:0:0:0:0:{}|h[{}]|h|r",
            GetQualityColorHex(quality),
            itemEntry,
            linkLevel,
            name
        );
    }

    static bool TryParseBotSlot(std::string_view token, uint8& slot)
    {
        std::string key = NormalizeToken(token);

        if (key == "mainhand" || key == "mh")
            slot = BOT_SLOT_MAINHAND;
        else if (key == "offhand" || key == "oh" || key == "secondaryhand")
            slot = BOT_SLOT_OFFHAND;
        else if (key == "ranged" || key == "relic")
            slot = BOT_SLOT_RANGED;
        else if (key == "head")
            slot = BOT_SLOT_HEAD;
        else if (key == "shoulders" || key == "shoulder")
            slot = BOT_SLOT_SHOULDERS;
        else if (key == "chest")
            slot = BOT_SLOT_CHEST;
        else if (key == "waist")
            slot = BOT_SLOT_WAIST;
        else if (key == "legs")
            slot = BOT_SLOT_LEGS;
        else if (key == "feet")
            slot = BOT_SLOT_FEET;
        else if (key == "wrist")
            slot = BOT_SLOT_WRIST;
        else if (key == "hands" || key == "hand")
            slot = BOT_SLOT_HANDS;
        else if (key == "back" || key == "cloak")
            slot = BOT_SLOT_BACK;
        else if (key == "body" || key == "shirt")
            slot = BOT_SLOT_BODY;
        else if (key == "finger1" || key == "ring1")
            slot = BOT_SLOT_FINGER1;
        else if (key == "finger2" || key == "ring2")
            slot = BOT_SLOT_FINGER2;
        else if (key == "trinket1")
            slot = BOT_SLOT_TRINKET1;
        else if (key == "trinket2")
            slot = BOT_SLOT_TRINKET2;
        else if (key == "neck")
            slot = BOT_SLOT_NECK;
        else
            return false;

        return true;
    }

    static Creature* FindOwnedBotByEntry(Player* player, uint32 botEntry)
    {
        if (!player || !player->HaveBot())
            return nullptr;

        BotMap const* map = player->GetBotMgr()->GetBotMap();
        if (!map)
            return nullptr;

        for (BotMap::const_iterator itr = map->begin(); itr != map->end(); ++itr)
        {
            Creature* bot = itr->second;
            if (!bot)
                continue;

            if (bot->GetEntry() == botEntry)
                return bot;
        }

        return nullptr;
    }

    static char const* GetHireResultToken(NpcBotHireResult result)
    {
        switch (result)
        {
        case NpcBotHireResult::SUCCESS:          return "OK";
        case NpcBotHireResult::BERSERK:          return "BERSERK";
        case NpcBotHireResult::HAS_OWNER:        return "OWNED";
        case NpcBotHireResult::MAX_BOTS:         return "BOT_LIMIT";
        case NpcBotHireResult::NOT_ENOUGH_MONEY: return "MONEY";
        case NpcBotHireResult::MAX_CLASS_BOTS:   return "CLASS_LIMIT";
        case NpcBotHireResult::MIN_LEVEL:        return "LEVEL";
        case NpcBotHireResult::MAX_ACCOUNT_BOTS: return "ACCOUNT_LIMIT";
        case NpcBotHireResult::MAX_ACCOUNT_HERO_BOTS: return "HERO_ACCOUNT_LIMIT";
        case NpcBotHireResult::NOT_AVAILABLE:    return "NOT_AVAILABLE";
        case NpcBotHireResult::FAILED:           return "FAILED";
        }

        return "FAILED";
    }

    static bool IsHireCatalogCandidate(Player const* player, Creature const* bot)
    {
        if (!player || !bot || !bot->IsNPCBot() || !bot->GetBotAI() || !bot->IsAlive() ||
            bot->IsTempBot() || bot->IsSummon() || bot->IsWandererBot() ||
            bot->GetBotAI()->GetBotOwnerGuid() || bot->HasAura(BERSERK) ||
            !BotCfg::IsClassEnabled(bot->GetBotClass()))
            return false;

        if (BotCfg::FilterRaces() && bot->GetBotClass() < BOT_CLASS_EX_START &&
            (bot->GetRaceMask() & sRaceMgr->GetPlayableRaceMask()) &&
            !(bot->GetRaceMask() & ((player->GetRaceMask() & sRaceMgr->GetAllianceRaceMask()) ?
                sRaceMgr->GetAllianceRaceMask() : sRaceMgr->GetHordeRaceMask())))
            return false;

        return true;
    }

    static Creature* FindHireCatalogBot(Player const* player, uint32 botEntry)
    {
        Creature const* bot = BotDataMgr::FindBot(botEntry);
        if (!IsHireCatalogCandidate(player, bot))
            return nullptr;

        return const_cast<Creature*>(bot);
    }

    static void WhisperHireInfo(Creature* bot, Player* player, char const* prefix, NpcBotHireInfo const& info)
    {
        if (!bot || !player)
            return;

        bot->Whisper(Acore::StringFormat("{} {} {} {} {} {} {}",
            prefix,
            bot->GetEntry(),
            GetHireResultToken(info.result),
            info.cost,
            uint32(info.requiredLevel),
            info.current,
            info.limit), LANG_UNIVERSAL, player);
    }

    static void WhisperHireCatalogLine(Creature* sender, Player* player, char const* prefix, uint8 botClass,
        uint32 count, uint32 cost)
    {
        if (!sender || !player)
            return;

        sender->Whisper(Acore::StringFormat("{} {} {} {}", prefix, uint32(botClass), count, cost),
            LANG_UNIVERSAL, player);
    }

    static void WhisperHireCatalogItem(Creature* sender, Player* player, Creature* bot)
    {
        if (!sender || !player || !bot)
            return;

        sender->Whisper(Acore::StringFormat("BOTDOLL_HIRE_LIST_ITEM {} {} {} {} {} {} {} {} {} {}",
            bot->GetEntry(),
            uint32(bot->GetBotClass()),
            uint32(bot->GetRace()),
            uint32(bot->GetGender()),
            GetHireResultToken(NpcBotHireResult::SUCCESS),
            BotCfg::GetNpcBotCostHire(player->GetLevel(), bot->GetBotClass()),
            0,
            0,
            0,
            bot->GetName()), LANG_UNIVERSAL, player);
    }

    static std::vector<Creature*> CollectOwnedBots(Player* player)
    {
        std::vector<Creature*> bots;

        if (!player || !player->HaveBot())
            return bots;

        BotMap const* map = player->GetBotMgr()->GetBotMap();
        if (!map)
            return bots;

        bots.reserve(map->size());

        for (BotMap::const_iterator itr = map->begin(); itr != map->end(); ++itr)
        {
            Creature* bot = itr->second;
            if (!bot || !bot->IsNPCBot() || !bot->GetBotAI())
                continue;

            bots.push_back(bot);
        }

        std::sort(bots.begin(), bots.end(), [](Creature const* a, Creature const* b)
            {
                std::string const an = NormalizeToken(a ? a->GetName() : "");
                std::string const bn = NormalizeToken(b ? b->GetName() : "");

                if (an != bn)
                    return an < bn;

                return (a ? a->GetEntry() : 0) < (b ? b->GetEntry() : 0);
            });

        return bots;
    }

    static Item* FindPlayerItemByLuaBagSlot(Player* player, uint32 luaBag, uint32 luaSlot)
    {
        if (!player || luaSlot == 0)
            return nullptr;

        if (luaBag == 0)
        {
            if (luaSlot > (INVENTORY_SLOT_ITEM_END - INVENTORY_SLOT_ITEM_START))
                return nullptr;

            return player->GetItemByPos(INVENTORY_SLOT_BAG_0, INVENTORY_SLOT_ITEM_START + (luaSlot - 1));
        }

        if (luaBag >= 1 && luaBag <= 4)
        {
            uint8 bagInventorySlot = INVENTORY_SLOT_BAG_START + (luaBag - 1);
            if (Bag const* bag = player->GetBagByPos(bagInventorySlot))
            {
                if (luaSlot > bag->GetBagSize())
                    return nullptr;

                return player->GetItemByPos(bagInventorySlot, luaSlot - 1);
            }
        }

        return nullptr;
    }

    static bool ResolveClientBagSlot(Player* player, uint32 clientBag, uint32 clientSlot, uint8& serverBag, uint8& serverSlot)
    {
        if (!player)
            return false;

        if (clientBag == 0)
        {
            uint32 backpackSlots = (INVENTORY_SLOT_ITEM_END - INVENTORY_SLOT_ITEM_START);
            if (clientSlot < 1 || clientSlot > backpackSlots)
                return false;

            serverBag = INVENTORY_SLOT_BAG_0;
            serverSlot = uint8(INVENTORY_SLOT_ITEM_START + (clientSlot - 1));
            return true;
        }

        if (clientBag >= 1 && clientBag <= 4)
        {
            uint8 bagPos = uint8(INVENTORY_SLOT_BAG_START + (clientBag - 1));
            Bag* bag = player->GetBagByPos(bagPos);
            if (!bag)
                return false;

            if (clientSlot < 1 || clientSlot > bag->GetBagSize())
                return false;

            serverBag = bagPos;
            serverSlot = uint8(clientSlot - 1);
            return true;
        }

        return false;
    }

    static uint32 EquipResultCode(BotEquipResult result)
    {
        return static_cast<uint32>(result);
    }

    static char const* GetBotClassToken(Creature* bot)
    {
        if (!bot || !bot->GetBotAI())
            return "UNKNOWN";

        switch (bot->GetBotAI()->GetBotClass())
        {
        case BOT_CLASS_WARRIOR:      return "WARRIOR";
        case BOT_CLASS_PALADIN:      return "PALADIN";
        case BOT_CLASS_HUNTER:       return "HUNTER";
        case BOT_CLASS_ROGUE:        return "ROGUE";
        case BOT_CLASS_PRIEST:       return "PRIEST";
        case BOT_CLASS_DEATH_KNIGHT: return "DEATHKNIGHT";
        case BOT_CLASS_SHAMAN:       return "SHAMAN";
        case BOT_CLASS_MAGE:         return "MAGE";
        case BOT_CLASS_WARLOCK:      return "WARLOCK";
        case BOT_CLASS_DRUID:        return "DRUID";
        case BOT_CLASS_BM:           return "BM";
        case BOT_CLASS_SPHYNX:       return "SPHYNX";
        case BOT_CLASS_ARCHMAGE:     return "ARCHMAGE";
        case BOT_CLASS_DREADLORD:    return "DREADLORD";
        case BOT_CLASS_SPELLBREAKER: return "SPELLBREAKER";
        case BOT_CLASS_DARK_RANGER:  return "DARK_RANGER";
        case BOT_CLASS_NECROMANCER:  return "NECROMANCER";
        case BOT_CLASS_SEA_WITCH:    return "SEA_WITCH";
        case BOT_CLASS_CRYPT_LORD:   return "CRYPT_LORD";
        default:                     return "UNKNOWN";
        }
    }

    static char const* GetBotSpecToken(Creature* bot)
    {
        if (!bot || !bot->GetBotAI())
            return "DEFAULT";

        switch (bot->GetBotAI()->GetSpec())
        {
        case BOT_SPEC_WARRIOR_ARMS:          return "ARMS";
        case BOT_SPEC_WARRIOR_FURY:          return "FURY";
        case BOT_SPEC_WARRIOR_PROTECTION:    return "PROTECTION";
        case BOT_SPEC_PALADIN_HOLY:          return "HOLY";
        case BOT_SPEC_PALADIN_PROTECTION:    return "PROTECTION";
        case BOT_SPEC_PALADIN_RETRIBUTION:   return "RETRIBUTION";
        case BOT_SPEC_HUNTER_BEASTMASTERY:   return "BEASTMASTERY";
        case BOT_SPEC_HUNTER_MARKSMANSHIP:   return "MARKSMANSHIP";
        case BOT_SPEC_HUNTER_SURVIVAL:       return "SURVIVAL";
        case BOT_SPEC_ROGUE_ASSASINATION:    return "ASSASSINATION";
        case BOT_SPEC_ROGUE_COMBAT:          return "COMBAT";
        case BOT_SPEC_ROGUE_SUBTLETY:        return "SUBTLETY";
        case BOT_SPEC_PRIEST_DISCIPLINE:     return "DISCIPLINE";
        case BOT_SPEC_PRIEST_HOLY:           return "HOLY";
        case BOT_SPEC_PRIEST_SHADOW:         return "SHADOW";
        case BOT_SPEC_DK_BLOOD:              return "BLOOD";
        case BOT_SPEC_DK_FROST:              return "FROST";
        case BOT_SPEC_DK_UNHOLY:             return "UNHOLY";
        case BOT_SPEC_SHAMAN_ELEMENTAL:      return "ELEMENTAL";
        case BOT_SPEC_SHAMAN_ENHANCEMENT:    return "ENHANCEMENT";
        case BOT_SPEC_SHAMAN_RESTORATION:    return "RESTORATION";
        case BOT_SPEC_MAGE_ARCANE:           return "ARCANE";
        case BOT_SPEC_MAGE_FIRE:             return "FIRE";
        case BOT_SPEC_MAGE_FROST:            return "FROST";
        case BOT_SPEC_WARLOCK_AFFLICTION:    return "AFFLICTION";
        case BOT_SPEC_WARLOCK_DEMONOLOGY:    return "DEMONOLOGY";
        case BOT_SPEC_WARLOCK_DESTRUCTION:   return "DESTRUCTION";
        case BOT_SPEC_DRUID_BALANCE:         return "BALANCE";
        case BOT_SPEC_DRUID_FERAL:           return "FERAL";
        case BOT_SPEC_DRUID_RESTORATION:     return "RESTORATION";
        default:                             return "DEFAULT";
        }
    }

    static bool IsBotInPlayerGroup(Player* player, Creature* bot)
    {
        if (!player || !bot)
            return false;

        Group* group = player->GetGroup();
        return group && group->IsMember(bot->GetGUID());
    }

    static bool CanAccessBotPaperdoll(ChatHandler* handler, Player* player, Creature* bot)
    {
        if (!handler || !player || !bot || !bot->IsNPCBot() || !bot->GetBotAI())
            return false;

        if (!bot->IsInWorld())
        {
            handler->SendErrorMessage("botdoll: {} is not currently spawned.", bot->GetName());
            return false;
        }

        if (!player->IsInWorld())
        {
            handler->SendErrorMessage("botdoll: you are not currently in world.");
            return false;
        }

        if (bot->GetMapId() != player->GetMapId())
        {
            handler->SendErrorMessage("botdoll: {} is not on your current map.", bot->GetName());
            return false;
        }

        return true;
    }

    static char const* GetNpcBotRenameFailureReason(PetNameInvalidReason reason)
    {
        switch (reason)
        {
        case PET_NAME_TOO_SHORT:             return "too short";
        case PET_NAME_TOO_LONG:              return "too long";
        case PET_NAME_MIXED_LANGUAGES:       return "invalid characters";
        case PET_NAME_PROFANE:               return "profane";
        case PET_NAME_RESERVED:              return "reserved";
        case PET_NAME_THREE_CONSECUTIVE:     return "three consecutive letters";
        case PET_NAME_INVALID_SPACE:         return "spaces are not allowed";
        case PET_NAME_CONSECUTIVE_SPACES:    return "consecutive spaces";
        default:                             return "invalid";
        }
    }

    static void WhisperRenameFailure(Creature* bot, Player* player, uint32 botEntry, char const* reason)
    {
        if (!bot || !player)
            return;

        bot->Whisper(Acore::StringFormat("BOTDOLL_RENAME_FAIL {} {}", botEntry, reason ? reason : "invalid"), LANG_UNIVERSAL, player);
    }

    static void SendNpcBotCreatureQueryResponse(Player* player, CreatureTemplate const* creatureInfo)
    {
        if (!player || !creatureInfo)
            return;

        WorldPacket data(SMSG_CREATURE_QUERY_RESPONSE, 100);
        data << uint32(creatureInfo->Entry);
        data << creatureInfo->Name;
        data << uint8(0) << uint8(0) << uint8(0);
        data << creatureInfo->SubName;
        data << creatureInfo->IconName;
        data << uint32(creatureInfo->type_flags);
        data << uint32(creatureInfo->type);
        data << uint32(creatureInfo->family);
        data << uint32(creatureInfo->rank);
        data << uint32(creatureInfo->KillCredit[0]);
        data << uint32(creatureInfo->KillCredit[1]);

        for (uint8 i = 0; i < 4; ++i)
            data << uint32(creatureInfo->GetModelByIdx(i) ? creatureInfo->GetModelByIdx(i)->CreatureDisplayID : 0);

        data << float(creatureInfo->ModHealth);
        data << float(creatureInfo->ModMana);
        data << uint8(creatureInfo->RacialLeader);

        if (CreatureQuestItemList const* items = sObjectMgr->GetCreatureQuestItemList(creatureInfo->Entry))
            for (std::size_t i = 0; i < MAX_CREATURE_QUEST_ITEMS; ++i)
                data << (i < items->size() ? uint32((*items)[i]) : uint32(0));
        else
            for (std::size_t i = 0; i < MAX_CREATURE_QUEST_ITEMS; ++i)
                data << uint32(0);

        data << uint32(creatureInfo->movementId);
        player->SendDirectMessage(&data);
    }

    static void RefreshNpcBotNameForVisibleClients(Creature* bot, CreatureTemplate const* creatureInfo)
    {
        if (!bot || !creatureInfo || !bot->IsInWorld() || !bot->GetMap())
            return;

        for (MapReference const& ref : bot->GetMap()->GetPlayers())
        {
            Player* player = ref.GetSource();
            if (player && player->IsInWorld() && player->HaveAtClient(bot))
                SendNpcBotCreatureQueryResponse(player, creatureInfo);
        }

        bot->DestroyForVisiblePlayers();
        bot->UpdateObjectVisibility(true);
    }

    static bool RenameNpcBotCreature(Creature* bot, std::string const& name)
    {
        if (!bot || BotDataMgr::IsAltBotEntry(bot->GetEntry()))
            return false;

        CreatureTemplate const* creatureInfo = sObjectMgr->GetCreatureTemplate(bot->GetEntry());
        if (!creatureInfo)
            return false;

        WorldDatabasePreparedStatement* stmt = WorldDatabase.GetPreparedStatement(WORLD_UPD_NPCBOT_NAME);
        stmt->SetData(0, name);
        stmt->SetData(1, bot->GetEntry());
        WorldDatabase.DirectExecute(stmt);

        if (WorldDatabase.Query("SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'creature_template_npcbot_appearance' AND COLUMN_NAME = 'name' LIMIT 1"))
        {
            std::string escapedName = name;
            WorldDatabase.EscapeString(escapedName);
            WorldDatabase.DirectExecute("UPDATE creature_template_npcbot_appearance SET `name` = '{}' WHERE entry = {}", escapedName, bot->GetEntry());
        }

        CreatureTemplate* mutableCreatureInfo = const_cast<CreatureTemplate*>(creatureInfo);
        mutableCreatureInfo->Name = name;
        mutableCreatureInfo->InitializeQueryData();

        bot->SetName(name);
        RefreshNpcBotNameForVisibleClients(bot, mutableCreatureInfo);
        return true;
    }

    static std::string FormatPaperdollFloat(float value, uint8 precision = 1)
    {
        std::ostringstream out;
        out.setf(std::ios_base::fixed);
        out.precision(precision);
        out << value;
        return out.str();
    }

    static void WhisperPaperdollStat(Creature* bot, Player* player, char const* key, int32 value)
    {
        if (!bot || !player || !key || !*key)
            return;

        bot->Whisper(Acore::StringFormat("BOTDOLL_STAT {} {} {}", bot->GetEntry(), key, value), LANG_UNIVERSAL, player);
    }

    static void WhisperPaperdollStat(Creature* bot, Player* player, char const* key, uint32 value)
    {
        WhisperPaperdollStat(bot, player, key, int32(value));
    }

    static void WhisperPaperdollStat(Creature* bot, Player* player, char const* key, float value, uint8 precision = 1)
    {
        if (!bot || !player || !key || !*key)
            return;

        bot->Whisper(Acore::StringFormat("BOTDOLL_STAT {} {} {}", bot->GetEntry(), key, FormatPaperdollFloat(value, precision)), LANG_UNIVERSAL, player);
    }

    static float CalculatePaperdollDps(float minDamage, float maxDamage, uint32 attackTimeMs)
    {
        if (attackTimeMs == 0)
            return 0.0f;

        float const speed = float(attackTimeMs) / 1000.0f;
        if (speed <= 0.0f)
            return 0.0f;

        return ((minDamage + maxDamage) * 0.5f) / speed;
    }

    static uint32 GetPaperdollHighestVisibleSpellPower(Creature* bot)
    {
        if (!bot)
            return 0;

        int32 value = bot->SpellBaseDamageBonusDone(SPELL_SCHOOL_MASK_MAGIC);
        value = std::max<int32>(value, bot->SpellBaseDamageBonusDone(SPELL_SCHOOL_MASK_HOLY));
        value = std::max<int32>(value, bot->SpellBaseDamageBonusDone(SPELL_SCHOOL_MASK_FIRE));
        value = std::max<int32>(value, bot->SpellBaseDamageBonusDone(SPELL_SCHOOL_MASK_NATURE));
        value = std::max<int32>(value, bot->SpellBaseDamageBonusDone(SPELL_SCHOOL_MASK_FROST));
        value = std::max<int32>(value, bot->SpellBaseDamageBonusDone(SPELL_SCHOOL_MASK_SHADOW));
        value = std::max<int32>(value, bot->SpellBaseDamageBonusDone(SPELL_SCHOOL_MASK_ARCANE));

        value = std::max<int32>(value, bot->SpellBaseHealingBonusDone(SPELL_SCHOOL_MASK_MAGIC));
        value = std::max<int32>(value, bot->SpellBaseHealingBonusDone(SPELL_SCHOOL_MASK_HOLY));
        value = std::max<int32>(value, bot->SpellBaseHealingBonusDone(SPELL_SCHOOL_MASK_FIRE));
        value = std::max<int32>(value, bot->SpellBaseHealingBonusDone(SPELL_SCHOOL_MASK_NATURE));
        value = std::max<int32>(value, bot->SpellBaseHealingBonusDone(SPELL_SCHOOL_MASK_FROST));
        value = std::max<int32>(value, bot->SpellBaseHealingBonusDone(SPELL_SCHOOL_MASK_SHADOW));
        value = std::max<int32>(value, bot->SpellBaseHealingBonusDone(SPELL_SCHOOL_MASK_ARCANE));

        return uint32(std::max<int32>(value, 0));
    }

    static uint32 CalculatePaperdollSpellPower(Creature* bot)
    {
        if (!bot || !bot->GetBotAI())
            return 0;

        return GetPaperdollHighestVisibleSpellPower(bot);
    }

    static float CalculatePaperdollCritChance(Creature* bot)
    {
        if (!bot || !bot->GetBotAI())
            return 0.0f;

        float const botCrit = bot->GetCreatureCritChance();

        float meleeCrit = botCrit;
        meleeCrit += bot->GetTotalAuraModifier(SPELL_AURA_MOD_WEAPON_CRIT_PERCENT);
        meleeCrit += bot->GetTotalAuraModifier(SPELL_AURA_MOD_CRIT_PCT);

        float spellCrit = float(bot->m_baseSpellCritChance) + botCrit;
        float schoolCrit = 0.0f;
        for (uint8 school = SPELL_SCHOOL_HOLY; school < MAX_SPELL_SCHOOL; ++school)
            schoolCrit = std::max<float>(schoolCrit, bot->GetTotalAuraModifierByMiscMask(SPELL_AURA_MOD_SPELL_CRIT_CHANCE_SCHOOL, 1u << school));

        spellCrit += schoolCrit;

        return std::max({ 0.0f, meleeCrit, spellCrit });
    }

    static void WhisperBotStats(Creature* bot, Player* player)
    {
        if (!bot || !player || !bot->GetBotAI())
            return;

        bot->Whisper(Acore::StringFormat("BOTDOLL_STATS_CLEAR {}", bot->GetEntry()), LANG_UNIVERSAL, player);

        uint32 count = 0;
        auto statI = [&](char const* key, int32 value)
        {
            WhisperPaperdollStat(bot, player, key, value);
            ++count;
        };
        auto statU = [&](char const* key, uint32 value)
        {
            WhisperPaperdollStat(bot, player, key, value);
            ++count;
        };
        auto statF = [&](char const* key, float value, uint8 precision = 1)
        {
            WhisperPaperdollStat(bot, player, key, value, precision);
            ++count;
        };

        statU("level", bot->GetLevel());
        statU("health", bot->GetMaxHealth());
        statI("mana", bot->GetMaxPower(POWER_MANA));

        statI("strength", BotMgr::GetBotStat(bot, STAT_STRENGTH));
        statI("agility", BotMgr::GetBotStat(bot, STAT_AGILITY));
        statI("stamina", BotMgr::GetBotStat(bot, STAT_STAMINA));
        statI("intellect", BotMgr::GetBotStat(bot, STAT_INTELLECT));
        statI("spirit", BotMgr::GetBotStat(bot, STAT_SPIRIT));

        statU("armor", bot->GetArmor());
        statU("defense", bot->GetDefenseSkillValue());
        statI("melee_ap", bot->GetTotalAttackPowerValue(BASE_ATTACK));
        statI("ranged_ap", bot->GetTotalAttackPowerValue(RANGED_ATTACK));
        statU("spell_power", CalculatePaperdollSpellPower(bot));

        statF("crit", CalculatePaperdollCritChance(bot), 2);
        statF("hit", std::max<float>(-bot->GetCreatureMissChance(), 0.0f), 2);
        statU("expertise", bot->GetBotAI()->GetBotExpertise());
        statI("haste", bot->GetBotAI()->GetHaste());
        statF("armor_pen", bot->GetBotAI()->GetBotArmorPenetrationCoef(), 2);
        statF("dodge", bot->GetUnitDodgeChance(), 2);
        statF("parry", bot->GetUnitParryChance(), 2);
        statF("block", bot->GetUnitBlockChance(), 2);
        statU("block_value", bot->GetShieldBlockValue());

        uint32 const mainSpeedMs = bot->GetAttackTime(BASE_ATTACK);
        float const mainMin = bot->GetFloatValue(UNIT_FIELD_MINDAMAGE);
        float const mainMax = bot->GetFloatValue(UNIT_FIELD_MAXDAMAGE);
        statF("main_speed", float(mainSpeedMs) / 1000.0f, 2);
        statF("main_dps", CalculatePaperdollDps(mainMin, mainMax, mainSpeedMs), 1);

        if (bot->haveOffhandWeapon())
        {
            uint32 const offSpeedMs = bot->GetAttackTime(OFF_ATTACK);
            float const offMin = bot->GetFloatValue(UNIT_FIELD_MINOFFHANDDAMAGE);
            float const offMax = bot->GetFloatValue(UNIT_FIELD_MAXOFFHANDDAMAGE);
            statF("off_speed", float(offSpeedMs) / 1000.0f, 2);
            statF("off_dps", CalculatePaperdollDps(offMin, offMax, offSpeedMs), 1);
        }

        uint32 const rangedSpeedMs = bot->GetAttackTime(RANGED_ATTACK);
        float const rangedMin = bot->GetFloatValue(UNIT_FIELD_MINRANGEDDAMAGE);
        float const rangedMax = bot->GetFloatValue(UNIT_FIELD_MAXRANGEDDAMAGE);
        if (rangedSpeedMs > 0 && (rangedMin > 0.0f || rangedMax > 0.0f))
            statF("ranged_dps", CalculatePaperdollDps(rangedMin, rangedMax, rangedSpeedMs), 1);

        statU("holy_res", bot->GetResistance(SPELL_SCHOOL_HOLY));
        statU("fire_res", bot->GetResistance(SPELL_SCHOOL_FIRE));
        statU("nature_res", bot->GetResistance(SPELL_SCHOOL_NATURE));
        statU("frost_res", bot->GetResistance(SPELL_SCHOOL_FROST));
        statU("shadow_res", bot->GetResistance(SPELL_SCHOOL_SHADOW));
        statU("arcane_res", bot->GetResistance(SPELL_SCHOOL_ARCANE));

        bot->Whisper(Acore::StringFormat("BOTDOLL_STATS_END {} {}", bot->GetEntry(), count), LANG_UNIVERSAL, player);
    }

    static void WhisperRosterLine(Creature* bot, Player* player, bool includeAltProgress = true)
    {
        if (!bot || !player || !bot->GetBotAI())
            return;

        bot->GetBotAI()->PaperdollWhisperIdentity(player);
        std::pair<float, float> scores = bot->GetBotAI()->GetBotGearScores();
        uint32 totalGearScore = uint32(scores.first);

        std::string msg = "BOTDOLL_ROSTER ";
        msg += std::to_string(bot->GetEntry());
        msg += " ";
        msg += std::to_string(totalGearScore);
        msg += " ";
        msg += GetBotClassToken(bot);
        msg += " ";
        msg += GetBotSpecToken(bot);
        msg += " ";
        msg += (IsBotInPlayerGroup(player, bot) ? "1" : "0");
        msg += " ";
        msg += std::to_string(bot->GetBotAI()->GetBotRoles());

        bot->Whisper(msg, LANG_UNIVERSAL, player);
        bot->Whisper(Acore::StringFormat("BOTDOLL_LEVEL {} {}", bot->GetEntry(), uint32(bot->GetLevel())),
            LANG_UNIVERSAL, player);

        NpcBotAltProgress altProgress;
        if (includeAltProgress && BotDataMgr::GetAltBotProgress(bot->GetEntry(), player, altProgress))
        {
            bot->Whisper(Acore::StringFormat("BOTDOLL_ALTBOT_XP {} {} {} {} {} {}",
                bot->GetEntry(), uint32(altProgress.level), altProgress.xp, altProgress.nextLevelXP,
                uint32(altProgress.levelCap), uint32(altProgress.canGainXP)), LANG_UNIVERSAL, player);
        }
    }

    static void WhisperConsumableClear(Creature* bot, Player* player)
    {
        if (bot && player)
            bot->Whisper("BOTDOLL_CONSUMABLE_CLEAR", LANG_UNIVERSAL, player);
    }

    static void WhisperConsumableRow(Creature* bot, Player* player, StoredConsumableRow const& row)
    {
        if (!bot || !player)
            return;

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(row.itemEntry);
        if (!IsBotBuffConsumable(proto))
            return;

        std::string link = BuildClientItemLink(player, row.itemEntry, proto->Quality, proto->Name1);
        std::string msg = Acore::StringFormat("BOTDOLL_CONSUMABLE {} {} {}", row.id, row.itemCount, link);
        bot->Whisper(msg, LANG_UNIVERSAL, player);
    }

    static void WhisperConsumableEnd(Creature* bot, Player* player, uint32 count)
    {
        if (!bot || !player)
            return;

        bot->Whisper(Acore::StringFormat("BOTDOLL_CONSUMABLE_END {}", count), LANG_UNIVERSAL, player);
    }

    static char const* ConsumableStatusCategoryForSubclass(uint32 subClass)
    {
        switch (subClass)
        {
        case 2: return "ELIXIR";
        case 3: return "FLASK";
        case 4: return "SCROLL";
        case 5: return "FOOD";
        default: return nullptr;
        }
    }

    static std::string ToLowerAscii(std::string text)
    {
        for (char& c : text)
            c = char(std::tolower(static_cast<unsigned char>(c)));

        return text;
    }

    static char const* ConsumableStatusCategoryForAuraName(std::string const& name)
    {
        if (name.empty())
            return nullptr;

        std::string lower = ToLowerAscii(name);

        if (lower.find("flask") != std::string::npos)
            return "FLASK";

        if (lower.find("elixir") != std::string::npos)
            return "ELIXIR";

        if (lower.find("scroll") != std::string::npos)
            return "SCROLL";

        // Most food items end in a Well Fed aura rather than an item-named aura.
        // Keep this deliberately narrow so normal class/stat buffs are not shown as food.
        if (lower.find("well fed") != std::string::npos ||
            lower.find("food") != std::string::npos ||
            lower.find("drink") != std::string::npos ||
            lower.find("fed") != std::string::npos)
            return "FOOD";

        return nullptr;
    }

    static bool ItemTemplateHasOnUseSpell(ItemTemplate const* proto, uint32 spellId)
    {
        if (!proto || !spellId)
            return false;

        for (uint8 i = 0; i != MAX_ITEM_PROTO_SPELLS; ++i)
        {
            _Spell const& spellData = proto->Spells[i];
            if (spellData.SpellId == spellId && spellData.SpellTrigger == ITEM_SPELLTRIGGER_ON_USE)
                return true;
        }

        return false;
    }

    static bool FillConsumableStatusItem(uint32 requestedEntry, uint32& itemEntry, uint32& quality, uint32& subClass, std::string& name)
    {
        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(requestedEntry);
        if (!IsBotBuffConsumable(proto))
            return false;

        itemEntry = requestedEntry;
        quality = proto->Quality;
        subClass = proto->SubClass;
        name = proto->Name1;
        return itemEntry != 0 && ConsumableStatusCategoryForSubclass(subClass) != nullptr;
    }

    static bool TryPreferredConsumableItemForSpell(uint32 preferredItemEntry, uint32 spellId, uint32& itemEntry, uint32& quality, uint32& subClass, std::string& name)
    {
        if (!preferredItemEntry || !spellId)
            return false;

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(preferredItemEntry);
        if (!IsBotBuffConsumable(proto) || !ItemTemplateHasOnUseSpell(proto, spellId))
            return false;

        return FillConsumableStatusItem(preferredItemEntry, itemEntry, quality, subClass, name);
    }

    static bool TryPreferredConsumableItemForCategory(uint32 preferredItemEntry, char const* category, uint32& itemEntry, uint32& quality, uint32& subClass, std::string& name)
    {
        if (!preferredItemEntry || !category)
            return false;

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(preferredItemEntry);
        if (!IsBotBuffConsumable(proto))
            return false;

        char const* preferredCategory = ConsumableStatusCategoryForSubclass(proto->SubClass);
        if (!preferredCategory || std::string_view(preferredCategory) != std::string_view(category))
            return false;

        return FillConsumableStatusItem(preferredItemEntry, itemEntry, quality, subClass, name);
    }

    static bool LookupConsumableItemForSpell(uint32 spellId, uint32 preferredItemEntry, uint32& itemEntry, uint32& quality, uint32& subClass, std::string& name)
    {
        itemEntry = 0;
        quality = ITEM_QUALITY_NORMAL;
        subClass = 0;
        name.clear();

        if (!spellId)
            return false;

        // When a bot just used a stored consumable, prefer that exact item.
        // This prevents duplicate spell rows from resolving to PTR/vendor/test items such as Flaskataur flasks.
        if (TryPreferredConsumableItemForSpell(preferredItemEntry, spellId, itemEntry, quality, subClass, name))
            return true;

        QueryResult result = WorldDatabase.Query(Acore::StringFormat(
            "SELECT entry, name, Quality, subclass "
            "FROM item_template "
            "WHERE class = {} AND subclass IN (2, 3, 4, 5) AND "
            "(spellid_1 = {} OR spellid_2 = {} OR spellid_3 = {} OR spellid_4 = {} OR spellid_5 = {}) "
            "ORDER BY "
            "CASE "
            "WHEN subclass = 3 AND LOWER(name) LIKE 'flask of %' THEN 0 "
            "WHEN LOWER(name) LIKE 'flaskataur%' THEN 2 "
            "ELSE 1 END ASC, "
            "Quality DESC, ItemLevel DESC, entry ASC LIMIT 1",
            uint32(ITEM_CLASS_CONSUMABLE),
            spellId, spellId, spellId, spellId, spellId));

        if (!result)
            return false;

        Field* fields = result->Fetch();
        if (!fields)
            return false;

        itemEntry = fields[0].Get<uint32>();
        name = fields[1].Get<std::string>();
        quality = fields[2].Get<uint32>();
        subClass = fields[3].Get<uint32>();

        return itemEntry != 0 && ConsumableStatusCategoryForSubclass(subClass) != nullptr;
    }

    static void WhisperConsumableStatusClear(Creature* bot, Player* player)
    {
        if (bot && player)
            bot->Whisper("BOTDOLL_CONSUMABLE_STATUS_CLEAR", LANG_UNIVERSAL, player);
    }

    static void WhisperConsumableStatusRow(Creature* bot, Player* player, char const* category, uint32 spellId, int32 remainingMs, uint8 stacks, uint32 itemEntry, uint32 quality, std::string const& name)
    {
        if (!bot || !player || !category || !spellId || !itemEntry)
            return;

        std::string link = BuildClientItemLink(player, itemEntry, quality, name);
        std::string msg = Acore::StringFormat(
            "BOTDOLL_CONSUMABLE_STATUS {} {} {} {} {} {} {}",
            category,
            spellId,
            remainingMs,
            uint32(stacks),
            itemEntry,
            quality,
            link);

        bot->Whisper(msg, LANG_UNIVERSAL, player);
    }

    static void WhisperConsumableStatusSpellRow(Creature* bot, Player* player, char const* category, uint32 spellId, int32 remainingMs, uint8 stacks, std::string const& name)
    {
        if (!bot || !player || !category || !spellId || name.empty())
            return;

        std::string msg = Acore::StringFormat(
            "BOTDOLL_CONSUMABLE_STATUS_SPELL {} {} {} {} {}",
            category,
            spellId,
            remainingMs,
            uint32(stacks),
            name);

        bot->Whisper(msg, LANG_UNIVERSAL, player);
    }

    static void WhisperActiveConsumableStatuses(Creature* bot, Player* player, uint32 preferredStatusItemEntry = 0)
    {
        WhisperConsumableStatusClear(bot, player);

        if (!bot || !player)
            return;

        std::vector<uint32> sentSpellIds;
        Unit::AuraMap const& auras = bot->GetOwnedAuras();

        for (Unit::AuraMap::const_iterator itr = auras.begin(); itr != auras.end(); ++itr)
        {
            Aura const* aura = itr->second;
            if (!aura || aura->IsPassive())
                continue;

            AuraApplication const* auraApplication = aura->GetApplicationOfTarget(bot->GetGUID());
            if (!auraApplication || !auraApplication->IsPositive())
                continue;

            SpellInfo const* spellInfo = aura->GetSpellInfo();
            if (!spellInfo || !spellInfo->Id)
                continue;

            uint32 spellId = spellInfo->Id;
            if (std::find(sentSpellIds.begin(), sentSpellIds.end(), spellId) != sentSpellIds.end())
                continue;

            uint32 itemEntry = 0;
            uint32 quality = ITEM_QUALITY_NORMAL;
            uint32 subClass = 0;
            std::string itemName;
            if (LookupConsumableItemForSpell(spellId, preferredStatusItemEntry, itemEntry, quality, subClass, itemName))
            {
                char const* category = ConsumableStatusCategoryForSubclass(subClass);
                if (!category)
                    continue;

                sentSpellIds.push_back(spellId);
                WhisperConsumableStatusRow(bot, player, category, spellId, aura->GetDuration(), aura->GetStackAmount(), itemEntry, quality, itemName);
                continue;
            }

            std::string spellName = spellInfo->SpellName[0];
            char const* category = ConsumableStatusCategoryForAuraName(spellName);
            if (!category)
                continue;

            if (TryPreferredConsumableItemForCategory(preferredStatusItemEntry, category, itemEntry, quality, subClass, itemName))
            {
                sentSpellIds.push_back(spellId);
                WhisperConsumableStatusRow(bot, player, category, spellId, aura->GetDuration(), aura->GetStackAmount(), itemEntry, quality, itemName);
                continue;
            }

            sentSpellIds.push_back(spellId);
            WhisperConsumableStatusSpellRow(bot, player, category, spellId, aura->GetDuration(), aura->GetStackAmount(), spellName);
        }
    }

    // Hold a logical reservation, never a mutex, while waiting for the database. The world/session
    // thread stays in the command until completion, so inventory and logout cannot interleave.
    class ConsumableReservation
    {
    public:
        explicit ConsumableReservation(uint32 owner) : _owner(owner)
        {
            std::lock_guard<std::mutex> lock(_mutex);
            _acquired = _owners.insert(owner).second;
        }

        ~ConsumableReservation()
        {
            if (_acquired)
            {
                std::lock_guard<std::mutex> lock(_mutex);
                _owners.erase(_owner);
            }
        }

        explicit operator bool() const { return _acquired; }
        ConsumableReservation(ConsumableReservation const&) = delete;
        ConsumableReservation& operator=(ConsumableReservation const&) = delete;

    private:
        uint32 _owner;
        bool _acquired = false;
        inline static std::mutex _mutex;
        inline static std::unordered_set<uint32> _owners;
    };

    static bool CommitConsumableTransaction(CharacterDatabaseTransaction trans, uint32 owner, std::string& error)
    {
        // Existing inventory autosaves share this FIFO. Multiple workers could commit an older
        // snapshot after this transfer, so fail closed unless that ordering is guaranteed.
        if (CharacterDatabase.GetAsyncThreadCount() != 1)
        {
            error = "The consumable bank requires CharacterDatabase.WorkerThreads = 1.";
            return false;
        }

        auto tokenResult = CharacterDatabase.Query(
            CharacterDatabase.GetPreparedStatement(CHAR_SEL_BOT_CONSUMABLE_TOKEN));
        if (!tokenResult)
        {
            error = "The consumable bank database is unavailable. Please try again.";
            return false;
        }

        std::string const token = tokenResult->Fetch()[0].Get<std::string>();
        auto* receipt = CharacterDatabase.GetPreparedStatement(CHAR_REP_BOT_CONSUMABLE_RECEIPT);
        receipt->SetData(0, owner);
        receipt->SetData(1, token);
        trans->Append(receipt);

        // Deliberately wait for acknowledgement before publishing live inventory or starting a cast.
        // Moving this to a session callback requires an inventory lock and durable logout recovery.
        if (CharacterDatabase.AsyncCommitTransaction(trans).m_future.get())
            return true;

        auto* query = CharacterDatabase.GetPreparedStatement(CHAR_SEL_BOT_CONSUMABLE_RECEIPT);
        query->SetData(0, owner);
        query->SetData(1, token);
        auto result = CharacterDatabase.Query(query);
        // SELECT EXISTS always returns a row. Continuing without knowing whether COMMIT succeeded
        // could save stale live inventory over the durable transfer. Follow the core's fail-closed DB policy.
        ASSERT(result, "Cannot resolve consumable transaction acknowledgement for owner {}", owner);
        if (result->Fetch()[0].Get<bool>())
            return true;

        error = "The consumable bank could not save this operation. Nothing was transferred or used.";
        return false;
    }

    static void AppendInventorySnapshot(CharacterDatabaseTransaction trans, Player* player, Item const* item,
        uint16 position, uint32 count)
    {
        item->SaveToDBSnapshot(trans, count);
        uint8 const bag = uint8(position >> 8);
        // A newly equipped bag may not have reached an autosave yet. Persist its identity too.
        if (bag != INVENTORY_SLOT_BAG_0)
        {
            Bag const* container = player->GetBagByPos(bag);
            AppendInventorySnapshot(trans, player, container, container->GetPos(), container->GetCount());
        }
        auto* inventory = CharacterDatabase.GetPreparedStatement(CHAR_REP_INVENTORY_ITEM);
        inventory->SetData(0, player->GetGUID().GetRawValue());
        inventory->SetData(1, bag == INVENTORY_SLOT_BAG_0 ? 0 : player->GetBagByPos(bag)->GetGUID().GetCounter());
        inventory->SetData(2, uint8(position));
        inventory->SetData(3, item->GetGUID().GetCounter());
        trans->Append(inventory);
    }

    static void AppendBankDebit(CharacterDatabaseTransaction trans, StoredConsumableRow const& row, bool withdrawAll)
    {
        auto* stmt = CharacterDatabase.GetPreparedStatement(withdrawAll || row.itemCount == 1 ?
            CHAR_DEL_BOT_CONSUMABLE : CHAR_UPD_BOT_CONSUMABLE);
        stmt->SetData(0, row.ownerGuid);
        stmt->SetData(1, row.id);
        trans->Append(stmt);
    }

    static bool LoadStoredConsumableRow(uint32 ownerGuid, uint64 bankId, StoredConsumableRow& row)
    {
        auto* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_BOT_CONSUMABLE);
        stmt->SetData(0, ownerGuid);
        stmt->SetData(1, bankId);
        auto result = CharacterDatabase.Query(stmt);

        if (!result)
            return false;

        Field* fields = result->Fetch();
        if (!fields)
            return false;

        row.id = fields[0].Get<uint64>();
        row.ownerGuid = fields[1].Get<uint32>();
        row.ownerAccount = fields[2].Get<uint32>();
        row.itemEntry = fields[3].Get<uint32>();
        row.itemCount = fields[4].Get<uint32>();
        return true;
    }

    static std::vector<StoredConsumableRow> CollectStoredConsumables(uint32 ownerGuid)
    {
        std::vector<StoredConsumableRow> rows;

        auto* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_BOT_CONSUMABLES);
        stmt->SetData(0, ownerGuid);
        auto result = CharacterDatabase.Query(stmt);

        if (!result)
            return rows;

        do
        {
            Field* fields = result->Fetch();
            if (!fields)
                continue;

            StoredConsumableRow row;
            row.id = fields[0].Get<uint64>();
            row.ownerGuid = fields[1].Get<uint32>();
            row.ownerAccount = fields[2].Get<uint32>();
            row.itemEntry = fields[3].Get<uint32>();
            row.itemCount = fields[4].Get<uint32>();

            ItemTemplate const* proto = sObjectMgr->GetItemTemplate(row.itemEntry);
            if (!IsBotBuffConsumable(proto) || row.itemCount == 0)
                continue;

            rows.push_back(row);
        } while (result->NextRow());

        return rows;
    }

    static void WhisperStoredConsumables(Creature* bot, Player* player, uint32 preferredStatusItemEntry = 0)
    {
        if (!bot || !player)
            return;

        uint32 ownerGuid = GetOwnerGuidLow(player);
        std::vector<StoredConsumableRow> rows = CollectStoredConsumables(ownerGuid);

        WhisperActiveConsumableStatuses(bot, player, preferredStatusItemEntry);
        WhisperConsumableClear(bot, player);

        for (StoredConsumableRow const& row : rows)
            WhisperConsumableRow(bot, player, row);

        WhisperConsumableEnd(bot, player, uint32(rows.size()));
    }

    static bool CastBotStoredConsumable(Creature* bot, StoredConsumableRow const& row, std::string& error)
    {
        if (!bot)
            return false;

        if (bot->HasUnitState(UNIT_STATE_CASTING))
            return false;

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(row.itemEntry);
        if (!row.itemCount || !IsBotBuffConsumable(proto) || !bot_ai::CanUseConsumable(proto, bot))
            return false;

        SpellCastTargets targets;
        targets.SetUnitTarget(bot);

        bool paid = false;
        auto payBeforeStart = [&]() -> SpellCastResult
        {
            if (!paid)
            {
                auto trans = CharacterDatabase.BeginTransaction();
                AppendBankDebit(trans, row, false);
                paid = CommitConsumableTransaction(trans, row.ownerGuid, error);
            }
            return paid ? SPELL_CAST_OK : SPELL_FAILED_ERROR;
        };

        uint8 spellCount = 0;
        for (uint8 i = 0; i != MAX_ITEM_PROTO_SPELLS; ++i)
        {
            _Spell const& spellData = proto->Spells[i];
            if (!spellData.SpellId || spellData.SpellTrigger != ITEM_SPELLTRIGGER_ON_USE)
                continue;

            SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(spellData.SpellId);
            if (!spellInfo)
                continue;

            Spell* spell = new Spell(bot, spellInfo, (spellCount > 0) ? TRIGGERED_FULL_MASK : TRIGGERED_NONE);
            if (spell->prepare(&targets, nullptr, payBeforeStart) == SPELL_CAST_OK)
                ++spellCount;
            if (!error.empty())
                break;
        }

        return spellCount > 0;
    }

    static bool DepositConsumable(Player* player, uint32 luaBag, uint32 luaSlot, uint32 requestedCount, uint32& depositedCount, std::string& error)
    {
        depositedCount = 0;

        if (!player)
        {
            error = "Player context missing.";
            return false;
        }

        ConsumableReservation reservation(GetOwnerGuidLow(player));
        if (!reservation)
        {
            error = "Another consumable bank operation is pending.";
            return false;
        }

        Item* item = FindPlayerItemByLuaBagSlot(player, luaBag, luaSlot);
        if (!item)
        {
            error = Acore::StringFormat("Item not found at bag {} slot {}.", luaBag, luaSlot);
            return false;
        }

        if (item->IsInTrade())
        {
            error = "That item is currently in trade.";
            return false;
        }

        if (item->IsBag() || item->IsNotEmptyBag())
        {
            error = "Bags cannot be deposited here.";
            return false;
        }

        ItemTemplate const* proto = item->GetTemplate();
        if (!IsBotBuffConsumable(proto))
        {
            error = "Only elixirs, flasks, scrolls, and food can be deposited here.";
            return false;
        }

        // The bank stores entry/count, so accepting instance-specific data would discard it on withdrawal.
        if (item->IsWrapped() || item->GetItemRandomPropertyId() || item->GetUInt32Value(ITEM_FIELD_DURATION))
        {
            error = "Wrapped, randomized, or temporary items cannot be stored in this bank.";
            return false;
        }
        for (uint8 slot = 0; slot < MAX_ENCHANTMENT_SLOT; ++slot)
            if (item->GetEnchantmentId(EnchantmentSlot(slot)))
            {
                error = "Enchanted items cannot be stored in this bank.";
                return false;
            }

        uint32 const currentCount = item->GetCount();
        if (!currentCount)
        {
            error = "That item stack is empty.";
            return false;
        }

        uint32 count = requestedCount ? std::min<uint32>(requestedCount, currentCount) : currentCount;
        if (!count)
        {
            error = "Deposit amount must be at least 1.";
            return false;
        }

        uint32 ownerGuid = GetOwnerGuidLow(player);
        uint32 ownerAccount = GetOwnerAccountId(player);
        uint32 entry = item->GetEntry();

        uint8 serverBag = 0;
        uint8 serverSlot = 0;
        if (!ResolveClientBagSlot(player, luaBag, luaSlot, serverBag, serverSlot))
        {
            error = "Failed to resolve the item position.";
            return false;
        }

        CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();
        auto* credit = CharacterDatabase.GetPreparedStatement(CHAR_INS_BOT_CONSUMABLE);
        credit->SetData(0, ownerGuid);
        credit->SetData(1, ownerAccount);
        credit->SetData(2, entry);
        credit->SetData(3, count);
        trans->Append(credit);

        if (count == currentCount)
        {
            item->DeleteFromInventoryDB(trans);
            item->DeleteFromDB(trans);
        }
        else
            AppendInventorySnapshot(trans, player, item, item->GetPos(), currentCount - count);

        if (!CommitConsumableTransaction(trans, ownerGuid, error))
            return false;

        if (count == currentCount)
            player->DestroyItem(serverBag, serverSlot, true);
        else
        {
            // Update the selected stack only; another identical stack may have different metadata.
            item->SetCount(currentCount - count);
            item->SetState(ITEM_CHANGED, player);
            item->SendUpdateToPlayer(player);
            player->ItemRemovedQuestCheck(entry, count);
        }

        depositedCount = count;
        return true;
    }

    static bool WithdrawStoredConsumableAll(Player* player, uint32 ownerGuid, uint64 bankId, uint32& withdrawnEntry, uint32& withdrawnCount, std::string& error)
    {
        withdrawnEntry = 0;
        withdrawnCount = 0;

        if (!player)
        {
            error = "Player context missing.";
            return false;
        }

        ConsumableReservation reservation(ownerGuid);
        if (!reservation)
        {
            error = "Another consumable bank operation is pending.";
            return false;
        }

        StoredConsumableRow row;
        if (!LoadStoredConsumableRow(ownerGuid, bankId, row))
        {
            error = "Stored consumable not found.";
            return false;
        }

        if (!row.itemEntry || !row.itemCount)
        {
            error = "Stored consumable row is empty.";
            return false;
        }

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(row.itemEntry);
        if (!IsBotBuffConsumable(proto))
        {
            error = "Stored item is no longer a valid bot consumable.";
            return false;
        }

        ItemPosCountVec dest;
        InventoryResult msg = player->CanStoreNewItem(NULL_BAG, NULL_SLOT, dest, row.itemEntry, row.itemCount);
        if (msg != EQUIP_ERR_OK)
        {
            player->SendEquipError(msg, nullptr, nullptr, row.itemEntry);
            error = "Not enough bag space.";
            return false;
        }

        // Allocate every output before committing. StoreItem then publishes these same GUIDs;
        // a restart between commit and publication loads the already persisted inventory.
        std::vector<std::unique_ptr<Item>> items;
        auto trans = CharacterDatabase.BeginTransaction();
        for (ItemPosCount const& destination : dest)
        {
            std::unique_ptr<Item> item(Item::CreateItem(row.itemEntry, destination.count, player));
            if (!item)
            {
                error = "Failed to create the withdrawn item stack.";
                return false;
            }
            if (proto->Bonding == BIND_WHEN_PICKED_UP || proto->Bonding == BIND_QUEST_ITEM)
                item->SetBinding(true);

            if (Item* existing = player->GetItemByPos(destination.pos))
                AppendInventorySnapshot(trans, player, existing, destination.pos,
                    existing->GetCount() + destination.count);
            else
                AppendInventorySnapshot(trans, player, item.get(), destination.pos, destination.count);
            items.push_back(std::move(item));
        }
        AppendBankDebit(trans, row, true);
        if (!CommitConsumableTransaction(trans, ownerGuid, error))
            return false;

        Item* stored = nullptr;
        for (std::size_t i = 0; i < dest.size(); ++i)
            stored = player->StoreItem(ItemPosCountVec{dest[i]}, items[i].release(), true);

        player->ItemAddedQuestCheck(row.itemEntry, row.itemCount);
        player->UpdateAchievementCriteria(ACHIEVEMENT_CRITERIA_TYPE_OWN_ITEM, row.itemEntry, row.itemCount);
        sScriptMgr->OnPlayerStoreNewItem(player, stored, row.itemCount);
        player->SendNewItem(stored, row.itemCount, true, false);

        withdrawnEntry = row.itemEntry;
        withdrawnCount = row.itemCount;
        return true;
    }
}

class npcbot_paperdoll_commandscript : public CommandScript
{
public:
    npcbot_paperdoll_commandscript() : CommandScript("npcbot_paperdoll_commandscript") {}

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable botDollCommandTable =
        {
            { "hirelist", HandleHireListCommand, SEC_PLAYER, Console::No },
            { "hireinfo", HandleHireInfoCommand, SEC_PLAYER, Console::No },
            { "hire", HandleHireCommand, SEC_PLAYER, Console::No },
            { "evaluate", HandleEvaluateCommand, SEC_PLAYER, Console::No },
            { "equip", HandleEquipCommand, SEC_PLAYER, Console::No },
            { "unequip", HandleUnequipCommand, SEC_PLAYER, Console::No },
            { "runeforge", HandleRuneforgeCommand, SEC_PLAYER, Console::No },
            { "sync", HandleSyncCommand, SEC_PLAYER, Console::No },
            { "roster", HandleRosterCommand, SEC_PLAYER, Console::No },
            { "rename", HandleRenameCommand, SEC_PLAYER, Console::No },
            { "invite", HandleInviteCommand, SEC_PLAYER, Console::No },
            { "inviteall", HandleInviteAllCommand, SEC_PLAYER, Console::No },
            { "uninvite", HandleUninviteCommand, SEC_PLAYER, Console::No },
            { "syncall", HandleSyncAllCommand, SEC_PLAYER, Console::No },
            { "stats", HandleStatsCommand, SEC_PLAYER, Console::No },
            { "consumables", HandleConsumablesCommand, SEC_PLAYER, Console::No },
            { "consume", HandleConsumeCommand, SEC_PLAYER, Console::No },
            { "withdraw", HandleWithdrawCommand, SEC_PLAYER, Console::No },
            { "deposit", HandleDepositCommand, SEC_PLAYER, Console::No },
        };

        static ChatCommandTable commandTable =
        {
            { "botdoll", botDollCommandTable }
        };

        return commandTable;
    }

    static bool HandleHireListCommand(ChatHandler* handler, Optional<uint32> botClass)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        std::vector<Creature*> candidates;
        std::array<uint32, BOT_CLASS_END> counts{};

        {
            std::shared_lock lock(*BotDataMgr::GetLock());
            for (Creature const* constBot : BotDataMgr::GetExistingNPCBots())
            {
                if (!IsHireCatalogCandidate(player, constBot))
                    continue;

                Creature* bot = const_cast<Creature*>(constBot);
                candidates.push_back(bot);
                ++counts[bot->GetBotClass()];
            }
        }

        if (candidates.empty())
        {
            handler->PSendSysMessage("BOTDOLL_HIRE_CATALOG_EMPTY");
            return true;
        }

        Creature* sender = candidates.front();
        if (!botClass)
        {
            sender->Whisper("BOTDOLL_HIRE_CLASSES_BEGIN", LANG_UNIVERSAL, player);
            for (uint8 currentClass = BOT_CLASS_WARRIOR; currentClass < BOT_CLASS_END; ++currentClass)
            {
                if (!counts[currentClass] || !BotCfg::IsClassEnabled(currentClass))
                    continue;

                uint32 classCount = 0;
                if (player->HaveBot() && BotCfg::GetMaxClassBots())
                {
                    for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
                    {
                        (void)guid;
                        if (bot && bot->GetBotClass() == currentClass)
                            ++classCount;
                    }

                    if (classCount >= BotCfg::GetMaxClassBots())
                        continue;
                }

                WhisperHireCatalogLine(sender, player, "BOTDOLL_HIRE_CLASS", currentClass, counts[currentClass],
                    BotCfg::GetNpcBotCostHire(player->GetLevel(), currentClass));
            }
            sender->Whisper("BOTDOLL_HIRE_CLASSES_END", LANG_UNIVERSAL, player);
            return true;
        }

        if (*botClass < BOT_CLASS_WARRIOR || *botClass >= BOT_CLASS_END || !BotCfg::IsClassEnabled(*botClass))
        {
            handler->PSendSysMessage("BOTDOLL_HIRE_CATALOG_EMPTY");
            return true;
        }

        sender->Whisper(Acore::StringFormat("BOTDOLL_HIRE_LIST_BEGIN {}", *botClass), LANG_UNIVERSAL, player);
        uint32 itemCount = 0;
        for (Creature* bot : candidates)
        {
            if (bot->GetBotClass() != *botClass)
                continue;

            WhisperHireCatalogItem(sender, player, bot);
            ++itemCount;
        }
        sender->Whisper(Acore::StringFormat("BOTDOLL_HIRE_LIST_END {} {}", *botClass, itemCount),
            LANG_UNIVERSAL, player);
        return true;
    }

    static bool HandleHireInfoCommand(ChatHandler* handler, uint32 botEntry)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        Creature* bot = FindHireCatalogBot(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("BOTDOLL_HIRE_UNAVAILABLE {}", botEntry);
            return true;
        }

        bot_ai* ai = bot->GetBotAI();
        NpcBotHireInfo const info = ai->GetHireInfo(player, true, NpcBotHireContext::BotGiver);
        WhisperHireInfo(bot, player, "BOTDOLL_HIRE_INFO", info);
        if (info.result != NpcBotHireResult::SUCCESS && info.result != NpcBotHireResult::BERSERK)
            ai->HireBot(player, false, NpcBotHireContext::BotGiver);
        return true;
    }

    static bool HandleHireCommand(ChatHandler* handler, uint32 botEntry)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        Creature* bot = FindHireCatalogBot(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("BOTDOLL_HIRE_UNAVAILABLE {}", botEntry);
            return true;
        }

        bot_ai* ai = bot->GetBotAI();
        NpcBotHireInfo info = ai->GetHireInfo(player, true, NpcBotHireContext::BotGiver);
        NpcBotHireResult const result = ai->HireBot(player, true, NpcBotHireContext::BotGiver);
        info.result = result;
        if (result != NpcBotHireResult::SUCCESS)
        {
            WhisperHireInfo(bot, player, "BOTDOLL_HIRE_FAIL", info);
            return true;
        }

        bot->Whisper(Acore::StringFormat("BOTDOLL_HIRE_OK {}", botEntry), LANG_UNIVERSAL, player);
        WhisperRosterLine(bot, player);
        ai->PaperdollWhisperEquipment(player);
        return true;
    }

    static bool HandleEvaluateCommand(ChatHandler* handler, uint32 botEntry, std::string_view slotToken, uint32 bag, uint32 slot, uint32 requestId)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        // Tooltip evaluations are background requests. Unavailable bots are expected, not command errors.
        auto unavailable = [&]()
        {
            WorldPacket data;
            ChatHandler::BuildChatPacket(data, CHAT_MSG_WHISPER, LANG_ADDON, player, player,
                Acore::StringFormat("ABU\tEVAL_UNAVAILABLE {} {}", requestId, botEntry));
            player->SendDirectMessage(&data);
            return true;
        };

        uint8 botSlot = 0;
        if (!TryParseBotSlot(slotToken, botSlot))
            return unavailable();

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot || !bot->IsNPCBot() || !bot->GetBotAI() || !bot->IsInWorld() ||
            !player->IsInWorld() || bot->GetMapId() != player->GetMapId())
            return unavailable();

        Item* item = FindPlayerItemByLuaBagSlot(player, bag, slot);
        if (!item)
            return unavailable();

        float currentScore = 0.0f;
        float candidateScore = 0.0f;
        float displacedScore = 0.0f;
        bool const usable = bot->GetBotAI()->PaperdollEvaluateItem(botSlot, item, currentScore, candidateScore, displacedScore);

        bot->Whisper(Acore::StringFormat(
            "BOTDOLL_EVAL {} {} {} {} {} {} {} {}",
            requestId,
            botEntry,
            NormalizeToken(slotToken),
            item->GetEntry(),
            uint32(usable),
            FormatPaperdollFloat(currentScore, 2),
            FormatPaperdollFloat(candidateScore, 2),
            FormatPaperdollFloat(displacedScore, 2)), LANG_UNIVERSAL, player);

        return true;
    }

    static bool HandleEquipCommand(ChatHandler* handler, uint32 botEntry, std::string_view slotToken, uint32 bag, uint32 slot)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        uint8 botSlot = 0;
        if (!TryParseBotSlot(slotToken, botSlot))
        {
            handler->PSendSysMessage("botdoll: unknown slot '{}'", std::string(slotToken));
            return false;
        }

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("botdoll: bot entry {} was not found among your active bots.", botEntry);
            return false;
        }

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        Item* item = FindPlayerItemByLuaBagSlot(player, bag, slot);
        if (!item)
        {
            handler->PSendSysMessage("botdoll: item not found at bag {} slot {}.", bag, slot);
            return false;
        }

        // A successful altbot equip transfers ownership of the Item to the
        // offline character and invalidates this runtime Item pointer. Cache
        // anything needed by the response before handing it to the bot AI.
        std::string const itemName = item->GetTemplate()->Name1;
        BotEquipResult result = bot->GetBotAI()->PaperdollEquip(player, botSlot, item);
        if (result != BotEquipResult::BOT_EQUIP_RESULT_OK)
        {
            handler->PSendSysMessage("botdoll: equip failed (code {}).", EquipResultCode(result));
            return false;
        }

        handler->PSendSysMessage("botdoll: equipped {} on {}.", itemName, bot->GetName());
        bot->GetBotAI()->PaperdollWhisperEquipment(player);
        return true;
    }

    static bool HandleUnequipCommand(ChatHandler* handler, uint32 botEntry, std::string_view slotToken)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        uint8 botSlot = 0;
        if (!TryParseBotSlot(slotToken, botSlot))
        {
            handler->PSendSysMessage("botdoll: unknown slot '{}'", std::string(slotToken));
            return false;
        }

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("botdoll: bot entry {} was not found among your active bots.", botEntry);
            return false;
        }

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        BotEquipResult result = bot->GetBotAI()->PaperdollRemove(player, botSlot);
        if (result != BotEquipResult::BOT_EQUIP_RESULT_OK)
        {
            handler->PSendSysMessage("botdoll: unequip failed (code {}).", EquipResultCode(result));
            return false;
        }

        handler->PSendSysMessage("botdoll: updated slot on {}.", bot->GetName());
        bot->GetBotAI()->PaperdollWhisperEquipment(player);
        return true;
    }

    static bool HandleRuneforgeCommand(ChatHandler* handler, uint32 botEntry, std::string_view slotToken, uint32 spellId)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        uint8 botSlot = 0;
        if (!TryParseBotSlot(slotToken, botSlot))
        {
            handler->PSendSysMessage("botdoll: unknown slot '{}'", std::string(slotToken));
            return false;
        }

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("botdoll: bot entry {} was not found among your active bots.", botEntry);
            return false;
        }

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        if (!bot->GetBotAI()->PaperdollRuneforge(player, botSlot, spellId))
        {
            handler->PSendSysMessage("botdoll: runeforge failed.");
            return false;
        }

        handler->PSendSysMessage("botdoll: runeforged {}.", bot->GetName());
        bot->GetBotAI()->PaperdollWhisperEquipment(player);
        return true;
    }

    static bool HandleSyncCommand(ChatHandler* handler, uint32 botEntry)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("botdoll: bot entry {} was not found among your active bots.", botEntry);
            return false;
        }

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        WhisperRosterLine(bot, player, false);
        bot->GetBotAI()->PaperdollWhisperEquipment(player);
        return true;
    }

    static bool HandleRenameCommand(ChatHandler* handler, char const* args)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        std::vector<std::string> tokens = TokenizeCommandArgs(args);
        if (tokens.size() != 2)
        {
            handler->SendSysMessage("botdoll: usage: .botdoll rename <botEntry> <name>");
            return false;
        }

        uint32 botEntry = 0;
        if (!TryParseUInt32(tokens[0], botEntry))
        {
            handler->SendSysMessage("botdoll: invalid bot entry.");
            return false;
        }

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("botdoll: bot entry {} was not found among your active bots.", botEntry);
            return false;
        }

        if (BotDataMgr::IsAltBotEntry(bot->GetEntry()))
        {
            bot->GetBotAI()->PaperdollWhisperIdentity(player);
            WhisperRenameFailure(bot, player, botEntry, "AltBots cannot be renamed");
            handler->SendSysMessage("botdoll: AltBots cannot be renamed.");
            return true;
        }

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        if (!bot->GetBotAI()->CanPlayerRename(player))
        {
            bot->GetBotAI()->PaperdollWhisperIdentity(player);
            WhisperRenameFailure(bot, player, botEntry, "only the primary owner can rename a persistent NPCBot");
            handler->SendErrorMessage("botdoll: only the primary owner can rename a persistent NPCBot.");
            return false;
        }

        std::string name = tokens[1];
        if (name.size() > MAX_NPCBOT_RENAME_BYTES)
        {
            char const* reason = GetNpcBotRenameFailureReason(PET_NAME_TOO_LONG);
            WhisperRenameFailure(bot, player, botEntry, reason);
            handler->PSendSysMessage("botdoll: rename failed: {}.", reason);
            return false;
        }

        if (!normalizePlayerName(name))
        {
            WhisperRenameFailure(bot, player, botEntry, "invalid");
            handler->SendSysMessage("botdoll: rename failed: invalid.");
            return false;
        }

        PetNameInvalidReason reasonCode = ObjectMgr::CheckPetName(name);
        if (reasonCode != PET_NAME_SUCCESS)
        {
            char const* reason = GetNpcBotRenameFailureReason(reasonCode);
            WhisperRenameFailure(bot, player, botEntry, reason);
            handler->PSendSysMessage("botdoll: rename failed: {}.", reason);
            return false;
        }

        if (name == bot->GetName())
        {
            bot->Whisper(Acore::StringFormat("BOTDOLL_RENAME_OK {} {}", botEntry, name), LANG_UNIVERSAL, player);
            WhisperRosterLine(bot, player);
            return true;
        }

        std::string const oldName = bot->GetName();
        if (!RenameNpcBotCreature(bot, name))
        {
            WhisperRenameFailure(bot, player, botEntry, "server error");
            handler->SendSysMessage("botdoll: rename failed: server error.");
            return false;
        }

        bot->Whisper(Acore::StringFormat("BOTDOLL_RENAME_OK {} {}", botEntry, name), LANG_UNIVERSAL, player);
        WhisperRosterLine(bot, player, false);
        bot->GetBotAI()->PaperdollWhisperEquipment(player);
        handler->PSendSysMessage("botdoll: renamed {} to {}.", oldName, name);
        return true;
    }

    static bool HandleRosterCommand(ChatHandler* handler)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        std::vector<Creature*> bots = CollectOwnedBots(player);
        if (bots.empty())
        {
            handler->SendSysMessage("BOTDOLL_ROSTER_EMPTY");
            return true;
        }

        uint32 sentCount = 0;
        for (Creature* bot : bots)
        {
            if (!CanAccessBotPaperdoll(handler, player, bot))
                continue;

            WhisperRosterLine(bot, player);
            ++sentCount;
        }

        handler->PSendSysMessage("botdoll: sent roster for {} active bot(s).", sentCount);
        return sentCount > 0;
    }

    static bool HandleInviteCommand(ChatHandler* handler, uint32 botEntry)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot || !bot->GetBotAI())
            return true; // cached/offline row: group invite is a harmless no-op

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        if (IsBotInPlayerGroup(player, bot))
        {
            WhisperRosterLine(bot, player);
            return true; // already in the player's current group
        }

        bool const added = player->GetBotMgr()->AddBotToGroup(bot);
        WhisperRosterLine(bot, player);
        if (!added)
        {
            handler->SendErrorMessage("botdoll: {} could not be added to your group.", bot->GetName());
            return false;
        }

        handler->PSendSysMessage("botdoll: invited {} to your group.", bot->GetName());
        return true;
    }

    static bool HandleInviteAllCommand(ChatHandler* handler)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        BotGroupInviteAllResult const result = player->GetBotMgr()->AddAllOwnedBotsToGroup();
        for (Creature* bot : CollectOwnedBots(player))
            WhisperRosterLine(bot, player);

        handler->PSendSysMessage("botdoll: added {} bot(s); {} already grouped; {} could not be added.",
            result.added, result.alreadyGrouped, result.failed);
        handler->PSendSysMessage("BOTDOLL_GROUP_ALL {} {} {}", result.added, result.alreadyGrouped, result.failed);
        return true;
    }

    static bool HandleUninviteCommand(ChatHandler* handler, uint32 botEntry)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot || !bot->GetBotAI())
            return true; // cached/offline row: group uninvite is a harmless no-op

        if (!IsBotInPlayerGroup(player, bot))
        {
            WhisperRosterLine(bot, player);
            return true; // not in the player's current group
        }

        std::string const botName = bot->GetName();
        player->GetBotMgr()->RemoveBotFromGroup(bot);
        WhisperRosterLine(bot, player);
        handler->PSendSysMessage("botdoll: removed {} from your group.", botName);
        return true;
    }

    static bool HandleSyncAllCommand(ChatHandler* handler)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        std::vector<Creature*> bots = CollectOwnedBots(player);
        if (bots.empty())
        {
            PaperdollBulkSyncGenerations.erase(GetOwnerGuidLow(player));
            handler->SendSysMessage("BOTDOLL_ROSTER_EMPTY");
            return true;
        }

        std::vector<uint32> botEntries;
        Creature* markerBot = nullptr;
        for (Creature* bot : bots)
        {
            if (!CanAccessBotPaperdoll(handler, player, bot))
                continue;

            botEntries.push_back(bot->GetEntry());
            if (!markerBot)
                markerBot = bot;
        }

        if (botEntries.empty() || !markerBot)
        {
            handler->SendErrorMessage("botdoll: no accessible active bots were found.");
            return false;
        }

        uint32 const ownerGuid = GetOwnerGuidLow(player);
        uint32 const generation = ++PaperdollBulkSyncGenerations[ownerGuid];
        markerBot->Whisper(Acore::StringFormat("BOTDOLL_BULK_BEGIN {}", botEntries.size()), LANG_UNIVERSAL, player);

        for (std::size_t index = 0; index < botEntries.size(); ++index)
        {
            uint32 const botEntry = botEntries[index];
            player->m_Events.AddEventAtOffset([player, ownerGuid, generation, botEntry]()
            {
                auto generationItr = PaperdollBulkSyncGenerations.find(ownerGuid);
                if (!player->IsInWorld() || generationItr == PaperdollBulkSyncGenerations.end() || generationItr->second != generation)
                    return;

                if (Creature* bot = FindOwnedBotByEntry(player, botEntry))
                {
                    WhisperRosterLine(bot, player, false);
                    bot->GetBotAI()->PaperdollWhisperEquipment(player);
                }
            }, std::chrono::milliseconds(index * PAPERDOLL_BULK_SYNC_STEP_MS));
        }

        player->m_Events.AddEventAtOffset([player, ownerGuid, generation, botEntries]()
        {
            auto generationItr = PaperdollBulkSyncGenerations.find(ownerGuid);
            if (!player->IsInWorld() || generationItr == PaperdollBulkSyncGenerations.end() || generationItr->second != generation)
                return;

            for (uint32 botEntry : botEntries)
            {
                if (Creature* bot = FindOwnedBotByEntry(player, botEntry))
                {
                    bot->Whisper(Acore::StringFormat("BOTDOLL_BULK_END {}", botEntries.size()), LANG_UNIVERSAL, player);
                    break;
                }
            }

            PaperdollBulkSyncGenerations.erase(generationItr);
        }, std::chrono::milliseconds(botEntries.size() * PAPERDOLL_BULK_SYNC_STEP_MS + 10));

        handler->PSendSysMessage("botdoll: queued sync for {} active bot(s).", botEntries.size());
        return true;
    }

    static bool HandleStatsCommand(ChatHandler* handler, uint32 botEntry)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("botdoll: bot entry {} was not found among your active bots.", botEntry);
            return false;
        }

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        WhisperBotStats(bot, player);
        return true;
    }

    static bool HandleConsumablesCommand(ChatHandler* handler, uint32 botEntry)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("botdoll: bot entry {} was not found among your active bots.", botEntry);
            return false;
        }

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        WhisperStoredConsumables(bot, player);
        return true;
    }

    static bool HandleDepositCommand(ChatHandler* handler, char const* args)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        std::vector<std::string> tokens = TokenizeCommandArgs(args);
        if (tokens.size() < 2 || tokens.size() > 3)
        {
            handler->SendSysMessage("botdoll: usage: .botdoll deposit <bag> <slot> [amount]");
            return false;
        }

        uint32 bag = 0;
        uint32 slot = 0;
        uint32 amount = 0;

        if (!TryParseUInt32(tokens[0], bag) || !TryParseUInt32(tokens[1], slot))
        {
            handler->SendSysMessage("botdoll: invalid bag or slot.");
            return false;
        }

        if (tokens.size() >= 3 && (!TryParseUInt32(tokens[2], amount) || amount == 0))
        {
            handler->SendSysMessage("botdoll: invalid deposit amount.");
            return false;
        }

        std::string error;
        uint32 depositedCount = 0;
        if (!DepositConsumable(player, bag, slot, amount, depositedCount, error))
        {
            handler->PSendSysMessage("botdoll: deposit failed: {}", error);
            return false;
        }

        handler->PSendSysMessage("botdoll: deposited {} flask/elixir/scroll/food item(s) from bag {} slot {}.", depositedCount, bag, slot);
        return true;
    }

    static bool HandleWithdrawCommand(ChatHandler* handler, uint32 botEntry, uint32 bankId)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("botdoll: bot entry {} was not found among your active bots.", botEntry);
            return false;
        }

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        std::string error;
        uint32 withdrawnEntry = 0;
        uint32 withdrawnCount = 0;
        if (!WithdrawStoredConsumableAll(player, GetOwnerGuidLow(player), bankId, withdrawnEntry, withdrawnCount, error))
        {
            handler->PSendSysMessage("botdoll: withdraw failed: {}", error);
            return false;
        }

        WhisperStoredConsumables(bot, player);

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(withdrawnEntry);
        handler->PSendSysMessage("botdoll: withdrew {} {} item(s) to your bags.",
            withdrawnCount,
            proto ? proto->Name1 : "stored consumable");

        return true;
    }

    static bool HandleConsumeCommand(ChatHandler* handler, uint32 botEntry, uint32 bankId)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        Creature* bot = FindOwnedBotByEntry(player, botEntry);
        if (!bot)
        {
            handler->PSendSysMessage("botdoll: bot entry {} was not found among your active bots.", botEntry);
            return false;
        }

        if (!CanAccessBotPaperdoll(handler, player, bot))
            return false;

        ConsumableReservation reservation(GetOwnerGuidLow(player));
        if (!reservation)
        {
            handler->SendSysMessage("botdoll: another consumable bank operation is pending.");
            return false;
        }

        StoredConsumableRow row;
        if (!LoadStoredConsumableRow(GetOwnerGuidLow(player), bankId, row))
        {
            handler->PSendSysMessage("botdoll: stored consumable {} was not found.", bankId);
            return false;
        }

        std::string error;
        if (!CastBotStoredConsumable(bot, row, error))
        {
            handler->PSendSysMessage("botdoll: {} could not use that consumable. {}", bot->GetName(), error);
            return false;
        }

        WhisperStoredConsumables(bot, player, row.itemEntry);
        handler->PSendSysMessage("botdoll: {} used one stored consumable.", bot->GetName());
        return true;
    }
};

void AddSC_npcbot_paperdoll_bridge()
{
    new npcbot_paperdoll_commandscript();
}
