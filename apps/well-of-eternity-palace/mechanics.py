"""Verify, build and narrowly deploy the Queen/blade/Mannoroth encounter changes."""
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
import argparse
import ast
import contextlib
import io
import re
import subprocess

from mechanics_data import common, REPO, ROOT, BLADE, SKIN

BASE = "8f62444380063eb65bd6d915ea129f120ebe5a3f"
FOLDER = Path("src/server/scripts/Custom/WellOfEternity")
CORE = [FOLDER / p for p in ("boss_fta_azshara.cpp", "boss_fta_mannoroth.cpp", "well_of_eternity_raid.h")]
SQL = Path("data/sql/updates/pending_db_world/rev_20261011020000_mannoroth_allies_zz_custom.sql")
GEOMETRY = FOLDER / "MannorothFirestorm.h"
OWNED = CORE + [GEOMETRY, SQL] + [Path("apps/well-of-eternity-palace") / p for p in
    ("mechanics.py", "mechanics_data.py", "mechanics_test.cpp.in", "firestorm_test.cpp.in", "ally_test.cpp.in",
     "portal_assets.py", "portal_native.cpp.in", "Mechanics.md")]
helpers = common.module("well_mechanics_helpers", REPO / "apps/well-of-eternity-palace/perotharn_eyes.py")
helpers.ROOT = ROOT


