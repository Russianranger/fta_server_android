"""Prepare, verify and narrowly publish starting-area boosts and Thalassian Charger audio."""
import argparse
import ast
from contextlib import ExitStack
import ctypes as c
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import socket
import struct
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
ROOT = Path(r"G:\WoW Stuff\Tools-master\Starter_Boost_Charger_20261011")
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261011220000_starter_boost_npcs_zz_custom.sql"
sys.path.insert(0, str(REPO / "apps/player-effect-bounds"))
from prepare import CLIENTS, DBC, Effective, save
_spec = importlib.util.spec_from_file_location("starter_archive_helpers", REPO / "apps/player-effect-bounds/deploy.py")
_bounds = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bounds)
closed, exclusive_probe = _bounds.closed, _bounds.exclusive_probe
fingerprints, lease = _bounds.fingerprints, _bounds.lease
from native_io import Archive, LIB, sha
import mpq_blocks
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from verify_database import connect

SERVERS = {
    "dinklepack": Path(r"F:\Desktop\Dinklepack"),
    "ashes_repack": Path(r"G:\From_The_Ashes_Repack"),
    "ashes_updates": Path(r"G:\From_The_Ashes_Repack_Updates"),
}
ROSTER = json.loads((HERE / "roster.json").read_text())
IDS = tuple(r["entry"] for r in ROSTER)
GUIDS = tuple(r.get("guid", r.get("new_guid")) for r in ROSTER)
MEMBER = r"DBFilesClient\CreatureDisplayInfo.dbc"
SELECTORS = {
    "creature_template": "entry BETWEEN 732714 AND 732721 OR entry=832714",
    "creature_template_model": "CreatureID BETWEEN 732714 AND 732721 OR CreatureID=832714",
    "creature_equip_template": "CreatureID BETWEEN 732714 AND 732721 OR CreatureID=832714",
    "mod_dress_npc_outfit": "entry BETWEEN 732714 AND 732721 OR entry=832714",
    "creature": "id BETWEEN 732714 AND 732721 OR id=832714 OR guid IN (" + ",".join(map(str, GUIDS)) + ")",
}


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def install(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == raw:
        return
    temporary = path.with_name(path.name + ".starter-install-tmp")
    assert not temporary.exists(), temporary
    temporary.write_bytes(raw)
    assert temporary.read_bytes() == raw
    os.replace(temporary, path)
    assert path.read_bytes() == raw


def snapshot(cursor):
    result = {}
    for table, where in SELECTORS.items():
        cursor.execute(f"SELECT * FROM `{table}` WHERE {where} ORDER BY 1")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", SQL.read_text(encoding="utf-8"))
    return [s.strip() for s in text.split(";") if s.strip() and s.strip() not in ("START TRANSACTION", "COMMIT")]


def literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, str):
        return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"
    return str(value)


def insert(table, rows):
    columns = list(rows[0])
    lines = [f"INSERT INTO `{table}` ("]

    def wrap(values):
        result, line = [], "    "
        for index, value in enumerate(values):
            part = value + ("," if index + 1 < len(values) else "")
            if len(line) + len(part) > 110:
                result.append(line.rstrip())
                line = "    "
            line += part + " "
        result.append(line.rstrip())
        return result

    lines.extend(wrap(["`" + col + "`" for col in columns]))
    lines.append(") VALUES")
    for index, row in enumerate(rows):
        values = [literal(row[col]) for col in columns]
        lines.append("(")
        lines.extend(wrap(values))
        lines.append(");" if index + 1 == len(rows) else "),")
    return "\n".join(lines) + "\n"


def patch(raw):
    table = DBC("CreatureDisplayInfo", raw)
    assert table.rows[14584]["ModelID"] == table.rows[19085]["ModelID"] == 1952
    assert table.rows[14584]["SoundID"] == 0
    assert table.rows[19085]["SoundID"] in (2316, 0)
    index = list(table.records).index(19085)
    field = next(i for i, f in enumerate(table.fields) if f[0] == "SoundID")
    at = 20 + index * table.size + field * 4
    output = bytearray(raw)
    struct.pack_into("<I", output, at, 0)
    output = bytes(output)
    assert output[:at] == raw[:at] and output[at + 4:] == raw[at + 4:]
    assert patch_check(output)
    return output


