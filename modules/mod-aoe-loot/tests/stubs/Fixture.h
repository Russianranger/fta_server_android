#pragma once

#include "DataMap.h"

#include <algorithm>
#include <cstdint>
#include <initializer_list>
#include <limits>
#include <list>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>

using uint8 = std::uint8_t;
using uint16 = std::uint16_t;
using uint32 = std::uint32_t;
using uint64 = std::uint64_t;
using int32 = std::int32_t;
constexpr uint32 GOLD = 10000;
constexpr uint32 SILVER = 100;
constexpr uint32 MAX_MONEY_AMOUNT = 2147483647;
constexpr uint32 MAX_NR_LOOT_ITEMS = 18;
constexpr float INTERACTION_DISTANCE = 5.0f;
constexpr uint32 PLAYER_FLAGS_NO_PLAY_TIME = 1;
constexpr uint32 UNIT_DYNFLAG_LOOTABLE = 1;
constexpr uint32 UNIT_DYNAMIC_FLAGS = 1;
constexpr uint8 INVENTORY_SLOT_BAG_0 = 0;
constexpr uint8 INVENTORY_SLOT_BAG_START = 19;
constexpr uint8 INVENTORY_SLOT_BAG_END = 23;
constexpr uint8 INVENTORY_SLOT_ITEM_START = 23;
constexpr uint8 INVENTORY_SLOT_ITEM_END = 39;
constexpr uint32 ACHIEVEMENT_CRITERIA_TYPE_MONEY_FROM_VENDORS = 1;
constexpr uint32 ITEM_FLAG_HAS_LOOT = 1;
constexpr uint32 ITEM_QUALITY_POOR = 0;
constexpr uint32 ITEM_CLASS_QUEST = 12;
constexpr uint32 ITEM_CLASS_CONTAINER = 1;
constexpr uint32 BIND_QUEST_ITEM = 4;
constexpr uint32 BIND_QUEST_ITEM1 = 5;
constexpr uint32 PLAYERHOOK_ON_LOGIN = 0;
constexpr uint32 PLAYERHOOK_ON_BEFORE_SEND_LOOT = 1;
constexpr uint32 PLAYERHOOK_ON_LOOT_ITEM = 2;
constexpr uint32 PLAYERHOOK_ON_UPDATE = 3;
constexpr uint32 PLAYERHOOK_ON_BEFORE_LOGOUT = 4;
constexpr uint32 WORLDHOOK_ON_AFTER_CONFIG_LOAD = 0;
constexpr int SEC_PLAYER = 0;
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)

struct ObjectGuid
{
    uint64 value = 0;
    explicit operator bool() const { return value != 0; }
    bool IsCreatureOrVehicle() const { return value >= 1000 && value < 2000; }
    auto operator<=>(ObjectGuid const&) const = default;
};

struct ItemTemplate
{
    uint32 ItemId = 1;
    uint32 Quality = ITEM_QUALITY_POOR;
    uint32 SellPrice = 10;
    uint32 Class = 0;
    uint32 Bonding = 0;
    uint32 flags = 0;
    uint32 stack = 20;
    bool currency = false;
    std::string Name1 = "Junk";
    bool HasFlag(uint32 flag) const { return (flags & flag) != 0; }
    bool IsCurrencyToken() const { return currency; }
    uint32 GetMaxStackSize() const { return stack; }
};

struct Player;
struct Creature;
struct Group;
struct ObjectManager
{
    std::map<uint32, ItemTemplate> templates;
    ItemTemplate const* GetItemTemplate(uint32 id) const
    {
        auto found = templates.find(id);
        return found == templates.end() ? nullptr : &found->second;
    }
} ObjectManagerInstance;
inline ObjectManager* sObjectMgr = &ObjectManagerInstance;

