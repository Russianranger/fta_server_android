"""Add Hall minimap quads, native floor registration and loading art without replacing unrelated content."""
import argparse
from contextlib import ExitStack
import ctypes as c
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil

from common import (Archive, CLIENTS, DUNGEON_CHUNK_BASE, DUNGEON_MAP_ID, LIB, LOADING_SCREEN_ID,
                    MAP_BOUNDS, MAP_ID, MIN_LEVEL, TARGET_LEVEL, MAX_QUEUE_LEVEL, ROOT, SERVERS, load, save)
from finish_delivery import NATIVE
from publish import ARCHIVES, Writer, digest, exclusive, fingerprints, lease
from registration import encode, parse
import mpq_blocks

PROFILES = dict(CLIENTS, native=NATIVE)
TABLES = ("Map", "AreaTable", "LFGDungeons", "WorldMapArea", "DungeonMap", "DungeonMapChunk", "LoadingScreens")
INDEX = "Textures\\Minimap\\md5translate.trs"
PAYLOAD = ROOT / "Payload/Map_Media"
REPORTS = ROOT / "Reports/Map_Media"
WORK = ARCHIVES / "Map_Media"
ROLLBACK = ROOT / "Rollback/Map_Media"


def row_equal(actual, expected):
    return all(math.isclose(actual[key], value, abs_tol=.002, rel_tol=0) if isinstance(value, float)
               else actual[key] == value for key, value in expected.items())


def definitions():
    rows = load(ROOT / "Reports/Registration_Rows_Entrances.json")
    rows["Map"][0]["LoadingScreenID"] = LOADING_SCREEN_ID
    for field in ("MapDescription0_Lang", "MapDescription1_Lang"):
        rows["Map"][0][field + "[0]"] = "A level 13 dungeon for five players. Minimum level 10."
    rows["AreaTable"][0]["ExplorationLevel"] = TARGET_LEVEL
    rows["LFGDungeons"][0].update(MinLevel=MIN_LEVEL, MaxLevel=MAX_QUEUE_LEVEL, Target_Level=TARGET_LEVEL,
        Target_Level_Min=TARGET_LEVEL, Target_Level_Max=MAX_QUEUE_LEVEL, Order_Index=TARGET_LEVEL)
    rows["LFGDungeons"][0]["Description_Lang[0]"] = "Level 13, five players. Minimum level 10. Encounters pending."
    left, right, top, bottom = MAP_BOUNDS
    rows["WorldMapArea"][0].update(LocLeft=left, LocRight=right, LocTop=top, LocBottom=bottom)
    rows["DungeonMap"] = [dict(ID=DUNGEON_MAP_ID, MapID=MAP_ID, FloorIndex=1,
        MinX=right, MaxX=left, MinY=bottom, MaxY=top, ParentWorldMapID=341)]
    groups = load(ROOT / "Reports/Groups.json")
    rows["DungeonMapChunk"] = [dict(ID=DUNGEON_CHUNK_BASE + i, MapID=MAP_ID,
        WmoGroupID=group["group_id"], DungeonMapID=DUNGEON_MAP_ID, MinZ=-10000.0)
        for i, group in enumerate(groups)]
    rows["LoadingScreens"] = [dict(ID=LOADING_SCREEN_ID, Name="Hall of Thanes",
        FileName="Interface\\Glues\\LoadingScreens\\FtaHallOfThanes.blp", HasWideScreen=1)]
    return rows


def index_mappings(raw):
    result = {}
    for line in raw.decode("utf-8-sig").splitlines():
        if "\t" in line:
            alias, filename = line.split("\t", 1)
            result[alias.lower()] = filename.strip()
    return result


def active_index(folder):
    # Custom root patches are loaded after the stock/locale archives. Inspect the highest
    # installed root patch that actually supplies the index, rather than using a stock donor.
    def priority(path):
        name = path.stem.lower()
        return (2, name[6:]) if name.startswith("patch-") else (1, "") if name == "patch" else (0, name)
    paths = sorted((folder / "Data").glob("*.mpq"), key=priority, reverse=True)
    for path in paths:
        with Archive(path) as archive:
            if archive.has(INDEX):
                assert path.name.lower() in ("patch-zb.mpq", "patch-zc.mpq"), ("Review index precedence", path)
                return path, archive.read(INDEX)
    raise AssertionError("Missing global minimap index: " + str(folder))


