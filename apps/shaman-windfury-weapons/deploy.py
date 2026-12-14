"""Publish the verified Windfury DBC correction and a loose-file sharing package."""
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
    assert all(r["passed"] for r in checks.values())
    for path, expected in checks["weapon_checks"]["source_hashes"].items():
        assert task.digest(path) == expected
    assert all(task.digest(r["path"]) == r["sha256"] for r in plan["tables"])
    protected(plan)
    return plan


def package():
    import cleanup
    plan = ready()
    files = []
    # Share the active client/live-server pair. Maintained distribution copies keep their own unrelated rows.
    for label, folder in (("chromiecraft", "Client - import into Patch-I.mpq/DBFilesClient"),
                          ("dinklepack", "Server/Data/dbc")):
        row = next(r for r in plan["tables"] if r["label"] == label)
        files.append(task.copy(row["path"], task.SHARE / folder / "Spell.dbc"))
    assert files[0]["sha256"] == files[1]["sha256"], "Re-audit active client/server compatibility"
    costs = task.SERVERS["dinklepack"] / "Data/dbc/SpellRuneCost.dbc"
    with task.Effective(task.CLIENTS["chromiecraft"]) as effective:
        assert task.sha(effective.read(r"DBFilesClient\SpellRuneCost.dbc")[0]) == task.digest(costs)
    for folder in ("Client - import into Patch-I.mpq/DBFilesClient", "Server/Data/dbc"):
        files.append(task.copy(costs, task.SHARE / folder / costs.name))
    files.append(task.copy(cleanup.MIGRATION,
                           task.SHARE / "Server/Data/data/sql/updates/pending_db_world" / cleanup.MIGRATION.name))
    instructions = """WINDFURY - ALL MELEE WEAPONS

Loose-file update for the active From the Ashes client/server baseline dated 2026-10-09.
The package contains complete Spell.dbc and SpellRuneCost.dbc tables, including existing custom spells.
It also includes the requested cleanup of earlier, redundant spell/rune-cost SQL overrides.

CLIENT
1. Close WoW and WarcraftXLHost.
2. Open your WoW Data/Patch-I.mpq in your MPQ editor.
3. Import both files in Client - import into Patch-I.mpq/DBFilesClient from this folder.
   Their exact archive destinations are DBFilesClient\\Spell.dbc and DBFilesClient\\SpellRuneCost.dbc.
4. Save/close the archive and restart WoW.

SERVER (server administrators only)
1. Stop worldserver.
2. Copy both files from Server/Data/dbc into the server's Data/dbc folder.
3. Copy Server/Data/data/sql/updates/pending_db_world into the matching server folder. The included
   rev_20261009235900_remove_redundant_spell_overrides_zz_custom.sql removes eight duplicate spell_dbc
   rows and eight duplicate spellrunecost_dbc rows. The matching DBCs must be installed first.
4. Restart worldserver with its SQL updater enabled. If your server does not run SQL updates automatically,
   import that SQL file into acore_world after step 2 and before restarting.
5. No executable replacement or build is required.

Players need only the client files. The server operator also needs the server files and cleanup migration.
These files belong to this customized release; do not replace a different server's spell table wholesale.
Do not copy the descriptive client folder name into the WoW folder: import its DBC into Patch-I.mpq.

All eight Windfury ranks and both extra-attack spells accept every melee weapon subclass.
Bows, guns, wands and other ranged inventory slots are excluded. Proc chance, cooldown and damage
are unchanged. Existing weapon proficiency and equip rules still apply.

TEST
Apply Windfury to a one-hand sword and attack a hostile target. Check the combat log for Windfury
Attack extra strikes. Also check two-hand swords/polearms, axes/maces and each enchanted hand.
Automated checks passed; actual in-game combat remains to be confirmed.

The cleanup preserves existing overrides, including our updates to those existing rows. The removed rows
were absent before the earlier Scourge Strike/Cobra Shot changes, and their intended values remain in DBCs.
Windfury itself adds no SQL overrides. SHA256SUMS.txt lists every payload hash. No credentials, logs,
backups or full MPQs are included.
"""
    task.publisher.install_bytes(task.SHARE / "INSTALL.txt", instructions.encode("utf-8"))
    lines = [r["sha256"] + "  " + Path(r["path"]).relative_to(task.SHARE).as_posix() for r in files]
    task.publisher.install_bytes(task.SHARE / "SHA256SUMS.txt", ("\n".join(lines) + "\n").encode("utf-8"))
    task.save(task.DELIVERY / "Share.json", dict(passed=True, folder=str(task.SHARE), files=files,
                                               sql_included=True, full_mpqs_included=False))
    print("Loose client/server package: " + str(task.SHARE), flush=True)


