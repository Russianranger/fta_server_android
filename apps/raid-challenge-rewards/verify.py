"""Production-method fixtures, isolated SQL replay, DBC contracts and scoped repository lint."""
from collections import Counter
from pathlib import Path
import ast
import contextlib
import io
import re
import subprocess
import sys
from rewards import BASE, CPP, IDS, REPO, ROOT, SQL, common, snapshot, statements


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    end, depth = opening + 1, 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end].replace(" override", "")


def lint():
    exceptions = []
    for language, paths in (("cpp", [REPO / p for p in CPP]), ("sql", [SQL])):
        tool = REPO / f"apps/codestyle/codestyle-{language}.py"
        tree = ast.parse(tool.read_text())
        tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or
                     isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id.endswith("_regex")
                                                       for t in n.targets)]
        scope = {}
        exec(compile(tree, str(tool), "exec"), scope)
        for path in paths:
            baseline = subprocess.run(["git", "show", BASE + ":" + path.relative_to(REPO).as_posix()],
                                      cwd=REPO, capture_output=True).stdout.decode("utf-8-sig")
            for name, check in scope.copy().items():
                if not name.endswith("_check") or not callable(check):
                    continue
                outputs = []
                for text in (baseline, path.read_text(encoding="utf-8")):
                    scope.update(error_handler=False, results={})
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        check(io.StringIO(text), str(path))
                    outputs.append(Counter(re.sub(r"(?i)(line[: ]+)[0-9]+", r"\1N",
                                                  output.getvalue()).splitlines()))
                added = outputs[1] - outputs[0]
                if language == "sql" and name == "insert_delete_safety_check" and added:
                    assert any("item_template should not be deleted" in x for x in added), added
                    assert all("item_template should not be deleted" in x or
                               "If this error is intended" in x for x in added), added
                    exceptions.append("Idempotent replacement of eight previously absent, collision-audited item IDs")
                else:
                    assert not added, (path, name, added)
    subprocess.run(["git", "diff", "--check"], cwd=REPO, check=True)
    common.save(ROOT / "Verification/Lint.json", dict(passed=True, reviewed_exceptions=exceptions))


def sql():
    expected = common.load(ROOT / "Expected_SQL.json")
    before = common.load(ROOT / "Before_SQL.json")
    with common.connect() as connection, connection.cursor() as cursor:
        assert snapshot(cursor) == before, "Live database changed since audit"
        sentinel = {}
        for table in expected:
            cursor.execute(f"SELECT * FROM `{table}` ORDER BY 1 LIMIT 8")
            sentinel[table] = list(cursor.fetchall())
            cursor.execute(f"SHOW CREATE TABLE `{table}`")
            create = cursor.fetchone()["Create Table"].replace(f"CREATE TABLE `{table}`",
                                                              f"CREATE TEMPORARY TABLE `_challenge_{table}`", 1)
            create = re.sub(r"(?m)^\s*FULLTEXT KEY[^\n]*\n", "", create)
            create = re.sub(r",\n\)", "\n)", create)
            cursor.execute(create)
            for row in before[table] + sentinel[table]:
                columns = list(row)
                cursor.execute(f"INSERT INTO `_challenge_{table}` (" + ",".join(f"`{c}`" for c in columns) +
                               ") VALUES (" + ",".join(["%s"] * len(columns)) + ")", tuple(row[c] for c in columns))
        for _ in range(2):
            for command in statements():
                for table in expected:
                    command = command.replace(f"`{table}`", f"`_challenge_{table}`")
                cursor.execute(command)
            for table in expected:
                cursor.execute(f"SELECT * FROM `_challenge_{table}`")
                assert sorted(cursor.fetchall(), key=repr) == sorted(expected[table] + sentinel[table], key=repr), table
        assert snapshot(cursor) == before
    common.save(ROOT / "Verification/SQL.json", dict(passed=True, repeatable=True, live_untouched=True,
                                                     normal_loot_preserved=True))


