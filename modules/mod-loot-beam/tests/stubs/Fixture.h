#pragma once
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <map>
#include <unordered_map>
#include <vector>

using uint8 = uint8_t;
using uint16 = uint16_t;
using uint32 = uint32_t;
using ObjectGuid = uint64_t;
constexpr uint16 UNIT_FIELD_PADDING = 0x93;
constexpr uint16 UNIT_DYNAMIC_FLAGS = 0x4F;
constexpr uint32 ITEM_QUALITY_HEIRLOOM = 7;
constexpr uint32 UF_FLAG_PUBLIC = 1;
inline uint32 UnitUpdateFieldFlags[256]{};
enum {UNITHOOK_ON_UNIT_DEATH, UNITHOOK_ON_UNIT_UPDATE, UNITHOOK_SHOULD_TRACK_VALUES_UPDATE_POS_BY_INDEX,
    UNITHOOK_ON_PATCH_VALUES_UPDATE, WORLDHOOK_ON_AFTER_CONFIG_LOAD};
enum LootMethod {FREE_FOR_ALL, ROUND_ROBIN, MASTER_LOOT, GROUP_LOOT, NEED_BEFORE_GREED};
struct Group
{
    LootMethod method = GROUP_LOOT;
    ObjectGuid master = 1;
    LootMethod GetLootMethod() const { return method; }
    ObjectGuid GetMasterLooterGuid() const { return master; }
};
struct Creature;
struct Player
{
    ObjectGuid guid;
    Group* group = nullptr;
    bool allowed = true;
    bool isAllowedToLoot(Creature const*) { return allowed; }
    ObjectGuid GetGUID() const { return guid; }
    Group* GetGroup() const { return group; }
};
struct LootItem
{
    uint32 itemid = 0;
    uint8 count = 1;
    bool is_looted = false;
    bool freeforall = false;
    bool is_blocked = false;
    bool is_underthreshold = false;
    ObjectGuid rollWinnerGUID = 0;
    std::vector<int> conditions;
    ObjectGuid onlyViewer = 0;
    bool AllowedForPlayer(Player const* player, ObjectGuid) const
    {
        return !onlyViewer || onlyViewer == player->guid;
    }
};
struct QuestItem {uint8 index; bool is_looted = false;};
using QuestItemList = std::vector<QuestItem>;
using QuestItemMap = std::map<ObjectGuid, QuestItemList*>;
using LootItemList = std::vector<LootItem>;
struct Loot
{
    LootItemList items, quest_items;
    QuestItemMap quest, ffa, conditional;
    uint32 gold = 0;
    ObjectGuid sourceWorldObjectGUID = 2;
    ObjectGuid roundRobinPlayer = 0;
    QuestItemMap const& GetPlayerQuestItems() const { return quest; }
    QuestItemMap const& GetPlayerFFAItems() const { return ffa; }
    QuestItemMap const& GetPlayerNonQuestNonFFAConditionalItems() const { return conditional; }
    bool isLooted() const
    {
        if (gold) return false;
        for (auto const& item : items) if (item.count && !item.is_looted) return false;
        for (auto const& item : quest_items) if (item.count && !item.is_looted) return false;
        return true;
    }
};
struct Unit
{
    virtual ~Unit() = default;
    virtual Creature* ToCreature() { return nullptr; }
    virtual Creature const* ToCreature() const { return nullptr; }
    bool IsCreature() const { return ToCreature() != nullptr; }
};
struct Creature : Unit
{
    bool alive = false, bot = false, pet = false;
    uint32 hint = 0;
    unsigned dynamicFlagRefreshes = 0;
    Loot loot;
    bool IsAlive() const { return alive; }
    bool IsNPCBotOrPet() const { return bot; }
    bool IsPet() const { return pet; }
    Creature* ToCreature() override { return this; }
    Creature const* ToCreature() const override { return this; }
    void SetUInt32Value(uint16 field, uint32 value)
    {
        if (field != UNIT_FIELD_PADDING) std::abort();
        hint = value;
    }
    uint32 GetUInt32Value(uint16 field) const
    {
        if (field != UNIT_FIELD_PADDING) std::abort();
        return hint;
    }
    void ForceValuesUpdateAtIndex(uint32 field)
    {
        if (field != UNIT_DYNAMIC_FLAGS) std::abort();
        ++dynamicFlagRefreshes;
    }
};
struct ItemTemplate {uint32 Quality;};
struct ObjectMgr
{
    std::map<uint32, ItemTemplate> items{{1,{0}}, {2,{1}}, {3,{4}}, {4,{99}}};
    ItemTemplate const* GetItemTemplate(uint32 id) const
    {
        auto found = items.find(id);
        return found == items.end() ? nullptr : &found->second;
    }
};
inline ObjectMgr objectManager;
inline ObjectMgr* sObjectMgr = &objectManager;
struct Config
{
    bool enabled = true;
    template<class T> T GetOption(char const*, T) const { return enabled; }
};
inline Config config;
inline Config* sConfigMgr = &config;
namespace GameTime
{
    inline uint32 seconds = 10;
    inline std::chrono::seconds GetGameTime() { return std::chrono::seconds(seconds); }
}
struct ByteBuffer
{
    std::unordered_map<uint32,uint32> patched;
    template<class T> void put(uint32 position, T value) { patched[position] = value; }
};
struct BuildValuesCachePosPointers {std::unordered_map<uint16,uint32> other;};
struct UnitScript
{
    UnitScript(char const*, bool, std::vector<uint16>) { }
    virtual ~UnitScript() = default;
    virtual void OnUnitDeath(Unit*, Unit*) { }
    virtual void OnUnitUpdate(Unit*, uint32) { }
    virtual bool ShouldTrackValuesUpdatePosByIndex(Unit const*, uint8, uint16) { return false; }
    virtual void OnPatchValuesUpdate(Unit const*, ByteBuffer&, BuildValuesCachePosPointers&, Player*) { }
};
struct WorldScript
{
    WorldScript(char const*, std::vector<uint16>) { }
    virtual ~WorldScript() = default;
    virtual void OnAfterConfigLoad(bool) { }
};
#define LOG_INFO(...) ((void)0)
