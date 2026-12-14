"""Stage guarded archive merges and publish the dungeon to the maintained installations."""
import argparse
from contextlib import ExitStack, contextmanager
import ctypes as c
import gzip
import hashlib
import importlib.util
import json
import msvcrt
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from common import (Archive, CLIENTS, FIX_MIGRATION, LIB, MIGRATION, PORTAL_MIGRATION, REPO, ROOT, SERVERS, query, save)
import mpq_blocks

# Keep archive candidates and hard-linked preimages on the clients' own volume.
# Nothing is staged inside a deployed client or repack.
ARCHIVES = Path(r"G:\Codex_AtomicDeployment\HallOfThanes_20261019")


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@contextmanager
def lease(name):
    path = Path(r"G:\Codex_AtomicDeployment") / name
    path.parent.mkdir(exist_ok=True)
    with path.open("a+b") as stream:
        if path.stat().st_size == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


class Writer(Archive):
    def __init__(self, path):
        path = Path(path)
        assert ARCHIVES.resolve() in path.resolve().parents and path.stat().st_nlink == 1
        self.handle = c.c_void_p()
        if not LIB.SFileOpenArchive(str(path), 0, 0, c.byref(self.handle)):
            raise OSError(c.get_last_error(), str(path))


def fingerprints(path, state, indices):
    result = {}
    with Path(path).open("rb", buffering=16 * 1024 * 1024) as stream:
        for row in sorted((r for r in state["blocks"] if r["index"] in indices), key=lambda r: r["offset"]):
            stream.seek(row["offset"])
            remaining, value = row["compressed"], hashlib.sha256()
            while remaining:
                block = stream.read(min(remaining, 16 * 1024 * 1024))
                assert block, path
                value.update(block)
                remaining -= len(block)
            result[row["index"]] = value.hexdigest()
    return result


def stage_archives(profiles=None, report_prefix="Archive", dbc_plan=None):
    progress = ROOT / "Reports" / (report_prefix + "_Stage_Progress.json")
    plan = load(progress) if progress.exists() else []
    dbcs = dbc_plan or load(ROOT / "Reports/DBC_Plan.json")
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        for profile, client in (profiles or CLIENTS).items():
            for filename in ("Patch-I.mpq", "patch-X.MPQ"):
                target = client / "Data" / filename
                before_stamp = [target.stat().st_size, target.stat().st_mtime_ns]
                completed = next((r for r in plan if r["target"] == str(target)), None)
                if completed:
                    assert completed["stamp"] == before_stamp
                    assert digest(completed["candidate"]) == completed["candidate_sha256"]
                    continue
                baseline = ARCHIVES / "Rollback" / profile / filename
                candidate = ARCHIVES / "Candidates" / profile / filename
                baseline.parent.mkdir(parents=True, exist_ok=True)
                candidate.parent.mkdir(parents=True, exist_ok=True)
                assert target.stat().st_dev == baseline.parent.stat().st_dev
                if baseline.exists():
                    assert os.path.samefile(target, baseline), ("Rollback preimage drift", baseline)
                else:
                    os.link(target, baseline)
                if candidate.exists():
                    failed = ARCHIVES / "Failed_Candidates" / profile / filename
                    assert not failed.exists()
                    failed.parent.mkdir(parents=True, exist_ok=True)
                    os.rename(candidate, failed)
                print("Copying archive candidate:", profile, filename, flush=True)
                shutil.copy2(target, candidate)
                assert [target.stat().st_size, target.stat().st_mtime_ns] == before_stamp
                if filename.lower() == "patch-i.mpq":
                    entries = [dict(member=f"DBFilesClient\\{r['table']}.dbc", path=r["path"],
                                    before=r["before"], after=r["after"])
                               for r in dbcs if r["kind"] == "client" and r["profile"] == profile]
                else:
                    base = ROOT / "Payload/Assets"
                    entries = [dict(member=p.relative_to(base).as_posix().replace("/", "\\"), path=str(p),
                                    before=None, after=digest(p)) for p in sorted(base.rglob("*")) if p.is_file()]
                state = mpq_blocks.block_state(baseline)
                excluded = set()
                with Archive(baseline) as archive:
                    for row in entries:
                        actual = hashlib.sha256(archive.read(row["member"])).hexdigest() \
                            if archive.has(row["member"]) else None
                        assert actual == row["before"], (target, row["member"], "Registration drift")
                    for member in [r["member"] for r in entries] + ["(listfile)", "(attributes)", "(signature)"]:
                        record = mpq_blocks.member_index(archive, member)
                        if record is not None:
                            excluded.add(record["index"])
                with Writer(candidate) as archive:
                    # The earlier geometry patch has a 32-slot hash table. Grow the candidate
                    # before adding the new dungeon; this never touches the live archive.
                    LIB.SFileSetMaxFileCount.argtypes = [c.c_void_p, c.c_uint32]
                    LIB.SFileSetMaxFileCount.restype = c.c_bool
                    assert LIB.SFileSetMaxFileCount(archive.handle, max(state["hash_count"],
                        1 << (state["block_count"] + len(entries) + 16).bit_length())), c.get_last_error()
                    for row in entries:
                        assert digest(row["path"]) == row["after"]
                        archive.add(row["member"], Path(row["path"]))
                after = mpq_blocks.block_state(candidate)
                indices = {r["index"] for r in state["blocks"] if r["flags"] & 0x80000000} - excluded
                old_map = {tuple(h[:4]): h[4] for h in state["hashes"] if h[4] < 0xFFFFFFFE and h[4] in indices}
                new_map = {tuple(h[:4]): h[4] for h in after["hashes"] if h[4] < 0xFFFFFFFE}
                assert all(new_map.get(k) == v for k, v in old_map.items())
                assert all(after["blocks"][i] == state["blocks"][i] for i in indices)
                old_hashes = fingerprints(baseline, state, indices)
                assert old_hashes == fingerprints(candidate, after, indices)
                with Archive(candidate) as archive:
                    for row in entries:
                        assert hashlib.sha256(archive.read(row["member"])).hexdigest() == row["after"]
                evidence = ROOT / "Reports" / (profile + "_" + filename + "_preservation.json.gz")
                with gzip.open(evidence, "wt", encoding="utf-8") as stream:
                    json.dump(dict(preserved_blocks=len(indices), hashes=old_hashes), stream)
                row = dict(profile=profile, target=str(target), backup=str(baseline), candidate=str(candidate),
                    stamp=before_stamp, candidate_sha256=digest(candidate), entries=entries,
                    preserved_blocks=len(indices), evidence=str(evidence))
                plan.append(row)
                save(progress, plan)
                print("Verified archive candidate:", profile, filename, len(indices), "unrelated blocks", flush=True)
    save(ROOT / "Reports" / (report_prefix + "_Plan.json"), plan)


