"""Prepare or compile the production holiday scaler against deterministic world fixtures."""
from pathlib import Path
import argparse
import re
import subprocess

REPO = Path(__file__).resolve().parents[2]

SUPPORT = r'''
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <map>
#include <set>
#include <vector>
#include "DataMap.h"
using uint8 = std::uint8_t;
using uint16 = std::uint16_t;
using uint32 = std::uint32_t;
using uint64 = std::uint64_t;
using int32 = std::int32_t;
unsigned checks = 0;
void expect(bool condition, char const* message)
{
    ++checks;
    if (!condition) { std::cerr << "FAIL: " << message << '\n'; std::exit(1); }
}
enum { CREATURE_ELITE_NORMAL, CREATURE_ELITE_ELITE, CREATURE_ELITE_RAREELITE,
    CREATURE_ELITE_WORLDBOSS, CREATURE_ELITE_RARE };
enum { RATE_CREATURE_NORMAL_HP, RATE_CREATURE_ELITE_ELITE_HP, RATE_CREATURE_ELITE_RAREELITE_HP,
    RATE_CREATURE_ELITE_WORLDBOSS_HP, RATE_CREATURE_ELITE_RARE_HP };
enum { SPELL_EFFECT_WEAPON_DAMAGE_NOSCHOOL, SPELL_EFFECT_WEAPON_DAMAGE,
    SPELL_EFFECT_NORMALIZED_WEAPON_DMG, SPELL_EFFECT_WEAPON_PERCENT_DAMAGE,
    SPELL_AURA_PERIODIC_DAMAGE_PERCENT, SPELL_EFFECT_SCHOOL_DAMAGE, SPELL_EFFECT_HEALTH_LEECH,
    SPELL_EFFECT_POWER_BURN, SPELL_AURA_PERIODIC_DAMAGE, SPELL_AURA_PERIODIC_LEECH,
    SPELL_AURA_DAMAGE_SHIELD, SPELL_AURA_PROC_TRIGGER_DAMAGE, SPELL_ATTR0_SCALES_WITH_CREATURE_LEVEL };
enum { UNIT_MOD_HEALTH, UNIT_MOD_MANA, UNIT_MOD_ARMOR, UNIT_MOD_ATTACK_POWER,
    UNIT_MOD_ATTACK_POWER_RANGED };
enum { BASE_VALUE, POWER_MANA, MINDAMAGE = 0, MAXDAMAGE = 1 };
enum WeaponAttackType { BASE_ATTACK, OFF_ATTACK, RANGED_ATTACK };
enum { UNITHOOK_MODIFY_SPELL_DAMAGE_TAKEN, UNITHOOK_MODIFY_PERIODIC_DAMAGE_AURAS_TICK };
struct SpellEffectInfo
{
    uint32 Effect = 0, ApplyAuraName = 0, TriggerSpell = 0;
    float RealPointsPerLevel = 0;
};
struct SpellInfo
{
    std::set<int> effects, auras;
    std::array<SpellEffectInfo, 3> Effects{};
    uint32 SpellLevel = 0;
    bool nativeLevelScaling = false;
    bool HasAttribute(int) const { return nativeLevelScaling; }
    bool HasEffect(int effect) const { return effects.contains(effect); }
    bool HasAura(int aura) const { return auras.contains(aura); }
};
struct SpellManager
{
    std::map<uint32, SpellInfo> spells;
    SpellInfo const* GetSpellInfo(uint32 id) const
    {
        auto found = spells.find(id);
        return found == spells.end() ? nullptr : &found->second;
    }
} spellManager;
SpellManager* sSpellMgr = &spellManager;
struct Map;
struct Creature;
struct WorldObject
{
    Map* map = nullptr;
    Map* FindMap() const { return map; }
    Map* GetMap() const { return map; }
};
struct Unit : WorldObject
{
    virtual ~Unit() = default;
    virtual Creature const* ToCreature() const { return nullptr; }
};
struct Player : Unit
{
    uint8 level = 60;
    bool gm = false;
    uint8 GetLevel() const { return level; }
    bool IsGameMaster() const { return gm; }
};
struct PlayerReference
{
    Player* player;
    Player* GetSource() const { return player; }
};
struct Map
{
    std::vector<PlayerReference> players;
    auto const& GetPlayers() const { return players; }
};
struct CreatureTemplate
{
    uint8 unit_class = 1, expansion = 2;
    uint32 rank = CREATURE_ELITE_ELITE;
    float ModHealth = 21, ModMana = 1, ModArmor = 1;
};
struct CreatureBaseStats
{
    std::array<float, 3> BaseHealth{}, BaseDamage{};
    float BaseArmor = 0;
    uint32 BaseMana = 0, AttackPower = 0, RangedAttackPower = 0;
    uint32 GenerateMana(CreatureTemplate const* profile) const
    { return uint32(std::ceil(BaseMana * profile->ModMana)); }
    float GenerateArmor(CreatureTemplate const* profile) const
    { return std::ceil(BaseArmor * profile->ModArmor); }
};
struct ObjectManager
{
    std::map<uint32, CreatureTemplate> templates;
    std::map<std::pair<uint8, uint8>, CreatureBaseStats> stats;
    std::map<std::pair<uint8, uint8>, CreatureBaseStats> exactStats;
    CreatureTemplate const* GetCreatureTemplate(uint32 entry) const
    {
        auto found = templates.find(entry);
        return found == templates.end() ? nullptr : &found->second;
    }
    CreatureBaseStats const* GetCreatureBaseStats(uint8 level, uint8 unitClass)
    {
        auto exact = exactStats.find({level, unitClass});
        if (exact != exactStats.end())
            return &exact->second;
        auto& row = stats[{level, unitClass}];
        for (uint8 expansion = 0; expansion < 3; ++expansion)
        {
            row.BaseHealth[expansion] = level * (expansion + 1.0f) * unitClass * 10;
            row.BaseDamage[expansion] = level * (expansion + 1.0f);
        }
        row.BaseArmor = level * 4;
        row.BaseMana = level * 3;
        row.AttackPower = level * 2;
        row.RangedAttackPower = level;
        return &row;
    }
} manager;
ObjectManager* sObjectMgr = &manager;
struct World
{
    std::array<float, 5> rates{1, 1, 1, 1, 1};
    float getRate(int rate) const { return rates.at(rate); }
} world;
World* sWorld = &world;
struct Creature : Unit
{
    DataMap CustomData;
    uint32 entry = 23872, health = 0, maxHealth = 0, mana = 0, maxMana = 0;
    uint32 createHealth = 0, createMana = 0, resetDamageReq = 0;
    uint8 level = 1;
    bool controlled = false;
    uint16 loot = 1;
    std::array<float, 5> baseStats{};
    std::array<std::array<float, 2>, 3> weapon{};
    Creature const* ToCreature() const override { return this; }
    uint32 GetEntry() const { return entry; }
    bool IsControlledByPlayer() const { return controlled; }
    CreatureTemplate const* GetCreatureTemplate() const { return manager.GetCreatureTemplate(entry); }
    void SetLevel(uint8 value) { level = value; }
    void SetLootMode(uint16 value) { loot = value; }
    void SetCreateHealth(uint32 value) { createHealth = value; }
    void SetCreateMana(uint32 value) { createMana = value; }
    void SetStatFlatModifier(int stat, int, float value) { baseStats.at(stat) = value; }
    void SetBaseWeaponDamage(WeaponAttackType attack, int side, float value) { weapon.at(attack).at(side) = value; }
    void UpdateAllStats()
    {
        maxHealth = uint32(baseStats[UNIT_MOD_HEALTH]);
        maxMana = uint32(baseStats[UNIT_MOD_MANA]);
    }
    uint32 GetMaxHealth() const { return maxHealth; }
    uint32 GetMaxPower(int) const { return maxMana; }
    void SetHealth(uint32 value) { health = value; }
    void SetPower(int, uint32 value) { mana = value; }
    void ResetPlayerDamageReq() { ++resetDamageReq; }
};
struct UnitScript
{
    UnitScript(char const*, bool, std::vector<uint16>) { }
    virtual ~UnitScript() = default;
    virtual void ModifySpellDamageTaken(Unit*, Unit*, int32&, SpellInfo const*) { }
    virtual void ModifyPeriodicDamageAurasTick(Unit*, Unit*, uint32&, SpellInfo const*) { }
};
namespace HolidayEncounter { bool IsManagedEntry(uint32); }
'''

