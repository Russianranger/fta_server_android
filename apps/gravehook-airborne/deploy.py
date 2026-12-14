"""Publish only the reviewed caster gate and Earthquake attachment table."""
from datetime import datetime, timezone
from pathlib import Path
import json
import socket
import subprocess
import sys
import task


def protected(plan):
    for row in plan["protected"]:
        if "path" in row:
            actual = task.digest(row["path"])
        else:
            with task.Effective(task.CLIENTS[row["label"]]) as effective:
                actual = task.sha(effective.read(row["member"])[0])
        assert actual == row["sha256"], row
    assert task.database() == task.load(task.ROOT / "Database_Before.json")


def ready():
    plan = task.load(task.ROOT / "Plan.json")
    checks = task.load(task.ROOT / "Verification/Checks.json")
    assert all(r["passed"] for r in checks.values())
    assert checks["server"]["source_sha256"] == plan["source_sha256"] == task.digest(task.SOURCE)
    assert all(task.digest(r["path"]) == r["sha256"] for r in plan["tables"])
    build = task.load(task.DELIVERY / "Server/Delivery/Build/Receipt.json")
    assert build["passed"] and build["source_unchanged"]
    assert all(task.digest(r["path"]) == r["sha256"] for r in task.load(build["inputs"])["files"])
    assert all(task.digest(r["path"]) == r["sha256"] for r in build["products"].values())
    protected(plan)
    return plan, build


def source_plan(plan):
    # This file was identical across source mirrors before the narrowly scoped edit.
    original = subprocess.check_output(["git", "show", "4c80e3ca40:src/server/scripts/Custom/dk_control.cpp"],
                                       cwd=task.REPO)
    result = []
    for row in plan["source_mirrors"]:
        raw = Path(row["path"]).read_bytes()
        assert raw.replace(b"\r\n", b"\n") == original.replace(b"\r\n", b"\n"), row["path"]
        assert task.digest(row["path"]) == row["sha256"]
        result.append(dict(path=str(task.SOURCE), target=row["path"]))
    return result