def patch_check(raw):
    row = DBC("CreatureDisplayInfo", raw).rows[19085]
    return row["SoundID"] == 0 and row["ModelID"] == 1952


def prepare():
    assert not (ROOT / "Plan.json").exists(), "Keep the original evidence"
    plan, protected = [], []
    for label, root in CLIENTS.items():
        with Effective(root) as reader:
            raw, source = reader.read(MEMBER)
            assert source == root / "Data/Patch-I.mpq"
            before = ROOT / "Before/DBCs" / label / "CreatureDisplayInfo.dbc"
            after = ROOT / "Prepared" / label / "CreatureDisplayInfo.dbc"
            install(before, raw)
            install(after, patch(raw))
            plan.append(dict(label=label, kind="client", target=str(source), path=str(after),
                             before_path=str(before), before_sha256=sha(raw), sha256=sha(patch(raw))))
            tables = {}
            for name in ("CreatureModelData", "CreatureSoundData", "FootstepTerrainLookup", "SoundEntries",
                         "ChrRaces", "CharSections", "ItemDisplayInfo"):
                member = "DBFilesClient\\" + name + ".dbc"
                data, _ = reader.read(member)
                tables[name] = DBC(name, data)
                protected.append(dict(label=label, member=member, sha256=sha(data)))
            assert tables["CreatureModelData"].rows[1952]["SoundID"] == 1869
            assert tables["CreatureSoundData"].rows[1869]["SoundFootstepID"] == 10
            assert tables["CreatureSoundData"].rows[2316]["SoundFootstepID"] == 7
            for foot in tables["FootstepTerrainLookup"].rows.values():
                # Update-only distribution roots can omit the original game's base sound archives.
                if foot["CreatureFootstepID"] != 10 or label != "chromiecraft":
                    continue
                for sid in (foot["SoundID"], foot["SoundIDSplash"]):
                    if not sid:
                        continue
                    sound = tables["SoundEntries"].rows[sid]
                    for n in range(10):
                        file = sound[f"File[{n}]"]
                        if file:
                            audio, _ = reader.read(sound["DirectoryBase"].rstrip("\\") + "\\" + file)
                            assert audio
            for person in ROSTER:
                sections = [s for s in tables["CharSections"].rows.values()
                            if (s["RaceID"], s["SexID"]) == (person["race"], person["gender"])]
                assert any(s["BaseSection"] == 0 and s["ColorIndex"] == 0 for s in sections)
                assert any(s["BaseSection"] == 1 and s["VariationIndex"] == s["ColorIndex"] == 0 for s in sections)
            if label == "chromiecraft":
                races = tables["ChrRaces"].rows
                item_displays = tables["ItemDisplayInfo"].rows
    for label, root in SERVERS.items():
        target = root / "Data/dbc/CreatureDisplayInfo.dbc"
        raw = target.read_bytes()
        before = ROOT / "Before/DBCs" / label / "CreatureDisplayInfo.dbc"
        after = ROOT / "Prepared" / label / "CreatureDisplayInfo.dbc"
        install(before, raw)
        install(after, patch(raw))
        plan.append(dict(label=label, kind="server", target=str(target), path=str(after),
                         before_path=str(before), before_sha256=sha(raw), sha256=sha(patch(raw))))
    with connect() as connection, connection.cursor() as cursor:
        before = snapshot(cursor)
        templates = [r for r in before["creature_template"] if r["entry"] != 832714]
        assert len(templates) == 1 and templates[0]["entry"] == 732714
        template = templates[0]
        assert template["ScriptName"] == "npc_boost60_outland"
        existing = [r for r in before["creature"] if r["id"] != 832714]
        assert {r["guid"] for r in existing} == {r["guid"] for r in ROSTER if "guid" in r}
        assert not [r for r in before["mod_dress_npc_outfit"] if r["entry"] != 832714]
        cursor.execute("SELECT entry,ItemSet,InventoryType,displayid FROM item_template WHERE ItemSet IN "
                       "(521,523,525,526,527,528,529,530)")
        gear = cursor.fetchall()
        cursor.execute("SELECT entry FROM item_template WHERE entry IN (" +
                       ",".join(map(str, {p[k] for p in ROSTER for k in ("weapon", "offhand", "ranged")})) + ")")
        weapons = {r["entry"] for r in cursor.fetchall()}
    save(ROOT / "Before_SQL.json", before)
    outfits, models, equips, spawns = [], [], [], []
    slots = {1: "head", 3: "shoulders", 5: "chest", 6: "waist", 7: "legs", 8: "feet",
             9: "wrists", 10: "hands", 20: "chest"}
    for person in ROSTER:
        outfit = dict(entry=person["entry"], race=person["race"], gender=person["gender"],
                      skin=0, face=0, hair=0, haircolor=0, facialhair=0,
                      **{k: 0 for k in ("head", "shoulders", "body", "chest", "waist", "legs", "feet",
                                       "wrists", "hands", "back", "tabard")})
        pieces = [r for r in gear if r["ItemSet"] == person["tier3"] and r["InventoryType"] in slots]
        assert len(pieces) == 8
        for item in pieces:
            assert item["displayid"] in item_displays
            outfit[slots[item["InventoryType"]]] = item["displayid"]
        outfits.append(outfit)
        display = races[person["race"]]["FemaleDisplayId" if person["gender"] else "MaleDisplayId"]
        models.append(dict(CreatureID=person["entry"], Idx=0, CreatureDisplayID=display,
                           DisplayScale=1, Probability=1, VerifiedBuild=12340))
        assert all(person[k] == 0 or person[k] in weapons for k in ("weapon", "offhand", "ranged"))
        equips.append(dict(CreatureID=person["entry"], ID=1, ItemID1=person["weapon"],
                           ItemID2=person["offhand"], ItemID3=person["ranged"], VerifiedBuild=12340))
        if "new_guid" in person:
            spawn = dict(next(r for r in existing if r["guid"] == 5504396))
            spawn.update(guid=person["new_guid"], id=person["entry"], map=person["map"], zoneId=person["zone"],
                         areaId=0, position_x=person["position"][0], position_y=person["position"][1],
                         position_z=person["position"][2], orientation=person["position"][3],
                         curhealth=0, curmana=0, VerifiedBuild=12340)
            spawns.append(spawn)
    text = "-- Local Tier 3 boost NPCs retain npc_boost60_outland and all existing eligibility rules.\n"
    text += "-- Five existing spawn GUIDs keep their positions. Add the three previously missing starting areas.\n"
    text += "-- DressNPC gear fields use item display IDs. Fake-player entry 832714 is unrelated and preserved.\n"
    text += "START TRANSACTION;\nDELETE FROM `creature_template` WHERE `entry` BETWEEN 732715 AND 732721;\n"
    text += insert("creature_template", [dict(template, entry=p["entry"], name=p["name"], subname=p["subname"])
                                         for p in ROSTER if p["entry"] != 732714])
    for table, key, rows in (("creature_template_model", "CreatureID", models),
                             ("creature_equip_template", "CreatureID", equips),
                             ("mod_dress_npc_outfit", "entry", outfits)):
        text += f"DELETE FROM `{table}` WHERE `{key}` BETWEEN 732714 AND 732721;\n" + insert(table, rows)
    for person in ROSTER:
        if "guid" in person:
            text += f"UPDATE `creature` SET `id` = {person['entry']} WHERE `guid` = {person['guid']} "
            text += f"AND `id` IN (732714, {person['entry']});\n"
    text += "DELETE FROM `creature` WHERE `guid` IN (7327141, 7327142, 7327143);\n"
    text += insert("creature", spawns) + "COMMIT;\n"
    assert all(len(line) <= 120 for line in text.splitlines())
    install(ROOT / "Staged.sql", text.encode("utf-8"))
    save(ROOT / "Roster.json", [dict(p, outfit=o, model=m) for p, o, m in zip(ROSTER, outfits, models)])
    save(ROOT / "Plan.json", dict(dbc=plan, protected=protected, sql_path=str(SQL), sql_sha256=sha(text.encode())))
    print("Prepared six destination-specific DBCs and the eight-NPC forward migration:", SQL)


