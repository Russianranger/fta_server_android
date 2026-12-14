"""Generate ilvl-138 loot, native item displays and database-only creature tuning."""

from pathlib import Path
import sys
from woe_loot import ROOT, REPO, common
from itemization import author as itemize
from catalog import EXTRA_WEAPONS

SQL = REPO / "data/sql/updates/pending_db_world/rev_20261011010000_well_eternity_t6_zz_custom.sql"
sys.path.insert(0, str(REPO / "apps/dark-portal-60"))
sqlutil = common.module("woe_sql_util", REPO / "apps/dark-portal-60/package.py")
MELEE = {
    939001: 24.0,
    939003: 30.0,
    939004: 18.0,
    939011: 8.0,
    939013: 10.0,
    939014: 8.0,
    939015: 6.0,
    939016: 14.0,
    939026: 8.0,
}


def predicate(table):
    ids = ",".join(str(r["item"]["entry"]) for r in common.load(ROOT / "Items.json"))
    return {
        "item_template": f"`entry` IN ({ids})",
        "reference_loot_template": "`Entry` IN (939200,939201,939202)",
        "creature_template": "`entry` IN (" + ",".join(map(str, MELEE)) + ")",
        "dungeon_access_template": "`id`=201 AND `map_id`=939",
    }[table]


