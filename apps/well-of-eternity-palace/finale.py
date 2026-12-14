"""Validate and deploy the terrain circles, finale staging, blade interaction and launcher update."""
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
import argparse
import ast
import contextlib
import io
import re
import subprocess

import mechanics as delivery
import finale_launcher as launcher
from finale_assets import ROOT, CIRCLES, common
from finale_data import SQL

REPO = common.REPO
BASE = "ac1961464f71b304bee589d3463f2325097196c0"
FOLDER = Path("src/server/scripts/Custom/WellOfEternity")
CORE = [FOLDER / name for name in ("boss_fta_mannoroth.cpp", "well_of_eternity_raid.h")]
OWNED = CORE + [SQL] + [Path("apps/well-of-eternity-palace") / name for name in (
    "finale.py", "finale_assets.py", "finale_data.py", "finale_launcher.py", "finale_test.cpp.in",
    "ally_test.cpp.in", "launcher_projection_test.cpp.in", "launcher_projected.patch", "Finale.md")]
helpers = delivery.helpers
delivery.ROOT = helpers.ROOT = ROOT
delivery.BASE, delivery.CORE, delivery.SQL, delivery.OWNED = BASE, CORE, SQL, OWNED


def snapshot(cursor):
    result = {}
    for table, predicate in (
        ("creature_template", "entry IN (939025,939042)"),
        ("creature_template_model", "CreatureID IN (939008,939042)"),
        ("creature_template_addon", "entry IN (939025,939042)"),
        ("creature_template_movement", "CreatureId=939042"),
        ("gameobject_template", "entry=939004"),
        ("spell_dbc", "ID BETWEEN 939147 AND 939154"),
    ):
        cursor.execute(f"SELECT * FROM {table} WHERE {predicate}")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def assert_database(state):
    before = common.load(ROOT / "Database_Before.json")
    assert not state["spell_dbc"]
    assert len(state["gameobject_template"]) == 1
    portal = state["gameobject_template"][0]
    assert (portal["entry"], portal["type"], portal["displayId"], portal["size"]) == (939004, 5, 939153, 1.0)
    templates = {r["entry"]: r for r in state["creature_template"]}
    blade = templates[939025]
    old = next(r for r in before["creature_template"] if r["entry"] == 939025)
    assert blade["IconName"] == "Interact" and blade["subname"] == ""
    assert blade["type_flags"] == old["type_flags"] | 0x40140000
    assert all(blade[key] == value for key, value in old.items() if key not in ("IconName", "subname", "type_flags"))
    rider = templates[939042]
    assert rider["ScriptName"] == "npc_fta_finale_bat_rider" and rider["minlevel"] == rider["maxlevel"] == 71
    assert abs(rider["HealthModifier"] - 11.3146) < 0.00001 and rider["DamageModifier"] == 5.5
    assert rider["type_flags"] == 0x800
    assert rider["unit_class"] == 1 and rider["BaseAttackTime"] == rider["RangeAttackTime"] == 2000
    models = {r["CreatureID"]: r for r in state["creature_template_model"]}
    assert len(models) == 2 and models[939008]["DisplayScale"] == 1.25
    assert models[939042]["CreatureDisplayID"] == 939007
    addons = {r["entry"]: r for r in state["creature_template_addon"]}
    assert addons[939025]["auras"] == "57718" and addons[939042]["mount"] == 1566
    movement = state["creature_template_movement"]
    assert len(movement) == 1 and movement[0]["Flight"] == 2 and movement[0]["Ground"] == 0


delivery.snapshot, delivery.assert_database = snapshot, assert_database


