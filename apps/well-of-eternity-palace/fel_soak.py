"""Verify, build and publish the requested Mannoroth soak and Well outro revision."""
from pathlib import Path
from difflib import SequenceMatcher
import argparse
import ast
import contextlib
import io
import re
import subprocess

import perotharn_eyes as delivery
from fel_soak_data import ROOT, REPO, SQL, common, snapshot, expected, statements

BASE = "a6d4ac4e1f6bb3a11c8eeccf2ca9296c0c21a1a5"
FOLDER = Path("src/server/scripts/Custom/WellOfEternity")
CORE = [FOLDER / p for p in ("boss_fta_mannoroth.cpp", "instance_fta_well_of_eternity.cpp", "well_of_eternity_raid.h")]
OWNED = CORE + [SQL] + [Path("apps/well-of-eternity-palace") / p for p in
    ("dragon_soul_assets.py", "fel_soak_data.py", "fel_soak.py", "fel_soak_test.cpp.in", "Fel_Soak.md")]
delivery.ROOT = ROOT


def verify():
    boss = (REPO / CORE[0]).read_text()
    story = (REPO / CORE[1]).read_text()
    helpers = (REPO / FOLDER / "well_of_eternity_raid.cpp").read_text()
    function = delivery.function
    enum = lambda source, signature: function(source, signature) + ";"
    event_map = "\n".join((REPO / p).read_text() for p in
        ("src/common/Utilities/EventMap.h", "src/common/Utilities/EventMap.cpp"))
    event_map = re.sub(r'#include "(?:Define|Duration|EventMap|Random).h"', '', event_map)
    constants = []
    for text, names in ((boss, ("ArenaRange", "FelNovaSoakRadius", "FelNovaSoakDurationMs", "FelNovaPosition")),
                        (story, ("OutroWellPosition",))):
        for name in names:
            constants.append(re.search(r"(?m)^    (?:constexpr|Position const).*\b" + name + r"\b[^;]*;", text)[0])
    soak_cases = re.search(r"                case EVENT_FEL_NOVA_SOAK:.*?case EVENT_BERSERK:", boss, re.S)[0]
    soak_cases = soak_cases[:soak_cases.rindex("case EVENT_BERSERK:")]
    story_cases = re.search(r"                    case EVENT_OUTRO_VIAL_CHECK:.*?case EVENT_AMBIENT_CHECK:",
                            story, re.S)[0]
    story_cases = story_cases[:story_cases.rindex("case EVENT_AMBIENT_CHECK:")]
    advance = function(story, "bool AdvanceScene(")
    template = Path(__file__).with_name("fel_soak_test.cpp.in").read_text()
    replacements = {
        "EVENT_MAP": event_map,
        "ENUMS": enum(boss, "enum Events :") + "\n" + "\n".join(enum(story, s) for s in
                      ("enum StoryPoints :", "enum StoryEvents :", "enum SunderingSteps :")),
        "CONSTANTS": "\n".join(constants),
        "SCENE": enum(story, "struct SceneLine") + "\n" + enum(story, "std::array<SceneLine, 15> const SunderingScene"),
        "ROSTER": function(helpers, "std::vector<Unit*> GetRaidTargets("),
        "SOAK": "\n".join(function(boss, s) for s in ("void BeginFelNovaSoak()", "void ResolveFelNovaSoak()")),
        "SOAK_CASES": "switch (event) {\n" + soak_cases + "default: break;\n}",
        "FILTER": function(boss, "void FilterTargets("),
        "BURN": function(boss.split("class spell_fta_mannoroth_fel_burn", 1)[1], "void CheckEncounter("),
        "STORY": "template<std::size_t N>\n" + advance + "\n" + "\n".join(function(story, s) for s in
                      ("void FinishOutroWalk(", "void BeginOutroWalk()", "void CheckOutroWalk()")),
        "STORY_CASES": "switch (event) {\n" + story_cases + "default: break;\n}",
    }
    for key, value in replacements.items():
        assert "@" + key + "@" in template
        template = template.replace("@" + key + "@", value)
    folder = ROOT / "Verification"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "soak.cpp").write_text(template)
    (folder / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.25)\n'
        'project(FelSoak LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\nadd_executable(soak soak.cpp)\n')
    for label, args in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1", "--", "/nr:false"]),
        ("run", [folder / "build/Debug/soak.exe"]),
    ):
        result = subprocess.run(list(map(str, args)), capture_output=True)
        (folder / (label + ".log")).write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.stdout[-4500:], result.stderr[-2000:])
    native = result.stdout.decode().strip()
    assert "HealRaid" not in boss and "LUNAR_REFUGE" not in boss and "LUNAR_PULSE" not in boss
    assert "EVENT_FIRE_NOVA" not in boss
    assert "Illidan quietly fills" not in story
    # The supplied portal origin is above the shore. Use the measured walking surface for arrival.
    surface = common.load(ROOT / "Illidan_Surface.json")
    point = re.search(r"OutroWellPosition = \{ ([^}]+)\}", story)[1]
    z = float(point.split(",")[2].strip().removesuffix("f"))
    assert abs(z - surface["navigation"]["selected"]["height"]) < 0.2
    assert "events.ScheduleEvent(EVENT_FEL_NOVA_SOAK, 14s);" in boss
    assert "events.ScheduleEvent(EVENT_FEL_NOVA_SOAK, 20s);" in boss
    assert "Tyrande" not in function(boss, "void BeginFelNovaSoak()")
    cleanup = function(boss, "void ClearEncounterEffects()")
    assert all(s in cleanup for s in ("events.Reset();", "_soakWarning.Clear();", "SPELL_MANNOROTH_FIRE_NOVA"))
    for name in ("void Reset()", "void EnterEvadeMode(", "void JustDied("):
        assert "ClearEncounterEffects();" in function(boss, name)
    pulse = boss.split("class spell_fta_mannoroth_raid_pulse", 1)[1].split("class spell_fta_mannoroth_withering", 1)[0]
    assert "EFFECT_ALL, TARGET_UNIT_DEST_AREA_ENEMY" in pulse
    plan = common.load(ROOT / "Data_Plan.json")
    for entry in plan["tables"]:
        assert common.digest(entry["path"]) == entry["sha256"]
        if entry["name"] != "Spell":
            continue
        rows = {r["ID"]: r for r in entry["rows"]}
        assert (rows[939147]["EffectBasePoints[0]"] + 1) * rows[939147]["CumulativeAura"] == -99
        assert rows[939149]["EffectBasePoints[0]"] + 1 == 200 and rows[939149]["DurationIndex"] == 4
        nova = rows[939148]
        assert nova["EffectBasePoints[0]"] + 1 == 6000 and nova["EffectBasePoints[1]"] + 1 == 250
        assert nova["EffectAuraPeriod[1]"] == 1000 and nova["DurationIndex"] == 1
        assert nova["Targets"] == 64 and nova["ImplicitTargetA[0]"] == nova["ImplicitTargetA[1]"] == 16
        assert nova["EffectRadiusIndex[0]"] == nova["EffectRadiusIndex[1]"] == 12
    for path in CORE:
        delivery.BOSS, delivery.BASE = path, BASE
        delivery.lint()
    path = REPO / "apps/codestyle/codestyle-sql.py"
    tree = ast.parse(path.read_text())
    tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or
                 isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id.endswith("_regex")
                                                  for t in n.targets)]
    scope = dict(error_handler=False, results={})
    exec(compile(tree, str(path), "exec"), scope)
    lint_output = io.StringIO()
    with contextlib.redirect_stdout(lint_output):
        for name in ("multiple_blank_lines_check", "trailing_whitespace_check", "sql_check",
                     "insert_delete_safety_check",
                     "semicolon_check", "backtick_check", "non_innodb_engine_check"):
            scope[name](io.StringIO((REPO / SQL).read_text()), str(SQL))
    assert not scope["error_handler"], lint_output.getvalue()
    (folder / "SQL_Lint.log").write_text(lint_output.getvalue())
    common.save(ROOT / "Verification.json", dict(passed=True, native=native, sql_idempotent=True,
        source_hashes={str(p): common.digest(REPO / p) for p in OWNED}, gameplay_verified=False))
    print(native, flush=True)


