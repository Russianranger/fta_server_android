"""Repair native AreaTrigger map ordering without changing any trigger definition or other archive member."""
from contextlib import ExitStack
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil

from common import Archive, CLIENTS, ENTRANCES, EXIT, EXIT_TRIGGER, ROOT, SERVERS, save
from finish_delivery import NATIVE
from publish import ARCHIVES, Writer, digest, exclusive, fingerprints, lease
from registration import encode, parse
import mpq_blocks

MEMBER = "DBFilesClient\\AreaTrigger.dbc"
WORK = ARCHIVES / "TriggerOrder"
REPORTS = ROOT / "Reports/Trigger_Order"
CASES = [(entry, 0, point) for entry, point in ENTRANCES] + [(EXIT_TRIGGER, 903, EXIT)]


def native_hits(dbc, map_id, point):
    # AreaTriggersInitialize (0x006D2F70) selects a physical record interval.
    # AreaTriggerCheck (0x006DBE30) then uses AreaTriggerContains (0x006CE140).
    rows = list(dbc.rows.values())
    start, end = -1, len(rows)
    for index, row in enumerate(rows):
        if row["ContinentID"] == map_id and start == -1:
            start = index
        elif row["ContinentID"] > map_id:
            end = index
            break
    hits = []
    for row in rows[start:end] if start >= 0 else []:
        if row["ContinentID"] != map_id:
            continue
        dx, dy, dz = (point[i] - row[key] for i, key in enumerate(("X", "Y", "Z")))
        radius = row["Radius"]
        if radius:
            contains = dx * dx + dy * dy + dz * dz <= radius * radius
        else:
            sine, cosine = math.sin(row["Box_Yaw"]), math.cos(row["Box_Yaw"])
            contains = (abs(dx * cosine + dy * sine) < row["Box_Length"] / 2
                        and abs(dy * cosine - dx * sine) < row["Box_Width"] / 2
                        and abs(dz) < row["Box_Height"] / 2)
        if contains:
            hits.append(row["ID"])
    return hits


def corrected(raw):
    prior = parse("AreaTrigger", raw)
    rebuilt = encode("AreaTrigger", prior)
    after = parse("AreaTrigger", rebuilt)
    assert prior.records == after.records and prior.strings == after.strings
    assert len(raw) == len(rebuilt)
    maps = [row["ContinentID"] for row in after.rows.values()]
    assert maps == sorted(maps)
    scans = []
    for entry, map_id, point in CASES:
        before_hits, after_hits = native_hits(prior, map_id, point), native_hits(after, map_id, point)
        assert after_hits and after_hits[0] == entry, (map_id, point, after_hits)
        scans.append(dict(entry=entry, map=map_id, point=point, before=before_hits, after=after_hits))
    return rebuilt, scans


def clients():
    report = dict(complete=False, archives=[])
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        profiles = dict(CLIENTS, native=NATIVE)
        for folder in profiles.values():
            exclusive(folder / "Data/Patch-I.mpq")
        for profile, folder in profiles.items():
            target = folder / "Data/Patch-I.mpq"
            with Archive(target) as archive:
                raw = archive.read(MEMBER)
            rebuilt, scans = corrected(raw)
            payload = ROOT / "Payload/Trigger_Order/client" / profile / "AreaTrigger.dbc"
            payload.parent.mkdir(parents=True, exist_ok=True)
            payload.write_bytes(rebuilt)
            if rebuilt == raw:
                report["archives"].append(dict(profile=profile, target=str(target), already_correct=True, scans=scans))
                continue
            stamp = (target.stat().st_size, target.stat().st_mtime_ns)
            before = digest(target)
            candidate = WORK / "Candidates" / profile / target.name
            backup = WORK / "Rollback" / profile / target.name
            assert not candidate.exists() and not backup.exists(), "Inspect any interrupted publication before retrying"
            candidate.parent.mkdir(parents=True, exist_ok=True)
            backup.parent.mkdir(parents=True, exist_ok=True)
            os.link(target, backup)
            print("Staging native trigger ordering:", profile, flush=True)
            shutil.copy2(target, candidate)
            state = mpq_blocks.block_state(target)
            excluded = set()
            with Archive(target) as archive:
                for member in (MEMBER, "(listfile)", "(attributes)", "(signature)"):
                    row = mpq_blocks.member_index(archive, member)
                    if row is not None:
                        excluded.add(row["index"])
            with Writer(candidate) as archive:
                archive.add(MEMBER, payload)
            updated = mpq_blocks.block_state(candidate)
            indices = {row["index"] for row in state["blocks"] if row["flags"] & 0x80000000} - excluded
            old_map = {tuple(row[:4]): row[4] for row in state["hashes"] if row[4] in indices}
            new_map = {tuple(row[:4]): row[4] for row in updated["hashes"] if row[4] < 0xFFFFFFFE}
            assert all(new_map.get(key) == value for key, value in old_map.items())
            assert all(updated["blocks"][index] == state["blocks"][index] for index in indices)
            hashes = fingerprints(target, state, indices)
            assert fingerprints(candidate, updated, indices) == hashes
            proof = REPORTS / (profile + "_preserved.json.gz")
            proof.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(proof, "wt", encoding="utf-8") as output:
                json.dump(hashes, output)
            with Archive(candidate) as archive:
                assert archive.read(MEMBER) == rebuilt
            assert (target.stat().st_size, target.stat().st_mtime_ns) == stamp
            exclusive(target)
            after = digest(candidate)
            archived = ROOT / "Rollback/Trigger_Order/Archives" / profile / target.name
            assert not archived.exists()
            archived.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backup, archived)
            assert digest(archived) == before
            row = dict(profile=profile, target=str(target), before=before, after=after, backup=str(archived),
                       dbc_before=hashlib.sha256(raw).hexdigest(), dbc_after=digest(payload),
                       preserved_blocks=len(indices), record_bytes_preserved=True, scans=scans, installed=False)
            report["archives"].append(row)
            save(REPORTS / "Installed.json", report)
            assert (target.stat().st_size, target.stat().st_mtime_ns) == stamp
            exclusive(target)
            os.replace(candidate, target)
            assert digest(target) == after
            row["installed"] = True
            save(REPORTS / "Installed.json", report)
            assert (WORK / "Rollback").resolve() in backup.resolve().parents
            backup.unlink()
            print("Published and verified native trigger ordering:", profile, flush=True)
    report["complete"] = True
    save(REPORTS / "Installed.json", report)


def servers():
    rows = []
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(lease(name))
        for profile, folder in SERVERS.items():
            target = folder / "Data/dbc/AreaTrigger.dbc"
            raw = target.read_bytes()
            rebuilt, scans = corrected(raw)
            if raw == rebuilt:
                continue
            before = digest(target)
            backup = ROOT / "Rollback/Trigger_Order/Server" / profile / target.name
            backup.parent.mkdir(parents=True, exist_ok=True)
            assert not backup.exists()
            shutil.copy2(target, backup)
            assert digest(backup) == before
            staged = (Path(r"F:\Codex_Deployment_Staging\HallOfThanes_20261019")
                      if target.drive.upper() == "F:" else WORK)
            staged = staged / "Trigger_Order_Server" / profile / target.name
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(rebuilt)
            assert digest(target) == before
            os.replace(staged, target)
            assert target.read_bytes() == rebuilt
            rows.append(dict(profile=profile, target=str(target), backup=str(backup), before=before,
                             after=digest(target), scans=scans, record_bytes_preserved=True))
    save(REPORTS / "Server_Installed.json", rows)


if __name__ == "__main__":
    clients()
    servers()
