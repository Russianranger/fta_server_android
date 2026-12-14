"""Activate validated Shaman data under shared leases; the coordinated publisher owns startup."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import importlib.util
import json
import os
import shutil
import struct

spec = importlib.util.spec_from_file_location('shaman_elemental_data', Path(__file__).with_name('prepare.py'))
data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(data)
import deploy

EVIDENCE = Path(r'G:\Codex_Workspace\DeploymentArtifacts\ShamanElemental_20261009')
BUILD = Path(r'G:\WoW Stuff\Tools-master\DK_Tier6_Gravebound_20261009\Delivery\Build')
OWNED_SOURCE = ('src/server/scripts/Spells/spell_shaman.cpp', 'src/server/game/AI/NpcBots/bot_shaman_ai.cpp',
                'src/server/game/AI/NpcBots/bot_ai.cpp')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def ready():
    manifest = read(data.PACKAGE / 'Prepared.json')
    verification = read(data.PACKAGE / 'Verification/Receipt.json')
    assert all(verification[k]['passed'] for k in ('dbc', 'talent_reset', 'native'))
    for path, digest in verification['native']['sources'].items():
        assert data.sha(Path(path).read_bytes()) == digest, ('Source changed after fixture', path)
    build = read(BUILD / 'Receipt.json')
    assert build['passed'] and build['source_unchanged']
    inputs = {r['path']: r['sha256'] for r in read(BUILD / 'Inputs.json')['files']}
    for path in OWNED_SOURCE:
        source = data.REPO / path
        assert data.sha(source.read_bytes()) == inputs[str(source)], ('Not the tested build input', path)
    for row in manifest['rows']:
        assert deploy.file_hash(row['path']) == row['sha256']
    for row in manifest['sql'].values():
        assert deploy.file_hash(row['path']) == row['sha256']
    return manifest


def atomic_copy(source, target):
    source, target = Path(source), Path(target)
    digest = deploy.file_hash(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + '.shaman-pending')
    shutil.copyfile(source, temporary)
    assert deploy.file_hash(temporary) == digest
    os.replace(temporary, target)
    assert deploy.file_hash(target) == digest
    return {'path': str(target), 'sha256': digest}


def world_selects(manifest):
    ids = sorted(set(data.EARTHQUAKES) | {data.KNOCKDOWN} | set(data.NOVAS) | set(data.BURSTS) | {51490})
    trainers = sorted({int(r['TrainerId']) for r in data.query(
        'SELECT DISTINCT `TrainerId` FROM `trainer_spell` WHERE `SpellId`=1535;')})
    return {
        'spell_dbc': '`ID` IN (' + ','.join(map(str, ids)) + ')',
        'spell_ranks': '`first_spell_id` IN (883258,979510)',
        'spell_script_names': "`ScriptName` IN ('spell_sha_earthquake','spell_sha_fire_nova_damage')",
        'spell_bonus_data': '`entry` IN (' + ','.join(map(str, (*data.EARTHQUAKES, data.BURSTS[0]))) + ')',
        'trainer_spell': '`TrainerId` IN (' + ','.join(map(str, trainers)) + ') AND `SpellId` IN (' +
            ','.join(map(str, (51490, *data.EARTHQUAKES[1:]))) + ')',
    }


def small_database_snapshot(manifest):
    path = EVIDENCE / 'Database_Preimage.json'
    assert not path.exists(), 'Database preimage already captured; inspect prior activation before replay'
    removed = read(data.PACKAGE / 'Talent_Reset_Spells.json')
    ids = ','.join(map(str, removed))
    snapshots = {
        'character_metadata': data.query('SELECT `guid`,`name`,`class`,`at_login`,`talentGroupsCount`, '
            '`activeTalentGroup`,`extraBonusTalentCount` FROM acore_characters.characters WHERE `class`=7;'),
        'character_talent': data.query('SELECT `t`.* FROM acore_characters.character_talent AS `t` '
            'INNER JOIN acore_characters.characters AS `c` ON `c`.`guid`=`t`.`guid` WHERE `c`.`class`=7;'),
        'character_spell': data.query('SELECT `s`.* FROM acore_characters.character_spell AS `s` '
            'INNER JOIN acore_characters.characters AS `c` ON `c`.`guid`=`s`.`guid` '
            'WHERE `c`.`class`=7 AND `s`.`spell` IN (' + ids + ');'),
        'world': {t: data.query('SELECT * FROM `' + t + '` WHERE ' + condition + ';')
                  for t, condition in world_selects(manifest).items()},
    }
    data.save(path, snapshots)
    return snapshots


def install_servers():
    manifest = ready()
    receipt_path = EVIDENCE / 'Server_Deployment.json'
    assert not receipt_path.exists(), 'Server activation receipt exists; use readback'
    with data.lease('server-publish.lock'), data.lease('server-dbc-write.lock'):
        deploy.guard(server=True)
        assert int(data.query('SELECT COUNT(*) AS `n` FROM acore_characters.characters '
                              'WHERE `online`<>0;')[0]['n']) == 0
        for row in manifest['rows']:
            if row['side'] == 'server':
                target = Path(row['root']) / 'Data/dbc' / (row['table'] + '.dbc')
                assert (not target.exists() and row['preimage_sha256'] is None) or \
                    (target.exists() and deploy.file_hash(target) == row['preimage_sha256']), str(target)
        previous = small_database_snapshot(manifest)
        # The saved-talent assertion occurs during loading, before the login reset flag is processed.
        # Delete both specs first, while the OLD Talent.dbc is still installed.
        sql = Path(manifest['sql']['characters']['path']).read_text(encoding='utf-8')
        data.query('USE acore_characters;\n' + sql, xml=False)
        assert not data.query('SELECT `t`.* FROM acore_characters.character_talent AS `t` '
            'INNER JOIN acore_characters.characters AS `c` ON `c`.`guid`=`t`.`guid` WHERE `c`.`class`=7;')
        data.save(EVIDENCE / 'Character_Reset.json', {'complete': True, 'applied_before_talent_dbc': True,
            'characters': len(previous['character_metadata']), 'talent_rows_removed': len(previous['character_talent']),
            'talent_spell_rows_removed': len(previous['character_spell']), 'utc': datetime.now(timezone.utc).isoformat()})
        data.query(Path(manifest['sql']['world']['path']).read_text(encoding='utf-8'), xml=False)
        files = []
        for row in manifest['rows']:
            if row['side'] == 'server':
                target = Path(row['root']) / 'Data/dbc' / (row['table'] + '.dbc')
                files.append(atomic_copy(row['path'], target))
        scripts = sorted((data.REPO / 'apps/shaman-elemental').glob('*.py')) + \
            [data.REPO / 'apps/shaman-elemental/README.md']
        for root in data.SERVERS:
            for database, row in manifest['sql'].items():
                folder = 'db_characters' if database == 'characters' else 'db_world'
                files.append(atomic_copy(row['path'], root / 'Data/data/sql/updates' / folder / Path(row['path']).name))
            source_root = root / 'Source/AzerothCore'
            for relative in OWNED_SOURCE:
                files.append(atomic_copy(data.REPO / relative, source_root / relative))
            for source in scripts + [Path(r['path']) for r in manifest['sql'].values()]:
                files.append(atomic_copy(source, source_root / source.relative_to(data.REPO)))
        for source in scripts:
            files.append(atomic_copy(source, data.PACKAGE / source.name))
        for database, row in manifest['sql'].items():
            files.append(atomic_copy(row['path'], data.PACKAGE / 'SQL' / Path(row['path']).name))
        data.save(receipt_path, {'complete': True, 'server_files': files, 'sql_applied': True,
            'character_reset_before_talent_dbc': True, 'utc': datetime.now(timezone.utc).isoformat(),
            'worldserver_started_here': False})
    print(json.dumps({'servers_activated': True, 'files': len(files), 'restart_owner': 'coordinated DK publisher'}))


def install_clients():
    manifest = ready()
    deploy.EVIDENCE = EVIDENCE
    receipt_path = EVIDENCE / 'Client_Deployment.json'
    receipt = read(receipt_path) if receipt_path.exists() else {'archives': [], 'complete': False}
    with data.lease('client-archive-write.lock'):
        for root in data.CLIENTS:
            rows = [r for r in manifest['rows'] if r['side'] == 'client' and r['root'] == str(root)]
            payloads = {'DBFilesClient\\' + r['table'] + '.dbc': r['path'] for r in rows}
            with data.Archive(root / 'Data/Patch-I.mpq') as archive:
                already = all(data.sha(archive.read(m)) == deploy.file_hash(p) for m, p in payloads.items())
            if not already:
                receipt['archives'].append(deploy.archive_install(root, payloads, rows, 'Patch-I.mpq'))
                data.save(receipt_path, receipt)
        receipt['complete'] = True
        receipt['utc'] = datetime.now(timezone.utc).isoformat()
        data.save(receipt_path, receipt)
    print(json.dumps({'clients_activated': True, 'archives': len(receipt['archives'])}))


def sql_readback(manifest):
    source = next(r for r in manifest['rows'] if r['side'] == 'server' and r['table'] == 'Spell')
    spells = data.DBC('Spell', Path(source['path']).read_bytes())
    columns = [r['Field'] for r in data.query('SHOW COLUMNS FROM `spell_dbc`;')]
    rows = data.query('SELECT * FROM `spell_dbc` WHERE ' + world_selects(manifest)['spell_dbc'] + ';')
    expected_ids = set(data.EARTHQUAKES) | {data.KNOCKDOWN} | set(data.NOVAS) | set(data.BURSTS) | {51490}
    assert {int(r['ID']) for r in rows} == expected_ids
    for row in rows:
        expected = spells.rows[int(row['ID'])]
        for column, (field, kind, code) in zip(columns, spells.fields):
            actual = row[column]
            if kind == 'string':
                assert actual == expected[field], (row['ID'], field)
            elif kind == 'float':
                assert abs(float(actual) - expected[field]) <= max(1e-6, abs(expected[field]) * 1e-6), (row['ID'], field)
            else:
                assert int(actual) == expected[field], (row['ID'], field)
    ranks = data.query('SELECT * FROM `spell_ranks` WHERE `first_spell_id` IN (883258,979510);')
    assert len(ranks) == 14
    trainer = data.query('SELECT * FROM `trainer_spell` WHERE ' + world_selects(manifest)['trainer_spell'] + ';')
    assert any(int(r['SpellId']) == 51490 and int(r['ReqLevel']) == 40 for r in trainer)
    assert all(int(r['ReqAbility1']) == data.EARTHQUAKES[data.EARTHQUAKES.index(int(r['SpellId']))-1]
               for r in trainer if int(r['SpellId']) in data.EARTHQUAKES[1:])
    return {'spell_overrides': len(rows), 'rank_rows': len(ranks), 'trainer_rows': trainer}


def readback():
    manifest = ready()
    checks = []
    with data.lease('client-archive-write.lock'), data.lease('server-dbc-write.lock'):
        for root in data.CLIENTS:
            with data.Archive(root / 'Data/Patch-I.mpq') as archive:
                for row in manifest['rows']:
                    if row['side'] == 'client' and row['root'] == str(root):
                        assert data.sha(archive.read('DBFilesClient\\' + row['table'] + '.dbc')) == row['sha256']
                        checks.append(str(root) + ':' + row['table'])
        for row in manifest['rows']:
            if row['side'] == 'server':
                target = Path(row['root']) / 'Data/dbc' / (row['table'] + '.dbc')
                assert deploy.file_hash(target) == row['sha256']
                checks.append(str(target))
        for row in read(EVIDENCE / 'Server_Deployment.json')['server_files']:
            assert deploy.file_hash(row['path']) == row['sha256'], row['path']
        sql = sql_readback(manifest)
    data.save(EVIDENCE / 'Final_Readback.json', {'passed': True, 'dbc_checks': len(checks), 'checks': checks,
        'sql': sql, 'in_game_verified': False, 'utc': datetime.now(timezone.utc).isoformat()})
    print(json.dumps({'readback_passed': True, 'dbc_checks': len(checks), 'spell_overrides': sql['spell_overrides']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scope', choices=('servers', 'clients', 'readback'))
    args = parser.parse_args()
    {'servers': install_servers, 'clients': install_clients, 'readback': readback}[args.scope]()
