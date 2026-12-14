"""Scoped raid vehicles, stationary Flame, Shaman balance and guarded multi-root delivery."""
from contextlib import ExitStack
from hashlib import sha1, sha256
import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Raid_Warframes_Startup_20261012")
sys.path.insert(0, str(REPO / "apps/world-discoveries"))
from common import Archive, CLIENTS, DBC, SERVERS, digest, load, save


def module(name, relative):
    sys.path.insert(0, str((REPO / relative).parent))
    spec = importlib.util.spec_from_file_location(name, REPO / relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


delivery = module("raid_archive_delivery", "apps/world-discoveries/deploy.py")
effective = module("raid_effective", "apps/player-effect-bounds/prepare.py")
shaman = module("raid_shaman_fields", "apps/shaman-elemental/prepare.py")
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from verify_database import connect

SQL = REPO / "data/sql/updates/pending_db_world"
RAID_SQL = SQL / "rev_20261012030000_dark_portal_warframes_zz_custom.sql"
BALANCE_SQL = SQL / "rev_20261012040000_shaman_raid_balance_zz_custom.sql"
BIN = Path(r"C:\AzerothCore\Burning_Legacy_Bins\bin\Release")
EDITOR = Path(r"G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor")
LAUNCHER = Path(r"F:\Desktop\Dinklepack\Source\DinkleLauncher")
NEW_SPELLS = {977104: 250433, 977105: 250889, 977106: 251699,
              977107: 251700, 977108: 250434, 977109: 251691}
NOVA_IDS = tuple(range(979510, 979519))
QUAKE_IDS = tuple(range(883258, 883263))
SOURCE_FILES = [Path(p) for p in (
    "src/server/scripts/Custom/lightforged_warframe.cpp",
    "src/server/scripts/Custom/dark_portal_siege.cpp", "src/server/scripts/Custom/DarkPortalSiege.h",
    "src/server/scripts/Spells/spell_shaman.cpp", "apps/lightforged-warframe/native_validation.py")]


def nearest(value):
    return math.floor(value + 0.5)


def patch(raw, reference=None):
    dbc = DBC("Spell", raw)
    missing = [i for i in NOVA_IDS if i not in dbc.rows]
    if missing:
        assert reference is not None, "The older editor needs its missing Fire Nova damage definitions"
        source = DBC("Spell", reference)
        for identifier in missing:
            dbc.put(source.rows[identifier])
    assert not (NEW_SPELLS.keys() & dbc.rows.keys()), "Raid spell ID collision"
    assert dbc.rows[251699]["Effect[1]"] == 0
    shaman.change(dbc, 251699, {
        "AttributesExE": dbc.rows[251699]["AttributesExE"] & ~1,
        "Effect[1]": 6, "EffectAura[1]": 26, "ImplicitTargetA[1]": 1,
        "Description_Lang[0]": "Bathe enemies in front of you in Holy flame, dealing $251700s1 Holy damage "
            "every 0.3 sec for $d. You cannot move while channeling."
    })
    for identifier, donor in NEW_SPELLS.items():
        changes = {}
        if identifier == 977104:
            changes["Description_Lang[0]"] = dbc.rows[donor]["Description_Lang[0]"].replace("250889", "977105")
        elif identifier == 977105:
            changes["EffectBasePoints[0]"] = 1724
        elif identifier == 977106:
            changes["EffectTriggerSpell[0]"] = 977107
            changes["Description_Lang[0]"] = dbc.rows[donor]["Description_Lang[0]"].replace("251700", "977107")
        elif identifier == 977107:
            changes["EffectBasePoints[0]"] = 649
        elif identifier == 977108:
            changes["EffectTriggerSpell[1]"] = 977109
            changes["Description_Lang[0]"] = dbc.rows[donor]["Description_Lang[0]"].replace("251691", "977109")
        elif identifier == 977109:
            changes["EffectBasePoints[0]"] = 2249
        shaman.clone(dbc, donor, identifier, changes)
    tuning = []
    for identifier in NOVA_IDS:
        old = dbc.rows[identifier]
        # BasePoints excludes the first point of the die roll. Scale both endpoints and level growth.
        minimum = nearest((old["EffectBasePoints[0]"] + 1) * 0.85)
        maximum = nearest((old["EffectBasePoints[0]"] + old["EffectDieSides[0]"]) * 0.85)
        changes = {"EffectBasePoints[0]": minimum - 1, "EffectDieSides[0]": maximum - minimum + 1,
                   "EffectRealPointsPerLevel[0]": old["EffectRealPointsPerLevel[0]"] * 0.85}
        tuning.append(dict(id=identifier, before={k: old[k] for k in changes}, after=changes))
        shaman.change(dbc, identifier, changes)
    for identifier in QUAKE_IDS:
        old = dbc.rows[identifier]
        changes = {"EffectBasePoints[0]": nearest((old["EffectBasePoints[0]"] + 1) * 1.1) - 1,
                   "Description_Lang[0]": old["Description_Lang[0]"].replace("6%", "6.6%")}
        tuning.append(dict(id=identifier, before={k: old[k] for k in changes}, after=changes))
        shaman.change(dbc, identifier, changes)
    owned = {251699, *NEW_SPELLS, *NOVA_IDS, *QUAKE_IDS}
    output = dbc.encode()
    check = DBC("Spell", output)
    assert all(check.records[i] == row for i, row in dbc.original_records.items() if i not in owned)
    for identifier in (251699, 977106):
        r = check.rows[identifier]
        assert r["EffectAura[1]"] == 26 and r["ImplicitTargetA[1]"] == 1
        assert not r["AttributesExE"] & 1 and r["AttributesExF"] & 0x8000
        assert r["ChannelInterruptFlags"] == 0
    assert [check.rows[i]["EffectBasePoints[0]"] + 1 for i in QUAKE_IDS] == [33, 50, 83, 110, 143]
    return output, dict(unrelated_records_byte_exact=True, added=sorted(set(NEW_SPELLS) | set(missing)),
                        changed=sorted(owned - NEW_SPELLS.keys()), tuning=tuning)


def statements(path):
    return [s.strip() for s in path.read_text(encoding="utf-8").split(";") if s.strip()]


def balance_sql(reference):
    dbc = DBC("Spell", reference)
    scope = ",".join(map(str, (*NOVA_IDS, *QUAKE_IDS, 251699, *NEW_SPELLS)))
    with connect() as db, db.cursor() as cursor:
        cursor.execute("SELECT * FROM spell_dbc WHERE ID IN (" + scope + ") ORDER BY ID")
        before = cursor.fetchall()
    assert {r["ID"] for r in before} == set(NOVA_IDS + QUAKE_IDS), "Unexpected override ownership"
    save(ROOT / "Rollback/Balance_Overrides.json", before)
    lines = ["-- Update required, pre-existing overrides only. New Warframe spells are supplied by Spell.dbc.\n"]
    for row in before:
        identifier = row["ID"]
        new = dbc.rows[identifier]
        if identifier in NOVA_IDS:
            fields = {"EffectBasePoints_1": new["EffectBasePoints[0]"],
                      "EffectDieSides_1": new["EffectDieSides[0]"],
                      "EffectRealPointsPerLevel_1": new["EffectRealPointsPerLevel[0]"]}
        else:
            fields = {"EffectBasePoints_1": new["EffectBasePoints[0]"],
                      "Description_Lang_enUS": new["Description_Lang[0]"]}
        def literal(value):
            if not isinstance(value, str):
                return str(value)
            escaped = value.replace("'", "''")
            if len(escaped) <= 75:
                return "'" + escaped + "'"
            return "CONCAT(\n        " + ",\n        ".join("'" + escaped[i:i + 75] + "'"
                for i in range(0, len(escaped), 75)) + ")"
        assignments = ",\n    ".join("`" + k + "` = " + literal(v) for k, v in fields.items())
        lines.append(f"UPDATE `spell_dbc` SET {assignments}\nWHERE `ID` = {identifier};\n")
    BALANCE_SQL.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def prepare():
    assert not (ROOT / "Plan.json").exists()
    plan = dict(archives=[], files=[], installed=False)
    def file(label, target, raw):
        staged, backup = ROOT / "Staged" / label, ROOT / "Rollback/Files" / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
            before=digest(target) if target.exists() else None, after=digest(staged)))
    baseline = (SERVERS["dinklepack"] / "Data/dbc/Spell.dbc").read_bytes()
    reference, proof = patch(baseline)
    balance_sql(reference)
    for label, client in CLIENTS.items():
        path = client / "Data/Patch-I.mpq"
        with effective.Effective(client) as current:
            raw, origin = current.read("DBFilesClient\\Spell.dbc")
        output, proof = patch(raw)
        staged = ROOT / "Staged/Archives" / label / "Spell.dbc"
        backup = ROOT / "Rollback/Archives" / label / "Spell.dbc"
        staged.parent.mkdir(parents=True, exist_ok=True)
        backup.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(output)
        backup.write_bytes(raw)
        with Archive(path) as archive:
            before = sha256(archive.read("DBFilesClient\\Spell.dbc")).hexdigest()
        plan["archives"].append(dict(key=label, target=str(path),
            stamp=[path.stat().st_size, path.stat().st_mtime_ns], entries=[dict(member="DBFilesClient\\Spell.dbc",
            path=str(staged), backup=str(backup), before=before, after=digest(staged), proof=proof,
            previous_effective_archive=str(origin))]))
    for label, server in SERVERS.items():
        target = server / "Data/dbc/Spell.dbc"
        output, proof = patch(target.read_bytes())
        file(label + "/Data/dbc/Spell.dbc", target, output)
    for directory in (EDITOR / "WoW Spell Editor/DBC_335_wotlk", EDITOR / "Export", EDITOR / "WoW Spell Editor/Export"):
        target = directory / "Spell.dbc"
        if target.exists():
            output, proof = patch(target.read_bytes(), baseline)
            file("editor/" + str(target.relative_to(EDITOR)), target, output)
    save(ROOT / "Plan.json", plan)
    print(json.dumps(dict(prepared=True, client_archives=len(plan["archives"]), loose_dbcs=len(plan["files"]))))


