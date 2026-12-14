"""Start the verified live runtime in a hidden console and record startup validation."""
from datetime import datetime, timezone
from pathlib import Path
import ctypes as c
import json
import re
import shutil
import socket
import subprocess
import time

from prepare_delivery import ROOT, SERVERS, lease, save
from deploy_clients import closed, digest


class StartupInfo(c.Structure):
    _fields_ = [("cb", c.c_uint32), ("reserved", c.c_wchar_p), ("desktop", c.c_wchar_p),
        ("title", c.c_wchar_p), ("x", c.c_uint32), ("y", c.c_uint32), ("x_size", c.c_uint32),
        ("y_size", c.c_uint32), ("x_chars", c.c_uint32), ("y_chars", c.c_uint32),
        ("fill", c.c_uint32), ("flags", c.c_uint32), ("show", c.c_uint16),
        ("reserved_size", c.c_uint16), ("reserved_bytes", c.c_void_p), ("stdin", c.c_void_p),
        ("stdout", c.c_void_p), ("stderr", c.c_void_p)]


class ProcessInfo(c.Structure):
    _fields_ = [("process", c.c_void_p), ("thread", c.c_void_p), ("pid", c.c_uint32), ("thread_id", c.c_uint32)]


def listening(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def process(pid):
    command = "Get-CimInstance Win32_Process -Filter 'ProcessId="+str(pid)+"' | "
    command += "Select-Object ProcessId,Name,ExecutablePath,CommandLine | ConvertTo-Json -Compress"
    output = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
    return json.loads(output or "null")


def main():
    assert __debug__
    live = SERVERS["dinklepack"]
    build = json.loads((ROOT/"Delivery/Build/Receipt.json").read_text())
    for name in ("Server_Data", "Server_Binary", "Client_Deployment"):
        assert json.loads((ROOT/"Delivery"/(name+".json")).read_text())["installed"]
    expected = build["products"]["exe"]["sha256"]
    with lease("server-publish"), lease("server-dbc-write"):
        closed(("worldserver",))
        for server in SERVERS.values():
            assert digest(server/"worldserver.exe") == expected
        config = live/"configs/worldserver.conf"
        config_text = config.read_text(encoding="utf-8-sig")
        port = int(re.search(r"^\s*WorldServerPort\s*=\s*(\d+)", config_text, re.M)[1])
        assert not listening(port)
        # These appenders truncate on startup; retain only the small existing diagnostic logs.
        history = ROOT/"Delivery/Startup"
        history.mkdir(parents=True, exist_ok=True)
        for name in ("Server.log", "Errors.log"):
            path = live/"Logs"/name
            if path.exists():
                shutil.copy2(path, history/("Before_"+name))
        kernel = c.WinDLL("kernel32", use_last_error=True)
        kernel.CreateProcessW.argtypes = [c.c_wchar_p, c.c_wchar_p, c.c_void_p, c.c_void_p, c.c_bool,
            c.c_uint32, c.c_void_p, c.c_wchar_p, c.POINTER(StartupInfo), c.POINTER(ProcessInfo)]
        kernel.CreateProcessW.restype = c.c_bool
        kernel.CloseHandle.argtypes = [c.c_void_p]
        info = StartupInfo()
        info.cb, info.flags, info.show = c.sizeof(info), 1, 0
        child = ProcessInfo()
        executable = live/"worldserver.exe"
        command = c.create_unicode_buffer('"'+str(executable)+'" -c "'+str(config)+'"')
        if not kernel.CreateProcessW(str(executable), command, None, None, False, 0x10 | 0x200, None,
                                    str(live), c.byref(info), c.byref(child)):
            raise c.WinError(c.get_last_error())
        kernel.CloseHandle(child.thread)
        kernel.CloseHandle(child.process)
        receipt = dict(started_utc=datetime.now(timezone.utc).isoformat(), pid=child.pid,
            executable=str(executable), sha256=expected, configuration=str(config), config_sha256=digest(config),
            hidden_console=True, world_port=port, ready=False, gameplay_verified=False)
        save("Delivery/Startup.json", receipt)
        print("Started deployed worldserver, PID "+str(child.pid), flush=True)
        for _ in range(180):
            time.sleep(2)
            running = process(child.pid)
            assert running and Path(running["ExecutablePath"]) == executable, "Worldserver exited; inspect logs"
            log = live/"Logs/Server.log"
            text = log.read_text(encoding="utf-8-sig", errors="replace") if log.exists() else ""
            if "(worldserver-daemon) ready..." not in text or not listening(port):
                continue
            errors = live/"Logs/Errors.log"
            error_text = errors.read_text(encoding="utf-8-sig", errors="replace") if errors.exists() else ""
            markers = ["dk_tier6", "931490", "spell_sha_earthquake", "spell_sha_fire_nova_damage"]
            markers += [str(i) for i in range(970350,970367)]
            problems = [line for line in error_text.splitlines() if any(marker in line for marker in markers)]
            assert not problems, problems
            for name in ("Server.log", "Errors.log"):
                if (live/"Logs"/name).exists():
                    shutil.copy2(live/"Logs"/name, history/name)
            receipt.update(ready=True, running_process=running, port_listening=True,
                owned_initialization_errors=problems, checked_utc=datetime.now(timezone.utc).isoformat())
            save("Delivery/Startup.json", receipt)
            print("Verified deployed binary/configuration, ready log, port and DK initialization", flush=True)
            return
        raise RuntimeError("Worldserver startup timed out; inspect logs")


if __name__ == "__main__":
    main()
