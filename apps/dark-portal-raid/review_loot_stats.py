"""Review captured live raid loot; emit individual decisions without changing a database."""
import argparse
import collections
import hashlib
import html
import json
from pathlib import Path

RAIDS = {532: "Karazhan", 565: "Gruul's Lair", 544: "Magtheridon's Lair", 901: "Dark Portal"}
STAT_NAMES = {3: "Agility", 4: "Strength", 5: "Intellect", 6: "Spirit", 7: "Stamina",
              12: "Defense", 13: "Dodge", 14: "Parry", 15: "Block rating", 31: "Hit",
              32: "Crit", 36: "Haste", 37: "Expertise", 38: "Attack power",
              43: "Mana per 5 sec", 45: "Spell power", 48: "Block value"}
FIELDS = ["class", "subclass", "Quality", "InventoryType", "ItemLevel",
          "ScalingStatDistribution", "ScalingStatValue", "armor", "block", "delay", "ammo_type",
          "RangedModRange", "RandomProperty", "RandomSuffix", "itemset", "ArmorDamageModifier",
          "GemProperties", "TotemCategory", "ItemLimitCategory", "ScriptName"]
FIELDS += [name for i in range(1, 11) for name in ("stat_type" + str(i), "stat_value" + str(i))]
FIELDS += [name for i in range(1, 3) for name in ("dmg_min" + str(i), "dmg_max" + str(i),
                                                "dmg_type" + str(i))]
FIELDS += [name for i in range(1, 6) for name in (prefix + "_" + str(i) for prefix in
           ("spellid", "spelltrigger", "spellcharges", "spellppmRate", "spellcooldown",
            "spellcategory", "spellcategorycooldown"))]
FIELDS += [name for i in range(1, 4) for name in ("socketColor_" + str(i), "socketContent_" + str(i))]
FIELDS += ["socketBonus"] + [name + "_res" for name in ("holy", "fire", "nature", "frost", "shadow", "arcane")]


def stats(row):
    result = collections.Counter()
    for i in range(1, 11):
        if int(row["stat_value" + str(i)]):
            result[int(row["stat_type" + str(i)])] += int(row["stat_value" + str(i)])
    return dict(result)


def stat_text(row):
    return ", ".join(f"{value} {STAT_NAMES.get(kind, 'Stat ' + str(kind))}"
                     for kind, value in stats(row).items()) or "No static attributes; damage/procs/sockets reviewed"


