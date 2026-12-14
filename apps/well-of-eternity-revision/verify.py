"""Production-method regressions and narrow data/style verification for the raid revision."""
import ast
from collections import Counter
import contextlib
import io
from pathlib import Path
import re
import subprocess
import sys
from release import CLIENTS, DBC, IMAGE, REPO, ROOT, SERVERS, SOURCE_FILES, SQL, VIAL
from release import connect, load, module, patch, save


def method(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    end, depth = opening + 1, 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end].replace(" override", "")


def native():
    azshara, mannoroth, instance = [(REPO / p).read_text(encoding="utf-8") for p in SOURCE_FILES[:3]]
    header = (REPO / SOURCE_FILES[3]).read_text(encoding="utf-8")
    source = Path(__file__).with_name("encounter_test.cpp.in").read_text(encoding="utf-8")
    source = source.replace("@ENUMS@", method(azshara, "enum Events") + ";\n" +
                            method(mannoroth, "enum Events").replace("enum Events", "enum MannorothEvents") +
                            ";\n" + method(header, "enum CreatureIds") + ";")
    constants = azshara[azshara.index("    struct CouncilSpawn"):azshara.index("    bool IsMagus")]
    constants += "\n".join(re.findall(r"^    constexpr .*FelNova.*;$", mannoroth, re.M)) + "\n"
    constants += "\n".join(re.findall(r"^    (?:Position const SoulFallStart|constexpr float SoulFallEndZ).*;$",
                                     instance, re.M))
    source = source.replace("@CONSTANTS@", constants)
    source = source.replace("@AZSHARA_METHODS@", "\n".join(method(azshara, signature) for signature in (
        "void SummonCouncil()", "void SummonedCreatureDies(", "void BeginSplit()", "void BeginRay()",
        "void FireRay()", "void EndRay()", "void Cleanup()", "void TryTeleport()", "void FilterRayTargets(")))
    source = source.replace("@SOAK_METHODS@", "\n".join(method(mannoroth, signature) for signature in (
        "bool ChooseFelNovaPosition()", "void BeginFelNovaSoak()", "void ResolveFelNovaSoak()")))
    source = source.replace("@SCENE_METHODS@", "\n".join(method(instance, signature) for signature in (
        "void StartWellInteraction()", "void ClearWellInteraction()", "void DropDragonSoul()")))
    assert "@" not in source
    folder = ROOT / "Verification/Native"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "encounter.cpp").write_text(source, encoding="utf-8", newline="\n")
    include = (REPO / SOURCE_FILES[0].parent).as_posix()
    (folder / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.25)\n'
        'project(WellRevisionTests LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\n'
        'add_executable(encounter encounter.cpp)\n'
        f'target_include_directories(encounter PRIVATE "{include}")\n', encoding="utf-8")
    for label, command in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1"]),
        ("run", [folder / "build/Debug/encounter.exe"]),
    ):
        result = subprocess.run(list(map(str, command)), capture_output=True)
        (folder / (label + ".log")).write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.stdout[-5000:], result.stderr[-2000:])
    save(ROOT / "Verification/Native.json", dict(passed=True, output=result.stdout.decode().strip(),
        production_methods=True, rendered_client_verified=False))
    print(result.stdout.decode().strip())


def sql():
    statements = [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", SQL.read_text()).split(";") if s.strip()]
    expected = load(ROOT / "Expected_Database.json")
    before = {}
    with connect() as db, db.cursor() as cursor:
        for table in expected:
            cursor.execute(f"CREATE TEMPORARY TABLE `_well_test_{table}` LIKE `{table}`")
            cursor.execute(f"INSERT INTO `_well_test_{table}` SELECT * FROM `{table}`")
            cursor.execute(f"SELECT * FROM `{table}` ORDER BY 1,2,3")
            before[table] = list(cursor.fetchall())
        for _ in range(2):
            for statement in statements:
                for table in expected:
                    statement = statement.replace(f"`{table}`", f"`_well_test_{table}`")
                cursor.execute(statement)
            for table, additions in expected.items():
                cursor.execute(f"SELECT * FROM `_well_test_{table}` ORDER BY 1,2,3")
                after = list(cursor.fetchall())
                owned = lambda r: r["CreatureID"] == 939002 and r["GroupID"] == 9 if table == "creature_text" \
                    else r["entry" if table == "creature_template" else "CreatureID"] == IMAGE
                assert [r for r in after if owned(r)] == additions, table
                assert [r for r in after if not owned(r)] == [r for r in before[table] if not owned(r)], table
                cursor.execute(f"SELECT * FROM `{table}` ORDER BY 1,2,3")
                assert list(cursor.fetchall()) == before[table], "Real table changed during isolated test"
        cursor.execute("SELECT ID FROM spell_dbc WHERE ID=939155")
        assert not cursor.fetchall(), "Private scene spell must use its DBC definition"
    save(ROOT / "Verification/SQL.json", dict(passed=True, isolated_idempotent_runs=2,
                                               unrelated_records_preserved=True, new_spell_override=False))
    print("PASS two isolated SQL runs, all unrelated records and no new spell override")


def dbc():
    reader = module("well_revision_effective", "apps/player-effect-bounds/prepare.py")
    results = []
    potion_assets = []
    for key, server in SERVERS.items():
        for name in ("Spell", "SpellVisual"):
            raw = (server / f"Data/dbc/{name}.dbc").read_bytes()
            output = patch(name, raw)
            before, after = DBC(name, raw), DBC(name, output)
            assert all(after.records[i] == row for i, row in before.records.items())
            assert set(after.rows) - set(before.rows) <= {VIAL}
            assert patch(name, output) == output
            results.append(dict(destination=key, table=name, preserved=len(before.rows), appended=VIAL))
    for key, client in CLIENTS.items():
        with reader.Effective(client) as current:
            for name in ("Spell", "SpellVisual"):
                raw, origin = current.read("DBFilesClient\\" + name + ".dbc")
                before, after = DBC(name, raw), DBC(name, patch(name, raw))
                assert all(after.records[i] == row for i, row in before.records.items())
                results.append(dict(destination=key, table=name, source=str(origin), preserved=len(before.rows)))
            sound = DBC("SoundEntries", current.read("DBFilesClient\\SoundEntries.dbc")[0]).rows[26015]
            audio, _ = current.read(sound["DirectoryBase"] + "\\" + sound["File[0]"])
            assert audio[:4] == b"OggS"
            for member in (r"Spells\PotionA_SpellObject.m2", r"Spells\PotionB_SpellObject.m2"):
                try:
                    raw, origin = current.read(member)
                except FileNotFoundError:
                    # The updates directory deliberately contains custom patches only, not the base client.
                    assert key == "client_updates", (key, member)
                    with reader.Effective(CLIENTS["client"]) as base:
                        raw, origin = base.read(member)
                assert raw[:4] == b"MD20"
                potion_assets.append(dict(destination=key, member=member, source=str(origin)))
    illidan = load(ROOT / "Audit/Illidan_Animations.json")
    assert len(illidan) == 3 and all(r["alchemy_animation_present"] for r in illidan)
    save(ROOT / "Verification/DBC.json", dict(passed=True, destinations=results,
        original_azshara_ogg_present=True, native_potion_objects=potion_assets, illidan_alchemy_animation=True))
    print("PASS six server/client DBC inputs preserved; original voice, potion models and alchemy animation present")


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
        paths = [REPO / p for p in SOURCE_FILES] if language == "cpp" else [SQL]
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
    print("PASS scoped C++ and SQL style; full repository logs retained")


if __name__ == "__main__":
    for check in (native, sql, dbc, lint):
        check()