def lint():
    exceptions = []
    for language, paths in (("cpp", CORE), ("sql", [SQL])):
        path = REPO / f"apps/codestyle/codestyle-{language}.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or
                     isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id.endswith("_regex")
                                                       for t in n.targets)]
        scope = {}
        exec(compile(tree, str(path), "exec"), scope)
        checks = [name for name in scope if name.endswith("_check") and callable(scope[name])]
        for relative in paths:
            old = subprocess.run(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO,
                                 capture_output=True).stdout.decode()
            for check in checks:
                outputs = []
                for content in (old, (REPO / relative).read_text(encoding="utf-8")):
                    scope.update(error_handler=False, results={})
                    stream = io.StringIO()
                    with contextlib.redirect_stdout(stream):
                        scope[check](io.StringIO(content), str(relative))
                    outputs.append(Counter(re.sub(r"(?i)(line[: ]+)[0-9]+", r"\1N",
                                                  stream.getvalue()).splitlines()))
                added = outputs[1] - outputs[0]
                if language == "sql" and check == "insert_delete_safety_check" and added:
                    expected = Counter({
                        f"❌ Entries from gameobject_template should not be deleted! {relative} at line N": 1,
                        f"❌ Entries from creature_template should not be deleted! {relative} at line N": 1,
                        "If this error is intended, please notify a maintainer": 2})
                    assert added == expected, added
                    exceptions.append("DELETE/INSERT of previously absent private GO 939004 and creature 939042")
                    added.clear()
                assert not added, (relative, check, added)
    subprocess.run(["git", "diff", "--check"], cwd=REPO, check=True)
    common.save(ROOT / "Lint.json", dict(passed=True, reviewed_exceptions=exceptions))


def native_tests():
    boss = (REPO / CORE[0]).read_text()
    queen = (REPO / FOLDER / "boss_fta_azshara.cpp").read_text()
    function = helpers.function
    event_map = "\n".join((REPO / p).read_text() for p in
                          ("src/common/Utilities/EventMap.h", "src/common/Utilities/EventMap.cpp"))
    event_map = re.sub(r'#include "(?:Define|Duration|EventMap|Random).h"', '', event_map)
    enum = lambda *tokens: "\n".join(function(boss, token) + ";" for token in tokens)
    actor = boss[boss.index("struct npc_fta_finale_ally"):]
    tests = {
        "mechanics": ("mechanics_test.cpp.in", {
            "GEOMETRY": (REPO / FOLDER / "AzsharaRayGeometry.h").as_posix(),
            "FIRESTORM_HEADER": (REPO / delivery.GEOMETRY).as_posix(),
            "POSITIONS": queen[queen.index("std::array<Position, 2> const TeleportPositions"):
                               queen.index("constexpr uint32 SpellTeleportVisual")],
            "TELEPORT": function(queen, "void TryTeleport()"), "FILTER": function(boss, "void FilterTargets("),
            "FIRESTORM_FILTER": function(boss, "void FilterFirestormTargets("),
            "AURA": function(boss, "void CheckEncounter(")}),
        "firestorm": ("firestorm_test.cpp.in", {
            "FIRESTORM_HEADER": (REPO / delivery.GEOMETRY).as_posix(), "EVENT_MAP": event_map,
            "ENUMS": enum("enum Events :", "enum Phase :"),
            "MEMBERS": boss[boss.index("struct FirestormCircle"):boss.index("std::vector<ObjectGuid> _powerUps")],
            "METHODS": "\n".join(function(boss, token) for token in
                                   ("void WarnFirestorm()", "void ResolveFirestorm()"))}),
        "allies": ("ally_test.cpp.in", {
            "EVENT_MAP": event_map, "ENUMS": enum("enum Events :", "enum LocalData :"),
            "METHODS": "\n".join(function(actor, token) for token in (
                "void SetGUID(", "void UpdateAI(", "void ShootPortalDemon(", "void MaintainPortalChannel()",
                "Creature* Opponent()", "void StopFinaleCombat()"))}),
        "finale": ("finale_test.cpp.in", {
            "POSITIONS": boss[boss.index("Position const VarothenPosition"):
                              boss.index("Position const RefugePosition")],
            "METHODS": "\n".join(function(boss, token) for token in (
                "bool PrepareOpeningForces()", "bool OpenFelPortals()", "void EmbedBlade("))}),
    }
    folder = ROOT / "Verification"
    folder.mkdir(exist_ok=True)
    for name, (filename, values) in tests.items():
        text = Path(__file__).with_name(filename).read_text()
        for key, value in values.items():
            text = text.replace("@" + key + "@", value)
        assert not re.search(r"@[A-Z_]+@", text)
        (folder / (name + ".cpp")).write_text(text)
    cmake = 'cmake_minimum_required(VERSION 3.25)\nproject(WellFinale LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\n'
    for name in tests:
        cmake += f'add_executable({name} {name}.cpp)\ntarget_compile_definitions({name} PRIVATE _USE_MATH_DEFINES)\n'
    (folder / "CMakeLists.txt").write_text(cmake)
    results = []
    commands = [("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
                ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1",
                           "--", "/nr:false"])]
    commands.extend(("run-" + name, [folder / "build/Debug" / (name + ".exe")]) for name in tests)
    for label, args in commands:
        result = subprocess.run(list(map(str, args)), capture_output=True)
        (folder / (label + ".log")).write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.stdout[-4000:], result.stderr[-1500:])
        if label.startswith("run-"):
            results.append(result.stdout.decode().strip())
    # Accepted Queen ray/Arcane Bomb behavior remains unchanged by this follow-up.
    assert queen == subprocess.check_output(["git", "show", BASE + ":" +
        (FOLDER / "boss_fta_azshara.cpp").as_posix()], cwd=REPO).decode()
    for signature in ("void Reset()", "void EnterEvadeMode(", "void JustDied("):
        assert "ClearEncounterEffects();" in function(boss, signature)
    cleanup = function(boss, "void ClearEncounterEffects()")
    assert "_suppressedPortal.Clear();" in cleanup and "portal->Delete();" in cleanup
    assert "actor->AI()->SetGUID(_suppressedPortal, DATA_ALLY_PORTAL);" in function(boss, "bool BeginAllyCombat()")
    return results