def sql_check():
    scopes = {"creature_template": "entry IN (999132,999133)",
        "creature_template_model": "CreatureID IN (999132,999133)",
        "creature_template_movement": "CreatureId IN (999132,999133)",
        "creature_template_spell": "CreatureID IN (999132,999133)",
        "npc_spellclick_spells": "npc_entry IN (999132,999133)",
        "spell_script_names": "spell_id BETWEEN 977104 AND 977109",
        "spell_dbc": "ID BETWEEN 979510 AND 979518 OR ID BETWEEN 883258 AND 883262"}
    with connect() as db, db.cursor() as cursor:
        unrelated = {}
        for table, scope in scopes.items():
            cursor.execute(f"CREATE TEMPORARY TABLE `_raid_{table}` LIKE `{table}`")
            cursor.execute(f"INSERT INTO `_raid_{table}` SELECT * FROM `{table}` WHERE {scope}")
            cursor.execute(f"INSERT INTO `_raid_{table}` SELECT * FROM `{table}` WHERE NOT ({scope}) LIMIT 10")
            cursor.execute(f"SELECT * FROM `_raid_{table}` WHERE NOT ({scope})")
            unrelated[table] = cursor.fetchall()
        snapshots = []
        for _ in range(2):
            for path in (RAID_SQL, BALANCE_SQL):
                for sql in statements(path):
                    for table in scopes:
                        sql = sql.replace("`" + table + "`", "`_raid_" + table + "`")
                    cursor.execute(sql)
            current = {}
            for table, scope in scopes.items():
                cursor.execute(f"SELECT * FROM `_raid_{table}` WHERE NOT ({scope})")
                assert cursor.fetchall() == unrelated[table], table
                cursor.execute(f"SELECT * FROM `_raid_{table}` WHERE {scope}")
                current[table] = cursor.fetchall()
            snapshots.append(current)
        assert snapshots[0] == snapshots[1]
        expected = dict(creature_template=2, creature_template_model=2, creature_template_movement=2,
            creature_template_spell=8, npc_spellclick_spells=2, spell_script_names=5, spell_dbc=14)
        assert {k: len(v) for k, v in snapshots[1].items()} == expected
        db.rollback()
    save(ROOT / "Reports/SQL_Check.json", dict(passed=True, idempotent=True, unrelated_rows_preserved=True,
        new_spell_overrides=0, sql_hashes={p.name: digest(p) for p in (RAID_SQL, BALANCE_SQL)}))
    print("SQL: idempotent, unrelated rows preserved; 14 pre-existing overrides, zero new overrides")