def prepare():
    itemize()
    data = common.load(ROOT / "Audit/Database.json")
    design = common.load(ROOT / "Items.json")
    overrides = common.load(ROOT / "Art/Display_Overrides.json")
    displays = common.load(ROOT / "Audit/ItemDisplays.json")
    donors = {r["entry"]: r for r in data["candidates"]}
    dbc = {"Item": [], "ItemDisplayInfo": []}
    loot = []
    for n, r in enumerate(design):
        i = r["item"]
        identity = i["entry"]
        donor = donors[r["appearance"]]
        if i["InventoryType"] != 12:
            display = dict(displays[str(donor["displayid"])], ID=identity, **overrides[str(identity)])
            dbc["ItemDisplayInfo"].append(display)
        dbc["Item"].append(
            dict(
                ID=identity,
                ClassID=i["class"],
                SubclassID=i["subclass"],
                Sound_Override_Subclassid=i["SoundOverrideSubclass"],
                Material=i["Material"],
                DisplayInfoID=i["displayid"],
                InventoryType=i["InventoryType"],
                SheatheType=i["sheath"],
            )
        )
        boss = (
            {1: 2, 3: 1, 5: 1, 20: 1, 9: 0, 10: 1, 6: 0, 7: 2, 8: 0}[i["InventoryType"]]
            if r["family"]
            else (
                0
                if identity in (939200, 939201, 939202, 939203)
                else 2 if identity in (939208, 939209, 939210, 939211) else (identity - 939340) % 3
            )
        )
        r["pool"] = 939200 + boss
        r["boss"] = ["Peroth'arn", "Queen Azshara", "Mannoroth"][boss]
        loot.append(
            dict(
                Entry=r["pool"],
                Item=identity,
                Reference=0,
                Chance=0,
                QuestRequired=0,
                LootMode=1,
                GroupId=1,
                MinCount=1,
                MaxCount=1,
                Comment=i["name"],
            )
        )
    common.save(ROOT / "Items.json", design)
    extra = []
    source = {r["entry"]: r for r in common.load(ROOT / "DarkPortal/Weapon_Rows.json")}
    for identity, appearance, reference, title, role in EXTRA_WEAPONS:
        row = dict(source[reference], entry=identity, name=title, displayid=identity)
        if identity in (564200, 564201):
            row.update(ItemLevel=151, Quality=4, RequiredLevel=70, bonding=1, AllowableClass=-1,
                       AllowableRace=-1, BuyPrice=0, DisenchantID=67, RequiredDisenchantSkill=300,
                       VerifiedBuild=12340)
        if identity == 564200:
            # Same 151 two-handed weapon DPS and a slightly smaller weighted stat budget than Cataclysm's Edge.
            for n in range(1, 11):
                row[f"stat_type{n}"] = row[f"stat_value{n}"] = 0
            for n, (kind, value) in enumerate(((4, 45), (7, 80), (12, 32), (13, 35)), 1):
                row[f"stat_type{n}"] = kind
                row[f"stat_value{n}"] = value
        extra.append(dict(item=row, appearance=appearance, appearance_name=source[appearance]["name"],
                          role=role, reference=reference, raid="Black Temple" if identity < 900000 else "Dark Portal"))
        dbc["ItemDisplayInfo"].append(dict(displays[str(source[appearance]["displayid"])], ID=identity,
                                           **overrides[str(identity)]))
        dbc["Item"].append(dict(ID=identity, ClassID=row["class"], SubclassID=row["subclass"],
                                Sound_Override_Subclassid=row["SoundOverrideSubclass"], Material=row["Material"],
                                DisplayInfoID=identity, InventoryType=row["InventoryType"], SheatheType=row["sheath"]))
    common.save(ROOT / "Extra_Items.json", extra)
    common.save(ROOT / "Owned_DBC_Rows.json", dbc)
    owned = {"item_template": [r["item"] for r in design], "reference_loot_template": loot}
    text = "-- Well of Eternity: Black Temple progression tier, ten-player ilvl-138 rewards.\n"
    text += "-- Native Item/ItemDisplayInfo DBCs supply visuals; no spell overrides are introduced.\n"
    text += "START TRANSACTION;\n"
    for table, rows in owned.items():
        columns = list(rows[0])
        where = predicate(table)
        if table == "item_template":
            where = "`entry` IN (\n" + sqlutil.wrap([str(r["entry"]) for r in rows]) + "\n)"
        text += f"DELETE FROM `{table}` WHERE {where};\n"
        text += f"INSERT INTO `{table}` (\n" + sqlutil.wrap(["`" + c + "`" for c in columns]) + "\n) VALUES\n"
        text += ",\n".join("(\n" + sqlutil.wrap([sqlutil.literal(r[c]) for c in columns]) + "\n)" for r in rows) + ";\n"
    text += "-- Preserve ten-player health, scripted damage, allied actors and Azshara magi tuning.\n"
    text += "-- Raise melee pressure through creature_template, without C++ damage multipliers.\n"
    for identity, value in MELEE.items():
        text += f"UPDATE `creature_template` SET `DamageModifier`={value} WHERE `entry`={identity};\n"
    text += "UPDATE `dungeon_access_template` SET `comment`='Well of Eternity - level 70, 10 players, IP stage 10'\n"
    text += "WHERE `id`=201 AND `map_id`=939;\nCOMMIT;\n"
    SQL.write_text(text, encoding="utf-8", newline="\n")
    common.save(ROOT / "Owned_SQL_Rows.json", owned)
    base = {(r["level"], r["class"]): r for r in common.load(ROOT / "Audit/Base_Stats.json")}
    comparison = []
    for r in data["creatures"]:
        if r["entry"] not in MELEE and r["entry"] not in (22887, 22898, 22917, 939002, 939021):
            continue
        b = base[(r["minlevel"], r["unit_class"])]
        comparison.append(
            dict(
                entry=r["entry"],
                name=r["name"],
                health=round(b["basehp" + str(r["exp"])] * r["HealthModifier"]),
                old_damage_modifier=r["DamageModifier"],
                damage_modifier=MELEE.get(r["entry"], r["DamageModifier"]),
                baseattacktime=r["BaseAttackTime"],
                unit_class=r["unit_class"],
            )
        )
    common.save(ROOT / "Encounter_Tuning.json", comparison)
    print("Authored", len(design), "items, three equal-weight pools and", len(MELEE), "melee adjustments")


if __name__ == "__main__":
    prepare()
