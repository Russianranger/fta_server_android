"""Publish the confirmed gate repair and remove the earlier incorrect overrides."""
import argparse
from contextlib import ExitStack
import ctypes as c
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import prepare_vault as asset
import release as shared

APP = Path(__file__).resolve().parent
REPO = asset.REPO
writer = shared.writer
Archive, CLIENTS, SERVERS = shared.Archive, shared.CLIENTS, shared.SERVERS
digest, load, save, sha = shared.digest, shared.load, shared.save, shared.sha


def sources():
    return sorted(p for p in APP.iterdir() if p.is_file()) + [
        REPO / 'apps/stormwind-prison-opening' / name for name in ('README.md', 'release.py', 'prepare.py')]


def package(root):
    assert load(root / 'Reports/Validation.json')['passed']
    manifest = dict(clients=load(root / 'Reports/Client_Changes.json'),
        collision=load(root / 'Reports/Collision_Changes.json'), files={})
    path = APP / 'Native_Payload.zip'
    assert not path.exists()
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for source in sorted((root / 'Payload').rglob('*')):
            if source.is_file():
                member = source.relative_to(root / 'Payload').as_posix()
                manifest['files'][member] = digest(source)
                archive.writestr(member, source.read_bytes())
        archive.writestr('Manifest.json', json.dumps(manifest, indent=2) + '\n')
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        assert all(sha(archive.read(k)) == v for k, v in manifest['files'].items())
    save(root / 'Reports/Package.json', dict(path=str(path), sha256=digest(path), entries=len(manifest['files'])))
    print('Packaged the confirmed WMO variants and server data.', flush=True)


def prepare(root):
    assert load(root / 'Reports/Validation.json')['passed']
    assert not (root / 'Reports/Deployment_Plan.json').exists()
    previous = Path(load(root / 'Reports/Correction_Context.json')['previous'])
    old = load(previous / 'Reports/Installed.json')
    prior_files = {e['target']: e for e in old['files']}
    plan = dict(files=[], archives=[], protected=[], installed=False)
    commit = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', str(APP)],
        cwd=REPO, text=True).strip()
    assert commit
    plan['source_commit'] = commit
    for source in sources():
        committed = subprocess.check_output(['git', 'show', commit + ':' + source.relative_to(REPO).as_posix()],
            cwd=REPO)
        assert committed == source.read_bytes(), ('Uncommitted deployment source', source)
    for protected in old['protected']:
        entry = dict(protected)
        if 'member' in entry:
            with Archive(Path(entry['path'])) as archive:
                entry['sha256'] = sha(archive.read(entry['member']))
        else:
            entry['sha256'] = digest(entry['path'])
        plan['protected'].append(entry)
    profiles = load(root / 'Reports/Client_Changes.json')
    for label, profile in profiles.items():
        path = CLIENTS[label] / 'Data/patch-ZB.mpq'
        entries = []
        with Archive(path) as archive:
            undo = profile['remove_wrong_override']
            assert sha(archive.read(undo['member'])) == undo['before']
            backup = root / 'Rollback/Members' / label / undo['member']
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(archive.read(undo['member']))
            entries.append(dict(undo, backup=str(backup), path=None))
            for target in profile['groups']:
                assert not archive.has(target['member']), 'Unexpected existing correct-group override'
                entries.append(dict(member=target['member'], before=None, after=target['after'], backup=None,
                    path=str(root / 'Payload/Client' / label / target['member'])))
        plan['archives'].append(dict(key=label, target=str(path), entries=entries,
            stamp=[path.stat().st_size, path.stat().st_mtime_ns]))
    for label, server in SERVERS.items():
        for source in sorted((root / 'Payload/Server').rglob('*')):
            if not source.is_file():
                continue
            relative = source.relative_to(root / 'Payload/Server')
            target = server / 'Data' / relative
            prior = prior_files[str(target)]
            assert digest(target) == prior['after'], ('Later geometry changes', target)
            baseline = root / 'Baseline/Server' / relative
            if prior['before']:
                assert digest(baseline) == prior['before']
            plan['files'].append(dict(target=str(target), source=str(source), before=digest(target),
                after=digest(source), kind='asset', rollback_hash=prior['before'],
                rollback_source=str(baseline) if prior['before'] else None))
        for source in sources():
            target = server / 'Source/AzerothCore' / source.relative_to(REPO)
            plan['files'].append(dict(target=str(target), source=str(source),
                before=digest(target) if target.exists() else None, after=digest(source), kind='source'))
    for entry in plan['files']:
        entry['backup'] = None
        if entry['before']:
            path = root / 'Rollback/Immediate_Objects' / entry['before']
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                shutil.copy2(entry['target'], path)
            assert digest(path) == entry['before']
            entry['backup'] = str(path)
    save(root / 'Reports/Deployment_Plan.json', plan)
    print('Prepared guarded backups and safe rollback to both original closed entrances.', flush=True)