def publish(target, raw, label, receipts):
    target = Path(target)
    before = digest(target) if target.exists() else None
    after = sha256(raw).hexdigest()
    if before != after:
        backup = ROOT / "Rollback/Published" / label
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            assert not backup.exists(), backup
            shutil.copy2(target, backup)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".raid-install-tmp")
        temporary.write_bytes(raw)
        assert digest(temporary) == after
        os.replace(temporary, target)
    assert digest(target) == after
    receipts.append(dict(target=str(target), before=before, after=after))


def install():
    delivery.idle()
    plan = load(ROOT / "Plan.json")
    assert not plan["installed"]
    build = load(ROOT / "Reports/Build.json")
    assert build["passed"] and build["binary_sha256"] == digest(BIN / "worldserver.exe")
    assert all(digest(REPO / path) == value for path, value in build["source_hashes"].items())
    assert load(ROOT / "Reports/SQL_Check.json")["passed"]
    for row in plan["files"]:
        assert digest(row["target"]) == row["before"]
    receipts = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-publish", "server-publish.lock",
                     "server-dbc-write", "server-dbc-write.lock"):
            stack.enter_context(delivery.lease(name))
        delivery.idle()
        for archive in plan["archives"]:
            if not archive.get("installed"):
                delivery.archive(ROOT, archive)
                save(ROOT / "Plan.json", plan)
        for row in plan["files"]:
            publish(Path(row["target"]), Path(row["staged"]).read_bytes(),
                Path(row["staged"]).relative_to(ROOT / "Staged"), receipts)
        sources = SOURCE_FILES + [p.relative_to(REPO) for p in Path(__file__).parent.rglob("*")
                                 if p.is_file() and "__pycache__" not in p.parts]
        sources += [RAID_SQL.relative_to(REPO), BALANCE_SQL.relative_to(REPO),
                    Path("tools/DinkleLauncher/src/DatabaseReady.h"), Path("tools/DinkleLauncher/src/main.cpp")]
        for label, server in SERVERS.items():
            for path in sources:
                publish(server / "Source/AzerothCore" / path, (REPO / path).read_bytes(),
                    Path(label) / "Source/AzerothCore" / path, receipts)
            for path in (RAID_SQL, BALANCE_SQL):
                publish(server / "Data/data/sql/updates/db_world" / path.name, path.read_bytes(),
                    Path(label) / "SQL" / path.name, receipts)
            for name in ("worldserver.exe", "worldserver.pdb"):
                publish(server / name, (BIN / name).read_bytes(), Path(label) / name, receipts)
        with connect() as db, db.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
            for path in (RAID_SQL, BALANCE_SQL):
                for sql in statements(path):
                    cursor.execute(sql)
                cursor.execute("INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,'RELEASED',0)",
                    (path.name, sha1(path.read_bytes()).hexdigest().upper()))
            db.commit()
    plan.update(installed=True, published=receipts, binary_sha256=build["binary_sha256"],
                rendered_client_tested=False)
    save(ROOT / "Plan.json", plan)
    print(json.dumps(dict(installed=True, clients=3, servers=3)))


