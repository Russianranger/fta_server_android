"""Prepare semantic per-destination merges, then install under the shared archive leases."""
import argparse
from contextlib import contextmanager, ExitStack
import ctypes as c
import gzip
import hashlib
import json
import msvcrt
from pathlib import Path
import re
import shutil
import subprocess

from common import Archive, CLIENTS, DBC, LIB, REPO, SERVERS, digest, load, query, save, semantic_merge
from scourge_strike import MIGRATION as SCOURGE_MIGRATION, patch
import mpq_blocks

BIN = Path(r'C:\AzerothCore\Burning_Legacy_Bins\bin\Release')
EDITOR = Path(r'G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor')


@contextmanager
def lease(name):
    path = Path(r'G:\Codex_AtomicDeployment') / name
    path.parent.mkdir(exist_ok=True)
    with path.open('a+b') as stream:
        if path.stat().st_size == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def idle():
    command = "@(Get-Process Wow,WarcraftXLHost,worldserver -ErrorAction SilentlyContinue).Count"
    result = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', command], text=True)
    assert result.strip() == '0', 'Close WoW, WarcraftXLHost and worldserver before deployment'


def exclusive(path):
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [c.c_wchar_p, c.c_uint32, c.c_uint32, c.c_void_p,
                                  c.c_uint32, c.c_uint32, c.c_void_p]
    kernel.CreateFileW.restype = c.c_void_p
    kernel.CloseHandle.argtypes = [c.c_void_p]
    handle = kernel.CreateFileW(str(path), 0xC0010000, 0, None, 3, 0x80, None)
    if handle == c.c_void_p(-1).value:
        raise OSError(c.get_last_error(), 'Archive is open: ' + str(path))
    kernel.CloseHandle(handle)


class Writer(Archive):
    def __init__(self, path):
        allowed = {client / 'Data' / name for client in CLIENTS.values()
                   for name in ('patch-ZB.mpq', 'Patch-I.mpq')}
        assert path in allowed
        self.handle = c.c_void_p()
        if not LIB.SFileOpenArchive(str(path), 0, 0, c.byref(self.handle)):
            raise OSError(c.get_last_error(), str(path))

    def add(self, member, path):
        previous = LIB.SFileSetLocale(0)
        try:
            super().add(member, path)
        finally:
            LIB.SFileSetLocale(previous)


def fingerprints(path, state, indices):
    result = {}
    with path.open('rb') as stream:
        for row in sorted((v for v in state['blocks'] if v['index'] in indices), key=lambda v: v['offset']):
            stream.seek(row['offset'])
            remaining, value = row['compressed'], hashlib.sha256()
            while remaining:
                data = stream.read(min(remaining, 8 * 1024 * 1024))
                assert data
                value.update(data)
                remaining -= len(data)
            result[row['index']] = value.hexdigest()
    return result


def merged(name, raw, additions):
    result, proof = semantic_merge(name, raw, additions[name])
    if name == 'Spell':
        result, changes = patch(result)
        proof['tooltip_ranks'] = [v['id'] for v in changes]
    return result, proof


