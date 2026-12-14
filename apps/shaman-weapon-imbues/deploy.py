"""Publish reviewed native imbue data; no SQL migration or runtime replacement."""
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
            assert task.digest(row["path"]) == row["sha256"], row["path"]
    for label, root in task.CLIENTS.items():
        with task.Effective(root) as effective:
            for row in plan["protected"]:
                if row.get("label") == label:
                    assert task.sha(effective.read(row["member"])[0]) == row["sha256"], row["member"]
    assert task.database() == task.load(task.ROOT / "Database_Before.json")


def ready():
    plan = task.load(task.ROOT / "Plan.json")
    checks = task.load(task.ROOT / "Verification/Checks.json")
    assert all(row["passed"] for row in checks.values())
    for path, expected in checks["weapon_checks"]["source_hashes"].items():
        assert task.digest(path) == expected
    assert all(task.digest(row["path"]) == row["sha256"] for row in plan["tables"])
    protected(plan)
    return plan


def package():
    plan = ready()
    files = []
    for label, folder in (("chromiecraft", "Client - import into Patch-I.mpq/DBFilesClient"),
                          ("dinklepack", "Server/Data/dbc")):
        row = next(row for row in plan["tables"] if row["label"] == label)
        files.append(task.copy(row["path"], task.SHARE / folder / "Spell.dbc"))
    assert files[0]["sha256"] == files[1]["sha256"], "Active client/server spell tables differ"
    text = """SHAMAN WEAPON IMBUES - EVERY MELEE WEAPON TYPE

Loose update for the current customized From the Ashes client/server baseline.
Includes all Flametongue, Frostbrand and Earthliving ranks, plus Rockbiter's active
enchant helpers. The earlier Windfury fix is retained. Damage, healing, proc chances,
durations and weapon proficiencies are unchanged. Ranged inventory is excluded.

CLIENT
1. Close WoW and WarcraftXLHost.
2. Open Data/Patch-I.mpq in your MPQ editor.
3. Import Client - import into Patch-I.mpq/DBFilesClient/Spell.dbc into the archive
   at the exact path DBFilesClient\\Spell.dbc.
4. Save/close the archive, then restart WoW.

SERVER (administrators only)
1. Stop worldserver after players have logged out.
2. Copy Server/Data/dbc/Spell.dbc into the server's Data/dbc folder.
3. Restart worldserver. No SQL import, executable replacement or build is needed.

These are complete customized Spell.dbc tables. Use them with this release, not as
a wholesale replacement for an unrelated server's spell table. The authoring script
in the source repository applies only the 66 owned fields to each maintained table.

TEST
Check both enchanted hands on swords, axes/maces and expanded melee weapon types.
Confirm Flametongue/Frostbrand damage and Earthliving healing, plus low-level
Rockbiter application. NPCBots retain their existing enchant selection and proc code.
Automated data/weapon checks passed; in-game combat confirmation remains pending.

No SQL overrides, credentials, full MPQs or backups are included.
"""
    task.publisher.install_bytes(task.SHARE / "INSTALL.txt", text.encode("utf-8"))
    lines = [row["sha256"] + "  " + Path(row["path"]).relative_to(task.SHARE).as_posix() for row in files]
    task.publisher.install_bytes(task.SHARE / "SHA256SUMS.txt", ("\n".join(lines) + "\n").encode("utf-8"))
    task.save(task.DELIVERY / "Share.json", dict(passed=True, folder=str(task.SHARE), files=files,
        sql_included=False, full_mpqs_included=False))
    print("Verified loose client/server package: " + str(task.SHARE), flush=True)


def publish():
    plan = ready()
    with task.lease("client-archive-write"), task.lease("server-dbc-write"), task.lease("server-publish"):
        task.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
        with task.common.connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0, "Wait for players to log out"
        for row in plan["tables"]:
            if row["kind"] == "client":
                with task.Effective(task.CLIENTS[row["label"]]) as effective:
                    raw, source = effective.read(row["member"])
                    assert Path(source).name.lower() == "patch-i.mpq"
                    actual = task.sha(raw)
            else:
                actual = task.digest(row["target"])
            assert actual in (row["before_sha256"], row["sha256"]), row["target"]
        task.publisher.ROOT = task.DELIVERY
        task.publisher.save = lambda name, value: task.save(task.DELIVERY / name, value)
        archives, files = [], []
        for label, root in task.CLIENTS.items():
            rows = [row for row in plan["tables"] if row["kind"] == "client" and row["label"] == label]
            archives.append(task.publisher.publish_archive(label, root / "Data/Patch-I.mpq", rows))
        for row in plan["tables"]:
            if row["kind"] == "server":
                files.append(task.copy(row["path"], row["target"]))
        for root in task.SERVERS.values():
            for path in sorted(Path(__file__).parent.iterdir()):
                if path.is_file():
                    files.append(task.copy(path, root / "Source/AzerothCore" / path.relative_to(task.REPO)))
        protected(plan)
        task.save(task.DELIVERY / "Published.json", dict(passed=True, files=files, archives=archives,
            source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=task.REPO).strip(),
            database_unchanged=True, runtime_binaries_unchanged=True, gameplay_verified=False))
    print("Published three clients and three server/data/source folders; database unchanged", flush=True)


