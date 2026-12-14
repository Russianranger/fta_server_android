"""Author and verify the separate level-60 Dark Portal expedition from installed data."""
from pathlib import Path
import json
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Dark_Portal_60_20261010")
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261010150000_dark_portal_60_zz_custom.sql"


def capture():
    queries = {
        "templates": "SELECT * FROM creature_template WHERE entry BETWEEN 68000 AND 68038",
        "models": "SELECT * FROM creature_template_model WHERE CreatureID BETWEEN 68000 AND 68038",
        "equipment": "SELECT * FROM creature_equip_template WHERE CreatureID BETWEEN 68000 AND 68038",
        "addons": "SELECT * FROM creature_template_addon WHERE entry BETWEEN 68000 AND 68038",
        "outfits": "SELECT * FROM mod_dress_npc_outfit WHERE entry BETWEEN 68000 AND 68038",
        "creatures": "SELECT * FROM creature WHERE map=901",
        "objects": "SELECT * FROM gameobject WHERE map=901",
        "spawn_addons": "SELECT * FROM creature_addon WHERE guid IN (SELECT guid FROM creature WHERE map=901)",
        "access": "SELECT * FROM dungeon_access_template WHERE map_id IN (901,902,939)",
        "instances": "SELECT * FROM instance_template WHERE map IN (901,902,939)",
        "teleports": "SELECT * FROM areatrigger_teleport WHERE target_map=901",
        "loot70": "SELECT * FROM creature_loot_template WHERE Entry BETWEEN 68001 AND 68003",
        "items70": "SELECT * FROM item_template WHERE entry BETWEEN 901100 AND 901148 OR entry=901401",
        "references95": "SELECT * FROM item_template WHERE Quality=3 AND ItemLevel BETWEEN 90 AND 100 "
                        "AND RequiredLevel BETWEEN 55 AND 64 AND class IN (2,4)",
        "references60": "SELECT * FROM item_template WHERE Quality IN (3,4) AND RequiredLevel=60 "
                        "AND ItemLevel BETWEEN 60 AND 95 AND class IN (2,4)",
        "cata_blues": "SELECT entry,name,displayid,class,subclass,InventoryType,Quality,ItemLevel "
                      "FROM item_template WHERE entry BETWEEN 55000 AND 72000 AND Quality=3 AND class IN (2,4)",
        "de_loot": "SELECT * FROM disenchant_loot_template WHERE Entry IN (46,47,48,49,50,65,66,67)",
        "allocations": "SELECT entry,name FROM creature_template WHERE entry BETWEEN 68100 AND 68199 "
                       "UNION ALL SELECT entry,name FROM item_template WHERE entry BETWEEN 902100 AND 902499",
        "achievements": "SELECT * FROM achievement_reward WHERE ID>=60000",
        "online": "SELECT guid,map FROM acore_characters.characters WHERE online=1",
    }
    report = {}
    with common.connect() as connection, connection.cursor() as cursor:
        for name, query in queries.items():
            cursor.execute(query)
            report[name] = cursor.fetchall()
    common.save(ROOT / "Audit/Database.json", report)
    dbc = common.SERVERS["dinklepack"] / "Data/dbc"
    selected = {}
    for name, predicate in {
        "Map": lambda r: 900 <= r["ID"] <= 940,
        "MapDifficulty": lambda r: r["MapID"] in (901,902,939),
        "AreaTable": lambda r: 5100 <= r["ID"] <= 5119,
        "Achievement": lambda r: r["ID"] >= 60000,
        "CharTitles": lambda r: True,
        "ItemDisplayInfo": lambda r: r["ID"] in {i["displayid"] for i in report["cata_blues"]},
        "Spell": lambda r: r["ID"] in (15284,29578,16727,31340,31618,33417,27128,6660,15607,10917,
                                        900202,900203,900204,900205,900206,900207,900208,939100,939104,901401),
    }.items():
        table = common.DBC(name, (dbc / (name + ".dbc")).read_bytes())
        selected[name] = [r for r in table.rows.values() if predicate(r)]
    common.save(ROOT / "Audit/DBC.json", selected)
    print(json.dumps({"database_counts": {k: len(v) for k,v in report.items()},
                      "dbc_counts": {k: len(v) for k,v in selected.items()},
                      "clients": {k: str(v) for k,v in common.CLIENTS.items()},
                      "maps": selected["Map"], "map_difficulty": selected["MapDifficulty"]}, indent=2))


if __name__ == "__main__":
    {"capture": capture}[sys.argv[1]]()