enum LootType { LOOT_NONE, LOOT_CORPSE, LOOT_SKINNING, LOOT_PICKPOCKETING };
enum LootMethod { FREE_FOR_ALL, ROUND_ROBIN, MASTER_LOOT, GROUP_LOOT, NEED_BEFORE_GREED };
using InventoryResult = uint32;
constexpr InventoryResult EQUIP_ERR_OK = 0;
constexpr InventoryResult EQUIP_ERR_INVENTORY_FULL = 1;
struct LootItem
{
    uint32 itemid = 1;
    uint32 itemIndex = 0;
    uint32 randomSuffix = 0;
    int32 randomPropertyId = 0;
    std::vector<uint32> conditions;
    std::set<ObjectGuid> allowedGUIDs;
    ObjectGuid rollWinnerGUID;
    uint8 count = 1;
    bool is_looted = false;
    bool is_blocked = false;
    bool freeforall = false;
    bool is_underthreshold = true;
    bool is_counted = true;
    bool needs_quest = false;
    bool follow_loot_rules = false;
    bool allowed = true;
    bool AllowedForPlayer(Player const*, ObjectGuid) const { return allowed; }
};
struct QuestItem
{
    uint8 index = 0;
    bool is_looted = false;
};
using QuestItemMap = std::map<ObjectGuid, std::unique_ptr<std::vector<QuestItem>>>;
struct Loot
{
    std::vector<LootItem> items;
    std::vector<LootItem> quest_items;
    uint32 gold = 0;
    bool goldProcessedByScript = false;
    uint8 unlootedCount = 0;
    ObjectGuid roundRobinPlayer;
    LootType loot_type = LOOT_NONE;
    ObjectGuid sourceWorldObjectGUID;
    QuestItemMap quest;
    bool isLooted() const { return gold == 0 && unlootedCount == 0; }
    QuestItemMap const& GetPlayerQuestItems() const { return quest; }
    LootItem* LootItemInSlot(uint32 slot, Player* player, QuestItem** personal = nullptr);
    void clear() { items.clear(); quest_items.clear(); quest.clear(); gold = 0; unlootedCount = 0; }
};