def start():
    task.load(task.DELIVERY / "Published.json")
    protected(task.load(task.ROOT / "Plan.json"))
    with task.lease("server-publish"):
        task.publisher.closed(("worldserver",))
        command = "$imbueProcess=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' "
        command += "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' "
        command += "-WindowStyle Hidden -PassThru; $imbueProcess.Id"
        result = subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                         stdin=subprocess.DEVNULL, text=True)
        task.save(task.DELIVERY / "Started.json",
                  dict(pid=int(result.strip()), utc=datetime.now(timezone.utc).isoformat()))
    print("Started existing worldserver with updated native spell data", flush=True)


def validate():
    plan = task.load(task.ROOT / "Plan.json")
    receipt = task.load(task.DELIVERY / "Published.json")
    protected(plan)
    files = receipt["files"] + task.load(task.DELIVERY / "Share.json")["files"]
    assert all(task.digest(row["path"]) == row["sha256"] for row in files)
    for row in plan["tables"]:
        if row["kind"] == "client":
            with task.Effective(task.CLIENTS[row["label"]]) as effective:
                actual = task.sha(effective.read(row["member"])[0])
        else:
            actual = task.digest(row["target"])
        assert actual == row["sha256"], row["label"]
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
        unchanged_mpq_blocks=sum(row["unrelated_blocks_exact"] for row in receipt["archives"]),
        client_roots=3, server_roots=3, database_unchanged=True, runtime_binaries_unchanged=True,
        share_folder=str(task.SHARE), gameplay_verified=False))
    print("Client/server copies, unchanged database/runtime binaries and native server startup verified", flush=True)


def finish():
    report = task.load(task.DELIVERY / "Final_Verification.json")
    assert report["passed"]
    notes = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    notes += f"\nDeployed to three clients and three server/data/source folders. "
    notes += f"PID {report['process']['ProcessId']} ready; Errors.log empty; native auth challenge answered.\n"
    notes += f"Unrelated compressed MPQ blocks preserved: {report['unchanged_mpq_blocks']:,}.\n"
    notes += f"Source commit: `{report['source_commit']}`. In-game combat remains unverified.\n"
    notes += f"Loose share folder: `{task.SHARE}`.\n"
    for root in (task.ROOT, task.DELIVERY):
        task.publisher.install_bytes(root / "Findings.md", notes.encode("utf-8"))
    heading = "## 2026-10-09 - Remaining Shaman imbues accept every melee weapon type"
    entry = f"\n\n{heading}\n\n"
    entry += "Flametongue (10 ranks), Frostbrand (9), Earthliving (6) and Rockbiter (8 active helpers) "
    entry += "now use unrestricted weapon subclasses with a melee-only inventory mask. "
    entry += "Only 66 equipment fields changed. Triggered effects were already unrestricted. "
    entry += "Proc rates, hand routing, scaling, Windfury, NPCBot logic and all other spell bytes are preserved. "
    entry += "No SQL overrides or runtime binary changes. All F:/G: destinations verified.\n\n"
    entry += f"Source {report['source_commit']}; native server startup passed; in-game combat pending.\n"
    entry += f"Findings/share: {task.ROOT}.\n"
    with task.lease("running-changelog"):
        path = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")
        raw = path.read_bytes()
        if heading not in raw.decode("utf-8-sig"):
            task.publisher.install_bytes(path, raw + entry.encode("utf-8"))
    with task.lease("wxl-runtime-write"):
        path = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
        current = task.load(path)
        current["shaman_remaining_melee_imbues"] = dict(report,
            receipt=str(task.DELIVERY / "Final_Verification.json"),
            receipt_sha256=task.digest(task.DELIVERY / "Final_Verification.json"), findings=str(task.ROOT / "Findings.md"))
        task.save(path, current)
    print("Findings, running changelog and release metadata saved", flush=True)


if __name__ == "__main__":
    {"package": package, "publish": publish, "start": start, "validate": validate, "finish": finish}[sys.argv[1]]()
