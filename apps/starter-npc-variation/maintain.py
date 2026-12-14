"""Narrow appearance-only update for the sixteen existing starter service NPCs."""
import argparse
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
ROOT = Path(r"G:\WoW Stuff\Tools-master\Starter_NPC_Variation_20261011")
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261011233000_starter_npc_variation_zz_custom.sql"
_spec = importlib.util.spec_from_file_location("adventure_delivery", REPO / "apps/starter-adventure-guides/maintain.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
common = base.common
connect, install, save, sha = base.connect, base.install, base.save, base.sha
SERVERS = base.SERVERS
BOOST = json.loads((REPO / "apps/starter-boost-charger/roster.json").read_text(encoding="utf-8"))
GUIDES = json.loads((REPO / "apps/starter-adventure-guides/roster.json").read_text(encoding="utf-8"))
ROSTER = BOOST + GUIDES
IDS = {p["entry"] for p in ROSTER}
CUSTOM = {9, 14, 17, 22, 23, 24, 25, 26}
RELATED = " BETWEEN 732714 AND 732721 OR {key} BETWEEN 750002 AND 750009 OR {key}=832714"
SELECTORS = {table: (key + RELATED).format(key=key) for table, key in (
    ("creature_template", "entry"), ("creature_template_model", "CreatureID"),
    ("mod_dress_npc_outfit", "entry"), ("creature_equip_template", "CreatureID"), ("creature", "id"))}
BASE_SQL = [common.SQL, base.SQL]
CHANGED = [REPO / f"apps/{folder}/{name}" for folder in ("starter-boost-charger", "starter-adventure-guides")
           for name in ("roster.json", "README.md")]
OLD_SHARES = [common.ROOT / "Share", base.ROOT / "Share"]


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def sources():
    return sorted(p for p in HERE.iterdir() if p.is_file()) + CHANGED + [SQL]


def snapshot(cursor, prefix=""):
    result = {}
    for table, where in SELECTORS.items():
        cursor.execute(f"SELECT * FROM `{prefix}{table}` WHERE {where}")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", SQL.read_text(encoding="utf-8"))
    return [s.strip() for s in text.split(";") if s.strip() and s.strip() not in ("START TRANSACTION", "COMMIT")]


def pairs():
    def area(p):
        return p["area"].replace("Northshire Valley", "Northshire")
    boosts, guides = ({area(p): p for p in rows} for rows in (BOOST, GUIDES))
    assert set(boosts) == set(guides) and len(boosts) == 8
    assert {p["race"] for p in ROSTER} & CUSTOM == CUSTOM
    assert all(sum(p["race"] in CUSTOM for p in rows) == 4 for rows in (BOOST, GUIDES))
    result = []
    for location, boost in boosts.items():
        guide = guides[location]
        assert boost["gender"] != guide["gender"], location
        assert all(p["race"] != 17 or p["gender"] == 0 for p in (boost, guide))
        result.append(dict(area=location, boost=boost, guide=guide))
    return result


def prepare():
    assert not (ROOT / "Plan.json").exists(), "Keep the original deployment evidence"
    pairings = pairs()
    with connect() as connection, connection.cursor() as cursor:
        before = snapshot(cursor)
    for p in ROSTER:
        entry = p["entry"]
        assert len([r for r in before["creature_template_model"] if r["CreatureID"] == entry]) == 1
        outfit = next(r for r in before["mod_dress_npc_outfit"] if r["entry"] == entry)
        assert all(outfit[s] for s in ("head", "shoulders", "chest", "waist", "legs", "feet", "wrists", "hands"))
        spawn = [r for r in before["creature"] if r["id"] == entry]
        assert len(spawn) == 1 and spawn[0]["guid"] == p.get("guid", p.get("new_guid"))
    save(ROOT / "Before_SQL.json", before)
    appearance_checks, displays = [], {}
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as reader:
            races = common.DBC("ChrRaces", reader.read(r"DBFilesClient\ChrRaces.dbc")[0]).rows
            sections = common.DBC("CharSections", reader.read(r"DBFilesClient\CharSections.dbc")[0]).rows
            cdis = common.DBC("CreatureDisplayInfo", reader.read(r"DBFilesClient\CreatureDisplayInfo.dbc")[0]).rows
            models = common.DBC("CreatureModelData", reader.read(r"DBFilesClient\CreatureModelData.dbc")[0]).rows
            for pair in pairings:
                faction = 0 if pair["area"] in ("Northshire", "Coldridge Valley", "Shadowglen", "Ammen Vale") else 1
                for person in (pair["boost"], pair["guide"]):
                    race, gender, entry = person["race"], person["gender"], person["entry"]
                    assert races[race]["Alliance"] == faction, (pair["area"], race)
                    display = races[race]["FemaleDisplayId" if gender else "MaleDisplayId"]
                    assert display == displays.setdefault(entry, display)
                    rows = [r for r in sections.values() if (r["RaceID"], r["SexID"]) == (race, gender)]
                    assert any(r["BaseSection"] == 0 and r["ColorIndex"] == 0 for r in rows)
                    assert any(r["BaseSection"] == 1 and r["VariationIndex"] == r["ColorIndex"] == 0 for r in rows)
                    if race in CUSTOM:
                        name = models[cdis[display]["ModelID"]]["ModelName"]
                        member = re.sub(r"(?i)\.mdx$", ".m2", name)
                        def asset(path):
                            try:
                                data, origin = reader.read(path)
                                return data, origin, False
                            except FileNotFoundError:
                                # Update-only releases omit original Broken/Tuskarr assets shipped by 3.3.5.
                                assert label == "ashes_updates" and race in (14, 17), path
                                with common.Effective(common.CLIENTS["chromiecraft"]) as original:
                                    data, origin = original.read(path)
                                return data, origin, True
                        model, source, base_asset = asset(member)
                        skin, skin_source, base_skin = asset(member[:-3] + "00.skin")
                        assert model[:4] == b"MD20" and skin[:4] == b"SKIN", member
                        appearance_checks.append(dict(client=label, race=race, gender=gender, display=display,
                            model=member, model_source=str(source), base_game_asset=base_asset, model_sha256=sha(model),
                            skin_source=str(skin_source), base_game_skin=base_skin, skin_sha256=sha(skin)))
    for label, root in SERVERS.items():
        race_path = root / "Data/dbc/ChrRaces.dbc"
        if not race_path.exists():
            assert label == "ashes_updates", race_path
            race_path = SERVERS["ashes_repack"] / "Data/dbc/ChrRaces.dbc"
        races = common.DBC("ChrRaces", race_path.read_bytes()).rows
        for p in ROSTER:
            assert races[p["race"]]["FemaleDisplayId" if p["gender"] else "MaleDisplayId"] == displays[p["entry"]]
    expected = json.loads(json.dumps(before))
    text = "-- Race and sex variation across existing starter boost and adventure NPCs.\n"
    text += "-- Retain all armor displays, equipment, script bindings, flags and spawn positions.\n"
    text += "-- All eight custom races are represented; each area has an opposite-sex pair.\nSTART TRANSACTION;\n"
    for person in ROSTER:
        entry = person["entry"]
        outfit = next(r for r in expected["mod_dress_npc_outfit"] if r["entry"] == entry)
        model = next(r for r in expected["creature_template_model"] if r["CreatureID"] == entry)
        template = next(r for r in expected["creature_template"] if r["entry"] == entry)
        changes = dict(race=person["race"], gender=person["gender"])
        if any(outfit[k] != v for k, v in changes.items()):
            text += f"UPDATE `mod_dress_npc_outfit` SET `race` = {person['race']}, "
            text += f"`gender` = {person['gender']} WHERE `entry` = {entry};\n"
            outfit.update(changes)
        if model["CreatureDisplayID"] != displays[entry]:
            text += f"UPDATE `creature_template_model` SET `CreatureDisplayID` = {displays[entry]} "
            text += f"WHERE `CreatureID` = {entry} AND `Idx` = 0;\n"
            model["CreatureDisplayID"] = displays[entry]
        if template["name"] != person["name"]:
            text += f"UPDATE `creature_template` SET `name` = {common.literal(person['name'])} "
            text += f"WHERE `entry` = {entry};\n"
            template["name"] = person["name"]
    text += "COMMIT;\n"
    assert all(len(line) <= 120 for line in text.splitlines())
    install(SQL, text.encode("utf-8"))
    files = []
    for label, root in SERVERS.items():
        for source in sources():
            target = root / "Source/AzerothCore" / source.relative_to(REPO)
            files.append(dict(source=str(source), target=str(target), label=label, root=str(root)))
        files.append(dict(source=str(SQL), target=str(root / "Data/data/sql/updates/pending_db_world" / SQL.name),
                          label=label, root=str(root)))
    for row in files:
        target = Path(row["target"])
        row["before_sha256"] = sha(target.read_bytes()) if target.exists() else None
        row["sha256"] = sha(Path(row["source"]).read_bytes())
        if target.exists():
            install(ROOT / "Before/Files" / row["label"] / target.relative_to(row["root"]), target.read_bytes())
    save(ROOT / "Expected_SQL.json", expected)
    save(ROOT / "Pairs.json", pairings)
    save(ROOT / "Appearance_Checks.json", appearance_checks)
    save(ROOT / "Plan.json", dict(files=files, sql_sha256=sha(SQL.read_bytes()),
        binaries={k: sha((root / "worldserver.exe").read_bytes()) for k, root in SERVERS.items()}))
    package()
    print("Prepared all eight custom races and opposite-sex pairs in eight starting areas", flush=True)


def verify():
    assert sha(SQL.read_bytes()) == load("Plan.json")["sql_sha256"]
    with connect() as connection, connection.cursor() as cursor:
        before = load("Before_SQL.json")
        assert snapshot(cursor) == before
        for table, where in SELECTORS.items():
            cursor.execute(f"CREATE TEMPORARY TABLE `_variation_{table}` LIKE `{table}`")
            cursor.execute(f"INSERT INTO `_variation_{table}` SELECT * FROM `{table}` WHERE {where}")
        for _ in range(2):
            for command in statements():
                for table in SELECTORS:
                    command = command.replace(f"`{table}`", f"`_variation_{table}`")
                cursor.execute(command)
            assert snapshot(cursor, "_variation_") == load("Expected_SQL.json")
        assert snapshot(cursor) == before
    expected = load("Expected_SQL.json")
    assert expected["creature"] == before["creature"]
    assert expected["creature_equip_template"] == before["creature_equip_template"]
    for p in ROSTER:
        entry = p["entry"]
        old = next(r for r in before["mod_dress_npc_outfit"] if r["entry"] == entry)
        new = next(r for r in expected["mod_dress_npc_outfit"] if r["entry"] == entry)
        assert new == dict(old, race=p["race"], gender=p["gender"])
        template = next(r for r in expected["creature_template"] if r["entry"] == entry)
        assert template["ScriptName"] == ("npc_boost60_outland" if p in BOOST else "")
    scope = dict(error_handler=False, results={})
    import ast
    tree = ast.parse((REPO / "apps/codestyle/codestyle-sql.py").read_text())
    tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
    exec(compile(tree, "codestyle-sql.py", "exec"), scope)
    for name, check in scope.copy().items():
        if name.endswith("_check") and callable(check) and name != "directory_check":
            check(io.StringIO(SQL.read_text()), str(SQL))
    assert not scope["error_handler"], scope["results"]
    save(ROOT / "Verified.json", dict(passed=True, sql_replays=2, custom_races=8, opposite_sex_pairs=8,
        tier1_and_tier3_armor_preserved=True, spawn_rows_and_equipment_preserved=True,
        fake_player_832714_preserved=True, script_bindings_preserved=True, scoped_sql_lint_passed=True,
        client_asset_checks=load("Appearance_Checks.json"), gameplay_verified=False))
    print("SQL replay passed twice; armor, positions, equipment, flags and functionality preserved", flush=True)


def package():
    share = ROOT / "Share"
    for source in sources() + BASE_SQL:
        install(share / "Source/AzerothCore" / source.relative_to(REPO), source.read_bytes())
    for source in BASE_SQL + [SQL]:
        install(share / "Server/Data/data/sql/updates/pending_db_world" / source.name, source.read_bytes())
    for source in base.LUA.glob("zone_selector*.lua"):
        install(share / "Server/lua_scripts" / source.name, source.read_bytes())
    install(share / "README.md", (HERE / "README.md").read_bytes())
    save(share / "Pairs.json", load("Pairs.json"))


def publish():
    assert load("Verified.json")["passed"]
    plan = load("Plan.json")
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(common.lease(name))
        count = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
            "@(Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\").Count"], text=True)
        assert int(count.strip()) == 0, "Stop worldserver first"
        for r in plan["files"]:
            assert sha(Path(r["source"]).read_bytes()) == r["sha256"]
            target = Path(r["target"])
            assert (sha(target.read_bytes()) if target.exists() else None) in (r["before_sha256"], r["sha256"])
        with connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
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
        for r in plan["files"]:
            install(r["target"], Path(r["source"]).read_bytes())
    package()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    save(ROOT / "Published.json", dict(source_head=head, applied_utc=datetime.now(timezone.utc).isoformat(),
        files=plan["files"], gameplay_verified=False))
    print("Installed live appearance changes and matching files in all three server roots", flush=True)


