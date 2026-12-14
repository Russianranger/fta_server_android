"""Publish the scoped Hall materials or local-light pass to the maintained installations."""
import argparse
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import shutil

from common import Archive, CLIENTS, ROOT, SERVERS, save
from finish_delivery import NATIVE
from publish import ARCHIVES, Writer, digest, exclusive, fingerprints, lease, load
import mpq_blocks

WORK = ARCHIVES / "Materials"
PROFILES = dict(CLIENTS, native=NATIVE)
PLAN = ROOT / "Reports/Materials_Plan.json"
RECEIPT = "Material_Assignment_Fix.json"
INSTALLED = "Materials_Installed.json"
LIGHTING = False


def stage():
    receipt = load(ROOT / "Reports" / RECEIPT)
    assert receipt["passed"]
    prior = {r["relative"]: r["sha256"] for r in load(ROOT / "Reports/Native_Liquid_Fix/Native_Outputs.json")}
    native_name = "Native_Lighting_Fix" if LIGHTING else "Native_Material_Fix"
    rebuilt = {r["relative"]: r["sha256"] for r in load(ROOT / "Reports" / native_name / "Native_Outputs.json")}
    changed = [key for key in rebuilt if prior.get(key) != rebuilt[key]]
    assert not changed or LIGHTING and changed == ["Data/vmaps/Hallofthanes.wmo.vmo"], changed
    plan = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        for profile, folder in PROFILES.items():
            target = folder / "Data/patch-X.MPQ"
            candidate, backup = WORK / "Candidates" / profile / target.name, WORK / "Rollback" / profile / target.name
            assert not candidate.exists() and not backup.exists()
            candidate.parent.mkdir(parents=True, exist_ok=True)
            backup.parent.mkdir(parents=True, exist_ok=True)
            stamp = (target.stat().st_size, target.stat().st_mtime_ns)
            before = digest(target)
            os.link(target, backup)
            shutil.copy2(target, candidate)
            state = mpq_blocks.block_state(target)
            excluded = set()
            with Archive(target) as archive:
                for row in receipt["files"]:
                    member = row["member"].replace("/", "\\")
                    assert hashlib.sha256(archive.read(member)).hexdigest() == row["before"]
                    excluded.add(mpq_blocks.member_index(archive, member)["index"])
                for member in ("(listfile)", "(attributes)", "(signature)"):
                    info = mpq_blocks.member_index(archive, member)
                    if info is not None:
                        excluded.add(info["index"])
            with Writer(candidate) as archive:
                for row in receipt["files"]:
                    source = ROOT / "Payload/Assets" / row["member"]
                    assert digest(source) == row["after"]
                    archive.add(row["member"].replace("/", "\\"), source)
            updated = mpq_blocks.block_state(candidate)
            indices = {r["index"] for r in state["blocks"] if r["flags"] & 0x80000000} - excluded
            old_map = {tuple(h[:4]): h[4] for h in state["hashes"] if h[4] in indices}
            new_map = {tuple(h[:4]): h[4] for h in updated["hashes"] if h[4] < 0xFFFFFFFE}
            assert all(new_map.get(k) == v for k, v in old_map.items())
            assert all(updated["blocks"][i] == state["blocks"][i] for i in indices)
            assert fingerprints(target, state, indices) == fingerprints(candidate, updated, indices)
            with Archive(candidate) as archive:
                for row in receipt["files"]:
                    raw = archive.read(row["member"].replace("/", "\\"))
                    assert hashlib.sha256(raw).hexdigest() == row["after"]
            assert (target.stat().st_size, target.stat().st_mtime_ns) == stamp
            plan.append(dict(profile=profile, target=str(target), candidate=str(candidate), backup=str(backup),
                             stamp=stamp, before=before, after=digest(candidate), preserved_blocks=len(indices)))
            print("Verified material candidate:", profile, flush=True)
    save(PLAN, plan)


def install():
    plan = load(PLAN)
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        for row in plan:
            target = Path(row["target"])
            assert [target.stat().st_size, target.stat().st_mtime_ns] == row["stamp"], target
            assert digest(row["candidate"]) == row["after"]
            exclusive(target)
        for row in plan:
            os.replace(row["candidate"], row["target"])
            assert digest(row["target"]) == row["after"]
            row["installed"] = True
            save(ROOT / "Reports" / INSTALLED, plan)
            source = Path(row["backup"])
            archived = ROOT / "Rollback" / WORK.name / "Archives" / row["profile"] / source.name
            archived.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, archived)
            assert digest(archived) == row["before"] and source.stat().st_nlink == 1
            row["backup"] = str(archived)
            save(ROOT / "Reports" / INSTALLED, plan)
            assert (WORK / "Rollback").resolve() in source.resolve().parents
            source.unlink()
            print("Published corrected materials:", row["profile"], flush=True)


def server_flags():
    assert LIGHTING, "Server flags belong to the local-light pass"
    relative = "Data/vmaps/Hallofthanes.wmo.vmo"
    outputs = load(ROOT / "Reports/Native_Lighting_Fix/Native_Outputs.json")
    expected = next(row for row in outputs if row["relative"] == relative)
    source = Path(expected["path"])
    raw = source.read_bytes()
    assert digest(source) == expected["sha256"]
    baseline = next(row for row in load(ROOT / "Reports/Native_Material_Fix/Native_Outputs.json")
                    if row["relative"] == relative)
    plan = []
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(lease(name))
        for profile, folder in SERVERS.items():
            target = folder / relative
            before = target.read_bytes()
            if before == raw:
                continue
            assert hashlib.sha256(before).hexdigest() == baseline["sha256"], target
            assert len(before) == len(raw)
            changes = [i for i, (a, b) in enumerate(zip(before, raw)) if a != b]
            assert len(changes) == 17 and all(before[i] ^ raw[i] == 2 for i in changes)
            backup = ROOT / "Rollback/Lighting/Server" / profile / target.name
            backup.parent.mkdir(parents=True, exist_ok=True)
            if not backup.exists():
                shutil.copy2(target, backup)
            assert digest(backup) == baseline["sha256"]
            plan.append(dict(profile=profile, target=str(target), backup=str(backup),
                             before=baseline["sha256"], after=expected["sha256"], changed_offsets=changes))
        save(ROOT / "Reports/Lighting_Server_Plan.json", plan)
        for row in plan:
            target = Path(row["target"])
            assert digest(target) == row["before"]
            staging = (Path(r"F:\Codex_Deployment_Staging\HallOfThanes_20261019")
                       if target.drive.upper() == "F:" else ARCHIVES)
            staging = staging / "Lighting_Server" / row["profile"] / target.name
            staging.parent.mkdir(parents=True, exist_ok=True)
            staging.write_bytes(raw)
            assert digest(staging) == row["after"]
            os.replace(staging, target)
            assert digest(target) == row["after"]
            row["installed"] = True
            save(ROOT / "Reports/Lighting_Server_Installed.json", plan)
            print("Published native light-presence flags:", row["profile"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("stage", "install", "server-flags"))
    parser.add_argument("--lighting", action="store_true", help="Publish the subsequent local-light/lantern pass")
    args = parser.parse_args()
    if args.lighting:
        WORK, PLAN = ARCHIVES / "Lighting", ROOT / "Reports/Lighting_Plan.json"
        RECEIPT, INSTALLED, LIGHTING = "Lighting_Fix.json", "Lighting_Installed.json", True
    {"stage": stage, "install": install, "server-flags": server_flags}[args.action]()