def publish():
    plan = ready()
    with task.lease("client-archive-write"), task.lease("server-dbc-write"), task.lease("server-publish"):
        task.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
        with task.common.connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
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
            rows = [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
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
        command = "$taskProcess=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' "
        command += "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' "
        command += "-WindowStyle Hidden -PassThru; $taskProcess.Id"
        result = subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                         stdin=subprocess.DEVNULL, text=True)
        task.save(task.DELIVERY / "Started.json",
                  dict(pid=int(result.strip()), utc=datetime.now(timezone.utc).isoformat()))
    print("Unchanged worldserver executable started with corrected DBC", flush=True)


def validate():
    plan, receipt = task.load(task.ROOT / "Plan.json"), task.load(task.DELIVERY / "Published.json")
    cleanup = task.load(task.DELIVERY / "Cleanup_Published.json")
    protected(plan)
    files = {r["path"]: r for r in receipt["files"] + cleanup["files"] +
             task.load(task.DELIVERY / "Share.json")["files"]}
    for row in files.values():
        assert task.digest(row["path"]) == row["sha256"], row["path"]
    for row in plan["tables"]:
        if row["kind"] == "client":
            with task.Effective(task.CLIENTS[row["label"]]) as effective:
                actual = task.sha(effective.read(row["member"])[0])
        else:
            actual = task.digest(row["target"])
        assert actual == row["sha256"]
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
        process=process, source_commit=cleanup["source_commit"], windfury_commit=receipt["source_commit"],
        startup_ready=True, errors_empty=True,
        unchanged_mpq_blocks=sum(r["unrelated_blocks_exact"] for r in receipt["archives"]),
        client_roots=3, server_roots=3, windfury_database_unchanged=True, runtime_binaries_unchanged=True,
        redundant_overrides_removed=cleanup["deleted"], required_preexisting_overrides_preserved=True,
        share_folder=str(task.SHARE), gameplay_verified=False))
    print("All folders, preserved runtime binaries, cleanup package and server startup verified", flush=True)


def finish():
    report = task.load(task.DELIVERY / "Final_Verification.json")
    assert report["passed"]
    notes = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    notes += f"\nDeployment verified: three clients and three server/data/source folders. "
    notes += f"PID {report['process']['ProcessId']} ready; Errors.log empty; native auth challenge answered.\n"
    notes += f"Unrelated MPQ blocks preserved: {report['unchanged_mpq_blocks']:,}. No Windfury SQL overrides added.\n"
    notes += "Removed eight earlier duplicate spell and eight rune-cost overrides; existing overrides preserved.\n"
    notes += f"Source commit: `{report['source_commit']}`. In-game combat remains unverified.\n"
    notes += f"Share folder: `{task.SHARE}`.\n"
    for root in (task.ROOT, task.DELIVERY):
        task.publisher.install_bytes(root / "Findings.md", notes.encode("utf-8"))
    heading = "## 2026-10-09 - Windfury accepts all melee weapon subclasses"
    entry = f"\n\n{heading}\n\n"
    entry += "- Corrected all eight enchant ranks and both triggered attacks in Spell.dbc only.\n"
    entry += "- Ranged exclusion, proc chance, internal cooldown, damage and hand routing preserved.\n"
    entry += "- No Windfury SQL overrides or runtime binary changes; all F:/G: copies deployed.\n"
    entry += "- Removed eight earlier duplicate spell and eight rune-cost overrides by a forward cleanup migration.\n"
    entry += "- Preserved our edits to pre-existing overrides; persisted the rule in project guidance.\n"
    entry += f"- Source {report['source_commit']}; native server startup verified; in-game combat pending.\n"
    entry += f"- Findings: {task.ROOT / 'Findings.md'}. Loose share folder: {task.SHARE}.\n"
    with task.lease("running-changelog"):
        path = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")
        raw = path.read_bytes()
        if heading not in raw.decode("utf-8-sig"):
            task.publisher.install_bytes(path, raw + entry.encode("utf-8"))
    with task.lease("wxl-runtime-write"):
        path = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
        current = task.load(path)
        current["shaman_windfury_melee_weapons"] = dict(report,
            receipt=str(task.DELIVERY / "Final_Verification.json"),
            receipt_sha256=task.digest(task.DELIVERY / "Final_Verification.json"),
            findings=str(task.ROOT / "Findings.md"))
        task.save(path, current)
    print("Findings, running changelog and release metadata saved", flush=True)


if __name__ == "__main__":
    {"package": package, "publish": publish, "start": start, "validate": validate, "finish": finish}[sys.argv[1]]()
