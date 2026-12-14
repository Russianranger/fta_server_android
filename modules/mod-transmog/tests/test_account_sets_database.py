"""Exercise the migration and real prepared SQL on a disposable local MySQL server.

Requires an isolated --port with an empty root password. Never target production.
The fixture database is deliberately retained for inspection.
"""
import argparse
import ast
from pathlib import Path
import re
import subprocess
import uuid

parser = argparse.ArgumentParser()
parser.add_argument("--mysql", required=True)
parser.add_argument("--port", required=True, type=int)
args = parser.parse_args()
if args.port == 3306:
    raise SystemExit("Use a disposable MySQL fixture on a non-production port.")

root = Path(__file__).resolve().parents[3]
source = (root / "src/server/database/Database/Implementation/CharacterDatabase.cpp").read_text()
migration = (root / "data/sql/updates/pending_db_characters/"
             "rev_1789879200_account_transmog_sets_zz_custom.sql").read_text()
database = "codex_transmog_sets_" + uuid.uuid4().hex[:12]


def query(sql, expected_success=True, use_database=True):
    command = [args.mysql, "--no-defaults", "--protocol=TCP", "--host=127.0.0.1",
               f"--port={args.port}", "--user=root", "--batch", "--skip-column-names",
               "--default-character-set=utf8mb4"]
    if use_database:
        command.append(database)
    result = subprocess.run(command, input=sql, text=True, encoding="utf-8", capture_output=True)
    assert (result.returncode == 0) == expected_success, result.stderr
    return result.stdout.strip()


def literal(value):
    if isinstance(value, int):
        return str(value)
    return "CONVERT(0x" + value.encode("utf-8").hex() + " USING utf8mb4)"


def prepared(name, values):
    match = re.search(r"PrepareStatement\(" + name + r",\s*((?:\"[^\"]*\"\s*)+),", source)
    assert match, name
    statement = "".join(ast.literal_eval(part) for part in re.findall(r'"[^\"]*"', match[1]))
    variables = ["@value" + str(index) for index in range(len(values))]
    assignments = ";".join("SET " + key + "=" + literal(value) for key, value in zip(variables, values))
    return ("SET @sql=" + literal(statement) + ";PREPARE operation FROM @sql;" + assignments
            + ";EXECUTE operation USING " + ",".join(variables) + ";DEALLOCATE PREPARE operation;")


query("CREATE DATABASE " + database + " CHARACTER SET utf8mb4;", use_database=False)
query(migration)
query(migration)  # Re-running an update must preserve existing tables.
data = "0,103,-1,-1,-1,-1,-1,-1,-1,-1,-1,216,117,-1,2673,0"
name = "Náin's raid 100%"
query(prepared("CHAR_INS_ACCOUNT_TRANSMOG_SET", [name, data, 100, 1]))
query(prepared("CHAR_INS_ACCOUNT_TRANSMOG_SET", [name, data, 200, 1]))
query(migration)
assert query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [100])) == f"1\t{name}\t{data}"
assert query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [300])) == ""
query(prepared("CHAR_INS_ACCOUNT_TRANSMOG_SET", [name, data, 100, 2]), expected_success=False)
query(prepared("CHAR_RENAME_ACCOUNT_TRANSMOG_SET", ["Renamed", 100, 1]))
assert "Renamed" in query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [100]))
assert name in query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [200]))
changed = data.replace("2673", "3789")
for set_id in range(1, 51):
    query(prepared("CHAR_INS_ACCOUNT_TRANSMOG_SET", [f"Set {set_id:02d}", data, 300, set_id]))
rows = query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [300])).splitlines()
assert len(rows) == 50 and rows[-1] == f"50\tSet 50\t{data}"
query(prepared("CHAR_UPD_ACCOUNT_TRANSMOG_SET", ["Last outfit", data, 300, 50]))
query(prepared("CHAR_RENAME_ACCOUNT_TRANSMOG_SET", ["Last renamed", 300, 50]))
assert f"50\tLast renamed\t{data}" in query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [300]))
query(prepared("CHAR_DEL_ACCOUNT_TRANSMOG_SET", [300, 50]))
assert len(query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [300])).splitlines()) == 49
query(prepared("CHAR_INS_ACCOUNT_TRANSMOG_SET", ["Reused slot", data, 300, 50]))
assert len(query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [300])).splitlines()) == 50
query(prepared("CHAR_UPD_ACCOUNT_TRANSMOG_SET", ["Updated", changed, 100, 1]))
assert changed in query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [100]))
# A failed transaction must roll back even an earlier valid update.
query("START TRANSACTION;" + prepared("CHAR_RENAME_ACCOUNT_TRANSMOG_SET", ["Wrong", 100, 1])
      + prepared("CHAR_INS_ACCOUNT_TRANSMOG_SET", ["Wrong", data, 100, 2]) + "COMMIT;",
      expected_success=False)
assert "Updated" in query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [100]))
query(prepared("CHAR_DEL_ACCOUNT_TRANSMOG_SET", [100, 1]))
assert query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [100])) == ""
assert name in query(prepared("CHAR_SEL_ACCOUNT_TRANSMOG_SETS", [200]))
print("PASS: 50 saved sets and slot-50 CRUD, idempotent migration, actual prepared SQL, account isolation, Unicode/quotes, "
      "duplicate-name rejection and transaction rollback")
