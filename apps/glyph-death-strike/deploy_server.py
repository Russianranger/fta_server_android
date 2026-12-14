"""Deliver the authorized glyph build with external preimages and a graceful restart."""
from contextlib import ExitStack
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Glyph_Death_Strike_20261017')
sys.path[:0] = [str(REPO/'apps/dk-tier6'), r'G:\WoW Stuff\Tools-master\SpellVisualAuthoring']
from prepare_delivery import lease, SERVERS
from native_io import query


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def save(name, data):
    path = ROOT/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8', newline='\n')


def powershell(code):
    return subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', code], text=True).strip()


def processes():
    raw = powershell("Get-CimInstance Win32_Process | Where-Object { $_.Name -in "
                     "@('worldserver.exe','authserver.exe') } | "
                     "Select-Object Name,ProcessId,ExecutablePath | ConvertTo-Json -Compress")
    value = json.loads(raw)
    return value if isinstance(value, list) else [value]


def stop(pid, occupied=False):
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [c.c_uint32, c.c_int, c.c_uint32]
    kernel.OpenProcess.restype = c.c_void_p
    kernel.WaitForSingleObject.argtypes = [c.c_void_p, c.c_uint32]
    kernel.WaitForSingleObject.restype = c.c_uint32
    kernel.CloseHandle.argtypes = [c.c_void_p]
    handle = kernel.OpenProcess(0x00100000, False, pid)
    assert handle, c.get_last_error()
    if occupied:
        # The user authorized the restart. Use the normal visible countdown for active players.
        sys.path.insert(0,str(REPO/'apps/lightforged-warframe'))
        import class_native_validation as fixture
        fixture.ROOT = ROOT
        fixture.REPORT = dict(tests=[],cleanup=[],mode_name='Deployment_Shutdown')
        with fixture.fixture(1,6,'Glyphnotice') as (client,guid,spawn):
            client.command('.server shutdown 60')
        assert fixture.REPORT['cleanup'] and all(row['complete'] for row in fixture.REPORT['cleanup'])
        save('Reports/Shutdown_Fixture.json',fixture.REPORT)
        print('Normal 60-second shutdown countdown sent; temporary session cleaned up',flush=True)
    else:
        kernel.FreeConsole()
        assert kernel.SetConsoleCtrlHandler(None, True), c.get_last_error()
        assert kernel.AttachConsole(pid), c.get_last_error()
        try:
            ids = (c.c_uint32*64)()
            count = kernel.GetConsoleProcessList(ids, 64)
            assert 0 < count <= 64 and set(ids[:count]) <= {pid, os.getpid()}, 'Shared console'
            assert kernel.GenerateConsoleCtrlEvent(0, 0), c.get_last_error()
            time.sleep(2)
        finally:
            kernel.FreeConsole()
    deadline = time.monotonic()+100
    while kernel.WaitForSingleObject(handle, 3000) == 0x102:
        assert time.monotonic() < deadline, 'Graceful shutdown timed out; no force kill attempted'
    kernel.CloseHandle(handle)
    log = (SERVERS['dinklepack']/'Logs/Server.log').read_text(encoding='utf-8', errors='replace')[-15000:]
    assert "All connections on DatabasePool 'acore_world' closed." in log
    (ROOT/'Reports/Shutdown.log').write_text(log, encoding='utf-8', newline='\n')


