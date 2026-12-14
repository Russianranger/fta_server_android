"""Exercise extracted Ahune save, bracket, loot and phase-health code without a server."""
from pathlib import Path
import argparse
import subprocess
import sys

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/npcbot-regressions"))
from verify import definition

INSTANCE = "src/server/scripts/Outland/CoilfangReservoir/SlavePens/instance_the_slave_pens.cpp"
BOSS = "src/server/scripts/Outland/CoilfangReservoir/SlavePens/boss_ahune.cpp"
HEADER = "src/server/scripts/Outland/CoilfangReservoir/SlavePens/the_slave_pens.h"
PETS = "src/server/scripts/Custom/HolidayRewardPets.cpp"

SUPPORT = r'''
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
using uint8 = std::uint8_t;
using uint16 = std::uint16_t;
using uint32 = std::uint32_t;
using int32 = std::int32_t;
using namespace std::chrono_literals;
unsigned checks = 0;
void expect(bool condition, char const* message)
{
    ++checks;
    if (!condition)
    {
        std::cerr << "FAIL: " << message << '\n';
        std::exit(1);
    }
}
'''

STUBS = r'''
constexpr uint32 UNIT_FLAG_NOT_SELECTABLE = 1;
constexpr uint32 UNIT_STAND_STATE_STAND = 0;
constexpr uint32 UNIT_STAND_STATE_SUBMERGED = 1;
constexpr uint32 EMOTE_ONESHOT_SUBMERGE = 2;
struct Creature;
struct AIStub
{
    Creature* owner = nullptr;
    int32 action = 0;
    uint32 healthAtAction = 0;
    void DoAction(int32 value);
};
struct Creature
{
    uint32 health = 100, maxHealth = 100;
    AIStub ai{this};
    uint32 GetHealth() const { return health; }
    void SetHealth(uint32 value) { health = std::min(value, maxHealth); }
    AIStub* AI() { return &ai; }
    void RemoveAurasDueToSpell(uint32) { }
    void RemoveUnitFlag(uint32) { }
    void SetUnitFlag(uint32) { }
    void SetStandState(uint32) { }
    void HandleEmoteCommand(uint32) { }
};
void AIStub::DoAction(int32 value)
{
    action = value;
    healthAtAction = owner->GetHealth();
}
struct GameObject
{
    uint32 entry;
    uint16 lootMode = 1;
    uint32 GetEntry() const { return entry; }
    void SetLootMode(uint16 value) { lootMode = value; }
};
struct InstanceScript
{
    std::array<EncounterState, MAX_ENCOUNTER> states{};
    Creature* core = nullptr;
    uint32 baseGameObjectCreates = 0;
    bool ReadSaveDataHeaders(std::istringstream& data)
    {
        char first = 0, second = 0;
        return bool(data >> first >> second) && first == 'S' && second == 'P';
    }
    void SetBossState(uint32 id, EncounterState state) { states.at(id) = state; }
    EncounterState GetBossState(uint32 id) const { return states.at(id); }
    void OnGameObjectCreate(GameObject*) { ++baseGameObjectCreates; }
    Creature* GetCreature(uint32 id) { return id == DATA_FROZEN_CORE ? core : nullptr; }
};
struct EventStub
{
    uint32 scheduled = 0, resets = 0;
    void ScheduleEvent(uint32 id, std::chrono::seconds) { scheduled = id; }
    void Reset() { ++resets; scheduled = 0; }
};
enum WeaponAttackType { BASE_ATTACK, OFF_ATTACK, RANGED_ATTACK };
enum WeaponDamageRange { MINDAMAGE, MAXDAMAGE };
struct CreatureTemplate { uint8 unit_class = 1; };
struct CreatureBaseStats { float BaseDamage[3]{33.9625f, 53.4755f, 53.4755f}; };
struct ObjectMgrStub
{
    CreatureBaseStats stats;
    uint8 selectedLevel = 0, selectedClass = 0;
    CreatureBaseStats const* GetCreatureBaseStats(uint8 level, uint8 unitClass)
    {
        selectedLevel = level;
        selectedClass = unitClass;
        return &stats;
    }
} objectMgr;
ObjectMgrStub* sObjectMgr = &objectMgr;
struct Guardian
{
    uint32 entry;
    CreatureTemplate profile;
    std::array<std::array<float, 2>, 3> weapons{{{40.5714f, 60.8571f},
        {40.5714f, 60.8571f}, {40.5714f, 60.8571f}}};
    float attackPower = 24.0f;
    uint32 GetEntry() const { return entry; }
    CreatureTemplate const* GetCreatureTemplate() const { return &profile; }
    void SetBaseWeaponDamage(WeaponAttackType type, WeaponDamageRange range, float value)
    {
        weapons.at(type).at(range) = value;
    }
};
'''

