"""Generate the Dark Portal loot SQL and append-only client/server DBC payload.

Inputs are captured live TBC reference rows and the installed native DBC baseline.
No database, client archive, model geometry or existing DBC record is modified.
"""
import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--dbc", type=Path, required=True)
    parser.add_argument("--native-tools", type=Path, required=True)
    parser.add_argument("--sql", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.native_tools))
    from native_io import DBC, sha

    root = args.workspace
    design = json.loads(Path(__file__).with_name("loot_design.json").read_text())
    references = {int(r["entry"]): r for r in json.loads((root / "loot-references.json").read_text())}
    donors = {int(r["entry"]): r for r in json.loads((root / "armor-donors.json").read_text())}
    overrides = json.loads((root / "armor-display-overrides.json").read_text())
    overrides.update(json.loads((root / "hilt-display-overrides.json").read_text()))
    overrides.update(json.loads((root / "weapon-display-overrides.json").read_text()))
    tables = {n: DBC(n, (args.dbc / (n + ".dbc")).read_bytes())
              for n in ("Item", "ItemDisplayInfo", "Spell", "SpellIcon")}
    owned = {n: [] for n in tables}

    def add(name, row):
        assert row["ID"] not in tables[name].rows, (name, row["ID"], "ID collision")
        tables[name].put(row)
        owned[name].append(row)

    def stats(row, values):
        for i in range(1, 11):
            kind, value = values[i - 1] if i <= len(values) else (0, 0)
            row["stat_type" + str(i)], row["stat_value" + str(i)] = str(kind), str(value)

    def clear_spells(row):
        for i in range(1, 6):
            for field in ("spellid", "spelltrigger", "spellcharges", "spellppmRate", "spellcategory"):
                row[field + "_" + str(i)] = "0"
            row["spellcooldown_" + str(i)] = "-1"
            row["spellcategorycooldown_" + str(i)] = "-1"

    items = []
    for item in design:
        row = dict(references[item["reference"]])
        row.update(entry=str(item["id"]), name=item["name"], displayid=str(item["id"]),
                   description=item["flavor"], Quality="4", RequiredLevel="70", bonding="1",
                   RequiredDisenchantSkill="300", DisenchantID="67", ScriptName="", flagsCustom="0",
                   ItemLimitCategory="0", FlagsExtra="0", VerifiedBuild="12340")
        row.update(item.get("stat_overrides", {}))
        row["Flags"] = str(int(row["Flags"]) & ~0x1000)  # Loot does not carry a vendor refund record.
        if item.get("armor_set"):
            # These are matching transmog families, without inherited tier/class restrictions or set bonuses.
            row.update(itemset="0", AllowableClass="-1", AllowableRace="-1")
            assert int(row["subclass"]) == {
                "Broken Command": 1, "Felstalker": 2, "Demonline": 3, "Unbroken Stair": 4
            }[item["armor_set"]]
        if 901116 <= item["id"] <= 901119:
            clear_spells(row)
            row.update(ItemLevel="125", Flags="524288", maxcount="0", MaxDurability="0")
            static = {901116: (38, 40), 901117: (45, 29), 901118: (45, 26), 901119: (7, 40)}
            stats(row, [static[item["id"]]])
            row["spellid_1"] = str({901116: 901300, 901117: 901302, 901118: 901305, 901119: 901307}[item["id"]])
            row["spelltrigger_1"] = "0" if item["id"] == 901119 else "1"
            if item["id"] == 901119:
                row.update(spellcooldown_1="120000", spellcategory_1="1141", spellcategorycooldown_1="20000")
        assert int(row["RequiredLevel"]) == 70 and int(row["bonding"]) == 1
        assert int(row["DisenchantID"]) == 67 and int(row["RequiredDisenchantSkill"]) == 300
        assert int(row["MaxDurability"]) > 0 or int(row["InventoryType"]) in (2, 11, 12)
        items.append(row)

        if item["appearance"]:
            display = dict(donors[item["appearance"]]["display"])
            if not item.get("armor_set") or item["id"] < 901120:
                texture = "DP_Siege_" + str(item["id"])
                for i in range(2):
                    if display[f"ModelName[{i}]"]:
                        display[f"ModelTexture[{i}]"] = texture
            # The left mail shoulder contains a second hard-coded copy of its diffuse.
            if item["id"] == 901104:
                display["ModelName[0]"] = "dp_siege_901104_l.mdx"
        else:
            display = dict(tables["ItemDisplayInfo"].rows[int(references[item["reference"]]["displayid"])])
        display["ID"] = item["id"]
        display.update(overrides.get(str(item["id"]), {}))
        if 901116 <= item["id"] <= 901119:
            display["InventoryIcon[0]"] = "INV_DP_Siege_" + str(item["id"])
            icon = {k: ("" if kind == "string" else 0) for k, kind, _ in tables["SpellIcon"].fields}
            icon.update(ID=item["id"], TextureFilename="Interface\\Icons\\" + display["InventoryIcon[0]"])
            add("SpellIcon", icon)
        add("ItemDisplayInfo", display)
        add("Item", {"ID": item["id"], "ClassID": int(row["class"]), "SubclassID": int(row["subclass"]),
                     "Sound_Override_Subclassid": int(row["SoundOverrideSubclass"]),
                     "Material": int(row["Material"]), "DisplayInfoID": item["id"],
                     "InventoryType": int(row["InventoryType"]), "SheatheType": int(row["sheath"])})

    def spell(entry, name, icon, description, aura="", duration=21, school=1, passive=False):
        row = {key: ("" if kind == "string" else 0) for key, kind, _ in tables["Spell"].fields}
        row.update(ID=entry, CastingTimeIndex=1, DurationIndex=duration, RangeIndex=1,
                   EquippedItemClass=-1, ProcChance=100, BaseLevel=70, SpellLevel=70,
                   SpellIconID=icon, SchoolMask=school, Attributes=192 if passive else 0)
        for field, value in (("Name_Lang", name), ("Description_Lang", description),
                             ("AuraDescription_Lang", aura)):
            row[field + "[0]"] = value
            row[field + "_Mask"] = 0xFF01FE
        for i in range(3):
            row[f"EffectChainAmplitude[{i}]"] = 1.0
        return row

    def effect(row, index, aura, amount=0, target=1, misc=0, trigger=0, effect_id=6):
        for key, value in {"Effect": effect_id, "EffectDieSides": 1, "EffectBasePoints": amount - 1,
                           "EffectAura": aura, "ImplicitTargetA": target, "EffectMiscValue": misc,
                           "EffectTriggerSpell": trigger, "EffectMultipleValue": 1.0}.items():
            row[f"{key}[{index}]"] = value

    row = spell(901300, "Severed Chain of Command", 901116,
                "Your melee and ranged attacks have a chance to grant 192 attack power "
                "and 48 melee and ranged haste rating for 10 sec.",
                passive=True)
    row["ProcTypeMask"], row["ProcChance"] = 0x154, 10
    effect(row, 0, 42, trigger=901301)
    add("Spell", row)
    row = spell(901301, "Command Unbound", 901116,
                "Increases melee and ranged attack power by 192 and melee and ranged haste rating by 48 for 10 sec.",
                "Attack power increased by 192. Melee and ranged haste rating increased by 48.", duration=1)
    effect(row, 0, 99, 192)
    effect(row, 1, 124, 192)
    effect(row, 2, 189, 48, misc=393216)
    row["SpellVisualID[0]"] = 4345
    add("Spell", row)
    row = spell(901302, "Heart of the Boundless Breach", 901117,
                "Your damaging spell critical strikes gather Breach Charges. At 3 charges, release "
                "550 Shadow damage into your target. Charges last 20 sec.",
                passive=True)
    effect(row, 0, 42, 3, trigger=901304)
    row["ProcTypeMask"] = 0x11000
    add("Spell", row)
    row = spell(901303, "Breach Charge", 901117, "The third charge releases 550 Shadow damage.",
                "Breach energy gathering. The third charge discharges into your target.", duration=18)
    effect(row, 0, 4)
    row["CumulativeAura"] = 3
    add("Spell", row)
    row = spell(901304, "Breach Discharge", 901117, "Deals 550 Shadow damage.", duration=0, school=32)
    effect(row, 0, 0, 550, target=6, effect_id=2)
    row.update(RangeIndex=36, DefenseType=1, AttributesExB=0x20000000, AttributesExC=0x20000000)
    row["SpellVisualID[0]"] = tables["Spell"].rows[31618]["SpellVisualID[0]"]
    add("Spell", row)
    row = spell(901305, "Last Light of the Expedition", 901118,
                "Your direct heals shield an ally who remains below 50% health, "
                "absorbing 900 damage for 15 sec.", passive=True)
    effect(row, 0, 42, trigger=901306)
    row["ProcTypeMask"] = 0x4400
    add("Spell", row)
    row = spell(901306, "Expedition's Last Light", 901118,
                "Absorbs 900 damage for 15 sec.", "Absorbs up to 900 damage.", duration=8, school=2)
    effect(row, 0, 69, 900, target=21, misc=127)
    row.update(RangeIndex=36, AttributesExB=0x20000000)
    row["SpellVisualID[0]"] = 1726
    add("Spell", row)
    row = spell(901307, "Bulwark's Dying Ember", 901119,
                "Absorbs 1800 damage and increases armor by 1100 for 10 sec.",
                "Absorbs up to 1800 damage. Armor increased by 1100.", duration=1, school=2)
    effect(row, 0, 69, 1800, misc=127)
    effect(row, 1, 22, 1100, misc=1)
    row.update(RecoveryTime=120000, Category=1141, CategoryRecoveryTime=20000)
    row["SpellVisualID[0]"] = 1726
    add("Spell", row)

    dbc_out = root / "Payload/dbc"
    dbc_out.mkdir(parents=True, exist_ok=True)
    report = {}
    for name, table in tables.items():
        table.verify_preserved()
        encoded = table.encode()
        check = DBC(name, encoded)
        assert all(check.rows[r["ID"]] == r for r in owned[name])
        (dbc_out / (name + ".dbc")).write_bytes(encoded)
        report[name] = {"before": sha(table.original), "after": sha(encoded),
                        "owned_ids": [r["ID"] for r in owned[name]],
                        "preserved_records": len(table.original_records)}
    (root / "dbc-owned-rows.json").write_text(json.dumps(owned, indent=2) + "\n")
    (root / "dbc-build-proof.json").write_text(json.dumps(report, indent=2) + "\n")
    (root / "loot-items.json").write_text(json.dumps(items, indent=2) + "\n")

    def quote(value):
        if value is None:
            return "NULL"
        return "'" + str(value).replace("\\", "\\\\").replace("'", "''") + "'"

    sql = [f"-- Dark Portal: {len(items)} level-70 epics using captured Karazhan/Gruul/Magtheridon stat budgets.",
           "-- Requires matching Item, ItemDisplayInfo, Spell and SpellIcon DBC payloads.",
           "-- Existing item IDs, saved inventories, currencies and raid lockouts are preserved.",
           "DELETE FROM `item_template` WHERE `entry` BETWEEN 901100 AND 901148;"]
    columns = list(items[0])
    sql.append("INSERT INTO `item_template` (\n    " + ",\n    ".join("`" + c + "`" for c in columns) +
               "\n) VALUES")
    values = []
    for item in items:
        values.append("-- " + item["name"] + "\n(\n    " +
                      ",\n    ".join(quote(item[c]) for c in columns) + "\n)")
    sql.append(",\n".join(values) + ";")
    sql += ["\n-- Three equipment rolls per boss; Vorath guarantees weapon/shield, armor and trinket.",
            "DELETE FROM `creature_loot_template` WHERE `Entry` IN (68001, 68002, 68003) AND `Item` <> 29434;",
            "INSERT INTO `creature_loot_template`",
            "(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,",
            " `MinCount`, `MaxCount`, `Comment`) VALUES"]
    loot = []
    for item in design:
        loot.append(f"({item['boss']}, {item['id']}, 0, 0, 0, 1, {item['loot_group']}, 1, 1, {quote(item['name'])})")
    sql.append(",\n".join(loot) + ";")
    sql += ["\nDELETE FROM `spell_script_names` WHERE `spell_id` IN (901300, 901302, 901305);",
            "INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES",
            "(901300, 'spell_dark_portal_chain_command'),",
            "(901302, 'spell_dark_portal_breach_heart'),",
            "(901305, 'spell_dark_portal_last_light');",
            "\nDELETE FROM `spell_proc` WHERE `SpellId` IN (901300, 901302, 901305);",
            "INSERT INTO `spell_proc`",
            "(`SpellId`, `SchoolMask`, `SpellFamilyName`, `SpellFamilyMask0`, `SpellFamilyMask1`, `SpellFamilyMask2`,",
            " `ProcFlags`, `SpellTypeMask`, `SpellPhaseMask`, `HitMask`, `AttributesMask`, `DisableEffectsMask`,",
            " `ProcsPerMinute`, `Chance`, `Cooldown`, `Charges`) VALUES",
            "(901300, 0, 0, 0, 0, 0, 340, 1, 2, 3, 256, 0, 0, 10, 45000, 0),",
            "(901302, 126, 0, 0, 0, 0, 69632, 1, 2, 2, 256, 0, 0, 100, 2500, 0),",
            "(901305, 0, 0, 0, 0, 0, 17408, 2, 2, 3, 256, 0, 0, 100, 45000, 0);",
            "\nDELETE FROM `spell_bonus_data` WHERE `entry` IN (901304, 901306, 901307);",
            "INSERT INTO `spell_bonus_data`",
            "(`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES",
            "(901304, 0, 0, 0, 0, 'Dark Portal - fixed Breach Discharge'),",
            "(901306, 0, 0, 0, 0, 'Dark Portal - fixed Last Light absorb'),",
            "(901307, 0, 0, 0, 0, 'Dark Portal - fixed Bulwark absorb');"]
    args.sql.write_text("\n".join(sql) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
