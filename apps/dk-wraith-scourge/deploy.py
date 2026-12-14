"""Publish reviewed data while preserving runtime binaries, visuals and unrelated archive members."""
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
import hashlib
import json
import socket
import subprocess
import sys
import data as task
from control_build import module
from control_deploy import assert_spell, copy, digest
from verify_database import connect

verify = module("dk_wraith_scourge_verifier", Path(__file__).with_name("verify.py"))


def ready():
    checks = task.load(task.ROOT / "Verification/Checks.json")
    assert all(r["passed"] for r in checks.values())
    assert digest(task.REPO / "src/server/scripts/Custom/dk_wraith_walk.cpp") == checks["callbacks"]["source_sha256"]
    assert digest(task.REPO / "src/server/game/AI/NpcBots/bot_death_knight_ai.cpp") == checks["bots"]["source_sha256"]
    plan = task.load(task.ROOT / "Plan.json")
    assert digest(task.MIGRATION) == plan["sql_sha256"]
    assert all(digest(r["path"]) == r["sha256"] for r in plan["tables"])
    return plan


def database(apply=False):
    expected = task.load(task.ROOT / "Owned_Rows.json")
    baseline = task.load(task.ROOT / "Baseline.json")
    plan = ready()
    with connect() as connection, connection.cursor() as cursor:
        before, metadata = {}, {}
        for name, table in task.TABLES.items():
            ids = ",".join(map(str, task.OWNED[name]))
            cursor.execute(f"SELECT * FROM `{table}` WHERE `ID` IN ({ids}) ORDER BY `ID`")
            before[table] = cursor.fetchall()
            cursor.execute("SHOW COLUMNS FROM " + table)
            columns = [r["Field"] for r in cursor.fetchall()]
            payload = next(r for r in plan["tables"] if r["table"] == name)
            fields = task.DBC(name, Path(payload["path"]).read_bytes()).fields
            metadata[table] = columns, fields
            for actual in before[table]:
                candidate = next(r for r in expected[name] if r["ID"] == actual["ID"])
                try:
                    assert_spell(actual, candidate, columns, fields)
                except AssertionError:
                    assert table == "spell_dbc" and actual["ID"] == task.WRAITH, "New override drift"
                    assert_spell(actual, baseline[name][str(task.WRAITH)], columns, fields)
        assert any(r["ID"] == task.WRAITH for r in before["spell_dbc"])
        cursor.execute("SELECT * FROM spell_charge_cooldowns WHERE spell=979600")
        assert not cursor.fetchall()
        cursor.execute("SELECT spell_id,ScriptName FROM spell_script_names WHERE spell_id IN (979600,-55090)")
        bindings = cursor.fetchall()
        assert {r["ScriptName"] for r in bindings} == {"spell_dk_wraith_walk", "spell_dk_scourge_strike"}
        if not apply:
            return dict(passed=True, bindings=bindings, existing_owned_rows=sum(map(len, before.values())))
        assert task.shared.query("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")[0]["n"] == "0"
        task.save(task.DELIVERY / "Database_Preimage.json", before)
        try:
            for statement in verify.statements():
                cursor.execute(statement)
            after = {}
            for name, table in task.TABLES.items():
                ids = ",".join(map(str, task.OWNED[name]))
                cursor.execute(f"SELECT * FROM `{table}` WHERE `ID` IN ({ids}) ORDER BY `ID`")
                after[table] = cursor.fetchall()
                assert len(after[table]) == len(expected[name])
                for row in expected[name]:
                    actual = next(r for r in after[table] if r["ID"] == row["ID"])
                    assert_spell(actual, row, *metadata[table])
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
    task.save(task.DELIVERY / "Database.json", dict(passed=True, rows=after, bindings=bindings))


