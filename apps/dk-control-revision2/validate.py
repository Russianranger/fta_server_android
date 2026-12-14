"""Verify installed content, updater rows, process identity and native server readiness."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import socket
import subprocess
import data as task
from control_build import module
from verify_database import connect

deploy = module("control_revision2_deployer", Path(__file__).with_name("deploy.py"))


def main():
    clients = task.load(task.DELIVERY/"Clients.json")
    servers = task.load(task.DELIVERY/"Servers.json")
    started = task.load(task.DELIVERY/"Started.json")
    assert clients["passed"] and servers["passed"]
    files = set()
    for receipt in (clients,servers):
        for row in receipt["files"] + [r for r in receipt["protected"] if "path" in r]:
            assert deploy.digest(row["path"]) == row["sha256"], row["path"]
            files.add(row["path"])
    for label, root in task.CLIENTS.items():
        with task.Effective(root) as effective:
            assets = [r for archive in clients["archives"] if Path(archive["archive"]).parent==root/"Data"
                      for r in archive["assets"]]
            for row in assets + [r for r in clients["protected"] if r.get("label")==label]:
                raw, _ = effective.read(row["member"])
                assert task.sha(raw) == row["sha256"], (label,row["member"])
        print(label+" effective archive readback passed",flush=True)
    with connect() as connection, connection.cursor() as cursor:
        actual = deploy.database_rows(cursor)
        expected = task.load(task.DELIVERY/"Database.json")["rows"]
        assert all(sorted(actual[k],key=repr)==sorted(expected[k],key=repr) for k in expected)
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (task.MIGRATION.name,))
        update = cursor.fetchall()
        assert len(update)==1 and update[0]["state"]=="PENDING", update
        assert update[0]["hash"].lower()==hashlib.sha1(task.MIGRATION.read_bytes()).hexdigest()
    root = task.SERVERS["dinklepack"]
    command = 'Get-CimInstance Win32_Process -Filter "Name=\'worldserver.exe\'" | Select-Object ProcessId,ExecutablePath,CommandLine | ConvertTo-Json -Compress'
    result = subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",command],
                            check=True,capture_output=True,text=True,stdin=subprocess.DEVNULL)
    process = json.loads(result.stdout)
    assert process["ProcessId"]==started["pid"] and process["ExecutablePath"]==str(root/"worldserver.exe")
    assert "configs/worldserver.conf" in process["CommandLine"]
    log = root/"Logs/Server.log"
    assert log.stat().st_mtime >= datetime.fromisoformat(started["utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in log.read_text(errors="replace")
    assert not (root/"Logs/Errors.log").read_text(errors="replace").strip()
    with socket.create_connection(("127.0.0.1",8085),timeout=5) as stream:
        header = bytearray()
        while len(header)<4:
            block = stream.recv(4-len(header));assert block;header.extend(block)
        assert int.from_bytes(header[2:4],"little")==0x1EC
    report = dict(passed=True,utc=datetime.now(timezone.utc).isoformat(),client_roots=3,server_roots=3,
        verified_files=len(files),unchanged_archive_blocks=sum(r["unrelated_blocks_exact"] for r in clients["archives"]),
        protected_creature_display_info=True,live_database_verified=True,updater_record=update[0],
        process=process,server_ready=True,server_errors_empty=True,native_world_auth_challenge="0x01EC",
        server_sha256=deploy.digest(root/"worldserver.exe"),runtime_source_commit=deploy.SERVER_COMMIT,
        addon_source_commit=deploy.WXL_COMMIT,runtime_client_binaries_unchanged=True,gameplay_verified=False)
    task.save(task.DELIVERY/"Final_Verification.json", report)
    print(json.dumps(report),flush=True)


if __name__ == "__main__":
    main()