def contracts():
    items = common.load(ROOT / "Items.json")
    loot = common.load(ROOT / "Bonus_Loot.json")
    assert len(items) == len(loot) == 8
    for row in items:
        assert row["InventoryType"] == 2 and row["Quality"] == 4 and row["bonding"] == 1
        assert row["DisenchantID"] == 67 and row["RequiredDisenchantSkill"] == 300
        assert row["ItemLevel"] == (136 if row["RequiredLevel"] == 70 else 105)
        assert row["entry"] in IDS and row["Flags"] == row["FlagsExtra"] == row["flagsCustom"] == 0
        if row["entry"] % 10 == 0:
            assert {row[f"stat_type{i}"] for i in range(1, 4)} == {7, 32, 38}, "AP supports ranged damage"
    for boss in (68003, 68103):
        pool = [r for r in loot if r["Entry"] == boss]
        assert len(pool) == 4
        assert all((r["Chance"], r["LootMode"], r["GroupId"], r["MinCount"], r["MaxCount"])
                   == (0.0, 2, 4, 1, 1) for r in pool)
    for root in common.SERVERS.values():
        config = (root / "configs/worldserver.conf").read_text(encoding="utf-8-sig")
        assert re.search(r"(?m)^Rate\.Drop\.Item\.GroupAmount\s*=\s*1\s*$", config)
    owned = common.load(ROOT / "Owned_DBC_Rows.json")
    assert len(owned["Achievement"]) == 5 and len(owned["Item"]) == 8
    for row in common.load(ROOT / "DBC_Plan.json"):
        assert common.digest(row["path"]) == row["sha256"]
        dbc = common.DBC(row["table"], Path(row["path"]).read_bytes())
        for record in owned[row["table"]]:
            assert dbc.rows[record["ID"]] == record
    source = (REPO / CPP[1]).read_text()
    assert "creature->AddLootMode(LOOT_MODE_HARD_MODE_1)" in function(source, "Creature* Summon(")
    assert "boss->RemoveLootMode(LOOT_MODE_HARD_MODE_1)" in function(source, "void CallChampion(")
    assert "_defenderLost = _defenderLost ||" in function(source, "void OnUnitDeath(")
    assert "_defenderLost =" not in function(source, "void RestartExpedition()")
    assert "<< ' ' << _defenderLost" in function(source, "void WriteSaveDataMore(")
    common.save(ROOT / "Verification/Contracts.json", dict(passed=True, dbc_targets=12, necklaces=8,
                                                           title_challenges=2, swordless_challenge=1))


def native():
    boss = (REPO / CPP[2]).read_text()
    dark = (REPO / CPP[1]).read_text()
    folder = ROOT / "Verification/Native"
    folder.mkdir(parents=True, exist_ok=True)
    tests = {
        "mannoroth": (Path(__file__).with_name("mannoroth_test.cpp.in"), {
            "ENUMS": "\n".join(function(boss, s) + ";" for s in
                               ("enum Events :", "enum Phase :", "enum LocalData :", "enum LocalActions :")),
            "METHODS": "\n".join(function(boss, s) for s in
                                 ("void DamageTaken(", "uint32 GetData(", "void SetGUID(", "void JustDied(")),
        }),
        "dark_portal": (Path(__file__).with_name("dark_portal_test.cpp.in"), {
            "METHOD": function(dark, "void CompleteBossDeath()"),
        }),
        "sword_impact": (REPO / "apps/well-of-eternity-palace/finale_test.cpp.in", {
            "POSITIONS": boss[boss.index("Position const VarothenPosition"):
                              boss.index("Position const FelNovaPosition")],
            "METHODS": "\n".join(function(boss, s) for s in
                                 ("bool PrepareOpeningForces()", "bool OpenFelPortals()", "void EmbedBlade(")),
        }),
    }
    for name, (template, replacements) in tests.items():
        text = template.read_text()
        for key, value in replacements.items():
            text = text.replace("@" + key + "@", value)
        assert not re.search(r"@[A-Z_]+@", text)
        (folder / (name + ".cpp")).write_text(text)
    cmake = "cmake_minimum_required(VERSION 3.25)\nproject(RaidChallengeTests LANGUAGES CXX)\n"
    cmake += "set(CMAKE_CXX_STANDARD 20)\n"
    for name in tests:
        cmake += f"add_executable({name} {name}.cpp)\n"
    (folder / "CMakeLists.txt").write_text(cmake)
    commands = [("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
                ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "2",
                           "--", "/nr:false"])]
    commands += [("run-" + n, [folder / "build/Debug" / (n + ".exe")]) for n in tests]
    messages = []
    for name, args in commands:
        result = subprocess.run(list(map(str, args)), capture_output=True)
        (folder / (name + ".log")).write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (name, result.stdout[-5000:], result.stderr[-2000:])
        if name.startswith("run-"):
            messages.append(result.stdout.decode().strip())
    sys.path.insert(0, str(REPO / "apps/dark-portal-60"))
    legacy = common.module("challenge_legacy_save_test", REPO / "apps/dark-portal-60/verify.py")
    legacy.ROOT = ROOT / "LegacySaves"
    legacy.native()
    common.save(ROOT / "Verification/Native.json", dict(passed=True, results=messages, save_versions="V2-V7"))
    print("\n".join(messages), flush=True)


if __name__ == "__main__":
    lint()
    sql()
    contracts()
    native()
    print("Raid challenge validation passed; gameplay remains unverified", flush=True)
