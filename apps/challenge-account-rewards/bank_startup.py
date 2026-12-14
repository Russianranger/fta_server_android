"""Exercise enabled bank clearing with the installed worldserver against a disposable database copy."""
from datetime import datetime
from pathlib import Path
import json
import re
import shutil
import socket
import struct
import subprocess
import time
from maintenance import ROOT, SERVER, BANK_TABLES, bank_snapshot, query, save, sha, sql_command
import runtime


def option(path, key, value):
    text = path.read_text(encoding="utf-8-sig")
    text, count = re.subn(r"(?m)^\s*" + re.escape(key) + r"\s*=.*$", lambda _: key + " = " + value, text)
    assert count <= 1, key
    if not count:
        text += "\n" + key + " = " + value + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def main():
    assert not runtime.processes(), "Stop the ordinary worldserver before the isolated startup test"
    assert query("SELECT COUNT(*) FROM characters WHERE online<>0") == [["0"]]
    name = "codex_bank_startup_" + datetime.now().strftime("%Y%m%d%H%M%S")
    assert re.fullmatch(r"codex_bank_startup_\d{14}", name)
    folder = ROOT / "BankStartup" / name
    folder.mkdir(parents=True)
    original = bank_snapshot()
    command, environment = sql_command(dump=True)
    assert command[-len(BANK_TABLES):] == list(BANK_TABLES)
    # Clone the full schema/data so native NPCBot and character initialization use their normal records.
    with (folder / "characters.sql").open("wb") as output:
        result = subprocess.run(command[:-len(BANK_TABLES)], stdout=output, stderr=subprocess.PIPE,
            env=environment, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    query(f"CREATE DATABASE `{name}`;")
    process, ready, receipt = None, False, dict(passed=False, database=name, folder=str(folder))
    try:
        query((folder / "characters.sql").read_text(encoding="utf-8"), name)
        assert bank_snapshot(name) == original
        shutil.copytree(SERVER / "configs", folder / "configs")
        config = folder / "configs/worldserver.conf"
        text = config.read_text(encoding="utf-8-sig")
        fields = re.search(r'^\s*CharacterDatabaseInfo\s*=\s*"([^"]+)"', text, re.M)[1].split(";")
        assert fields[-1] != name
        fields[-1] = name
        option(config, "CharacterDatabaseInfo", '"' + ";".join(fields) + '"')
        option(config, "DataDir", '"' + (SERVER / "Data").as_posix() + '"')
        option(config, "SourceDirectory", '"' + (SERVER / "Data").as_posix() + '"')
        option(config, "LogsDir", '"' + (folder / "Logs").as_posix() + '"')
        option(config, "Updates.EnableDatabases", "0")
        option(config, "WorldServerPort", "18085")
        option(config, "BindIP", '"127.0.0.1"')
        option(config, "Ra.Enable", "0")
        option(config, "SOAP.Enabled", "0")
        option(folder / "configs/modules/mod_ale.conf", "ALE.ScriptPath",
               '"' + (SERVER / "lua_scripts").as_posix() + '"')
        option(folder / "configs/modules/mod_reagent_bank_account.conf", "ReagentBankAccount.EmptyOnStartup", "1")
        # Assert the dangerous combination exists only in the isolated configuration.
        assert name in re.search(r'^CharacterDatabaseInfo\s*=\s*(.*)', config.read_text(), re.M)[1]
        live_bank = (SERVER / "configs/modules/mod_reagent_bank_account.conf").read_text()
        assert re.search(r"(?m)^ReagentBankAccount.EmptyOnStartup\s*=\s*0\s*$", live_bank)
        (folder / "Logs").mkdir()
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        with (folder / "stdout.log").open("wb") as stdout, (folder / "stderr.log").open("wb") as stderr:
            process = subprocess.Popen([str(SERVER / "worldserver.exe"), "-c", str(config)], cwd=folder,
                stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
                creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=startup)
            print(f"Started isolated worldserver {process.pid}; only database {name} may be cleared.", flush=True)
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                assert process.poll() is None, "Isolated worldserver exited; inspect its saved logs"
                log = folder / "Logs/Server.log"
                text = log.read_text(errors="replace") if log.exists() else ""
                marker = [line for line in text.splitlines() if "ReagentBankAccount: emptied " in line]
                handshake = False
                try:
                    with socket.create_connection(("127.0.0.1", 18085), timeout=1) as connection:
                        header = connection.recv(4)
                    handshake = len(header) == 4 and struct.unpack("<H", header[2:])[0] == 0x1EC
                except OSError:
                    pass
                if marker and handshake:
                    ready = True
                    break
                time.sleep(1)
            assert ready, "Enabled startup completion was not confirmed"
            after = bank_snapshot(name)
            assert after["totals"] == ["0", "0"] and after[BANK_TABLES[0]]["rows"] == 0
            assert all(after[table] == original[table] for table in BANK_TABLES[1:])
            assert bank_snapshot() == original, "Live bank changed during isolated startup"
            receipt.update(passed=True, pid=process.pid, executable_sha256=sha(SERVER / "worldserver.exe"),
                startup_marker=marker, cleared_rows=int(original["totals"][0]), cleared_items=int(original["totals"][1]),
                metadata_preserved=True, live_bank_unchanged=True, native_auth_challenge=True)
            print("Enabled native startup cleared the copied bank; live contents and copied sharing metadata retained.", flush=True)
    finally:
        if process and process.poll() is None:
            worlds = runtime.processes()
            assert len(worlds) == 1 and worlds[0]["ProcessId"] == process.pid
            runtime.stop()
            receipt["shutdown_exit_code"] = process.wait(timeout=5)
            shutdown = (folder / "Logs/Server.log").read_text(errors="replace")
            assert "Halting process..." in shutdown and \
                   f"All connections on DatabasePool '{name}' closed." in shutdown
            receipt["database_connections_closed"] = True
        query(f"DROP DATABASE `{name}`;")
        receipt["temporary_database_removed"] = True
        save("Verification/bank-native-startup.json", receipt)


if __name__ == "__main__":
    main()