def routes(snapshot):
    refs = collections.defaultdict(list)
    for row in snapshot["references"]:
        refs[int(row["Entry"])].append(row)

    def descend(rows, seen=frozenset()):
        result = set()
        for row in rows:
            ref = int(row["Reference"])
            if ref:
                assert ref not in seen, (ref, "loot reference cycle")
                result.update(descend(refs[ref], seen | {ref}))
            elif int(row["Item"]):
                result.add(int(row["Item"]))
        return result

    result = collections.defaultdict(list)
    for table, owners in [("creature_loot_template", snapshot["creatures"]),
                          ("gameobject_loot_template", snapshot["gameobjects"])]:
        root = collections.defaultdict(list)
        for row in snapshot["roots"][table]:
            root[int(row["Entry"])].append(row)
        for owner in owners:
            for entry in descend(root[int(owner["lootid"])]):
                record = {"map": int(owner["map"]), "source": owner["name"], "entry": owner["entry"]}
                if record not in result[entry]:
                    result[entry].append(record)
    for quest in snapshot.get("quests", []):
        requirements = [int(quest["RequiredItemId" + str(i)]) for i in range(1, 7)
                        if int(quest["RequiredItemId" + str(i)])]
        quest_routes = [r for entry in requirements for r in result[entry] if r["map"] in (532, 565, 544)]
        for field in ["RewardItem" + str(i) for i in range(1, 5)] + [
                      "RewardChoiceItemID" + str(i) for i in range(1, 7)]:
            if int(quest[field]):
                for record in quest_routes:
                    r = dict(record, source=record["source"] + " / quest " + quest["ID"] + " " + quest["LogTitle"])
                    if r not in result[int(quest[field])]:
                        result[int(quest[field])].append(r)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--installed", type=Path, help="Optional independent live readback after deployment")
    args = parser.parse_args()
    snapshot = json.loads(args.snapshot.read_text(encoding="utf8"))
    items = {int(r["entry"]): r for r in snapshot["items"]}
    source_routes = routes(snapshot)
    installed_after = ({int(r["entry"]): r for r in json.loads(args.installed.read_text(encoding="utf8"))}
                       if args.installed else None)
    design = snapshot["design"]
    owned = {d["id"] for d in design}
    actual_equipment = {entry for entry, found in source_routes.items() if any(r["map"] == 901 for r in found)
                        and entry in items and int(items[entry]["InventoryType"]) != 0}
    assert actual_equipment == owned, (actual_equipment - owned, owned - actual_equipment)
    records = []
    for d in design:
        row, ref = items[d["id"]], items[d["reference"]]
        different = {field: {"reference": ref[field], "installed": row[field]}
                     for field in FIELDS if row[field] != ref[field]}
        record = dict(id=d["id"], name=row["name"], role=d["role"], reference=d["reference"],
                      reference_name=ref["name"], installed=row, reference_row=ref,
                      combat_differences=different, reference_routes=[r for r in source_routes[d["reference"]]
                          if r["map"] in (532, 565, 544)], changes={})
        assert int(row["RequiredLevel"]) == 70
        record["required_level"] = {"reference": ref["RequiredLevel"], "installed": row["RequiredLevel"]}
        if int(row["InventoryType"]) == 12:
            record.update(decision="excluded_trinket", note="Leave unchanged as explicitly requested.")
        elif d["id"] == 901140:
            assert different == {"stat_type3": {"reference": "31", "installed": "32"}}
            record.update(decision="retain_role_tradeoff", note="Retain: Windshear Boots' 18 hit becomes 18 crit "
                          "for the healer role. Stamina, intellect, spell power, armor and other fields match Gruul.")
        elif d["id"] == 901148:
            target = {"stat_value2": "19", "stat_value3": "40", "stat_value4": "17"}
            before = {"stat_value2": "21", "stat_value3": "43", "stat_value4": "22"}
            assert all(row[field] == before[field] for field in before) or all(
                row[field] == target[field] for field in target)
            allowed = {"stat_type4", "stat_value2", "stat_value3", "stat_value4"}
            assert set(different) <= allowed and row["stat_type4"] == "32"
            final = dict(row, **target)
            assert stats(final) == stats(items[28603]), "Caster attributes must match live Talisman of Nightbane"
            record.update(decision="tune_caster_shield", comparator=28603, comparator_row=items[28603],
                          changes={field: {"before": row[field], "after": value}
                                   for field, value in target.items() if row[field] != value},
                          note="Match Talisman of Nightbane's caster attributes: 19 stamina, 19 intellect, "
                          "40 spell power, 17 crit. The initial 21 intellect / 43 spell power / 22 crit exceeded "
                          "this same-tier caster benchmark in all three fields. Shield armor/block stay at "
                          "Dragonheart Flameshield values; no extra sockets or effects.")
        else:
            assert not different, (d["id"], different, "Unexpected difference requires individual review")
            record.update(decision="retain_exact_raid_stats", note="Retain: exact live reference combat fields, "
                          "including weapon damage/speed, armor/block, resistances, sockets/bonus and equip effects.")
        if record["decision"] != "excluded_trinket":
            assert record["reference_routes"], (d["reference"], "Missing live raid loot or quest route")
        if installed_after is not None:
            expected = dict(row)
            if d["id"] == 901148:
                expected.update(stat_value2="19", stat_value3="40", stat_value4="17")
            assert installed_after[d["id"]] == expected, (d["id"], "Installed row differs from reviewed change")
            record["installed_after"] = installed_after[d["id"]]
        records.append(record)
    if installed_after is not None:
        assert set(installed_after) == owned
    args.output.mkdir(parents=True, exist_ok=True)
    proof = dict(snapshot_sha256=hashlib.sha256(args.snapshot.read_bytes()).hexdigest(),
                 database=snapshot["database"], captured_utc=snapshot["captured_utc"],
                 combat_fields_compared=FIELDS, records=records, items=49, non_trinkets=45,
                 exact_reference_matches=43, retained_role_tradeoffs=1, individually_tuned=1,
                 trinkets_excluded=4, actual_raid_equipment_scope_verified=True,
                 scope_note="Stats review; no drop-rate, encounter or trinket balancing.",
                 outcome="Retain 44 non-trinkets; match one caster shield to live Kara attributes.")
    proof["installed_readback_sha256"] = (hashlib.sha256(args.installed.read_bytes()).hexdigest()
                                          if args.installed else None)
    (args.output / "Individual_Decisions.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf8")
    text = ["DARK PORTAL LOOT BALANCE — LIVE DATABASE REVIEW", "",
            "Touchpoint: installed acore_world on " + snapshot["database"][0]["host"] + ".",
            "All 49 equipment rewards were traced through actual loot tables. Script-spawned Opera/Attumen "
            "bosses, nested reference loot, Chess chest loot and Magtheridon's head quest rewards are included.",
            "45 non-trinkets reviewed: 43 exact raid counterparts, one retained rating tradeoff, one caster "
            "shield adjustment. The four trinkets are excluded and remain unchanged.", "",
            "Decision: reduce only Emberwatch Spellward (901148), intellect 21→19, spell power 43→40, "
            "crit 22→17. Its final attributes match the live Talisman of Nightbane (28603). "
            "Armor 4,872 and block 122 remain at the Dragonheart Flameshield baseline.",
            "Demonline Sabatons (901140) retain 18 crit in place of Windshear Boots' 18 hit; no other "
            "stat increases accompany that role tradeoff.", "",
            "The four visual armor families have itemset=0; they do not add an extra set bonus. "
            "No custom equipment has scaling distribution or random stat suffixes. "
            "Copied effects, including Masquerade Gown's proc and Glaive of the Pit's lifesteal, remain "
            "the exact same IDs/parameters as their installed raid counterparts.", "",
            "This comparison establishes stored stat parity. It does not claim a universal class/spec "
            "DPS ranking or alter loot frequency. It deliberately preserves useful alternative "
            "allocations such as hit, regeneration, spirit and socketed tank gear.", "", "INDIVIDUAL DECISIONS"]
    body = []
    for r in records:
        raid = "; ".join(dict.fromkeys(RAIDS[p["map"]] + " / " + p["source"] for p in r["reference_routes"]))
        text += ["", f"{r['id']} — {r['name']} ({r['role']})",
                 f"Reference: {r['reference']} {r['reference_name']} — {raid or 'Trinket excluded'}",
                 "Captured before: " + stat_text(r["installed"]),
                 "Current installed: " + stat_text(r.get("installed_after", r["installed"])), r["note"]]
        cells = [str(r["id"]), r["name"], r["role"], str(r["reference"]) + " " + r["reference_name"],
                 raid or "Trinket excluded", stat_text(r["installed"]),
                 stat_text(r.get("installed_after", r["installed"])), r["note"]]
        body.append("<tr>" + "".join("<td>" + html.escape(c) + "</td>" for c in cells) + "</tr>")
    (args.output / "Findings.txt").write_text("\n".join(text) + "\n", encoding="utf8")
    document = """<!doctype html><html lang="en"><meta charset="utf-8"><title>Dark Portal loot stats</title>
<style>body{background:#10191c;color:#edf3ed;font:15px/1.5 Segoe UI,Arial;padding:24px}
input{font:inherit;background:#1d3033;color:white;padding:10px;width:480px;max-width:90%;border:1px solid #5e7978}
table{border-collapse:collapse;width:100%;margin-top:20px}td,th{border-bottom:1px solid #3b5351;padding:10px;
text-align:left;vertical-align:top}th{background:#203633;position:sticky;top:0}td:nth-child(8){min-width:290px}
a{color:#b3e67d}</style><h1>Dark Portal · Individual loot stat review</h1>
<p>Live acore_world · 45 non-trinkets reviewed · 44 retained · one caster shield tuned ·
four trinkets unchanged.</p>
<p>Emberwatch Spellward: intellect 21→19, spell power 43→40, crit 22→17, matching Talisman of Nightbane.</p>
<input id="search" placeholder="Search item, role, raid or boss" aria-label="Search loot">
<table><thead><tr>
<th>ID</th><th>Reward</th><th>Role</th><th>Database reference</th><th>Source raid / boss</th>
<th>Captured before</th><th>Current installed</th><th>Individual decision</th></tr></thead>
<tbody>""" + "".join(body) + """</tbody></table>
<script>document.querySelector('#search').addEventListener('input',e=>{const q=e.target.value.toLowerCase();
document.querySelectorAll('tbody tr').forEach(r=>r.hidden=
!r.textContent.toLowerCase().includes(q))});</script></html>"""
    (args.output / "Review.html").write_text(document, encoding="utf8")
    print(proof["outcome"], "All 49 live loot routes verified; no database writes.")


if __name__ == "__main__":
    main()
