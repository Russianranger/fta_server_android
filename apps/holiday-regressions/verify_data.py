"""Check holiday reward budgets, loot gates and additive DBC safety against audited inputs."""
from pathlib import Path
import argparse
import copy
import json
import math
import re
import struct
import sys

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/holiday-brackets"))
import build_data


# These are the agreed reward identities and ceilings, independent of profiles.py.
REGULAR = {
    ("coren", 60): {812600, 812601, 812602, 812603, 812604, 812605},
    ("coren", 70): {38287, 38288, 38290, 38289, 37127, 37128},
    ("coren", 80): {49074, 49076, 49078, 49080, 812612, 812613},
    ("horseman", 60): {314046, 314047, 314048},
    ("horseman", 70): {34073, 34074, 34075},
    ("horseman", 80): {49123, 49124, 49121},
    ("ahune", 70): {35496, 35495, 322098, 35497, 35494},
    ("ahune", 80): {812614, 812615, 812616, 812617, 812618},
}
RARE = {
    ("coren", 60): {812606, 812607}, ("coren", 70): {37597, 812610},
    ("coren", 80): {49120, 812611},
    ("horseman", 60): {812608, 812609}, ("horseman", 70): {33808, 38175},
    ("horseman", 80): {49126, 49128},
    ("ahune", 70): {35514}, ("ahune", 80): {812619},
}
DONORS = {
    812600: 38287, 812601: 38288, 812602: 38290, 812603: 38289,
    812604: 37127, 812605: 37128, 812606: 37597, 812607: 48663,
    812608: 33808, 812609: 38175, 812610: 48663, 812611: 48663,
    812612: 49116, 812613: 49118, 812614: 54801, 812615: 54802,
    812616: 54803, 812617: 54804, 812618: 54805, 812619: 54806,
}
CLONED_SPELLS = {
    978600: (51955, {0: 119, 1: 119}),
    978601: (51954, {0: 79, 1: 79}),
    978602: (51953, {0: 89, 1: 89}),
    978603: (51952, {0: 74}),
}
MODES = {60: 4, 70: 2, 80: 1}


class Checks:
    def __init__(self):
        self.count = 0
        self.failures = []

    def expect(self, condition, message):
        self.count += 1
        if not condition:
            self.failures.append(message)
            print("FAIL:", message)

    def rejects(self, callback, message):
        try:
            callback()
        except (AssertionError, ValueError, struct.error):
            self.expect(True, message)
        else:
            self.expect(False, message)


def stats(row):
    return {row[f"stat_type{i}"]: row[f"stat_value{i}"]
            for i in range(1, 11) if row[f"stat_type{i}"]}


def dps(row):
    return (row["dmg_min1"] + row["dmg_max1"]) * 500 / row["delay"] if row["delay"] else 0


def read_dbc(data):
    magic, count, fields, size, string_size = struct.unpack_from("<4s4I", data)
    assert magic == b"WDBC" and len(data) == 20 + count * size + string_size
    records = [data[20 + i * size:20 + (i + 1) * size] for i in range(count)]
    lookup = {struct.unpack_from("<I", record)[0]: record for record in records}
    assert len(lookup) == count
    return fields, size, records, lookup, data[20 + count * size:]