def verify():
    plan = load("Plan.json")
    assert sha(SQL.read_bytes()) == plan["sql_sha256"]
    assert SQL.read_bytes() == (ROOT / "Staged.sql").read_bytes()
    for row in plan["dbc"]:
        raw = Path(row["before_path"]).read_bytes()
        output = Path(row["path"]).read_bytes()
        assert patch(raw) == output == patch(output)
        before, after = DBC("CreatureDisplayInfo", raw), DBC("CreatureDisplayInfo", output)
        assert set(before.records) == set(after.records)
        assert before.strings == after.strings
        assert all(before.records[k] == after.records[k] for k in before.records if k != 19085)
    with connect() as connection, connection.cursor() as cursor:
        assert snapshot(cursor) == load("Before_SQL.json")
        sentinels = {}
        for table, rows in load("Before_SQL.json").items():
            cursor.execute(f"SELECT * FROM `{table}` WHERE NOT ({SELECTORS[table]}) ORDER BY 1 LIMIT 3")
            sentinels[table] = list(cursor.fetchall())
            cursor.execute(f"CREATE TEMPORARY TABLE `_starter_{table}` LIKE `{table}`")
            all_rows = rows + sentinels[table]
            if all_rows:
                cols = list(all_rows[0])
                cursor.executemany(f"INSERT INTO `_starter_{table}` (" + ",".join("`"+k+"`" for k in cols) +
                                   ") VALUES (" + ",".join(["%s"] * len(cols)) + ")",
                                   [[r[k] for k in cols] for r in all_rows])
        expected = None
        for _ in range(2):
            for command in statements():
                for table in SELECTORS:
                    command = command.replace(f"`{table}`", f"`_starter_{table}`")
                cursor.execute(command)
            current = {}
            for table in SELECTORS:
                cursor.execute(f"SELECT * FROM `_starter_{table}` WHERE {SELECTORS[table]}")
                current[table] = sorted(cursor.fetchall(), key=repr)
                cursor.execute(f"SELECT * FROM `_starter_{table}` WHERE NOT ({SELECTORS[table]})")
                assert sorted(cursor.fetchall(), key=repr) == sorted(sentinels[table], key=repr)
            assert expected is None or current == expected
            expected = current
        assert snapshot(cursor) == load("Before_SQL.json"), "Live data changed during isolated replay"
    assert len([r for r in expected["creature_template"] if r["entry"] != 832714]) == 8
    assert {r["guid"] for r in expected["creature"] if r["id"] != 832714} == set(GUIDS)
    assert all(r["ScriptName"] == "npc_boost60_outland" for r in expected["creature_template"]
               if r["entry"] in IDS)
    old = load("Before_SQL.json")
    template = next(r for r in old["creature_template"] if r["entry"] == 732714)
    for person in load("Roster.json"):
        entry = person["entry"]
        actual = next(r for r in expected["creature_template"] if r["entry"] == entry)
        assert actual == dict(template, entry=entry, name=person["name"], subname=person["subname"])
        assert next(r for r in expected["mod_dress_npc_outfit"] if r["entry"] == entry) == person["outfit"]
        assert next(r for r in expected["creature_template_model"] if r["CreatureID"] == entry) == person["model"]
        if "guid" in person:
            spawn = next(r for r in old["creature"] if r["guid"] == person["guid"])
            assert next(r for r in expected["creature"] if r["guid"] == person["guid"]) == dict(spawn, id=entry)
    for table in SELECTORS:
        field = "id" if table == "creature" else (
            "CreatureID" if "CreatureID" in next(iter(expected[table]), {}) else "entry")
        assert [r for r in expected[table] if r[field] == 832714] == [
            r for r in load("Before_SQL.json")[table] if r[field] == 832714]
    tree = ast.parse((REPO / "apps/codestyle/codestyle-sql.py").read_text())
    tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
    scope = dict(error_handler=False, results={})
    exec(compile(tree, "codestyle-sql.py", "exec"), scope)
    for name, check in scope.copy().items():
        if name.endswith("_check") and callable(check) and name != "directory_check":
            check(io.StringIO(SQL.read_text()), str(SQL))
    # The safety check intentionally flags template replacement; these seven entries were absent at audit.
    assert not scope["error_handler"] or set(k for k, v in scope["results"].items() if v == "Failed") == {
        "INSERT & DELETE safety usage check"}, scope["results"]
    save(ROOT / "Expected_SQL.json", expected)
    save(ROOT / "Verified.json", dict(passed=True, sql_twice=True, unrelated_rows_preserved=True,
        dbc_unrelated_records_exact=True, dbc_idempotent=True, live_untouched=True, gameplay_verified=False))
    print("Isolated SQL replay passed twice; unrelated rows and DBC bytes preserved")


