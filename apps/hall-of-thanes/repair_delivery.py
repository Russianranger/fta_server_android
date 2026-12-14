"""Deliver the verified water fix and both dungeon entrances without replacing unrelated data."""
import argparse
from contextlib import ExitStack
import ctypes as c
import gzip
import json
import os
from pathlib import Path
import shutil
import socket
import time

from common import (Archive, CLIENTS, FIX_MIGRATION, LIB, REPO, ROOT, SERVERS,
                    WMO_MEMBER, query, save)
from finish_delivery import NATIVE
from publish import Writer, digest, exclusive, fingerprints, lease, load, server_tools, start_world
import mpq_blocks
from registration import encode, parse

WORK = Path(r"G:\Codex_AtomicDeployment\HallOfThanes_20261019\Correction")
REPORTS = ROOT / "Reports/Correction"


def merged(name, raw, additions):
    dbc = parse(name, raw)
    owned = {r["ID"] for r in additions}
    for row in additions:
        dbc.put(row)
    assert all(dbc.records[i] == old for i, old in dbc.original_records.items() if i not in owned)
    assert bytes(dbc.strings).startswith(parse(name, raw).strings)
    return encode(name, dbc)


def client(profile):
    destination = NATIVE if profile == "native" else CLIENTS[profile]
    canonical = load(ROOT / "Reports/Registration_Rows_Entrances.json")
    report_path = REPORTS / (profile + ".json")
    report = load(report_path) if report_path.exists() else dict(profile=profile, archives=[])
    if report.get("complete"):
        assert all(digest(r["target"]) == r["after"] for r in report["archives"])
        print("Already verified:", profile, flush=True)
        return
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        for filename in ("Patch-I.mpq", "patch-X.MPQ"):
            if any(r["name"] == filename for r in report["archives"]):
                continue
            target = destination / "Data" / filename
            before = digest(target)
            stamp = (target.stat().st_size, target.stat().st_mtime_ns)
            backup = WORK / "Rollback" / profile / filename
            candidate = WORK / "Candidates" / profile / filename
            candidate.parent.mkdir(parents=True, exist_ok=True)
            backup.parent.mkdir(parents=True, exist_ok=True)
            assert not candidate.exists() and not backup.exists(), "Inspect an interrupted candidate before retrying"
            os.link(target, backup)
            print("Staging correction:", profile, filename, flush=True)
            shutil.copy2(target, candidate)
            entries = []
            if filename == "Patch-I.mpq":
                names = canonical if profile == "native" else ("AreaTrigger",)
                with Archive(target) as archive:
                    for name in names:
                        member = f"DBFilesClient\\{name}.dbc"
                        old = archive.read(member)
                        if profile == "native":
                            prior = parse(name, old)
                            assert not ({r["ID"] for r in canonical[name]} & prior.rows.keys()), name
                            if name == "AreaTable":
                                assert not any(r["AreaBit"] == 3999 for r in prior.rows.values())
                        payload = ROOT / "Payload/Correction/DBC" / profile / (name + ".dbc")
                        payload.parent.mkdir(parents=True, exist_ok=True)
                        payload.write_bytes(merged(name, old, canonical[name]))
                        entries.append((member, payload))
            else:
                assets = ROOT / "Payload/Assets"
                selected = sorted(p for p in assets.rglob("*") if p.is_file()) if profile == "native" else [
                    assets / WMO_MEMBER.replace(".wmo", "_000.wmo")]
                entries = [(p.relative_to(assets).as_posix().replace("/", "\\"), p) for p in selected]
            state = mpq_blocks.block_state(target)
            excluded = set()
            with Archive(target) as archive:
                for member in [m for m, _ in entries] + ["(listfile)", "(attributes)", "(signature)"]:
                    item = mpq_blocks.member_index(archive, member)
                    if item is not None:
                        excluded.add(item["index"])
            with Writer(candidate) as archive:
                LIB.SFileSetMaxFileCount.argtypes = [c.c_void_p, c.c_uint32]
                LIB.SFileSetMaxFileCount.restype = c.c_bool
                assert LIB.SFileSetMaxFileCount(archive.handle, max(state["hash_count"],
                    1 << (state["block_count"] + len(entries) + 16).bit_length()))
                for member, payload in entries:
                    archive.add(member, payload)
            after = mpq_blocks.block_state(candidate)
            indices = {r["index"] for r in state["blocks"] if r["flags"] & 0x80000000} - excluded
            old_map = {tuple(h[:4]): h[4] for h in state["hashes"] if h[4] in indices}
            new_map = {tuple(h[:4]): h[4] for h in after["hashes"] if h[4] < 0xFFFFFFFE}
            assert all(new_map.get(k) == v for k, v in old_map.items())
            assert all(after["blocks"][i] == state["blocks"][i] for i in indices)
            hashes = fingerprints(target, state, indices)
            assert fingerprints(candidate, after, indices) == hashes
            with Archive(candidate) as archive:
                for member, payload in entries:
                    assert archive.read(member) == payload.read_bytes()
            proof = REPORTS / (profile + "_" + filename + "_preserved.json.gz")
            proof.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(proof, "wt", encoding="utf-8") as stream:
                json.dump(hashes, stream)
            assert (target.stat().st_size, target.stat().st_mtime_ns) == stamp
            exclusive(target)
            expected = digest(candidate)
            os.replace(candidate, target)
            assert digest(target) == expected
            row = dict(name=filename, target=str(target), before=before, after=expected,
                       backup=str(backup), members=[m for m, _ in entries], preserved_blocks=len(indices))
            report["archives"].append(row)
            save(report_path, report)
            # Reclaim same-volume candidate space only after preserving and verifying the preimage on D:.
            archived = ROOT / "Rollback/Correction/Archives" / profile / filename
            archived.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup, archived)
            assert digest(archived) == before and backup.stat().st_nlink == 1
            row["backup"] = str(archived)
            save(report_path, report)
            assert (WORK / "Rollback").resolve() in backup.resolve().parents
            backup.unlink()
            print("Published and verified:", profile, filename, flush=True)
    report["complete"] = True
    save(report_path, report)