def check_items(check, baseline, rows):
    actual = {row["entry"]: row for row in rows}
    check.expect(len(rows) == 20 and set(actual) == set(DONORS), "exactly the 20 approved new item IDs")
    for entry, row in actual.items():
        donor = baseline[DONORS[entry]]
        level = 60 if entry <= 812609 else 70 if entry == 812610 else 80
        ilvl = {60: 66, 70: 115, 80: 200}[level]
        check.expect((row["RequiredLevel"], row["ItemLevel"], row["Quality"]) == (level, ilvl, 4),
                     f"{entry}: intended bracket, starter-tier item level and epic quality")
        check.expect(all(row[key] == donor[key] for key in (
            "class", "subclass", "SoundOverrideSubclass", "Material", "displayid", "InventoryType", "sheath")),
            f"{entry}: preserve the complete native appearance and equipment metadata")
        check.expect(row["name"].endswith(f" ({level})"), f"{entry}: visible bracket suffix")
        check.expect(all(value > 0 for value in stats(row).values()), f"{entry}: no negative or empty active stats")
        check.expect(all(row[f"stat_value{i}"] == 0 for i in range(1, 11) if row[f"stat_type{i}"] == 0),
                     f"{entry}: unused stat slots contain no hidden budget")
        check.expect((row["DisenchantID"], row["RequiredDisenchantSkill"]) ==
                     {60: (65, 225), 70: (67, 300), 80: (68, 375)}[level],
                     f"{entry}: disenchant tier follows the new bracket")
        check.expect(row["BuyPrice"] == 0 and 0 <= row["SellPrice"] <= donor["SellPrice"],
                     f"{entry}: clone cannot acquire a vendor-price windfall")
        if level == 60:
            socket_fields = ["socketBonus", "GemProperties"] + [
                f"socket{kind}_{slot}" for kind in ("Color", "Content") for slot in range(1, 4)]
            check.expect(all(row[key] == 0 for key in socket_fields), f"{entry}: no expansion socket budget at 60")
            ceilings = {3: 10, 4: 20, 7: 24, 32: 14, 38: 28, 45: 18, 48: 35}
            check.expect(all(stat in ceilings and value <= ceilings[stat] for stat, value in stats(row).items()),
                         f"{entry}: level 60 passive stats remain within the approved MC-entry ceilings")
        for slot in range(1, 6):
            for field in ("spelltrigger", "spellcharges", "spellppmRate", "spellcooldown",
                          "spellcategory", "spellcategorycooldown"):
                key = f"{field}_{slot}"
                check.expect(row[key] == donor[key], f"{entry}: preserve {key}, not only the visible spell")

    for entry in (812606, 812607, 812609):
        check.expect(45 <= dps(actual[entry]) <= dps(baseline[18805]),
                     f"{entry}: 60 weapon DPS stays below Core Hound Tooth")
        check.expect(actual[entry]["dmg_min2"] == actual[entry]["dmg_max2"] == 0,
                     f"{entry}: no unbudgeted secondary damage component")
    check.expect(math.isclose(dps(actual[812610]), 87.5, abs_tol=0.001), "70 Tankard uses Karazhan starter DPS")
    check.expect(abs(dps(actual[812611]) - dps(baseline[37693])) < 0.05, "80 Tankard matches ilvl-200 Greed DPS")
    check.expect(abs(dps(actual[812619]) - dps(baseline[39256])) < 0.05, "80 staff matches ilvl-200 Sulfur Stave DPS")
    check.expect(actual[812619]["ArmorDamageModifier"] == baseline[39256]["ArmorDamageModifier"],
                 "staff cannot retain the old ilvl-232 bonus damage budget")
    check.expect(stats(actual[812619])[45] == 408 and stats(actual[812619])[7] <= 90 and
                 stats(actual[812619])[5] <= 90 and sum(stats(actual[812619]).get(s, 0) for s in (32, 36)) <= 148,
                 "staff spell power, primary stats and secondary budget fit Naxxramas starter gear")
    check.expect(actual[812619]["SoundOverrideSubclass"] == 8,
                 "Frostscythe preserves its non-default sound override subclass 8")
    for entry in (812612, 812613):
        check.expect(stats(actual[entry]) == {7: 111}, f"{entry}: stamina charm does not retain native 170 stamina")
    for entry in range(812614, 812619):
        check.expect(140 <= actual[entry]["armor"] <= 150 and actual[entry]["ArmorDamageModifier"] == 0,
                     f"{entry}: cloak armor matches the starter tier")
    for entry, slot, spell in ((812600, 2, 978600), (812601, 2, 978601),
                               (812602, 2, 978602), (812603, 3, 978603)):
        check.expect(actual[entry][f"spellid_{slot}"] == spell, f"{entry}: uses its balanced private spell clone")
    return actual


