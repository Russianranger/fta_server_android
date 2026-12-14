"""Stage Seed rank retirement, preserving live files and validating SQL on temporary tables."""
import argparse
from collections import Counter
import json
import math
import re
import shutil
import struct
from pathlib import Path

from audit import ROOT, SERVER, CLIENT, DBC, Archive, CAST, DAMAGE, RETIRED, query
from common import sha

WORLD = ROOT / 'data/sql/updates/pending_db_world/rev_1790630000_seed_level_20_rank_one_zz_custom.sql'
CHARACTERS = ROOT / 'data/sql/updates/pending_db_characters/rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql'


def patch_dbc(data, name):
    dbc = DBC(data)
    expected = {i: r.copy() for i, r in dbc.rows.items()}
    if name == 'Spell':
        assert dbc.fields == 234
        for chain in ([601345, 601346] + CAST, [601416, 601417] + DAMAGE):
            for rank, spell in enumerate(chain[2:], 1):
                assert dbc.string(dbc.rows[spell][153]) == 'Rank ' + str(rank + 2)
                expected[spell][153:169] = dbc.rows[chain[rank - 1]][153:169]
            assert dbc.rows[chain[2]][38:40] == [20, 20]
        for spell in RETIRED:
            del expected[spell]
    else:
        assert dbc.fields == 14
        expected = {i: r for i, r in expected.items() if r[2] not in RETIRED}
        assert len(dbc.rows) - len(expected) == 2
    # Retain original record order and string block, modifying only rank offsets/removing retired rows.
    output = struct.pack('<4s4I', b'WDBC', len(expected), dbc.fields, dbc.fields * 4, len(dbc.strings))
    output += b''.join(struct.pack('<' + 'I' * dbc.fields, *r) for r in expected.values()) + dbc.strings
    verified = DBC(output)
    assert verified.rows == expected and verified.strings == dbc.strings
    assert not any(v in RETIRED for r in verified.rows.values() for v in r)
    return bytes(output)