def prepare():
    prior = load(ROOT / "Reports/Registration_Rows_Entrances.json")
    canonical = definitions()
    plan = []
    for kind, destinations in (("client", PROFILES), ("server", SERVERS)):
        for profile, folder in destinations.items():
            for table in TABLES:
                target = folder / "Data/dbc" / (table + ".dbc")
                if kind == "client":
                    with Archive(folder / "Data/Patch-I.mpq") as archive:
                        raw = archive.read(f"DBFilesClient\\{table}.dbc")
                    before = hashlib.sha256(raw).hexdigest()
                else:
                    donor = target if target.exists() else SERVERS["repack"] / "Data/dbc" / target.name
                    if donor.exists():
                        raw = donor.read_bytes()
                    else:
                        # Client-only presentation tables may be absent from server extractors.
                        with Archive(CLIENTS["chromie"] / "Data/Patch-I.mpq") as archive:
                            raw = archive.read(f"DBFilesClient\\{table}.dbc")
                    before = digest(target) if target.exists() else None
                dbc = parse(table, raw)
                owned = {row["ID"] for row in canonical[table]}
                if table in ("DungeonMap", "DungeonMapChunk"):
                    assert not [row for entry, row in dbc.rows.items()
                                if row["MapID"] == MAP_ID and entry not in owned], (profile, table)
                for row in canonical[table]:
                    if row["ID"] in dbc.rows:
                        actual = dbc.rows[row["ID"]]
                        expected = prior[table][0] if table in prior else row
                        assert row_equal(actual, expected) or row_equal(actual, row), (profile, table, actual)
                        if row_equal(actual, row):
                            continue
                    else:
                        assert table not in prior, ("Missing installed Hall definition", profile, table)
                    dbc.put(row)
                assert all(dbc.records[entry] == data for entry, data in dbc.original_records.items()
                           if entry not in owned), (profile, table, "Unrelated record changed")
                rebuilt = encode(table, dbc)
                after = parse(table, rebuilt)
                assert all(row_equal(after.rows[row["ID"]], row) for row in canonical[table])
                assert after.strings.startswith(parse(table, raw).strings)
                output = PAYLOAD / kind / profile / target.name
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(rebuilt)
                plan.append(dict(kind=kind, profile=profile, table=table, path=str(output),
                    before=before, after=digest(output), preserved_records=len(dbc.original_records.keys() - owned)))
            print("Prepared native map/floor/loading registrations:", kind, profile, flush=True)
    save(REPORTS / "DBC_Plan.json", plan)
    save(ROOT / "Reports/Registration_Rows_Maps.json", canonical)
    new = load(ROOT / "Reports/Minimap_Art.json")["mappings"]
    indexes = []
    for profile, folder in PROFILES.items():
        donor, raw = active_index(folder)
        before = index_mappings(raw)
        for alias, filename in new.items():
            assert alias.lower() not in before or before[alias.lower()] == filename, alias
        suffix = b"" if raw.endswith(b"\n") else b"\r\n"
        suffix += b"".join((alias + "\t" + name + "\r\n").encode("ascii") for alias, name in new.items()
                           if alias.lower() not in before)
        merged = raw + suffix
        after = index_mappings(merged)
        assert all(after[key] == value for key, value in before.items())
        assert all(after[alias.lower()] == filename for alias, filename in new.items())
        output = PAYLOAD / "index" / profile / "md5translate.trs"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(merged)
        output.with_suffix(".original.trs").write_bytes(raw)
        indexes.append(dict(profile=profile, donor=str(donor), donor_stamp=stamp(donor),
            donor_sha256=hashlib.sha256(raw).hexdigest(), path=str(output), after=digest(output),
            preserved_aliases=len(before), added_aliases=len(after) - len(before)))
    save(REPORTS / "Index_Plan.json", indexes)
    print("Prepared all global minimap indexes; existing mappings retained verbatim", flush=True)


def stamp(path):
    return [path.stat().st_size, path.stat().st_mtime_ns]


def entries_for(profile, folder, filename):
    if filename.lower() == "patch-i.mpq":
        requested = [dict(member=f"DBFilesClient\\{row['table']}.dbc", path=row["path"],
                          expected_before=row["before"], after=row["after"])
                     for row in load(REPORTS / "DBC_Plan.json")
                     if row["kind"] == "client" and row["profile"] == profile]
    elif filename.lower() == "patch-zc.mpq":
        row = next(row for row in load(REPORTS / "Index_Plan.json") if row["profile"] == profile)
        donor, raw = active_index(folder)
        assert str(donor) == row["donor"] and stamp(donor) == row["donor_stamp"]
        assert hashlib.sha256(raw).hexdigest() == row["donor_sha256"]
        requested = [dict(member=INDEX, path=row["path"], after=row["after"])]
    else:
        base = ROOT / "Payload/Assets"
        prefixes = ("Textures/Minimap", "Interface/WorldMap/HallOfThanes", "Interface/Glues/LoadingScreens")
        paths = [path for prefix in prefixes for path in (base / prefix).rglob("*") if path.is_file()]
        requested = [dict(member=path.relative_to(base).as_posix().replace("/", "\\"),
                          path=str(path), after=digest(path)) for path in sorted(paths)]
    result = []
    with Archive(folder / "Data" / filename) as archive:
        for row in requested:
            before = hashlib.sha256(archive.read(row["member"])).hexdigest() if archive.has(row["member"]) else None
            assert "expected_before" not in row or before == row["expected_before"], (profile, row["member"])
            if before != row["after"]:
                result.append(dict(row, before=before))
    return result