def check_loot(check, rows):
    sources = {"coren": 23872, "horseman": 23682, "ahune": 28683}
    for event, source in sources.items():
        reward_rows = build_data.loot_rows(event, source)
        for (expected_event, level), items in REGULAR.items():
            if expected_event != event:
                continue
            selected = [row for row in reward_rows if row["LootMode"] == MODES[level] and row["GroupId"] == 1]
            check.expect({row["Item"] for row in selected} == items and len(selected) == len(items),
                         f"{event}/{level}: exactly the approved ordinary reward pool")
            check.expect(all(row["Chance"] == 0 and row["Reference"] == 0 and row["QuestRequired"] == 0 and
                             row["MinCount"] == row["MaxCount"] == 1 for row in selected),
                         f"{event}/{level}: one equal-chance grouped item, no guaranteed extra copies")
            for item in items:
                matches = [row for row in reward_rows if row["Item"] == item]
                check.expect(len(matches) == 1 and matches[0]["LootMode"] == MODES[level],
                             f"{event}/{item}: regular reward cannot leak into another bracket")
            rares = [row for row in reward_rows if row["Item"] in RARE[event, level]]
            if level == 80:
                check.expect(not rares, f"{event}: all level 80 rare gear keeps its native daily-bag gate")
            else:
                chance = {"coren": 8, "horseman": 2, "ahune": 1.4}[event]
                check.expect({row["Item"] for row in rares} == RARE[event, level] and
                             all(row["GroupId"] == 0 and row["Chance"] == chance and
                                 row["LootMode"] == MODES[level] for row in rares),
                             f"{event}/{level}: rare gear uses its separate bracket-exclusive roll")

    # Capture the actual SQL writer's inputs to cover the reference-loot indirection and both chests.
    captured = []
    original_insert = build_data.insert_rows
    def capture(table, data):
        captured.append((table, copy.deepcopy(data)))
        return original_insert(table, data)
    build_data.insert_rows = capture
    try:
        sql = build_data.sql(rows)
    finally:
        build_data.insert_rows = original_insert
    tables = {}
    for table, data in captured:
        tables.setdefault(table, []).extend(data)
    reference = tables["reference_loot_template"]
    check.expect(len(reference) == 18 and all(row["Entry"] == 34284 for row in reference),
                 "Coren's existing loot reference remains the sole 18-item regular pool")
    for level in (60, 70, 80):
        check.expect({row["Item"] for row in reference if row["LootMode"] == MODES[level]} == REGULAR["coren", level],
                     f"Coren reference has exclusive {level} ordinary loot")
    for entry in (28682, 28683):
        for level in (70, 80):
            selected = [row for row in tables["gameobject_loot_template"] if row["Entry"] == entry and
                        row["GroupId"] == 1 and row["LootMode"] == MODES[level]]
            check.expect({row["Item"] for row in selected} == REGULAR["ahune", level],
                         f"Ahune chest {entry} supports the correct {level} gear")
    bag_rows = tables["item_loot_template"]
    check.expect({(row["Entry"], row["Item"], row["Chance"], row["LootMode"]) for row in bag_rows} ==
                 {(54535, 812611, 8, 1), (54536, 812619, 1.4, 1)},
                 "only the two overbudget bag weapons receive budgeted replacements")
    deletes = re.findall(r"DELETE FROM `item_loot_template`[^;]+;", sql)
    check.expect(len(deletes) == 2 and all("AND `Item` IN" in statement for statement in deletes),
                 "bag updates cannot wipe native rare weapons, pets, mounts or currency")