def statements():
    return [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", (REPO / SQL).read_text()).split(";") if s.strip()]


def snapshot(cursor):
    result = {}
    for table, predicate in (
        ("spell_script_names", "spell_id IN (939147,939148,939149,939150,939151)"),
        ("spell_linked_spell", "spell_trigger=939148"),
        ("spell_dbc", "ID IN (939147,939148,939149,939150,939151,939152,939153,977016)"),
        ("creature_equip_template", "CreatureID=939007"),
        ("creature", "id=939007 AND map=939"),
        ("gameobject_template", "entry=939003"),
    ):
        cursor.execute(f"SELECT * FROM {table} WHERE {predicate}")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def assert_database(state):
    assert {(r["spell_id"], r["ScriptName"]) for r in state["spell_script_names"]} == {
        (939147, "spell_fta_mannoroth_raid_pulse"), (939147, "spell_fta_mannoroth_withering_flames"),
        (939148, "spell_fta_mannoroth_raid_pulse"),
        (939150, "spell_fta_mannoroth_raid_pulse"), (939151, "spell_fta_mannoroth_raid_pulse")}
    assert [(r["spell_trigger"], r["spell_effect"], r["type"]) for r in state["spell_linked_spell"]] == [
        (939148, 977016, 0)]
    assert state["spell_dbc"] == common.load(ROOT / "Existing_Visual_Override.json")
    assert [(r["CreatureID"], r["ID"], r["ItemID1"], r["ItemID2"], r["ItemID3"])
            for r in state["creature_equip_template"]] == [(939007, 1, 0, 0, 77364)]
    assert state["creature"] and all(r["equipment_id"] == 1 for r in state["creature"])
    assert len(state["gameobject_template"]) == 1
    portal = state["gameobject_template"][0]
    assert portal["type"] == 5 and portal["displayId"] == 939153 and portal["size"] == 0.25


def lint():
    diagnostics = []
    for language, paths in (("cpp", CORE + [GEOMETRY]), ("sql", [SQL])):
        path = REPO / f"apps/codestyle/codestyle-{language}.py"
        tree = ast.parse(path.read_text())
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
                for content in (old, (REPO / relative).read_text()):
                    scope.update(error_handler=False, results={})
                    out = io.StringIO()
                    with contextlib.redirect_stdout(out):
                        scope[check](io.StringIO(content), str(relative))
                    outputs.append(Counter(re.sub(r"(?i)(line[: ]+)[0-9]+", r"\1N", out.getvalue()).splitlines()))
                added = outputs[1] - outputs[0]
                if language == "sql" and check == "insert_delete_safety_check" and added:
                    # The SQL guide requires DELETE/INSERT; its generic linter rejects all template
                    # DELETEs. This private, previously absent ID is explicitly checked before SQL runs.
                    expected = Counter({
                        f"❌ Entries from gameobject_template should not be deleted! {relative} at line N": 1,
                        "If this error is intended, please notify a maintainer": 1})
                    assert added == expected, added
                    diagnostics.append(dict(path=str(relative), check=check,
                        exception="New encounter-owned gameobject template 939003; no existing template overwritten"))
                    added.clear()
                assert not added, (relative, check, added)
                if outputs[1]:
                    diagnostics.append(dict(path=str(relative), check=check, baseline=True))
    subprocess.run(["git", "diff", "--check"], cwd=REPO, check=True)
    common.save(ROOT / "Lint.json", dict(passed=True, baseline_diagnostics=diagnostics))


def verify():
    lint()
    queen, boss = [(REPO / p).read_text() for p in CORE[:2]]
    function = helpers.function
    fixture = Path(__file__).with_name("mechanics_test.cpp.in").read_text()
    positions = queen[queen.index("std::array<Position, 2> const TeleportPositions"):
                      queen.index("constexpr uint32 SpellTeleportVisual")]
    replacements = {"GEOMETRY": (REPO / FOLDER / "AzsharaRayGeometry.h").as_posix(), "POSITIONS": positions,
                    "FIRESTORM_HEADER": (REPO / GEOMETRY).as_posix(),
                    "TELEPORT": function(queen, "void TryTeleport()"),
                    "FILTER": function(boss, "void FilterTargets("),
                    "FIRESTORM_FILTER": function(boss, "void FilterFirestormTargets("),
                    "AURA": function(boss, "void CheckEncounter(")}
    for key, value in replacements.items():
        fixture = fixture.replace("@" + key + "@", value)
    folder = ROOT / "Verification"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "mechanics.cpp").write_text(fixture)
    spiral = Path(__file__).with_name("firestorm_test.cpp.in").read_text()
    event_map = "\n".join((REPO / p).read_text() for p in
                          ("src/common/Utilities/EventMap.h", "src/common/Utilities/EventMap.cpp"))
    event_map = re.sub(r'#include "(?:Define|Duration|EventMap|Random).h"', '', event_map)
    replacements = {
        "FIRESTORM_HEADER": (REPO / GEOMETRY).as_posix(), "EVENT_MAP": event_map,
        "ENUMS": "\n".join(function(boss, token) + ";" for token in ("enum Events :", "enum Phase :")),
        "MEMBERS": boss[boss.index("struct FirestormCircle"):boss.index("std::vector<ObjectGuid> _powerUps")],
        "METHODS": "\n".join(function(boss, token) for token in ("void WarnFirestorm()", "void ResolveFirestorm()")),
    }
    for key, value in replacements.items():
        spiral = spiral.replace("@" + key + "@", value)
    (folder / "firestorm.cpp").write_text(spiral)
    ally = Path(__file__).with_name("ally_test.cpp.in").read_text()
    actor = boss[boss.index("struct npc_fta_finale_ally"):]
    replacements = {
        "EVENT_MAP": event_map,
        "ENUMS": "\n".join(function(boss, token) + ";" for token in ("enum Events :", "enum LocalData :")),
        "METHODS": "\n".join(function(actor, token) for token in
            ("void SetGUID(", "void UpdateAI(", "void ShootPortalDemon(", "void MaintainPortalChannel()",
             "Creature* Opponent()", "void StopFinaleCombat()")),
    }
    for key, value in replacements.items():
        ally = ally.replace("@" + key + "@", value)
    (folder / "allies.cpp").write_text(ally)
    (folder / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.25)\n'
        'project(WellMechanics LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\n'
        'add_executable(mechanics mechanics.cpp)\n'
        'add_executable(firestorm firestorm.cpp)\n'
        'add_executable(allies allies.cpp)\n'
        'target_compile_definitions(mechanics PRIVATE _USE_MATH_DEFINES)\n'
        'target_compile_definitions(firestorm PRIVATE _USE_MATH_DEFINES)\n')
    native_results = []
    for label, args in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1", "--", "/nr:false"]),
        ("run", [folder / "build/Debug/mechanics.exe"]),
        ("run-firestorm", [folder / "build/Debug/firestorm.exe"]),
        ("run-allies", [folder / "build/Debug/allies.exe"]),
    ):
        result = subprocess.run(list(map(str, args)), capture_output=True)
        (folder / (label + ".log")).write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.stdout[-3500:], result.stderr[-1000:])
        if label.startswith("run"):
            native_results.append(result.stdout.decode().strip())
    begin = function(queen, "void BeginRay()")
    assert begin.index("TryTeleport();") < begin.index("RandomPalaceTarget") < begin.index("_rayOrigins.fill")
    assert "HasPalacePlayer()" in function(queen, "void UpdateAI(")
    assert "PalaceCenter" in function(queen, "bool HasPalacePlayer()")
    # Apart from the captured origin and room boundary, all accepted ray/bomb behavior stays byte-for-byte.
    old = subprocess.check_output(["git", "show", BASE + ":" + CORE[0].as_posix()], cwd=REPO).decode()
    for signature in ("void FilterRayTargets(", "void FireRay()", "void EndRay()"):
        assert function(queen, signature) == function(old, signature)
    assert queen[queen.index("struct npc_fta_enchanted_magus"):] == old[old.index("struct npc_fta_enchanted_magus"):]
    assert boss.count("events.ScheduleEvent(EVENT_FIRE_NOVA, 20s);") == 2
    assert boss.count("events.ScheduleEvent(EVENT_WITHERING_FLAMES, 15s);") == 2
    for signature in ("void Reset()", "void EnterEvadeMode(", "void JustDied("):
        assert "ClearEncounterEffects();" in function(boss, signature)
    cleanup = function(boss, "void ClearEncounterEffects()")
    assert all(token in cleanup for token in ("events.Reset();", "_warnings.Clear(*me);", "_firestorm.clear();",
                                               "RemoveAurasDueToSpell(SPELL_MANNOROTH_PIERCED_ARMOR)"))
    embed = function(boss, "void EmbedBlade(")
    assert embed.index("BladeImpactDistance") < embed.index("_phase = PHASE_EXPOSED;")
    assert embed.index("blade->CastCustomSpell") < embed.index("DoCastSelf(SPELL_MANNOROTH_PIERCED_ARMOR, true)")
    assert boss.count("TextEmote(") == 2 and "EMOTE_FEL_FIRESTORM" not in boss and "EMOTE_FELGUARD_PORTAL" not in boss
    assert "events.ScheduleEvent(EVENT_PORTAL_WAVE, 8s);" in function(boss, "void JustEngagedWith(")
    assert "EVENT_PORTAL_WAVE" not in embed  # Sword impact cannot start a duplicate wave loop.
    assert "portal->Delete();" in cleanup and "_portals.fill(ObjectGuid::Empty)" in cleanup
    plan = common.load(ROOT / "Data_Plan.json")
    for row in plan["tables"]:
        table = common.DBC(row["name"], Path(row["path"]).read_bytes())
        assert common.digest(row["path"]) == row["sha256"] and row["unrelated_records_exact"]
        if row["name"] == "Spell":
            wound, nova = table.rows[939147], table.rows[939148]
            assert wound["EffectBasePoints[0]"] + 1 == -3 and wound["CumulativeAura"] == 22
            assert wound["EffectAura[0]"] == 118 and wound["EffectMiscValue[0]"] == 127
            assert nova["EffectBasePoints[0]"] + 1 == 4500 and nova["EffectRadiusIndex[0]"] == 12
            assert nova["SpellVisualID[0]"] == 0  # The cast link owns the single visual.
            assert table.rows[920089]["EffectTriggerSpell[0]"] == 920090
            assert table.rows[920090]["EffectBasePoints[1]"] == 649
            pierced = table.rows[939149]
            assert pierced["EffectBasePoints[0]"] + 1 == 100 and pierced["DurationIndex"] == 3
            assert pierced["EffectAura[0]"] == 87 and pierced["EffectMiscValue[0]"] == 127
            assert pierced["ImplicitTargetA[0]"] == 1 and pierced["Effect[1]"] == 0
            shot, channel = table.rows[939152], table.rows[939153]
            assert shot["EffectBasePoints[0]"] == 6499 and shot["DefenseType"] == 3 and shot["Speed"] == 40.0
            assert shot["EquippedItemClass"] == 2 and shot["EquippedItemSubclass"] & 4
            assert channel["Effect[0]"] == 3 and channel["ImplicitTargetA[0]"] == 23
            assert channel["DurationIndex"] == 21 and channel["AttributesEx"] & 4
            assert channel["SpellVisualID[0]"] == 9132 and channel["ChannelInterruptFlags"] == 0
            for spell_id, damage in ((939150, 5125), (939151, 6500)):
                blast = table.rows[spell_id]
                assert blast["EffectBasePoints[0]"] + 1 == damage and blast["EffectDieSides[0]"] == 1
                assert blast["ImplicitTargetA[0]"] == 16 and blast["EffectRadiusIndex[0]"] == 8
                assert blast["SpellVisualID[0]"] == 939150 and blast["SchoolMask"] == 4
        elif row["name"] == "SpellVisual":
            assert table.rows[939150]["InstantAreaKit"] == 939150
        elif row["name"] == "SpellRadius":
            assert table.rows[8]["Radius"] == table.rows[8]["RadiusMax"] == 5.0
        elif row["name"] == "SpellVisualKit":
            assert table.rows[939150]["WorldEffect"] == 939150
        elif row["name"] == "SpellVisualEffectName":
            effect = table.rows[939150]
            assert effect["AreaEffectSize"] == 5.0 and abs(effect["Scale"] - 0.1) < 1e-6
            assert effect["FileName"] == r"SPELLS\MassiveExplosions\Fel.mdx"
        elif row["name"] == "GameObjectDisplayInfo":
            assert table.rows[939153]["ModelName"] == r"Spells\FTAWell\FelPortal\FelPortal.mdx"
    with common.connect() as connection, connection.cursor() as cursor:
        before = snapshot(cursor)
        assert not before["gameobject_template"], "Private portal ID already allocated; review before replacing"
        assert not before["creature_equip_template"], "Tyrande equipment changed since audit"
        for _ in range(2):
            for sql in statements():
                cursor.execute(sql)
            assert_database(snapshot(cursor))
        connection.rollback()
        assert snapshot(cursor) == before
        common.save(ROOT / "Database_Before.json", before)
    common.save(ROOT / "Verification.json", dict(passed=True, native=native_results,
        sql_idempotence_and_rollback=True, source_hashes={str(p): common.digest(REPO / p) for p in OWNED},
        gameplay_verified=False))
    print("\n".join(native_results), flush=True)