def stage_profile(profile):
    folder = PROFILES[profile]
    plan_path = REPORTS / "Archive_Plan.json"
    plan = load(plan_path) if plan_path.exists() else []
    for filename in ("patch-X.MPQ", "patch-ZC.mpq", "Patch-I.mpq"):
        target = folder / "Data" / filename
        existing = next((row for row in plan if row["target"] == str(target)), None)
        if existing and existing["installed"]:
            assert digest(target) == existing["after"], ("Installed archive drift", target)
            continue
        entries = entries_for(profile, folder, filename)
        if not entries:
            continue
        before_stamp, before_hash = stamp(target), digest(target)
        candidate = WORK / "Candidates" / profile / filename
        backup = ROLLBACK / "Archives" / profile / filename
        if existing:
            assert before_stamp == existing["stamp"] and before_hash == existing["before"]
            assert digest(candidate) == existing["after"], ("Staged archive drift", candidate)
            old = {row["member"]: row["after"] for row in existing["entries"]}
            new = {row["member"]: row["after"] for row in entries}
            if old == new:
                continue
            assert old.keys() <= new.keys(), "Restaging cannot silently remove a prepared member"
        else:
            assert not candidate.exists() and not backup.exists(), "Inspect interrupted staging before retrying"
            candidate.parent.mkdir(parents=True, exist_ok=True)
            backup.parent.mkdir(parents=True, exist_ok=True)
        print("Staging map/media archive:", profile, filename, len(entries), "members", flush=True)
        if not existing:
            shutil.copy2(target, backup)
        assert digest(backup) == before_hash
        if not existing:
            shutil.copy2(target, candidate)
        state = mpq_blocks.block_state(target)
        excluded = set()
        with Archive(target) as archive:
            for member in [row["member"] for row in entries] + ["(listfile)", "(attributes)", "(signature)"]:
                block = mpq_blocks.member_index(archive, member)
                if block is not None:
                    excluded.add(block["index"])
        with Writer(candidate) as archive:
            LIB.SFileSetMaxFileCount.argtypes = [c.c_void_p, c.c_uint32]
            LIB.SFileSetMaxFileCount.restype = c.c_bool
            capacity = max(state["hash_count"], 1 << (state["block_count"] + len(entries) + 16).bit_length())
            assert LIB.SFileSetMaxFileCount(archive.handle, capacity), c.get_last_error()
            for row in entries:
                assert digest(row["path"]) == row["after"]
                archive.add(row["member"], Path(row["path"]))
        updated = mpq_blocks.block_state(candidate)
        indices = {row["index"] for row in state["blocks"] if row["flags"] & 0x80000000} - excluded
        old_map = {tuple(row[:4]): row[4] for row in state["hashes"] if row[4] in indices}
        new_map = {tuple(row[:4]): row[4] for row in updated["hashes"] if row[4] < 0xFFFFFFFE}
        assert all(new_map.get(key) == value for key, value in old_map.items())
        assert all(updated["blocks"][index] == state["blocks"][index] for index in indices)
        hashes = fingerprints(target, state, indices)
        assert fingerprints(candidate, updated, indices) == hashes
        proof = REPORTS / "Preservation" / (profile + "_" + filename + ".json.gz")
        proof.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(proof, "wt", encoding="utf-8") as stream:
            json.dump(hashes, stream)
        with Archive(candidate) as archive:
            assert all(hashlib.sha256(archive.read(row["member"])).hexdigest() == row["after"] for row in entries)
        assert stamp(target) == before_stamp, ("Archive changed during staging", target)
        staged = dict(profile=profile, target=str(target), candidate=str(candidate), backup=str(backup),
            stamp=before_stamp, before=before_hash, after=digest(candidate), entries=entries,
            preserved_blocks=len(indices), proof=str(proof), installed=False)
        if existing:
            existing.update(staged)
        else:
            plan.append(staged)
        save(plan_path, plan)
        print("Verified archive and unrelated blocks:", profile, filename, len(indices), flush=True)


