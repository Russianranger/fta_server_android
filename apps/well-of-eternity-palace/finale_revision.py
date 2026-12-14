"""Scoped follow-up: ranged bat-rider combat, dressed Varo'then, low native warning filaments."""
from pathlib import Path
from difflib import SequenceMatcher
import argparse
import re
import subprocess

import finale as previous
from finale_revision_assets import ROOT, CIRCLES, common, prepare as prepare_assets, verify_animation

REPO = common.REPO
BASE = "e8ed64b68e4bd9ef91732a8d2278945d4abc98ea"
FOLDER = Path("src/server/scripts/Custom/WellOfEternity")
CORE = [FOLDER / "boss_fta_mannoroth.cpp"]
SQL = Path("data/sql/updates/pending_db_world/rev_20261011040000_well_finale_riders_varothen_zz_custom.sql")
OWNED = CORE + [SQL] + [Path("apps/well-of-eternity-palace") / p for p in (
    "finale_revision.py", "finale_revision_assets.py", "bat_rider_test.cpp.in", "Finale_Revision.md")]
delivery, helpers = previous.delivery, previous.helpers
for module in (previous, delivery):
    module.ROOT, module.BASE, module.CORE, module.SQL, module.OWNED = ROOT, BASE, CORE, SQL, OWNED
helpers.ROOT = ROOT


def statements():
    content = re.sub(r"(?m)^\s*--.*$", "", (REPO / SQL).read_text())
    return [s.strip() for s in content.split(";") if s.strip() and
            s.strip().upper() not in ("START TRANSACTION", "COMMIT")]


def snapshot(cursor):
    result = {}
    for table, where in (("mod_dress_npc_outfit", "entry BETWEEN 939000 AND 939100"),
                         ("creature_template_model", "CreatureID BETWEEN 939000 AND 939100"),
                         ("creature_template", "entry BETWEEN 939000 AND 939100"),
                         ("creature_equip_template", "CreatureID IN (939004,939042)"),
                         ("spell_dbc", "ID BETWEEN 939147 AND 939154")):
        cursor.execute(f"SELECT * FROM {table} WHERE {where}")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def assert_database(state):
    before = common.load(ROOT / "Database_Before.json")
    for table in ("creature_template", "creature_equip_template", "spell_dbc"):
        assert state[table] == before[table]
    for table, key in (("mod_dress_npc_outfit", "entry"), ("creature_template_model", "CreatureID")):
        assert [r for r in state[table] if r[key] != 939004] == [r for r in before[table] if r[key] != 939004]
    outfit = next(r for r in state["mod_dress_npc_outfit"] if r["entry"] == 939004)
    donor = next(r for r in before["mod_dress_npc_outfit"] if r["entry"] == 939037)
    assert outfit == dict(donor, entry=939004)
    model = next(r for r in state["creature_template_model"] if r["CreatureID"] == 939004)
    original = next(r for r in before["creature_template_model"] if r["CreatureID"] == 939004)
    assert model == dict(original, CreatureDisplayID=55, DisplayScale=1.3)


delivery.snapshot, delivery.assert_database, delivery.statements = snapshot, assert_database, statements


def prepare():
    ROOT.mkdir(parents=True, exist_ok=True)
    prepare_assets()
    tables, protected = [], []
    for kind, roots in (("client", common.CLIENTS), ("server", common.SERVERS)):
        for label, root in roots.items():
            effective = common.Effective(root) if kind == "client" else None
            try:
                if effective:
                    effective.__enter__()
                def read(name):
                    return effective.read("DBFilesClient\\" + name + ".dbc")[0] if effective else (
                        root / "Data/dbc" / (name + ".dbc")).read_bytes()
                raw = read("CreatureModelData")
                old, table = common.DBC("CreatureModelData", raw), common.DBC("CreatureModelData", raw)
                for identity in CIRCLES:
                    table.put(dict(table.rows[identity], GeoBoxMinZ=0.0, GeoBoxMaxZ=.5))
                result = table.encode()
                parsed = common.DBC("CreatureModelData", result)
                assert all(parsed.records[i] == row for i, row in old.records.items() if i not in CIRCLES)
                path = ROOT / "DBCs" / ("CreatureModelData_" + common.sha(result) + ".dbc")
                common.publisher.install_bytes(path, result)
                tables.append(dict(kind=kind, label=label, name="CreatureModelData",
                                   member=r"DBFilesClient\CreatureModelData.dbc", path=str(path),
                                   target=str(root / ("Data/Patch-I.mpq" if effective else "Data/dbc/CreatureModelData.dbc")),
                                   before_sha256=common.sha(raw), sha256=common.sha(result), unrelated_records_exact=True))
                # No spells, display identities or item artwork are modified by this revision.
                for name in ("Spell", "CreatureDisplayInfo", "CreatureDisplayInfoExtra", "ItemDisplayInfo",
                             "GameObjectDisplayInfo", "SpellVisual", "SpellVisualKit", "SpellVisualEffectName"):
                    protected.append(dict(kind=kind, label=label, member="DBFilesClient\\" + name + ".dbc",
                                          path=str(root / "Data/dbc" / (name + ".dbc")), sha256=common.sha(read(name))))
            finally:
                if effective:
                    effective.__exit__(None, None, None)
    common.save(ROOT / "Data_Plan.json", dict(tables=tables, assets=common.load(ROOT / "Circle_Assets.json"),
                                             protected=protected))
    print("Prepared circle-bound DBC changes for all six locations; spell data preserved", flush=True)


