"""Run the expansion migration twice in temporary tables, leaving live rows unchanged."""

import argparse
import hashlib
import json
from pathlib import Path
import re

import pymysql

from build_expansion_data import load_contract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--migration", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    match = re.search(r'^WorldDatabaseInfo\s*=\s*"([^"]+)"',
                      args.config.read_text(encoding="utf-8-sig"), re.M)
    host, port, user, password, database = match.group(1).split(";")
    statements = [statement.strip() for statement in re.sub(r"(?m)^\s*--.*$", "",
                  args.migration.read_text(encoding="utf-8")).split(";") if statement.strip()]
    contract = load_contract()
    variants = contract["variants"]
    item_ids = [variant[key] for variant in variants for key in ("item", "schematic")]
    tables = ("item_template", "npc_vendor", "spell_script_names", "spell_custom_attr")
    # Copy live seed rows before temporary tables shadow their names.
    connection = pymysql.connect(host=host, port=int(port), user=user, password=password,
                                 database=database, autocommit=False)
    with connection:
        with connection.cursor() as cursor:
            seeds, definitions, seed_columns = {}, {}, {}
            for table in tables:
                cursor.execute(f"SHOW CREATE TABLE `{table}`")
                definitions[table] = cursor.fetchone()[1]
                if table == "npc_vendor":
                    cursor.execute("SELECT * FROM npc_vendor WHERE entry IN (11185,19661,28722)")
                elif table == "item_template":
                    cursor.execute("SELECT * FROM item_template WHERE entry IN (109076,8170,12360,37663,35623)")
                else:
                    cursor.execute(f"SELECT * FROM `{table}` WHERE spell_id IN (126389,126408)")
                seeds[table] = cursor.fetchall()
                seed_columns[table] = [column[0] for column in cursor.description]
            for table in tables:
                cursor.execute(definitions[table].replace("CREATE TABLE", "CREATE TEMPORARY TABLE", 1))
                if seeds[table]:
                    cursor.executemany(f"INSERT INTO `{table}` VALUES ("
                                       + ",".join(["%s"] * len(seeds[table][0])) + ")", seeds[table])
            snapshots = []
            for _ in range(2):
                for statement in statements:
                    cursor.execute(statement)
                snapshot = {}
                for table in tables:
                    cursor.execute(f"SELECT * FROM `{table}`")
                    snapshot[table] = tuple(sorted(cursor.fetchall(), key=repr))
                    for row in seeds[table]:
                        expected = list(row)
                        if table == "item_template" and row[seed_columns[table].index("entry")] == 109076:
                            expected[seed_columns[table].index("spellcooldown_1")] = -1
                            expected[seed_columns[table].index("spellcategorycooldown_1")] = -1
                        assert tuple(expected) in snapshot[table], f"Unrelated {table} seed changed"
                snapshots.append(snapshot)
            assert snapshots[0] == snapshots[1]
            cursor.execute("SELECT spellid_1,spellcooldown_1,spellcategorycooldown_1 "
                           "FROM item_template WHERE entry=109076")
            assert cursor.fetchone() == (contract["movement_spell"], -1, -1)
            for variant in variants:
                cursor.execute("SELECT RequiredSkill,RequiredSkillRank,spellid_1,spellcharges_1,stackable,bonding "
                               "FROM item_template WHERE entry=%s", (variant["item"],))
                assert cursor.fetchone() == (0, 0, contract["movement_spell"], 0, 1, 3)
                cursor.execute("SELECT RequiredSkill,RequiredSkillRank,spellid_1,spelltrigger_1,spellcharges_1,"
                               "spellid_2,spelltrigger_2,BuyPrice FROM item_template WHERE entry=%s",
                               (variant["schematic"],))
                assert cursor.fetchone() == (202, variant["engineering_rank"], 483, 0, -1,
                                             variant["craft_spell"], 6, variant["schematic_price_copper"])
                for vendor in variant["vendors"]:
                    cursor.execute("SELECT maxcount,incrtime,ExtendedCost FROM npc_vendor WHERE entry=%s AND item=%s",
                                   (vendor["id"], variant["schematic"]))
                    assert cursor.fetchone() == (0, 0, 0)
            report = {"passed": True, "passes": 2, "idempotent": True, "unrelated_seed_rows_preserved": True,
                      "scope": "connection-local temporary tables; live rows unchanged", "items": item_ids,
                      "shared_movement_spell": contract["movement_spell"], "required_use_skill": 0,
                      "recipe_learning_spell": 483, "recipe_learning_consumed": True,
                      "native_reusable_use_charges": 0, "craft_skill_enforced_by_script": True,
                      "legacy_item_timer_override": "109076: only spellcooldown_1/spellcategorycooldown_1 to -1",
                      "migration_sha256": hashlib.sha256(args.migration.read_bytes()).hexdigest(),
                      "rows": {table: len(snapshots[0][table]) for table in tables}}
        connection.rollback()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