TESTS = r'''
int main()
{
    using namespace HolidayEncounter;
    Map map, otherMap;
    WorldObject source;
    source.map = &map;
    Player starter, visitor, gm;
    starter.map = &map;
    visitor.map = &map;
    gm.map = &map;
    gm.gm = true;
    gm.level = 80;
    map.players = {{&starter}, {&visitor}, {&gm}};
    expect(SelectBracket(&starter, &source, 60) == 60, "observing GM does not promote a60party");
    starter.level = 59;
    visitor.level = 80;
    expect(SelectBracket(&starter, &source, 60) == 0, "underlevel starter cannot borrow party eligibility");
    starter.level = 60;
    expect(SelectBracket(&starter, &source, 60) == 80, "highest participant prevents lowbracket farming");
    visitor.level = 79;
    expect(SelectBracket(&starter, &source, 60) == 70, "levels70to79 select70");
    visitor.level = 69;
    expect(SelectBracket(&starter, &source, 60) == 60, "levels60to69 select60");
    starter.level = 69;
    expect(SelectBracket(&starter, &source, 70) == 0, "Ahune requires70");
    expect(SelectBracket(&gm, &source, 60) == 80, "starting GM participates in bracket choice");
    starter.map = &otherMap;
    expect(SelectBracket(&starter, &source, 60) == 0, "starter must share source instance");
    starter.map = &map;
    expect(SelectBracket(nullptr, &source, 60) == 0, "missing starter rejected");
    expect(SelectBracket(&starter, nullptr, 60) == 0, "missing source rejected");
    expect(LootMode(60) == 4 && LootMode(70) == 2 && LootMode(80) == 1, "three exclusive lootmodes");
    expect(LootMode(0) == 0 && LootMode(75) == 0, "invalid bracket cannot select loot");
    for (uint32 entry : {23872,23795,26764,26776,26822,23682,23775,23694,23545,
        25740,26338,25865,25755,25756,25757})
    {
        expect(IsManagedEntry(entry), "every combat boss and add owns its scaling");
        manager.templates[entry] = {};
    }
    expect(!IsManagedEntry(9938) && !IsManagedEntry(25985), "Magmus and visual helpers remain unrelated");

    // Literal expected outcomes for every managed entry and supported bracket. The default
    // synthetic fixture uses ModHealth 21; Ahune and its core use the shared 40x profile.
    struct ManagedHealthRow
    {
        uint32 entry;
        std::array<uint32, 3> health;
    };
    std::array<ManagedHealthRow, 15> const managedHealth{{
        {23872, {15215, 35259, 52290}},
        {23795, {12600, 29400, 50400}},
        {26764, {12600, 29400, 50400}},
        {26776, {12600, 29400, 50400}},
        {26822, {12600, 29400, 50400}},
        {23682, {14973, 34776, 51660}},
        {23775, {14973, 34776, 51660}},
        {23694, {12600, 29400, 50400}},
        {23545, {12600, 29400, 50400}},
        {25740, {24800, 57600, 98400}},
        {26338, {24800, 57600, 98400}},
        {25865, {24800, 57600, 98400}},
        {25755, {12600, 29400, 50400}},
        {25756, {12600, 29400, 50400}},
        {25757, {12600, 29400, 50400}},
    }};
    std::array<uint8, 3> const brackets{60, 70, 80};
    unsigned raisedProfiles = 0;
    for (ManagedHealthRow const& row : managedHealth)
    {
        Creature subject;
        subject.entry = row.entry;
        subject.map = &map;
        bool const raisedEntry = row.entry == 23872 || row.entry == 23682 || row.entry == 23775;
        uint8 const offset = row.entry == 23872 ? 3 :
            row.entry == 23682 || row.entry == 23775 || row.entry == 25740 ||
                row.entry == 26338 || row.entry == 25865 ? 2 : 0;
        bool const ahuneProfile = row.entry == 25740 || row.entry == 26338 || row.entry == 25865;
        for (std::size_t index = 0; index < brackets.size(); ++index)
        {
            uint8 const bracket = brackets[index];
            uint8 const level = bracket + offset;
            uint32 const baseline = level * (index + 1) * 10 * (ahuneProfile ? 40 : 21);
            Apply(&subject, bracket);
            expect(subject.maxHealth == row.health[index] && subject.createHealth == row.health[index],
                "managed-entry matrix has exact health and only the approved lower brackets are raised");
            expect((subject.maxHealth > baseline) == (raisedEntry && bracket != 80),
                "only Coren, Horseman and detached head gain health at 60/70; every 80 profile is unchanged");
            raisedProfiles += subject.maxHealth > baseline;
            expect(subject.level == level && GetBracket(&subject) == bracket &&
                subject.loot == (bracket == 60 ? 4 : bracket == 70 ? 2 : 1),
                "health tuning preserves managed levels, attempt bracket and exclusive loot modes");
            expect(subject.weapon[BASE_ATTACK][MINDAMAGE] == level * (index + 1) &&
                subject.baseStats[UNIT_MOD_ATTACK_POWER] == level * 2 &&
                subject.baseStats[UNIT_MOD_ARMOR] == level * 4 && subject.maxMana == level * 3,
                "health-only tuning preserves weapon damage, attack power, armor and mana for every profile");
            subject.health = 1;
            Apply(&subject, bracket);
            expect(subject.maxHealth == row.health[index] && subject.health == row.health[index],
                "reapplying every profile refills without compounding the bracket health bonus");
        }
        Apply(&subject, 60);
        expect(subject.maxHealth == row.health[0], "fresh 60 attempt after 80 restores one lower-bracket profile");
    }
    expect(raisedProfiles == 6, "exactly three entries times two brackets receive increased health");

    expect(BracketHealth(23682, 60, 1) == 2 && BracketHealth(23775, 70, 20) == 23 &&
        BracketHealth(23872, 60, 0) == 0, "integer ceil preserves tiny health without float rounding");
    uint32 const maximumHealth = std::numeric_limits<uint32>::max();
    expect(BracketHealth(23682, 60, maximumHealth) == maximumHealth &&
        BracketHealth(23775, 70, 4000000000u) == maximumHealth,
        "health bonus saturates at uint32 maximum without wrapping");
    for (uint8 bracket : {uint8(0), uint8(75), uint8(80), uint8(255)})
        expect(BracketHealth(23872, bracket, maximumHealth) == maximumHealth,
            "80 and unsupported brackets return the input health exactly");
    expect(BracketHealth(9938, 60, 1234) == 1234 && BracketHealth(25740, 70, 1234) == 1234,
        "unrelated and other holiday bosses remain outside the health bonus");

    Creature coren;
    coren.map = &map;
    Apply(&coren, 60);
    uint32 const health60 = coren.maxHealth;
    expect(coren.level == 63 && coren.loot == 4 && GetBracket(&coren) == 60, "Coren60 lockslevel63 and lowloot");
    expect(coren.maxHealth == 15215, "Vanilla base 13230 receives one 15 percent increase after rank scaling");
    expect(coren.weapon[BASE_ATTACK][MINDAMAGE] == 63 && coren.baseStats[UNIT_MOD_ATTACK_POWER] == 126,
        "melee and attackpower use selectedstats");
    expect(coren.baseStats[UNIT_MOD_ARMOR] == 252 && coren.maxMana == 189,
        "armor and mana use selectedstats");
    Apply(&coren, 60);
    expect(coren.maxHealth == health60, "reapplying does not compound stats");
    Apply(&coren, 80);
    expect(coren.level == 83 && coren.loot == 1 && coren.maxHealth == 83 * 30 * 21,
        "resetting80 removes lowbracket profile");
    Apply(&coren, 60);
    expect(coren.maxHealth == health60 && coren.loot == 4, "fresh60pull resets exclusively");
    world.rates[RATE_CREATURE_ELITE_ELITE_HP] = 2;
    Apply(&coren, 60);
    expect(coren.maxHealth == 30429, "rank-scaled base 26460 receives ceil 15 percent once, after the rate");
    world.rates[RATE_CREATURE_ELITE_ELITE_HP] = 1;
    Apply(&coren, 75);
    expect(GetBracket(&coren) == 60, "invalid application cannot overwrite fight bracket");
    Creature ahune, core;
    ahune.entry = 25740;
    core.entry = 25865;
    manager.templates[core.entry].unit_class = 2;
    manager.templates[core.entry].rank = CREATURE_ELITE_NORMAL;
    manager.templates[core.entry].ModHealth = 99;
    for (uint8 bracket : {uint8(70), uint8(80)})
    {
        Apply(&ahune, bracket);
        Apply(&core, bracket);
        expect(ahune.maxHealth == core.maxHealth && ahune.level == core.level,
            "Ahune absolute-health link has identical boss/core maximum");
        expect(ahune.maxHealth == (bracket + 2) * (bracket == 70 ? 20 : 30) * 40,
            "Ahune health uses approved40x profile");
    }
    Creature unrelated;
    unrelated.entry = 9938;
    Apply(&unrelated, 60);
    expect(unrelated.level == 1 && !GetBracket(&unrelated), "unrelated creature cannot be scaled");
    HolidaySpellScaling spellScaling;
    SpellInfo numeric;
    int32 direct = 2490;
    Apply(&coren, 60);
    spellScaling.ModifySpellDamageTaken(nullptr, &coren, direct, &numeric);
    expect(direct >= 629 && direct <= 630, "directnumeric damage uses63exp0 versus83exp2");
    uint32 periodic = 2490;
    spellScaling.ModifyPeriodicDamageAurasTick(nullptr, &coren, periodic, &numeric);
    expect(periodic == uint32(direct), "periodicnumeric damage uses samefactor exactlyonce");
    for (int effect : {SPELL_EFFECT_WEAPON_DAMAGE_NOSCHOOL, SPELL_EFFECT_WEAPON_DAMAGE,
        SPELL_EFFECT_NORMALIZED_WEAPON_DMG, SPELL_EFFECT_WEAPON_PERCENT_DAMAGE})
    {
        SpellInfo weapon;
        weapon.effects.insert(effect);
        direct = 1000;
        spellScaling.ModifySpellDamageTaken(nullptr, &coren, direct, &weapon);
        expect(direct == 1000, "weaponspell is notscaled twice");
    }
    SpellInfo percent;
    percent.auras.insert(SPELL_AURA_PERIODIC_DAMAGE_PERCENT);
    periodic = 1000;
    spellScaling.ModifyPeriodicDamageAurasTick(nullptr, &coren, periodic, &percent);
    expect(periodic == 1000, "percenthealth mechanics staypercenthealth");
    direct = 2147483647;
    spellScaling.ModifySpellDamageTaken(nullptr, &starter, direct, &numeric);
    expect(direct == 2147483647, "unmanagedplayer damage staysbyteexact withoutfloatrounding");
    Apply(&coren, 80);
    direct = 2147483647;
    spellScaling.ModifySpellDamageTaken(nullptr, &coren, direct, &numeric);
    expect(direct == 2147483647, "80baseline retains exactnumeric damage");

    // Live creature_classlevelstats, class1. Hailstone25755 uses native expansion2;
    // Pulverize2676 has SpellLevel20 and SCALES_WITH_CREATURE_LEVEL with no per-level coefficient.
    manager.exactStats[{20, 1}].BaseDamage = {9.6823f, 9.6823f, 9.6823f};
    manager.exactStats[{60, 1}].BaseDamage = {33.9625f, 53.4755f, 53.4755f};
    manager.exactStats[{70, 1}].BaseDamage = {40.5714f, 104.527f, 123.779f};
    manager.exactStats[{80, 1}].BaseDamage = {47.2377f, 131.186f, 164.924f};
    Creature hailstone;
    hailstone.entry = 25755;
    SpellInfo pulverize;
    pulverize.SpellLevel = 20;
    pulverize.nativeLevelScaling = true;
    pulverize.Effects[0].Effect = SPELL_EFFECT_SCHOOL_DAMAGE;
    for (uint8 bracket : {uint8(60), uint8(70), uint8(80)})
    {
        Apply(&hailstone, bracket);
        uint8 expansion = bracket == 60 ? 0 : bracket == 70 ? 1 : 2;
        float nativeDamage = manager.exactStats[{bracket, 1}].BaseDamage[2];
        float desiredDamage = manager.exactStats[{bracket, 1}].BaseDamage[expansion];
        int32 rawNativeHit = int32(70.0f * nativeDamage / 9.6823f);
        direct = rawNativeHit;
        spellScaling.ModifySpellDamageTaken(nullptr, &hailstone, direct, &pulverize);
        expect(std::abs(double(direct) - 70.0 * desiredDamage / 9.6823) < 2.0,
            "Pulverize uses one selected-expansion level curve after core native scaling");
        if (bracket == 80)
            expect(direct == rawNativeHit, "native-level spell80baseline remains byteexact");
    }
    Apply(&hailstone, 70);
    auto holidayOnly = [&](SpellInfo const& spell, char const* message)
    {
        direct = 1000;
        spellScaling.ModifySpellDamageTaken(nullptr, &hailstone, direct, &spell);
        expect(direct == int32(1000.0f * 104.527f / 164.924f), message);
    };
    SpellInfo levelZero = pulverize;
    levelZero.SpellLevel = 0;
    holidayOnly(levelZero, "SpellLevel0 flag alone does not imply native level scaling");
    SpellInfo explicitLevel = pulverize;
    explicitLevel.Effects[0].RealPointsPerLevel = 2;
    holidayOnly(explicitLevel, "explicit per-level coefficient suppresses native compensation");
    SpellInfo chained = pulverize;
    chained.Effects[0].TriggerSpell = 99;
    spellManager.spells[99].nativeLevelScaling = true;
    holidayOnly(chained, "already level-scaled trigger suppresses parent compensation");
    hailstone.controlled = true;
    holidayOnly(pulverize, "player-controlled creature does not receive native compensation");
    hailstone.controlled = false;
    SpellInfo nativeDot = pulverize;
    nativeDot.Effects[0].Effect = 0;
    nativeDot.Effects[0].ApplyAuraName = SPELL_AURA_PERIODIC_DAMAGE;
    periodic = uint32(70.0f * 123.779f / 9.6823f);
    spellScaling.ModifyPeriodicDamageAurasTick(nullptr, &hailstone, periodic, &nativeDot);
    expect(std::abs(double(periodic) - 70.0 * 104.527 / 9.6823) < 2.0,
        "native periodic damage also uses one selected-expansion level curve");
    holidayOnly(nativeDot, "periodic compensation does not affect unrelated direct damage on same spell");
    manager.templates[25755].expansion = 1;
    Apply(&hailstone, 70);
    direct = int32(70.0f * 104.527f / 9.6823f);
    spellScaling.ModifySpellDamageTaken(nullptr, &hailstone, direct, &pulverize);
    double expectedExpansion1 = (70.0 * 131.186 / 9.6823) * (104.527 / 164.924);
    expect(std::abs(double(direct) - expectedExpansion1) < 2.0,
        "native compensation reads actual template expansion rather than assuming WotLK");

    // Live Dinklepack creature_classlevelstats and HealthModifier values audited 2026-10-07.
    // These examples exercise Apply itself, including native class differences between body/head.
    manager.exactStats[{62, 2}].BaseHealth = {2590, 4274, 1};
    manager.exactStats[{72, 2}].BaseHealth = {3422, 5903, 9610};
    manager.exactStats[{82, 2}].BaseHealth = {4518, 7794, 13481};
    manager.exactStats[{62, 1}].BaseHealth = {3237, 5341, 1};
    manager.exactStats[{72, 1}].BaseHealth = {4278, 7380, 9610};
    manager.exactStats[{82, 1}].BaseHealth = {5647, 9741, 13481};
    manager.exactStats[{63, 1}].BaseHealth = {3331, 5527, 1};
    manager.exactStats[{73, 1}].BaseHealth = {4399, 7588, 9940};
    manager.exactStats[{83, 1}].BaseHealth = {5808, 11570, 13945};
    manager.templates[23682].unit_class = 2;
    manager.templates[23682].ModHealth = 10;
    manager.templates[23775].unit_class = 1;
    manager.templates[23775].ModHealth = 5;
    manager.templates[23872].unit_class = 1;
    manager.templates[23872].ModHealth = 21;
    std::array<ManagedHealthRow, 3> const liveHealth{{
        {23682, {29785, 67885, 134810}},
        {23775, {18613, 42435, 67405}},
        {23872, {80444, 183251, 292845}},
    }};
    for (ManagedHealthRow const& row : liveHealth)
    {
        Creature subject;
        subject.entry = row.entry;
        for (std::size_t index = 0; index < brackets.size(); ++index)
        {
            Apply(&subject, brackets[index]);
            expect(subject.maxHealth == row.health[index] && subject.health == row.health[index] &&
                subject.createHealth == row.health[index],
                "live baseline body/head/Coren health examples match exact 60/70 boost and unchanged 80");
            Apply(&subject, brackets[index]);
            expect(subject.maxHealth == row.health[index], "live profiles do not compound on repeated Apply");
        }
        Apply(&subject, 60);
        expect(subject.maxHealth == row.health[0], "live profile resets from 80 to the correct boosted 60 health");
    }
    std::cout << "PASS: " << checks << " production holiday scaling checks\n";
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cmake", default="cmake")
    parser.add_argument("--emit-only", action="store_true",
                        help="Write the harness and CMakeLists without configuring, compiling or running them")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    production = (REPO / "src/server/scripts/Custom/HolidayEncounterScaling.cpp").read_text(encoding="utf-8")
    production = re.sub(r'^#include[^\n]*\n', '', production, flags=re.MULTILINE)
    (output / "scaling.cpp").write_text(SUPPORT + production + TESTS, encoding="utf-8", newline="\n")
    includes = (REPO / "src/common/Utilities").as_posix()
    (output / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.25)\nproject(HolidayScaling LANGUAGES CXX)\n"
        "set(CMAKE_CXX_STANDARD 20)\nadd_executable(holiday-scaling scaling.cpp)\n"
        f'target_include_directories(holiday-scaling PRIVATE "{includes}")\n', encoding="utf-8")
    if args.emit_only:
        print(f"PREPARED ONLY: {output / 'scaling.cpp'}; not configured, compiled or run")
        return
    for command in [
        [args.cmake, "-S", str(output), "-B", str(output / "build"), "-G", "Visual Studio 18 2026"],
        [args.cmake, "--build", str(output / "build"), "--config", "Release", "--parallel", "2"],
        [str(output / "build/Release/holiday-scaling.exe")],
    ]:
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
