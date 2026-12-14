"""Validate native data, actual SQL idempotence and extracted production spell callbacks."""
from pathlib import Path
import argparse
import math
import re
import subprocess
import prepare as task
from verify_database import connect

SCRIPT = task.REPO / "src/server/scripts/Custom/dk_wraith_walk.cpp"
CMAKE = Path(r"C:\Program Files\CMake\bin\cmake.exe")


def data():
    plan = task.load(task.ROOT / "Plan.json")
    rows = task.load(task.ROOT / "Owned_Rows.json")
    spell = rows["Spell"][0]
    assert spell["AttributesEx"] & 4 and spell["AttributesExE"] == 1
    assert spell["RecoveryTime"] == 60000 and spell["DurationIndex"] == 35
    assert spell["EffectBasePoints[0]"] + spell["EffectDieSides[0]"] == 70
    assert [spell[f"EffectAura[{i}]"] for i in range(3)] == [31, 106, 226]
    assert not spell["InterruptFlags"] & 1
    # Movement, turning, damage, interaction and looting are not cancellation actions.
    assert spell["AuraInterruptFlags"] == spell["ChannelInterruptFlags"] == 0x3004
    assert not spell["AttributesExE"] & 0x2000  # Haste cannot shorten the four-second channel.
    visual, state, channel = rows["SpellVisual"][0], *rows["SpellVisualKit"]
    assert all(visual[field] == 0 for field in ("PrecastKit", "CastKit", "ImpactKit", "StateDoneKit"))
    assert state["BaseEffect"] == 717 and state["CharProc[1]"] == 14 and state["CharParamZero[1]"] == 0.5
    assert channel["AnimID"] == 1076 and channel["StartAnimID"] == -1 and channel["BaseEffect"] == 0
    assert rows["SkillLineAbility"][0]["ClassMask"] == 32 and rows["SkillLineAbility"][0]["RaceMask"] == 0
    for row in plan["tables"]:
        raw = Path(row["path"]).read_bytes()
        assert task.sha(raw) == row["sha256"]
        dbc = task.DBC(row["table"], raw)
        assert all(dbc.rows[expected["ID"]] == expected for expected in rows[row["table"]])
    assert task.sha(task.MIGRATION.read_bytes()) == plan["sql_sha256"]
    return dict(passed=True, tables=len(plan["tables"]), root_removal_is_not_immunity=True)


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", task.MIGRATION.read_text())
    return [value.strip() for value in text.split(";") if value.strip()]


def sql():
    tables = ("spell_dbc", "spell_script_names", "spell_charge_cooldowns", "playercreateinfo_spell_custom")
    with connect() as connection, connection.cursor() as cursor:
        before = {}
        for name in tables:
            cursor.execute(f"CREATE TEMPORARY TABLE `_ww_{name}` LIKE `{name}`")
            cursor.execute(f"INSERT INTO `_ww_{name}` SELECT * FROM `{name}` LIMIT 25")
            cursor.execute(f"SELECT * FROM `_ww_{name}`")
            before[name] = cursor.fetchall()
        last = None
        for iteration in range(2):
            for statement in statements():
                for name in tables:
                    statement = statement.replace("`" + name + "`", "`_ww_" + name + "`")
                if statement not in ("START TRANSACTION", "COMMIT"):
                    cursor.execute(statement)
            after = {}
            for name in tables:
                cursor.execute(f"SELECT * FROM `_ww_{name}`")
                after[name] = sorted(cursor.fetchall(), key=repr)
                assert all(row in after[name] for row in before[name])
            if last is not None:
                assert after == last
            last = after
        cursor.execute(f"SELECT * FROM `_ww_spell_charge_cooldowns` WHERE spell={task.SPELL}")
        charges = cursor.fetchone()
        assert charges["maxCharges"] == 2 and charges["recoveryTimeMs"] == 60000
        cursor.execute(f"SELECT * FROM `_ww_playercreateinfo_spell_custom` WHERE Spell={task.SPELL}")
        assert [(r["racemask"], r["classmask"]) for r in cursor.fetchall()] == [(0, 32)]
        cursor.execute(f"SELECT * FROM `_ww_spell_dbc` WHERE ID={task.SPELL}")
        actual = cursor.fetchone()
        cursor.execute("SHOW COLUMNS FROM spell_dbc")
        columns = [r["Field"] for r in cursor.fetchall()]
        plan = task.load(task.ROOT / "Plan.json")
        if "initial_plan" in plan:
            plan = task.load(plan["initial_plan"])
        candidate = next(r for r in plan["tables"] if r["table"] == "Spell")
        dbc = task.DBC("Spell", Path(candidate["path"]).read_bytes())
        for column, field in zip(columns, dbc.fields):
            value = dbc.rows[task.SPELL][field[0]]
            assert (math.isclose(float(actual[column]), value, rel_tol=1e-6, abs_tol=1e-6)
                    if isinstance(value, (int, float)) else actual[column] == value), column
        connection.rollback()
    return dict(passed=True, actual_sql_runs=2, unowned_rows_preserved=True, live_tables_not_modified=True)


