#pragma once

#include <atomic>
#include <chrono>
#include <compare>
#include <cstdint>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>

using uint8 = uint8_t;
using uint16 = uint16_t;
using uint32 = uint32_t;
constexpr uint32 ITEM_QUALITY_NORMAL = 1;
constexpr uint32 ITEM_QUALITY_HEIRLOOM = 7;
constexpr uint32 MAX_NR_LOOT_ITEMS = 18;
constexpr uint16 UNIT_FIELD_PADDING = 0x93;
constexpr uint16 UNIT_DYNAMIC_FLAGS = 0x4F;
constexpr uint32 UF_FLAG_PUBLIC = 1;
constexpr uint8 NULL_BAG = 0;
constexpr uint8 NULL_SLOT = 0;
inline uint32 UnitUpdateFieldFlags[256]{};
enum Hooks
{
    PLAYERHOOK_ON_LOGIN, PLAYERHOOK_ON_BEFORE_FILL_QUEST_LOOT_ITEM, WORLDHOOK_ON_AFTER_CONFIG_LOAD,
    UNITHOOK_ON_UNIT_DEATH, UNITHOOK_ON_UNIT_UPDATE, UNITHOOK_SHOULD_TRACK_VALUES_UPDATE_POS_BY_INDEX,
    UNITHOOK_ON_PATCH_VALUES_UPDATE
};
enum LootMethod { FREE_FOR_ALL, ROUND_ROBIN, MASTER_LOOT, GROUP_LOOT, NEED_BEFORE_GREED };
enum LootType { LOOT_CORPSE, LOOT_SKINNING };
enum InventoryResult { EQUIP_ERR_OK, EQUIP_ERR_ALREADY_LOOTED, EQUIP_ERR_INVENTORY_FULL };
struct ObjectGuid
{
    uint64_t value = 0;
    ObjectGuid(uint64_t id = 0) : value(id) { }
    explicit operator bool() const { return value != 0; }
    bool IsItem() const { return false; }
    auto operator<=>(ObjectGuid const&) const = default;
};
using AllowedLooterSet = std::set<ObjectGuid>;
struct Group
{
    LootMethod method = GROUP_LOOT;
    ObjectGuid master = 1;
    LootMethod GetLootMethod() const { return method; }
    ObjectGuid GetMasterLooterGuid() const { return master; }
};
struct Player;
struct LootItem
{
    uint32 itemid = 1;
    uint8 count = 1;
    uint32 itemIndex = 0;
    int randomPropertyId = 0;
    bool is_looted = false;
    bool is_counted = false;
    bool freeforall = false;
    bool needs_quest = true;
    bool follow_loot_rules = false;
    bool is_blocked = false;
    bool is_underthreshold = true;
    bool conditionAllowed = true;
    ObjectGuid rollWinnerGUID;
    AllowedLooterSet allowedGUIDs;
    std::vector<int> conditions;
    bool AllowedForPlayer(Player const* player, ObjectGuid) const;
    void AddAllowedLooter(Player const* player);
    AllowedLooterSet GetAllowedLooters() const { return allowedGUIDs; }
};
struct QuestItem { uint8 index; bool is_looted = false; };
using QuestItemList = std::vector<QuestItem>;
using QuestItemMap = std::map<ObjectGuid, QuestItemList*>;
using LootItemList = std::vector<LootItem>;
struct Loot
{
    LootItemList items, quest_items;
    QuestItemMap PlayerQuestItems, PlayerFFAItems, PlayerNonQuestNonFFAConditionalItems;
    ObjectGuid sourceWorldObjectGUID = 1000;
    ObjectGuid containerGUID;
    ObjectGuid roundRobinPlayer = 1;
    uint32 gold = 0;
    uint8 unlootedCount = 0;
    LootType loot_type = LOOT_CORPSE;
    bool isLooted() const { return gold == 0 && unlootedCount == 0; }
    QuestItemMap const& GetPlayerQuestItems() const { return PlayerQuestItems; }
    QuestItemMap const& GetPlayerFFAItems() const { return PlayerFFAItems; }
    QuestItemMap const& GetPlayerNonQuestNonFFAConditionalItems() const
    {
        return PlayerNonQuestNonFFAConditionalItems;
    }
    QuestItemList* FillQuestLoot(Player*);
    QuestItemList* FillFFALoot(Player*);
    LootItem* LootItemInSlot(uint32, Player*, QuestItem** = nullptr, QuestItem** = nullptr, QuestItem** = nullptr);
    bool hasItemForAll() const;
    bool hasItemFor(Player*) const;
    bool hasOverThresholdItem() const;
    void NotifyQuestItemRemoved(uint8) { }
    void NotifyItemRemoved(uint8) { }
    ~Loot()
    {
        for (auto const& [guid, list] : PlayerQuestItems)
            delete list;
        for (auto const& [guid, list] : PlayerFFAItems)
            delete list;
        for (auto const& [guid, list] : PlayerNonQuestNonFFAConditionalItems)
            delete list;
    }
};
struct Unit
{
    virtual ~Unit() = default;
    virtual struct Creature* ToCreature() { return nullptr; }
    virtual struct Creature const* ToCreature() const { return nullptr; }
    bool IsCreature() const { return ToCreature() != nullptr; }
};
struct Creature : Unit
{
    Loot loot;
    Group* group = nullptr;
    Player* recipient = nullptr;
    bool alive = false;
    bool bot = false;
    bool pet = false;
    uint32 hint = 0;
    unsigned refreshes = 0;
    bool IsAlive() const { return alive; }
    bool isDead() const { return !alive; }
    bool IsNPCBotOrPet() const { return bot; }
    bool IsPet() const { return pet; }
    bool IsDamageEnoughForLootingAndReward() const { return true; }
    bool IsLootRewardDisabled() const { return false; }
    ObjectGuid GetLootRecipientGUID() const;
    Player* GetLootRecipient() const { return recipient; }
    Group* GetLootRecipientGroup() const { return group; }
    Creature* ToCreature() override { return this; }
    Creature const* ToCreature() const override { return this; }
    uint32 GetUInt32Value(uint16) const { return hint; }
    void SetUInt32Value(uint16, uint32 value) { hint = value; }
    void ForceValuesUpdateAtIndex(uint32) { ++refreshes; }
};
struct Item { };
using ItemPosCountVec = std::vector<uint8>;
struct WorldSession { unsigned messages = 0; };
struct Player
{
    ObjectGuid guid;
    Group* group = nullptr;
    bool quest = true;
    bool full = false;
    bool pendingBind = false;
    bool sessionAvailable = true;
    bool conditionEligible = true;
    uint32 needed = 10;
    std::map<uint32, uint32> inventory;
    std::vector<uint8> removed;
    WorldSession session;
    Item stored;
    ObjectGuid GetGUID() const { return guid; }
    Group* GetGroup() const { return group; }
    WorldSession* GetSession() { return sessionAvailable ? &session : nullptr; }
    bool HasPendingBind() const { return pendingBind; }
    ObjectGuid GetLootGUID() const { return 1000; }
    bool HasQuestForItem(uint32 id) const
    {
        auto found = inventory.find(id);
        return quest && (found == inventory.end() || found->second < needed);
    }
    bool isAllowedToLoot(Creature const*);
    LootItem* StoreLootItem(uint8, Loot*, InventoryResult&);
    InventoryResult CanStoreNewItem(uint8, uint8, ItemPosCountVec&, uint32, uint32) const
    {
        return full ? EQUIP_ERR_INVENTORY_FULL : EQUIP_ERR_OK;
    }
    Item* StoreNewItem(ItemPosCountVec&, uint32 id, bool, int, AllowedLooterSet const&, bool, bool, Loot* loot)
    {
        for (auto const& item : loot->quest_items)
            if (item.itemid == id)
            {
                inventory[id] += item.count;
                return &stored;
            }
        ++inventory[id];
        return &stored;
    }
    void SendEquipError(InventoryResult, void*, void*, uint32 = 0) { }
    void SendLootRelease(ObjectGuid) { }
    void SendNotifyLootItemRemoved(uint8 slot) { removed.push_back(slot); }
    void SendNewItem(Item*, uint32, bool, bool, bool) { }
    void UpdateLootAchievements(LootItem*, Loot*) { }
};
inline bool LootItem::AllowedForPlayer(Player const* player, ObjectGuid) const
{
    return conditionAllowed && (conditions.empty() || player->conditionEligible) &&
        (!needs_quest || player->HasQuestForItem(itemid));
}
inline void LootItem::AddAllowedLooter(Player const* player) { allowedGUIDs.insert(player->GetGUID()); }
inline ObjectGuid Creature::GetLootRecipientGUID() const { return recipient ? recipient->GetGUID() : ObjectGuid{}; }
struct ItemTemplate { uint32 Quality; };
struct ObjectManager
{
    bool strings = true;
    std::map<uint32, ItemTemplate> items{{1, {1}}, {2, {2}}, {3, {4}}, {4, {0}}};
    ItemTemplate const* GetItemTemplate(uint32 id) const
    {
        auto found = items.find(id);
        return found == items.end() ? nullptr : &found->second;
    }
    void const* GetModuleString(char const*, uint32) const { return strings ? this : nullptr; }
} objectManager;
inline ObjectManager* sObjectMgr = &objectManager;
struct Configuration
{
    std::map<std::string, bool> values;
    template<class T> T GetOption(char const* key, T fallback) const
    {
        auto found = values.find(key);
        return found == values.end() ? fallback : T(found->second);
    }
} configuration;
inline Configuration* sConfigMgr = &configuration;
struct ChatHandler
{
    WorldSession* session;
    explicit ChatHandler(WorldSession* value) : session(value) { }
    void PSendModuleSysMessage(char const*, uint32) { ++session->messages; }
};
struct ScriptManager
{
    std::function<void(Player*, LootItem&)> fill;
    unsigned lootHooks = 0;
    void OnPlayerBeforeFillQuestLootItem(Player* player, LootItem& item) { fill(player, item); }
    bool OnPlayerCanSendErrorAlreadyLooted(Player*) const { return false; }
    void OnPlayerLootItem(Player*, Item*, uint32, ObjectGuid) { ++lootHooks; }
} scriptManager;
inline ScriptManager* sScriptMgr = &scriptManager;
struct LootStorage
{
    void RemoveStoredLootItem(ObjectGuid, uint32, uint32, Loot*, uint32) { }
} lootStorage;
inline LootStorage* sLootItemStorage = &lootStorage;
struct PlayerScript
{
    PlayerScript(char const*, std::vector<uint16>) { }
    virtual ~PlayerScript() = default;
    virtual void OnPlayerLogin(Player*) { }
    virtual void OnPlayerBeforeFillQuestLootItem(Player*, LootItem&) { }
};
struct WorldScript
{
    WorldScript(char const*, std::vector<uint16>) { }
    virtual ~WorldScript() = default;
    virtual void OnAfterConfigLoad(bool) { }
};
struct ByteBuffer
{
    std::unordered_map<uint32, uint32> patched;
    template<class T> void put(uint32 position, T value) { patched[position] = value; }
};
struct BuildValuesCachePosPointers { std::unordered_map<uint16, uint32> other; };
struct UnitScript
{
    UnitScript(char const*, bool, std::vector<uint16>) { }
    virtual ~UnitScript() = default;
    virtual void OnUnitDeath(Unit*, Unit*) { }
    virtual void OnUnitUpdate(Unit*, uint32) { }
    virtual bool ShouldTrackValuesUpdatePosByIndex(Unit const*, uint8, uint16) { return false; }
    virtual void OnPatchValuesUpdate(Unit const*, ByteBuffer&, BuildValuesCachePosPointers&, Player*) { }
};
namespace GameTime
{
    inline uint32 seconds = 10;
    inline std::chrono::seconds GetGameTime() { return std::chrono::seconds(seconds); }
}
#define LOG_INFO(...) ((void)0)
