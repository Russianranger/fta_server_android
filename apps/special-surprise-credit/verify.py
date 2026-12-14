"""Verify the narrow SQL migration and reproduce the wounded-prisoner credit failure."""
from pathlib import Path
import ast
import json
import re
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common
import control_verify as fixtures

ROOT = Path(r"G:\WoW Stuff\Tools-master\Special_Surprise_Credit_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Special_Surprise_Credit_20261009")
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261009235950_special_surprise_credit_zz_custom.sql"
ENTRIES = (29032, 29061, 29065, 29067, 29068, 29070, 29071, 29072, 29073, 29074, 49355, 49356)
IDS = ",".join(map(str, ENTRIES))
FLAG = 2097152
PROTECTED = {
    "quest_template": "LogTitle='A Special Surprise'",
    "quest_template_addon": "ID IN (12739,12742,12743,12744,12745,12746,12747,12748,12749,12750,28649,28650)",
    "creature_template_model": "CreatureID IN (" + IDS + ")",
    "creature": "id IN (" + IDS + ")",
    "creature_template_addon": "entry IN (" + IDS + ")",
    "creature_addon": "guid IN (SELECT guid FROM creature WHERE id IN (" + IDS + "))",
    "creature_text": "CreatureID IN (" + IDS + ")",
    "smart_scripts": "entryorguid IN (" + IDS + ",2907400)",
    "conditions": "SourceTypeOrReferenceId=22 AND SourceEntry IN (" + IDS + ",2907400)",
    "mod_dress_npc_outfit": "entry IN (" + IDS + ")",
}


def snapshot(cursor):
    result = {}
    for table, where in PROTECTED.items():
        cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
        result[table] = sorted(list(cursor.fetchall()), key=repr)
    cursor.execute("SELECT * FROM creature_template WHERE entry IN (" + IDS + ") ORDER BY entry")
    result["templates"] = list(cursor.fetchall())
    cursor.execute("SELECT entry,flags_extra FROM creature_template ORDER BY entry")
    result["all_flags"] = list(cursor.fetchall())
    return result


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", SQL.read_text())
    return [s.strip() for s in text.split(";") if s.strip()]


def expected_flags(rows):
    return [dict(r, flags_extra=r["flags_extra"] | FLAG) if r["entry"] in ENTRIES else r for r in rows]


def verify_change(before, after):
    for table in PROTECTED:
        assert before[table] == after[table], table
    assert after["templates"] == expected_flags(before["templates"])
    assert after["all_flags"] == expected_flags(before["all_flags"])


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
    assert all(len(line) <= 120 for line in SQL.read_text().splitlines())


def native(before, after):
    paths = {
        "creature": REPO / "src/server/game/Entities/Creature/Creature.cpp",
        "data": REPO / "src/server/game/Entities/Creature/CreatureData.h",
        "rates": REPO / "src/server/scripts/Custom/Custom_NPC/MapCreatureRates_Apply.cpp",
        "unit": REPO / "src/server/game/Entities/Unit/Unit.cpp",
    }
    source = {name: path.read_text() for name, path in paths.items()}
    value = re.search(r"CREATURE_FLAG_EXTRA_NO_PLAYER_DAMAGE_REQ\s*=\s*(0x[0-9A-Fa-f]+)", source["data"])[1]
    assert int(value, 16) == FLAG
    functions = [fixtures.extract(source["creature"], signature) for signature in (
        "bool Creature::IsDamageEnoughForLootingAndReward(",
        "void Creature::ResetPlayerDamageReq(", "void Creature::LowerPlayerDamageReq(")]
    functions.append(fixtures.extract(source["rates"], "static void ResetPlayerDamageRequirementForMaxHealth("))
    template = Path(__file__).with_name("credit_fixture.cpp.in").read_text()
    rows = []
    changed = {r["entry"]: r for r in after}
    for row in before["templates"]:
        spawn = next(r for r in before["creature"] if r["id"] == row["entry"])
        assert row["AIName"] == "SmartAI" and row["RegenHealth"] == 0
        values = (row["entry"], spawn["curhealth"], row["flags_extra"], changed[row["entry"]]["flags_extra"])
        rows.append("{" + ",".join(map(str, values)) + "}")
    template = template.replace("@FLAG@", value).replace("@FUNCTIONS@", "\n\n".join(functions))
    template = template.replace("@PRISONERS@", ",".join(rows))
    # The existing kill path still requires a player/owner or tagged loot recipient before rewarding anyone.
    kill = fixtures.extract(source["unit"], "void Unit::Kill(")
    assert "if (isRewardAllowed && player && player != victim)" in kill
    assert "player->RewardPlayerAndGroupAtKill(victim, false);" in kill
    quests = before["quest_template"]
    assert len(quests) == len(ENTRIES) and {r["RequiredNpcOrGo1"] for r in quests} == set(ENTRIES)
    eredar = next(r for r in quests if r["ID"] == 12748)
    assert eredar["RequiredNpcOrGo1"] == 29072 and eredar["AllowableRaces"] & (1 << (26 - 1))
    fixtures.task.ROOT = ROOT
    result = fixtures.compile_fixture("CreditChecks", template)
    return dict(passed=True, result=result, source_hashes={str(p): common.digest(p) for p in paths.values()},
                worldserver_rebuilt=False, in_game_verified=False)


def main():
    lint()
    with common.connect() as conn, conn.cursor() as cur:
        before = snapshot(cur)
        baseline = ROOT / "Protected_Before.json"
        if baseline.exists():
            assert before == common.load(baseline), "Live data changed since preparation"
        else:
            common.save(baseline, before)
        cur.execute("CREATE TEMPORARY TABLE `_surprise_flags` AS SELECT entry,flags_extra FROM creature_template")
        for _ in range(2):
            for statement in statements():
                cur.execute(statement.replace("`creature_template`", "`_surprise_flags`"))
            cur.execute("SELECT entry,flags_extra FROM `_surprise_flags` ORDER BY entry")
            after = list(cur.fetchall())
            assert after == expected_flags(before["all_flags"])
        assert snapshot(cur) == before
    result = native(before, after)
    common.save(ROOT / "Verification/Checks.json", dict(passed=True, sql_sha256=common.digest(SQL),
        scoped_lint_passed=True, actual_sql_runs=2, template_count=len(before["all_flags"]),
        changed_entries=list(ENTRIES), native=result, live_database_unchanged=True))
    print(result["result"])
    print("Actual migration passed twice; only the 12 expected flag bits changed; live database unchanged")


if __name__ == "__main__":
    main()
