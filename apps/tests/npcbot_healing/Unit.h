#ifndef NPCBOT_TEST_UNIT_H
#define NPCBOT_TEST_UNIT_H
#include "ObjectGuid.h"
#include <list>
#include <map>
#include <vector>
struct Map {};
struct Group;
struct Player;
struct Creature;
struct BotMgr;
struct Spell;
struct AuraEffect;
struct SpellInfo;
constexpr int UNIT_STATE_CASTING = 1, CURRENT_GENERIC_SPELL = 0, SPELL_STATE_PREPARING = 1;
constexpr int SPELL_AURA_PERIODIC_HEAL = 0, SPELL_EFFECT_HEAL = 10, HEAL = 0, DOT = 1;
constexpr int SPELL_AURA_MOD_HEALING_DONE_PERCENT = 1, SPELL_ATTR2_NO_TARGET_PER_SECOND_COST = 2;
constexpr int DYNOBJ_AURA_TYPE = 1, SPELL_MISS_NONE = 0, MAX_SPELL_EFFECTS = 3;
constexpr int TARGET_SELECT_CATEGORY_DEFAULT = 0, TARGET_SELECT_CATEGORY_AREA = 1;
constexpr int TARGET_OBJECT_TYPE_UNIT = 1, TARGET_REFERENCE_TYPE_CASTER = 1, TARGET_REFERENCE_TYPE_TARGET = 2;
class Unit
{
public:
    ObjectGuid guid;
    Map* map = nullptr;
    Player* player = nullptr;
    Creature* creature = nullptr;
    Spell* spell = nullptr;
    std::vector<AuraEffect*> auras;
    uint8 lastHealingIndex = 255;
    ObjectGuid GetGUID() const { return guid; }
    Map* GetMap() const { return map; }
    Map* FindMap() const { return map; }
    Player* ToPlayer() const { return player; }
    Creature* ToCreature() const { return creature; }
    bool IsNPCBot() const { return creature != nullptr; }
    bool IsAlive() const { return true; }
    bool HasUnitState(int) const { return spell != nullptr; }
    bool InSamePhase(Unit const*) const { return true; }
    Spell* GetCurrentSpell(int) const { return spell; }
    bool IsImmunedToAuraPeriodicTick(Unit*, SpellInfo const*) const { return false; }
    float GetTotalAuraMultiplier(int) const { return 1.0f; }
    std::vector<AuraEffect*> const& GetAuraEffectsByType(int) const { return auras; }
    uint32 SpellHealingBonusDone(Unit*, SpellInfo const*, uint32 amount, int, uint8 index, float = 0, uint32 = 1)
    {
        lastHealingIndex = index;
        return amount;
    }
    uint32 SpellHealingBonusTaken(Unit*, SpellInfo const*, uint32 amount, int, uint32 = 1) { return amount; }
};
struct GroupReference
{
    Player* player;
    GroupReference* nextRef = nullptr;
    Player* GetSource() const { return player; }
    GroupReference* next() const { return nextRef; }
};
struct Group
{
    GroupReference* first = nullptr;
    GroupReference* GetFirstMember() const { return first; }
};
struct Player : Unit
{
    Group* group = nullptr;
    BotMgr* manager = nullptr;
    Group* GetGroup() const { return group; }
    BotMgr* GetBotMgr() const { return manager; }
    bool HaveBot() const { return true; }
};
struct Creature : Unit
{
    Player* owner = nullptr;
    bool IsFreeBot() const { return owner == nullptr; }
    Player* GetBotOwner() const { return owner; }
};
struct SpellImplicitTargetInfo
{
    int category = TARGET_SELECT_CATEGORY_DEFAULT, object = TARGET_OBJECT_TYPE_UNIT, reference = 0;
    int GetSelectionCategory() const { return category; }
    int GetObjectType() const { return object; }
    int GetReferenceType() const { return reference; }
};
struct SpellEffectInfo
{
    int Effect = 0;
    int32 amount = 0;
    SpellImplicitTargetInfo TargetA, TargetB;
    int32 CalcValue(Unit*) const { return amount; }
};
struct SpellInfo
{
    SpellEffectInfo Effects[3];
    bool HasAttribute(int) const { return false; }
};
struct TargetInfo
{
    ObjectGuid targetGUID;
    uint32 effectMask = 0;
    bool processed = false;
    int missCondition = SPELL_MISS_NONE;
};
struct Spell
{
    struct Targets
    {
        ObjectGuid guid;
        ObjectGuid GetUnitTargetGUID() const { return guid; }
    } m_targets;
    Unit* caster;
    SpellInfo info;
    std::list<TargetInfo> selected;
    int state = SPELL_STATE_PREPARING;
    int32 remaining = 1000;
    std::list<TargetInfo> const* GetUniqueTargetInfo() const { return &selected; }
    SpellInfo const* GetSpellInfo() const { return &info; }
    Unit* GetCaster() const { return caster; }
    int getState() const { return state; }
    int32 GetTimer() const { return remaining; }
};
struct Aura
{
    int32 duration = 5000;
    int GetType() const { return 0; }
    int32 GetDuration() const { return duration; }
    uint32 GetStackAmount() const { return 1; }
};
struct AuraEffect
{
    Unit* caster;
    SpellInfo info;
    Aura base;
    uint32 period = 1000;
    int32 next = 500, amount = 200;
    Unit* GetCaster() const { return caster; }
    SpellInfo const* GetSpellInfo() const { return &info; }
    Aura const* GetBase() const { return &base; }
    int32 GetAmount() const { return amount; }
    uint8 GetEffIndex() const { return 0; }
    uint32 GetAmplitude() const { return period; }
    int32 GetPeriodicTimer() const { return next; }
};
#endif