def runtime_protection():
    result = []
    for root in task.CLIENTS.values():
        for relative in ("WarcraftXL.dll", "Utils/WarcraftXLHost.exe",
                         "Utils/WarcraftXL/visuals/WarcraftXLVisuals.dll"):
            path = root / relative
            result.append(dict(path=str(path), sha256=digest(path)))
    for root in task.SERVERS.values():
        for relative in ("worldserver.exe", "Data/dbc/CreatureDisplayInfo.dbc", "Data/dbc/ItemDisplayInfo.dbc",
                         "Data/dbc/SpellVisual.dbc", "Data/dbc/SpellVisualKit.dbc"):
            path = root / relative
            result.append(dict(path=str(path), sha256=digest(path)))
    build_root = Path(r"G:\Codex_Workspace\DeploymentArtifacts\DK_Control_Revision2_20261009\Server\Delivery\Build")
    build = task.load(build_root / "Receipt.json")
    inputs = {r["path"]: r["sha256"] for r in task.load(build_root / "Inputs.json")["files"]}
    for relative in ("src/server/scripts/Custom/dk_wraith_walk.cpp", "src/server/scripts/Spells/spell_dk.cpp",
                     "src/server/game/AI/NpcBots/bot_death_knight_ai.cpp", "src/server/game/Spells/Spell.cpp"):
        path = task.REPO / relative
        assert digest(path) == inputs[str(path)], "Inspected source differs from the installed build"
    assert all(digest(root / "worldserver.exe") == build["products"]["exe"]["sha256"] for root in task.SERVERS.values())
    return result


def sources():
    files = []
    for root in task.SERVERS.values():
        for path in sorted(Path(__file__).parent.iterdir()):
            if path.is_file():
                files.append(copy(path, root / "Source/AzerothCore" / path.relative_to(task.REPO)))
        files.append(copy(task.MIGRATION, root / "Source/AzerothCore" / task.MIGRATION.relative_to(task.REPO)))
        files.append(copy(task.MIGRATION, root / "Data/data/sql/updates/pending_db_world" / task.MIGRATION.name))
        for relative in ("apps/wraith-walk/README.md", "apps/dk-control/README.md"):
            old = subprocess.check_output(["git", "show", "03a33f61a4:" + relative], cwd=task.REPO).decode()
            new = (task.REPO / relative).read_text(encoding="utf-8")
            target = root / "Source/AzerothCore" / relative
            current = target.read_text(encoding="utf-8") if target.exists() else old
            old_lines, new_lines = old.splitlines(True), new.splitlines(True)
            for group in SequenceMatcher(a=old_lines, b=new_lines, autojunk=False).get_grouped_opcodes(3):
                before = "".join(old_lines[group[0][1]:group[-1][2]])
                after = "".join(new_lines[group[0][3]:group[-1][4]])
                if after in current:
                    continue
                assert current.count(before) == 1, (target, "Documentation context conflict")
                current = current.replace(before, after, 1)
            task.publisher.install_bytes(target, current.encode("utf-8"))
            files.append(dict(path=str(target), sha256=digest(target)))
    files.append(copy(Path(__file__).with_name("README.md"), task.ROOT / "Findings.md"))
    task.save(task.DELIVERY / "Source_Mirrors.json", dict(passed=True, files=files,
        source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=task.REPO, text=True).strip()))
    return files


def publish():
    plan = ready()
    with (task.lease("client-archive-write"), task.lease("server-publish"),
          task.lease("server-dbc-write"), task.lease("wxl-runtime-write")):
        task.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
        database()
        protected = runtime_protection()
        tables, archives, files = [], [], []
        # Resolve every baseline before any publication; preserve each destination independently.
        for label, root in task.CLIENTS.items():
            with task.Effective(root) as effective:
                for row in (r for r in plan["protected"] if r["label"] == label):
                    assert task.sha(effective.read(row["member"])[0]) == row["sha256"], row["member"]
                for row in (r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label):
                    raw, source = effective.read(row["member"])
                    assert Path(source).name.lower() == "patch-i.mpq"
                    tables.append(task.merge(label, row["table"], raw, source, row["target"], "client"))
        for row in (r for r in plan["tables"] if r["kind"] == "server"):
            target = Path(row["target"])
            source = target if target.exists() else Path(row["source"])
            tables.append(task.merge(row["label"], row["table"], source.read_bytes(), source, target,
                                     "server", not target.exists()))
        task.publisher.ROOT = task.DELIVERY
        task.publisher.save = lambda name, value: task.save(task.DELIVERY / name, value)
        for label, root in task.CLIENTS.items():
            assets = [r for r in tables if r["kind"] == "client" and r["label"] == label]
            archives.append(task.publisher.publish_archive(label, root / "Data/Patch-I.mpq", assets))
        for row in (r for r in tables if r["kind"] == "server"):
            files.append(copy(row["path"], row["target"]))
        files += sources()
        database(True)
        assert all(digest(r["path"]) == r["sha256"] for r in protected)
        task.save(task.DELIVERY / "Published.json", dict(passed=True, tables=tables, archives=archives,
            files=files, protected=protected, runtime_binaries_unchanged=True, gameplay_verified=False))
    print("Published all three clients and F/G server, update and source folders", flush=True)