def install_clients():
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        for folder in PROFILES.values():
            for filename in ("Patch-I.mpq", "patch-X.MPQ", "patch-ZC.mpq"):
                exclusive(folder / "Data" / filename)
        # Publish one complete profile at a time; full rollback archives live on D:.
        for profile in PROFILES:
            stage_profile(profile)
            plan = load(REPORTS / "Archive_Plan.json")
            pending = [row for row in plan if row["profile"] == profile and not row["installed"]]
            for row in pending:
                target = Path(row["target"])
                assert stamp(target) == row["stamp"], ("Archive drift", target)
                assert digest(row["candidate"]) == row["after"]
                exclusive(target)
            for row in pending:
                target = Path(row["target"])
                assert stamp(target) == row["stamp"]
                exclusive(target)
                os.replace(row["candidate"], target)
                assert digest(target) == row["after"]
                row["installed"] = True
                save(REPORTS / "Archive_Plan.json", plan)
                print("Published and hash-verified:", profile, target.name, flush=True)
            verify_profile(profile)


def install_servers(locked=False):
    rows = []
    with ExitStack() as stack:
        if not locked:
            for name in ("server-publish", "server-publish.lock"):
                stack.enter_context(lease(name))
        for row in load(REPORTS / "DBC_Plan.json"):
            if row["kind"] != "server":
                continue
            target = SERVERS[row["profile"]] / "Data/dbc" / (row["table"] + ".dbc")
            assert (digest(target) if target.exists() else None) in (row["before"], row["after"]), target
            if target.exists() and digest(target) == row["after"]:
                continue
            backup = ROLLBACK / "Server" / row["profile"] / target.name
            if target.exists():
                assert not backup.exists()
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup)
                assert digest(backup) == row["before"]
            staging = (Path(r"F:\Codex_Deployment_Staging\HallOfThanes_20261019")
                       if target.drive.upper() == "F:" else WORK) / "Server" / row["profile"] / target.name
            staging.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(row["path"], staging)
            assert digest(staging) == row["after"]
            os.replace(staging, target)
            assert digest(target) == row["after"]
            rows.append(dict(row, target=str(target), backup=str(backup) if row["before"] else None))
    save(REPORTS / "Server_Installed.json", dict(files=rows, core_restart_required=True,
         reason="The running core caches LFG and area levels at startup"))


def verify_profile(profile):
    from verify_installed import registrations

    folder = PROFILES[profile]
    with Archive(folder / "Data/Patch-I.mpq") as archive, Archive(folder / "Data/patch-ZC.mpq") as final:
        def table_bytes(table):
            member = f"DBFilesClient\\{table}.dbc"
            return (final if final.has(member) else archive).read(member)
        registrations(table_bytes, definitions())
        chunks = parse("DungeonMapChunk", table_bytes("DungeonMapChunk"))
        keys = [(row["MapID"], row["WmoGroupID"], row["MinZ"]) for row in chunks.rows.values()]
        assert keys == sorted(keys), "Native dungeon-floor lookup requires physical map/group/height ordering"
    donor, raw = active_index(folder)
    assert donor.name.lower() == "patch-zc.mpq"
    original = (PAYLOAD / "index" / profile / "md5translate.original.trs").read_bytes()
    assert raw.startswith(original), "Pre-existing global minimap index changed"
    mappings = index_mappings(raw)
    tiles = load(ROOT / "Reports/Minimap_Art.json")["tiles"]
    with Archive(folder / "Data/patch-X.MPQ") as archive, Archive(folder / "Data/patch-ZC.mpq") as final:
        def asset_bytes(member):
            return (final if final.has(member) else archive).read(member)
        for tile in tiles:
            assert mappings[tile["alias"].lower()] == Path(tile["member"]).name
            assert hashlib.sha256(asset_bytes(tile["member"])).hexdigest() == tile["sha256"]
        for prefix in ("Interface/WorldMap/HallOfThanes", "Interface/Glues/LoadingScreens"):
            for path in (ROOT / "Payload/Assets" / prefix).glob("*.blp"):
                member = path.relative_to(ROOT / "Payload/Assets").as_posix()
                assert hashlib.sha256(asset_bytes(member)).hexdigest() == digest(path)
    print("Verified floor, minimap index/tiles, loading art and entrance discovery:", profile, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "stage", "clients", "servers", "verify"))
    parser.add_argument("--profile", choices=tuple(PROFILES), default="chromie")
    args = parser.parse_args()
    if args.action == "stage":
        with ExitStack() as stack:
            for name in ("client-archive-write", "client-archive-write.lock"):
                stack.enter_context(lease(name))
            stage_profile(args.profile)
    elif args.action == "verify":
        for profile in PROFILES:
            verify_profile(profile)
    else:
        {"prepare": prepare, "clients": install_clients, "servers": install_servers}[args.action]()
