"""Deploy the verified size editor, exact owned source/addons and audit migration to maintained roots."""
import argparse
from contextlib import ExitStack
import difflib
import importlib.util
import os
from pathlib import Path
import shutil
import socket
import subprocess
import time

from scale_common import (CLIENTS, CORE, MIGRATION, MODULE, REPO, ROOT, SERVERS, WXL, digest, lease, load,
                          query, save, server_tools)
import fixtures


def validate_build():
    build = load("Build.json")
    assert build["passed"] and build["inputs_unchanged"]
    spec = importlib.util.spec_from_file_location("scale_build_inputs", ROOT / "build_release.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    assert helper.inputs() == load("Build_Inputs.json"), "Compiled sources changed after the build"
    for product in build["products"].values():
        assert digest(product["path"]) == product["sha256"]
    return build


def sources():
    result = [REPO / path for path in CORE]
    tracked = subprocess.check_output(["git", "-C", str(REPO / MODULE), "ls-files"], text=True).splitlines()
    result += [REPO / MODULE / path for path in tracked if (REPO / MODULE / path).is_file()]
    result += [REPO / "data/sql/updates/pending_db_world" / MIGRATION]
    result += sorted(path for path in Path(__file__).parent.glob("*") if path.is_file())
    return result


def core_payload(target, source):
    """Apply only this core patch when an existing source overlay retains a different custom layer."""
    relative = source.relative_to(REPO)
    if relative not in CORE or not target.exists() or digest(target) == digest(source):
        return source.read_bytes()
    raw = target.read_bytes()
    assert raw.count(b"\r\n") in (0, raw.count(b"\n")), (target, "Mixed line endings")
    newline = "\r\n" if b"\r\n" in raw else "\n"
    recipient = raw.decode("utf-8").replace("\r\n", "\n")
    before = subprocess.check_output(["git", "show", "eaf70c18e4^:" + relative.as_posix()], cwd=REPO)
    old, new = before.decode().splitlines(True), source.read_text(encoding="utf-8").splitlines(True)
    for tag, i, j, a, b in reversed(difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()):
        if tag == "equal":
            continue
        start, end = max(0, i - 3), min(len(old), j + 3)
        context = "".join(old[start:end])
        replacement = "".join(old[start:i] + new[a:b] + old[j:end])
        assert recipient.count(context) == 1, (target, "Owned patch context drifted")
        recipient = recipient.replace(context, replacement, 1)
    return recipient.replace("\n", newline).encode("utf-8")


def prepare():
    with ExitStack() as stack:
        for name in ("Burning_Legacy_Bins-build", "Burning_Legacy_Bins-build.lock", "server-publish",
                     "server-publish.lock"):
            stack.enter_context(lease(name))
        build = validate_build()
        assert not (ROOT / "Plan.json").exists(), "Review the existing plan before restaging"
        candidates = []
        for label, root in SERVERS.items():
            candidates += [(root / ("worldserver." + suffix), Path(product["path"]))
                           for suffix, product in build["products"].items()]
            candidates += [(root / "Source/AzerothCore" / source.relative_to(REPO), source) for source in sources()]
            candidates.append((root / "Data/data/sql/updates/db_world" / MIGRATION,
                               REPO / "data/sql/updates/pending_db_world" / MIGRATION))
        addon = Path("scripts/wxl-control-panel/addon/WarcraftXLControl/ObjectEditor.lua")
        for root in CLIENTS.values():
            target = root / "Interface/AddOns/WarcraftXLControl/ObjectEditor.lua"
            assert target.exists(), target
            candidates.append((target, WXL / addon))
        for root in (SERVERS["repack"], SERVERS["repack_updates"]):
            for relative in (addon, Path("tests/gameobject_editor/test_previews.py")):
                candidates.append((root / "Source/WarcraftXL" / relative, WXL / relative))
        files = []
        for target, source in candidates:
            if source.is_relative_to(REPO) and source.relative_to(REPO) in CORE:
                payload = core_payload(target, source)
                merged = ROOT / "Payload/Source" / source.relative_to(REPO)
                # Recipient overlays can differ; key merged payloads by target as well as source.
                merged = merged.parent / (digest(target) + "_" + merged.name) if target.exists() else merged
                merged.parent.mkdir(parents=True, exist_ok=True)
                merged.write_bytes(payload)
                source = merged
            before, after = digest(target) if target.exists() else None, digest(source)
            backup = ROOT / "Rollback/Files" / before if before else None
            if backup and not backup.exists():
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup)
            assert not backup or digest(backup) == before
            staged = ROOT / "Staged" / after
            if not staged.exists():
                staged.parent.mkdir(exist_ok=True)
                shutil.copy2(source, staged)
            assert digest(staged) == after
            files.append(dict(target=str(target), candidate=str(staged), before=before, after=after,
                              backup=str(backup) if backup else None))
        protected = []
        for root in SERVERS.values():
            for path in (root / "authserver.exe", *sorted((root / "configs").rglob("*.conf")),
                         *sorted((root / "Data/dbc").glob("*.dbc"))):
                if path.is_file():
                    protected.append(dict(path=str(path), sha256=digest(path)))
        save("Plan.json", dict(files=files, protected=protected, build=build))
        print("Prepared", len(files), "owned replacements with external backups", flush=True)