def sql_check(path, database, out, extra_sql='', retired_ids=None, chains=None, first_levels=None,
              required_bindings=None, expected_bonus=None):
    sql = path.read_text(encoding='utf-8') + '\n' + extra_sql
    retired_ids = RETIRED if retired_ids is None else retired_ids
    chains = (CAST, DAMAGE) if chains is None else chains
    first_levels = {601347: 20} if first_levels is None else first_levels
    all_ranks = {spell for chain in chains for spell in chain}
    tables = sorted(set(re.findall(r'(?:FROM|INTO|UPDATE) `([^`]+)`', sql)))
    before = {}
    projections = {}
    for table in tables:
        fields = query('SHOW COLUMNS FROM `' + table + '`', database=database)
        projections[table] = ','.join("'" + f['Field'] + "',`" + f['Field'] + '`' for f in fields)
        before[table] = [json.loads(r['row_json']) for r in query(
            'SELECT JSON_OBJECT(' + projections[table] + ') AS row_json FROM `' + table + '`', database=database)]
    (out / (database + '-before.json')).write_text(json.dumps(before), encoding='utf-8')
    work = ''
    for table in tables:
        work += f'CREATE TEMPORARY TABLE `seed_{table}` LIKE `{table}`;\n'
        work += f'INSERT INTO `seed_{table}` SELECT * FROM `{table}`;\n'
        sql = sql.replace('`' + table + '`', '`seed_' + table + '`')
    # Insert real cleanup targets into the temporary tables even if the live DB has none.
    if database == 'Character':
        work += ('INSERT INTO seed_character_spell (guid,spell,specMask) VALUES ' +
                 ','.join(f'(4294967294,{spell},3)' for spell in sorted(retired_ids | {601347})) + ';\n'
                 'INSERT INTO seed_character_action (guid,spec,button,action,type) VALUES '
                 '(4294967294,0,1,601345,0),(4294967294,0,2,601346,0),'
                 '(4294967294,0,3,601345,128),(4294967294,0,4,601347,0);\n')
    # Serialize full post-migration rows twice in the same temporary-table connection.
    export = ''
    for table in tables:
        pairs = projections[table]
        export += f"SELECT '{table}' AS tbl, JSON_OBJECT({pairs}) AS row_json FROM `seed_{table}`;\n"
    result = query(work + sql + "\nSELECT 'FIRST';\n" + export + sql +
                   "\nSELECT 'SECOND';\n" + export, database=database, xml=False)
    first, second = result.split('SECOND\nSECOND\n')
    first = first.split('FIRST\nFIRST\n')[1]
    assert first == second, 'Migration is not idempotent'
    after = {t: [] for t in tables}
    for line in first.splitlines():
        if line == 'tbl\trow_json':
            continue
        table, row = line.split('\t', 1)
        after[table].append(json.loads(row))
    normalize = lambda rows: Counter(json.dumps({k: None if v is None else str(v) for k, v in r.items()},
                                               sort_keys=True) for r in rows)
    retired = retired_ids | {-x for x in retired_ids}
    def affected(table, row):
        if table == 'trainer_spell':
            return int(row['SpellId']) in retired_ids | first_levels.keys()
        if table == 'spell_ranks':
            return int(row['spell_id']) in retired_ids | all_ranks
        if table == 'character_action':
            return int(row['type']) == 0 and int(row['action']) in retired_ids
        key = {'spell_script_names': 'spell_id', 'spell_proc': 'SpellId', 'spell_bonus_data': 'entry',
               'spell_scripts': 'id', 'spell_dbc': 'ID', 'playercreateinfo_spell_custom': 'Spell',
               'spell_linked_spell': 'spell_trigger', 'spell_threat': 'entry', 'spell_custom_attr': 'spell_id',
               'spell_group': 'spell_id'}.get(table, 'spell')
        return int(row[key]) in retired | (all_ranks | {-x for x in all_ranks} if database == 'World' else set())
    for table in tables:
        original = [r for r in before[table] if not affected(table, r)]
        actual = [r for r in after[table] if not affected(table, r) and int(r.get('guid', 0)) != 4294967294]
        assert normalize(original) == normalize(actual), ('Unrelated rows changed', table)
    if database == 'World':
        ranks = {(int(r['first_spell_id']), int(r['spell_id']), int(r['rank'])) for r in after['spell_ranks']
                 if int(r['spell_id']) in retired_ids | all_ranks}
        assert ranks == {(chain[0], spell, rank) for chain in chains
                         for rank, spell in enumerate(chain, 1)}
        for spell, level in first_levels.items():
            trainers = [r for r in after['trainer_spell'] if int(r['SpellId']) == spell]
            assert trainers and all(int(r['ReqLevel']) == level and all(int(r['ReqAbility' + str(i)]) == 0
                                                                   for i in (1, 2, 3)) for r in trainers)
        assert not any(int(r['SpellId']) in retired_ids or any(int(r['ReqAbility' + str(i)]) in retired_ids
                   for i in (1, 2, 3)) for r in after['trainer_spell'])
        assert any(int(r['SpellId']) == -601347 for r in after['spell_proc'])
        bindings = {(int(r['spell_id']), r['ScriptName']) for r in after['spell_script_names']}
        assert {(-601347, 'spell_warl_seed_of_corruption_dummy'),
                (-601418, 'spell_warl_seed_of_corruption_damage')} <= bindings
        assert set(required_bindings or ()) <= bindings
        bonus = {int(r['entry']): r for r in after['spell_bonus_data']}
        for chain in chains:
            if expected_bonus and chain[0] in expected_bonus:
                for spell in chain:
                    row = bonus.get(spell, bonus[chain[0]])
                    values = tuple(float(row[k]) for k in ('direct_bonus', 'dot_bonus', 'ap_bonus', 'ap_dot_bonus'))
                    assert all(math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-8)
                               for a, b in zip(values, expected_bonus[chain[0]])), (spell, values)
        for table in ('spell_script_names', 'spell_proc', 'spell_bonus_data'):
            key = {'spell_script_names': 'spell_id', 'spell_proc': 'SpellId', 'spell_bonus_data': 'entry'}[table]
            assert not any(int(r[key]) in retired for r in after[table])
    else:
        assert not any(affected(t, r) for t, rows in after.items() for r in rows)
        assert [int(r['spell']) for r in after['character_spell'] if int(r['guid']) == 4294967294] == [601347]
        fixture = [r for r in after['character_action'] if int(r['guid']) == 4294967294]
        assert len(fixture) == 2 and {int(r['type']) for r in fixture} == {0, 128}
    (out / (database + '-sql-check.txt')).write_text('Install, repeat install, and unrelated-row checks passed.\n')
    print(database, 'SQL verified on temporary tables', flush=True)
    return after