def stage():
    files = []
    for label, root in common.SERVERS.items():
        for relative in OWNED:
            target = root / "Source/AzerothCore" / relative
            current = target.read_bytes() if target.exists() else None
            result = (REPO / relative).read_bytes()
            if relative in CORE + [GEOMETRY] and current is not None:
                old = subprocess.check_output(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO).decode()
                a, b = old.splitlines(True), result.decode().replace("\r\n", "\n").splitlines(True)
                text = current.decode("utf-8-sig").replace("\r\n", "\n")
                for group in SequenceMatcher(a=a, b=b, autojunk=False).get_grouped_opcodes(3):
                    before = "".join(a[group[0][1]:group[-1][2]])
                    after = "".join(b[group[0][3]:group[-1][4]])
                    if text.count(before) == 1:
                        text = text.replace(before, after, 1)
                    else:
                        assert text.count(after) == 1, (target, "Unreviewed mirror drift")
                result = text.replace("\n", "\r\n" if b"\r\n" in current else "\n").encode()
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
    print(f"Staged {len(files)} source and SQL destinations plus loose client files", flush=True)


def protected(plan):
    for row in plan["protected"]:
        if row["kind"] == "server":
            actual = common.digest(row["path"])
        else:
            with common.Effective(common.CLIENTS[row["label"]]) as effective:
                actual = common.sha(effective.read(row["member"])[0])
        assert actual == row["sha256"], (row["label"], row["member"], "Protected table changed")