def prepare(root):
    assert not (root / 'Reports/Deployment_Plan.json').exists(), 'A plan already exists'
    additions = load(root / 'Payload/DBC_Additions.json')
    plan = dict(archives=[], files=[], protected=[], installed=False)

    def file(label, target, output):
        staged = root / 'Staged' / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(output)
        backup = root / 'Rollback/Files' / label
        before = None
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            before = digest(backup)
        plan['files'].append(dict(target=str(target), staged=str(staged), backup=str(backup),
                                  before=before, after=digest(staged)))

    for key, client in CLIENTS.items():
        for archive_name in ('patch-ZB.mpq', 'Patch-I.mpq'):
            path = client / 'Data' / archive_name
            entries = []
            with Archive(path) as archive:
                if archive_name.lower() == 'patch-zb.mpq':
                    for source in sorted((root / 'Payload/Client/World').rglob('*')):
                        if source.is_file():
                            member = str(source.relative_to(root / 'Payload/Client')).replace('/', '\\')
                            assert not archive.has(member), ('Asset collision', path, member)
                            entries.append(dict(member=member, path=str(source), before=None, after=digest(source)))
                else:
                    for name in additions:
                        member = 'DBFilesClient\\' + name + '.dbc'
                        raw = archive.read(member)
                        output, proof = merged(name, raw, additions)
                        backup = root / 'Rollback/ArchiveMembers' / key / (name + '.dbc')
                        backup.parent.mkdir(parents=True, exist_ok=True)
                        backup.write_bytes(raw)
                        staged = root / 'Staged/Archives' / key / (name + '.dbc')
                        staged.parent.mkdir(parents=True, exist_ok=True)
                        staged.write_bytes(output)
                        entries.append(dict(member=member, path=str(staged), backup=str(backup),
                                            before=digest(backup), after=digest(staged), proof=proof))
            plan['archives'].append(dict(key=key, target=str(path),
                stamp=[path.stat().st_size, path.stat().st_mtime_ns], entries=entries))
        csv = client / 'Utils/WarcraftXL/FileDataID.csv'
        original = csv.read_bytes()
        append = (root / 'Payload/Client/WorldDiscoveries_Level1_20_FileDataID_append.csv').read_bytes()
        old_rows = [line.split(';', 1) for line in original.decode('utf-8-sig').splitlines() if ';' in line]
        new_rows = [line.split(';', 1) for line in append.decode('utf-8').splitlines()]
        assert not {v[0] for v in old_rows} & {v[0] for v in new_rows}
        assert not {v[1].casefold() for v in old_rows} & {v[1].casefold() for v in new_rows}
        file(key + '/FileDataID.csv', csv, original + (b'' if original.endswith(b'\n') else b'\n') + append)
        for relative in ('Wow.exe', 'Utils/WarcraftXL/WarcraftXL.dll', 'WTF/Config.wtf'):
            path = client / relative
            if path.is_file():
                plan['protected'].append(dict(path=str(path), sha256=digest(path)))
    migrations = sorted((root / 'Payload/Server/Data/data/sql/updates/db_world').glob('*.sql'))
    assert len(migrations) == 3
    for key, server in SERVERS.items():
        for name in additions:
            path = server / 'Data/dbc' / (name + '.dbc')
            raw, proof = merged(name, path.read_bytes(), additions)
            file(key + '/dbc/' + name + '.dbc', path, raw)
            plan['files'][-1]['proof'] = proof
        for source in migrations:
            file(key + '/SQL/' + source.name, server / 'Data/data/sql/updates/db_world' / source.name,
                 source.read_bytes())
        for name in ('worldserver.exe', 'worldserver.pdb'):
            file(key + '/' + name, server / name, (BIN / name).read_bytes())
        for path in (server / 'configs').rglob('*.conf'):
            plan['protected'].append(dict(path=str(path), sha256=digest(path)))
    for relative in ('WoW Spell Editor/DBC_335_wotlk/Spell.dbc',
                     'WoW Spell Editor/DBC_335_wotlk/SpellDuration.dbc',
                     'WoW Spell Editor/DBC_335_wotlk/SpellIcon.dbc', 'Export/Spell.dbc'):
        path = EDITOR / relative
        assert path.exists(), path
        name = path.stem
        raw, proof = merged(name, path.read_bytes(), additions)
        file('editor/' + relative, path, raw)
        plan['files'][-1]['proof'] = proof
    save(root / 'Reports/Deployment_Plan.json', plan)
    print('Prepared individual semantic merges for three clients, three servers and the WotLK spell editor.')


SCOPES = {
    'item_template': '`entry` BETWEEN 996000 AND 996039',
    'spell_bonus_data': '`entry` BETWEEN 906000 AND 906039',
    'gameobject_template': '`entry` BETWEEN 996000 AND 996039',
    'gameobject_loot_template': '`Entry` BETWEEN 996000 AND 996039',
    'world_discovery_template': '`entry` BETWEEN 996000 AND 996039',
    'spell_group': '`id` IN (1,2) AND `spell_id` BETWEEN 906000 AND 906039',
}


def checkpoint():
    return dict(spawns=query('SELECT COUNT(*) AS n, SUM(guid) AS total FROM gameobject;'),
        claims=query('SELECT * FROM acore_characters.character_world_discovery ORDER BY guid,spawn_id;'),
        templates=query('SELECT COUNT(*) AS n FROM world_discovery_template;'))


