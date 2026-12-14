"""Install only the approved Mage glyph build, two DBC edits and their source files."""
from contextlib import ExitStack
from pathlib import Path
import os
import shutil
import socket
import time

from glyph_common import Archive, CLIENTS, REPO, ROOT, SERVERS, SOURCES, digest, load, module, query, save, sha


def main():
    assert not (ROOT / 'Reports/Installed.json').exists(), 'Inspect the existing installation receipt first'
    plan = load(ROOT / 'Plan.json')
    build = load(ROOT / 'Build/Receipt.json')
    assert build['passed'] and build['source_unchanged']
    for item in load(build['inputs'])['files']:
        assert digest(item['path']) == item['sha256'], ('Build input changed', item['path'])
    assert not query('SELECT ID FROM spell_dbc WHERE ID IN (56368,56369,64199)')
    publisher = module('mage_glyph_archive_publisher', 'apps/world-discoveries/deploy.py')
    server = module('mage_glyph_server_publisher', 'apps/glyph-death-strike/deploy_server.py')
    server.ROOT = ROOT
    files = list(plan['files'])
    protected = []

    def stage(target, raw):
        prior = digest(target) if target.exists() else None
        backup = ROOT / 'Rollback/Objects' / prior if prior else None
        if backup:
            backup.parent.mkdir(parents=True, exist_ok=True)
            if not backup.exists():
                shutil.copy2(target, backup)
            assert digest(backup) == prior
        staged = ROOT / 'Payload/Delivery' / str(len(files))
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        files.append(dict(target=str(target), before=prior, after=sha(raw), staged=str(staged),
                          backup=str(backup) if backup else None))

    with ExitStack() as stack:
        for name in ('server-publish', 'server-publish.lock', 'server-dbc-write', 'server-dbc-write.lock',
                     'client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(publisher.lease(name))
        before_processes = server.processes()
        world = [p for p in before_processes if p['Name'] == 'worldserver.exe']
        assert len(world) <= 1
        if world:
            assert Path(world[0]['ExecutablePath']) == SERVERS['dinklepack'] / 'worldserver.exe'
        client_count = server.powershell(
            "@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count")
        assert client_count == '0', 'Client archives are in use'
        assert not query("SELECT id FROM acore_auth.account WHERE username IN "
                         "('CLASSFIX420261012','CLASSFIX820261012')"), 'Native fixture still active'
        online = int(query('SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online=1')[0]['n'])

        for root in SERVERS.values():
            for path in [root / 'authserver.exe', *list((root / 'configs').rglob('*.conf')),
                         *list((root / 'Data/dbc').glob('*.dbc'))]:
                if path.exists() and path.name != 'Spell.dbc':
                    protected.append(dict(path=str(path), sha256=digest(path)))
            for suffix, product in build['products'].items():
                assert digest(product['path']) == product['sha256']
                stage(root / ('worldserver.' + suffix), Path(product['path']).read_bytes())
            mirror = root / 'Source/AzerothCore'
            for relative in SOURCES:
                target = mirror / relative
                raw = (REPO / relative).read_bytes()
                if target.exists():
                    assert target.read_bytes() in ((ROOT / 'Before/Source' / relative).read_bytes(), raw), \
                        ('Source mirror drift', target)
                stage(target, raw)
            for source in sorted((REPO / 'apps/glyph-mage-repairs').iterdir()):
                if source.is_file():
                    target = mirror / source.relative_to(REPO)
                    assert not target.exists() or target.read_bytes() == source.read_bytes(), target
                    stage(target, source.read_bytes())
        for root in CLIENTS.values():
            for relative in ('Wow.exe', 'Utils/WarcraftXL/WarcraftXL.dll', 'WTF/Config.wtf'):
                path = root / relative
                if path.exists():
                    protected.append(dict(path=str(path), sha256=digest(path)))
        for row in plan['archives']:
            path = Path(row['target'])
            assert [path.stat().st_size, path.stat().st_mtime_ns] == row['stamp'], ('Archive drift', path)
            publisher.exclusive(path)
            with Archive(path) as archive:
                for entry in row['entries']:
                    assert sha(archive.read(entry['member'])) == entry['before']
                    assert digest(entry['backup']) == entry['before']
        for entry in files:
            path = Path(entry['target'])
            assert (digest(path) if path.exists() else None) == entry['before'], ('Destination drift', path)
            assert digest(entry['staged']) == entry['after']
            if entry['backup']:
                assert digest(entry['backup']) == entry['before']
        save(ROOT / 'Rollback/Delivery.json', dict(files=files, archives=plan['archives'], protected=protected,
                                                  processes=before_processes, build=build))
        print('All rollback preimages and destination hashes verified', flush=True)
        if world:
            server.stop(world[0]['ProcessId'], occupied=online > 0)
        publisher.idle()
        for row in plan['archives']:
            publisher.archive(ROOT, row)
            save(ROOT / 'Reports/Archive_Progress.json', plan['archives'])
        for entry in files:
            target = Path(entry['target'])
            assert (digest(target) if target.exists() else None) == entry['before'], target
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.glyph-stage')
            assert not temporary.exists(), temporary
            shutil.copy2(entry['staged'], temporary)
            assert digest(temporary) == entry['after']
            os.replace(temporary, target)
            assert digest(target) == entry['after']
        for entry in protected:
            assert digest(entry['path']) == entry['sha256'], entry['path']
        report = dict(installed=True, runtime_ready=False, files=files, archives=plan['archives'],
                      protected=protected, protected_exact=True, build=build)
        save(ROOT / 'Reports/Installed.json', report)
        pid = int(server.powershell(
            r"$glyphProcess = Start-Process -FilePath 'F:\Desktop\Dinklepack\worldserver.exe' "
            r"-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\Desktop\Dinklepack' "
            "-WindowStyle Hidden -PassThru; $glyphProcess.Id"))
        report['pid'] = pid
        save(ROOT / 'Reports/Installed.json', report)
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            current = server.processes()
            assert any(p['ProcessId'] == pid for p in current), 'Worldserver exited during startup'
            try:
                with socket.create_connection(('127.0.0.1', 8085), timeout=1):
                    break
            except OSError:
                time.sleep(2)
        else:
            raise AssertionError('Worldserver readiness timed out')
        import json
        port = json.loads(server.powershell('Get-NetTCPConnection -LocalPort 8085 -State Listen | '
                                           'Select-Object OwningProcess | ConvertTo-Json -Compress'))
        assert (port[0] if isinstance(port, list) else port)['OwningProcess'] == pid
        assert [p for p in current if p['Name'] == 'authserver.exe'] == \
            [p for p in before_processes if p['Name'] == 'authserver.exe']
        report.update(runtime_ready=True, port8085_owned=True, authserver_unchanged=True)
        save(ROOT / 'Reports/Installed.json', report)
        log = (SERVERS['dinklepack'] / 'Logs/Server.log').read_text(encoding='utf-8', errors='replace')[-40000:]
        (ROOT / 'Reports/Startup.log').write_text(log, encoding='utf-8', newline='\n')
        print('PASS: three clients, three servers and two editor DBCs installed; running PID', pid, flush=True)


if __name__ == '__main__':
    main()