def verify():
    lint()
    results = native_tests()
    plan = common.load(ROOT / "Data_Plan.json")
    for row in plan["tables"]:
        assert common.digest(row["path"]) == row["sha256"] and row["unrelated_records_exact"]
        dbc = common.DBC(row["name"], Path(row["path"]).read_bytes())
        if row["name"] == "Spell":
            assert dbc.rows[939154]["EffectBasePoints[0]"] == 1499
            assert dbc.rows[939149]["EffectBasePoints[0]"] == 99 and dbc.rows[939149]["DurationIndex"] == 3
        else:
            assert all(abs(dbc.rows[i]["GeoBoxMaxZ"] - 1.3) < 1e-6 for i in CIRCLES)
    assert len(plan["assets"]) == 84
    for row in plan["assets"]:
        assert common.digest(row["path"]) == row["sha256"]
        if row["member"].endswith(".m2"):
            assert common.load(Path(row["path"]).with_suffix(".contract.json"))["passed"]
    delivery.protected(plan)
    with common.connect() as connection, connection.cursor() as cursor:
        before = snapshot(cursor)
        assert not before["gameobject_template"]
        assert all(r["entry"] != 939042 for r in before["creature_template"])
        assert not before["creature_template_addon"]
        common.save(ROOT / "Database_Before.json", before)
        connection.begin()
        for _ in range(2):
            for statement in delivery.statements():
                cursor.execute(statement)
            assert_database(snapshot(cursor))
        connection.rollback()
        assert snapshot(cursor) == before
    protected = {}
    for root in list(common.CLIENTS.values()) + list(common.SERVERS.values()):
        for path in [root / "WarcraftXL.cfg"] + list((root / "configs").glob("*.conf")):
            if path.is_file():
                protected[str(path)] = common.digest(path)
    common.save(ROOT / "Protected_Configs.json", protected)
    launch = common.load(launcher.FOLDER / "Build.json")
    assert launch["passed"] and launch["inputs"] == launcher.source_hashes()
    common.save(ROOT / "Verification.json", dict(passed=True, native=results,
        sql_idempotence_and_rollback=True, source_hashes={str(p): common.digest(REPO / p) for p in OWNED},
        gameplay_verified=False))
    print("\n".join(results) + "\nNative contracts, SQL rollback/idempotence and preserved-table checks passed",
          flush=True)


