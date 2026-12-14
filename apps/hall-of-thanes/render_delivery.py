"""Publish native DXT5 Hall presentation assets and map registrations through the final ZC patch."""
import argparse
from contextlib import ExitStack
import ctypes as c
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct

from common import Archive, LIB, ROOT, SERVERS, load, save
from map_delivery import PROFILES, TABLES, definitions, row_equal
from publish import ARCHIVES, Writer, digest, exclusive, fingerprints, lease
from registration import encode, parse
import mpq_blocks

REPORTS = ROOT / "Reports/Render_Correction"
PAYLOAD = ROOT / "Payload/Render_Correction"
WORK = ARCHIVES / "Render_Correction"


def prepare():
    previous = ROOT / "Reports/Registration_Rows_Maps.json"
    snapshot = REPORTS / "Previous_Registration_Rows.json"
    if not snapshot.exists():
        save(snapshot, load(previous))
    prior, canonical = load(snapshot), definitions()
    plan = []
    for kind, profiles in (("client", PROFILES), ("server", SERVERS)):
        for profile, folder in profiles.items():
            for table in TABLES if kind == "client" else ("WorldMapArea", "DungeonMap"):
                if kind == "client":
                    with Archive(folder / "Data/Patch-I.mpq") as archive:
                        raw = archive.read(f"DBFilesClient\\{table}.dbc")
                else:
                    raw = (folder / "Data/dbc" / (table + ".dbc")).read_bytes()
                dbc = parse(table, raw)
                owned = {row["ID"] for row in canonical[table]}
                for row in canonical[table]:
                    actual = dbc.rows[row["ID"]]
                    old = next(old for old in prior[table] if old["ID"] == row["ID"])
                    assert row_equal(actual, old) or row_equal(actual, row), (profile, table)
                    if not row_equal(actual, row):
                        dbc.put(row)
                assert all(dbc.records[key] == value for key, value in dbc.original_records.items() if key not in owned)
                output = PAYLOAD / kind / profile / (table + ".dbc")
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(encode(table, dbc))
                plan.append(dict(kind=kind, profile=profile, table=table, path=str(output),
                                 before=hashlib.sha256(raw).hexdigest(), after=digest(output)))
    save(REPORTS / "DBC_Plan.json", plan)
    save(previous, canonical)
    assets = []
    base = ROOT / "Payload/Assets"
    for prefix in ("Textures/Minimap", "Interface/WorldMap/HallOfThanes", "Interface/Glues/LoadingScreens",
                   "Interface/LFGFrame"):
        for path in (base / prefix).glob("*.blp"):
            raw = path.read_bytes()
            assert raw[:12] == b"BLP2\x01\x00\x00\x00\x02\x08\x07\x01", path
            width, height = struct.unpack_from("<2I", raw, 12)
            offsets, sizes = struct.unpack_from("<16I", raw, 20), struct.unpack_from("<16I", raw, 84)
            for index, offset in enumerate(offsets):
                if not offset:
                    assert sizes[index] == 0
                    continue
                expected = ((max(1, width >> index) + 3) // 4) * ((max(1, height >> index) + 3) // 4) * 16
                assert sizes[index] == expected and offset >= 1172 and offset + expected <= len(raw), path
            assets.append(dict(member=path.relative_to(base).as_posix().replace("/", "\\"),
                               path=str(path), after=digest(path)))
    save(REPORTS / "Assets.json", assets)
    bounds = canonical["DungeonMap"][0]
    height = int(1002 * (bounds["MaxY"] - bounds["MinY"]) / (bounds["MaxX"] - bounds["MinX"]))
    assert height == 668
    save(REPORTS / "Native_Texture_Contract.json", dict(passed=True, textures=len(assets),
         color_encoding=2, alpha_depth=8, preferred_format=7, gpu_format="DXT5", world_map_height=height))
    print("Prepared ZC presentation correction:", len(assets), "DXT5 textures; native map height 668", flush=True)


def stage():
    plan = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        for profile, folder in PROFILES.items():
            target = folder / "Data/patch-ZC.mpq"
            candidate = WORK / "Candidates" / profile / target.name
            backup = ROOT / "Rollback/Render_Correction" / profile / target.name
            assert not candidate.exists() and not backup.exists()
            entries = load(REPORTS / "Assets.json") + [dict(member=f"DBFilesClient\\{row['table']}.dbc",
                path=row["path"], after=row["after"]) for row in load(REPORTS / "DBC_Plan.json")
                if row["kind"] == "client" and row["profile"] == profile]
            stamp = [target.stat().st_size, target.stat().st_mtime_ns]
            before = digest(target)
            candidate.parent.mkdir(parents=True, exist_ok=True)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            assert digest(backup) == before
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
                assert LIB.SFileSetMaxFileCount(archive.handle, max(state["hash_count"], 2048)), c.get_last_error()
                for row in entries:
                    assert digest(row["path"]) == row["after"]
                    archive.add(row["member"], Path(row["path"]))
            updated = mpq_blocks.block_state(candidate)
            indices = {row["index"] for row in state["blocks"] if row["flags"] & 0x80000000} - excluded
            old_map = {tuple(row[:4]): row[4] for row in state["hashes"] if row[4] in indices}
            new_map = {tuple(row[:4]): row[4] for row in updated["hashes"] if row[4] < 0xFFFFFFFE}
            assert all(new_map.get(key) == value for key, value in old_map.items())
            assert all(updated["blocks"][key] == state["blocks"][key] for key in indices)
            hashes = fingerprints(target, state, indices)
            assert fingerprints(candidate, updated, indices) == hashes
            proof = REPORTS / (profile + "_preserved.json.gz")
            with gzip.open(proof, "wt", encoding="utf-8") as stream:
                json.dump(hashes, stream)
            with Archive(candidate) as archive:
                assert all(hashlib.sha256(archive.read(row["member"])).hexdigest() == row["after"] for row in entries)
            assert [target.stat().st_size, target.stat().st_mtime_ns] == stamp
            plan.append(dict(profile=profile, target=str(target), candidate=str(candidate), backup=str(backup),
                stamp=stamp, before=before, after=digest(candidate), entries=entries, preserved_blocks=len(indices),
                proof=str(proof), installed=False))
            save(REPORTS / "Archive_Plan.json", plan)
            print("Verified corrected ZC candidate:", profile, len(entries), "members", flush=True)


def install():
    plan = load(REPORTS / "Archive_Plan.json")
    assert len(plan) == 4
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-publish", "server-publish.lock"):
            stack.enter_context(lease(name))
        for row in plan:
            target = Path(row["target"])
            assert [target.stat().st_size, target.stat().st_mtime_ns] == row["stamp"]
            assert digest(row["candidate"]) == row["after"]
            exclusive(target)
        for row in plan:
            exclusive(Path(row["target"]))
            os.replace(row["candidate"], row["target"])
            assert digest(row["target"]) == row["after"]
            row["installed"] = True
            save(REPORTS / "Archive_Plan.json", plan)
            print("Published corrected native DXT5 presentation in ZC:", row["profile"], flush=True)
        files = []
        for row in load(REPORTS / "DBC_Plan.json"):
            if row["kind"] != "server":
                continue
            target = SERVERS[row["profile"]] / "Data/dbc" / (row["table"] + ".dbc")
            assert digest(target) == row["before"]
            backup = ROOT / "Rollback/Render_Correction/Server" / row["profile"] / target.name
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            staging = (Path(r"F:\Codex_Deployment_Staging\HallOfThanes_20261019")
                       if target.drive.upper() == "F:" else WORK) / "Server" / row["profile"] / target.name
            staging.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(row["path"], staging)
            os.replace(staging, target)
            assert digest(target) == row["after"]
            files.append(dict(row, target=str(target), backup=str(backup)))
        save(REPORTS / "Server_Installed.json", dict(files=files, restart_required=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "stage", "install"))
    args = parser.parse_args()
    {"prepare": prepare, "stage": stage, "install": install}[args.action]()