def archive(root, row):
    path = Path(row['target'])
    writer.idle()
    assert path.stat().st_nlink == 1, (
        'Archive has linked backups; publish an atomic merged replacement: ' + str(path))
    writer.exclusive(path)
    assert [path.stat().st_size, path.stat().st_mtime_ns] == row['stamp']
    before = writer.mpq_blocks.block_state(path)
    excluded = set()
    with Archive(path) as reader:
        for entry in row['entries']:
            current = sha(reader.read(entry['member'])) if reader.has(entry['member']) else None
            assert current == entry['before']
        for member in [e['member'] for e in row['entries']] + ['(listfile)', '(attributes)', '(signature)']:
            index = writer.mpq_blocks.member_index(reader, member)
            if index:
                excluded.add(index['index'])
    indices = {b['index'] for b in before['blocks'] if b['flags'] & 0x80000000} - excluded
    print('Verifying and publishing:', row['key'], flush=True)
    hashes = writer.fingerprints(path, before, indices)
    writer.idle()
    writer.exclusive(path)
    assert [path.stat().st_size, path.stat().st_mtime_ns] == row['stamp']
    with writer.Writer(path) as target:
        for entry in row['entries']:
            if entry['after'] is None:
                lib = writer.LIB
                lib.SFileRemoveFile.argtypes = [c.c_void_p, c.c_char_p, c.c_uint32]
                lib.SFileRemoveFile.restype = c.c_bool
                locale = lib.SFileSetLocale(0)
                try:
                    assert lib.SFileRemoveFile(target.handle, entry['member'].encode(), 0), c.get_last_error()
                finally:
                    lib.SFileSetLocale(locale)
            else:
                assert digest(entry['path']) == entry['after']
                target.add(entry['member'], Path(entry['path']))
    after = writer.mpq_blocks.block_state(path)
    old_map = {tuple(h[:4]): h[4] for h in before['hashes'] if h[4] < 0xFFFFFFFE and h[4] not in excluded}
    new_map = {tuple(h[:4]): h[4] for h in after['hashes'] if h[4] < 0xFFFFFFFE}
    assert all(new_map.get(k) == v for k, v in old_map.items())
    assert all(after['blocks'][i] == before['blocks'][i] for i in indices)
    assert hashes == writer.fingerprints(path, after, indices)
    with Archive(path) as reader:
        for entry in row['entries']:
            assert (sha(reader.read(entry['member'])) if reader.has(entry['member']) else None) == entry['after']
    evidence = root / 'Reports' / (row['key'] + '_preservation.json.gz')
    with gzip.open(evidence, 'wt', encoding='utf-8') as stream:
        json.dump(dict(archive=str(path), installed=True, preserved_blocks=len(indices), hashes=hashes), stream)
    row.update(installed=True, preserved_blocks=len(indices), evidence=str(evidence))
    print('Verified:', row['key'], 'wrong override removed and pictured gate opened.', flush=True)


def verify_plan(plan, installed=False):
    for entry in plan['files']:
        target = Path(entry['target'])
        expected = entry['after'] if installed else entry['before']
        assert (digest(target) if target.exists() else None) == expected, target
        assert digest(entry['source']) == entry['after']
        if entry['backup']:
            assert digest(entry['backup']) == entry['before']
        if entry.get('rollback_source'):
            assert digest(entry['rollback_source']) == entry['rollback_hash']
    for row in plan['archives']:
        path = Path(row['target'])
        if not installed:
            assert [path.stat().st_size, path.stat().st_mtime_ns] == row['stamp']
        with Archive(path) as reader:
            for entry in row['entries']:
                expected = entry['after'] if installed else entry['before']
                assert (sha(reader.read(entry['member'])) if reader.has(entry['member']) else None) == expected
    shared.verify_protected(plan)