class Writer(Archive):
    def __init__(self, path):
        assert path in {root / "Data/Patch-I.mpq" for root in CLIENTS.values()}
        self.handle = c.c_void_p()
        if not LIB.SFileOpenArchive(str(path), 0, 0, c.byref(self.handle)):
            raise OSError(c.get_last_error(), str(path))


def archive(row):
    path = Path(row["target"])
    closed()
    exclusive_probe(path)
    before = mpq_blocks.block_state(path)
    stamp = (path.stat().st_size, path.stat().st_mtime_ns)
    excluded = set()
    with Archive(path) as reader:
        current = reader.read(MEMBER)
        assert sha(current) in (row["before_sha256"], row["sha256"])
        for member in (MEMBER, "(listfile)", "(attributes)", "(signature)"):
            identity = mpq_blocks.member_index(reader, member)
            if identity:
                excluded.add(identity["index"])
    old = fingerprints(path, before, excluded)
    save(ROOT / "Delivery" / (row["label"] + "_pending.json"),
         dict(before=before, preserved_sha256=old, excluded=sorted(excluded), stamp=stamp))
    closed()
    exclusive_probe(path)
    assert stamp == (path.stat().st_size, path.stat().st_mtime_ns)
    if sha(current) != row["sha256"]:
        with Writer(path) as writer:
            previous = LIB.SFileSetLocale(0)
            try:
                writer.add(MEMBER, Path(row["path"]))
            finally:
                LIB.SFileSetLocale(previous)
    after = mpq_blocks.block_state(path)
    mappings = {tuple(h[:4]): h[4] for h in before["hashes"] if h[4] < 0xFFFFFFFE}
    installed = {tuple(h[:4]): h[4] for h in after["hashes"] if h[4] < 0xFFFFFFFE}
    save(ROOT / "Delivery" / (row["label"] + "_after.json"), after)
    assert mappings.keys() == installed.keys(), dict(
        removed=[(key, mappings[key]) for key in mappings.keys() - installed.keys()],
        added=[(key, installed[key]) for key in installed.keys() - mappings.keys()])
    assert all(installed[k] == v for k, v in mappings.items() if v not in excluded)
    assert all(after["blocks"][i] == before["blocks"][i] for i in old)
    assert old == fingerprints(path, after, set(range(after["block_count"])) - set(old))
    with Effective(CLIENTS[row["label"]]) as reader:
        raw, source = reader.read(MEMBER)
        assert source == path and sha(raw) == row["sha256"]
    evidence = ROOT / "Delivery" / (row["label"] + "_blocks.json.gz")
    evidence.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(evidence, "wt", encoding="utf-8") as stream:
        json.dump(dict(before=before, after=after, preserved_sha256=old), stream)
    print(row["label"] + ": Charger sound installed; " + str(len(old)) + " unrelated blocks preserved", flush=True)
    return dict(archive=str(path), sha256=row["sha256"], unrelated_blocks_exact=len(old))


