"""Start the installed server with its normal configuration in a hidden console."""
import argparse
import os
from pathlib import Path
import subprocess
import time

from common import SERVERS, digest, save

parser = argparse.ArgumentParser()
parser.add_argument('root', type=Path)
root = parser.parse_args().root.resolve()
assert subprocess.check_output(['powershell.exe', '-NoProfile', '-Command',
    '@(Get-Process worldserver -ErrorAction SilentlyContinue).Count'], text=True).strip() == '0'
runtime = root / 'Runtime'
runtime.mkdir(exist_ok=True)
startup = subprocess.STARTUPINFO()
startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
startup.wShowWindow = 0
server = SERVERS['dinklepack']
with (runtime / 'stdout.log').open('w', encoding='utf-8') as out, \
        (runtime / 'stderr.log').open('w', encoding='utf-8') as err:
    process = subprocess.Popen([str(server / 'worldserver.exe'), '-c', str(server / 'configs/worldserver.conf')],
        cwd=server, stdin=subprocess.PIPE, stdout=out, stderr=err,
        creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=startup)
    report = dict(pid=process.pid, helper_pid=os.getpid(), executable=str(server / 'worldserver.exe'),
        config=str(server / 'configs/worldserver.conf'), sha256=digest(server / 'worldserver.exe'),
        started_unix=time.time(), normal_configuration=True)
    save(root / 'Reports/Runtime.json', report)
    print('Started normal worldserver', process.pid, flush=True)
    report.update(exit_code=process.wait(), stopped_unix=time.time())
    save(root / 'Reports/Runtime.json', report)
