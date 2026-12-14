"""Author narrowly scoped raid challenge rewards from the deployed TBC item budgets."""
from pathlib import Path
import argparse
import copy
import json
import math
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Raid_Challenge_Rewards_20261011")
BASE = "0673659259dc6e324933fa065d6b9f6495f8853f"
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261011180000_raid_challenge_rewards_zz_custom.sql"
CPP = [Path("src/server/scripts/Custom") / p for p in (
    "DarkPortalSiege.h", "dark_portal_siege.cpp", "WellOfEternity/boss_fta_mannoroth.cpp")]
IDS = tuple(range(901170, 901174)) + tuple(range(902170, 902174))
ROLES = (
    (30059, "AP damage", "Chain of the Unbroken Line"),
    (28530, "Caster damage", "Pendant of the Sealed Rift"),
    (32370, "Healer", "Light of the Last Watch"),
    (32362, "Tank", "Gorget of the Last Defender"),
)


def snapshot(cursor):
    result = {}
    for table, where in (
        ("item_template", "entry IN (" + ",".join(map(str, IDS)) + ")"),
        ("creature_loot_template", "Entry IN (68003,68103)"),
        ("achievement_reward", "ID BETWEEN 60100 AND 60107"),
    ):
        cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def localized(row, key, text):
    for i in range(16):
        row[f"{key}[{i}]"] = text if i == 0 else ""
    row[key + "_Mask"] = 16712190


def sql_insert(table, rows):
    columns = list(rows[0])
    literal = common.shared.sql_literal
    wrap = common.shared.sql_list
    return "INSERT INTO `" + table + "` (\n" + wrap(["`" + c + "`" for c in columns]) + ") VALUES\n" + \
        ",\n".join("(\n" + wrap([literal(r[c]) for c in columns]) + ")" for r in rows) + ";\n"


def statements():
    import re
    source = re.sub(r"(?m)^\s*--.*$", "", SQL.read_text(encoding="utf-8"))
    return [s.strip() for s in source.split(";") if s.strip() and
            s.strip() not in ("START TRANSACTION", "COMMIT")]


def author():
    with common.connect() as connection, connection.cursor() as cursor:
        before = snapshot(cursor)
        assert not before["item_template"], "New item IDs are already allocated"
        assert {r["ID"] for r in before["achievement_reward"]} == {60103, 60104}
        cursor.execute("SELECT * FROM item_template WHERE entry IN (30059,28530,32370,32362)")
        donors = {r["entry"]: r for r in cursor.fetchall()}
        cursor.execute("SELECT * FROM disenchant_loot_template WHERE Entry=67")
        assert cursor.fetchall(), "Missing native epic disenchant loot"
    common.save(ROOT / "Before_SQL.json", before)
    items, loot, budgets, dbc_items = [], [], [], []
    item_dbc = common.DBC("Item", (common.SERVERS["dinklepack"] / "Data/dbc/Item.dbc").read_bytes())
    for level, ilvl, first, boss in ((70, 136, 901170, 68003), (60, 105, 902170, 68103)):
        assert max(r["GroupId"] for r in before["creature_loot_template"] if r["Entry"] == boss) < 4
        for offset, (donor, role, name) in enumerate(ROLES):
            original = donors[donor]
            identity = first + offset
            assert identity not in item_dbc.rows
            item = dict(original)
            item.update(entry=identity, name=name, Quality=4, ItemLevel=ilvl, RequiredLevel=level,
                        bonding=1, Flags=0, FlagsExtra=0, flagsCustom=0, AllowableClass=-1, AllowableRace=-1,
                        RequiredDisenchantSkill=300, DisenchantID=67, maxcount=0, stackable=1,
                        itemset=0, ItemLimitCategory=0, description="", ScriptName="", VerifiedBuild=12340)
            factor = (ilvl / original["ItemLevel"]) ** 1.5
            for slot in range(1, 11):
                item[f"stat_value{slot}"] = math.floor(original[f"stat_value{slot}"] * factor)
            for slot in range(1, 6):
                assert item[f"spellid_{slot}"] == 0
            for slot in range(1, 4):
                assert item[f"socketColor_{slot}"] == 0
            assert item["InventoryType"] == 2 and item["class"] == 4
            item["SellPrice"] = math.floor(original["SellPrice"] * ilvl / original["ItemLevel"])
            item["BuyPrice"] = 4 * item["SellPrice"]
            items.append(item)
            dbc_items.append(dict(item_dbc.rows[donor], ID=identity))
            budgets.append(dict(id=identity, name=name, role=role, level=level, item_level=ilvl, donor=donor,
                                donor_item_level=original["ItemLevel"], factor=factor,
                                stats=[(item[f"stat_type{i}"], item[f"stat_value{i}"])
                                       for i in range(1, 11) if item[f"stat_value{i}"]]))
            loot.append(dict(Entry=boss, Item=identity, Reference=0, Chance=0.0, QuestRequired=0,
                             LootMode=2, GroupId=4, MinCount=1, MaxCount=1, Comment=name + " - Hard Mode"))
    achievements = common.DBC("Achievement", (common.SERVERS["dinklepack"] /
                                              "Data/dbc/Achievement.dbc").read_bytes())
    rows = []
    for identity in (60103, 60104):
        row = dict(achievements.rows[identity])
        localized(row, "Reward_Lang", "")
        rows.append(row)
    for identity, donor, title, description, reward in (
        (60105, 60103, "The Unbroken Line (10 player)",
         "Defeat Pit Commander Vorath in the level 60 Battle for the Dark Portal without calling either "
         "champion or losing a coalition defender during the expedition.", "Title: the Portal Warden"),
        (60106, 60104, "The Unbroken Line (25 player)",
         "Defeat Pit Commander Vorath in the level 70 Battle for the Dark Portal without calling either "
         "champion or losing a coalition defender during the expedition.", "Title: the Legionbreaker"),
        (60107, 60100, "Without the Blade",
         "Defeat Mannoroth in the Well of Eternity without using Varo'then's magical blade.", ""),
    ):
        assert identity not in achievements.rows
        row = dict(achievements.rows[donor], ID=identity, Minimum_Criteria=1, Points=20, Ui_Order=identity)
        localized(row, "Title_Lang", title)
        localized(row, "Description_Lang", description)
        localized(row, "Reward_Lang", reward)
        rows.append(row)
    rewards = [dict(r, ID=r["ID"] + 2) for r in before["achievement_reward"]]
    expected = copy.deepcopy(before)
    expected["item_template"] = sorted(items, key=repr)
    expected["creature_loot_template"] = sorted(before["creature_loot_template"] + loot, key=repr)
    expected["achievement_reward"] = sorted(rewards, key=repr)
    text = "-- One additional, equally weighted hard-mode necklace roll on Vorath's corpse.\n"
    text += "-- Existing normal loot and hard-mode achievements remain; titles require no defender casualties.\n"
    text += "-- Item/Achievement DBC records are shipped separately. No spell overrides are introduced.\n"
    text += "START TRANSACTION;\nDELETE FROM `item_template` WHERE `entry` IN (" + ",".join(map(str, IDS)) + ");\n"
    text += sql_insert("item_template", items)
    text += "DELETE FROM `creature_loot_template` WHERE `Entry` IN (68003,68103)\n    AND `Item` IN ("
    text += ",".join(map(str, IDS)) + ");\n" + sql_insert("creature_loot_template", loot)
    text += "DELETE FROM `achievement_reward` WHERE `ID` IN (60103,60104,60105,60106);\n"
    text += sql_insert("achievement_reward", rewards) + "COMMIT;\n"
    common.publisher.install_bytes(SQL, text.encode("utf-8"))
    common.save(ROOT / "Expected_SQL.json", expected)
    common.save(ROOT / "Owned_DBC_Rows.json", dict(Achievement=rows, Item=dbc_items))
    common.save(ROOT / "Necklaces.json", budgets)
    common.save(ROOT / "Bonus_Loot.json", loot)
    common.save(ROOT / "Items.json", items)
    print("Authored eight epic necklaces, two title challenges and the swordless achievement", flush=True)


