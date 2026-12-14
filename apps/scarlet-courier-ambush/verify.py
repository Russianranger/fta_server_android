"""Check the Courier migration against a temporary copy of the live SmartAI table."""
from pathlib import Path
import ast
import hashlib
import json
import re
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Scarlet_Courier_Ambush_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Scarlet_Courier_Ambush_20261009")
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261010024500_scarlet_courier_ambush_zz_custom.sql"
OWNED = "(entryorguid=29076 AND source_type=0) OR (entryorguid IN (2907600,2907601) AND source_type=9)"
PROTECTED = {
    "quest_template": "ID=12754",
    "quest_template_addon": "ID=12754",
    "creature_template": "entry=29076",
    "creature_template_addon": "entry=29076",
    "creature": "id=29076",
    "creature_text": "CreatureID=29076",
    "creature_loot_template": "Entry=29076",
    "gameobject_template": "entry=191144",
    "item_template": "entry IN (39645,39646,39647)",
    "conditions": "SourceEntry IN (29076,2907600,2907601,191144,12754,39645,53061,53063)",
    "spell_dbc": "ID IN (53061,53063)",
}


def row_hash(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()


def smart(cursor, table="smart_scripts"):
    cursor.execute(f"SELECT * FROM `{table}` WHERE {OWNED} ORDER BY entryorguid,source_type,id")
    owned = list(cursor.fetchall())
    cursor.execute(f"SELECT * FROM `{table}` WHERE NOT ({OWNED}) ORDER BY entryorguid,source_type,id")
    other = list(cursor.fetchall())
    return dict(owned=owned, other_count=len(other), other_sha256=row_hash(other))


def snapshot(cursor):
    result = smart(cursor)
    for table, where in PROTECTED.items():
        cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
        result[table] = sorted(list(cursor.fetchall()), key=repr)
    return result


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", SQL.read_text())
    return [s.strip() for s in text.split(";") if s.strip()]


def lint():
    tree = ast.parse((REPO / "apps/codestyle/codestyle-sql.py").read_text())
    tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
    scope = {}
    exec(compile(tree, "codestyle-sql.py", "exec"), scope)
    scope.update(error_handler=False, results={})
    with SQL.open() as stream:
        for name in ("multiple_blank_lines_check", "trailing_whitespace_check", "sql_check",
                     "insert_delete_safety_check", "semicolon_check", "backtick_check", "non_innodb_engine_check"):
            scope[name](stream, str(SQL))
    assert not scope["error_handler"]
    assert max(map(len, SQL.read_text().splitlines())) <= 120


def prepare():
    lint()
    before = common.load(ROOT / "Protected_Before.json")
    with common.connect() as conn, conn.cursor() as cur:
        assert snapshot(cur) == before, "Live Courier behavior differs from the original baseline"
        cur.execute("CREATE TEMPORARY TABLE `_courier_check` LIKE smart_scripts")
        cur.execute("INSERT INTO `_courier_check` SELECT * FROM smart_scripts")
        for _ in range(2):
            for statement in statements():
                cur.execute(statement.replace("`smart_scripts`", "`_courier_check`"))
            assert before | smart(cur, "_courier_check") == before
        assert snapshot(cur) == before
    common.save(ROOT / "Verification/Restoration_Checks.json", dict(passed=True,
        sql_sha256=common.digest(SQL), actual_sql_runs=2, original_smart_rows=len(before["owned"]),
        unchanged_smart_rows=before["other_count"], protected_tables=list(PROTECTED),
        live_database_unchanged=True, in_game_verified=False))
    print("Original Courier behavior verified; retained SQL leaves every row unchanged on both runs")


if __name__ == "__main__":
    prepare()