def database(root, apply=False):
    data = load(root / 'Reports/Data.json')
    rollback = ['START TRANSACTION;\n']
    for table, where in SCOPES.items():
        assert not query(f'SELECT * FROM `{table}` WHERE {where};'), ('ID collision', table)
        rollback.append(f'DELETE FROM `{table}` WHERE {where};\n')
    ids = ','.join(map(str, data['binding_item_ids']))
    old = query('SELECT entry,Flags,bonding FROM item_template WHERE entry IN (' + ids + ');')
    assert len(old) == 116
    for row in old:
        rollback.append('UPDATE item_template SET Flags={Flags},bonding={bonding} WHERE entry={entry};\n'.format(**row))
    script = 'spell_dk_scourge_strike_blood_plague'
    assert not query(f"SELECT * FROM spell_script_names WHERE ScriptName='{script}';")
    assert query("SELECT * FROM spell_script_names WHERE spell_id=-55090 AND ScriptName='spell_dk_scourge_strike';")
    rollback.append(f"DELETE FROM spell_script_names WHERE spell_id=-55090 AND ScriptName='{script}';\n")
    assert not query('SELECT Id FROM spell_dbc WHERE Id BETWEEN 906000 AND 906039 '
                     'OR Id IN (55090,55265,55270,55271,55078);')
    migrations = sorted((root / 'Payload/Server/Data/data/sql/updates/db_world').glob('*.sql'))
    sql = ''.join(p.read_text(encoding='utf-8') for p in migrations)
    for source in migrations:
        assert not query(f"SELECT name FROM updates WHERE name='{source.name}';")
        rollback.append(f"DELETE FROM updates WHERE name='{source.name}';\n")
    rollback.append('COMMIT;\n')
    (root / 'Rollback/world.sql').write_text(''.join(rollback), encoding='utf-8', newline='\n')
    save(root / 'Rollback/Database.json', dict(before=checkpoint(), binding_rows=old))
    counts = query('START TRANSACTION;\n' + sql + sql + '\nSELECT '
        '(SELECT COUNT(*) FROM world_discovery_template WHERE entry BETWEEN 996000 AND 996039) AS objects,'
        '(SELECT COUNT(*) FROM item_template WHERE entry BETWEEN 996000 AND 996039) AS items,'
        '(SELECT COUNT(*) FROM gameobject_loot_template WHERE Entry BETWEEN 996000 AND 996039) AS loot,'
        '(SELECT COUNT(*) FROM spell_script_names WHERE spell_id=-55090) AS scourge_scripts;ROLLBACK;')
    assert counts == [dict(objects='40', items='32', loot='128', scourge_scripts='2')], counts
    assert not query('SELECT entry FROM world_discovery_template WHERE entry BETWEEN 996000 AND 996039;')
    save(root / 'Reports/SQL_Validation.json', dict(transaction_rolled_back=True,
                                                  idempotency_passed=True, counts=counts))
    if apply:
        sql += '\n' + ''.join("INSERT INTO updates (name,hash,state) VALUES ('" + p.name + "','"
            + hashlib.sha1(p.read_bytes()).hexdigest() + "','RELEASED');\n" for p in migrations)
        query('START TRANSACTION;\n' + sql + '\nCOMMIT;', xml=False)
        save(root / 'Reports/SQL_Applied.json', dict(migrations=[v.name for v in migrations]))
        print('Installed SQL migrations; no spell_dbc rows.', flush=True)