struct Item
{
    ObjectGuid guid;
    ObjectGuid owner;
    uint32 entry = 1;
    uint32 count = 1;
    uint8 bag = 0;
    uint8 slot = 23;
    int32 property = 0;
    bool inTrade = false;
    bool wrapped = false;
    bool refundable = false;
    bool bop = false;
    ObjectGuid GetGUID() const { return guid; }
    ObjectGuid GetOwnerGUID() const { return owner; }
    uint32 GetEntry() const { return entry; }
    uint32 GetCount() const { return count; }
    uint8 GetBagSlot() const { return bag; }
    uint8 GetSlot() const { return slot; }
    uint16 GetPos() const { return uint16(uint16(bag) << 8) | slot; }
    int32 GetItemRandomPropertyId() const { return property; }
    ItemTemplate const* GetTemplate() const { return sObjectMgr->GetItemTemplate(entry); }
    bool IsInTrade() const { return inTrade; }
    bool IsWrapped() const { return wrapped; }
    bool IsRefundable() const { return refundable; }
    bool IsBOPTradable() const { return bop; }
};
struct Bag { uint32 GetBagSize() const { return 16; } };
struct GroupReference
{
    Player* player = nullptr;
    GroupReference* following = nullptr;
    Player* GetSource() const { return player; }
    GroupReference* next() const { return following; }
};
struct Group
{
    LootMethod method = GROUP_LOOT;
    GroupReference first;
    uint32 botMembers = 3;
    uint32 rollStarts = 0;
    LootMethod GetLootMethod() const { return method; }
    GroupReference* GetFirstMember() { return &first; }
    void StartRolls(Loot* loot)
    {
        ++rollStarts;
        for (auto& item : loot->items)
            if (!item.is_underthreshold)
                item.is_blocked = true;
    }
    void GroupLoot(Loot* loot, Creature*) { StartRolls(loot); }
    void NeedBeforeGreed(Loot* loot, Creature*) { StartRolls(loot); }
    void MasterLoot(Loot* loot, Creature*) { StartRolls(loot); }
};
struct Map
{
    struct Reference
    {
        Player* player;
        Player* GetSource() const { return player; }
    };
    std::map<ObjectGuid, Creature*> corpses;
    std::vector<Reference> players;
    std::vector<Reference> const& GetPlayers() const { return players; }
    Creature* GetCreature(ObjectGuid guid)
    {
        auto found = corpses.find(guid);
        return found == corpses.end() ? nullptr : found->second;
    }
};
namespace LevelingChallenges
{
    struct MoneyAward { uint32 liquid = 0; uint64 withheld = 0; uint32 gross = 0; bool valid = true; };
    struct State { uint64 reserve = 0; };
}
using CharacterDatabaseTransaction = uint32;
struct Database
{
    uint32 commits = 0;
    CharacterDatabaseTransaction BeginTransaction() { return 1; }
    void CommitTransaction(CharacterDatabaseTransaction) { ++commits; }
} CharacterDatabase;
struct WorldSession { Player* player = nullptr; };
struct Player
{
    ObjectGuid guid{1};
    ObjectGuid lootGuid;
    DataMap CustomData;
    Map* map = nullptr;
    Group* group = nullptr;
    WorldSession session{this};
    uint32 flags = 0;
    bool alive = true;
    bool bagFull = false;
    bool allowed = true;
    bool challenge = false;
    uint32 wallet = 0;
    uint32 trialCap = 0;
    uint32 vendorAchievement = 0;
    uint32 inventorySaves = 0;
    LevelingChallenges::State economic;
    std::set<uint32> quests;
    std::map<ObjectGuid, std::unique_ptr<Item>> inventory;
    std::map<uint8, Bag> bags;
    std::vector<ObjectGuid> questProvenance;
    ObjectGuid GetGUID() const { return guid; }
    ObjectGuid GetLootGUID() const { return lootGuid; }
    void SetLootGUID(ObjectGuid value) { lootGuid = value; }
    Group* GetGroup() const { return group; }
    Map* GetMap() const { return map; }
    WorldSession* GetSession() { return &session; }
    bool IsAlive() const { return alive; }
    bool HasPlayerFlag(uint32 flag) const { return (flags & flag) != 0; }
    bool HasQuestForItem(uint32 entry) const { return quests.count(entry) != 0; }
    bool isAllowedToLoot(Creature const* corpse);
    bool InSamePhase(Creature const* corpse) const;
    bool IsWithinLOSInMap(Creature const* corpse) const;
    float GetExactDist(Creature const* corpse) const;
    void GetDeadCreatureListInGrid(std::list<Creature*>& result, float range);
    Item* GetItemByGuid(ObjectGuid value)
    {
        auto found = inventory.find(value);
        return found == inventory.end() ? nullptr : found->second.get();
    }
    Item* GetItemByPos(uint8 bag, uint8 slot)
    {
        for (auto const& [guid, item] : inventory)
            if (item->bag == bag && item->slot == slot)
                return item.get();
        return nullptr;
    }
    Bag* GetBagByPos(uint8 slot)
    {
        auto found = bags.find(slot);
        return found == bags.end() ? nullptr : &found->second;
    }
    static bool IsInventoryPos(uint16 pos)
    {
        uint8 const bag = uint8(pos >> 8);
        uint8 const slot = uint8(pos);
        return (bag == 0 && slot >= 23 && slot < 39) || (bag >= 19 && bag < 23);
    }
    void DestroyItemCount(Item* item, uint32& quantity, bool)
    {
        if (item->count <= quantity)
        {
            quantity -= item->count;
            inventory.erase(item->guid);
        }
        else
        {
            item->count -= quantity;
            quantity = 0;
        }
    }
    void DestroyItem(uint8 bag, uint8 slot, bool)
    {
        if (Item* item = GetItemByPos(bag, slot))
            inventory.erase(item->guid);
    }
    bool CanApplyMoneyAward(LevelingChallenges::MoneyAward const& award, bool = true) const
    {
        return award.valid && (uint64(wallet) + award.liquid < MAX_MONEY_AMOUNT) &&
            (!trialCap || uint64(wallet) + award.liquid <= trialCap);
    }
    bool ApplyMoneyAward(LevelingChallenges::MoneyAward const& award)
    {
        if (!CanApplyMoneyAward(award))
            return false;
        wallet += award.liquid;
        economic.reserve += award.withheld;
        return true;
    }
    void UpdateAchievementCriteria(uint32, uint32 amount) { vendorAchievement += amount; }
    LevelingChallenges::State const& GetLevelingChallengeState() const { return economic; }
    void SaveInventoryAndGoldToDB(CharacterDatabaseTransaction) { ++inventorySaves; }
    void StoreLootItem(uint8 slot, Loot* loot, InventoryResult& result)
    {
        QuestItem* personal = nullptr;
        LootItem* item = loot->LootItemInSlot(slot, this, &personal);
        result = bagFull ? EQUIP_ERR_INVENTORY_FULL : EQUIP_ERR_OK;
        if (!item || !personal || bagFull)
            return;
        questProvenance.push_back(lootGuid);
        personal->is_looted = true;
        if (!item->freeforall)
            item->is_looted = true;
        --loot->unlootedCount;
    }
};
struct Creature
{
    ObjectGuid guid{1000};
    Player* recipient = nullptr;
    Group* group = nullptr;
    Loot loot;
    float distance = 1.0f;
    bool alive = false;
    bool bot = false;
    bool pet = false;
    bool phase = true;
    bool los = true;
    bool lootable = true;
    bool skinnable = false;
    uint32 removals = 0;
    bool IsAlive() const { return alive; }
    bool IsNPCBotOrPet() const { return bot; }
    bool IsPet() const { return pet; }
    ObjectGuid GetGUID() const { return guid; }
    ObjectGuid GetLootRecipientGUID() const { return recipient ? recipient->GetGUID() : ObjectGuid{}; }
    Group* GetLootRecipientGroup() const { return group; }
    bool HasDynamicFlag(uint32) const { return lootable; }
    bool IsWithinDistInMap(Player*, float radius) const { return distance <= radius; }
    void AllLootRemovedFromCorpse() { ++removals; skinnable = true; }
    void RemoveDynamicFlag(uint32) { lootable = false; }
    void ForceValuesUpdateAtIndex(uint32) { }
};
inline bool Player::isAllowedToLoot(Creature const* corpse)
{
    return allowed && !corpse->loot.isLooted() && (corpse->group ? corpse->group == group : corpse->recipient == this);
}
inline bool Player::InSamePhase(Creature const* corpse) const { return corpse->phase; }
inline bool Player::IsWithinLOSInMap(Creature const* corpse) const { return corpse->los; }
inline float Player::GetExactDist(Creature const* corpse) const { return corpse->distance; }
inline void Player::GetDeadCreatureListInGrid(std::list<Creature*>& result, float range)
{
    for (auto const& [guid, corpse] : map->corpses)
        if (!corpse->alive && corpse->distance <= range)
            result.push_back(corpse);
}
inline LootItem* Loot::LootItemInSlot(uint32 slot, Player* player, QuestItem** personal)
{
    if (slot < items.size())
        return items[slot].is_looted ? nullptr : &items[slot];
    auto found = quest.find(player->GetGUID());
    size_t const index = slot - items.size();
    if (found == quest.end() || index >= found->second->size())
        return nullptr;
    QuestItem& qitem = found->second->at(index);
    if (qitem.is_looted || quest_items[qitem.index].is_looted)
        return nullptr;
    if (personal)
        *personal = &qitem;
    return &quest_items[qitem.index];
}

