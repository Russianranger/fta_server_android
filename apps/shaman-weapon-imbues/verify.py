"""Verify the exact native data delta and production weapon/proc requirements."""
from pathlib import Path
import json
import re
import task
import control_verify as fixtures


def data():
    plan = task.load(task.ROOT / "Plan.json")
    seen = set()
    for row in plan["tables"]:
        assert task.digest(row["path"]) == row["sha256"] and row["unrelated_bytes_exact"]
        if row["sha256"] in seen:
            continue
        seen.add(row["sha256"])
        table = task.DBC("Spell", Path(row["path"]).read_bytes())
        assert row["changed_fields"] == len(task.OWNED) * 2
        for identity in task.OWNED:
            before, after = row["before_rows"][str(identity)], table.rows[identity]
            fields = {key for key in before if before[key] != after[key]}
            assert fields == {"EquippedItemSubclass", "EquippedItemInvTypes"}
            assert after == row["after_rows"][str(identity)]
            assert after["EquippedItemClass"] == 2 and after["EquippedItemSubclass"] == 0
            assert after["EquippedItemInvTypes"] == task.MELEE_INVENTORY
        # The previous Windfury repair and all non-owned rows remain exactly as installed.
        for identity in (8232, 8235, 10486, 16362, 25505, 58801, 58803, 58804, 25504, 33750):
            assert table.rows[identity]["EquippedItemSubclass"] == 0
        with task.Effective(task.CLIENTS["chromiecraft"]) as effective:
            enchants = task.DBC("SpellItemEnchantment", effective.read(r"DBFilesClient\SpellItemEnchantment.dbc")[0])
        graph = []
        for name, ranks in task.RANKS.items():
            for identity in ranks:
                enchant = enchants.rows[table.rows[identity]["EffectMiscValue[0]"]]
                expected_type = 1 if name == "Frostbrand" else 3
                assert enchant["Effect[0]"] == expected_type
                trigger = enchant["EffectArg[0]"]
                effect = table.rows[trigger]
                assert effect["EquippedItemClass"] == -1
                assert not effect["EquippedItemSubclass"] and not effect["EquippedItemInvTypes"]
                graph.append(dict(imbue=name, spell=identity, enchant=enchant["ID"], effect=trigger))
                if name == "Earthliving":
                    heal = table.rows[effect["EffectTriggerSpell[0]"]]
                    assert heal["EquippedItemClass"] == -1 and not heal["EquippedItemSubclass"]
        for identity in task.ROCKBITER_HELPERS:
            enchant = enchants.rows[table.rows[identity]["EffectMiscValue[0]"]]
            assert enchant["Effect[0]"] == 6 and not enchant["EffectArg[0]"]
        for identity in task.ROCKBITER_PARENTS + (10444,):
            assert table.rows[identity]["EquippedItemClass"] == -1
            assert not table.rows[identity]["EquippedItemSubclass"]
        active = [r for r in table.rows.values() if r["SpellClassSet"] == 11 and
                  any(r[f"Effect[{i}]"] == 54 for i in range(3))]
        assert {r["Name_Lang[0]"] for r in active} == {
            "Windfury Weapon", "Rockbiter Weapon", "Flametongue Weapon", "Frostbrand Weapon", "Earthliving Weapon"}
    assert task.database() == task.load(task.ROOT / "Database_Before.json")
    task.save(task.ROOT / "Verification/Enchant_Graph.json", graph)
    return dict(passed=True, changed_spells=len(task.OWNED), changed_fields=66,
        flametongue_ranks=10, frostbrand_ranks=9, earthliving_ranks=6, rockbiter_helpers=8,
        corrected_rockbiter_parent_ranks=4, database_unchanged=True, other_bytes_exact=True,
        windfury_preserved=True, native_trigger_effects_already_unrestricted=True)


def cpp():
    row = task.load(task.ROOT / "Plan.json")["tables"][0]
    source_paths = {
        "item": task.REPO / "src/server/game/Entities/Item/Item.cpp",
        "proc": task.REPO / "src/server/scripts/Spells/spell_shaman.cpp",
        "shared": task.REPO / "src/server/shared/SharedDefines.h",
        "manager": task.REPO / "src/server/game/Spells/SpellMgr.h",
        "effects": task.REPO / "src/server/game/Spells/SpellEffects.cpp",
        "npcbot": task.REPO / "src/server/game/AI/NpcBots/bot_shaman_ai.cpp",
    }
    source = {key: path.read_text() for key, path in source_paths.items()}
    template = Path(__file__).with_name("weapon_fixture.cpp.in").read_text()
    template = template.replace("@ITEM_FUNCTION@", fixtures.extract(source["item"],
                                "bool Item::IsFitToSpellRequirements("))
    proc = source["proc"].split("class spell_sha_flametongue_weapon :", 1)[1]
    template = template.replace("@PROC_FUNCTION@", fixtures.extract(proc, "bool CheckProc("))
    constants = []
    for name in ("PROC_FLAG_DONE_MAINHAND_ATTACK", "PROC_FLAG_DONE_OFFHAND_ATTACK"):
        match = re.search(r"\b" + name + r"\s*=\s*(0x[0-9A-Fa-f]+)", source["shared"] + source["manager"])
        assert match
        constants.append("constexpr uint32 " + name + " = " + match[1] + ";")
    template = template.replace("@CONSTANTS@", "\n".join(constants))

    def spell(values):
        return "{" + ",".join(str(values[k]) for k in (
            "EquippedItemClass", "EquippedItemSubclass", "EquippedItemInvTypes")) + "}"

    declarations = []
    for name, key in (("before", "before_rows"), ("after", "after_rows")):
        declarations.append("std::vector<SpellInfo> " + name + "{" +
                            ",".join(spell(row[key][str(i)]) for i in task.OWNED) + "};")
    template = template.replace("@SPELLS@", "\n        ".join(declarations))
    items = task.load(task.ROOT / "Audit_Items.json")
    template = template.replace("@ITEMS@", ",".join("{" + ",".join(str(r[k]) for k in
                               ("class", "subclass", "InventoryType")) + "}" for r in items))
    # NPCBots use the same Item eligibility gate for both equipped weapon slots.
    assert "mhWeapon->IsFitToSpellRequirements(MhEnchantInfo)" in source["npcbot"]
    assert "ohWeapon->IsFitToSpellRequirements(OhEnchantInfo)" in source["npcbot"]
    fixtures.task.ROOT = task.ROOT
    result = fixtures.compile_fixture("WeaponChecks", template)
    return dict(passed=True, result=result, source_hashes={str(p): task.digest(p) for p in source_paths.values()},
                production_server_rebuilt=False, gameplay_verified=False)


if __name__ == "__main__":
    result = dict(data=data(), weapon_checks=cpp())
    task.save(task.ROOT / "Verification/Checks.json", result)
    print(json.dumps(result))
