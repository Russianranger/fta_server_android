"""Compile focused production-code fixtures without starting a server or writing to its databases."""
from pathlib import Path
import argparse
import json
import subprocess

REPO = Path(__file__).resolve().parents[2]


def definition(path, signature):
    text = (REPO / path).read_text(encoding="utf-8")
    start = text.index(signature)
    opening = text.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


SUPPORT = r'''
#include <algorithm>
#include <chrono>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include "botitemuse.h"
constexpr uint8 MAX_SPELL_EFFECTS = 3;
constexpr uint8 EFFECT_0 = 0;
constexpr uint8 MAX_ITEM_PROTO_SPELLS = 5;
constexpr uint8 MAX_ENCHANTMENT_SLOT = 2;
using EnchantmentSlot = uint8;
enum AuraTypes
{
    SPELL_AURA_MOD_CHARM = 6, SPELL_AURA_MOD_CONFUSE = 5, SPELL_AURA_MOD_FEAR = 7,
    SPELL_AURA_MOD_POSSESS = 2, SPELL_AURA_MOD_STUN = 12, SPELL_AURA_MOD_ROOT = 26,
    SPELL_AURA_MOD_SILENCE = 27, SPELL_AURA_MOD_PACIFY_SILENCE = 60
};
struct Effect
{
    uint32 ApplyAuraName = 0;
    bool IsAura() const { return ApplyAuraName != 0; }
};
struct SpellInfo
{
    std::array<Effect, 3> Effects{};
    bool damaging = false;
    uint32 Id = 0, category = 0, recovery = 0, CategoryRecoveryTime = 0;
    bool eventCooldown = false, passive = false;
    uint32 GetCategory() const { return category; }
    uint32 GetRecoveryTime() const { return recovery; }
    bool IsCooldownStartedOnEvent() const { return eventCooldown; }
    bool IsPassive() const { return passive; }
    bool HasAttribute(uint32) const { return false; }
    SpellInfo const* GetFirstRankSpell() const { return this; }
    SpellInfo const* TryGetSpellInfoOverride(void const*) const { return this; }
};
constexpr uint32 SPELL_ATTR6_NO_CATEGORY_COOLDOWN_MODS = 1;
constexpr uint32 BOT_SPELL_DEEP_FREEZE = 44572;
constexpr uint32 BOT_SPELL_DEEP_FREEZE_IMMUNITY_STATE = 71761;
constexpr uint32 BOT_SPELL_DEEP_FREEZE_DAMAGE = 71757;
constexpr uint32 MECHANIC_STUN = 12;
using TimePoint = std::chrono::steady_clock::time_point;
using Milliseconds = std::chrono::milliseconds;
namespace GameTime { TimePoint Now() { return TimePoint{Milliseconds{1000}}; } }
struct SpellManager
{
    std::map<uint32, SpellInfo> spells;
    SpellInfo const* GetSpellInfo(uint32 id) const
    {
        auto found = spells.find(id);
        return found == spells.end() ? nullptr : &found->second;
    }
} spellManager;
SpellManager const* sSpellMgr = &spellManager;
struct Unit
{
    bool wholeImmune = false;
    bool creature = false, permanentStunImmune = false, deepFreezePassive = false;
    uint32 immuneEffects = 0;
    mutable Unit const* checkedCaster = nullptr;
    bool IsImmunedToSpell(SpellInfo const*) const { return wholeImmune; }
    bool IsImmunedToSpell(SpellInfo const*, Unit const*) const { return wholeImmune; }
    bool IsCreature() const { return creature; }
    Unit const* ToCreature() const { return this; }
    bool HasMechanicTemplateImmunity(uint64) const { return permanentStunImmune; }
    bool HasAura(uint32 id) const { return id == BOT_SPELL_DEEP_FREEZE_IMMUNITY_STATE && deepFreezePassive; }
    bool IsImmunedToSpell(SpellInfo const*, uint32 mask, Unit const* caster) const
    {
        checkedCaster = caster;
        return (immuneEffects & mask) == mask;
    }
    bool HasReactive(int) const { return false; }
    std::vector<int> getAttackers() const { return {}; }
};
enum StatementIds { CHAR_REP_ITEM_INSTANCE, CHAR_UPD_ITEM_INSTANCE };
constexpr uint8 ITEM_NEW = 0;
constexpr uint8 ITEM_UNCHANGED = 1;
constexpr uint32 ITEM_FIELD_CREATOR = 1, ITEM_FIELD_GIFTCREATOR = 2, ITEM_FIELD_DURATION = 3;
constexpr uint32 ITEM_FIELD_FLAGS = 4, ITEM_FIELD_DURABILITY = 5, ITEM_FIELD_CREATE_PLAYED_TIME = 6;
struct Statement
{
    int id = -1;
    std::array<std::string, 14> fields{};
    template<class T> void SetData(uint8 index, T const& value)
    {
        std::ostringstream out;
        out << value;
        fields.at(index) = out.str();
    }
};
struct Database
{
    Statement statement;
    Statement* GetPreparedStatement(int id)
    {
        statement = {};
        statement.id = id;
        return &statement;
    }
} CharacterDatabase;
struct Transaction
{
    Statement saved;
    void Append(Statement const* value) { saved = *value; }
};
using CharacterDatabaseTransaction = std::shared_ptr<Transaction>;
struct Item
{
    uint8 uState = ITEM_UNCHANGED;
    uint32 guid = 101;
    uint32 owner = 77;
    std::array<int32, 5> charges{3, 0, 0, 0, 0};
    std::string m_text = "retained text";
    uint32 GetEntry() const { return 9449; }
    ObjectGuid GetOwnerGUID() const { return {owner}; }
    ObjectGuid GetGUID() const { return {guid}; }
    ObjectGuid GetGuidValue(uint32 field) const { return {field + 200}; }
    uint32 GetUInt32Value(uint32 field) const { return field + 300; }
    int32 GetSpellCharges(uint8 index) const { return charges[index]; }
    uint32 GetEnchantmentId(uint8 index) const { return 400 + index; }
    uint32 GetEnchantmentDuration(uint8 index) const { return 500 + index; }
    uint32 GetEnchantmentCharges(uint8 index) const { return 600 + index; }
    int32 GetItemRandomPropertyId() const { return -123; }
    void SaveToDBSnapshot(CharacterDatabaseTransaction trans, uint32 count,
        std::array<int32, MAX_ITEM_PROTO_SPELLS> const* changed = nullptr, bool forceInsert = false) const;
};
struct bot_ai
{
    Unit* me = nullptr;
    std::map<uint32, uint32> spellCooldowns;
    std::map<uint32, TimePoint> _itemUseCategoryCooldowns;
    uint32 categoryBroadcasts = 0;
    static bool IsDamagingSpell(SpellInfo const* spell) { return spell->damaging; }
    bool CanApplyControlSpell(Unit const* target, SpellInfo const* spell, bool requireControl = false) const;
    uint32 GetSpellCooldown(uint32 id) const
    {
        auto found = spellCooldowns.find(id);
        return found == spellCooldowns.end() ? 0 : found->second;
    }
    void SetSpellCooldown(uint32 id, uint32 value) { spellCooldowns[id] = value; }
    void SetSpellCategoryCooldown(SpellInfo const*, uint32) { ++categoryBroadcasts; }
    void ApplyBotSpellCooldownMods(SpellInfo const*, uint32&) const {}
    void ApplyBotSpellCategoryCooldownMods(SpellInfo const*, uint32&) const {}
    void _startBotItemUseCooldowns(NPCBots::ItemUseContext const& context);
};
enum RogueFixtureSpells
{
    RIPOSTE_1 = 14251, GHOSTLY_STRIKE_1 = 14278, MUTILATE_1 = 1329, HEMORRHAGE_1 = 16511,
    BACKSTAB_1 = 53, SINISTER_STRIKE_1 = 1752, EVISCERATE_1 = 2098,
    BOT_SPEC_ROGUE_SUBTLETY = 12, BOT_ROLE_DPS = 1, REACTIVE_DEFENSE = 1
};
using DiminishingLevels = uint32;
struct RogueFixture
{
    Unit* me;
    int32 energy = 100;
    uint8 comboPoints = 0;
    bool isdaggerMH = false, isdaggerOH = false, behind = false;
    uint32 selected = 0, finishers = 0, openers = 0;
    bool openerAvailable = true, fellThroughDance = false;
    std::vector<uint32> enabled{SINISTER_STRIKE_1, EVISCERATE_1};
    uint32 GetSpell(uint32 id) const
    {
        return std::find(enabled.begin(), enabled.end(), id) != enabled.end() ? id : 0;
    }
    bool IsSpellReady(uint32 id, uint32) const { return GetSpell(id) != 0; }
    bool IsTank() const { return false; }
    bool HasRole(uint32) const { return true; }
    uint32 GetSpec() const { return BOT_SPEC_ROGUE_SUBTLETY; }
    bool IsBehindTarget(Unit const*) const { return behind; }
    int32 ecost(uint32 id) const { return id == EVISCERATE_1 ? 35 : 40; }
    bool doCast(Unit*, uint32 id) { selected = id; return true; }
    bool TrySliceAndDice(Unit*, uint32, uint8) { return false; }
    bool TryRupture(Unit*, uint32, uint8) { return false; }
    bool TryDamagingFinisher(Unit*, uint32, bool)
    {
        if (!GetSpell(EVISCERATE_1) || energy < 35)
            return false;
        ++finishers;
        return true;
    }
    bool TryRogueOpener(Unit*, uint32, bool, bool, uint32)
    {
        if (!openerAvailable)
            return false;
        ++openers;
        return true;
    }
    bool TryComboBuilder(Unit* mytar, uint32 diff, bool preferMutilate, bool preferHemo);
    void CheckDance(Unit* mytar, bool stealthed, bool shadowdance)
    {
        uint32 diff = 1, stunDivider = 0;
        DANCE_SEGMENT
        fellThroughDance = true;
    }
};
int checks = 0;
void expect(bool value, char const* message)
{
    ++checks;
    if (!value)
        throw std::runtime_error(message);
}
void checkTemplate(std::array<int32, 5> configured)
{
    auto current = configured;
    uint32 uses = 0;
    uint32 limit = 0;
    bool consumed = false;
    for (int32 charge : configured)
    {
        if (charge)
            limit = std::max(limit, uint32(charge < 0 ? -charge : charge));
        consumed = consumed || charge < 0;
    }
    while (auto plan = NPCBots::PlanItemUseCharges(configured, current, 1))
    {
        ++uses;
        current = plan->charges;
        if (!plan->count)
            break;
        expect(uses <= limit, "finite template unexpectedly remained reusable");
    }
    expect(uses == limit, "template did not allow its configured charge count");
    if (consumed)
        expect(NPCBots::PlanItemUseCharges(configured, configured, 1)->count <= 1, "bad count");
    expect(!NPCBots::PlanItemUseCharges(configured, current, 1), "spent charges were reusable");
}
'''