def stage():
    files = []
    for label, root in common.SERVERS.items():
        for relative in OWNED:
            target = root / "Source/AzerothCore" / relative
            current = target.read_bytes() if target.exists() else None
            result = (REPO / relative).read_bytes()
            if relative in CORE and current is not None:
                old = subprocess.check_output(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO).decode()
                a, b = old.splitlines(True), result.decode().replace("\r\n", "\n").splitlines(True)
                text = current.decode("utf-8-sig").replace("\r\n", "\n")
                for group in SequenceMatcher(a=a, b=b, autojunk=False).get_grouped_opcodes(3):
                    before = "".join(a[group[0][1]:group[-1][2]])
                    after = "".join(b[group[0][3]:group[-1][4]])
                    if text.count(before) == 1:
                        text = text.replace(before, after, 1)
                    else:
                        assert text.count(after) == 1, (target, "Source mirror drift")
                result = text.replace("\n", "\r\n" if b"\r\n" in current else "\n").encode()
                if current.startswith(b"\xef\xbb\xbf"):
                    result = b"\xef\xbb\xbf" + result
            candidate = ROOT / "Staged" / label / relative
            common.publisher.install_bytes(candidate, result)
            files.append(dict(path=str(candidate), target=str(target), sha256=common.sha(result),
                              before_sha256=common.sha(current) if current is not None else None))
        target = root / "Data/data/sql/updates/pending_db_world" / SQL.name
        files.append(dict(path=str(REPO / SQL), target=str(target), sha256=common.digest(REPO / SQL),
                          before_sha256=common.digest(target) if target.exists() else None))
    common.save(ROOT / "Source_Plan.json", files)
    share = ROOT / "Share"
    for relative in OWNED:
        common.copy(REPO / relative, share / "Source/AzerothCore" / relative)
    common.copy(REPO / SQL, share / "Server/Data/data/sql/updates/pending_db_world" / SQL.name)
    common.copy(REPO / OWNED[-1], share / "README.md")
    plan = common.load(ROOT / "Data_Plan.json")
    for row in plan["tables"] + plan["assets"]:
        if row["label"] == "chromiecraft":
            archive = "Patch-I" if row in plan["tables"] else "patch-ZB"
            common.copy(row["path"], share / "Client_Loose" / archive / row["member"])
        elif row["label"] == "dinklepack":
            common.copy(row["path"], share / "Server/Data/dbc" / (row["name"] + ".dbc"))
    common.save(ROOT / "Server_Baseline.json", {label: common.digest(root / "worldserver.exe")
                                               for label, root in common.SERVERS.items()})
    print("Staged all F:/G: source, SQL, native data and loose share folders", flush=True)


