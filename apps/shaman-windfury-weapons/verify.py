"""Verify exact DBC edits with production item checks and Windfury proc routing."""
from pathlib import Path
import json
import re
import task
import control_verify as fixtures


def cpp():
    plan = task.load(task.ROOT / "Plan.json")
    row = plan["tables"][0]
    before, after = row["before_rows"], row["after_rows"]
    template = Path(__file__).with_name("weapon_fixture.cpp.in").read_text()
    paths = {
        "item": task.REPO / "src/server/game/Entities/Item/Item.cpp",
        "spell": task.REPO / "src/server/game/Spells/Spell.cpp",
        "proc": task.REPO / "src/server/scripts/Spells/spell_shaman.cpp",
        "shared": task.REPO / "src/server/shared/SharedDefines.h",
        "manager": task.REPO / "src/server/game/Spells/SpellMgr.h",
    }
    source = {key: path.read_text() for key, path in paths.items()}
    template = template.replace("@ITEM_FUNCTION@", fixtures.extract(source["item"],
                                "bool Item::IsFitToSpellRequirements("))
    gate = source["spell"].split("    // check weapon presence in slots for main/offhand weapons", 1)[1]
    gate = gate.split("    return SPELL_CAST_OK;", 1)[0]
    assert "never skip those checks" in gate and gate.count("IsFitToSpellRequirements") == 2
    template = template.replace("@WEAPON_GATE@", gate)
    proc = source["proc"].split("class spell_sha_windfury_weapon :", 1)[1]
    template = template.replace("@PROC_FUNCTION@", fixtures.extract(proc, "bool CheckProc("))
    constants = []
    for name in ("SPELL_ATTR3_REQUIRES_MAIN_HAND_WEAPON", "SPELL_ATTR3_REQUIRES_OFF_HAND_WEAPON",
                 "PROC_FLAG_DONE_MAINHAND_ATTACK", "PROC_FLAG_DONE_OFFHAND_ATTACK"):
        match = re.search(r"\b" + name + r"\s*=\s*(0x[0-9A-Fa-f]+)", source["shared"] + source["manager"])
        assert match, name
        constants.append("constexpr uint32 " + name + " = " + match[1] + ";")
    template = template.replace("@CONSTANTS@", "\n".join(constants))

    def spell(values):
        return "{" + ",".join(str(values[k]) for k in ("EquippedItemClass", "EquippedItemSubclass",
                                "EquippedItemInvTypes", "AttributesExC")) + "}"

    spells = []
    for name, rows, identity in (("oldMain", before, 25504), ("newMain", after, 25504),
                                 ("oldOff", before, 33750), ("newOff", after, 33750)):
        spells.append("SpellInfo " + name + spell(rows[str(identity)]) + ";")
    for name, rows in (("oldEnchants", before), ("newEnchants", after)):
        spells.append("std::vector<SpellInfo> " + name + "{" +
                      ",".join(spell(rows[str(i)]) for i in task.RANKS) + "};")
    template = template.replace("@SPELLS@", "\n        ".join(spells))
    items = task.load(task.ROOT / "Audit_Items.json")
    template = template.replace("@ITEMS@", ",".join("{" + ",".join(str(r[k]) for k in
                               ("class", "subclass", "InventoryType")) + "}" for r in items))
    fixtures.task.ROOT = task.ROOT
    result = fixtures.compile_fixture("WeaponChecks", template)
    return dict(passed=True, result=result, source_hashes={str(p): task.digest(p) for p in paths.values()},
                production_server_rebuilt=False, gameplay_verified=False)


def data():
    plan = task.load(task.ROOT / "Plan.json")
    seen = set()
    for row in plan["tables"]:
        assert task.digest(row["path"]) == row["sha256"] and row["unrelated_bytes_exact"]
        if row["sha256"] in seen:
            continue
        seen.add(row["sha256"])
        table = task.DBC("Spell", Path(row["path"]).read_bytes())
        for identity in task.OWNED:
            before, after = row["before_rows"][str(identity)], table.rows[identity]
            fields = {key for key in before if before[key] != after[key]}
            expected = {"EquippedItemSubclass", "EquippedItemInvTypes"} if identity in task.RANKS else {
                "EquippedItemSubclass"}
            assert fields == expected and after == row["after_rows"][str(identity)]
        assert table.rows[33757]["ProcTypeMask"] == 20 and table.rows[33757]["ProcChance"] == 20
    assert task.database() == task.load(task.ROOT / "Database_Before.json")
    assert task.database()["proc"][0]["Cooldown"] == 3000
    with task.Effective(task.CLIENTS["chromiecraft"]) as effective:
        enchants = task.DBC("SpellItemEnchantment", effective.read(r"DBFilesClient\SpellItemEnchantment.dbc")[0])
    for identity in task.RANKS:
        enchant = enchants.rows[table.rows[identity]["EffectMiscValue[0]"]]
        assert enchant["Effect[0]"] == 3 and enchant["EffectArg[0]"] == 33757
    return dict(passed=True, ranks=8, triggered_attacks=2, changed_fields=18, dbc_deployments=len(plan["tables"]),
                database_unchanged=True, proc_chance_percent=20, internal_cooldown_ms=3000,
                non_equipment_fields_exact=True, all_other_spell_bytes_exact=True)


if __name__ == "__main__":
    report = dict(weapon_checks=cpp(), data=data())
    task.save(task.ROOT / "Verification/Checks.json", report)
    print(json.dumps(report))
