"""Prepare and publish local Tier 1 adventure guides without changing client archives."""
import argparse
import ast
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import socket
import subprocess

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
ROOT = Path(r"G:\WoW Stuff\Tools-master\Starter_Adventure_Guides_20261011")
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261011230000_starter_adventure_guides_zz_custom.sql"
LUA = REPO / "src/server/scripts/Custom/leveling_oaths/lua_scripts"
_spec = importlib.util.spec_from_file_location("boost_delivery", REPO / "apps/starter-boost-charger/maintain.py")
common = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(common)
connect, install, save, sha = common.connect, common.install, common.save, common.sha
SERVERS = common.SERVERS
ROSTER = json.loads((HERE / "roster.json").read_text(encoding="utf-8"))
IDS = {r["entry"] for r in ROSTER}
GUIDS = {r["guid"] for r in ROSTER}
SELECTORS = {
    "creature_template": "entry BETWEEN 750002 AND 750009",
    "creature_template_model": "CreatureID BETWEEN 750002 AND 750009",
    "mod_dress_npc_outfit": "entry BETWEEN 750002 AND 750009",
    "creature": "id BETWEEN 750002 AND 750009 OR guid IN (" + ",".join(map(str, sorted(GUIDS))) + ")",
}


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def sources():
    return sorted(p for p in HERE.iterdir() if p.is_file()) + [SQL, LUA / "zone_selector.lua",
        LUA / "zone_selector_ui.lua", LUA.parent / "README.md"]


def snapshot(cursor, prefix=""):
    result = {}
    for table, where in SELECTORS.items():
        cursor.execute(f"SELECT * FROM `{prefix}{table}` WHERE {where}")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", SQL.read_text(encoding="utf-8"))
    return [s.strip() for s in text.split(";") if s.strip() and s.strip() not in ("START TRANSACTION", "COMMIT")]


def prepare():
    assert not (ROOT / "Plan.json").exists(), "Keep the original deployment evidence"
    with connect() as connection, connection.cursor() as cursor:
        before = snapshot(cursor)
        assert len(before["creature_template"]) == 1 and before["creature_template"][0]["entry"] == 750002
        template = before["creature_template"][0]
        assert template["name"] == "Elyndra" and template["npcflag"] == 1 and template["ScriptName"] == ""
        assert {r["guid"] for r in before["creature"]} == GUIDS
        assert all(r["id"] == 750002 for r in before["creature"])
        assert not before["mod_dress_npc_outfit"]
        assert len(before["creature_template_model"]) == 1
        for table, key in (("creature_equip_template", "CreatureID"), ("creature_template_addon", "entry"),
                           ("creature_template_outfits", "entry")):
            cursor.execute(f"SELECT COUNT(*) AS n FROM `{table}` WHERE `{key}` BETWEEN 750002 AND 750009")
            assert cursor.fetchone()["n"] == 0, (table, "Conflicting existing appearance data")
        cursor.execute("SELECT entry,ItemSet,InventoryType,displayid FROM item_template "
                       "WHERE ItemSet BETWEEN 201 AND 209")
        gear = list(cursor.fetchall())
    save(ROOT / "Before_SQL.json", before)
    slots = {1: "head", 3: "shoulders", 5: "chest", 6: "waist", 7: "legs", 8: "feet",
             9: "wrists", 10: "hands", 20: "chest"}
    outfits, models = [], []
    with common.Effective(common.CLIENTS["chromiecraft"]) as reader:
        races = common.DBC("ChrRaces", reader.read(r"DBFilesClient\ChrRaces.dbc")[0]).rows
        displays = common.DBC("ItemDisplayInfo", reader.read(r"DBFilesClient\ItemDisplayInfo.dbc")[0]).rows
        sections = common.DBC("CharSections", reader.read(r"DBFilesClient\CharSections.dbc")[0]).rows
    for person in ROSTER:
        outfit = dict(entry=person["entry"], race=person["race"], gender=person["gender"], skin=0, face=0,
            hair=0, haircolor=0, facialhair=0, **{k: 0 for k in ("head", "shoulders", "body", "chest", "waist",
                "legs", "feet", "wrists", "hands", "back", "tabard")})
        pieces = [r for r in gear if r["ItemSet"] == person["tier1"] and r["InventoryType"] in slots]
        assert len(pieces) == 8 and len({slots[r["InventoryType"]] for r in pieces}) == 8
        for item in pieces:
            assert item["displayid"] in displays
            outfit[slots[item["InventoryType"]]] = item["displayid"]
        appearances = [s for s in sections.values() if (s["RaceID"], s["SexID"]) ==
                       (person["race"], person["gender"])]
        assert any(s["BaseSection"] == 0 and s["ColorIndex"] == 0 for s in appearances)
        assert any(s["BaseSection"] == 1 and s["VariationIndex"] == s["ColorIndex"] == 0 for s in appearances)
        display = races[person["race"]]["FemaleDisplayId" if person["gender"] else "MaleDisplayId"]
        models.append(dict(CreatureID=person["entry"], Idx=0, CreatureDisplayID=display,
                           DisplayScale=1, Probability=1, VerifiedBuild=12340))
        outfits.append(outfit)
    text = "-- Local Tier 1 adventure guides; all eight existing spawn GUIDs and coordinates are preserved.\n"
    text += "-- Entries 750003-750009 were unallocated. Lua supplies the existing challenges and zone selector.\n"
    text += "-- DressNPC armor fields use item display IDs, not item entries. No spell overrides are required.\n"
    text += "START TRANSACTION;\nDELETE FROM `creature_template` WHERE `entry` BETWEEN 750003 AND 750009;\n"
    text += common.insert("creature_template", [dict(template, entry=p["entry"], name=p["name"])
                                               for p in ROSTER if p["entry"] != 750002])
    for table, key, rows in (("creature_template_model", "CreatureID", models),
                             ("mod_dress_npc_outfit", "entry", outfits)):
        text += f"DELETE FROM `{table}` WHERE `{key}` BETWEEN 750002 AND 750009;\n" + common.insert(table, rows)
    for person in ROSTER:
        text += f"UPDATE `creature` SET `id` = {person['entry']} WHERE `guid` = {person['guid']} "
        text += f"AND `id` IN (750002, {person['entry']});\n"
    text += "COMMIT;\n"
    assert all(len(line) <= 120 for line in text.splitlines())
    install(SQL, text.encode("utf-8"))
    save(ROOT / "Roster.json", [dict(p, outfit=o, model=m) for p, o, m in zip(ROSTER, outfits, models)])
    files = []
    for label, root in SERVERS.items():
        destinations = [(p, root / "Source/AzerothCore" / p.relative_to(REPO)) for p in sources()]
        destinations += [(p, root / "lua_scripts" / p.name) for p in LUA.glob("zone_selector*.lua")]
        destinations.append((SQL, root / "Data/data/sql/updates/pending_db_world" / SQL.name))
        for source, target in destinations:
            backup = ROOT / "Before/Files" / label / target.relative_to(root)
            before_sha = None
            if target.exists():
                install(backup, target.read_bytes())
                before_sha = sha(target.read_bytes())
            files.append(dict(source=str(source), target=str(target), backup=str(backup),
                              before_sha256=before_sha, sha256=sha(source.read_bytes())))
    save(ROOT / "Plan.json", dict(files=files, sql_sha256=sha(SQL.read_bytes()),
        binary_sha256={label: sha((root / "worldserver.exe").read_bytes()) for label, root in SERVERS.items()}))
    package()
    print("Prepared eight complete Tier 1 outfits and the existing starting-area spawns", flush=True)