struct ScriptManager
{
    std::set<ObjectGuid> denied;
    uint32 goldMultiplier = 1;
    uint32 preparations = 0;
    int32 moneyAdjustment = 0;
    bool OnAllowedToLootContainerCheck(Player* player, ObjectGuid guid)
    {
        ++preparations;
        if (denied.count(guid))
            return false;
        Loot& loot = player->GetMap()->GetCreature(guid)->loot;
        if (!loot.goldProcessedByScript)
        {
            loot.gold *= goldMultiplier;
            loot.goldProcessedByScript = true;
        }
        return true;
    }
    void OnPlayerAfterCreatureLoot(Player*) { }
    void OnPlayerMoneyChanged(Player*, int32& amount) { amount += moneyAdjustment; }
} ScriptManagerInstance;
inline ScriptManager* sScriptMgr = &ScriptManagerInstance;
struct Challenges
{
    uint32 preparations = 0;
    uint32 multiplier = 1;
    bool HasAny(Player* player) const { return player->challenge; }
    LevelingChallenges::MoneyAward PrepareMoney(Player* player, uint32 value, bool earned)
    {
        ++preparations;
        uint64 const gross = uint64(value) * multiplier;
        LevelingChallenges::MoneyAward award;
        award.valid = earned && gross < MAX_MONEY_AMOUNT;
        award.gross = uint32(gross);
        award.withheld = player->challenge ? gross * 3 / 4 : 0;
        award.liquid = uint32(gross - award.withheld);
        return award;
    }
} ChallengesInstance;
inline Challenges* sLevelingChallengeMgr = &ChallengesInstance;