def stage():
    files = []
    for label, root in common.SERVERS.items():
        for relative in OWNED:
            target = root / "Source/AzerothCore" / relative
            current = target.read_bytes() if target.exists() else None
            result = (REPO / relative).read_bytes()
            if relative in CORE and current is not None:
                old = subprocess.check_output(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO).decode()
                final = result.decode("utf-8").replace("\r\n", "\n")
                text = current.decode("utf-8-sig").replace("\r\n", "\n")
                if text == old:
                    text = final
                elif text != final:
                    a, b = old.splitlines(True), final.splitlines(True)
                    for group in SequenceMatcher(a=a, b=b, autojunk=False).get_grouped_opcodes(12):
                        before = "".join(a[group[0][1]:group[-1][2]])
                        after = "".join(b[group[0][3]:group[-1][4]])
                        if text.count(before) == 1:
                            text = text.replace(before, after, 1)
                        else:
                            assert text.count(after) == 1, (target, "Unreviewed mirror drift")
                result = text.replace("\n", "\r\n" if b"\r\n" in current else "\n").encode("utf-8")
            candidate = ROOT / "Staged" / label / relative
            common.publisher.install_bytes(candidate, result)
            files.append(dict(path=str(candidate), target=str(target), sha256=common.sha(result),
                              before_sha256=common.sha(current) if current is not None else None))
        target = root / "Data/data/sql/updates/pending_db_world" / SQL.name
        files.append(dict(path=str(REPO / SQL), target=str(target), sha256=common.digest(REPO / SQL),
                          before_sha256=common.digest(target) if target.exists() else None))
    common.save(ROOT / "Source_Plan.json", files)
    for relative in OWNED:
        common.copy(REPO / relative, ROOT / "Share/Source/AzerothCore" / relative)
    common.copy(REPO / SQL, ROOT / "Share/Server/Data/data/sql/updates/pending_db_world" / SQL.name)
    common.copy(REPO / OWNED[-1], ROOT / "Share/README.md")
    plan = common.load(ROOT / "Data_Plan.json")
    for row in plan["tables"] + plan["assets"]:
        if row["label"] == "chromiecraft":
            common.copy(row["path"], ROOT / "Share/Client_Loose" / row["member"])
    launcher.stage()
    print(f"Staged {len(files)} source/SQL destinations, six launchers and loose client files", flush=True)


def publish():
    launcher.preflight()
    assert all(common.digest(path) == sha for path, sha in common.load(ROOT / "Protected_Configs.json").items())
    delivery.publish()
    with common.lease("server-publish"):
        files = launcher.publish()
        receipt = common.load(ROOT / "Published.json")
        receipt["files"].extend(files)
        common.save(ROOT / "Published.json", receipt)
        common.copy(helpers.builder().ready()["products"]["exe"]["path"], ROOT / "Share/Server/worldserver.exe")
    assert all(common.digest(path) == sha for path, sha in common.load(ROOT / "Protected_Configs.json").items())
    print("Launcher binaries/source mirrors verified across all six deployment folders", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("verify", "stage", "build", "publish", "start", "installed"))
    {"verify": verify, "stage": stage, "build": lambda: helpers.builder().build(), "publish": publish,
     "start": helpers.start, "installed": helpers.installed}[parser.parse_args().mode]()