def extract(source, signature):
    start = source.index(signature)
    brace = source.index("{", start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end].replace(" override", "")


def callbacks():
    source = SCRIPT.read_text()
    methods = ("SpellCastResult CheckCast()", "void Start()", "void Apply(AuraEffect const*",
               "void CheckAction(AuraEffect const*", "void Finish(AuraEffect const*",
               "void OnPlayerLogin(Player*", "void OnPlayerSpellCast(Player*")
    fixture = (Path(__file__).with_name("callback_fixture.cpp.in").read_text()
               .replace("@CALLBACKS@", "\n".join(extract(source, method) for method in methods))
               .replace("@CHARGE_HEADER@", str(task.REPO / "src/server/game/Entities/Player/SpellChargeState.h")
                        .replace("\\", "/")))
    manager = (task.REPO / "src/server/game/Spells/SpellMgr.cpp").read_text()
    loader = manager[manager.index("void SpellMgr::LoadSpellChargeDefinitions()"):
                     manager.index("SpellChargeDefinition const* SpellMgr::GetSpellChargeDefinition")]
    start = loader.index("if (info->IsPassive()") + len("if (")
    end = loader.index("\n                {", start)
    predicate = loader[start:end].strip()
    assert predicate.endswith(")")
    fixture = fixture.replace("@CHARGE_REJECTION@", predicate[:-1])
    out = task.ROOT / "Verification/Callbacks"
    out.mkdir(parents=True, exist_ok=True)
    (out / "fixture.cpp").write_text(fixture, encoding="utf-8")
    (out / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.25)\n"
        "project(WraithWalkFixture LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\n"
        "add_executable(fixture fixture.cpp)\n", encoding="utf-8")
    for name, command in (
        ("configure", [CMAKE, "-S", out, "-B", out / "build", "-G", "Visual Studio 18 2026"]),
        ("build", [CMAKE, "--build", out / "build", "--config", "Debug", "--parallel", "1"]),
        ("run", [out / "build/Debug/fixture.exe"])):
        result = subprocess.run(list(map(str, command)), capture_output=True, text=True)
        (out / (name + ".log")).write_text(result.stdout + result.stderr, encoding="utf-8")
        assert result.returncode == 0, (name, result.stdout[-1500:], result.stderr[-1500:])
    return dict(passed=True, source_sha256=task.sha(SCRIPT.read_bytes()), extracted_callbacks=len(methods),
                production_charge_header=True, production_loader_predicate=True,
                loader_sha256=task.sha(manager.encode()), result=result.stdout.strip())


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("data", "callbacks"))
    mode = parser.parse_args().mode
    proof = dict(data=data(), sql=sql()) if mode == "data" else callbacks()
    task.save(task.ROOT / "Verification" / (mode + ".json"), proof)
    print(proof)
