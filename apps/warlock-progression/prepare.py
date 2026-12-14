"""Prepare a combined Warlock progression release, including the pending Seed correction."""
import argparse
import json
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'apps/seed-rank-one'))
import prepare as seed
from audit import DBC, SERVER, CLIENT, Archive, query

INCINERATE = [601342, 601343, 601344, 29722, 32231, 47837, 47838]
SHADOWFLAME = [601356, 601357, 601358, 601359, 47897, 61290]
SHADOWFLAME_DOT = [601427, 601428, 601429, 601430, 47960, 61291]
CHAINS = [seed.CAST, seed.DAMAGE, INCINERATE, SHADOWFLAME, SHADOWFLAME_DOT]
RETIRED = seed.RETIRED | set(range(601339, 601342)) | set(range(601352, 601356)) | set(range(601423, 601427))
LEVELS = {702: 6, 601347: 20, 601342: 30, 601356: 40}
BONUS = {601347: (0, .25, 0, 0), 601418: (.2129, 0, 0, 0), 601342: (.714, 0, 0, 0),
         601356: (.1064, 0, 0, 0), 601427: (0, .0667, 0, 0)}
WORLD = ROOT / 'data/sql/updates/pending_db_world/rev_1790631000_warlock_progression_zz_custom.sql'
CHARACTERS = ROOT / 'data/sql/updates/pending_db_characters/rev_1790631001_warlock_retired_ranks_zz_custom.sql'


def patch(data, name):
    dbc = DBC(data)
    expected = {i: r.copy() for i, r in dbc.rows.items()}
    if name == 'Spell':
        assert dbc.fields == 234
        offsets = {rank: next(r[153:169] for r in dbc.rows.values()
                             if dbc.string(r[153]) == f'Rank {rank}') for rank in range(1, 9)}
        for chain in CHAINS:
            for rank, spell in enumerate(chain, 1):
                assert dbc.string(dbc.rows[spell][136]) in ('Seed of Corruption', 'Incinerate', 'Shadowflame')
                expected[spell][153:169] = offsets[rank]
            levels = [dbc.rows[spell][38] for spell in chain]
            assert all(a < b for a, b in zip(levels, levels[1:])), levels
        expected[702][38:40] = [6, 6]
        for spell in RETIRED:
            expected.pop(spell, None)
        for spell, level in LEVELS.items():
            assert expected[spell][38:40] == [level, level]
        for i, row in expected.items():
            # 136-203 contain string offsets and locale flags, not spell links.
            assert not any(v in RETIRED for n, v in enumerate(row) if not 136 <= n <= 203), i
            for column in (170, 187):
                assert not any(re.search(r'\$' + str(old) + r'\D', dbc.string(row[column])) for old in RETIRED), i
    else:
        assert name == 'SkillLineAbility' and dbc.fields == 14
        expected = {i: r for i, r in expected.items() if r[2] not in RETIRED}
        assert not any(r[8] in RETIRED for r in expected.values())
    result = struct.pack('<4s4I', b'WDBC', len(expected), dbc.fields, dbc.fields * 4, len(dbc.strings))
    result += b''.join(struct.pack('<' + 'I' * dbc.fields, *r) for r in expected.values()) + dbc.strings
    checked = DBC(result)
    assert checked.rows == expected and checked.strings == dbc.strings
    if name == 'Spell':
        for chain in CHAINS:
            for rank, spell in enumerate(chain, 1):
                assert checked.string(checked.rows[spell][153]) == f'Rank {rank}'
    return bytes(result)


def check(path, database, out):
    extra = WORLD if database == 'World' else CHARACTERS
    after = seed.sql_check(path, database, out, extra_sql=extra.read_text(), retired_ids=RETIRED,
                          chains=CHAINS, first_levels=LEVELS,
                          required_bindings={(-601356, 'spell_warl_shadowflame')}, expected_bonus=BONUS)
    if database == 'World':
        links = {(int(r['spell_trigger']), int(r['spell_effect']), int(r['type'])) for r in after['spell_linked_spell']}
        assert {(-spell, -63311, 0) for spell in SHADOWFLAME_DOT} <= links
        assert not any(abs(trigger) in RETIRED or abs(effect) in RETIRED for trigger, effect, _ in links)
        dbc = DBC(patch((SERVER / 'Data/dbc/Spell.dbc').read_bytes(), 'Spell'))
        roots = {int(r['spell_id']): int(r['first_spell_id']) for r in after['spell_ranks']}
        unlocks = []
        for row in after['trainer_spell']:
            if int(row['TrainerId']) != 31:
                continue
            spell = int(row['SpellId'])
            if roots.get(spell, spell) != spell:
                continue
            assert spell in dbc.rows, spell
            assert int(row['ReqLevel']) <= 60 and dbc.rows[spell][39] <= 60, row
            unlocks.append(dict(id=spell, name=dbc.string(dbc.rows[spell][136]), level=int(row['ReqLevel'])))
        unlocks.sort(key=lambda row: (row['level'], row['id']))
        (out / 'trainer-unlocks.json').write_text(json.dumps(unlocks, indent=2))
        print('Every full-catalog ability has its first rank available by level 60', flush=True)


def audit():
    columns = query("SELECT TABLE_NAME,COLUMN_NAME FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA=DATABASE() AND DATA_TYPE IN ('int','mediumint','bigint') "
                    "AND (TABLE_NAME LIKE 'spell%' OR TABLE_NAME LIKE '%trainer%' "
                    "OR TABLE_NAME LIKE 'playercreateinfo%' OR TABLE_NAME IN "
                    "('conditions','smart_scripts','disables','item_template','quest_template'))")
    groups = {}
    for column in columns:
        groups.setdefault(column['TABLE_NAME'], []).append(column['COLUMN_NAME'])
    ids = ','.join(map(str, sorted(RETIRED | {-x for x in RETIRED})))
    result = {}
    for table, cols in groups.items():
        rows = query('SELECT * FROM `' + table + '` WHERE ' + ' OR '.join(
            '`' + c + '` IN (' + ids + ')' for c in cols))
        if rows:
            result[table] = rows
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--audit', action='store_true')
    args = parser.parse_args()
    if args.audit:
        audit()
    else:
        assert args.output
        seed.main(args.output, package_name='WarlockProgression', patcher=patch, checker=check,
                  extra_sql_files=(WORLD, CHARACTERS), readme=Path(__file__).with_name('README.md'))