def launcher_install():
    build = load(ROOT / "Reports/Launcher_Build.json")
    binary = ROOT / "BuildLauncher/Release/DinklepackLauncher.exe"
    assert build["passed"] and build["binary_sha256"] == digest(binary)
    assert all(digest(LAUNCHER / path) == value for path, value in build["source_hashes"].items())
    assert subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
        "@(Get-Process DinklepackLauncher -ErrorAction SilentlyContinue).Count"], text=True).strip() == "0"
    receipts = []
    with delivery.lease("server-publish"), delivery.lease("server-publish.lock"):
        for label, server in SERVERS.items():
            publish(server / binary.name, binary.read_bytes(), Path(label) / binary.name, receipts)
            for relative in build["source_hashes"]:
                publish(server / "Source/DinkleLauncher" / relative, (LAUNCHER / relative).read_bytes(),
                    Path(label) / "Source/DinkleLauncher" / relative, receipts)
            for relative in ("tools/DinkleLauncher/CMakeLists.txt", "tools/DinkleLauncher/src/main.cpp",
                             "tools/DinkleLauncher/src/DatabaseReady.h",
                             "tools/DinkleLauncher/tests/DatabaseReadyTests.cpp"):
                publish(server / "Source/AzerothCore" / relative, (REPO / relative).read_bytes(),
                    Path(label) / "Source/AzerothCore" / relative, receipts)
    save(ROOT / "Reports/Launcher_Installed.json", dict(passed=True, published=receipts,
        version=build["version"], binary_sha256=build["binary_sha256"]))
    print("Launcher 1.8.32 installed and hash-verified in all three server packs")


def source_files():
    return SOURCE_FILES + [p.relative_to(REPO) for p in Path(__file__).parent.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts] + [RAID_SQL.relative_to(REPO),
        BALANCE_SQL.relative_to(REPO), Path("tools/DinkleLauncher/CMakeLists.txt"),
        Path("tools/DinkleLauncher/src/main.cpp"), Path("tools/DinkleLauncher/src/DatabaseReady.h"),
        Path("tools/DinkleLauncher/tests/DatabaseReadyTests.cpp")]


