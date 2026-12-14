"""Read-only expansion recipe/vendor/ID inspection; credentials are never printed."""

import argparse
import json
from pathlib import Path
import re

import pymysql

from build_client_data import DBC


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--dbc-dir", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    match = re.search(r'^WorldDatabaseInfo\s*=\s*"([^"]+)"',
                      args.config.read_text(encoding="utf-8-sig"), re.M)
    host, port, user, password, database = match.group(1).split(";")
    connection = pymysql.connect(host=host, port=int(port), user=user, password=password, database=database)
    queries = {
        "legacy_item_timers": "SELECT entry,spellid_1,spellcooldown_1,spellcategorycooldown_1 "
                              "FROM item_template WHERE entry=109076",
        "item_collisions": "SELECT entry,name FROM item_template WHERE entry BETWEEN 981310 AND 981315",
        "spell_collisions": "SELECT Id FROM spell_dbc WHERE Id BETWEEN 126420 AND 126426",
        "materials": "SELECT entry,name,class,subclass,displayid,ItemLevel,RequiredSkill,RequiredSkillRank "
                     "FROM item_template WHERE entry IN (12359,12360,12365,14048,8170,16000,16006,23783,"
                     "23784,23785,23445,23446,21840,23793,22451,36913,36916,38425,41510,41163,36860,"
                     "35622,39681,39682,39690)",
        "vendors": "SELECT entry,name,subname,npcflag FROM creature_template WHERE name IN "
                   "('Xizzer Fizzbolt','Viggz Shinesparked','Bryan Landers','Didi the Wrench',"
                   "'Sovik','Gearcutter Cogspinner','Lebowski','Mixie Farshot','Cogniferous')",
        "recipe_templates": "SELECT entry,name,displayid,class,subclass,RequiredSkill,RequiredSkillRank,"
                            "spellid_1,spelltrigger_1,spellcharges_1,spellid_2,spelltrigger_2,spellcharges_2 "
                            "FROM item_template WHERE entry IN (16050,23803,23802,44918,44502,44503,18235)",
        "vendor_schema": "SHOW COLUMNS FROM npc_vendor",
        "binding_collisions": "SELECT spell_id,ScriptName FROM spell_script_names "
                              "WHERE spell_id BETWEEN 126420 AND 126426",
    }
    report = {}
    with connection:
        with connection.cursor() as cursor:
            for name, query in queries.items():
                cursor.execute(query)
                report[name] = cursor.fetchall()
    fields = {"Spell": 234, "Item": 8, "ItemDisplayInfo": 25, "SkillLineAbility": 14,
              "SpellVisual": 32, "SpellVisualKit": 38, "SpellVisualEffectName": 7,
              "SpellVisualKitModelAttach": 10, "SpellIcon": 2}
    report["dbc"] = {}
    for name, count in fields.items():
        table = DBC(args.dbc_dir / (name + ".dbc"), count)
        ids = range(126420, 126427) if name == "Spell" else range(981310, 981316) if name == "Item" \
            else range(981301, 981310)
        report["dbc"][name] = {"occupied_proposed_ids": [value for value in ids if value in table.rows]}
        if name == "Spell":
            report["dbc"][name]["donors"] = {value: table.rows[value] for value in
                (126389, 126408, 19791, 30306, 56464, 10008, 20222, 61471) if value in table.rows}
        if name == "SkillLineAbility":
            report["dbc"][name]["engineering_donors"] = [row for row in table.rows.values()
                if row[2] in (19791, 30306, 56464)]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: values for name, values in report.items() if name != "dbc"}, indent=2))
    print(json.dumps({"dbc_collisions": {name: values["occupied_proposed_ids"]
                                        for name, values in report["dbc"].items()}}))


if __name__ == "__main__":
    main()
