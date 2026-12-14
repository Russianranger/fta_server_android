"""Emit a C++20 fixture from production glider presentation, location and crafting callbacks."""

import argparse
from pathlib import Path


PREAMBLE = r'''
#include "GliderVariants.h"
#include <algorithm>
#include <cstdint>
#include <deque>
#include <iostream>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <unordered_set>
#include <vector>
using namespace GoblinGlider;
using uint32 = std::uint32_t;
using uint8 = std::uint8_t;
using int32 = std::int32_t;
enum SpellCastResult { SPELL_CAST_OK, SPELL_FAILED_LOW_CASTLEVEL, SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW };
constexpr uint32 SPELL_GOBLIN_GLIDER = 126389, SKILL_ENGINEERING = 202;
constexpr uint32 ITEM_GOBLIN_GLIDER = 109076, SMSG_SPELL_COOLDOWN = 1;
constexpr unsigned RetiredCounterLimit = 32;
struct Position { float GetPositionX() const { return 0; } float GetPositionY() const { return 0; }
    float GetPositionZ() const { return 0; } };
struct PositionFullTerrainStatus { uint32 areaId = 1; bool outdoors = true; };
struct Map
{
    bool dungeon = false, battleground = false, arena = false, outdoors = true;
    uint32 id = 0, area = 1;
    bool IsBattleArena() const { return arena; }
    bool IsBattleground() const { return battleground; }
    bool IsDungeon() const { return dungeon; }
    uint32 GetId() const { return id; }
    void GetFullTerrainStatusForPosition(uint32, float, float, float, float, PositionFullTerrainStatus& result)
    { result.areaId = area; result.outdoors = outdoors; }
};
struct Settings
{
    bool RequireOutdoors = false, AllowDungeons = true, AllowBattlegrounds = true, Debug = false;
    std::unordered_set<uint32> AllowedMaps = {0,1,530,571}, DeniedAreas;
};
struct Aura { int32 duration = 180000, maxDuration = 180000;
    void SetDuration(int32 value) { duration = value; } void SetMaxDuration(int32 value) { maxDuration = value; } };
struct State { bool Active = true, ImpulseSent = true, NativeAckSeen = false, ClientAckSeen = false;
    uint32 Counter = 3, Token = 7, GliderItem = ITEM_GOBLIN_GLIDER;
    std::deque<uint32> RetiredCounters; std::shared_ptr<Settings> Config = std::make_shared<Settings>(); };
struct Player;
struct WorldPacket
{
    std::vector<uint32> words;
    WorldPacket(uint32 opcode, unsigned size)
    { if (opcode != SMSG_SPELL_COOLDOWN || size != 17) throw std::runtime_error("wrong cooldown packet"); }
    WorldPacket& operator<<(uint32 value) { words.push_back(value); return *this; }
    template<class T> WorldPacket& operator<<(T const&) { return *this; }
};
struct Unit { Player* player = nullptr; Player* ToPlayer() { return player; } };
struct Player : Unit
{
    Map map; State state; uint32 engineering = 0; bool failVisual = false;
    std::unordered_set<uint32> inventory; std::map<uint32,Aura> auras;
    std::vector<uint32> removals; unsigned starts = 0, stops = 0;
    uint32 cooldownSpell = 0, cooldownItem = 0, cooldownMs = 0;
    struct Cooldown { uint32 itemid; };
    std::map<uint32, Cooldown> cooldowns;
    bool cooldownRemoved = false;
    std::vector<uint32> cooldownPacket;
    Player() { player = this; }
    bool HasItemCount(uint32 id, uint32 count) const { return count == 1 && inventory.count(id); }
    Map* FindMap() { return &map; }
    uint32 GetPhaseMask() const { return 1; }
    float GetCollisionHeight() const { return 2; }
    uint32 GetSkillValue(uint32 skill) const { return skill == SKILL_ENGINEERING ? engineering : 0; }
    void RemoveAurasDueToSpell(uint32 id) { auras.erase(id); removals.push_back(id); }
    void CastSpell(Player* target, uint32 id, bool triggered)
    {
        if (target != this || !triggered) throw std::runtime_error("wrong visual target");
        if (!failVisual) auras[id] = {};
    }
    Aura* GetAura(uint32 id) { auto i = auras.find(id); return i == auras.end() ? nullptr : &i->second; }
    bool HasAura(uint32 id) const { return auras.count(id); }
    void RemoveSpellCooldown(uint32 id, bool update)
    { if (id != SPELL_GOBLIN_GLIDER || !update) throw std::runtime_error("wrong removed CD");
      cooldownRemoved = true; cooldowns.erase(id); }
    auto const& GetSpellCooldownMap() const { return cooldowns; }
    void AddSpellCooldown(uint32 spell, uint32 item, uint32 duration, bool update)
    { if (!update) throw std::runtime_error("unpersisted CD"); cooldownSpell = spell; cooldownItem = item;
      cooldownMs = duration; cooldowns[spell] = {item}; }
    void SendDirectMessage(WorldPacket* packet) { cooldownPacket = packet->words; }
    struct Guid { std::string ToString() const { return "fixture"; } };
    Guid GetGUID() const { return {}; }
};
State* FindState(Player* player) { return player ? &player->state : nullptr; }
void SendClient(Player* player, std::string const&) { ++player->stops; }
template<class... Args> void IgnoreLog(Args const&...) { }
#define LOG_INFO(...) IgnoreLog(__VA_ARGS__)
struct SpellInfo { uint32 Id = 0; };
struct CraftCheck
{
    Unit* caster = nullptr; SpellInfo spell;
    Unit* GetCaster() { return caster; }
    SpellInfo const* GetSpellInfo() const { return &spell; }
    /* ACTUAL_CRAFT_CHECK */
};
'''