def source_sync():
    """Publish final validation/docs without replacing any running executable or open client archive."""
    receipts = []
    with delivery.lease("server-publish"), delivery.lease("server-publish.lock"):
        for label, server in SERVERS.items():
            for path in source_files():
                publish(server / "Source/AzerothCore" / path, (REPO / path).read_bytes(),
                    Path("final-source") / label / path, receipts)
    save(ROOT / "Reports/Final_Source.json", dict(passed=True, published=receipts))
    print("Final source and validation files synchronized to all three server packs")


def verify():
    plan = load(ROOT / "Plan.json")
    assert plan["installed"]
    build = load(ROOT / "Reports/Build.json")
    launcher = load(ROOT / "Reports/Launcher_Build.json")
    assert all(digest(REPO / p) == value for p, value in build["source_hashes"].items())
    for label, server in SERVERS.items():
        assert digest(server / "worldserver.exe") == build["binary_sha256"], label
        assert digest(server / "DinklepackLauncher.exe") == launcher["binary_sha256"], label
        for path in source_files():
            assert digest(server / "Source/AzerothCore" / path) == digest(REPO / path), (label, path)
        for path, value in launcher["source_hashes"].items():
            assert digest(server / "Source/DinkleLauncher" / path) == value, (label, path)
        for path in (RAID_SQL, BALANCE_SQL):
            assert digest(server / "Data/data/sql/updates/db_world" / path.name) == digest(path)
    for row in plan["files"]:
        assert digest(row["target"]) == row["after"], row["target"]
    for row in plan["archives"]:
        with Archive(row["target"]) as archive:
            for entry in row["entries"]:
                assert sha256(archive.read(entry["member"])).hexdigest() == entry["after"]
        with effective.Effective(CLIENTS[row["key"]]) as current:
            raw, _ = current.read("DBFilesClient\\Spell.dbc")
            assert sha256(raw).hexdigest() == row["entries"][0]["after"]
    dbc = DBC("Spell", (SERVERS["dinklepack"] / "Data/dbc/Spell.dbc").read_bytes())
    with connect() as db, db.cursor() as cursor:
        cursor.execute("SELECT * FROM spell_dbc WHERE ID BETWEEN 979510 AND 979518 "
            "OR ID BETWEEN 883258 AND 883262")
        rows = cursor.fetchall()
        assert len(rows) == 14
        for row in rows:
            expected = dbc.rows[row["ID"]]
            assert row["EffectBasePoints_1"] == expected["EffectBasePoints[0]"]
            if row["ID"] in NOVA_IDS:
                assert row["EffectDieSides_1"] == expected["EffectDieSides[0]"]
                assert math.isclose(row["EffectRealPointsPerLevel_1"],
                    expected["EffectRealPointsPerLevel[0]"], rel_tol=1e-6, abs_tol=1e-6)
        cursor.execute("SELECT ID FROM spell_dbc WHERE ID BETWEEN 977104 AND 977109 OR ID=251699")
        assert not cursor.fetchall(), "Unexpected duplicate Warframe override"
        for path in (RAID_SQL, BALANCE_SQL):
            cursor.execute("SELECT hash FROM updates WHERE name=%s", (path.name,))
            assert cursor.fetchone()["hash"].upper() == sha1(path.read_bytes()).hexdigest().upper()
        cursor.execute("SELECT id FROM acore_auth.account WHERE username IN "
            "('CLASSFIX220261012','WARFRAME20261012')")
        assert not cursor.fetchall(), "Disposable test account remains"
        cursor.execute("SELECT guid FROM acore_characters.characters WHERE name='Raidmechtest'")
        assert not cursor.fetchall(), "Disposable raid tester remains"
    tests = {}
    for name in ("Native_Validation", "Raid_Native", "Raid_Edges"):
        report = load(ROOT / "Reports" / (name + ".json"))
        assert report["passed"], name
        tests[name] = len(report["tests"])
    save(ROOT / "Reports/Installed_Verification.json", dict(passed=True, servers=3, clients=3,
        loose_dbc_copies=len(plan["files"]), native_tests=tests, launcher_checks=launcher["checks"],
        binary_sha256=build["binary_sha256"], launcher_sha256=launcher["binary_sha256"],
        rendered_client_tested=False, full_raid_playtest=False))
    print("Verified all server/client/editor/source copies and live SQL; native checks:", tests)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "sql-check", "install", "launcher-install",
                                         "source-sync", "verify"))
    {"prepare": prepare, "sql-check": sql_check, "install": install,
     "launcher-install": launcher_install, "source-sync": source_sync,
     "verify": verify}[parser.parse_args().action]()
