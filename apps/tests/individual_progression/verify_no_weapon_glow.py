"""Compile the actual transmog glow selection and visibility methods with fake storage/engine objects."""

from pathlib import Path
import argparse
import subprocess

from verify_progression_credit import block, msvc


TEMPLATE = r'''
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <map>
#include <set>
#include <vector>
using uint8 = std::uint8_t;
using uint32 = std::uint32_t;
struct ObjectGuid
{
    uint32 value;
    uint32 GetCounter() const { return value; }
    auto operator<=>(ObjectGuid const&) const = default;
};
enum { PERM_ENCHANTMENT_SLOT, TEMP_ENCHANTMENT_SLOT, ITEM_CLASS_WEAPON = 2 };
enum { EQUIPMENT_SLOT_MAINHAND = 15, EQUIPMENT_SLOT_OFFHAND = 16, PLAYER_VISIBLE_ITEM_1_ENCHANTMENT = 300 };
constexpr uint32 HIDDEN_ENCHANT_VISUAL_ID = 65535;
struct ItemTemplate { uint32 Class = ITEM_CLASS_WEAPON; };
struct Item
{
    ItemTemplate info;
    uint32 permanent = 3789, temporary = 2673;
    ObjectGuid GetGUID() const { return {42}; }
    ItemTemplate const* GetTemplate() const { return &info; }
    uint32 GetEnchantmentId(uint8 slot) const { return slot ? temporary : permanent; }
};
struct Player
{
    uint32 visible = 0;
    ObjectGuid GetGUID() const { return {99}; }
    void SetUInt32Value(uint32, uint32 value) { visible = value; }
};
struct EnchantStore { bool LookupEntry(uint32 id) const { return id == 3789 || id == 2673; } };
EnchantStore sSpellItemEnchantmentStore;
struct Database
{
    uint32 item = 0, enchant = 0, owner = 0;
    void Execute(char const*, uint32 i, uint32 e, uint32 o) { item = i; enchant = e; owner = o; }
} CharacterDatabase;
#define LOG_DEBUG(...)
struct Transmogrification
{
    using transmogData = std::map<ObjectGuid, ObjectGuid>;
    using transmog2Data = std::map<ObjectGuid, uint32>;
    using transmogMap = std::map<ObjectGuid, transmog2Data>;
    transmogMap enchantVisualMap;
    transmogData enchantVisualOwnerMap;
    std::set<uint32> EnchantVisuals = {3789};
    bool EnableEnchantVisuals = true, IsTransmogEnabled = true;
    uint32 GetFakeEnchant(ObjectGuid) const;
    void SetFakeEnchant(Player*, uint32, uint8, Item*);
    void ApplyFakeEnchant(Player*, uint8, Item*) const;
    bool IsEnchantVisualAllowed(uint32) const;
    bool CanApplyEnchantVisual(Item const*, uint8, uint32) const;
    uint32 GetVisibleEnchantments(Item const*, uint8, bool = false) const;
    std::vector<uint32> GetAllowedEnchantVisuals() const;
    void UpdateItem(Player* player, Item* item) const { ApplyFakeEnchant(player, 15, item); }
};
@@METHODS@@
uint32 checks = 0;
void Require(bool ok, char const* reason)
{
    ++checks;
    if (!ok) { std::cerr << "FAIL: " << reason << '\n'; std::exit(1); }
}
int main()
{
    Transmogrification transmog;
    Player player;
    Item item;
    uint32 actual = item.permanent | (item.temporary << 16);
    Require(transmog.GetVisibleEnchantments(&item, 15) == actual, "original visual includes both enchants");
    Require(transmog.GetAllowedEnchantVisuals().front() == 65535, "hide option is first in menu");
    Require(transmog.IsEnchantVisualAllowed(65535), "hide is allowed without a fake DBC enchant");
    Require(!transmog.IsEnchantVisualAllowed(0) && !transmog.IsEnchantVisualAllowed(12345), "invalid IDs rejected");
    for (uint8 slot : std::vector<uint8>{15, 16})
    {
        transmog.SetFakeEnchant(&player, 65535, slot, &item);
        Require(player.visible == 0, "local visible enchant field clears both glows");
        Require(CharacterDatabase.item == 42 && CharacterDatabase.enchant == 65535 && CharacterDatabase.owner == 99,
            "hide choice is saved for the correct item and owner");
        Require(transmog.GetVisibleEnchantments(&item, slot) == 0, "hidden on main or offhand");
        Require(transmog.GetVisibleEnchantments(&item, slot, true) == actual, "viewer can opt out of transmog");
        Require(item.permanent == 3789 && item.temporary == 2673, "real enchants remain untouched");
    }
    transmog.EnableEnchantVisuals = false;
    Require(transmog.GetVisibleEnchantments(&item, 15) == actual, "disabled glows restore original visuals");
    transmog.EnableEnchantVisuals = true;
    transmog.IsTransmogEnabled = false;
    Require(transmog.GetVisibleEnchantments(&item, 15) == actual, "disabled transmog restores original visuals");
    transmog.IsTransmogEnabled = true;
    transmog.SetFakeEnchant(&player, 3789, 15, &item);
    Require(player.visible == actual, "ordinary override preserves temporary glow");
    item.info.Class = 4;
    transmog.SetFakeEnchant(&player, 65535, 16, &item);
    Require(!transmog.CanApplyEnchantVisual(&item, 16, 65535), "shield is rejected");
    item.info.Class = 2;
    Require(!transmog.CanApplyEnchantVisual(&item, 0, 65535), "nonweapon slot rejected");
    transmog.enchantVisualMap.clear();
    transmog.enchantVisualOwnerMap.clear();
    Require(transmog.GetVisibleEnchantments(&item, 15) == actual, "restore removes hidden override");
    Require(transmog.GetVisibleEnchantments(nullptr, 15) == 0, "empty slot is safe");
    std::cout << "PASS: " << checks << " extracted no-glow server checks\n";
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[3]
    output = args.output_dir.resolve()
    if output == repo or repo in output.parents:
        parser.error("Use an external output directory")
    source = (repo / "modules/mod-transmog/src/Transmogrification.cpp").read_text(encoding="utf-8")
    methods = "\n".join(block(source, marker) for marker in (
        "uint32 Transmogrification::GetFakeEnchant(", "void Transmogrification::SetFakeEnchant(",
        "void Transmogrification::ApplyFakeEnchant(", "bool Transmogrification::IsEnchantVisualAllowed(",
        "bool Transmogrification::CanApplyEnchantVisual(", "uint32 Transmogrification::GetVisibleEnchantments(",
        "std::vector<uint32> Transmogrification::GetAllowedEnchantVisuals(",
    ))
    output.mkdir(parents=True, exist_ok=True)
    generated = output / "no_glow.cpp"
    generated.write_text(TEMPLATE.replace("@@METHODS@@", methods), encoding="utf-8", newline="\n")
    executable = output / "no_glow.exe"
    msvc(output, "no_glow_tests", [
        "/nologo", "/std:c++20", "/EHsc", "/utf-8", "/W4", "/WX",
        '"' + str(generated) + '"', '/Fe:"' + str(executable) + '"',
    ])
    result = subprocess.run([str(executable)], capture_output=True, text=True)
    (output / "results.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    print(result.stdout + result.stderr, end="")
    if result.returncode:
        raise RuntimeError("No-glow server regression check failed")


if __name__ == "__main__":
    main()