def publish():
    checks = common.load(ROOT / "Verification.json")
    assert checks["passed"] and all(common.digest(REPO / p) == sha for p, sha in checks["source_hashes"].items())
    build = helpers.builder().ready()
    plan = common.load(ROOT / "Data_Plan.json")
    files = common.load(ROOT / "Source_Plan.json") + [r for r in plan["tables"] if r["kind"] == "server"]
    with common.lease("server-publish"), common.lease("server-dbc-write"), common.lease("client-archive-write"):
        common.publisher.closed(("worldserver", "WoW", "WarcraftXLHost"))
        protected(plan)
        with common.connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
            current = snapshot(cursor)
            assert current == common.load(ROOT / "Database_Before.json"), "Database changed since verification"
        for row in files:
            target = Path(row["target"])
            assert common.digest(row["path"]) == row["sha256"]
            assert (common.digest(target) if target.exists() else None) in (row["before_sha256"], row["sha256"])
        common.publisher.ROOT = ROOT
        common.publisher.save = lambda name, value: common.save(ROOT / name, value)
        archives = []
        for label, root in common.CLIENTS.items():
            for suffix, source in (("Patch-I.mpq", plan["tables"]), ("patch-ZB.mpq", plan["assets"])):
                rows = [r for r in source if r["label"] == label and r["before_sha256"] != r["sha256"]]
                if not rows:
                    continue
                archives.append(common.publisher.publish_archive(label + "_" + suffix, root / "Data" / suffix, rows))
        installed = [common.copy(r["path"], r["target"]) for r in files]
        with common.connect() as connection, connection.cursor() as cursor:
            for sql in statements():
                cursor.execute(sql)
            after = snapshot(cursor)
            assert_database(after)
            connection.commit()
            common.save(ROOT / "Database_After.json", after)
        for root in common.SERVERS.values():
            for suffix, product in build["products"].items():
                installed.append(common.copy(product["path"], root / f"worldserver.{suffix}"))
        protected(plan)
        common.save(ROOT / "Published.json", dict(files=installed, archives=archives,
            source_head=build["source_head"], worldserver_sha256=build["products"]["exe"]["sha256"],
            gameplay_verified=False))
    print("Published all three client archives, three servers and live spell bindings", flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("verify", "stage", "build", "publish", "start", "installed"))
    {"verify": verify, "stage": stage, "build": lambda: helpers.builder().build(), "publish": publish,
     "start": helpers.start, "installed": helpers.installed}[parser.parse_args().mode]()
