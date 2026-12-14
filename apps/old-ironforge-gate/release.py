"""Scoped Old Ironforge asset/DBC delivery using the existing shared archive writer."""
import argparse
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys

REPO = Path(__file__).resolve().parents[2]
APP = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / 'apps/world-discoveries'))
from common import Archive, CLIENTS, DBC, SERVERS, digest, load, query, save, semantic_merge

spec = importlib.util.spec_from_file_location('city_archive_writer', REPO / 'apps/world-discoveries/deploy.py')
writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writer)

MIGRATION = 'rev_20261018060000_old_ironforge_gate_zz_custom.sql'
PLACEMENT = 'rev_20261018070000_old_ironforge_gate_placement_zz_custom.sql'
MIGRATIONS = (MIGRATION, PLACEMENT)
MEMBER = r'World\wmo\KhazModan\Cities\Ironforge\ironforge_089.wmo'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(root):
    assert not (root / 'Reports/Deployment_Plan.json').exists()
    assert load(root / 'SQL_Validation.json')['passed']
    wall, navigation = load(root / 'Wall_Repair.json'), load(root / 'Navigation_Proof.json')
    assert wall['other_103_group_bytes_exact'] and navigation['candidate_navigation']['connected']
    additions = load(APP / 'DBC_Additions.json')
    plan = dict(archives=[], files=[], protected=[], installed=False)

    def file(label, target, raw):
        staged, backup = root / 'Staged/Files' / label, root / 'Rollback/Files' / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        prior = None
        if target.exists():
            prior = digest(target)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            assert digest(backup) == prior
        plan['files'].append(dict(target=str(target), staged=str(staged), backup=str(backup),
                                  before=prior, after=sha(raw)))

    def dbc(label, target, name):
        source = target if target.exists() else SERVERS['dinklepack'] / 'Data/dbc' / (name + '.dbc')
        raw = source.read_bytes()
        result, proof = semantic_merge(name, raw, additions[name])
        file(label, target, result)
        plan['files'][-1]['dbc'] = dict(name=name, **proof)

    for label, client in CLIENTS.items():
        for archive_name in ('patch-ZB.mpq', 'Patch-I.mpq'):
            path = client / 'Data' / archive_name
            entries = []
            with Archive(path) as archive:
                if archive_name == 'patch-ZB.mpq':
                    members = {MEMBER: root / 'Candidates/Stairway/Client' / MEMBER}
                else:
                    members = {'DBFilesClient\\' + name + '.dbc': None for name in additions}
                for member, source in members.items():
                    raw = archive.read(member) if archive.has(member) else None
                    if source:
                        assert raw is None or sha(raw) == wall['client_before'], ('WMO override drift', path)
                        output = source.read_bytes()
                        assert sha(output) == wall['client_after']
                    else:
                        assert raw is not None
                        name = Path(member).stem
                        output, _ = semantic_merge(name, raw, additions[name])
                    staged = root / 'Staged/Archives' / label / member
                    staged.parent.mkdir(parents=True, exist_ok=True)
                    staged.write_bytes(output)
                    backup = root / 'Rollback/Members' / label / member
                    if raw is not None:
                        backup.parent.mkdir(parents=True, exist_ok=True)
                        backup.write_bytes(raw)
                    entries.append(dict(member=member, path=str(staged), backup=str(backup),
                                        before=sha(raw) if raw is not None else None, after=sha(output)))
            plan['archives'].append(dict(key=label, target=str(path),
                stamp=[path.stat().st_size, path.stat().st_mtime_ns], entries=entries))
        for relative in ('Wow.exe', 'WarcraftXL.dll', 'Utils/WarcraftXLHost.exe'):
            path = client / relative
            if path.exists():
                plan['protected'].append(dict(path=str(path), sha256=digest(path)))
        with Archive(client / 'Data/Patch-I.mpq') as archive:
            plan['protected'].append(dict(path=str(client / 'Data/Patch-I.mpq'),
                member=r'DBFilesClient\CharSections.dbc', sha256=sha(archive.read(r'DBFilesClient\CharSections.dbc'))))

    migrations = [REPO / 'data/sql/updates/pending_db_world' / name for name in MIGRATIONS]
    for label, server in SERVERS.items():
        for name in additions:
            dbc(label + '/dbc/' + name + '.dbc', server / 'Data/dbc' / (name + '.dbc'), name)
        for source in (root / 'Candidates/Stairway/Server').rglob('*'):
            if not source.is_file():
                continue
            relative = source.relative_to(root / 'Candidates/Stairway/Server')
            target = server / 'Data' / relative
            before = root / 'NativeServer' / relative
            assert (target.read_bytes() == before.read_bytes() if target.exists()
                    else label == 'repack_updates'), ('Server geometry drift', target)
            file(label + '/Data/' + str(relative), target, source.read_bytes())
        for migration in migrations:
            file(label + '/SQL/' + migration.name, server / 'Data/data/sql/updates/db_world' / migration.name,
                 migration.read_bytes())
        for source in list(APP.rglob('*')) + migrations:
            if source.is_file() and '__pycache__' not in source.parts:
                relative = source.relative_to(REPO)
                file(label + '/Source/' + str(relative), server / 'Source/AzerothCore' / relative,
                     source.read_bytes())
        for name in ('worldserver.exe', 'authserver.exe'):
            path = server / name
            if path.exists():
                plan['protected'].append(dict(path=str(path), sha256=digest(path)))
    authoring = Path(r'G:\WoW Stuff\Patch_Races')
    source_wmo = authoring / MEMBER
    if source_wmo.exists():
        assert sha(source_wmo.read_bytes()) == wall['client_before']
    file('Patch_Races/' + MEMBER, source_wmo, (root / 'Candidates/Stairway/Client' / MEMBER).read_bytes())
    for name in additions:
        target = authoring / 'DBFilesClient' / (name + '.dbc')
        if target.exists():
            dbc('Patch_Races/DBFilesClient/' + name + '.dbc', target, name)
    plan['migrations'] = [dict(path=str(p), name=p.name, sha1=hashlib.sha1(p.read_bytes()).hexdigest())
                          for p in migrations]
    save(root / 'Reports/Deployment_Plan.json', plan)
    print('Prepared three clients, three server data sets, source mirrors and native authoring assets.', flush=True)


