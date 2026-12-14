"""Generate a fixture for the actual core item-charge consumption path used by the beginner glider."""
import argparse
from pathlib import Path


PREAMBLE = r'''
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
using uint32 = std::uint32_t;
using int32 = std::int32_t;
constexpr int MAX_ITEM_PROTO_SPELLS = 5;
constexpr int TRIGGERED_IGNORE_CAST_ITEM = 1, ITEM_CHANGED = 1;
struct ItemTemplate
{
    uint32 Stackable = 50;
    struct ItemSpell { uint32 SpellId = 0; int32 SpellCharges = 0; } Spells[5];
};
struct Item
{
    ItemTemplate proto;
    uint32 count = 50;
    int32 charges = -1;
    bool changed = false;
    Item() { proto.Spells[0] = {126389, -1}; }
    ItemTemplate const* GetTemplate() const { return &proto; }
    int32 GetSpellCharges(int) const { return charges; }
    void SetSpellCharges(int, int32 value) { charges = value; }
    template<class T> void SetState(int, T*) { changed = true; }
};
struct Player
{
    bool auraActive = false;
    uint32 consumed = 0;
    bool IsPlayer() const { return true; }
    Player* ToPlayer() { return this; }
    void DestroyItemCount(Item* item, uint32& count, bool)
    {
        if (count != 1 || !item->count || !auraActive)
            throw std::runtime_error("invalid consumption order/count");
        --item->count;
        ++consumed;
        count = 0;
    }
};
struct Spell
{
    Item* m_CastItem = nullptr;
    Player* m_caster = nullptr;
    bool triggered = false;
    struct Targets
    {
        Item* item = nullptr;
        Item* GetItemTarget() const { return item; }
        void SetItemTarget(Item* value) { item = value; }
    } m_targets;
    struct Guid { bool cleared = false; void Clear() { cleared = true; } } m_castItemGUID;
    bool HasTriggeredCastFlag(int) const { return triggered; }
    void TakeCastItem();
};
#define LOG_ERROR(...) ((void)0)
'''

TESTS = r'''
unsigned checks = 0;
void Require(bool value)
{
    ++checks;
    if (!value) throw std::runtime_error("consumption check " + std::to_string(checks));
}
int main()
{
    try
    {
        for (uint32 initial : {50u, 2u, 1u})
        {
            Item item;
            item.count = initial;
            Player player;
            player.auraActive = true; // The production immediate path applies effects before TakeCastItem.
            Spell spell;
            spell.m_CastItem = &item;
            spell.m_caster = &player;
            spell.m_targets.item = &item;
            spell.TakeCastItem();
            Require(item.count == initial - 1 && player.consumed == 1);
            Require(player.auraActive && spell.m_CastItem == nullptr && spell.m_targets.item == nullptr);
            Require(spell.m_castItemGUID.cleared);
            spell.TakeCastItem();
            Require(player.consumed == 1); // Repeat cleanup cannot consume twice.
        }
        Item reusable;
        reusable.count = reusable.proto.Stackable = 1;
        reusable.charges = reusable.proto.Spells[0].SpellCharges = 0;
        Player player;
        player.auraActive = true;
        Spell spell;
        spell.m_CastItem = &reusable;
        spell.m_caster = &player;
        spell.TakeCastItem();
        Require(reusable.count == 1 && player.consumed == 0);
        Item beginner;
        spell.m_CastItem = &beginner;
        spell.triggered = true;
        spell.TakeCastItem();
        Require(beginner.count == 50 && player.consumed == 0);
        std::cout << "PASS: " << checks << " native consumption, last-item and duplicate-cleanup checks.\n";
    }
    catch (std::exception const& error) { std::cerr << error.what() << '\n'; return 1; }
}
'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[3]
    source = (repo / "src/server/game/Spells/Spell.cpp").read_text(encoding="utf-8")
    start = source.index("void Spell::handle_immediate()")
    immediate = source[start:source.index("\n}\n", start)]
    assert immediate.index("DoAllEffectOnTarget(") < immediate.index("TakeCastItem();")
    begin = source.index("void Spell::TakeCastItem()")
    body = source[begin:source.index("\n}\n", begin) + 3]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(PREAMBLE + body + TESTS, encoding="utf-8", newline="\n")
    print("Verified native effect-before-consumption order; fixture:", args.output)