def file_plan():
    files = []
    for row in load(ROOT / "Reports/DBC_Plan.json"):
        if row["kind"] == "server":
            files.append((SERVERS[row["profile"]] / f"Data/dbc/{row['table']}.dbc", Path(row["path"])))
    cpp = REPO / "src/server/scripts/Custom/HallOfThanes/instance_hall_of_thanes.cpp"
    migrations = [REPO / "data/sql/updates/pending_db_world" / name
                  for name in (MIGRATION, FIX_MIGRATION, PORTAL_MIGRATION)]
    app = REPO / "apps/hall-of-thanes"
    current_loader = REPO / "src/server/scripts/Custom/custom_script_loader.cpp"
    for profile, server in SERVERS.items():
        for source in (ROOT / "Payload/Server").rglob("*"):
            if source.is_file():
                files.append((server / source.relative_to(ROOT / "Payload/Server"), source))
        for migration in migrations:
            files.append((server / "Data/data/sql/updates/db_world" / migration.name, migration))
        mirror = server / "Source/AzerothCore"
        for source in [cpp, *migrations, *[p for p in app.rglob("*") if p.is_file() and "__pycache__" not in p.parts]]:
            files.append((mirror / source.relative_to(REPO), source))
        fragment = (app / "config/mod_easy_respawn.conf.fragment").read_text(encoding="utf-8")
        for filename in ("mod_easy_respawn.conf", "mod_easy_respawn.conf.dist"):
            target = server / "configs/modules" / filename
            if not target.exists():
                continue
            raw = target.read_text(encoding="utf-8-sig")
            assert not re.search(r"(?m)^\s*EasyRespawn\.OverrideRespawnLocation\.903\s*=", raw), target
            staged_config = ROOT / "Payload/Configs" / profile / filename
            staged_config.parent.mkdir(parents=True, exist_ok=True)
            staged_config.write_text(raw.rstrip() + "\n\n" + fragment, encoding="utf-8", newline="\n")
            files.append((target, staged_config))
        target = mirror / current_loader.relative_to(REPO)
        raw = target.read_text(encoding="utf-8-sig")
        assert "AddSC_instance_hall_of_thanes" not in raw
        declaration = "void AddSC_instance_hall_of_thanes();\n"
        call = "    AddSC_instance_hall_of_thanes();\n"
        assert raw.count("void AddCustomScripts()") == 1
        raw = raw.replace("void AddCustomScripts()", declaration + "\nvoid AddCustomScripts()", 1)
        last = raw.rfind("}")
        raw = raw[:last] + call + raw[last:]
        staged = ROOT / "Payload/SourceLoaders" / profile / current_loader.name
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_text(raw, encoding="utf-8", newline="\n")
        files.append((target, staged))
        receipt = load(ROOT / "Build/Receipt.json")
        assert receipt["passed"]
        for suffix, product in receipt["products"].items():
            source = Path(product["path"])
            assert digest(source) == product["sha256"]
            files.append((server / ("worldserver." + suffix), source))
    plan = []
    for target, source in files:
        prior = digest(target) if target.exists() else None
        if target.exists() and "/Data/" in target.as_posix() \
            and target.suffix in (".map", ".vmo", ".vmtree", ".vmtile", ".mmap", ".mmtile"):
            assert prior == digest(source), ("Existing custom-map file differs", target)
        backup = ROOT / "Rollback/Files" / prior if prior else None
        if backup and not backup.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
        plan.append(dict(target=str(target), source=str(source), before=prior, after=digest(source),
                         backup=str(backup) if backup else None))
    assert len({r["target"].lower() for r in plan}) == len(plan)
    save(ROOT / "Reports/File_Plan.json", plan)
    print("Prepared", len(plan), "server/source file replacements with external preimages", flush=True)


