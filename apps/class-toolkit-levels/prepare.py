"""Prepare and verify a narrow class toolkit DBC/trainer release; never deploy implicitly."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import shutil
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'apps/vanilla-glyph-recipes'))
from common import CLIENT, DBC, SERVER, query, sha
from archive import Archive

SQL_NAME = 'rev_1790265600_class_toolkit_levels_zz_custom.sql'
SQL_PATH = ROOT / 'data/sql/updates/pending_db_world' / SQL_NAME
MEMBER = 'DBFilesClient\\Spell.dbc'


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def patch_levels(data, targets):
    """Keep record order, string blocks and all bytes outside the two level fields intact."""
    dbc = DBC(data)
    size = dbc.fields * 4
    result = bytearray(data)
    seen = set()
    for offset in range(20, 20 + len(dbc.rows) * size, size):
        spell_id = struct.unpack_from('<I', data, offset)[0]
        if spell_id in targets:
            assert not dbc.string(dbc.rows[spell_id][136]).startswith(('Teleport:', 'Portal:'))
            struct.pack_into('<II', result, offset + 38 * 4, targets[spell_id], targets[spell_id])
            seen.add(spell_id)
    assert seen == targets.keys()
    after = DBC(bytes(result))
    assert dbc.strings == after.strings and dbc.rows.keys() == after.rows.keys()
    for spell_id, before in dbc.rows.items():
        expected = before.copy()
        if spell_id in targets:
            expected[38:40] = [targets[spell_id]] * 2
        assert after.rows[spell_id] == expected, spell_id
    return bytes(result)


def prepare(out):
    assert not out.exists(), 'Use a new output directory to preserve earlier evidence'
    out.mkdir(parents=True)
    (out / 'before').mkdir()
    spells = json.loads(Path(__file__).with_name('spells.json').read_text())
    targets = {s['id']: s['level'] for s in spells}
    assert len(targets) == 52 and targets[42650] == 70
    assert sum(v == 60 for v in targets.values()) == 51
    assert not ({33691, 35717, 53140, 53142} & targets.keys())
    all_rows = query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
    trainer_defs = query('SELECT * FROM trainer ORDER BY Id')
    class_catalogs = {int(t['Id']) for t in trainer_defs if t['Type'] == '0'}
    selected = [r for r in all_rows if int(r['SpellId']) in targets and int(r['TrainerId']) in class_catalogs]
    assert {int(r['SpellId']) for r in selected} == targets.keys()
    ids = ','.join(map(str, sorted(targets)))
    assert not query('SELECT ID FROM spell_dbc WHERE ID IN (' + ids + ')'), 'Resolve SQL overrides first'
    source = (ROOT / 'modules/mod-multitrainer/src/mod_multitrainer.cpp').read_text()
    import re
    for key in ('TBC_CLASS_SPELLS', 'WOTLK_CLASS_SPELLS'):
        block = source.split(key + ' =', 1)[1].split('}};', 1)[0]
        assert not (set(map(int, re.findall(r'\b\d+\b', block))) & targets.keys()), key
    expected = [dict(r) for r in all_rows]
    keys = {(r['TrainerId'], r['SpellId']) for r in selected}
    for row in expected:
        if (row['TrainerId'], row['SpellId']) in keys:
            row['ReqLevel'] = str(targets[int(row['SpellId'])])
    save(out / 'before/trainer_spell.json', all_rows)
    save(out / 'expected-trainer_spell.json', expected)
    save(out / 'spells.json', spells)
    lines = ['-- Complete the selected class toolkit by level 60; Army of the Dead remains level 70.',
             '-- Preserve costs, prerequisites, higher ranks, teleports and portals.']
    for spell in spells:
        catalogs = sorted({int(r['TrainerId']) for r in selected if int(r['SpellId']) == spell['id']})
        lines += ['', '-- ' + spell['name'],
                  'UPDATE `trainer_spell` SET `ReqLevel` = ' + str(spell['level']),
                  'WHERE `SpellId` = ' + str(spell['id']) + ' AND `TrainerId` IN (' +
                  ', '.join(map(str, catalogs)) + ');']
    sql = '\n'.join(lines) + '\n'
    if SQL_PATH.exists():
        assert SQL_PATH.read_text(encoding='utf-8') == sql
    else:
        SQL_PATH.write_text(sql, encoding='utf-8', newline='\n')
    server_data = (SERVER / 'Data/dbc/Spell.dbc').read_bytes()
    with Archive(CLIENT / 'Data/patch-ZC.mpq') as archive:
        client_data = archive.read(MEMBER)
    for label, data in [('server', server_data), ('client', client_data)]:
        (out / 'before' / (label + '-Spell.dbc')).write_bytes(data)
        (out / (label + '-Spell.dbc')).write_bytes(patch_levels(data, targets))
    # Exercise actual SQL twice on a temporary copy, then restore every original level.
    restore = '\n'.join('UPDATE `toolkit_check` SET `ReqLevel` = ' + r['ReqLevel'] +
                        ' WHERE `TrainerId` = ' + r['TrainerId'] + ' AND `SpellId` = ' + r['SpellId'] + ';'
                        for r in selected)
    temporary_sql = sql.replace('`trainer_spell`', '`toolkit_check`')
    count = 'SELECT COUNT(*) AS n FROM toolkit_check t JOIN trainer_spell b USING (TrainerId,SpellId) '
    statement = ('CREATE TEMPORARY TABLE toolkit_check LIKE trainer_spell;\n'
                 'INSERT INTO toolkit_check SELECT * FROM trainer_spell;\n' + temporary_sql +
                 count + 'WHERE t.ReqLevel <> b.ReqLevel;\n' + temporary_sql +
                 count + 'WHERE t.ReqLevel <> b.ReqLevel;\n' + restore + '\n' +
                 count + 'WHERE t.ReqLevel <> b.ReqLevel;')
    checks = query(statement, xml=False)
    numbers = [int(x) for x in checks.splitlines() if x.isdigit()]
    changed = sum(a != b for a, b in zip(all_rows, expected))
    assert numbers == [changed, changed, 0], checks
    manifest = dict(created=datetime.now().isoformat(), targets=spells, trainer_rows=len(selected),
                    changed_rows=changed, sql=str(SQL_PATH), sql_sha256=sha(sql.encode()),
                    before={x: sha((out / 'before' / (x + '-Spell.dbc')).read_bytes())
                            for x in ('server', 'client')},
                    after={x: sha((out / (x + '-Spell.dbc')).read_bytes()) for x in ('server', 'client')},
                    temporary_sql_install_reinstall_rollback_passed=True, gameplay_verified=False)
    save(out / 'manifest.json', manifest)
    print(json.dumps(manifest, indent=2))


def stage(out):
    manifest = json.loads((out / 'manifest.json').read_text())
    assert sha((SERVER / 'Data/dbc/Spell.dbc').read_bytes()) == manifest['before']['server']
    patch = CLIENT / 'Data/patch-ZC.mpq'
    backup = SERVER / 'backups/deployments' / (datetime.now().strftime('%Y%m%d-%H%M%S') + '-class-toolkit')
    backup.mkdir(parents=True)
    shutil.copy2(patch, backup / patch.name)
    shutil.copy2(SERVER / 'Data/dbc/Spell.dbc', backup / 'Spell.dbc')
    shutil.copy2(out / 'before/trainer_spell.json', backup / 'trainer_spell.json')
    shutil.copy2(out / 'manifest.json', backup / 'manifest.json')
    staged = out / 'patch-ZC.mpq'
    assert not staged.exists()
    shutil.copy2(patch, staged)
    with Archive(backup / patch.name) as archive:
        assert sha(archive.read(MEMBER)) == manifest['before']['client']
        before = archive.inventory()
    with Archive(staged, writable=True) as archive:
        archive.add(MEMBER, out / 'client-Spell.dbc')
    with Archive(staged) as archive:
        after = archive.inventory()
        assert sha(archive.read(MEMBER)) == manifest['after']['client']
    allowed = {'dbfilesclient\\spell.dbc:0', '(listfile):0', '(attributes):0'}
    assert before.keys() == after.keys()
    assert all(after[k] == v for k, v in before.items() if k not in allowed)
    save(backup / 'archive-before.json', before)
    save(out / 'archive-after.json', after)
    save(out / 'stage.json', dict(backup=str(backup), patch_before_sha256=sha(patch.read_bytes()),
                                 patch_after_sha256=sha(staged.read_bytes()), preserved_members=len(before),
                                 archive_allowlist_check_passed=True))
    print('Staged and verified; rollback:', backup)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('operation', choices=['prepare', 'stage'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    globals()[args.operation](args.output)