def installed():
    receipt = load("Published.json")
    assert all(sha(Path(r["target"]).read_bytes()) == r["sha256"] for r in receipt["files"])
    for label, root in SERVERS.items():
        assert sha((root / "worldserver.exe").read_bytes()) == load("Plan.json")["binaries"][label]
    with connect() as connection, connection.cursor() as cursor:
        assert snapshot(cursor) == load("Expected_SQL.json")
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (SQL.name,))
        update = cursor.fetchone()
        assert update and update["hash"].lower() == hashlib.sha1(SQL.read_bytes()).hexdigest()
    root = SERVERS["dinklepack"]
    log = (root / "Logs/Server.log").read_text(errors="replace")
    assert (root / "Logs/Server.log").stat().st_mtime >= datetime.fromisoformat(receipt["applied_utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in log and "[DressNPC] Loaded" in log
    assert not (root / "Logs/Errors.log").read_text(errors="replace").strip()
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = stream.recv(4)
        assert len(header) == 4 and int.from_bytes(header[2:4], "little") == 0x01EC
    result = dict(load("Verified.json"), updater=update, source_head=receipt["source_head"], server_roots=3,
        binaries_unchanged=True, startup_ready=True, errors_empty=True)
    save(ROOT / "Final_Verification.json", result)
    install(ROOT / "Share/Final_Verification.json", (ROOT / "Final_Verification.json").read_bytes())
    for share, roster, folder in zip(OLD_SHARES, (BOOST, GUIDES),
                                    ("starter-boost-charger", "starter-adventure-guides")):
        for source in CHANGED:
            install(share / "Source/AzerothCore" / source.relative_to(REPO), source.read_bytes())
        install(share / "Server/Data/data/sql/updates/pending_db_world" / SQL.name, SQL.read_bytes())
        install(share / "Appearance_Update.md", (HERE / "README.md").read_bytes())
        install(share / "Appearance_Update_Verification.json", (ROOT / "Final_Verification.json").read_bytes())
        save(share / "Pairs.json", load("Pairs.json"))
        install(share / "README.md", (REPO / "apps" / folder / "README.md").read_bytes())
        expected = load("Expected_SQL.json")
        save(share / "Roster.json", [dict(p,
            outfit=next(r for r in expected["mod_dress_npc_outfit"] if r["entry"] == p["entry"]),
            model=next(r for r in expected["creature_template_model"] if r["CreatureID"] == p["entry"]))
            for p in roster])
    print("Live rows, deployment hashes, updater and clean restart verified; prior loose releases updated", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "verify", "package", "publish", "installed"))
    globals()[parser.parse_args().action]()
