"""Keep the native worldserver console pipe alive after the deployment command exits."""
from datetime import datetime, timezone
import subprocess

from audit import OUT, SERVER, save


def main():
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    stdout_path = OUT / 'Reports' / ('worldserver.' + stamp + '.stdout.log')
    stderr_path = OUT / 'Reports' / ('worldserver.' + stamp + '.stderr.log')
    with stdout_path.open('wb', buffering=0) as stdout, stderr_path.open('wb', buffering=0) as stderr:
        process = subprocess.Popen([str(SERVER / 'worldserver.exe'), '-c', 'configs/worldserver.conf'],
            cwd=SERVER, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
            creationflags=subprocess.CREATE_NO_WINDOW)
        metadata = dict(pid=process.pid, executable=str(SERVER / 'worldserver.exe'),
            started_utc=datetime.now(timezone.utc).isoformat(), stdout=str(stdout_path),
            stderr=str(stderr_path), console_pipe_owner='server_host.py')
        save(OUT / 'Reports/Process.json', metadata)
        metadata['exit_code'] = process.wait()
        metadata['exited_utc'] = datetime.now(timezone.utc).isoformat()
        save(OUT / 'Reports' / ('Process_' + stamp + '_Exited.json'), metadata)


if __name__ == '__main__':
    main()