TESTS = r'''
int main()
{
    using NPCBots::PlanItemUseCharges;
    std::array<int32, 5> positive{3, 0, 0, 0, 0};
    std::array<int32, 5> zero{};
    auto current = positive;
    for (int32 remaining : {2, 1, 0})
    {
        auto plan = PlanItemUseCharges(positive, current, 1);
        expect(plan && plan->charges[0] == remaining && plan->count == 1, "pummeler charge accounting");
        current = plan->charges;
    }
    expect(!PlanItemUseCharges(positive, current, 1), "pummeler fourth use");
    expect(!PlanItemUseCharges(positive, positive, 0), "empty item used");
    expect(!PlanItemUseCharges(positive, {-1, 0, 0, 0, 0}, 1), "invalid sign used");
    auto unlimited = PlanItemUseCharges(zero, zero, 2);
    expect(unlimited && !unlimited->changed && unlimited->count == 2, "unlimited item regression");
    auto stacked = PlanItemUseCharges({-1, 0, 0, 0, 0}, {-1, 0, 0, 0, 0}, 2);
    expect(stacked && stacked->count == 1 && stacked->charges[0] == -1, "stacked consumable reset");
    auto final = PlanItemUseCharges({-1, 0, 0, 0, 0}, {-1, 0, 0, 0, 0}, 1);
    expect(final && final->count == 0 && final->charges[0] == 0, "last consumable retained");
    auto multi = PlanItemUseCharges({-2, -2, 0, 0, 0}, {-2, -2, 0, 0, 0}, 2);
    expect(multi && multi->count == 2 && multi->charges[0] == -1 && multi->charges[1] == -1,
        "multiple effects spent more than one use");
    auto multiFinal = PlanItemUseCharges({-2, -2, 0, 0, 0}, multi->charges, multi->count);
    expect(multiFinal && multiFinal->count == 1 && multiFinal->charges[0] == -2 && multiFinal->charges[1] == -2,
        "multiple effects did not consume/reset one stacked item");

    Unit caster, target;
    bot_ai ai{&caster};
    SpellInfo fear;
    fear.Effects[0].ApplyAuraName = SPELL_AURA_MOD_FEAR;
    fear.Effects[1].ApplyAuraName = 31; // Actual custom Fear includes an incidental speed aura.
    expect(ai.CanApplyControlSpell(&target, &fear), "fear denied on valid target");
    target.immuneEffects = 1;
    expect(!ai.CanApplyControlSpell(&target, &fear), "immune fear admitted because speed can land");
    expect(target.checkedCaster == &caster, "caster-aware immunity was lost");
    target.immuneEffects = 2;
    expect(ai.CanApplyControlSpell(&target, &fear), "incidental speed immunity denied fear");
    target.wholeImmune = true;
    expect(!ai.CanApplyControlSpell(&target, &fear), "whole-spell immunity ignored");
    target.wholeImmune = false;
    fear.damaging = true;
    target.immuneEffects = 1;
    expect(ai.CanApplyControlSpell(&target, &fear), "useful damage denied with immune secondary control");
    expect(!ai.CanApplyControlSpell(&target, &fear, true), "immune control accepted as a queued counter");
    fear.damaging = false;
    for (uint32 control : {SPELL_AURA_MOD_STUN, SPELL_AURA_MOD_ROOT, SPELL_AURA_MOD_CONFUSE,
        SPELL_AURA_MOD_CHARM, SPELL_AURA_MOD_SILENCE, SPELL_AURA_MOD_PACIFY_SILENCE})
    {
        fear.Effects[0].ApplyAuraName = control;
        expect(!ai.CanApplyControlSpell(&target, &fear), "immune pure control admitted");
    }
    fear.Effects[0].ApplyAuraName = 39; // Banish's immunity aura is a valid toggle, not this check's scope.
    expect(ai.CanApplyControlSpell(&target, &fear), "banish toggle regression");

    SpellInfo freeze;
    freeze.Id = BOT_SPELL_DEEP_FREEZE;
    freeze.Effects[0].ApplyAuraName = SPELL_AURA_MOD_STUN;
    spellManager.spells[BOT_SPELL_DEEP_FREEZE_DAMAGE].Id = BOT_SPELL_DEEP_FREEZE_DAMAGE;
    target.immuneEffects = 1;
    target.creature = true;
    target.permanentStunImmune = true;
    expect(!ai.CanApplyControlSpell(&target, &freeze), "Deep Freeze exception requires the damage passive");
    caster.deepFreezePassive = true;
    expect(ai.CanApplyControlSpell(&target, &freeze), "Deep Freeze boss damage was blocked");
    expect(!ai.CanApplyControlSpell(&target, &freeze, true), "Deep Freeze damage substituted for a usable stun");
    target.permanentStunImmune = false;
    expect(!ai.CanApplyControlSpell(&target, &freeze), "temporary stun immunity received the boss exception");
    target.permanentStunImmune = true;
    target.wholeImmune = true;
    expect(!ai.CanApplyControlSpell(&target, &freeze), "Deep Freeze ignored damage immunity");
    target.wholeImmune = false;
    target.creature = false;
    expect(!ai.CanApplyControlSpell(&target, &freeze), "player received the creature damage exception");
    target.immuneEffects = 0;

    SpellInfo itemSpell;
    itemSpell.Id = 200;
    itemSpell.recovery = 5000;
    itemSpell.CategoryRecoveryTime = 6000;
    spellManager.spells[itemSpell.Id] = itemSpell;
    NPCBots::ItemUseContext use;
    use.spells.push_back({itemSpell.Id, 120000, 350, 30000});
    ai._startBotItemUseCooldowns(use);
    expect(ai.GetSpellCooldown(itemSpell.Id) == 120000, "item recovery cooldown lost");
    expect(ai.categoryBroadcasts == 0, "item-only category leaked into global ability cooldowns");
    expect(ai._itemUseCategoryCooldowns.at(350) == GameTime::Now() + Milliseconds(30000),
        "shared item category cooldown lost");
    use.spells.front().recoveryTime = 1000;
    ai._startBotItemUseCooldowns(use);
    expect(ai.GetSpellCooldown(itemSpell.Id) == 120000, "existing longer cooldown was shortened");
    bot_ai fallback{&caster};
    use.spells.front() = {itemSpell.Id};
    fallback._startBotItemUseCooldowns(use);
    expect(fallback.GetSpellCooldown(itemSpell.Id) == 6000, "negative item defaults did not use DBC cooldowns");
    spellManager.spells[itemSpell.Id].category = 350;
    use.spells.front().category = 350;
    fallback._startBotItemUseCooldowns(use);
    expect(fallback.categoryBroadcasts == 1, "real shared spell category was ignored");
    spellManager.spells[itemSpell.Id].eventCooldown = true;
    fallback._startBotItemUseCooldowns(use);
    expect(fallback.categoryBroadcasts == 1, "event cooldown was incorrectly started during use");

    RogueFixture rogue{&caster};
    expect(rogue.TryComboBuilder(&target, 1, false, false) && rogue.selected == SINISTER_STRIKE_1,
        "non-dagger rogue lost Sinister Strike fallback");
    rogue.enabled.push_back(BACKSTAB_1);
    rogue.behind = true;
    rogue.selected = 0;
    expect(rogue.TryComboBuilder(&target, 1, false, false) && rogue.selected == SINISTER_STRIKE_1,
        "sword rogue tried dagger-only builder");
    rogue.isdaggerMH = true;
    rogue.selected = 0;
    expect(rogue.TryComboBuilder(&target, 1, false, false) && rogue.selected == BACKSTAB_1,
        "dagger positional builder regressed");
    rogue.enabled.erase(std::find(rogue.enabled.begin(), rogue.enabled.end(), BACKSTAB_1));
    expect(rogue.TryComboBuilder(&target, 1, false, false) && rogue.selected == SINISTER_STRIKE_1,
        "disabled Backstab blocked fallback");
    rogue.comboPoints = 5;
    rogue.CheckDance(&target, false, true);
    expect(rogue.finishers == 1 && rogue.openers == 0, "Dance wasted capped combo points on opener");
    rogue.energy = 10;
    rogue.finishers = 0;
    rogue.CheckDance(&target, false, true);
    expect(rogue.finishers == 0 && rogue.openers == 0, "Dance spent finisher energy on opener");
    rogue.comboPoints = 1;
    rogue.openerAvailable = false;
    rogue.CheckDance(&target, false, true);
    expect(rogue.fellThroughDance, "unavailable Dance opener blocked ordinary rotation");
    rogue.fellThroughDance = false;
    rogue.CheckDance(&target, true, false);
    expect(!rogue.fellThroughDance, "true stealth opened with ordinary combat rotation");

    Item realAlt;
    auto transaction = std::make_shared<Transaction>();
    std::array<int32, 5> changed{2, 0, 0, 0, 0};
    realAlt.SaveToDBSnapshot(transaction, 1, &changed, false);
    expect(transaction->saved.id == CHAR_UPD_ITEM_INSTANCE, "offline alt identity replaced");
    expect(transaction->saved.fields[13] == "101" && transaction->saved.fields[1] == "77", "original identity lost");
    expect(transaction->saved.fields[6] == "2 0 0 0 0 ", "spent charges not serialized");
    expect(transaction->saved.fields[8] == "400 500 600 401 501 601 ", "enchant state lost");
    expect(transaction->saved.fields[9] == "-123" && transaction->saved.fields[12] == realAlt.m_text,
        "unrelated item fields lost");
    expect(realAlt.charges[0] == 3, "planning mutated item before database commit");
    changed[0] = 0;
    realAlt.SaveToDBSnapshot(transaction, 1, &changed);
    expect(transaction->saved.fields[6] == "0 0 0 0 0 " && !PlanItemUseCharges(positive, changed, 1),
        "depleted positive-charge item was refilled while storing it");
    realAlt.SaveToDBSnapshot(transaction, 1, &changed, true);
    expect(transaction->saved.id == CHAR_REP_ITEM_INSTANCE, "synthetic gear was not durably inserted");
    realAlt.SaveToDBSnapshot(transaction, 7);
    expect(transaction->saved.fields[4] == "7" && transaction->saved.fields[6] == "3 0 0 0 0 ",
        "ordinary snapshot callers regressed");
    realAlt.uState = ITEM_NEW;
    realAlt.SaveToDBSnapshot(transaction, 1);
    expect(transaction->saved.id == CHAR_REP_ITEM_INSTANCE, "ordinary new item storage regressed");
    TEMPLATE_CASES
    std::cout << "PASS: " << checks << " production-code fixture checks\n";
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--templates", type=Path)
    parser.add_argument("--cmake", default="cmake")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    stubs = output / "stubs"
    stubs.mkdir(exist_ok=True)
    (stubs / "Define.h").write_text(
        "#pragma once\n#include <cstdint>\nusing uint8=std::uint8_t; using uint32=std::uint32_t; "
        "using int32=std::int32_t; using uint64=std::uint64_t;\n", encoding="utf-8")
    (stubs / "ObjectGuid.h").write_text(
        "#pragma once\n#include <cstdint>\nstruct ObjectGuid { std::uint64_t value=0; "
        "auto GetRawValue() const { return value; } auto GetCounter() const { return value; } };\n",
        encoding="utf-8")
    bodies = definition("src/server/game/AI/NpcBots/bot_ai.cpp", "bool bot_ai::CanApplyControlSpell(")
    bodies += "\n" + definition("src/server/game/AI/NpcBots/bot_ai.cpp", "void bot_ai::_startBotItemUseCooldowns(")
    bodies += "\n" + definition("src/server/game/Entities/Item/Item.cpp", "void Item::SaveToDBSnapshot(")
    rogue_body = definition("src/server/game/AI/NpcBots/bot_rogue_ai.cpp", "bool TryComboBuilder(")
    bodies += "\n" + rogue_body.replace("bool TryComboBuilder(", "bool RogueFixture::TryComboBuilder(", 1)
    dance = definition("src/server/game/AI/NpcBots/bot_rogue_ai.cpp", "if (stealthed || shadowdance)")
    template_cases = ""
    if args.templates:
        rows = json.loads(args.templates.read_text(encoding="utf-8"))
        for row in rows:
            charges = [row[f"spellcharges_{i}"] for i in range(1, 6)]
            assert sum(bool(charge) for charge in charges) == 1, "Add independent multi-effect fixtures first"
            template_cases += "checkTemplate({" + ",".join(map(str, charges)) + "});\n"
    (output / "fixture.cpp").write_text(SUPPORT.replace("DANCE_SEGMENT", dance) + bodies +
                                        TESTS.replace("TEMPLATE_CASES", template_cases),
                                        encoding="utf-8", newline="\n")
    includes = (REPO / "src/server/game/AI/NpcBots").as_posix()
    (output / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.25)\nproject(NpcBotRegressionFixtures LANGUAGES CXX)\n"
        "set(CMAKE_CXX_STANDARD 20)\nadd_executable(npcbot-fixtures fixture.cpp)\n"
        f'target_include_directories(npcbot-fixtures PRIVATE stubs "{includes}")\n'
        "enable_testing()\nadd_test(NAME npcbot-fixtures COMMAND npcbot-fixtures)\n", encoding="utf-8")
    for command in [
        [args.cmake, "-S", str(output), "-B", str(output / "build"), "-G", "Visual Studio 18 2026"],
        [args.cmake, "--build", str(output / "build"), "--config", "Release", "--parallel", "2"],
        [str(output / "build/Release/npcbot-fixtures.exe")],
    ]:
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