def verify_protected(plan):
    for entry in plan['protected']:
        if 'member' in entry:
            with Archive(Path(entry['path'])) as archive:
                assert sha(archive.read(entry['member'])) == entry['sha256']
        else:
            assert digest(entry['path']) == entry['sha256'], entry['path']


def install(root, locks_held=False):
    writer.idle()
    plan = load(root / 'Reports/Deployment_Plan.json')
    assert not plan['installed']
    with ExitStack() as stack:
        if not locks_held:
            for name in ('server-publish', 'server-publish.lock', 'client-archive-write', 'client-archive-write.lock'):
                stack.enter_context(writer.lease(name))
        verify_protected(plan)
        for entry in plan['files']:
            target = Path(entry['target'])
            assert (digest(target) if target.exists() else None) == entry['before'], target
            assert digest(entry['staged']) == entry['after']
        for table in ('item_template', 'gameobject_template', 'gameobject_template_addon'):
            assert not query(f'SELECT entry FROM `{table}` WHERE entry=900950;'), table
        for migration in plan['migrations']:
            assert not query(f"SELECT name FROM updates WHERE name='{migration['name']}';")
        assert not query('SELECT guid FROM gameobject WHERE guid=9903608 OR id=900950;')
        for entry in plan['archives']:
            writer.archive(root, entry)
            save(root / 'Reports/Deployment_Progress.json', plan)
        for entry in plan['files']:
            target = Path(entry['target'])
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.ironforge-stage')
            assert not temporary.exists()
            shutil.copy2(entry['staged'], temporary)
            assert digest(temporary) == entry['after']
            os.replace(temporary, target)
            assert digest(target) == entry['after']
        script = ''.join(Path(migration['path']).read_text(encoding='utf-8') +
            "\nINSERT INTO updates (name,hash,state) VALUES ('" + migration['name'] + "','"
            + migration['sha1'] + "','RELEASED');\n" for migration in plan['migrations'])
        query('START TRANSACTION;\n' + script + '\nCOMMIT;', xml=False)
        verify_protected(plan)
        plan['installed'] = True
        save(root / 'Reports/Installed.json', plan)
    print('Installed and read back all scoped assets, native DBC additions and keyed door templates.', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('prepare', 'install'))
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    (prepare if args.action == 'prepare' else install)(args.root)


if __name__ == '__main__':
    main()
