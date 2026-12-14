"""Verify staged identities, modifier masks, acquisition gates and real MySQL round trips."""
from pathlib import Path
import re
import sys

from catalog import GLYPHS, HELPERS, REPO, ROOT, VENDORS
from author import MIGRATION, NAMES, SERVER_DBC, patch
from glyph_common import load, query, save, sha
from native_io import DBC


def main():
    data = load(ROOT / 'Manifest.json')
    items = load(ROOT / 'Payload/Items.json')
    spells = DBC('Spell', (ROOT / 'Payload/dbc/Spell.dbc').read_bytes())
    properties = DBC('GlyphProperties', (ROOT / 'Payload/dbc/GlyphProperties.dbc').read_bytes())
    skills = DBC('SkillLineAbility', (ROOT / 'Payload/dbc/SkillLineAbility.dbc').read_bytes())
    native_items = DBC('Item', (ROOT / 'Payload/dbc/Item.dbc').read_bytes())
    item_map = {int(r['entry']): r for r in items}
    assert len(GLYPHS) == 28 and sum(g['major'] for g in GLYPHS) == 19
    for g in GLYPHS:
        glyph, recipe, craft = item_map[g['item']], item_map[g['recipe']], spells.rows[g['craft']]
        assert int(glyph['spellid_1']) == g['application']
        assert spells.rows[g['application']]['EffectMiscValue[0]'] == g['property']
        assert properties.rows[g['property']]['SpellID'] == g['aura']
        assert properties.rows[g['property']]['GlyphSlotFlags'] == (0 if g['major'] else 1)
        assert int(glyph['AllowableClass']) == 1 << (g['character_class'] - 1)
        assert int(recipe['RequiredSkill']) == 773 and int(recipe['RequiredSkillRank']) == g['skill']
        assert int(recipe['spellid_1']) == 483 and int(recipe['spellid_2']) == g['craft']
        assert int(recipe['spelltrigger_2']) == 6 and int(recipe['bonding']) == 1
        assert native_items.rows[g['recipe']]['SubclassID'] == 0
        assert craft['EffectItemType[0]'] == g['item'] and craft['Effect[0]'] == 24
        assert {craft[f'Reagent[{i}]'] for i in range(8)} <= {0, 43124, 43125, 39501}
        assert skills.rows[g['skill_ability']]['AcquireMethod'] == 0, 'Do not bypass reputation recipes'
        assert skills.rows[g['skill_ability']]['MinSkillLineRank'] == g['skill']
        gates = [r for r in data['conditions'] if r['SourceEntry'] == g['recipe']]
        assert {(r['SourceGroup'], r['ConditionValue1']) for r in gates} == set(map(tuple, g['vendors']))
        for gate in gates:
            ranks = [rank for rank in range(8) if gate['ConditionValue2'] & (1 << rank)]
            assert ranks == ([6, 7] if g['major'] else [5, 6, 7])
    for name in NAMES:
        raw = (ROOT / 'Before/dbc' / (name + '.dbc')).read_bytes()
        actual = (ROOT / 'Payload/dbc' / (name + '.dbc')).read_bytes()
        assert patch(name, raw, items) == actual, ('Reproducibility', name)
    for aura, slot, spell, expected in (
        (985101, 1, 6343, -50), (985120, 1, 19263, 30000),
        (985123, 1, 979610, 5), (985123, 2, 979610, 15000), (985127, 1, 979634, 10),
        (985527, 0, 6353, -200), (985528, 0, 2912, -20), (985529, 0, 5176, -20)):
        row, target = spells.rows[aura], spells.rows[spell]
        mask = [row[f'EffectSpellClassMask{"ABC"[slot]}[{i}]'] for i in range(3)]
        assert any(mask[i] & target[f'SpellClassMask[{i}]'] for i in range(3)), (aura, mask)
        assert row['SpellClassSet'] == target['SpellClassSet']
        assert row[f'EffectBasePoints[{slot}]'] + row[f'EffectDieSides[{slot}]'] == expected
    assert spells.rows[HELPERS['SEARING_STACK']]['CumulativeAura'] == 3
    assert all(spells.rows[HELPERS[k]]['ProcCharges'] == 1
               for k in ('SEARING_STACK', 'TURNING_STARFIRE', 'TURNING_WRATH'))
    radii = DBC('SpellRadius', (SERVER_DBC / 'SpellRadius.dbc').read_bytes())
    assert radii.rows[9]['Radius'] == 20 and radii.rows[13]['Radius'] == 10
    assert spells.rows[HELPERS['FAULTS_SLOW']]['SpellVisualID[0]'] == spells.rows[3600]['SpellVisualID[0]']
    assert spells.rows[HELPERS['FAULTS_SLOW']]['EffectBasePoints[0]'] + 1 == -30
    for binding in data['bindings']:
        sid = abs(binding['spell_id'])
        assert sid in spells.rows, binding
        if binding['spell_id'] < 0:
            rank = query('SELECT first_spell_id FROM spell_ranks WHERE spell_id=' + str(sid))
            assert rank and int(rank[0]['first_spell_id']) == sid, binding
    vendors = sorted({vendor for group in VENDORS.values() for vendor, faction in group})
    present = query('SELECT entry,name,npcflag FROM creature_template WHERE entry IN (' +
                    ','.join(map(str, vendors)) + ')')
    assert len(present) == len(vendors) and all(int(r['npcflag']) & 128 for r in present)
    pigment = query('SELECT * FROM reference_loot_template WHERE Entry IN (11912,11913,11914)')
    assert {39342, 43108} <= {int(r['Item']) for r in pigment}
    sql = MIGRATION.read_text(encoding='utf-8')
    assert sha(sql.encode()) == data['migration_sha256']
    assert not any(len(line) > 120 or line.rstrip() != line for line in sql.splitlines())
    assert '`SpellClassMask_3`' in sql and 'INSERT INTO `spell_dbc`' not in sql
    # Connection-local tables shadow production names. The migration never touches live rows here.
    tables = ('item_template', 'npc_vendor', 'conditions', 'spell_script_names', 'spell_dbc')
    setup = ''
    for table in tables:
        setup += f'CREATE TEMPORARY TABLE `outland_original_{table}` LIKE `{table}`;\n'
        setup += f'INSERT INTO `outland_original_{table}` SELECT * FROM `{table}` LIMIT 3;\n'
        if table == 'spell_dbc':
            setup += 'DELETE FROM `outland_original_spell_dbc`;\n'
            setup += 'INSERT INTO `outland_original_spell_dbc` SELECT * FROM `spell_dbc` WHERE `ID`=979610;\n'
        setup += f'CREATE TEMPORARY TABLE `{table}` LIKE `outland_original_{table}`;\n'
        setup += f'INSERT INTO `{table}` SELECT * FROM `outland_original_{table}`;\n'
    inspections = {
        'items': 'SELECT * FROM `item_template` ORDER BY `entry`',
        'vendors': 'SELECT * FROM `npc_vendor` ORDER BY `entry`,`item`,`ExtendedCost`',
        'conditions': 'SELECT * FROM `conditions` ORDER BY `SourceGroup`,`SourceEntry`,`ConditionTypeOrReference`',
        'scripts': 'SELECT * FROM `spell_script_names` ORDER BY `spell_id`,`ScriptName`',
        'override': 'SELECT * FROM `spell_dbc` ORDER BY `ID`',
    }
    selection = '\n'.join(f"SELECT '{key}';\n{statement};" for key, statement in inspections.items())
    output = query(setup + sql + "SELECT 'FIRST_APPLY';\n" + selection + '\n' + sql +
                   "SELECT 'SECOND_APPLY';\n" + selection, xml=False)
    first, second = output.split('FIRST_APPLY\nFIRST_APPLY\n', 1)[1].split('SECOND_APPLY\nSECOND_APPLY\n')
    assert first == second, 'Migration is not idempotent'
    (ROOT / 'Reports').mkdir(exist_ok=True)
    (ROOT / 'Reports/SQL_Temporary_Roundtrip.txt').write_text(output, encoding='utf-8', newline='\n')
    save(ROOT / 'Reports/Staged_Verification.json', dict(passed=True, glyphs=28, majors=19, minors=9,
        vendor_recipes=len(data['vendors']), vendors=present, no_new_spell_overrides=True,
        mysql_roundtrip=True, mysql_idempotent=True, native_data_reproduced=True,
        tbc_pigment_sources=sorted({int(r['Item']) for r in pigment}), compiled=False, live_gameplay_tested=False))
    print('PASS: staged glyph graph, TBC materials, reputation masks, script ranks and MySQL idempotence', flush=True)


if __name__ == '__main__':
    main()
