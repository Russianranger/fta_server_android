"""Publish the reviewed range, tooltip and casting-hand revision across maintained deployments."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import socket
import subprocess
import sys
import cobra as task


def ready():
    plan = task.load(task.ROOT / "Plan.json")
    checks = task.load(task.ROOT / "Verification/Checks.json")
    assert all(r["passed"] for r in checks.values())
    assert checks["ranges"]["bot_sha256"] == task.digest(task.BOT) == plan["bot_sha256"]
    assert task.digest(task.MIGRATION) == plan["sql_sha256"]
    assert all(task.digest(r["path"]) == r["sha256"] for r in plan["tables"])
    build = task.load(task.DELIVERY / "Server/Delivery/Build/Receipt.json")
    assert build["passed"] and build["source_unchanged"]
    assert all(task.digest(r["path"]) == r["sha256"] for r in task.load(build["inputs"])["files"])
    assert all(task.digest(r["path"]) == r["sha256"] for r in build["products"].values())
    return plan, build


def protected(plan):
    for row in plan["protected"]:
        if "path" in row:
            actual = task.digest(row["path"])
        else:
            with task.Effective(task.CLIENTS[row["label"]]) as effective:
                actual = task.sha(effective.read(row["member"])[0])
        assert actual == row["sha256"], row


def database(apply=False):
    plan = task.load(task.ROOT / "Plan.json")
    expected = task.load(task.ROOT / "Owned_Rows.json")
    original = task.load(task.ROOT / "Database_Before.json")
    with task.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT * FROM spell_dbc ORDER BY ID")
        before = cursor.fetchall()
        owned = [r for r in before if r["ID"] in task.OWNED]
        if owned != original:
            assert len(owned) == len(task.OWNED), "Owned database rows drifted"
            for row in owned:
                task.assert_spell(row, expected[str(row["ID"])], plan["columns"], plan["fields"])
        if not apply:
            return owned
        task.save(task.DELIVERY / "Database_Preimage.json", owned)
        try:
            for statement in task.sql_statements():
                cursor.execute(statement)
            cursor.execute("SELECT * FROM spell_dbc ORDER BY ID")
            after = cursor.fetchall()
            assert [r for r in before if r["ID"] not in task.OWNED] == [r for r in after if r["ID"] not in task.OWNED]
            owned = [r for r in after if r["ID"] in task.OWNED]
            assert len(owned) == len(task.OWNED)
            for row in owned:
                task.assert_spell(row, expected[str(row["ID"])], plan["columns"], plan["fields"])
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
    task.save(task.DELIVERY / "Database.json", dict(passed=True, rows=owned, unrelated_rows_exact=True))


def source_plan():
    result = []
    old = b"(spellInfo->SpellFamilyFlags[2] & 0x401)))"
    new = b"(spellInfo->SpellFamilyFlags[2] & 0x00200401)))"
    relative = task.BOT.relative_to(task.REPO)
    for label, root in task.SERVERS.items():
        target = root / "Source/AzerothCore" / relative
        raw = target.read_bytes()
        assert (raw.count(old), raw.count(new)) in ((1, 0), (0, 1)), str(target)
        data = raw.replace(old, new, 1)
        path = task.DELIVERY / "Source_Merges" / label / relative
        task.publisher.install_bytes(path, data)
        result.append(dict(path=str(path), target=str(target), before_sha256=task.sha(raw), sha256=task.sha(data)))
    return result


def publish():
    plan, build = ready()
    with (task.lease("client-archive-write"), task.lease("server-dbc-write"),
          task.lease("server-publish"), task.lease("wxl-runtime-write")):
        task.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
        online = task.shared.shared.query("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
        assert online[0]["n"] == "0"
        database()
        protected(plan)
        merges = source_plan()
        # Check all baselines before the first write. Shared source changes require a fresh build.
        for row in plan["before_binaries"]:
            assert task.digest(row["path"]) in (row["sha256"], build["products"]["exe"]["sha256"])
        for row in plan["tables"]:
            if row["kind"] == "client":
                with task.Effective(task.CLIENTS[row["label"]]) as effective:
                    raw, source = effective.read(row["member"])
                    assert Path(source).name.lower() == "patch-i.mpq"
                    actual = task.sha(raw)
            else:
                path = Path(row["target"])
                actual = task.digest(path) if path.exists() else None
            assert actual in (row["before_sha256"], row["sha256"]), row["target"]
        files, archives = [], []
        task.publisher.ROOT = task.DELIVERY
        task.publisher.save = lambda name, value: task.save(task.DELIVERY / name, value)
        for label, root in task.CLIENTS.items():
            assets = [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]
            archives.append(task.publisher.publish_archive(label, root / "Data/Patch-I.mpq", assets))
        for row in plan["tables"]:
            if row["kind"] == "server":
                files.append(task.copy(row["path"], row["target"]))
        for row in merges:
            assert task.digest(row["target"]) == row["before_sha256"]
            files.append(task.copy(row["path"], row["target"]))
        for root in task.SERVERS.values():
            for path in sorted(Path(__file__).parent.iterdir()):
                if path.is_file():
                    files.append(task.copy(path, root / "Source/AzerothCore" / path.relative_to(task.REPO)))
            source_target = root / "Source/AzerothCore" / task.MIGRATION.relative_to(task.REPO)
            files.append(task.copy(task.MIGRATION, source_target))
            runtime_target = root / "Data/data/sql/updates/pending_db_world" / task.MIGRATION.name
            files.append(task.copy(task.MIGRATION, runtime_target))
            for suffix, product in build["products"].items():
                files.append(task.copy(product["path"], root / ("worldserver." + suffix)))
        database(True)
        protected(plan)
        task.save(task.DELIVERY / "Published.json", dict(passed=True, files=files, archives=archives,
            source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=task.REPO).strip(),
            build_source_commit=build["source_head"], worldserver_sha256=build["products"]["exe"]["sha256"],
            client_runtime_unchanged=True, gameplay_verified=False))
    print("All maintained clients, server binaries/data/SQL and source folders published", flush=True)


def start():
    receipt = task.load(task.DELIVERY / "Published.json")
    with task.lease("server-publish"):
        task.publisher.closed(("worldserver",))
        assert task.digest(task.SERVERS["dinklepack"] / "worldserver.exe") == receipt["worldserver_sha256"]
        command = "$p=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' "
        command += "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' "
        command += "-WindowStyle Hidden -PassThru; $p.Id"
        result = subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                         stdin=subprocess.DEVNULL, text=True)
        task.save(task.DELIVERY / "Started.json",
                  dict(pid=int(result.strip()), utc=datetime.now(timezone.utc).isoformat()))
    print("Published worldserver started", flush=True)


def validate():
    plan, receipt = task.load(task.ROOT / "Plan.json"), task.load(task.DELIVERY / "Published.json")
    protected(plan)
    for row in receipt["files"]:
        assert task.digest(row["path"]) == row["sha256"], row["path"]
    for row in plan["tables"]:
        if row["kind"] == "client":
            with task.Effective(task.CLIENTS[row["label"]]) as effective:
                actual = task.sha(effective.read(row["member"])[0])
        else:
            actual = task.digest(row["target"])
        assert actual == row["sha256"]
    assert database() == task.load(task.DELIVERY / "Database.json")["rows"]
    with task.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (task.MIGRATION.name,))
        update = cursor.fetchone()
        assert update and update["hash"].lower() == hashlib.sha1(task.MIGRATION.read_bytes()).hexdigest()
        assert update["state"] == "PENDING"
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
        process=process, updater=update, source_commit=receipt["source_commit"], startup_ready=True, errors_empty=True,
        unchanged_mpq_blocks=sum(r["unrelated_blocks_exact"] for r in receipt["archives"]),
        client_roots=3, server_roots=3, dbc_payloads=len(plan["tables"]), gameplay_verified=False))
    print("Client/server copies, live SQL, updater and native world startup verified", flush=True)


def finish():
    report = task.load(task.DELIVERY / "Final_Verification.json")
    assert report["passed"]
    text = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    text += f"""\n## Deployment - 2026-10-09

