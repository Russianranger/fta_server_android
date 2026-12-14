"""Stage approved class unlocks together with the earlier Warlock and Seed work."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('warlock_progression', ROOT / 'apps/warlock-progression/prepare.py')
warlock = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(warlock)
seed = warlock.seed
DBC, SERVER, query = warlock.DBC, warlock.SERVER, warlock.query
PLAN = json.loads(Path(__file__).with_name('plan.json').read_text())
WORLD = ROOT / 'data/sql/updates/pending_db_world/rev_1790632000_class_progression_zz_custom.sql'
CHARACTERS = ROOT / 'data/sql/updates/pending_db_characters/rev_1790632001_class_retired_ranks_zz_custom.sql'
MAPPING = {}
NEW_CHAINS = []
NEW_RETIRED = set()
LEVELS = dict(warlock.LEVELS)
for entry in PLAN:
    LEVELS[entry['first']] = entry['level']
    for old_key, new_key, chain_key in [('old', 'first', 'chain'), ('helper_old', 'helper_first', 'helper_chain')]:
        if old_key not in entry:
            continue
        old, new, chain = entry[old_key], entry[new_key], entry[chain_key]
        MAPPING[old] = new
        cut = chain.index(new)
        NEW_CHAINS.append(chain[cut:])
        NEW_RETIRED.update(chain[:cut])
RETIRED = warlock.RETIRED | NEW_RETIRED
CHAINS = warlock.CHAINS + NEW_CHAINS
BONUS = dict(warlock.BONUS)
BONUS.update({601326: (.571, 0, 0, 0), 601334: (.714, 0, 0, 0), 601363: (0, .09518, 0, 0),
              601368: (0, 0, 0, .01), 601376: (.672, 0, 0, 0), 601394: (.4286, 0, 0, 0),
              601404: (.2857, 0, 0, 0), 601413: (.5362, 0, 0, 0), 601434: (0, 0, .0837, 0)})
BINDINGS = {(-601434, 'spell_hun_volley_trigger'), (-601413, 'spell_pri_divine_hymn'),
            (-601404, 'spell_pri_mind_sear'), (-601394, 'spell_pri_shadow_word_death'),
            (-601376, 'spell_dru_nourish'), (-601363, 'spell_dru_lifebloom'),
            (-601334, 'spell_mage_arcane_blast'), (-601326, 'spell_sha_lava_burst_execute_bonus'),
            (-601356, 'spell_warl_shadowflame')}


def patch(data, name):
    dbc = DBC(warlock.patch(data, name))
    expected = {i: r.copy() for i, r in dbc.rows.items()}
    if name == 'Spell':
        offsets = {rank: next(r[153:169] for r in dbc.rows.values() if dbc.string(r[153]) == f'Rank {rank}')
                   for rank in range(1, 9)}
        for chain in NEW_CHAINS:
            for rank, spell in enumerate(chain, 1):
                expected[spell][153:169] = offsets[rank]
        for spell in NEW_RETIRED:
            expected.pop(spell, None)
    else:
        expected = {i: r for i, r in expected.items() if r[2] not in NEW_RETIRED}
    result = struct.pack('<4s4I', b'WDBC', len(expected), dbc.fields, dbc.fields * 4, len(dbc.strings))
    result += b''.join(struct.pack('<' + 'I' * dbc.fields, *r) for r in expected.values()) + dbc.strings
    after = DBC(result)
    assert after.rows == expected and after.strings == dbc.strings
    if name == 'Spell':
        for chain in CHAINS:
            levels = [after.rows[spell][38] for spell in chain]
            assert all(a < b for a, b in zip(levels, levels[1:]))
            for rank, spell in enumerate(chain, 1):
                assert after.string(after.rows[spell][153]) == f'Rank {rank}'
        for spell, level in LEVELS.items():
            assert after.rows[spell][38:40] == [level, level]
        for entry in PLAN:
            if 'helper_first' in entry:
                cast = entry['chain'][entry['chain'].index(entry['first']):]
                helper = entry['helper_chain'][entry['helper_chain'].index(entry['helper_first']):]
                assert len(cast) == len(helper)
                for spell, trigger in zip(cast, helper):
                    assert trigger in after.rows[spell][116:119], (spell, trigger)
                    assert after.rows[spell][38:40] == after.rows[trigger][38:40]
        for spell, row in after.rows.items():
            assert not any(v in RETIRED for n, v in enumerate(row) if not 136 <= n <= 203), spell
            for column in (170, 187):
                assert not any(re.search(r'\$' + str(old) + r'\D', after.string(row[column]))
                               for old in RETIRED), spell
    else:
        assert not any(r[2] in RETIRED or r[8] in RETIRED for r in after.rows.values())
    return bytes(result)


def check(path, database, out):
    extras = [warlock.WORLD, WORLD] if database == 'World' else [warlock.CHARACTERS, CHARACTERS]
    after = seed.sql_check(path, database, out, extra_sql='\n'.join(p.read_text() for p in extras),
                          retired_ids=RETIRED, chains=CHAINS, first_levels=LEVELS,
                          required_bindings=BINDINGS, expected_bonus=BONUS)
    if database != 'World':
        return
    before = json.loads((out / 'World-before.json').read_text())
    canonical = lambda rows: Counter(json.dumps(r, sort_keys=True) for r in rows)
    # Check exact retained metadata, not just whether a row exists at the new root.
    for table, key in [('spell_threat', 'entry'), ('spell_custom_attr', 'spell_id')]:
        expected = [r for r in before[table] if int(r[key]) not in RETIRED]
        assert canonical(after[table]) == canonical(expected), table
    expected_groups = [dict(r, spell_id=601302) if int(r['spell_id']) == 601300 else r
                       for r in before['spell_group']]
    assert canonical(after['spell_group']) == canonical(expected_groups)
    for table, key in [('spell_proc', 'SpellId'), ('spell_script_names', 'spell_id')]:
        current = after[table]
        for row in before[table]:
            spell = int(row[key])
            if abs(spell) in MAPPING:
                expected = dict(row)
                expected[key] = MAPPING[abs(spell)] * (-1 if spell < 0 else 1)
                assert expected in current, (table, expected)
    links = {(int(r['spell_trigger']), int(r['spell_effect']), int(r['type'])) for r in after['spell_linked_spell']}
    assert {(-spell, -63311, 0) for spell in warlock.SHADOWFLAME_DOT} <= links
    assert not any(abs(a) in RETIRED or abs(b) in RETIRED for a, b, _ in links)
    dbc = DBC(patch((SERVER / 'Data/dbc/Spell.dbc').read_bytes(), 'Spell'))
    roots = {int(r['spell_id']): int(r['first_spell_id']) for r in after['spell_ranks']}
    catalogs = {int(r['Id']): int(r['Requirement']) for r in query('SELECT * FROM trainer WHERE Type=0')}
    approved = {e['first']: e for e in PLAN}
    for row in after['trainer_spell']:
        spell = int(row['SpellId'])
        if spell in approved:
            assert catalogs[int(row['TrainerId'])] == approved[spell]['class']
            assert roots[spell] == spell and int(row['ReqLevel']) <= 60
    # Earlier work remains included, and unrelated spell families' rank tables remain exact.
    assert len(CHAINS) == 20 and len(RETIRED) == 62
    for entry in PLAN:
        assert dbc.string(dbc.rows[entry['first']][136]) == entry['name']
    summary = {'visible_unlocks': PLAN, 'rank_chains_checked': len(CHAINS), 'retired_spell_ids': sorted(RETIRED),
               'helper_pairing_verified': True, 'coefficients_preserved': True,
               'threat_custom_attributes_and_groups_verified': True, 'prior_warlock_seed_verified': True,
               'live_deployed': False, 'gameplay_verified': False}
    (out / 'verification.json').write_text(json.dumps(summary, indent=2) + '\n')
    print('20 rank chains checked, including prior Warlock/Seed; 62 retired IDs have no active references', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    seed.main(args.output, package_name='ClassProgression', patcher=patch, checker=check,
              extra_sql_files=(warlock.WORLD, warlock.CHARACTERS, WORLD, CHARACTERS),
              readme=Path(__file__).with_name('README.md'))