def main():
    receipt = json.loads((ROOT/'Build/Receipt.json').read_text())
    before_test = json.loads((ROOT/'Reports/Native_Combat_before.json').read_text())
    assert receipt['passed'] and before_test['passed'] and before_test['cleanup_complete']
    source = REPO/'src/server/game/Spells/SpellEffects.cpp'
    # The complete build input manifest is retained; this production file must still match its commit.
    commit_source = subprocess.check_output(['git','show',receipt['source_head']+':src/server/game/Spells/SpellEffects.cpp'], cwd=REPO)
    assert source.read_bytes() == commit_source
    old = subprocess.check_output(['git','show',receipt['source_head']+'^:src/server/game/Spells/SpellEffects.cpp'], cwd=REPO).decode()
    new = source.read_text(encoding='utf-8')
    old_lines, new_lines = old.splitlines(True), new.splitlines(True)
    import difflib
    changes = [op for op in difflib.SequenceMatcher(None, old_lines, new_lines).get_opcodes() if op[0] != 'equal']
    assert len(changes) == 1
    _, i, j, x, y = changes[0]
    before, after = ''.join(old_lines[i:j]), ''.join(new_lines[x:y])
    files, protected = [], []
    with ExitStack() as stack:
        for name in ('server-publish','server-publish.lock'):
            stack.enter_context(lease(name))
        procs = processes()
        world = [p for p in procs if p['Name'] == 'worldserver.exe']
        assert len(world) == 1 and Path(world[0]['ExecutablePath']) == SERVERS['dinklepack']/'worldserver.exe'
        occupied = int(query('SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online=1')[0]['n'])
        assert int(query("SELECT COUNT(*) AS n FROM acore_auth.account WHERE username='RNDBOTCLASSFIX620261012'")[0]['n']) == 0
        for label, root in SERVERS.items():
            for path in [root/'authserver.exe', *list((root/'configs').rglob('*.conf')), *list((root/'Data/dbc').glob('*.dbc'))]:
                if path.exists():
                    protected.append(dict(path=str(path),sha256=digest(path)))
            for suffix, product in receipt['products'].items():
                candidate = Path(product['path'])
                assert digest(candidate) == product['sha256']
                target = root/('worldserver.'+suffix)
                files.append((target,candidate.read_bytes()))
            mirror = root/'Source/AzerothCore'
            target = mirror/source.relative_to(REPO)
            text = target.read_text(encoding='utf-8')
            assert text.count(before) == 1 and after not in text, ('Mirror drift', target)
            updated = text.replace(before, after, 1).encode('utf-8')
            files.append((target,updated))
            for app in sorted((REPO/'apps/glyph-death-strike').glob('*')):
                if not app.is_file():
                    continue
                target = mirror/app.relative_to(REPO)
                if target.exists():
                    assert target.read_bytes() == app.read_bytes(), ('New app path already modified',target)
                files.append((target,app.read_bytes()))
        plan = []
        for index,(target,raw) in enumerate(files):
            prior = digest(target) if target.exists() else None
            backup = ROOT/'Rollback/Objects'/prior if prior else None
            if backup and not backup.exists():
                backup.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(target,backup)
            if backup:
                assert digest(backup) == prior
            staged = ROOT/'Payload'/str(index)
            staged.parent.mkdir(parents=True,exist_ok=True)
            staged.write_bytes(raw)
            plan.append(dict(path=str(target),before=prior,after=digest(staged),backup=str(backup) if backup else None,staged=str(staged)))
        save('Rollback/Plan.json',dict(files=plan,protected=protected,processes=procs,build=receipt))
        print('Rollback verified for',len(plan),'files; stopping worldserver gracefully',flush=True)
        stop(world[0]['ProcessId'],occupied=occupied>0)
        for entry in plan:
            target = Path(entry['path'])
            assert (digest(target) if target.exists() else None) == entry['before'], ('Destination drift', target)
            target.parent.mkdir(parents=True,exist_ok=True)
            # Stage alongside the target, then replace atomically on its own volume.
            temporary = target.with_name(target.name+'.glyph-stage')
            assert not temporary.exists()
            shutil.copy2(entry['staged'],temporary)
            assert digest(temporary) == entry['after']
            os.replace(temporary,target)
            assert digest(target) == entry['after']
        for entry in protected:
            assert digest(entry['path']) == entry['sha256'], entry['path']
        print('All three server binaries and scoped source mirrors verified; restarting',flush=True)
        pid = int(powershell(r"$glyphProcess = Start-Process -FilePath 'F:\Desktop\Dinklepack\worldserver.exe' "
              r"-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\Desktop\Dinklepack' "
              "-WindowStyle Hidden -PassThru; $glyphProcess.Id"))
        save('Reports/Installed.json',dict(installed=True,runtime_ready=False,pid=pid,files=plan,
             protected_files=len(protected),protected_exact=True,source_commit=receipt['source_head']))
    deadline = time.monotonic()+180
    while time.monotonic()<deadline:
        current = processes()
        assert any(p['ProcessId']==pid for p in current), 'Worldserver exited during startup'
        try:
            with socket.create_connection(('127.0.0.1',8085),timeout=1):
                break
        except OSError:
            time.sleep(2)
    else:
        raise AssertionError('Worldserver readiness timed out')
    ports = powershell("Get-NetTCPConnection -LocalPort 8085 -State Listen | Select-Object OwningProcess | ConvertTo-Json -Compress")
    port = json.loads(ports)
    assert (port[0] if isinstance(port,list) else port)['OwningProcess'] == pid
    assert [p for p in current if p['Name']=='authserver.exe'] == [p for p in procs if p['Name']=='authserver.exe']
    running = next(p for p in current if p['ProcessId']==pid)
    assert Path(running['ExecutablePath']) == SERVERS['dinklepack']/'worldserver.exe'
    report = json.loads((ROOT/'Reports/Installed.json').read_text())
    report.update(runtime_ready=True,process=running,port8085_owned=True,authserver_unchanged=True)
    save('Reports/Installed.json',report)
    log = (SERVERS['dinklepack']/'Logs/Server.log').read_text(encoding='utf-8',errors='replace')[-30000:]
    (ROOT/'Reports/Startup.log').write_text(log,encoding='utf-8',newline='\n')
    print('PASS: server running as',pid,'on port 8085; authserver preserved',flush=True)


if __name__ == '__main__':
    main()