def publish():
    plan, build = ready()
    with (task.lease("client-archive-write"), task.lease("server-dbc-write"),
          task.lease("server-publish")):
        task.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
        online = task.common.shared.shared.query(
            "SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
        assert online[0]["n"] == "0"
        mirrors = source_plan(plan)
        for row in plan["before_binaries"]:
            assert task.digest(row["path"]) == row["sha256"]
        for row in plan["tables"]:
            if row["kind"] == "client":
                with task.Effective(task.CLIENTS[row["label"]]) as effective:
                    raw, source = effective.read(row["member"])
                    assert Path(source).name.lower() == "patch-i.mpq"
                    actual = task.sha(raw)
            else:
                path = Path(row["target"])
                actual = task.digest(path) if path.exists() else None
            assert actual == row["before_sha256"], row["target"]
        task.publisher.ROOT = task.DELIVERY
        task.publisher.save = lambda name, value: task.save(task.DELIVERY / name, value)
        archives, files = [], []
        for label, root in task.CLIENTS.items():
            rows = [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
            archives.append(task.publisher.publish_archive(label, root / "Data/Patch-I.mpq", rows))
        for row in plan["tables"]:
            if row["kind"] == "server":
                files.append(task.copy(row["path"], row["target"]))
        for row in mirrors:
            files.append(task.copy(row["path"], row["target"]))
        for root in task.SERVERS.values():
            for path in sorted(Path(__file__).parent.iterdir()):
                if path.is_file():
                    files.append(task.copy(path, root / "Source/AzerothCore" / path.relative_to(task.REPO)))
            for suffix, product in build["products"].items():
                files.append(task.copy(product["path"], root / ("worldserver." + suffix)))
        protected(plan)
        task.save(task.DELIVERY / "Published.json", dict(passed=True, files=files, archives=archives,
            source_commit=build["source_head"], worldserver_sha256=build["products"]["exe"]["sha256"],
            database_unchanged=True, gameplay_verified=False))
    print("Published three clients and three server/data/source folders", flush=True)


def start():
    receipt = task.load(task.DELIVERY / "Published.json")
    with task.lease("server-publish"):
        task.publisher.closed(("worldserver",))
        assert task.digest(task.SERVERS["dinklepack"] / "worldserver.exe") == receipt["worldserver_sha256"]
        command = "$taskProcess=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' "
        command += "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' "
        command += "-WindowStyle Hidden -PassThru; $taskProcess.Id"
        result = subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                         stdin=subprocess.DEVNULL, text=True)
        task.save(task.DELIVERY / "Started.json",
                  dict(pid=int(result.strip()), utc=datetime.now(timezone.utc).isoformat()))
    print("Updated worldserver started", flush=True)


def validate():
    plan = task.load(task.ROOT / "Plan.json")
    receipt = task.load(task.DELIVERY / "Published.json")
    protected(plan)
    for row in receipt["files"]:
        assert task.digest(row["path"]) == row["sha256"], row["path"]
    for row in plan["tables"]:
        if row["kind"] == "client":
            with task.Effective(task.CLIENTS[row["label"]]) as effective:
                raw = effective.read(row["member"])[0]
        else:
            raw = Path(row["target"]).read_bytes()
        assert task.sha(raw) == row["sha256"]
        assert not task.REMOVED.intersection(task.DBC(task.TABLE, raw).rows)
    started = task.load(task.DELIVERY / "Started.json")
    command = ("Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
               "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress")
    process = json.loads(subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command],
                                                text=True, stdin=subprocess.DEVNULL))
    root = task.SERVERS["dinklepack"]
    assert process["ProcessId"] == started["pid"] and process["ExecutablePath"] == str(root / "worldserver.exe")
    log = root / "Logs/Server.log"
    assert log.stat().st_mtime >= datetime.fromisoformat(started["utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in log.read_text(errors="replace")
    assert not (root / "Logs/Errors.log").read_text(errors="replace").strip()
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = b""
        while len(header) < 4:
            part = stream.recv(4 - len(header))
            assert part
            header += part
        assert int.from_bytes(header[2:4], "little") == 0x01EC
    task.save(task.DELIVERY / "Final_Verification.json", dict(passed=True, utc=datetime.now(timezone.utc).isoformat(),
        process=process, source_commit=receipt["source_commit"], startup_ready=True, errors_empty=True,
        unchanged_mpq_blocks=sum(r["unrelated_blocks_exact"] for r in receipt["archives"]),
        client_roots=3, server_roots=3, database_unchanged=True, gameplay_verified=False))
    print("Installed files, all ranks, preserved database and native server startup verified", flush=True)


def finish():
    report = task.load(task.DELIVERY / "Final_Verification.json")
    assert report["passed"]
    notes = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    notes += f"\nDeployment verified: all three clients and three server/data/source folders. "
    notes += f"PID {report['process']['ProcessId']} ready; Errors.log empty; native auth challenge answered.\n"
    notes += f"Unrelated MPQ blocks preserved: {report['unchanged_mpq_blocks']:,}. Database unchanged.\n"
    notes += f"Source commit: `{report['source_commit']}`. In-game validation remains pending.\n"
    for root in (task.ROOT, task.DELIVERY):
        task.publisher.install_bytes(root / "Findings.md", notes.encode("utf-8"))
    heading = "## 2026-10-09 - Gravehook while airborne and Earthquake casting boulder removal"
    entry = f"\n\n{heading}\n\n"
    entry += "- Gravehook accepts jumping/falling at throw and impact; native range/LoS/path gates retained.\n"
    entry += "- Removed Earthquake precast model attachments 950000/950001; all five ranks and legacy variants.\n"
    entry += "- Smaller hand particles and all ground effects preserved; no database changes.\n"
    entry += f"- All F:/G: copies deployed; source {report['source_commit']}; startup verified.\n"
    entry += f"- Findings: {task.ROOT / 'Findings.md'}. Fresh-client gameplay validation remains pending.\n"
    with task.lease("running-changelog"):
        path = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")
        raw = path.read_bytes()
        if heading not in raw.decode("utf-8-sig"):
            task.publisher.install_bytes(path, raw + entry.encode("utf-8"))
    with task.lease("wxl-runtime-write"):
        path = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
        current = task.load(path)
        current["gravehook_airborne_earthquake_attachments"] = dict(report,
            receipt=str(task.DELIVERY / "Final_Verification.json"),
            receipt_sha256=task.digest(task.DELIVERY / "Final_Verification.json"),
            findings=str(task.ROOT / "Findings.md"), client_runtime_unchanged=True)
        task.save(path, current)
    print("Findings, running changelog and release metadata saved", flush=True)


if __name__ == "__main__":
    {"publish": publish, "start": start, "validate": validate, "finish": finish}[sys.argv[1]]()