def atomic_copy(source, target):
    source, target = Path(source), Path(target)
    staging = Path(target.drive + "/Codex_Deployment_Staging/WXL_GameObject_Template_Scale_20261019")
    staging.mkdir(parents=True, exist_ok=True)
    candidate = staging / digest(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    assert target.parent.stat().st_dev == staging.stat().st_dev
    shutil.copy2(source, candidate)
    assert digest(candidate) == digest(source)
    os.replace(candidate, target)


def start_world(tools):
    command = ("$scaleServer = Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' "
               "-WorkingDirectory 'F:\\Desktop\\Dinklepack' -ArgumentList @('-c','configs/worldserver.conf') "
               "-WindowStyle Hidden -PassThru; $scaleServer.Id")
    pid = int(tools.powershell(command))
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        processes = [row for row in tools.processes() if row["Name"] == "worldserver.exe"]
        assert len(processes) == 1 and processes[0]["ProcessId"] == pid, "Worldserver exited at startup"
        try:
            with socket.create_connection(("127.0.0.1", 8085), timeout=1):
                log = (SERVERS["dinklepack"] / "Logs/Server.log").read_text(encoding="utf-8", errors="replace")
                markers = ("(worldserver-daemon) ready...", "WarcraftXL GameObject Editor: enabled=true",
                           "MapCreatureRates: loaded 58 creature override rows.", "Questie bridge ready:")
                if not all(marker in log for marker in markers):
                    # Questie's asynchronous data build completes after the network listener opens.
                    time.sleep(1)
                    continue
                save("Startup.json", dict(pid=pid, ready=True, editor_enabled=True, mcr_and_questie=True))
                (ROOT / "Startup.log").write_text(log[-80000:], encoding="utf-8")
                return pid
        except OSError:
            time.sleep(2)
    raise TimeoutError("Worldserver did not become ready")


def install():
    with ExitStack() as stack:
        for name in ("Burning_Legacy_Bins-build", "Burning_Legacy_Bins-build.lock", "server-publish",
                     "server-publish.lock", "client-archive-write", "client-archive-write.lock"):
            stack.enter_context(lease(name))
        validate_build()
        plan = load("Plan.json")
        for row in plan["files"]:
            assert (digest(row["target"]) if Path(row["target"]).exists() else None) == row["before"]
            assert digest(row["candidate"]) == row["after"]
        for row in plan["protected"]:
            assert digest(row["path"]) == row["sha256"], row["path"]
        online = query("SELECT name FROM acore_characters.characters WHERE online=1;")
        assert not any(row["name"].lower().startswith(("scalefirst", "scalesecond", "scalelater"))
                       for row in online), "A validation fixture is still online"
        tools = server_tools()
        before_processes = tools.processes()
        world = [row for row in before_processes if row["Name"] == "worldserver.exe"]
        assert len(world) <= 1
        if world:
            assert Path(world[0]["ExecutablePath"]) == SERVERS["dinklepack"] / "worldserver.exe"
        applied, stopped, seeded = [], False, False
        try:
            if world:
                tools.stop(world[0]["ProcessId"], occupied=bool(online))
            stopped = True
            seeded = True
            fixtures.prepare()
            for row in plan["files"]:
                if row["before"] != row["after"]:
                    applied.append(row)
                    save("Install_Progress.json", applied)
                    atomic_copy(row["candidate"], row["target"])
                assert digest(row["target"]) == row["after"]
            pid = start_world(tools)
            for row in plan["protected"]:
                assert digest(row["path"]) == row["sha256"], row["path"]
            assert [row for row in tools.processes() if row["Name"] == "authserver.exe"] == [
                row for row in before_processes if row["Name"] == "authserver.exe"]
            applied_sql = query("SELECT name,hash,state FROM updates WHERE name='" + MIGRATION + "';")
            assert len(applied_sql) == 1
            import hashlib
            assert applied_sql[0]["hash"].lower() == hashlib.sha1(
                (REPO / "data/sql/updates/pending_db_world" / MIGRATION).read_bytes()).hexdigest()
            save("Installed.json", dict(installed=True, runtime_ready=True, pid=pid, files=plan["files"],
                 protected=plan["protected"], build=plan["build"], applied_migration=applied_sql[0],
                 authserver_unchanged=True))
            print("Installed all server, client-addon and source copies; worldserver ready:", pid, flush=True)
        except Exception as error:
            if stopped:
                for row in tools.processes():
                    if row["Name"] == "worldserver.exe":
                        assert Path(row["ExecutablePath"]) == SERVERS["dinklepack"] / "worldserver.exe"
                        tools.stop(row["ProcessId"], occupied=False)
                if seeded:
                    fixtures.cleanup_database()
                for row in reversed(applied):
                    if row["backup"]:
                        atomic_copy(row["backup"], row["target"])
                    else:
                        Path(row["target"]).unlink(missing_ok=True)
                rollback_pid = start_world(tools)
                save("Failed_Installation.json", dict(error=str(error), rolled_back=True, pid=rollback_pid))
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "install"))
    args = parser.parse_args()
    {"prepare": prepare, "install": install}[args.action]()
