"""Read-only collision/schema check. Never print database credentials."""

import argparse
import json
import pathlib
import re

import pymysql


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=pathlib.Path, required=True)
    args = parser.parse_args()
    text = args.config.read_text(encoding="utf-8-sig")
    match = re.search(r'^WorldDatabaseInfo\s*=\s*"([^"]+)"', text, re.M)
    if not match:
        raise SystemExit("World database configuration not found")
    host, port, user, password, database = match.group(1).split(";")
    connection = pymysql.connect(host=host, port=int(port), user=user, password=password, database=database)
    with connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT entry,name,displayid,spellid_1 FROM item_template WHERE entry IN (109076,131811)")
            print(json.dumps({"item_collisions": cursor.fetchall()}))
            cursor.execute("SELECT Id FROM spell_dbc WHERE Id IN (126389,126408)")
            print(json.dumps({"spell_collisions": cursor.fetchall()}))
            cursor.execute("SHOW COLUMNS FROM item_template")
            print(json.dumps({"item_columns": [row[0] for row in cursor.fetchall()]}))
            cursor.execute("SHOW COLUMNS FROM spell_custom_attr")
            print(json.dumps({"custom_attr_columns": [row[0] for row in cursor.fetchall()]}))


if __name__ == "__main__":
    main()