def servers():
    assert load(ROOT / "Reports/Entrance_SQL_Validation.json")["passed"]
    assert load(ROOT / "Reports/Native_Liquid_Fix/Native_Outputs.json")
    canonical = load(ROOT / "Reports/Registration_Rows_Entrances.json")
    plan = []
    for profile, server in SERVERS.items():
        dbc_target = server / "Data/dbc/AreaTrigger.dbc"
        dbc_payload = ROOT / "Payload/Correction/DBC/server" / profile / "AreaTrigger.dbc"
        dbc_payload.parent.mkdir(parents=True, exist_ok=True)
        dbc_payload.write_bytes(merged("AreaTrigger", dbc_target.read_bytes(), canonical["AreaTrigger"]))
        files = [(dbc_target, dbc_payload)]
        for native in load(ROOT / "Reports/Native_Liquid_Fix/Native_Outputs.json"):
            files.append((server / native["relative"], Path(native["path"])))
        sql = REPO / "data/sql/updates/pending_db_world" / FIX_MIGRATION
        files.append((server / "Data/data/sql/updates/db_world" / FIX_MIGRATION, sql))
        mirror = server / "Source/AzerothCore"
        files.append((mirror / sql.relative_to(REPO), sql))
        for source in (REPO / "apps/hall-of-thanes").rglob("*"):
            if source.is_file() and "__pycache__" not in source.parts:
                files.append((mirror / source.relative_to(REPO), source))
        for target, source in files:
            before = digest(target) if target.exists() else None
            after = digest(source)
            if before == after:
                continue
            backup = ROOT / "Rollback/Correction/Files" / before if before else None
            if backup and not backup.exists():
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup)
            plan.append(dict(target=str(target), source=str(source), before=before, after=after,
                             backup=str(backup) if backup else None))
    save(REPORTS / "Server_Plan.json", plan)
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(lease(name))
        assert not query("SELECT guid FROM acore_characters.characters WHERE online=1")
        tools = server_tools()
        processes = tools.processes()
        world = [p for p in processes if p["Name"] == "worldserver.exe"]
        assert len(world) == 1 and Path(world[0]["ExecutablePath"]) == SERVERS["dinklepack"] / "worldserver.exe"
        tools.stop(world[0]["ProcessId"], occupied=False)
        for row in plan:
            target = Path(row["target"])
            assert (digest(target) if target.exists() else None) == row["before"], target
            volume = target.drive
            staging = (Path(r"F:\Codex_Deployment_Staging\HallOfThanes_20261019") if volume.upper() == "F:"
                       else WORK / "Files") / row["after"]
            staging.parent.mkdir(parents=True, exist_ok=True)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(row["source"], staging)
            os.replace(staging, target)
            assert digest(target) == row["after"]
        pid = start_world()
        save(REPORTS / "Server_Installed.json", dict(pid=pid, files=plan, previous_processes=processes))
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", 8085), timeout=1):
                break
        except OSError:
            time.sleep(2)
    else:
        raise TimeoutError("Worldserver did not open port 8085")
    print("Server correction published; worldserver ready as", pid, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=(*CLIENTS, "native", "servers"))
    args = parser.parse_args()
    servers() if args.profile == "servers" else client(args.profile)