def dbc_patch(label, kind, name, raw, target):
    table = common.DBC(name, raw)
    before = common.DBC(name, raw)
    changes = common.load(ROOT / "Owned_DBC_Rows.json")[name]
    for row in changes:
        identity = row["ID"]
        if name == "Achievement" and identity in (60103, 60104):
            # Preserve every local field except the former title reward text.
            replacement = dict(table.rows[identity])
            localized(replacement, "Reward_Lang", "")
            table.put(replacement)
        else:
            assert identity not in table.rows or table.rows[identity] == row, (label, name, identity, "collision")
            table.put(row)
    owned_ids = {r["ID"] for r in changes}
    assert all(table.records[i] == r for i, r in before.records.items() if i not in owned_ids)
    output = table.encode()
    check = common.DBC(name, output)
    ids = {r["ID"] for r in changes}
    assert all(check.rows[i] == r for i, r in before.rows.items() if i not in ids)
    assert bytes(check.strings).startswith(bytes(before.strings))
    source = ROOT / "DBCs" / (name + "_" + common.sha(output) + ".dbc")
    common.publisher.install_bytes(source, output)
    common.publisher.install_bytes(ROOT / "Before/DBCs" / (name + "_" + common.sha(raw) + ".dbc"), raw)
    return dict(label=label, kind=kind, table=name, member="DBFilesClient\\" + name + ".dbc",
                path=str(source), target=str(target), before_sha256=common.sha(raw), sha256=common.sha(output))


def prepare_dbcs():
    plan = []
    protected = []
    with common.lease("client-archive-write"), common.lease("server-dbc-write"):
        for label, root in common.CLIENTS.items():
            with common.Effective(root) as reader:
                for name in ("Achievement", "Item"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    raw, archive = reader.read(member)
                    assert Path(archive).name.lower() == "patch-i.mpq", (label, archive)
                    plan.append(dbc_patch(label, "client", name, raw, root / "Data/Patch-I.mpq"))
                for name in ("Achievement_Criteria", "CharTitles", "Spell", "CreatureDisplayInfo"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    protected.append(dict(label=label, member=member, sha256=common.sha(reader.read(member)[0])))
        for label, root in common.SERVERS.items():
            for name in ("Achievement", "Item"):
                target = root / "Data/dbc" / (name + ".dbc")
                plan.append(dbc_patch(label, "server", name, target.read_bytes(), target))
    common.save(ROOT / "DBC_Plan.json", plan)
    common.save(ROOT / "Protected.json", protected)
    print("Staged Item/Achievement DBC merges for all three clients and three servers", flush=True)


def atlasloot():
    sys.path.insert(0, str(REPO / "apps/well-of-eternity-loot"))
    addon = common.module("challenge_atlasloot", REPO / "apps/well-of-eternity-loot/atlasloot.py")
    addon.prepare(common.load(ROOT / "Bonus_Loot.json"), common.load(ROOT / "Items.json"))
    addon.verify()
    common.copy(addon.ROOT / "Verification/AtlasLoot.json", ROOT / "Verification/AtlasLoot.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("author", "dbcs", "atlasloot"))
    {"author": author, "dbcs": prepare_dbcs, "atlasloot": atlasloot}[parser.parse_args().mode]()