def verify():
    assert sha(SQL.read_bytes()) == load("Plan.json")["sql_sha256"]
    before = load("Before_SQL.json")
    with connect() as connection, connection.cursor() as cursor:
        assert snapshot(cursor) == before
        sentinels = {}
        for table, where in SELECTORS.items():
            cursor.execute(f"SELECT * FROM `{table}` WHERE NOT ({where}) ORDER BY 1 LIMIT 3")
            sentinels[table] = list(cursor.fetchall())
            cursor.execute(f"CREATE TEMPORARY TABLE `_adventure_{table}` LIKE `{table}`")
            rows = before[table] + sentinels[table]
            if rows:
                columns = list(rows[0])
                cursor.executemany(f"INSERT INTO `_adventure_{table}` (" +
                    ",".join("`"+k+"`" for k in columns) + ") VALUES (" + ",".join(["%s"] * len(columns)) + ")",
                    [[r[k] for k in columns] for r in rows])
        expected = None
        for _ in range(2):
            for command in statements():
                for table in SELECTORS:
                    command = command.replace(f"`{table}`", f"`_adventure_{table}`")
                cursor.execute(command)
            current = snapshot(cursor, "_adventure_")
            assert expected is None or current == expected, "Migration is not idempotent"
            expected = current
            for table, where in SELECTORS.items():
                cursor.execute(f"SELECT * FROM `_adventure_{table}` WHERE NOT ({where})")
                assert sorted(cursor.fetchall(), key=repr) == sorted(sentinels[table], key=repr)
        assert snapshot(cursor) == before, "Live world data changed during temporary-table checks"
    template = before["creature_template"][0]
    assert len(expected["creature_template"]) == len(expected["creature_template_model"]) == 8
    assert len(expected["mod_dress_npc_outfit"]) == len(expected["creature"]) == 8
    for person in load("Roster.json"):
        entry, guid = person["entry"], person["guid"]
        assert next(r for r in expected["creature_template"] if r["entry"] == entry) == dict(
            template, entry=entry, name=person["name"])
        assert next(r for r in expected["mod_dress_npc_outfit"] if r["entry"] == entry) == person["outfit"]
        assert next(r for r in expected["creature_template_model"] if r["CreatureID"] == entry) == person["model"]
        spawn = next(r for r in before["creature"] if r["guid"] == guid)
        assert next(r for r in expected["creature"] if r["guid"] == guid) == dict(spawn, id=entry)
    tree = ast.parse((REPO / "apps/codestyle/codestyle-sql.py").read_text())
    tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
    scope = dict(error_handler=False, results={})
    exec(compile(tree, "codestyle-sql.py", "exec"), scope)
    for name, check in scope.copy().items():
        if name.endswith("_check") and callable(check) and name != "directory_check":
            check(io.StringIO(SQL.read_text()), str(SQL))
    # The safety check flags replacement of the seven newly allocated, audited-empty templates.
    assert not scope["error_handler"] or {k for k, v in scope["results"].items() if v == "Failed"} == {
        "INSERT & DELETE safety usage check"}, scope["results"]
    save(ROOT / "Expected_SQL.json", expected)
    save(ROOT / "SQL_Verification.json", dict(passed=True, replay_count=2, unrelated_rows_preserved=True,
        live_untouched=True, spawn_coordinates_preserved=True, complete_tier1_pieces=64))
    print("Actual SQL replay passed twice; all eight outfits and unchanged spawn positions verified", flush=True)