def exclusive(path):
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [c.c_wchar_p, c.c_uint32, c.c_uint32, c.c_void_p,
                                  c.c_uint32, c.c_uint32, c.c_void_p]
    kernel.CreateFileW.restype = c.c_void_p
    kernel.CloseHandle.argtypes = [c.c_void_p]
    handle = kernel.CreateFileW(str(path), 0xC0010000, 0, None, 3, 0x80, None)
    if handle == c.c_void_p(-1).value:
        raise OSError(c.get_last_error(), "Close WoW before publication: " + str(path))
    kernel.CloseHandle(handle)


def server_tools():
    path = REPO / "apps/glyph-death-strike/deploy_server.py"
    spec = importlib.util.spec_from_file_location("hall_server_delivery", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = ROOT
    return module


def start_world():
    # The graceful console shutdown detaches this process's standard handles.
    # Give the child explicit handles so restart also works in that same process.
    code = (r"$hallProcess = Start-Process -FilePath 'F:\Desktop\Dinklepack\worldserver.exe' "
            r"-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\Desktop\Dinklepack' "
            "-WindowStyle Hidden -PassThru; $hallProcess.Id")
    return int(subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", code],
        text=True, stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT).strip())


def install():
    assert load(ROOT / "Reports/Validation.json")["passed"]
    archives, files = load(ROOT / "Reports/Archive_Plan.json"), load(ROOT / "Reports/File_Plan.json")
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock", "client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        for row in archives:
            target = Path(row["target"])
            assert [target.stat().st_size, target.stat().st_mtime_ns] == row["stamp"], ("Archive drift", target)
            assert digest(row["candidate"]) == row["candidate_sha256"]
            exclusive(target)
        for row in files:
            target = Path(row["target"])
            assert (digest(target) if target.exists() else None) == row["before"], ("File drift", target)
            assert digest(row["source"]) == row["after"]
        assert not query("SELECT guid FROM acore_characters.characters WHERE online=1;")
        tools = server_tools()
        assert tools.powershell("@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count") == "0"
        processes = tools.processes()
        world = [p for p in processes if p["Name"] == "worldserver.exe"]
        assert len(world) <= 1
        if world:
            assert Path(world[0]["ExecutablePath"]) == SERVERS["dinklepack"] / "worldserver.exe"
        save(ROOT / "Reports/Shutdown_Context.json", processes)
        if world:
            print("Gracefully stopping the idle worldserver", flush=True)
            tools.stop(world[0]["ProcessId"], occupied=False)
        else:
            print("Worldserver is already stopped; publishing the prepared update", flush=True)
        for row in archives:
            os.replace(row["candidate"], row["target"])
            assert digest(row["target"]) == row["candidate_sha256"]
        for row in files:
            target = Path(row["target"])
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = ARCHIVES / "File_Candidates" / row["after"]
            temporary.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(row["source"], temporary)
            target_device = (target if target.exists() else target.parent).stat().st_dev
            if target_device == temporary.stat().st_dev:
                os.replace(temporary, target)
            else:
                # Servers on F: have an external staging directory on that same volume.
                local = Path(r"F:\Codex_Deployment_Staging\HallOfThanes_20261019") / row["after"]
                local.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(temporary, local)
                os.replace(local, target)
            assert digest(target) == row["after"]
        pid = start_world()
        save(ROOT / "Reports/Installed.json", dict(installed=True, pid=pid, archives=archives, files=files,
             previous_processes=processes, runtime_verified=False))
        print("Published all three client and server profiles; worldserver starting as", pid, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("archives", "files", "install"))
    args = parser.parse_args()
    {"archives": stage_archives, "files": file_plan, "install": install}[args.action]()