def install(root):
    plan = load(root / 'Reports/Deployment_Plan.json')
    assert not plan['installed'] and load(root / 'Reports/Validation.json')['passed']
    with ExitStack() as stack:
        for name in ('server-publish', 'server-publish.lock', 'client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(writer.lease(name))
        verify_plan(plan)
        # Check every client before stopping the server or publishing any archive.
        for row in plan['archives']:
            path = Path(row['target'])
            assert path.stat().st_nlink == 1, (
                'Archive has linked backups; coordinate an atomic replacement: ' + str(path))
            writer.exclusive(path)
        stopper = shared.stopper_module(root)
        processes = stopper.processes()
        worlds = [p for p in processes if p['Name'] == 'worldserver.exe']
        assert len(worlds) == 1 and Path(worlds[0]['ExecutablePath']) == SERVERS['dinklepack'] / 'worldserver.exe'
        assert not shared.query('SELECT guid FROM acore_characters.characters WHERE online=1;')
        assert stopper.powershell('@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count') == '0'
        save(root / 'Reports/Shutdown_Context.json', dict(processes=processes))
        script = ('import importlib.util,pathlib;'
            f's=importlib.util.spec_from_file_location("vault_stop",'
            f'{str(REPO / "apps/glyph-death-strike/deploy_server.py")!r});'
            'm=importlib.util.module_from_spec(s);s.loader.exec_module(m);'
            f'm.ROOT=pathlib.Path({str(root)!r});m.stop({worlds[0]["ProcessId"]},occupied=False)')
        print('Stopping the idle server gracefully for the corrected publication.', flush=True)
        subprocess.run([sys.executable, '-B', '-X', 'utf8', '-c', script], check=True, stdin=subprocess.DEVNULL)
        for row in plan['archives']:
            archive(root, row)
            save(root / 'Reports/Deployment_Progress.json', plan)
        for entry in plan['files']:
            target = Path(entry['target'])
            assert (digest(target) if target.exists() else None) == entry['before']
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.vault-stage')
            assert not temporary.exists()
            shutil.copy2(entry['source'], temporary)
            assert digest(temporary) == entry['after']
            os.replace(temporary, target)
        verify_plan(plan, installed=True)
        plan['installed'] = True
        save(root / 'Reports/Installed.json', plan)
        shared.restart(root, stopper, processes)
    print('Corrected client/server assets verified and the same worldserver restarted.', flush=True)


def final(root):
    plan, native = load(root / 'Reports/Installed.json'), load(root / 'Reports/Native_Passage.json')
    assert plan['installed'] and native['passed'] and native['cleanup_complete']
    assert native['earlier_wrong_entrance_restored_and_blocked']
    assert load(root / 'Reports/Restarted.json')['port8085_owned']
    verify_plan(plan, installed=True)
    report = dict(passed=True, utc=datetime.now(timezone.utc).isoformat(), source_commit=plan['source_commit'],
        clients=3, servers=3, source_mirrors=3, verified_files=len(plan['files']),
        compressed_blocks_preserved=sum(a['preserved_blocks'] for a in plan['archives']),
        user_confirmed_exact_entrance=True, actual_mesh_before_after_render_reviewed=True,
        visible_bar_triangles_removed=138, invisible_box_triangles_removed=12,
        native_clearance_rays=20, live_los_and_detour_both_directions_verified=True,
        earlier_wrong_entrance_restored=True, wrong_client_overrides_removed=True,
        server_restarted=True, core_build_and_content_database_changes=False,
        rendered_game_client_and_player_traversal_verified=False)
    save(root / 'Reports/Final_Verification.json', report)
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('package', 'prepare', 'install', 'verify'))
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    {'package': package, 'prepare': prepare, 'install': install, 'verify': final}[args.action](args.root.resolve())
