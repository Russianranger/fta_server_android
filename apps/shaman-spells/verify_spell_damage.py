"""Build a small native fixture from production Elemental Blast and damage-engine code.

Only engine state/accessors are mocked. The range, Shamanism supplement, damage
callback, tooltip calculation, and SpellDamageBonusDone implementation are extracted
from current C++ sources. Reference Lava Burst and talent values come from Spell.dbc.
This verifies arithmetic and call paths; it does not replace an in-game damage test.
"""
from pathlib import Path
import argparse
import hashlib
import importlib
import json
import re
import subprocess
import sys


REPO = Path(__file__).resolve().parents[2]
SHAMAN_SOURCE = REPO / "src/server/scripts/Spells/spell_shaman.cpp"
UNIT_SOURCE = REPO / "src/server/game/Entities/Unit/Unit.cpp"
REFERENCE_IDS = (601326, 601327, 601328, 601329, 601330, 51505, 60043)


def definition(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth, end = 1, opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def cpp_float(value):
    text = format(value, ".17g")
    return text + ("f" if "." in text or "e" in text else ".0f")


SUPPORT = r'''
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>
using uint8 = std::uint8_t;
using uint32 = std::uint32_t;
using int32 = std::int32_t;
using SpellSchoolMask = uint32;
using SpellEffIndex = uint8;
constexpr uint8 EFFECT_0 = 0, EFFECT_1 = 1;
constexpr uint32 SPELL_AURA_ADD_FLAT_MODIFIER = 107;
constexpr uint32 SPELL_AURA_PERIODIC_DAMAGE = 3;
constexpr uint32 SPELL_ATTR3_IGNORE_CASTER_MODIFIERS = 1;
constexpr uint32 SPELL_ATTR6_IGNORE_CASTER_DAMAGE_MODIFIERS = 2;
constexpr uint32 SPELL_AURA_MOD_FLAT_SPELL_DAMAGE_VERSUS = 59;
constexpr uint32 SPELL_AURA_OVERRIDE_CLASS_SCRIPTS = 112;
constexpr uint32 SPELL_AURA_MELEE_ATTACK_POWER_ATTACKER_BONUS = 165;
constexpr uint32 SPELL_AURA_RANGED_ATTACK_POWER_ATTACKER_BONUS = 124;
constexpr uint32 SPELLFAMILY_DRUID = 7, SPELLFAMILY_SHAMAN = 11, SPELLFAMILY_DEATHKNIGHT = 15;
constexpr uint32 SPELL_DAMAGE_CLASS_NONE = 0, SPELL_DAMAGE_CLASS_MELEE = 2;
constexpr uint32 SPELLMOD_BONUS_MULTIPLIER = 24, SPELLMOD_DOT = 22, SPELLMOD_DAMAGE = 0;
enum WeaponAttackType { BASE_ATTACK, RANGED_ATTACK };
DAMAGE_EFFECT_ENUM
template<class T> void AddPct(T& value, int32 amount) { value += value * amount / 100; }
struct SpellEffectInfo
{
    int32 BasePoints = 0, DieSides = 1;
    float RealPointsPerLevel = 0, BonusMultiplier = 0;
};
struct SpellInfo
{
    uint32 Id = 0, SpellLevel = 1, BaseLevel = 1, MaxLevel = 0;
    uint32 SpellFamilyName = SPELLFAMILY_SHAMAN, DmgClass = 1, school = 28;
    std::array<uint32, 3> SpellFamilyFlags{};
    std::array<SpellEffectInfo, 3> Effects{};
    SpellInfo const* firstRank = nullptr;
    uint32 attributes = 0;
    uint32 GetSchoolMask() const { return school; }
    SpellInfo const* GetFirstRankSpell() const { return firstRank ? firstRank : this; }
    bool HasAttribute(uint32 value) const { return (attributes & value) != 0; }
    bool IsRangedWeaponSpell() const { return false; }
};
struct SpellBonusEntry { float direct_damage = 0, dot_damage = 0, ap_bonus = 0, ap_dot_bonus = 0; };
struct SpellManager
{
    std::map<uint32, SpellInfo> spells;
    std::map<uint32, SpellBonusEntry> bonuses;
    SpellInfo const* GetSpellInfo(uint32 id) const
    {
        auto found = spells.find(id);
        return found == spells.end() ? nullptr : &found->second;
    }
    SpellBonusEntry const* GetSpellBonusData(uint32 id) const
    {
        auto found = bonuses.find(id);
        return found == bonuses.end() ? nullptr : &found->second;
    }
} manager;
SpellManager const* sSpellMgr = &manager;
struct AuraEffect
{
    SpellInfo const* spell = nullptr;
    uint8 index = EFFECT_1;
    int32 amount = 0;
    bool affected = true;
    SpellInfo const* GetSpellInfo() const { return spell; }
    uint8 GetEffIndex() const { return index; }
    int32 GetAmount() const { return amount; }
    uint32 GetMiscValue() const { return 0; }
    bool IsAffectedOnSpell(SpellInfo const*) const { return affected; }
};
struct Player;
struct CreatureTemplate { uint32 rank = 0; };
struct Unit
{
    uint32 level = 80;
    bool player = true;
    int32 spellPower = 0;
    float penalty = 1, effectFactor = 1, damageFactor = 1;
    std::vector<AuraEffect const*> auras;
    uint32 checkedSchool = 0, modifierCalls = 0;
    DamageEffectType lastDamageType = NODAMAGE;
    uint32 GetLevel() const { return level; }
    bool IsPlayer() const { return player; }
    bool IsCreature() const { return !player; }
    bool IsNPCBotOrPet() const { return !player; }
    bool IsPet() const { return false; }
    bool IsGuardian() const { return false; }
    bool IsControlledByPlayer() const { return false; }
    bool IsTotem() const { return false; }
    Unit* ToCreature() { return this; }
    uint32 GetEntry() const { return 0; }
    Unit* GetOwner() const { return nullptr; }
    CreatureTemplate const* GetCreatureTemplate() const
    {
        static CreatureTemplate const value;
        return &value;
    }
    float GetSpellDamageMod(uint32) const { return 1; }
    uint32 GetCreatureTypeMask() const { return 1; }
    float GetTotalAttackPowerValue(WeaponAttackType) const { return 0; }
    int32 GetTotalAuraModifierByMiscMask(uint32, uint32) const { return 0; }
    int32 GetTotalAuraModifier(uint32) const { return 0; }
    template<class F> int32 GetTotalAuraModifier(uint32, F) const { return 0; }
    AuraEffect* GetAuraEffect(uint32, uint8) const { return nullptr; }
    AuraEffect* GetAuraEffect(uint32, uint32, uint32, uint32, uint32, uint32) const { return nullptr; }
    AuraEffect* GetDummyAuraEffect(uint32, uint32, uint8) const { return nullptr; }
    uint32 GetGUID() const { return 1; }
    std::vector<AuraEffect const*> const& GetAuraEffectsByType(uint32) const { return auras; }
    int32 SpellBaseDamageBonusDone(uint32 school)
    {
        checkedSchool = school;
        return spellPower;
    }
    float CalculateLevelPenalty(SpellInfo const*) const { return penalty; }
    float ApplyEffectModifiers(SpellInfo const*, uint8, float value)
    {
        ++modifierCalls;
        return value * effectFactor;
    }
    float SpellPctDamageModsDone(Unit*, SpellInfo const*, DamageEffectType type)
    {
        lastDamageType = type;
        return damageFactor;
    }
    Player* GetSpellModOwner();
    uint32 SpellDamageBonusDone(Unit* victim, SpellInfo const* spellProto, uint32 pdamage,
        DamageEffectType damagetype, uint8 effIndex, float TotalMod = 0, uint32 stack = 1);
};
struct Player : Unit
{
    float talentCoefficient = 0, damageSpellModFactor = 1;
    void ApplySpellMod(uint32, uint32 operation, float& value)
    {
        if (operation == SPELLMOD_BONUS_MULTIPLIER)
            value += talentCoefficient * 100.0f;
        else if (operation == SPELLMOD_DAMAGE)
            value *= damageSpellModFactor;
    }
};
Player* Unit::GetSpellModOwner() { return player ? static_cast<Player*>(this) : nullptr; }
bool chooseMaximum = false;
uint32 urand(uint32 minimum, uint32 maximum) { return chooseMaximum ? maximum : minimum; }
'''


TESTS = r'''
uint32 checks = 0;
void expect(bool value, std::string const& message)
{
    ++checks;
    if (!value)
        throw std::runtime_error(message);
}
void range(Player& caster, uint32 level, int32 minimum, int32 maximum)
{
    caster.level = level;
    auto actual = CalculateElementalBlastBaseDamageRange(&caster);
    expect(actual == std::array<int32, 2>{minimum, maximum},
        "level " + std::to_string(level) + " range: " + std::to_string(actual[0]) + "," +
        std::to_string(actual[1]) + " != " + std::to_string(minimum) + "," + std::to_string(maximum));
    auto previous = PriorTuning::CalculateElementalBlastBaseDamageRange(&caster);
    for (uint32 endpoint = 0; endpoint != 2; ++endpoint)
        expect(std::abs(float(actual[endpoint]) - float(previous[endpoint]) * 1.1f) <= 1.1f,
            "10% base tuning lost at level " + std::to_string(level));
}
int main() try
{
    loadReferenceRows();
    Player caster;
    // Fixed expected ranges from the actual custom reference ranks; intermediate integer
    // truncation and binary32 arithmetic are significant at levels 10, 25, 70 and 80.
    range(caster, 1, 21, 21);
    range(caster, 10, 61, 72);
    range(caster, 19, 179, 226);
    range(caster, 20, 198, 250);
    range(caster, 25, 209, 262);
    range(caster, 29, 217, 270);
    range(caster, 30, 363, 462);
    range(caster, 35, 379, 478);
    range(caster, 39, 392, 491);
    range(caster, 40, 594, 752);
    range(caster, 45, 615, 773);
    range(caster, 49, 633, 792);
    range(caster, 50, 891, 1128);
    range(caster, 55, 919, 1156);
    range(caster, 59, 940, 1178);
    range(caster, 60, 1254, 1584);
    range(caster, 65, 1287, 1617);
    range(caster, 69, 1313, 1643);
    range(caster, 70, 1669, 2128);
    range(caster, 75, 1709, 2168);
    range(caster, 79, 1740, 2199);
    range(caster, 80, 1966, 2504);
    range(caster, 84, 2009, 2547);
    range(caster, 85, 2009, 2547);
    range(caster, 90, 2009, 2547);

    SpellInfo const lastRank = manager.spells.at(SPELL_SHAMAN_LAVA_BURST_LEVEL_80);
    manager.spells.erase(lastRank.Id);
    range(caster, 80, 1740, 2199); // Missing top rank falls back and caps at level 79.
    manager.spells[lastRank.Id] = lastRank;
    auto savedSpells = manager.spells;
    for (uint32 spell : LavaBurstReferenceSpells)
        manager.spells.erase(spell);
    expect(CalculateElementalBlastBaseDamageRange(&caster) == std::array<int32, 2>{0, 0},
        "missing reference rank should give a safe zero range");
    manager.spells = savedSpells;
    for (uint32 rank = 62098; rank <= 62101; ++rank)
        manager.spells.at(rank).firstRank = &manager.spells.at(62097);
    manager.spells.at(lastRank.Id).MaxLevel = 0;
    range(caster, 90, 2074, 2611); // No max-level field permits native per-level scaling.
    manager.spells.at(lastRank.Id) = lastRank;

    caster.level = 80;
    caster.spellPower = 1000;
    expect(CalculateElementalBlastShamanismBonus(&caster) == 0, "untalented player received Shamanism");
    for (uint32 rank = 62097; rank <= 62101; ++rank)
    {
        SpellInfo const* talent = manager.GetSpellInfo(rank);
        AuraEffect aura{talent, EFFECT_1, talent->Effects[EFFECT_1].BasePoints + 1, true};
        caster.auras = {&aura};
        expect(CalculateElementalBlastShamanismBonus(&caster) == int32((rank - 62096) * 5),
            "Shamanism rank failed its 10% supplement");
        expect(caster.checkedSchool == 28, "Shamanism did not use EB's combined school mask");
    }
    AuraEffect aura{manager.GetSpellInfo(62101), EFFECT_1, 25, true};
    caster.auras = {&aura};
    caster.spellPower = 999;
    expect(CalculateElementalBlastShamanismBonus(&caster) == 24, "supplement rounded upward instead of truncating");
    caster.spellPower = 1000;
    caster.penalty = 0.5f;
    expect(CalculateElementalBlastShamanismBonus(&caster) == 12, "level penalty omitted or rounded incorrectly");
    caster.penalty = 1;
    aura.index = EFFECT_0;
    expect(CalculateElementalBlastShamanismBonus(&caster) == 0, "wrong Shamanism effect matched");
    aura.index = EFFECT_1;
    aura.affected = false;
    expect(CalculateElementalBlastShamanismBonus(&caster) == 0, "unaffected aura matched EB");
    aura.affected = true;
    aura.spell = manager.GetSpellInfo(SPELL_SHAMAN_LAVA_BURST_LEVEL_80);
    expect(CalculateElementalBlastShamanismBonus(&caster) == 0, "unrelated spell matched Shamanism");
    aura.spell = manager.GetSpellInfo(62101);
    caster.player = false;
    expect(CalculateElementalBlastShamanismBonus(&caster) == 0, "NPC talent supplement was double-counted");
    caster.player = true;
    SpellInfo blast = manager.spells.at(SPELL_SHAMAN_ELEMENTAL_BLAST);
    manager.spells.erase(blast.Id);
    expect(CalculateElementalBlastShamanismBonus(&caster) == 0, "missing EB entry was not safe");
    manager.spells[blast.Id] = blast;

    float currentCoefficient = manager.bonuses.at(blast.Id).direct_damage;
    expect(std::abs(currentCoefficient - 0.8565f * 1.1f) < 0.000001f,
        "deployed direct spell-power coefficient is not 10% above 0.8565");
    SpellInfo const* spellInfo = manager.GetSpellInfo(blast.Id);
    Unit victim;
    // The production Unit engine's normal spell route adds SP and applies caster modifiers.
    // The weapon DIRECT_DAMAGE route intentionally bypasses them; this catches the old tooltip bug.
    expect(caster.SpellDamageBonusDone(&victim, spellInfo, 100, DIRECT_DAMAGE, EFFECT_0) == 100,
        "DIRECT_DAMAGE early return changed");
    expect(caster.SpellDamageBonusDone(&victim, spellInfo, 100, SPELL_DIRECT_DAMAGE, EFFECT_0) == 1042,
        "normal spell route did not include deployed SP coefficient");

    DamageFixture cast{&caster, spellInfo};
    for (uint32 level : {1u, 10u, 20u, 30u, 60u, 70u, 80u})
        for (int32 power : {0, 999, 2500})
            for (float effectFactor : {1.0f, 1.2f})
                for (float casterFactor : {1.0f, 1.06f})
                    for (float talentCoefficient : {0.0f, 0.25f})
                    {
                        caster.level = level;
                        caster.spellPower = power;
                        caster.effectFactor = effectFactor;
                        caster.damageFactor = casterFactor;
                        caster.damageSpellModFactor = 1.05f;
                        caster.talentCoefficient = talentCoefficient;
                        caster.auras = talentCoefficient ? std::vector<AuraEffect const*>{&aura} :
                            std::vector<AuraEffect const*>{};
                        caster.lastDamageType = NODAMAGE;
                        auto tooltip = tooltipRange(&caster, spellInfo);
                        expect(caster.lastDamageType == SPELL_DIRECT_DAMAGE,
                            "tooltip used a weapon route and skipped caster bonuses");
                        for (uint32 endpoint = 0; endpoint != 2; ++endpoint)
                        {
                            chooseMaximum = endpoint != 0;
                            cast.HandleDamage(EFFECT_0);
                            auto actual = caster.SpellDamageBonusDone(&victim, spellInfo,
                                uint32(cast.effectValue), SPELL_DIRECT_DAMAGE, EFFECT_0);
                            uint32 priorDamage = actual;
                            cast.hitDamage = int32(actual);
                            cast.ScaleDamage();
                            actual = uint32(cast.hitDamage);
                            expect(actual == uint32(float(priorDamage) * 0.75f),
                                "Elemental Blast did not retain 75% of its previous damage");
                            expect(uint32(tooltip[endpoint]) == actual,
                                "tooltip diverged from actual damage callback / Unit bonus calculation");
                        }
                    }

    // Compare complete normal damage to prior tuning, with and without all ranks of
    // Shamanism. This checks both base and additive talent coefficients after rounding.
    caster.effectFactor = 1;
    caster.damageFactor = 1;
    caster.damageSpellModFactor = 1;
    caster.level = 80;
    for (int32 power : {0, 999, 2500, 5000})
        for (int32 amount : {0, 5, 10, 15, 20, 25})
        {
            caster.spellPower = power;
            caster.talentCoefficient = float(amount) / 100.0f;
            aura.amount = amount;
            caster.auras = amount ? std::vector<AuraEffect const*>{&aura} : std::vector<AuraEffect const*>{};
            auto previousBase = PriorTuning::CalculateElementalBlastBaseDamageRange(&caster);
            manager.bonuses[blast.Id].direct_damage = 0.8565f;
            std::array<uint32, 2> previous;
            for (uint32 endpoint = 0; endpoint != 2; ++endpoint)
                previous[endpoint] = caster.SpellDamageBonusDone(&victim, spellInfo,
                    uint32(previousBase[endpoint]), SPELL_DIRECT_DAMAGE, EFFECT_0);
            manager.bonuses[blast.Id].direct_damage = currentCoefficient;
            auto current = tooltipRange(&caster, spellInfo);
            for (uint32 endpoint = 0; endpoint != 2; ++endpoint)
                // Base, normal SP and the Shamanism supplement each truncate separately.
                expect(std::abs(float(current[endpoint]) - float(previous[endpoint]) * 0.825f) <= 3.1f,
                    "complete EB normal damage lost the 25% reduction after its earlier 10% increase: SP=" + std::to_string(power) +
                    " talent=" + std::to_string(amount) + " current=" + std::to_string(current[endpoint]) +
                    " previous=" + std::to_string(previous[endpoint]) +
                    " supplement=" + std::to_string(CalculateElementalBlastShamanismBonus(&caster)));
        }
    std::cout << "PASS: " << checks << " extracted EB / Unit damage checks\n";
}
catch (std::exception const& error)
{
    std::cerr << "FAIL after " << checks << " checks: " << error.what() << '\n';
    return 1;
}
'''


def make_fixture(table):
    source = SHAMAN_SOURCE.read_text(encoding="utf-8")
    unit_source = UNIT_SOURCE.read_text(encoding="utf-8")
    enum = definition(source, "enum ShamanSpells") + ";"
    damage_enum = definition((UNIT_SOURCE.with_name("Unit.h")).read_text(encoding="utf-8"),
                             "enum DamageEffectType : uint8") + ";"
    constants = "\n".join(re.findall(r"constexpr float ELEMENTAL_BLAST_[A-Z_]+ = [^;]+;", source))
    ranks = definition(source, "constexpr std::array<uint32, 7> LavaBurstReferenceSpells =") + ";"
    base = definition(source, "std::array<int32, 2> CalculateElementalBlastBaseDamageRange(")
    shamanism = definition(source, "int32 CalculateElementalBlastShamanismBonus(")
    bonus_engine = definition(unit_source, "uint32 Unit::SpellDamageBonusDone(")
    callback = definition(source, "void HandleDamage(SpellEffIndex effIndex)")
    tooltip_start = source.index("auto damage = CalculateElementalBlastBaseDamageRange(player);")
    tooltip_end = source.index("uint32 buffCount =", tooltip_start)
    tooltip = source[tooltip_start:tooltip_end].rstrip()
    fixture = SUPPORT.replace("DAMAGE_EFFECT_ENUM", damage_enum)
    fixture += "\n" + enum + "\n" + constants + "\n" + ranks + "\n" + shamanism + "\n" + base
    fixture += "\n" + definition(source, "int32 ScaleElementalBlastDamage(")
    fixture += "\nnamespace PriorTuning\n{\nconstexpr float ELEMENTAL_BLAST_BASE_DAMAGE_MULTIPLIER = 1.5f;\n"
    fixture += base + "\n}\n" + bonus_engine
    fixture += "\nstruct DamageFixture\n{\nUnit* caster; SpellInfo const* info; int32 effectValue = 0, hitDamage = 0;\n"
    fixture += "Unit* GetCaster() const { return caster; }\n"
    fixture += "SpellInfo const* GetSpellInfo() const { return info; }\n"
    fixture += "void SetEffectValue(int32 value) { effectValue = value; }\n" + callback + "\n"
    fixture += "int32 GetHitDamage() { return hitDamage; } void SetHitDamage(int32 value) { hitDamage = value; }\n"
    fixture += definition(source, "void ScaleDamage()") + "\n};\n"
    fixture += "std::array<int32, 2> tooltipRange(Player* player, SpellInfo const* spellInfo)\n{\n"
    fixture += tooltip + "\nreturn damage;\n}\n"
    fixture += "void loadReferenceRows()\n{\n"
    snapshot = {}
    for spell in (*REFERENCE_IDS, 89088, *range(62097, 62102)):
        row = table.rows[spell]
        values = {key: row[key] for key in ("ID", "SpellLevel", "BaseLevel", "MaxLevel", "SchoolMask", "Field227")}
        for effect in range(3):
            values.update({f"{key}[{effect}]": row[f"{key}[{effect}]"] for key in
                           ("EffectBasePoints", "EffectDieSides", "EffectRealPointsPerLevel")})
        snapshot[spell] = values
        fixture += "{ SpellInfo spell;\n"
        for key in ("SpellLevel", "BaseLevel", "MaxLevel"):
            fixture += f"spell.{key} = {row[key]};\n"
        fixture += f"spell.Id = {spell};\n"
        fixture += f"spell.school = {row['SchoolMask']};\n"
        for effect in range(3):
            fixture += f"spell.Effects[{effect}].BasePoints = {row[f'EffectBasePoints[{effect}]']};\n"
            fixture += f"spell.Effects[{effect}].DieSides = {row[f'EffectDieSides[{effect}]']};\n"
            real = cpp_float(row[f"EffectRealPointsPerLevel[{effect}]"])
            fixture += f"spell.Effects[{effect}].RealPointsPerLevel = {real};\n"
        if spell == 89088:
            coeff = cpp_float(row["Field227"])
            fixture += f"spell.Effects[0].BonusMultiplier = {coeff};\n"
            fixture += f"manager.bonuses[{spell}].direct_damage = {coeff};\n"
        fixture += f"manager.spells[{spell}] = spell; }}\n"
    for rank in range(62098, 62102):
        fixture += f"manager.spells[{rank}].firstRank = &manager.spells[62097];\n"
    fixture += "}\n" + TESTS
    extracts = {"range": base, "shamanism": shamanism, "callback": callback,
                "tooltip": tooltip, "bonus_engine": bonus_engine}
    return fixture, snapshot, {name: hashlib.sha256(code.encode()).hexdigest() for name, code in extracts.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spell-dbc", type=Path, required=True)
    parser.add_argument("--portlib", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cmake", default="cmake")
    args = parser.parse_args()
    sys.path.insert(0, str(args.portlib))
    portlib = importlib.import_module("portlib")
    data = args.spell_dbc.read_bytes()
    table = portlib.DBC("Spell", data)
    fixture, snapshot, hashes = make_fixture(table)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output / "fixture.cpp").write_text(fixture, encoding="utf-8", newline="\n")
    (output / "reference-dbc.json").write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    receipt = {"spell_dbc": str(args.spell_dbc.resolve()), "spell_dbc_sha256": hashlib.sha256(data).hexdigest(),
               "source_sha256": {str(path.relative_to(REPO)): hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in (SHAMAN_SOURCE, UNIT_SOURCE)}, "extract_sha256": hashes}
    (output / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.25)\nproject(ShamanDamageFixtures LANGUAGES CXX)\n"
        "set(CMAKE_CXX_STANDARD 20)\nadd_executable(shaman-damage fixture.cpp)\n"
        "enable_testing()\nadd_test(NAME shaman-damage COMMAND shaman-damage)\n", encoding="utf-8")
    commands = (
        [args.cmake, "-S", str(output), "-B", str(output / "build"), "-G", "Visual Studio 18 2026"],
        [args.cmake, "--build", str(output / "build"), "--config", "Release", "--parallel", "2"],
        [str(output / "build/Release/shaman-damage.exe")],
    )
    log = []
    try:
        for command in commands:
            result = subprocess.run(command, text=True, encoding="utf-8", errors="replace", capture_output=True)
            log.append(result.stdout + result.stderr)
            print(log[-1], end="")
            result.check_returncode()
        receipt["passed"] = True
        receipt["checks"] = int(re.search(r"PASS: (\d+) extracted EB", log[-1])[1])
    except Exception:
        receipt["passed"] = False
        raise
    finally:
        (output / "test.log").write_text("\n".join(log), encoding="utf-8")
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