def archive(root, row):
    path = Path(row['target'])
    idle()
    exclusive(path)
    assert [path.stat().st_size, path.stat().st_mtime_ns] == row['stamp'], path
    before = mpq_blocks.block_state(path)
    excluded = set()
    with Archive(path) as source:
        for entry in row['entries']:
            assert digest(entry['path']) == entry['after']
            if entry['before'] is None:
                assert not source.has(entry['member'])
            else:
                assert hashlib.sha256(source.read(entry['member'])).hexdigest() == entry['before']
        for member in [v['member'] for v in row['entries']] + ['(listfile)', '(attributes)', '(signature)']:
            identity = mpq_blocks.member_index(source, member)
            if identity:
                excluded.add(identity['index'])
    indices = {v['index'] for v in before['blocks'] if v['flags'] & 0x80000000} - excluded
    print('Capturing archive preservation:', row['key'], path.name, flush=True)
    hashes = fingerprints(path, before, indices)
    idle()
    exclusive(path)
    assert [path.stat().st_size, path.stat().st_mtime_ns] == row['stamp']
    with Writer(path) as target:
        for entry in row['entries']:
            target.add(entry['member'], Path(entry['path']))
    after = mpq_blocks.block_state(path)
    old_map = {tuple(h[:4]): h[4] for h in before['hashes'] if h[4] < 0xFFFFFFFE and h[4] not in excluded}
    new_map = {tuple(h[:4]): h[4] for h in after['hashes'] if h[4] < 0xFFFFFFFE}
    assert all(new_map.get(k) == v for k, v in old_map.items()), 'Unrelated hash mapping changed'
    assert all(after['blocks'][i] == before['blocks'][i] for i in indices), 'Unrelated block metadata changed'
    assert hashes == fingerprints(path, after, indices), 'Unrelated compressed bytes changed'
    with Archive(path) as target:
        for entry in row['entries']:
            assert hashlib.sha256(target.read(entry['member'])).hexdigest() == entry['after']
    receipt = dict(archive=str(path), entries=len(row['entries']), preserved_blocks=len(indices),
                   installed=True, hashes=hashes)
    evidence = root / 'Reports' / (row['key'] + '_' + path.stem + '_preservation.json.gz')
    with gzip.open(evidence, 'wt', encoding='utf-8') as stream:
        json.dump(receipt, stream)
    row.update(installed=True, preserved_blocks=len(indices), evidence=str(evidence))
    print('Installed and verified:', row['key'], path.name, flush=True)


def install(root):
    idle()
    plan = load(root / 'Reports/Deployment_Plan.json')
    assert not plan['installed']
    for row in plan['protected']:
        assert digest(row['path']) == row['sha256'], row['path']
    for row in plan['files']:
        target = Path(row['target'])
        assert (digest(target) if target.exists() else None) == row['before'], target
        assert digest(row['staged']) == row['after']
    with ExitStack() as stack:
        for name in ('client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(lease(name))
        expected = {p.name: hashlib.sha1(p.read_bytes()).hexdigest() for p in
                    (root / 'Payload/Server/Data/data/sql/updates/db_world').glob('*.sql')}
        applied = query('SELECT name,hash FROM updates WHERE name IN ('
                        + ','.join("'" + name + "'" for name in expected) + ');')
        if applied:
            assert {v['name']: v['hash'] for v in applied} == expected, 'Partial or conflicting SQL deployment'
            assert (root / 'Rollback/world.sql').is_file()
            save(root / 'Reports/SQL_Applied.json', dict(migrations=list(expected), recovered_committed_receipt=True))
        else:
            database(root, apply=True)
        for row in plan['archives']:
            archive(root, row)
            save(root / 'Reports/Install_Progress.json', plan)
        idle()
        for row in plan['files']:
            target = Path(row['target'])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(row['staged'], target)
            assert digest(target) == row['after']
            row['installed'] = True
        for key, client in CLIENTS.items():
            folder = client / 'Cache/WDB'
            for cache in folder.rglob('*.wdb') if folder.exists() else []:
                if cache.name.lower() in ('itemcache.wdb', 'itemnamecache.wdb', 'gameobjectcache.wdb'):
                    backup = root / 'Rollback/Caches' / key / cache.relative_to(client)
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(cache, backup)
                    assert digest(cache) == digest(backup)
                    cache.unlink()
    before = load(root / 'Rollback/Database.json')['before']
    after = checkpoint()
    assert before['spawns'] == after['spawns'] and before['claims'] == after['claims']
    assert int(after['templates'][0]['n']) == int(before['templates'][0]['n']) + 40
    for row in plan['protected']:
        assert digest(row['path']) == row['sha256'], row['path']
    plan.update(installed=True, historical_claims_preserved=True, permanent_spawns_added=0,
                server_binary_sha256=digest(BIN / 'worldserver.exe'))
    save(root / 'Reports/Installed.json', plan)
    print('DEPLOYED: three clients, three servers, WotLK spell editor; no permanent placements.', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('action', choices=['prepare', 'sql-check', 'install'])
    args = parser.parse_args()
    root = args.root.resolve()
    if args.action == 'prepare':
        prepare(root)
    elif args.action == 'sql-check':
        database(root)
    else:
        install(root)


if __name__ == '__main__':
    main()
