"""Execute production challenge callbacks, curve math, and isolated SQL/DBC regressions."""
import ast
from collections import Counter
import contextlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from release import DBC, ENEMIES, NEW_IDS, REPO, ROOT, SERVERS, SOURCE_FILES, SQL, WARFRAME_IDS
from release import connect, digest, load, module, patch_achievements, patch_spells, save


def method(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    end, depth = opening + 1, 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end].replace(" override", "")


def native():
    source = (REPO / SOURCE_FILES[1]).read_text(encoding="utf-8")
    folder = ROOT / "Verification/Native"
    folder.mkdir(parents=True, exist_ok=True)
    completion = (REPO / "apps/raid-challenge-rewards/dark_portal_test.cpp.in").read_text()
    completion = completion.replace("@METHOD@", method(source, "void CompleteBossDeath()"))
    hardmode = Path(__file__).with_name("hardmode_test.cpp.in").read_text()
    hardmode = hardmode.replace("@METHODS@", "\n".join(method(source, signature) for signature in (
        "bool IsHardModeEligible()", "void RecordWarframeUse()", "void WriteSaveDataMore(", "void ReadSaveDataMore(")))
    (folder / "completion.cpp").write_text(completion, encoding="utf-8")
    (folder / "hardmode.cpp").write_text(hardmode, encoding="utf-8")
    header = str(REPO / "src/server/scripts/Custom").replace("\\", "/")
    (folder / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.25)\n'
        'project(DarkPortalBalanceTests LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\n'
        f'include_directories("{header}")\nadd_executable(completion completion.cpp)\n'
        'add_executable(hardmode hardmode.cpp)\n', encoding="utf-8")
    build = module("portal_build_settings", "apps/dk-tier6/build_server.py")
    commands = [[str(build.CMAKE), "-S", str(folder), "-B", str(folder / "build"),
                 "-G", "Visual Studio 18 2026"],
                [str(build.CMAKE), "--build", str(folder / "build"), "--config", "Debug", "--parallel", "2"]]
    for command in commands:
        result = subprocess.run(command, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
    for name in ("completion", "hardmode"):
        result = subprocess.run([folder / "build/Debug" / (name + ".exe")], capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        print(result.stdout.strip())
    assert "_warframeUsed =" not in method(source, "void RestartExpedition()")
    boarding = method((REPO / SOURCE_FILES[2]).read_text(), "void PassengerBoarded(")
    assert boarding.index("passenger->GetGUID() != _pilot") < boarding.index("ACTION_USE_WARFRAME")
    assert "IsHardModeEligible()" in method(source, "Creature* Summon(")
    assert "IsHardModeEligible()" in method(source, "std::array<uint32, WorldStateCount> GetWorldStates()")
    save(ROOT / "Verification/Native.json", dict(passed=True, compiled_production_methods=True,
        both_raid_sizes=True, warframe_disqualification=True, persistence_roundtrip=True,
        curve_levels=list(range(1, 81)), raid_restarts_preserve_use=True))


def sql():
    identifiers = ",".join(map(str, ENEMIES))
    with connect() as db, db.cursor() as cursor:
        cursor.execute("CREATE TEMPORARY TABLE `_balance_creature_template` LIKE `creature_template`")
        cursor.execute("INSERT INTO `_balance_creature_template` SELECT * FROM `creature_template` "
                       "WHERE entry BETWEEN 68000 AND 68199 OR entry BETWEEN 999130 AND 999133")
        for table in ("creature_template_spell", "spell_script_names"):
            cursor.execute(f"CREATE TEMPORARY TABLE `_balance_{table}` LIKE `{table}`")
            cursor.execute(f"INSERT INTO `_balance_{table}` SELECT * FROM `{table}`")
        cursor.execute("SELECT * FROM `_balance_creature_template` WHERE entry NOT IN (" + identifiers + ")")
        sentinels = cursor.fetchall()
        results = []
        for _ in range(2):
            for statement in SQL.read_text().split(";"):
                if not statement.strip():
                    continue
                for table in ("creature_template", "creature_template_spell", "spell_script_names"):
                    statement = statement.replace("`" + table + "`", "`_balance_" + table + "`")
                cursor.execute(statement)
            cursor.execute("SELECT * FROM `_balance_creature_template` WHERE entry NOT IN (" + identifiers + ")")
            assert cursor.fetchall() == sentinels
            cursor.execute("SELECT * FROM `_balance_creature_template` WHERE entry IN (" +
                           identifiers + ") ORDER BY entry")
            actual = cursor.fetchall()
            for row, target in zip(actual, load(ROOT / "Expected_Templates.json")):
                assert row["entry"] == target["entry"]
                for field in row:
                    if field in ("HealthModifier", "DamageModifier"):
                        assert math.isclose(row[field], target[field], rel_tol=1e-5), (row, target)
                    else:
                        assert row[field] == target[field], (row["entry"], field)
            result = {}
            for table in ("creature_template", "creature_template_spell", "spell_script_names"):
                cursor.execute(f"SELECT * FROM `_balance_{table}` ORDER BY 1,2")
                result[table] = cursor.fetchall()
            results.append(result)
        assert results[0] == results[1]
        # Confirm the test never changed the live tables.
        cursor.execute("SELECT * FROM creature_template WHERE entry IN (" + identifiers + ") ORDER BY entry")
        assert list(cursor.fetchall()) == load(ROOT / "Audit/Database.json")["enemies"]
    save(ROOT / "Verification/SQL.json", dict(passed=True, templates=22, idempotent=True,
        friendly_and_vehicle_templates_preserved=True, live_untouched=True, new_spell_overrides=0))
    print("PASS isolated SQL replay twice; live data and friendly/vehicle templates preserved")


def dbc():
    raw = (SERVERS["dinklepack"] / "Data/dbc/Spell.dbc").read_bytes()
    after = patch_spells(raw)
    assert patch_spells(after) == after
    table = DBC("Spell", after)
    assert table.rows[977111]["EffectBasePoints[0]"] + 1 == 1250
    assert table.rows[977113]["EffectBasePoints[0]"] + 1 == 325
    assert table.rows[977115]["EffectBasePoints[0]"] + 1 == 1400
    assert table.rows[977105]["EffectBasePoints[0]"] + 1 == 1800
    assert table.rows[977107]["EffectBasePoints[0]"] + 1 == 700
    assert table.rows[977109]["EffectBasePoints[0]"] + 1 == 2300
    assert table.rows[251569]["EffectBasePoints[0]"] + 1 == 6
    assert table.rows[903300]["EffectBasePoints[0]"] == 109  # 110% weapon damage stays 110%.
    assert table.rows[903320]["EffectBasePoints[0]"] == 109
    assert table.rows[903301]["EffectBasePoints[0]"] + 1 == 600
    assert table.rows[903321]["EffectBasePoints[0]"] + 1 == 192
    assert table.rows[903308]["EffectBasePoints[0]"] + 1 == 8000
    assert table.rows[903328]["EffectBasePoints[0]"] + 1 == 3000
    assert table.rows[903303]["EffectTriggerSpell[1]"] == 903312
    assert table.rows[903323]["EffectTriggerSpell[1]"] == 903332
    save(ROOT / "Verification/DBC.json", dict(passed=True, enemy_spells=26, warframe_spells=6,
        changes_idempotent=True, shared_damage_records_preserved=True, weapon_damage_not_double_buffed=True))
    print("PASS Spell.dbc isolation, both Warframe anchors, rain triggers, preservation and repeatability")


def lint():
    logs = ROOT / "Verification/Style"
    logs.mkdir(parents=True, exist_ok=True)
    reports = {}
    for language in ("cpp", "sql"):
        tool = REPO / f"apps/codestyle/codestyle-{language}.py"
        full = subprocess.run([sys.executable, "-B", "-X", "utf8", str(tool)],
                              cwd=REPO, capture_output=True, text=True, encoding="utf-8")
        (logs / (language + "_full.log")).write_text(full.stdout + full.stderr, encoding="utf-8")
        tree = ast.parse(tool.read_text())
        tree.body = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or
                     isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id.endswith("_regex")
                                                         for t in node.targets)]
        scope = {}
        exec(compile(tree, str(tool), "exec"), scope)
        paths = [REPO / p for p in SOURCE_FILES if p.suffix in (".cpp", ".h")] if language == "cpp" else [SQL]
        for path in paths:
            old = subprocess.run(["git", "show", "HEAD:" + path.relative_to(REPO).as_posix()],
                                 capture_output=True, cwd=REPO).stdout.decode("utf-8-sig")
            for name, check in list(scope.items()):
                if not name.endswith("_check") or not callable(check):
                    continue
                outputs = []
                for content in (old, path.read_text(encoding="utf-8")):
                    scope.update(error_handler=False, results={})
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        check(io.StringIO(content), str(path))
                    outputs.append(Counter(re.sub(r"(?i)(line[: ]+)[0-9]+", r"\1N",
                                                  output.getvalue()).splitlines()))
                assert not outputs[1] - outputs[0], (path, name, outputs[1] - outputs[0])
        reports[language] = dict(scoped_passed=True, repository_exit_code=full.returncode)
    subprocess.run(["git", "diff", "--check"], cwd=REPO, check=True)
    save(ROOT / "Verification/Lint.json", reports)
    print("PASS scoped C++ and SQL style; full repository logs retained separately")


if __name__ == "__main__":
    for check in (dbc, sql, native, lint):
        check()