TESTS = r'''
int main()
{
    AhuneInstance legacy;
    legacy.Load("S P ");
    expect(std::all_of(legacy.states.begin(), legacy.states.end(),
        [](auto state) { return state == NOT_STARTED; }), "headers-only legacy save stays restartable");
    expect(legacy.GetData(DATA_AHUNE_BRACKET) == 0, "legacy save cannot silently award level 80 loot");
    legacy.Load(nullptr);
    legacy.Load("wrong headers");
    expect(legacy.GetData(DATA_AHUNE_BRACKET) == 0, "invalid saves do not select a bracket");

    AhuneInstance saved;
    saved.Load("S P 3 0 0 3 70 ");
    expect(saved.GetBossState(DATA_MENNU_THE_BETRAYER) == DONE, "preserve normal dungeon boss completion");
    expect(saved.GetBossState(DATA_AHUNE) == DONE, "preserve Ahune completion");
    expect(saved.GetData(DATA_AHUNE_BRACKET) == 70, "preserve completed level 70 bracket");
    std::ostringstream extra;
    saved.WriteSaveDataMore(extra);
    expect(extra.str() == "70 ", "serialize bracket numerically, not as a character");
    saved.SetData(DATA_AHUNE_BRACKET, 80);
    expect(saved.GetData(DATA_AHUNE_BRACKET) == 70, "completed encounter cannot change rewards");

    AhuneInstance interrupted;
    interrupted.Load("S P 1 2 4 1 80 ");
    expect(std::all_of(interrupted.states.begin(), interrupted.states.end(),
        [](auto state) { return state == NOT_STARTED; }), "interrupted and transient states reset on reload");
    expect(interrupted.GetData(DATA_AHUNE_BRACKET) == 80, "interrupted 80 bracket is parsed");
    AhuneInstance truncated;
    truncated.Load("S P 3 0");
    expect(truncated.GetBossState(DATA_AHUNE) == NOT_STARTED, "truncated save initializes missing state");
    AhuneInstance invalid;
    invalid.Load("S P 0 0 0 99 60");
    expect(invalid.GetBossState(DATA_AHUNE) == NOT_STARTED, "invalid encounter state is rejected");
    expect(invalid.GetData(DATA_AHUNE_BRACKET) == 0, "Ahune has no level 60 bracket");

    AhuneInstance selection;
    selection.SetData(DATA_AHUNE_BRACKET, 60);
    expect(selection.GetData(DATA_AHUNE_BRACKET) == 0, "sub-70 bracket cannot be assigned");
    selection.SetData(DATA_AHUNE_BRACKET, 70);
    selection.SetBossState(DATA_AHUNE, IN_PROGRESS);
    selection.SetData(DATA_AHUNE_BRACKET, 80);
    expect(selection.GetData(DATA_AHUNE_BRACKET) == 70, "late level 80 arrival cannot promote active fight");
    selection.SetBossState(DATA_AHUNE, FAIL);
    selection.SetData(DATA_AHUNE_BRACKET, 80);
    expect(selection.GetData(DATA_AHUNE_BRACKET) == 80, "next attempt can select a new bracket after wipe");
    selection.SetData(99999, 70);
    expect(selection.GetData(DATA_AHUNE_BRACKET) == 80, "unrelated data cannot alter bracket");

    GameObject mainChest{GO_ICE_CHEST_BOTTLES}, legacyChest{GO_ICE_CHEST}, unrelated{99999};
    saved.OnGameObjectCreate(&mainChest);
    saved.OnGameObjectCreate(&legacyChest);
    expect(mainChest.lootMode == 2 && legacyChest.lootMode == 2, "both Ahune chest entries use locked 70 loot");
    selection.OnGameObjectCreate(&mainChest);
    expect(mainChest.lootMode == 1, "80 chest retains native loot mode");
    invalid.OnGameObjectCreate(&mainChest);
    expect(mainChest.lootMode == 0, "unknown bracket does not expose high-tier loot");
    saved.OnGameObjectCreate(&unrelated);
    expect(unrelated.lootMode == 1, "unrelated dungeon chest is untouched");
    expect(saved.baseGameObjectCreates == 3, "native gameobject registration is preserved");

    Creature boss, core;
    AhuneInstance phaseInstance;
    phaseInstance.core = &core;
    AhunePhases phases{&boss, &phaseInstance};
    boss.SetHealth(90);
    core.SetHealth(60);
    phases.Emerge();
    expect(boss.GetHealth() == 60, "last partial sync interval of core damage survives resurfacing");
    expect(core.ai.action == ACTION_AHUNE_RESURFACE && core.ai.healthAtAction == 60,
        "core becomes protected only after health is transferred");
    expect(phases.events.scheduled == EVENT_SYNCH_HEALTH, "resurfacing resumes native periodic health link");
    boss.SetHealth(40);
    core.SetHealth(60);
    phases.Submerge();
    expect(core.GetHealth() == 40, "last partial sync interval of boss damage survives submerging");
    expect(core.ai.action == ACTION_AHUNE_RETREAT && core.ai.healthAtAction == 40,
        "core becomes attackable only after health is transferred");
    expect(phases.events.resets == 1, "submerging cancels obsolete boss-phase events");
    phaseInstance.core = nullptr;
    phases.Emerge();
    phases.Submerge();
    expect(boss.GetHealth() == 40, "missing core cannot fabricate boss health");

    HolidayPetFixture petHook;
    petHook.OnInitStatsForLevel(nullptr, 60);
    for (uint32 entry : { NPC_BREWMAIDEN, NPC_BLACK_BREWMAIDEN, NPC_PUMPKIN_SOLDIER })
    {
        Guardian guardian{entry};
        petHook.OnInitStatsForLevel(&guardian, 60);
        expect(objectMgr.selectedLevel == 60 && objectMgr.selectedClass == 1,
            "holiday companion selects actual owner-level creature stats");
        expect(std::all_of(guardian.weapons.begin(), guardian.weapons.end(), [](auto const& damage)
            { return damage[0] == 33.9625f && damage[1] == 33.9625f * 1.5f; }),
            "all companion weapon ranges drop their fixed level 70 base damage");
        expect(guardian.attackPower == 24.0f, "existing guardian attack-power calculation remains intact");
    }
    for (uint8 level : {70, 80})
    {
        Guardian guardian{NPC_PUMPKIN_SOLDIER};
        auto original = guardian.weapons;
        petHook.OnInitStatsForLevel(&guardian, level);
        expect(guardian.weapons == original, "native 70 and 80 reward pets retain existing damage");
    }
    Guardian unrelatedGuardian{99999};
    auto original = unrelatedGuardian.weapons;
    petHook.OnInitStatsForLevel(&unrelatedGuardian, 60);
    expect(unrelatedGuardian.weapons == original, "unrelated low-level guardians are untouched");
    std::cout << "PASS: " << checks << " extracted Ahune and reward-pet checks\n";
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cmake", default="cmake")
    args = parser.parse_args()
    output = args.output.resolve()
    if output == REPO or REPO in output.parents:
        parser.error("--output must be outside the source repository")
    output.mkdir(parents=True, exist_ok=True)
    source = SUPPORT
    for path, signature in [
        ("src/server/game/Instances/InstanceScript.h", "enum EncounterState"),
        (HEADER, "enum SPDataTypes"), (HEADER, "enum SPGameObjectIds"),
        (BOSS, "enum Spells"), (BOSS, "enum Events"), (BOSS, "enum Actions"),
        (PETS, "enum HolidayRewardCreatures"),
    ]:
        source += definition(path, signature) + ";\n"
    source += "namespace HolidayEncounter {\n" + definition(
        "src/server/scripts/Custom/HolidayEncounterScaling.cpp", "uint16 LootMode(uint8 bracket)") + "\n}\n"
    source += STUBS + "struct AhuneInstance : InstanceScript {\nuint8 _ahuneBracket = 0;\n"
    for signature in ("void Load(char const* data)", "void WriteSaveDataMore", "void SetData(uint32 type",
                      "uint32 GetData(uint32 type)", "void OnGameObjectCreate"):
        source += definition(INSTANCE, signature).replace(" override", "") + "\n"
    source += "};\nstruct AhunePhases {\nCreature* me;\nAhuneInstance* instance;\nEventStub events;\n"
    source += "void DoCastSelf(uint32, bool = false) { }\n"
    source += definition(BOSS, "void Emerge()") + "\n" + definition(BOSS, "void Submerge()") + "\n};\n"
    source += "struct HolidayPetFixture {\n" + definition(PETS, "void OnInitStatsForLevel").replace(
        " override", "") + "\n};\n"
    source += TESTS
    (output / "ahune.cpp").write_text(source, encoding="utf-8", newline="\n")
    (output / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.25)\nproject(AhuneRegression LANGUAGES CXX)\n"
        "set(CMAKE_CXX_STANDARD 20)\nadd_executable(ahune-regression ahune.cpp)\n", encoding="utf-8")
    for command in [
        [args.cmake, "-S", str(output), "-B", str(output / "build"), "-G", "Visual Studio 18 2026"],
        [args.cmake, "--build", str(output / "build"), "--config", "Release", "--parallel", "2"],
        [str(output / "build/Release/ahune-regression.exe")],
    ]:
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