struct ChatHandler;
namespace Acore::ChatCommands
{
    enum class Console { No };
    struct ChatCommand
    {
        char const* name;
        bool (*handler)(ChatHandler*) = nullptr;
        std::vector<ChatCommand> const* children = nullptr;
        ChatCommand(char const* name, bool (*handler)(ChatHandler*), int, Console) : name(name), handler(handler) { }
        // Match the native reference-owning API and reject temporary child vectors at compile time.
        ChatCommand(char const* name, std::vector<ChatCommand> const& children) : name(name), children(&children) { }
        ChatCommand(char const*, std::vector<ChatCommand>&&) = delete;
    };
    using ChatCommandTable = std::vector<ChatCommand>;
}
struct ChatHandler
{
    WorldSession* session;
    explicit ChatHandler(WorldSession* value) : session(value) { }
    Player* GetPlayer() const { return session->player; }
    void SendSysMessage(char const*) { }
    template<class... Args> void PSendSysMessage(char const*, Args&&...) { }
};
struct ConfigManager
{
    std::unordered_map<std::string, double> options;
    template<class T> T GetOption(char const* name, T fallback) const
    {
        if constexpr (std::is_arithmetic_v<T>)
        {
            auto found = options.find(name);
            return found == options.end() ? fallback : T(found->second);
        }
        return fallback;
    }
} ConfigManagerInstance;
inline ConfigManager* sConfigMgr = &ConfigManagerInstance;
struct PlayerScript
{
    PlayerScript(char const*, std::initializer_list<uint32> = {}) { }
    virtual ~PlayerScript() = default;
    virtual void OnPlayerLogin(Player*) { }
    virtual void OnPlayerBeforeSendLoot(Player*, ObjectGuid, Loot*) { }
    virtual void OnPlayerLootItem(Player*, Item*, uint32, ObjectGuid) { }
    virtual void OnPlayerUpdate(Player*, uint32) { }
    virtual void OnPlayerBeforeLogout(Player*) { }
};
struct WorldScript
{
    WorldScript(char const*, std::initializer_list<uint32>) { }
    virtual ~WorldScript() = default;
    virtual void OnAfterConfigLoad(bool) { }
};
struct CommandScript
{
    explicit CommandScript(char const*) { }
    virtual ~CommandScript() = default;
    virtual Acore::ChatCommands::ChatCommandTable GetCommands() const { return {}; }
};