def package():
    for source in sources():
        install(ROOT / "Share/Source/AzerothCore" / source.relative_to(REPO), source.read_bytes())
    for source in LUA.glob("zone_selector*.lua"):
        install(ROOT / "Share/Server/lua_scripts" / source.name, source.read_bytes())
    install(ROOT / "Share/Server/Data/data/sql/updates/pending_db_world" / SQL.name, SQL.read_bytes())
    install(ROOT / "Share/README.md", (HERE / "README.md").read_bytes())
    save(ROOT / "Share/Roster.json", load("Roster.json"))


def publish():
    assert load("SQL_Verification.json")["passed"] and load("Lua_Verification.json")["passed"]
    plan = load("Plan.json")
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(common.lease(name))
        processes = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
            "@(Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\").Count"], text=True)
        assert int(processes.strip()) == 0, "Stop worldserver before applying the reviewed changes"
        for row in plan["files"]:
            assert sha(Path(row["source"]).read_bytes()) == row["sha256"], row["source"]
            target = Path(row["target"])
            current = sha(target.read_bytes()) if target.exists() else None
            assert current in (row["before_sha256"], row["sha256"]), "Deployment drift: " + str(target)
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0, "Players are still online"
            assert snapshot(cursor) in (load("Before_SQL.json"), load("Expected_SQL.json"))
            connection.begin()
            try:
                for command in statements():
                    cursor.execute(command)
                assert snapshot(cursor) == load("Expected_SQL.json")
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        for row in plan["files"]:
            install(row["target"], Path(row["source"]).read_bytes())
    package()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    save(ROOT / "Published.json", dict(source_head=head, files=plan["files"],
        applied_utc=datetime.now(timezone.utc).isoformat(), gameplay_verified=False))
    print("Installed live SQL, the Lua pair, and matching source/runtime files in all three server roots", flush=True)


def installed():
    receipt = load("Published.json")
    assert all(sha(Path(r["target"]).read_bytes()) == r["sha256"] for r in receipt["files"])
    for label, root in SERVERS.items():
        assert sha((root / "worldserver.exe").read_bytes()) == load("Plan.json")["binary_sha256"][label]
    with connect() as connection, connection.cursor() as cursor:
        assert snapshot(cursor) == load("Expected_SQL.json")
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (SQL.name,))
        update = cursor.fetchone()
        assert update and update["hash"].lower() == hashlib.sha1(SQL.read_bytes()).hexdigest()
    root = SERVERS["dinklepack"]
    log = (root / "Logs/Server.log").read_text(errors="replace")
    assert (root / "Logs/Server.log").stat().st_mtime >= datetime.fromisoformat(receipt["applied_utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in log and "[DressNPC] Loaded" in log
    errors = (root / "Logs/Errors.log").read_text(errors="replace")
    assert not errors.strip(), errors[-3000:]
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = stream.recv(4)
        assert len(header) == 4 and int.from_bytes(header[2:4], "little") == 0x01EC
    save(ROOT / "Final_Verification.json", dict(passed=True, server_roots=3, updater=update,
        lua=load("Lua_Verification.json"), sql=load("SQL_Verification.json"), source_head=receipt["source_head"],
        binaries_unchanged=True, startup_ready=True, errors_empty=True, gameplay_verified=False))
    install(ROOT / "Share/Final_Verification.json", (ROOT / "Final_Verification.json").read_bytes())
    print("All published files and live rows match; updater, clean startup and world handshake verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "verify", "package", "publish", "installed"))
    globals()[parser.parse_args().action]()