def validate():
    receipt = task.load(task.DELIVERY / "Published.json")
    mirrors = task.load(task.DELIVERY / "Source_Mirrors.json")
    checked = {}
    for row in receipt["files"] + receipt["protected"] + mirrors["files"]:
        checked[row["path"]] = row["sha256"]
    for path, expected in checked.items():
        assert digest(path) == expected, path
    for label, root in task.CLIENTS.items():
        with task.Effective(root) as effective:
            rows = [r for r in receipt["tables"] if r["kind"] == "client" and r["label"] == label]
            rows += [r for r in task.load(task.ROOT / "Plan.json")["protected"] if r["label"] == label]
            for row in rows:
                assert task.sha(effective.read(row["member"])[0]) == row["sha256"], (label, row["member"])
    database()
    with connect() as connection, connection.cursor() as cursor:
        expected = task.load(task.DELIVERY / "Database.json")["rows"]
        for name, table in task.TABLES.items():
            ids = ",".join(map(str, task.OWNED[name]))
            cursor.execute(f"SELECT * FROM `{table}` WHERE `ID` IN ({ids}) ORDER BY `ID`")
            assert cursor.fetchall() == expected[table]
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (task.MIGRATION.name,))
        update = cursor.fetchone()
        assert update and update["hash"].lower() == hashlib.sha1(task.MIGRATION.read_bytes()).hexdigest()
        assert update["state"] == "PENDING"
    started = task.load(task.DELIVERY / "Runtime/runtime_receipt.json")
    command = ("Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
               "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command], capture_output=True,
                            text=True, check=True, stdin=subprocess.DEVNULL)
    process = json.loads(result.stdout)
    root = task.SERVERS["dinklepack"]
    assert process["ProcessId"] == started["new_pid"] and process["ExecutablePath"] == str(root / "worldserver.exe")
    log = root / "Logs/Server.log"
    assert log.stat().st_mtime >= datetime.fromisoformat(started["started_utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in log.read_text(errors="replace")
    assert not (root / "Logs/Errors.log").read_text(errors="replace").strip()
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = b""
        while len(header) < 4:
            chunk = stream.recv(4 - len(header))
            assert chunk
            header += chunk
        assert int.from_bytes(header[2:4], "little") == 0x01EC
    report = dict(passed=True, utc=datetime.now(timezone.utc).isoformat(), process=process,
        client_roots=3, server_roots=3, verified_files=len(checked),
        unchanged_archive_blocks=sum(r["unrelated_blocks_exact"] for r in receipt["archives"]),
        updater_record=update, startup_ready=True, errors_empty=True, native_world_auth_challenge="0x01EC",
        source_commit=mirrors["source_commit"], runtime_binaries_unchanged=True, gameplay_verified=False)
    task.save(task.DELIVERY / "Final_Verification.json", report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "preflight":
        ready()
        print(json.dumps(dict(database=database(), protected_files=len(runtime_protection()))))
    elif mode == "sources":
        with task.lease("server-publish"):
            sources()
    else:
        {"publish": publish, "validate": validate}[mode]()