Published and hash-verified in all three maintained clients and all three server/data/source
folders. Worldserver PID {report['process']['ProcessId']} reached ready with an empty Errors.log
and answered its native auth challenge. Live SQL and the migration's updater SHA-1 match.
{report['unchanged_mpq_blocks']:,} unrelated compressed MPQ blocks remain exact. No full MPQ
backups were created. WarcraftXL and Wow.exe are unchanged; the server was rebuilt for the
NPCBot Hawk Eye mask. Production range checks, native hook signatures, aura lifecycle and
idempotent temporary-table SQL checks passed. Scoped lint passed; repository-wide lint
retains pre-existing findings outside this revision. In-game combat and visuals remain unverified.

Source commit: `{report['source_commit']}`.
Receipt: `{task.DELIVERY / 'Final_Verification.json'}`.
"""
    for root in (task.ROOT, task.DELIVERY):
        task.publisher.install_bytes(root / "Findings.md", text.encode("utf-8"))
    heading = "## 2026-10-09 - Cobra/Gravehook ranges and smaller Earthquake casting hands"
    entry = f"""\n\n{heading}

- Cobra Shot: normal Hunter deadzone and 35-yard base range; Hawk Eye +2/+4/+6 now applies.
  NPCBot mask updated. Existing aura-gated Lone Wolf minimum-range removal still includes Cobra.
- Gravehook: 8-35-yard initial cast and concise chained-weapon tooltip; impact/arc/stun are retained.
- Earthquake: native low Nature wind-up at 0.6 scale, rock release at 0.25; ground effect unchanged.
- Built and deployed to three clients and F:/G: server, update and source folders. SQL/startup verified.
- Source {report['source_commit']}; PID {report['process']['ProcessId']} ready with empty Errors.log.
- Findings: {task.ROOT / 'Findings.md'}. Fresh-client combat/visual acceptance remains pending.
"""
    with task.lease("running-changelog"):
        path = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")
        raw = path.read_bytes()
        if heading not in raw.decode("utf-8-sig"):
            task.publisher.install_bytes(path, raw + entry.encode("utf-8"))
    with task.lease("wxl-runtime-write"):
        path = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
        current = task.load(path)
        current["cobra_gravehook_range_earthquake_hands"] = dict(report,
            receipt=str(task.DELIVERY / "Final_Verification.json"),
            receipt_sha256=task.digest(task.DELIVERY / "Final_Verification.json"),
            findings=str(task.ROOT / "Findings.md"), client_runtime_unchanged=True)
        task.save(path, current)
    print("Findings, running changelog and release receipt updated", flush=True)


if __name__ == "__main__":
    {"publish": publish, "start": start, "validate": validate, "finish": finish}[sys.argv[1]]()