def check_protected(plan):
    for row in plan["protected"]:
        if row["kind"] == "server":
            actual = common.digest(row["path"])
        else:
            with common.Effective(common.CLIENTS[row["label"]]) as effective:
                actual = common.sha(effective.read(row["member"])[0])
        assert actual == row["sha256"], (row["label"], row["member"], "Protected data changed")


def publish():
    checks = common.load(ROOT / "Verification.json")
    assert checks["passed"] and all(common.digest(REPO / p) == h for p, h in checks["source_hashes"].items())
    plan = common.load(ROOT / "Data_Plan.json")
    files = common.load(ROOT / "Source_Plan.json") + [r for r in plan["tables"] if r["kind"] == "server"]
    with common.lease("Burning_Legacy_Bins-build"), common.lease("server-publish"), \
            common.lease("server-dbc-write"), common.lease("client-archive-write"):
        build = delivery.builder().ready()
        common.publisher.closed(("worldserver", "WoW", "WarcraftXLHost"))
        check_protected(plan)
        baseline = common.load(ROOT / "Server_Baseline.json")
        for label, root in common.SERVERS.items():
            assert common.digest(root / "worldserver.exe") in (baseline[label], build["products"]["exe"]["sha256"])
        with common.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cur.fetchone()["n"] == 0
            before = common.load(ROOT / "Database_Deployment_Before.json")
            assert snapshot(cur) in (before, expected(before)), "Database drift"
        for row in files:
            target = Path(row["target"])
            assert common.digest(row["path"]) == row["sha256"]
            assert (common.digest(target) if target.exists() else None) in (row["before_sha256"], row["sha256"])
        for label, root in common.CLIENTS.items():
            with common.Effective(root) as effective:
                for row in plan["tables"] + plan["assets"]:
                    if row["label"] == label:
                        raw = effective.read(row["member"])[0]
                        assert (common.sha(raw) if raw is not None else None) in (row["before_sha256"], row["sha256"])
        common.publisher.ROOT = ROOT
        common.publisher.save = lambda name, value: common.save(ROOT / name, value)
        archives = []
        for label, root in common.CLIENTS.items():
            for suffix, source in (("Patch-I.mpq", plan["tables"]), ("patch-ZB.mpq", plan["assets"])):
                rows = [r for r in source if r["label"] == label and r["before_sha256"] != r["sha256"]]
                if rows:
                    archives.append(common.publisher.publish_archive(label + "_" + suffix,
                                                                      root / "Data" / suffix, rows))
        installed = [common.copy(r["path"], r["target"]) for r in files]
        with common.connect() as conn, conn.cursor() as cur:
            for sql in statements():
                cur.execute(sql)
            assert snapshot(cur) == expected(before)
            conn.commit()
            common.save(ROOT / "Database_After.json", snapshot(cur))
        for root in common.SERVERS.values():
            for suffix, product in build["products"].items():
                installed.append(common.copy(product["path"], root / ("worldserver." + suffix)))
        common.copy(build["products"]["exe"]["path"], ROOT / "Share/Server/worldserver.exe")
        check_protected(plan)
        for label, root in common.CLIENTS.items():
            with common.Effective(root) as effective:
                for row in plan["tables"] + plan["assets"]:
                    if row["label"] == label:
                        assert common.sha(effective.read(row["member"])[0]) == row["sha256"]
        receipt = dict(files=installed, archives=archives, source_head=build["source_head"],
                       worldserver_sha256=build["products"]["exe"]["sha256"], gameplay_verified=False)
        common.save(ROOT / "Published.json", receipt)
        common.save(ROOT / "Share/Deployment.json", receipt)
    print("All three clients and all three F:/G: servers updated and read back", flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("verify", "stage", "build", "publish", "start", "installed"))
    {"verify": verify, "stage": stage, "build": lambda: delivery.builder().build(), "publish": publish,
     "start": delivery.start, "installed": delivery.installed}[parser.parse_args().mode]()