def main(out, package_name='SeedLevel20', patcher=None, checker=None, extra_sql_files=(), readme=None):
    assert not out.exists(), 'Use a fresh directory'
    out.mkdir(parents=True)
    package = out / package_name
    package.mkdir()
    (checker or sql_check)(WORLD, 'World', out)
    (checker or sql_check)(CHARACTERS, 'Character', out)
    patch = CLIENT / 'Data/Patch-I.mpq'
    manifest = {'live_data_modified': False, 'build_required': True, 'gameplay_verified': False, 'files': {}}
    with Archive(patch) as archive:
        for label in ('server', 'client'):
            destination = package / label / 'DBFilesClient'
            destination.mkdir(parents=True)
            for name in ('Spell', 'SkillLineAbility'):
                data = ((SERVER / ('Data/dbc/' + name + '.dbc')).read_bytes() if label == 'server'
                        else archive.read('DBFilesClient\\' + name + '.dbc'))
                changed = (patcher or patch_dbc)(data, name)
                (destination / (name + '.dbc')).write_bytes(changed)
                manifest['files'][label + '/' + name + '.dbc'] = {'before': sha(data), 'after': sha(changed)}
        print('DBC payloads verified; reading archive inventory', flush=True)
        inventory = archive.inventory()
    staged = out / 'Patch-I.mpq'
    shutil.copy2(patch, staged)
    with Archive(staged, writable=True) as archive:
        for name in ('Spell', 'SkillLineAbility'):
            archive.add('DBFilesClient\\' + name + '.dbc', package / 'client/DBFilesClient' / (name + '.dbc'))
    with Archive(staged) as archive:
        after = archive.inventory()
    allowed = {'dbfilesclient\\spell.dbc:0', 'dbfilesclient\\skilllineability.dbc:0', '(listfile):0', '(attributes):0'}
    assert inventory.keys() == after.keys()
    assert all(v == after[k] for k, v in inventory.items() if k not in allowed)
    for name in ('Spell', 'SkillLineAbility'):
        member_hash = after['dbfilesclient\\' + name.lower() + '.dbc:0']['sha256']
        assert member_hash == manifest['files']['client/' + name + '.dbc']['after']
    manifest['preserved_archive_members'] = len(set(inventory) - allowed)
    manifest['staged_archive'] = str(staged)
    manifest['archive_before_sha256'] = sha(patch.read_bytes())
    manifest['archive_after_sha256'] = sha(staged.read_bytes())
    for path in (WORLD, CHARACTERS, *extra_sql_files):
        shutil.copy2(path, package / path.name)
    for name in ('README.md',):
        shutil.copy2(readme or Path(__file__).with_name(name), package / name)
    (package / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (out / 'archive-before.json').write_text(json.dumps(inventory))
    shutil.make_archive(str(out / package_name), 'zip', package)
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    main(parser.parse_args().output)
