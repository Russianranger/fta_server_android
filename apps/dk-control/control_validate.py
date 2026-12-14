"""Read back published files, live SQL and the restarted worldserver; no gameplay claims."""
from datetime import datetime, timezone
from pathlib import Path
import json
import socket
import subprocess
import control_data as task
import control_deploy as deploy
from verify_database import connect


def main():
    clients = task.load(task.DELIVERY / "Clients.json")
    servers = task.load(task.DELIVERY / "Servers.json")
    started = task.load(task.DELIVERY / "Started.json")
    assert clients["passed"] and servers["passed"]
    checked = set()
    for receipt in (clients, servers):
        for row in receipt["files"] + [r for r in receipt["protected"] if "path" in r]:
            assert deploy.digest(row["path"]) == row["sha256"], row["path"]
            checked.add(row["path"])
    for label, root in task.CLIENTS.items():
        with task.Effective(root) as effective:
            assets = [r for archive in clients["archives"] if Path(archive["archive"]).parent == root / "Data"
                      for r in archive["assets"]]
            protected = [r for r in clients["protected"] if r.get("label") == label]
            for row in assets + protected:
                raw, _ = effective.read(row["member"])
                assert task.sha(raw) == row["sha256"], (label, row["member"])
        print(label + " effective client readback passed", flush=True)
    with connect() as connection, connection.cursor() as cursor:
        actual = deploy.database_rows(cursor)
        expected = task.load(task.DELIVERY / "Database.json")["rows"]
        assert all(sorted(actual[k], key=repr) == sorted(expected[k], key=repr) for k in expected)
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (task.MIGRATION.name,))
        update = cursor.fetchall()
        assert len(update) == 1 and update[0]["state"] == "PENDING", update
        import hashlib
        assert update[0]["hash"].lower() == hashlib.sha1(task.MIGRATION.read_bytes()).hexdigest()
    root = task.SERVERS["dinklepack"]
    command = ("Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
               "Select-Object ProcessId,ExecutablePath,CommandLine | ConvertTo-Json -Compress")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                            check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    process = json.loads(result.stdout)
    assert process["ProcessId"] == started["pid"] and process["ExecutablePath"] == str(root / "worldserver.exe")
    assert "configs/worldserver.conf" in process["CommandLine"]
    server_log = root / "Logs/Server.log"
    errors = root / "Logs/Errors.log"
    assert server_log.stat().st_mtime >= datetime.fromisoformat(started["utc"]).timestamp()
    log = server_log.read_text(errors="replace")
    assert "(worldserver-daemon) ready..." in log
    assert not errors.read_text(errors="replace").strip(), "Inspect current server error log"
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = bytearray()
        while len(header) < 4:
            data = stream.recv(4 - len(header))
            assert data
            header.extend(data)
        assert int.from_bytes(header[2:4], "little") == 0x1EC, header.hex()
    report = dict(passed=True, utc=datetime.now(timezone.utc).isoformat(), client_roots=3, server_roots=3,
        verified_files=len(checked), protected_creature_display_info=True, live_database_verified=True,
        updater_record=update[0], process=process, server_ready=True, server_errors_empty=True,
        native_world_auth_challenge="0x01EC", server_sha256=deploy.digest(root / "worldserver.exe"),
        client_sha256=clients["core_sha256"], runtime_source_commit=deploy.SERVER_COMMIT,
        gameplay_verified=False)
    task.save(task.DELIVERY / "Final_Verification.json", report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
