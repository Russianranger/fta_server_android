"""Check the installed worldserver and stop only its validated isolated console when requested."""
import ctypes as c
import json
import os
import socket
import struct
import subprocess
import sys
import time
from maintenance import ROOT, SERVER, bank_snapshot, query, save, sha


def processes():
    raw = subprocess.check_output(["powershell", "-NoProfile", "-Command",
        "@(Get-CimInstance Win32_Process | Where-Object Name -eq 'worldserver.exe' | "
        "Select-Object ProcessId,ExecutablePath) | ConvertTo-Json -Compress"], text=True)
    value = json.loads(raw) if raw.strip() else []
    return [value] if isinstance(value, dict) else value


def verify():
    expected = str(SERVER / "worldserver.exe")
    deadline = time.monotonic() + 55
    ready, handshake = False, False
    while time.monotonic() < deadline:
        worlds = processes()
        assert len(worlds) == 1 and worlds[0]["ExecutablePath"].lower() == expected.lower(), worlds
        try:
            with socket.create_connection(("127.0.0.1", 8085), timeout=2) as connection:
                header = connection.recv(4)
            handshake = len(header) == 4 and struct.unpack("<H", header[2:])[0] == 0x1EC
        except OSError:
            pass
        text = (SERVER / "Logs/Server.log").read_text(errors="replace")
        markers = [line for line in text.splitlines() if "Leveling Challenges:" in line or
                   "ReagentBankAccount: startup emptying disabled; stored items retained." in line]
        ready = handshake and any("loaded reward history for " in line for line in markers) and \
                any("startup emptying disabled" in line for line in markers) and \
                any("account-wide rewards disabled" in line for line in markers)
        if ready:
            break
        time.sleep(1)
    assert ready, "Worldserver readiness or required startup markers missing"
    assert bank_snapshot() == json.loads((ROOT / "Database/backup.json").read_text())["tables"]
    errors = SERVER / "Logs/Errors.log"
    error_text = errors.read_text(errors="replace") if errors.exists() else ""
    save("Verification/startup.json", dict(passed=True, pid=worlds[0]["ProcessId"], executable=expected,
         executable_sha256=sha(expected), auth_challenge=True, markers=markers, bank_unchanged=True,
         error_log_bytes=errors.stat().st_size if errors.exists() else 0,
         new_statement_errors=bool("account_leveling_challenge_rewards" in error_text or "CHAR_SEL_REAGENT" in error_text)))
    print(f"Worldserver PID {worlds[0]['ProcessId']} accepts native connections; both features loaded with flags off.", flush=True)


def stop():
    worlds = processes()
    assert len(worlds) == 1 and worlds[0]["ExecutablePath"].lower() == str(SERVER / "worldserver.exe").lower()
    assert query("SELECT COUNT(*) FROM characters WHERE online<>0") == [["0"]]
    pid = worlds[0]["ProcessId"]
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [c.c_uint32, c.c_int, c.c_uint32]
    kernel.OpenProcess.restype = c.c_void_p
    kernel.CloseHandle.argtypes = [c.c_void_p]
    kernel.WaitForSingleObject.argtypes = [c.c_void_p, c.c_uint32]
    kernel.AttachConsole.argtypes = [c.c_uint32]
    kernel.GetConsoleProcessList.argtypes = [c.POINTER(c.c_uint32), c.c_uint32]
    kernel.SetConsoleCtrlHandler.argtypes = [c.c_void_p, c.c_int]
    handle = kernel.OpenProcess(0x100000, False, pid)
    assert handle
    try:
        kernel.FreeConsole()
        assert kernel.SetConsoleCtrlHandler(None, True)
        assert kernel.AttachConsole(pid), "Isolated console unavailable; no force-stop attempted"
        identities = (c.c_uint32 * 16)()
        count = kernel.GetConsoleProcessList(identities, 16)
        assert set(identities[:count]) == {pid, os.getpid()}, "Another process shares this console"
        assert kernel.GenerateConsoleCtrlEvent(0, 0)
        time.sleep(.5)
        kernel.FreeConsole()
        assert kernel.WaitForSingleObject(handle, 30000) == 0, "Graceful shutdown did not finish"
        save("Verification/shutdown.json", dict(passed=True, pid=pid, method="validated isolated console SIGINT"))
    finally:
        kernel.FreeConsole()
        kernel.CloseHandle(handle)


if __name__ == "__main__":
    {"verify": verify, "stop": stop}[sys.argv[1]]()
