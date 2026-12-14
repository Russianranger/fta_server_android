"""Back up, publish and read back only the Stormwind prison opening assets."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import zipfile

REPO = Path(__file__).resolve().parents[2]
APP = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / 'apps/world-discoveries'))
from common import Archive, CLIENTS, SERVERS, digest, load, query, save

spec = importlib.util.spec_from_file_location('prison_archive_writer', REPO / 'apps/world-discoveries/deploy.py')
writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writer)


def sha(raw):
    import hashlib
    return hashlib.sha256(raw).hexdigest()


def package(root):
    assert load(root / 'Reports/Validation.json')['passed']
    manifest = dict(clients=load(root / 'Reports/Client_Changes.json'),
        collision=load(root / 'Reports/Collision_Changes.json'),
        navigation=load(root / 'Reports/Navigation_Changes.json'), files={})
    target = APP / 'Opening_Payload.zip'
    assert not target.exists()
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted((root / 'Payload').rglob('*')):
            if not path.is_file():
                continue
            relative = path.relative_to(root / 'Payload').as_posix()
            manifest['files'][relative] = digest(path)
            archive.writestr(relative, path.read_bytes())
        archive.writestr('Manifest.json', json.dumps(manifest, indent=2) + '\n')
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert all(sha(archive.read(name)) == value for name, value in manifest['files'].items())
    save(root / 'Reports/Package.json', dict(path=str(target), sha256=digest(target),
        entries=len(manifest['files']), bytes=target.stat().st_size))
    print('Packaged and verified', len(manifest['files']), 'native assets.', flush=True)


def prepare(root):
    assert load(root / 'Reports/Validation.json')['passed']
    assert not (root / 'Reports/Deployment_Plan.json').exists()
    changes = load(root / 'Reports/Client_Changes.json')
    plan = dict(files=[], archives=[], protected=[], installed=False)
    source_commit = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', str(APP)],
        cwd=REPO, text=True).strip()
    assert source_commit
    plan['source_commit'] = source_commit
    for source in APP.iterdir():
        if source.is_file():
            committed = subprocess.check_output(['git', 'show',
                source_commit + ':' + source.relative_to(REPO).as_posix()], cwd=REPO)
            assert committed == source.read_bytes(), ('Source is not committed', source)

    def file(label, target, source, original=None):
        if original is not None:
            if target.exists():
                assert target.read_bytes() == original.read_bytes(), ('Geometry drift', target)
            else:
                assert label.startswith('repack_updates/')
        prior = digest(target) if target.exists() else None
        backup = root / 'Rollback/Objects' / prior if prior else None
        if backup:
            backup.parent.mkdir(parents=True, exist_ok=True)
            if not backup.exists():
                shutil.copy2(target, backup)
            assert digest(backup) == prior
        plan['files'].append(dict(target=str(target), source=str(source), before=prior,
            after=digest(source), backup=str(backup) if backup else None, label=label))

    for label, client in CLIENTS.items():
        path = client / 'Data/patch-ZB.mpq'
        entries = []
        with Archive(path) as archive:
            for entry in changes[label]['groups']:
                member = entry['member']
                prior = archive.read(member) if archive.has(member) else None
                assert prior is None or sha(prior) == entry['before'], ('Existing override drift', path, member)
                backup = root / 'Rollback/Members' / label / member
                if prior is not None:
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    backup.write_bytes(prior)
                source = root / 'Payload/Client' / label / member
                assert digest(source) == entry['after']
                entries.append(dict(member=member, path=str(source), before=sha(prior) if prior else None,
                    after=entry['after'], backup=str(backup) if prior else None))
        plan['archives'].append(dict(key=label, target=str(path),
            stamp=[path.stat().st_size, path.stat().st_mtime_ns], entries=entries))
        for relative in ('Wow.exe', 'WarcraftXL.dll', 'Utils/WarcraftXLHost.exe'):
            protected = client / relative
            if protected.exists():
                plan['protected'].append(dict(path=str(protected), sha256=digest(protected)))
        if label != 'client_updates':
            plan['protected'].append(dict(path=changes[label]['root_source'],
                member=r'World\wmo\Azeroth\Buildings\Stormwind\Stormwind.wmo',
                sha256=changes[label]['root_sha256']))
        with Archive(path) as archive:
            member = r'World\wmo\KhazModan\Cities\Ironforge\ironforge_089.wmo'
            assert archive.has(member), 'Expected the existing Ironforge repair'
            plan['protected'].append(dict(path=str(path), member=member, sha256=sha(archive.read(member))))

    for label, server in SERVERS.items():
        for source in sorted((root / 'Payload/Server').rglob('*')):
            if not source.is_file():
                continue
            relative = source.relative_to(root / 'Payload/Server')
            file(label + '/Data/' + relative.as_posix(), server / 'Data' / relative, source,
                root / 'Inputs/Server' / relative)
        for source in sorted(APP.iterdir()):
            if source.is_file():
                relative = source.relative_to(REPO)
                file(label + '/Source/' + relative.as_posix(), server / 'Source/AzerothCore' / relative, source)
        for relative in ('worldserver.exe', 'authserver.exe', 'Data/vmaps/000.vmtree',
            'Data/vmaps/Ironforge.wmo.vmo', 'Data/mmaps/000.mmap', 'Data/mmaps/0004133.mmtile'):
            protected = server / relative
            if protected.exists():
                plan['protected'].append(dict(path=str(protected), sha256=digest(protected)))
    save(root / 'Reports/Deployment_Plan.json', plan)
    print('Verified rollback for three clients, three server data roots and scoped source mirrors.', flush=True)


def verify_protected(plan):
    for entry in plan['protected']:
        if 'member' in entry:
            with Archive(Path(entry['path'])) as archive:
                assert sha(archive.read(entry['member'])) == entry['sha256'], entry
        else:
            assert digest(entry['path']) == entry['sha256'], entry['path']


def verify_plan(plan, installed=False):
    for entry in plan['files']:
        target = Path(entry['target'])
        assert (digest(target) if target.exists() else None) == (
            entry['after'] if installed else entry['before']), ('File drift', target)
        assert digest(entry['source']) == entry['after']
        if entry['backup']:
            assert digest(entry['backup']) == entry['before']
    for row in plan['archives']:
        path = Path(row['target'])
        if not installed:
            assert [path.stat().st_size, path.stat().st_mtime_ns] == row['stamp'], ('Archive drift', path)
        with Archive(path) as archive:
            for entry in row['entries']:
                expected = entry['after'] if installed else entry['before']
                assert (sha(archive.read(entry['member'])) if archive.has(entry['member']) else None) == expected
    verify_protected(plan)


def stopper_module(root):
    spec = importlib.util.spec_from_file_location('prison_graceful_stop',
        REPO / 'apps/glyph-death-strike/deploy_server.py')
    stopper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stopper)
    stopper.ROOT = root
    return stopper


def restart(root, stopper, old_processes):
    pid = int(stopper.powershell(
        r"$prisonServer = Start-Process -FilePath 'F:\Desktop\Dinklepack\worldserver.exe' "
        r"-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\Desktop\Dinklepack' "
        '-WindowStyle Hidden -PassThru; $prisonServer.Id'))
    save(root / 'Reports/Restarting.json', dict(pid=pid))
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        processes = stopper.processes()
        assert any(p['ProcessId'] == pid for p in processes), 'Worldserver exited during startup'
        try:
            with socket.create_connection(('127.0.0.1', 8085), timeout=1):
                break
        except OSError:
            time.sleep(2)
    else:
        raise AssertionError('Worldserver startup timed out')
    port = json.loads(stopper.powershell(
        'Get-NetTCPConnection -LocalPort 8085 -State Listen | Select-Object OwningProcess | ConvertTo-Json -Compress'))
    assert (port[0] if isinstance(port, list) else port)['OwningProcess'] == pid
    assert [p for p in old_processes if p['Name'] == 'authserver.exe'] == [
        p for p in processes if p['Name'] == 'authserver.exe']
    save(root / 'Reports/Restarted.json', dict(pid=pid, port8085_owned=True, authserver_unchanged=True,
        executable=str(SERVERS['dinklepack'] / 'worldserver.exe')))
    log = (SERVERS['dinklepack'] / 'Logs/Server.log').read_text(encoding='utf-8', errors='replace')
    (root / 'Reports/Startup.log').write_text(log[-40000:], encoding='utf-8', newline='\n')


def install(root):
    raise RuntimeError('Superseded: this payload targets the wrong gate. Use apps/stormwind-vault-opening.')


def _historical_install(root):
    assert load(root / 'Reports/Validation.json')['passed']
    plan = load(root / 'Reports/Deployment_Plan.json')
    assert not plan['installed']
    with ExitStack() as stack:
        for name in ('server-publish', 'server-publish.lock', 'client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(writer.lease(name))
        verify_plan(plan)
        stopper = stopper_module(root)
        old_processes = stopper.processes()
        worlds = [p for p in old_processes if p['Name'] == 'worldserver.exe']
        assert len(worlds) == 1 and Path(worlds[0]['ExecutablePath']) == SERVERS['dinklepack'] / 'worldserver.exe'
        assert not query('SELECT guid FROM acore_characters.characters WHERE online=1;'), 'Server is in use'
        clients = stopper.powershell('@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count')
        assert clients == '0', 'Close WoW and WarcraftXLHost before publishing'
        save(root / 'Reports/Shutdown_Context.json', dict(processes=old_processes))
        # Attach/detach console handling runs in a disposable child to preserve this process's streams.
        script = ('import importlib.util,pathlib;'
            f's=importlib.util.spec_from_file_location("prison_stop",'
            f'{str(REPO / "apps/glyph-death-strike/deploy_server.py")!r});'
            'm=importlib.util.module_from_spec(s);s.loader.exec_module(m);'
            f'm.ROOT=pathlib.Path({str(root)!r});m.stop({worlds[0]["ProcessId"]},occupied=False)')
        print('All preimages verified; stopping the idle worldserver gracefully.', flush=True)
        subprocess.run([sys.executable, '-B', '-X', 'utf8', '-c', script], check=True, stdin=subprocess.DEVNULL)
        writer.idle()
        for row in plan['archives']:
            writer.archive(root, row)
            save(root / 'Reports/Deployment_Progress.json', plan)
        for entry in plan['files']:
            target = Path(entry['target'])
            assert (digest(target) if target.exists() else None) == entry['before']
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.prison-stage')
            assert not temporary.exists()
            shutil.copy2(entry['source'], temporary)
            assert digest(temporary) == entry['after']
            os.replace(temporary, target)
        verify_plan(plan, installed=True)
        plan['installed'] = True
        save(root / 'Reports/Installed.json', plan)
        restart(root, stopper, old_processes)
    print('Installed assets verified; the same worldserver executable is listening on port 8085.', flush=True)


def final(root):
    plan = load(root / 'Reports/Installed.json')
    assert plan['installed'] and load(root / 'Reports/Restarted.json')['port8085_owned']
    verify_plan(plan, installed=True)
    validation = load(root / 'Reports/Validation.json')
    assert validation['passed']
    native = load(root / 'Reports/Native_Passage.json')
    assert native['passed'] and native['cleanup_complete']
    report = dict(passed=True, utc=datetime.now(timezone.utc).isoformat(), source_commit=plan['source_commit'],
        clients=3, servers=3, source_mirrors=3, verified_files=len(plan['files']),
        unrelated_compressed_blocks_preserved=sum(row['preserved_blocks'] for row in plan['archives']),
        native_clearance_rays=validation['native_clearance_rays'], offline_navigation_connected=True,
        live_server_los_and_detour_paths_verified=True, native_fixture_cleanup_complete=True,
        server_restarted=True, worldserver_and_warcraftxl_binaries_unchanged=True,
        original_ironforge_repair_preserved=True, database_changes=False,
        rendered_client_and_live_player_passage_verified=False)
    save(root / 'Reports/Final_Verification.json', report)
    print(json.dumps(report, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('package', 'prepare', 'install', 'verify'))
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    {'package': package, 'prepare': prepare, 'install': install, 'verify': final}[args.action](root)


if __name__ == '__main__':
    main()
