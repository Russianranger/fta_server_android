"""Validate the migration twice against connection-local copies of the live schema.

Temporary tables shadow the real tables only within this connection. No live rows
are changed. Credentials are read from the server configuration and never printed.
"""

import argparse
import json
from pathlib import Path
import re

import pymysql


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--migration", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    match = re.search(r'^WorldDatabaseInfo\s*=\s*"([^"]+)"',
                      args.config.read_text(encoding="utf-8-sig"), re.M)
    if not match:
        raise SystemExit("World database configuration not found")
    host, port, user, password, database = match.group(1).split(";")
    sql = re.sub(r"(?m)^\s*--.*$", "", args.migration.read_text(encoding="utf-8"))
    statements = [statement.strip() for statement in sql.split(";") if statement.strip()]
    connection = pymysql.connect(host=host, port=int(port), user=user, password=password,
                                 database=database, autocommit=False)
    tables = ("item_template", "spell_script_names", "spell_custom_attr")
    with connection:
        with connection.cursor() as cursor:
            for table in tables:
                cursor.execute(f"SHOW CREATE TABLE `{table}`")
                definition = cursor.fetchone()[1]
                cursor.execute(definition.replace("CREATE TABLE", "CREATE TEMPORARY TABLE", 1))
            snapshots = []
            for _ in range(2):
                for statement in statements:
                    cursor.execute(statement)
                snapshot = {}
                for table in tables:
                    cursor.execute(f"SELECT * FROM `{table}` ORDER BY 1, 2")
                    snapshot[table] = cursor.fetchall()
                snapshots.append(snapshot)
            assert snapshots[0] == snapshots[1], "Migration is not idempotent"
            assert [len(snapshots[0][table]) for table in tables] == [1, 2, 2]
            cursor.execute("SELECT entry, name, spellid_1, spellcharges_1 FROM item_template")
            assert cursor.fetchall() == ((109076, "Goblin Glider", 126389, 0),)
            cursor.execute("SELECT spell_id, attributes FROM spell_custom_attr ORDER BY spell_id")
            assert cursor.fetchall() == ((126389, 16777216), (126408, 16777216))
            report = {"passed": True, "passes": 2, "idempotent": True,
                      "scope": "connection-local temporary tables; live rows unchanged",
                      "rows": {table: len(snapshots[0][table]) for table in tables}}
        connection.rollback()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