TESTS = r'''
unsigned checks = 0;
void Require(bool value) { ++checks; if (!value) throw std::runtime_error("variant check " + std::to_string(checks)); }
int main()
{
    try
    {
        Settings config; Position point; Player player;
        Require(!FindOwnedGlider(&player));
        Require(!FindGliderVariant(981313) && !FindGliderVariant(123));
        for (auto const& variant : GliderVariants)
        {
            player.inventory = {variant.Item};
            player.state.GliderItem = variant.Item;
            Require(FindOwnedGlider(&player) == &variant && FindGliderVariant(variant.Item) == &variant);
            Require(ApplyGliderVisual(&player, variant, 45000));
            Require(player.auras.size() == 1 && player.GetAura(variant.VisualSpell)->duration == 45000);
            Require(player.GetAura(variant.VisualSpell)->maxDuration == 45000);
            player.auras[SPELL_GOBLIN_GLIDER] = {};
            player.state.Active = true; player.state.Config = std::make_shared<Settings>();
            Stop(&player, "variant test");
            Require(player.auras.empty() && !player.state.Active);
            ApplyCooldown(&player, 180000);
            Require(player.cooldownSpell == SPELL_GOBLIN_GLIDER && player.cooldownItem == variant.Item
                && player.cooldownMs == 180000);
            Require(player.cooldownPacket == std::vector<uint32>({SPELL_GOBLIN_GLIDER, 180000}));
            player.cooldownRemoved = false;
            ApplyCooldown(&player, 0);
            Require(player.cooldownRemoved == !variant.FixedCooldownMs);
            if (variant.FixedCooldownMs)
                Require(player.cooldownMs == variant.FixedCooldownMs);
            ApplyCooldown(&player, 180000);
            player.cooldownRemoved = false;
            // A new login state need not remember the item: persisted cooldown provenance does.
            player.state.GliderItem = ITEM_GOBLIN_GLIDER;
            ResetConfiguredCooldown(&player);
            Require(player.cooldownRemoved == !variant.FixedCooldownMs);
            if (variant.CraftSpell)
            {
                CraftCheck craft{&player, {variant.CraftSpell}};
                for (uint32 rank : {0u, variant.EngineeringRank - 1u, variant.EngineeringRank, 450u})
                {
                    player.engineering = rank;
                    Require(craft.CheckCast() == (rank >= variant.EngineeringRank
                        ? SPELL_CAST_OK : SPELL_FAILED_LOW_CASTLEVEL));
                }
            }
        }
        player.failVisual = true;
        Require(!ApplyGliderVisual(&player, GliderVariants[1], 180000) && player.auras.empty());
        CraftCheck unknown{&player, {1}};
        Require(unknown.CheckCast() == SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW);
        Unit nonplayer;
        CraftCheck creature{&nonplayer, {126424}};
        Require(creature.CheckCast() == SPELL_FAILED_LOW_CASTLEVEL);
        for (unsigned flags = 0; flags < 8; ++flags)
        {
            config.AllowDungeons = flags & 1; config.AllowBattlegrounds = flags & 2;
            config.RequireOutdoors = flags & 4;
            for (unsigned kind = 0; kind < 4; ++kind)
                for (bool outdoors : {false,true})
                {
                    player.map = {}; player.map.outdoors = outdoors;
                    player.map.id = kind ? 9999 : 0;
                    player.map.dungeon = kind == 1; player.map.battleground = kind == 2;
                    player.map.arena = kind == 3;
                    config.AllowedMaps.insert(9999); // Whitelisting an arena still cannot permit it.
                    bool allowed = kind == 0 || (kind == 1 && config.AllowDungeons)
                        || (kind == 2 && config.AllowBattlegrounds);
                    Require(IsLocationAllowed(&player, config, point)
                        == (allowed && (!config.RequireOutdoors || outdoors)));
                    config.AllowedMaps.erase(9999);
                    if (kind == 1 || kind == 2)
                        Require(IsLocationAllowed(&player, config, point)
                            == (allowed && (!config.RequireOutdoors || outdoors)));
                }
        }
        config = {}; player.map = {}; player.map.id = 9999;
        Require(!IsLocationAllowed(&player, config, point));
        player.map.id = 0; config.DeniedAreas.insert(1);
        Require(!IsLocationAllowed(&player, config, point));
        player.map.dungeon = true;
        Require(!IsLocationAllowed(&player, config, point));
        player.map.dungeon = false; player.map.battleground = true;
        Require(!IsLocationAllowed(&player, config, point));
        std::cout << "PASS: " << checks << " production variant checks; shared item family, visual cleanup/timers, "
            "engineering crafting, dungeon/raid/BG permissions and unconditional arena rejection.\n";
        return 0;
    }
    catch (std::exception const& error) { std::cerr << error.what() << '\n'; return 1; }
}
'''


def function(source, name, indent=""):
    start = source.index(indent + name)
    return source[start:source.index("\n" + indent + "}", start) + len(indent) + 2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    module = Path(__file__).resolve().parents[1]
    source = (module / "src/GoblinGlider.cpp").read_text(encoding="utf-8")
    craft_start = source.index("class spell_goblin_glider_crafting :")
    craft = function(source[craft_start:], "SpellCastResult CheckCast()", "    ")
    preamble, adapter = PREAMBLE.split("struct CraftCheck", 1)
    adapter = ("struct CraftCheck" + adapter).replace("    /* ACTUAL_CRAFT_CHECK */", craft)
    body = "\n".join(function(source, name) for name in ("GliderVariant const* FindOwnedGlider(",
        "void RemoveGliderVisuals(", "bool ApplyGliderVisual(", "void Stop(", "bool IsLocationAllowed(",
        "void ApplyCooldown(", "void ResetConfiguredCooldown("))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(preamble + body + adapter + TESTS, encoding="utf-8", newline="\n")
    print("Generated production variant callbacks: " + str(args.output))


if __name__ == "__main__":
    main()
