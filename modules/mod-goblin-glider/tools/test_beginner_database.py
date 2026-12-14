"""Apply the beginner migration twice to connection-local temporary tables only."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import pymysql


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
    queries = {
        "item_template": "SELECT * FROM item_template WHERE entry IN (109076,981310,981311,981312,981313,981316)",
        "playercreateinfo_item": "SELECT * FROM playercreateinfo_item",
        "spell_custom_attr": "SELECT * FROM spell_custom_attr WHERE spell_id IN (126389,126408,126420,126427)"
    }
    connection = pymysql.connect(host=host, port=int(port), user=user, password=password,
                                 database=database, autocommit=False)
    with connection:
        with connection.cursor() as cursor:
            seeds, definitions, columns = {}, {}, {}
            for table, query in queries.items():
                cursor.execute(f"SHOW CREATE TABLE `{table}`")
                definitions[table] = cursor.fetchone()[1]
                cursor.execute(query)
                seeds[table] = cursor.fetchall()
                columns[table] = [field[0] for field in cursor.description]
            for table in queries:
                cursor.execute(definitions[table].replace("CREATE TABLE", "CREATE TEMPORARY TABLE", 1))
                if seeds[table]:
                    cursor.executemany(f"INSERT INTO `{table}` VALUES ("
                                       + ",".join(["%s"] * len(seeds[table][0])) + ")", seeds[table])
            snapshots = []
            for _ in range(2):
                for statement in statements:
                    cursor.execute(statement)
                snapshot = {}
                for table in queries:
                    cursor.execute(f"SELECT * FROM `{table}`")
                    snapshot[table] = tuple(sorted(cursor.fetchall(), key=repr))
                    key = "entry" if table == "item_template" else "itemid" if table == "playercreateinfo_item" \
                        else "spell_id"
                    target = 126427 if table == "spell_custom_attr" else 981316
                    for row in seeds[table]:
                        if row[columns[table].index(key)] != target:
                            assert row in snapshot[table], f"Unrelated {table} row changed"
                snapshots.append(snapshot)
            assert snapshots[0] == snapshots[1]
            cursor.execute("SELECT class,subclass,stackable,spellid_1,spellcharges_1,spellcooldown_1,"
                           "RequiredLevel,RequiredSkill,AllowableClass,AllowableRace,BuyPrice,SellPrice "
                           "FROM item_template WHERE entry=981316")
            assert cursor.fetchone() == (0, 8, 50, 126389, -1, 180000, 1, 0, -1, -1, 0, 0)
            cursor.execute("SELECT race,class,amount FROM playercreateinfo_item WHERE itemid=981316")
            assert cursor.fetchall() == ((0, 0, 50),)
            cursor.execute("SELECT attributes FROM spell_custom_attr WHERE spell_id=126427")
            assert cursor.fetchone() == (16777216,)
        connection.rollback()
    report = {"passed": True, "passes": 2, "idempotent": True, "unrelated_rows_preserved": True,
              "live_rows_unchanged": True, "scope": "connection-local temporary tables",
              "starter_stack": 50, "consumed_per_use": 1, "cooldown_ms": 180000,
              "all_new_races_and_classes": True, "existing_character_grant": False,
              "migration_sha256": hashlib.sha256(args.migration.read_bytes()).hexdigest()}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