def check_dbc(check, name, original, rows):
    output = build_data.dbc_payload(name, original, rows)
    fields, size, old_records, old, strings = read_dbc(original)
    new_fields, new_size, new_records, new, new_strings = read_dbc(output)
    additions = set(DONORS) if name == "Item" else set(CLONED_SPELLS)
    check.expect((new_fields, new_size) == (fields, size), f"{name}: preserve binary schema")
    check.expect(set(new) - set(old) == additions and len(new_records) == len(old_records) + len(additions),
                 f"{name}: exactly the approved additions")
    check.expect(new_records[:len(old_records)] == old_records,
                 f"{name}: every original record and its order preserved")
    check.expect(new_strings == strings, f"{name}: original string table preserved byte for byte")
    if name == "Item":
        for row in rows:
            expected = (row["entry"], row["class"], row["subclass"], row["SoundOverrideSubclass"],
                        row["Material"], row["displayid"], row["InventoryType"], row["sheath"])
            check.expect(struct.unpack("<8i", new[row["entry"]]) == expected,
                         f"Item/{row['entry']}: all eight metadata words have correct signed values")
        check.expect(struct.unpack("<8i", new[812619])[3] == 8, "Item.dbc staff sound word remains 8")
    else:
        for entry, (donor, changed_points) in CLONED_SPELLS.items():
            source = struct.unpack("<234i", old[donor])
            clone = struct.unpack("<234i", new[entry])
            permitted = {0} | {80 + effect for effect in changed_points}
            check.expect(all(clone[i] == source[i] for i in range(234) if i not in permitted),
                         f"Spell/{entry}: every non-ID/non-budget field preserved")
            check.expect(clone[0] == entry and all(clone[80 + effect] == value
                                                 for effect, value in changed_points.items()),
                         f"Spell/{entry}: approved base-point amounts, including the +1 convention")
            check.expect(new[entry][122 * 4:131 * 4] == old[donor][122 * 4:131 * 4],
                         f"Spell/{entry}: all nine native effect-major class-mask words preserved")
        check.expect(struct.unpack("<234i", new[978603])[81:83] == struct.unpack("<234i", old[51952])[81:83],
                     "Coren coin's unused Drunkard effects remain untouched")

    for label, bad in (("bad magic", b"BAD!" + original[4:]),
                       ("wrong field count", original[:8] + struct.pack("<I", fields + 1) + original[12:]),
                       ("wrong record stride", original[:12] + struct.pack("<I", size + 4) + original[16:]),
                       ("truncated string table", original[:-1]), ("trailing bytes", original + b"X")):
        check.rejects(lambda data=bad: build_data.dbc_payload(name, data, rows), f"{name}: reject {label}")
    duplicate_original = struct.pack("<4s4I", b"WDBC", 2, fields, size, 1) + old_records[0] * 2 + b"\0"
    check.rejects(lambda: build_data.dbc_payload(name, duplicate_original, rows),
                  f"{name}: reject duplicate original IDs")
    check.rejects(lambda: build_data.dbc_payload(name, output, rows),
                  f"{name}: reject new IDs colliding with existing rows")
    if name == "Item":
        check.rejects(lambda: build_data.dbc_payload(name, original, rows + [rows[0]]),
                      "Item: reject duplicate IDs among additions")
    else:
        original_profiles = build_data.NEW_SPELLS
        build_data.NEW_SPELLS = original_profiles + [copy.deepcopy(original_profiles[0])]
        try:
            check.rejects(lambda: build_data.dbc_payload(name, original, rows),
                          "Spell: reject duplicate IDs among additions")
        finally:
            build_data.NEW_SPELLS = original_profiles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--items", type=Path, required=True, help="Audited item_baseline.json")
    parser.add_argument("--baseline", type=Path, required=True, help="Directory with original Item.dbc and Spell.dbc")
    args = parser.parse_args()
    audited = json.loads(args.items.read_text(encoding="utf-8"))
    baseline = {row["entry"]: row for row in audited}
    check = Checks()
    check.expect(len(baseline) == len(audited), "audited item baseline has no duplicate IDs")
    snapshot = copy.deepcopy(baseline)
    rows = build_data.item_rows(baseline)
    check.expect(baseline == snapshot, "authoring leaves every audited source item unchanged")
    check_items(check, baseline, rows)
    check_loot(check, rows)
    for name in ("Item", "Spell"):
        check_dbc(check, name, (args.baseline / f"{name}.dbc").read_bytes(), rows)
    print(f"{'FAIL' if check.failures else 'PASS'}: {check.count} holiday data checks; {len(check.failures)} failures")
    raise SystemExit(bool(check.failures))


if __name__ == "__main__":
    main()