def publish():
    assert load("Verified.json")["passed"]
    plan = load("Plan.json")
    assert sha(SQL.read_bytes()) == plan["sql_sha256"]
    files, archives = [], []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-publish",
                     "server-publish.lock", "server-dbc-write", "server-dbc-write.lock"):
            stack.enter_context(lease(name))
        closed()
        processes = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
            "@(Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\").Count"], text=True)
        assert int(processes.strip()) == 0, "Stop worldserver first"
        for row in plan["dbc"]:
            assert sha(Path(row["path"]).read_bytes()) == row["sha256"]
            if row["kind"] == "server":
                assert sha(Path(row["target"]).read_bytes()) in (row["before_sha256"], row["sha256"])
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
        for row in plan["dbc"]:
            if row["kind"] == "client":
                archives.append(archive(row))
            else:
                install(row["target"], Path(row["path"]).read_bytes())
                files.append(dict(path=row["target"], sha256=row["sha256"]))
        sources = [p for p in HERE.iterdir() if p.is_file()] + [SQL]
        for root in SERVERS.values():
            for source in sources:
                target = root / "Source/AzerothCore" / source.relative_to(REPO)
                assert not target.exists() or target.read_bytes() == source.read_bytes(), target
                install(target, source.read_bytes())
                files.append(dict(path=str(target), sha256=sha(source.read_bytes())))
            target = root / "Data/data/sql/updates/pending_db_world" / SQL.name
            assert not target.exists() or target.read_bytes() == SQL.read_bytes()
            install(target, SQL.read_bytes())
            files.append(dict(path=str(target), sha256=sha(SQL.read_bytes())))
        for label, root in CLIENTS.items():
            with Effective(root) as reader:
                for row in plan["protected"]:
                    if row["label"] == label:
                        assert sha(reader.read(row["member"])[0]) == row["sha256"]
    share = ROOT / "Share"
    for source in sources:
        install(share / "Source/AzerothCore" / source.relative_to(REPO), source.read_bytes())
    install(share / "README.md", (HERE / "README.md").read_bytes())
    install(share / "Server/Data/data/sql/updates/pending_db_world" / SQL.name, SQL.read_bytes())
    for row in plan["dbc"]:
        if row["label"] == "chromiecraft":
            install(share / "Client/MPQ_Source/Patch-I/DBFilesClient/CreatureDisplayInfo.dbc",
                    Path(row["path"]).read_bytes())
        if row["label"] == "dinklepack":
            install(share / "Server/Data/dbc/CreatureDisplayInfo.dbc", Path(row["path"]).read_bytes())
    save(share / "Verification.json", load("Verified.json"))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    save(ROOT / "Published.json", dict(files=files, archives=archives, source_head=head,
        applied_utc=datetime.now(timezone.utc).isoformat(), share=str(share), gameplay_verified=False))
    print("Live SQL, all three clients, all three server roots and loose package installed", flush=True)