def native_tests():
    results = previous.native_tests()
    boss = (REPO / CORE[0]).read_text()
    event_map = "\n".join((REPO / p).read_text() for p in
                          ("src/common/Utilities/EventMap.h", "src/common/Utilities/EventMap.cpp"))
    event_map = re.sub(r'#include "(?:Define|Duration|EventMap|Random).h"', '', event_map)
    function = helpers.function
    text = Path(__file__).with_name("bat_rider_test.cpp.in").read_text()
    values = {"EVENT_MAP": event_map,
              "ENUMS": "\n".join(function(boss, token) + ";" for token in
                                 ("enum Events :", "enum LocalData :", "enum LocalActions :")),
              "RIDER": function(boss, "struct npc_fta_finale_bat_rider") + ";"}
    for key, value in values.items():
        text = text.replace("@" + key + "@", value)
    folder = ROOT / "Verification"
    (folder / "riders.cpp").write_text(text)
    with (folder / "CMakeLists.txt").open("a") as file:
        file.write("add_executable(riders riders.cpp)\n")
    for label, args in (
        ("rider-configure", ["cmake", "-S", folder, "-B", folder / "build"]),
        ("rider-build", ["cmake", "--build", folder / "build", "--config", "Debug", "--target", "riders",
                         "--parallel", "1", "--", "/nr:false"]),
        ("rider-run", [folder / "build/Debug/riders.exe"])):
        run = subprocess.run(list(map(str, args)), capture_output=True)
        (folder / (label + ".log")).write_bytes(run.stdout + run.stderr)
        assert run.returncode == 0, (label, run.stdout[-4500:], run.stderr[-1500:])
        if label == "rider-run":
            results.append(run.stdout.decode().strip())
    assert "DoAction(ACTION_START_BAT_RIDER_COMBAT)" in function(boss, "void JustEngagedWith(")
    return results


def verify():
    previous.lint()
    results = native_tests()
    verify_animation()
    plan = common.load(ROOT / "Data_Plan.json")
    for row in plan["tables"] + plan["assets"]:
        assert common.digest(row["path"]) == row["sha256"]
        if row["member"].endswith(".m2"):
            assert common.load(Path(row["path"]).with_suffix(".contract.json"))["passed"]
    assert len(plan["assets"]) == 84 and len(plan["tables"]) == 6
    delivery.protected(plan)
    with common.connect() as conn, conn.cursor() as cur:
        before = snapshot(cur)
        common.save(ROOT / "Database_Before.json", before)
        conn.begin()
        try:
            for _ in range(2):
                for statement in statements():
                    cur.execute(statement)
                assert_database(snapshot(cur))
        finally:
            conn.rollback()
        assert snapshot(cur) == before
    # Check every outfit display against the maintained DBC, not just the shared champion outfit.
    items = common.DBC("ItemDisplayInfo", (common.SERVERS["dinklepack"] / "Data/dbc/ItemDisplayInfo.dbc").read_bytes())
    extra = common.DBC("CreatureDisplayInfoExtra", (
        common.SERVERS["dinklepack"] / "Data/dbc/CreatureDisplayInfoExtra.dbc").read_bytes()).rows[939007]
    assert all(not extra[f"NPCItemDisplay[{i}]"] or extra[f"NPCItemDisplay[{i}]"] in items.rows for i in range(11))
    configs = {}
    for root in list(common.CLIENTS.values()) + list(common.SERVERS.values()):
        for path in [root / "WarcraftXL.cfg"] + list((root / "configs").glob("*.conf")):
            if path.is_file():
                configs[str(path)] = common.digest(path)
    common.save(ROOT / "Protected_Configs.json", configs)
    common.save(ROOT / "Verification.json", dict(passed=True, native=results, sql_idempotent=True,
        rollback_verified=True, source_hashes={str(p): common.digest(REPO / p) for p in OWNED}, gameplay_verified=False))
    print("\n".join(results) + "\nNative models, preserved tables and SQL rollback/idempotence passed", flush=True)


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
        elif row["label"] == "dinklepack":
            common.copy(row["path"], ROOT / "Share/Server/Data/dbc" / Path(row["target"]).name)
    print(f"Staged {len(files)} source/SQL destinations and the loose share payload", flush=True)


def publish():
    assert all(common.digest(p) == sha for p, sha in common.load(ROOT / "Protected_Configs.json").items())
    delivery.publish()
    common.copy(helpers.builder().ready()["products"]["exe"]["path"], ROOT / "Share/Server/worldserver.exe")
    assert all(common.digest(p) == sha for p, sha in common.load(ROOT / "Protected_Configs.json").items())


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "verify", "stage", "build", "publish", "start", "installed"))
    {"prepare": prepare, "verify": verify, "stage": stage, "build": lambda: helpers.builder().build(),
     "publish": publish, "start": helpers.start, "installed": helpers.installed}[parser.parse_args().mode]()
