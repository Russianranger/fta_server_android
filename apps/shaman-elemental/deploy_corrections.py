"""Publish verified corrections and restart the idle server, retaining small recovery records."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import corrections as task
import deploy
import runtime

ORIGINAL_RUN = subprocess.run


def run(*args, **kwargs):
    if 'stdin' not in kwargs and 'input' not in kwargs:
        kwargs['stdin'] = subprocess.DEVNULL
    return ORIGINAL_RUN(*args, **kwargs)


subprocess.run = run
deploy.EVIDENCE = runtime.EVIDENCE = task.EVIDENCE


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def ready():
    plan = read(task.ROOT / 'Prepared.json')
    tests = read(task.ROOT / 'Verification/Receipt.json')
    assert all(tests[k]['passed'] for k in ('dbc', 'area', 'elemental_blast', 'cooldown', 'addon'))
    build = read(task.ROOT / 'Build/Receipt.json')
    inputs = read(task.ROOT / 'Build/Inputs.json')
    assert build['passed'] and build['source_unchanged']
    for p in task.SOURCE:
        assert tests['source_hashes'][p] == inputs[str(task.data.REPO / p)] == deploy.file_hash(task.data.REPO / p)
    assert tests['addon']['addon_sha256'] == deploy.file_hash(task.ADDON)
    for row in plan['rows'] + [plan['sql']] + list(build['products'].values()):
        assert deploy.file_hash(row['path']) == row['sha256'], row['path']
    return plan, build


def copy(source, destination):
    source, destination = Path(source), Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + '.shaman-pending')
    shutil.copyfile(source, temporary)
    assert deploy.file_hash(source) == deploy.file_hash(temporary)
    os.replace(temporary, destination)
    assert deploy.file_hash(source) == deploy.file_hash(destination)
    return dict(path=str(destination), sha256=deploy.file_hash(destination))


def clients():
    plan, _ = ready()
    receipt = dict(archives=[], files=[])
    with task.data.lease('client-archive-write.lock'):
        deploy.guard()
        for root in task.data.CLIENTS:
            row = next(r for r in plan['rows'] if r['side'] == 'client' and r['root'] == str(root))
            with task.data.Archive(root / 'Data/Patch-I.mpq') as archive:
                current = task.data.sha(archive.read(r'DBFilesClient\Spell.dbc'))
            if current != row['sha256']:
                receipt['archives'].append(deploy.archive_install(root,
                    {r'DBFilesClient\Spell.dbc': row['path']}, [row], 'Patch-I.mpq'))
            receipt['files'].append(copy(task.ADDON, root / 'Interface/AddOns/WarcraftXLControl/SpellTooltips.lua'))
            task.data.save(task.EVIDENCE / 'Clients.json', receipt)
    print('All three client archives and tooltip addons published', flush=True)


def servers():
    plan, build = ready()
    with task.data.lease('server-publish.lock'), task.data.lease('server-dbc-write.lock'):
        deploy.guard()
        for row in plan['rows']:
            if row['side'] == 'server':
                assert deploy.file_hash(row['preimage']) in (row['preimage_sha256'], row['sha256'])
        sys.argv = ['runtime.py', 'stop']
        runtime.main()
        files = []
        ids = ','.join(map(str, sorted(task.OWNED)))
        before = task.EVIDENCE / 'Database_Preimage.json'
        if not before.exists():
            task.data.save(before, task.data.query('SELECT * FROM spell_dbc WHERE ID IN (' + ids + ')'))
        task.data.query('START TRANSACTION;\n' + task.SQL.read_text(encoding='utf-8') + '\nCOMMIT;', xml=False)
        for root in task.data.SERVERS:
            row = next(r for r in plan['rows'] if r['side'] == 'server' and r['root'] == str(root))
            files.append(copy(row['path'], root / 'Data/dbc/Spell.dbc'))
            files.append(copy(task.SQL, root / 'Data/data/sql/updates/db_world' / task.SQL.name))
            for product in build['products'].values():
                files.append(copy(product['path'], root / Path(product['path']).name))
            owned = [task.data.REPO / p for p in task.SOURCE]
            owned += list(Path(__file__).parent.glob('*.py')) + [Path(__file__).with_name('README.md')]
            owned += [task.data.REPO / 'apps/shaman-spells/verify_spell_damage.py',
                      task.data.REPO / 'apps/shaman-spells/README.md', task.SQL]
            for source in owned:
                files.append(copy(source, root / 'Source/AzerothCore' / source.relative_to(task.data.REPO)))
            if root != task.data.SERVERS[0]:
                files.append(copy(task.ADDON, root / 'Source/WarcraftXL' /
                    task.ADDON.relative_to(task.data.SERVERS[0] / 'Source/WarcraftXL')))
        for source in list(Path(__file__).parent.glob('*.py')) + [Path(__file__).with_name('README.md')]:
            files.append(copy(source, task.ROOT / source.name))
        files.append(copy(task.SQL, task.ROOT / 'SQL' / task.SQL.name))
        files.append(copy(task.ADDON, task.ROOT / 'Addon/WarcraftXLControl/SpellTooltips.lua'))
        task.data.save(task.EVIDENCE / 'Servers.json', dict(files=files, sql_applied=True))
        # The checked build replaces the old executable. Preserve the stop receipt and explicitly start the new hash.
        command = "$p=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' " \
            "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' " \
            "-WindowStyle Hidden -PassThru; $p.Id"
        result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command],
            check=True, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        task.data.save(task.EVIDENCE / 'Started.json', dict(pid=int(result.stdout.strip()),
            executable=build['products']['exe'], utc=datetime.now(timezone.utc).isoformat()))
        print('New worldserver started; verifying startup next', flush=True)


def readback():
    plan, build = ready()
    for row in plan['rows']:
        if row['side'] == 'server':
            assert deploy.file_hash(row['preimage']) == row['sha256']
        else:
            with task.data.Archive(row['preimage']) as archive:
                assert task.data.sha(archive.read(r'DBFilesClient\Spell.dbc')) == row['sha256']
    for receipt in ('Clients.json', 'Servers.json'):
        for row in read(task.EVIDENCE / receipt)['files']:
            assert deploy.file_hash(row['path']) == row['sha256'], row['path']
    source = next(r for r in plan['rows'] if r['side'] == 'server')
    dbc = task.data.DBC('Spell', Path(source['path']).read_bytes())
    columns = [r['Field'] for r in task.data.query('SHOW COLUMNS FROM spell_dbc')]
    ids = ','.join(map(str, sorted(task.OWNED)))
    rows = task.data.query('SELECT * FROM spell_dbc WHERE ID IN (' + ids + ')')
    assert {int(r['ID']) for r in rows} == task.OWNED
    for row in rows:
        expected = dbc.rows[int(row['ID'])]
        for column, (field, kind, _) in zip(columns, dbc.fields):
            actual = row[column]
            if kind == 'string':
                assert actual == expected[field], (row['ID'], field)
            elif kind == 'float':
                assert abs(float(actual) - expected[field]) <= max(1e-6, abs(expected[field]) * 1e-6)
            else:
                assert int(actual) == expected[field], (row['ID'], field)
    started = read(task.EVIDENCE / 'Started.json')
    processes = deploy.processes()
    assert any(p['ProcessId'] == started['pid'] and p['Name'].lower() == 'worldserver.exe' for p in processes)
    log = (task.data.SERVERS[0] / 'Logs/Server.log').read_text(encoding='utf-8', errors='replace')
    errors = (task.data.SERVERS[0] / 'Logs/Errors.log').read_text(encoding='utf-8', errors='replace')
    assert 'world initialized' in log.lower() and not errors.strip(), 'Inspect current startup logs'
    task.data.save(task.EVIDENCE / 'Readback.json', dict(passed=True, spell_overrides=len(rows),
        dbc_targets=len(plan['rows']), startup_verified=True, pid=started['pid'],
        in_game_verified=False, utc=datetime.now(timezone.utc).isoformat()))
    print('DBC, SQL, binary, source, addon and clean startup readbacks passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['clients', 'servers', 'readback'])
    args = parser.parse_args()
    globals()[args.action]()