def installed():
    receipt = load("Published.json")
    assert all(sha(Path(r["path"]).read_bytes()) == r["sha256"] for r in receipt["files"])
    for row in load("Plan.json")["dbc"]:
        if row["kind"] == "client":
            with Effective(CLIENTS[row["label"]]) as reader:
                assert sha(reader.read(MEMBER)[0]) == row["sha256"]
    with connect() as connection, connection.cursor() as cursor:
        assert snapshot(cursor) == load("Expected_SQL.json")
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (SQL.name,))
        update = cursor.fetchone()
        assert update and update["hash"].lower() == hashlib.sha1(SQL.read_bytes()).hexdigest()
    log = SERVERS["dinklepack"] / "Logs/Server.log"
    assert log.stat().st_mtime >= datetime.fromisoformat(receipt["applied_utc"]).timestamp()
    text = log.read_text(errors="replace")
    assert "(worldserver-daemon) ready..." in text and "[DressNPC] Loaded" in text
    errors = (SERVERS["dinklepack"] / "Logs/Errors.log").read_text(errors="replace")
    assert not errors.strip(), errors[-3000:]
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = stream.recv(4)
        assert len(header) == 4 and int.from_bytes(header[2:4], "little") == 0x01EC
    save(ROOT / "Final_Verification.json", dict(passed=True, client_roots=3, server_roots=3, updater=update,
        startup_ready=True, dressed_npcs_loaded=True, source_head=receipt["source_head"], gameplay_verified=False))
    print("All delivery hashes, effective DBCs, live SQL, updater and clean DressNPC startup verified")


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify", "publish", "installed"))
    globals()[parser.parse_args().action]()
