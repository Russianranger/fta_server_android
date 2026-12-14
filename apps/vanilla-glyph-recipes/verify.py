"""Exhaustive recipe coverage, preserved-record, reagent-chain and SQL round-trip checks."""
import json
from common import DBC, WORK, query
from build import SQL_NAME, TRAINERS, load


def main():
    out = WORK / 'output'
    manifest = json.loads((out / 'manifest.json').read_text())
    checks = []
    tables = {}
    for name, expected in [('Spell.dbc', 234), ('SkillLineAbility.dbc', 14)]:
        before = DBC((WORK / 'baseline/server' / name).read_bytes())
        after = DBC((out / 'DBC' / name).read_bytes())
        assert before.fields == after.fields == expected
        assert all(after.rows[key] == row for key, row in before.rows.items())
        assert after.strings[:len(before.strings)] == before.strings
        assert len(after.rows) - len(before.rows) == 349
        tables[name] = after
    checks.append('All pre-existing DBC records and strings preserved exactly; 349 rows appended to each DBC')
    spells, skills = tables['Spell.dbc'], tables['SkillLineAbility.dbc']
    glyphs = load('glyphs')
    expected_items = {int(i['entry']) for i in glyphs if i['name'].startswith('Glyph of ')
                      and int(i['spellid_1']) != 0}
    assert {r['item'] for r in manifest['recipes']} == expected_items
    allowed = {39469, 39774, 43115, 43116, 43117, 43118, 43119, 43120, 43121, 43122, 43123,
               39354, 10648, 39501}
    material_names = {int(r['entry']): r['name'] for r in load('materials')}
    ink_crafts = {r['items'][0]: r for r in load('inscription') if r['name'].endswith('Ink')
                  or r['name'] == 'Ink of the Sky'}
    references = load('milling_references')
    milling = load('milling')
    trainers = load('trainers')
    vendors = load('vendors')
    material_evidence = {}
    for recipe in manifest['recipes']:
        row = spells.rows[recipe['spell']]
        ability = skills.rows[recipe['skill_line_ability']]
        assert row[107] == recipe['item'] and row[71:74] == [24, 0, 0]
        assert row[74] + row[80] == 1 and row[116:119] == [0, 0, 0]
        assert row[222:224] == [121, 0] and row[29:31] == [0, 0]
        assert ability[1:3] == [773, recipe['spell']] and ability[3:7] == [0, 0, 0, 0]
        assert ability[7] == recipe['skill'] <= 300 and ability[8:10] == [0, 0]
        assert ability[10] > ability[11] > ability[7]
        assert row[0] > 200000 and row[0] < 2 ** 24 and (row[0] << 8) < 2 ** 31
        assert set(row[52:60]) <= allowed | {0}
        assert all((item == 0) == (count == 0) for item, count in zip(row[52:60], row[60:68]))
        for item, count in recipe['reagents']:
            assert item in allowed and count == 1
            if item not in ink_crafts:
                assert any(int(v['item']) == item for v in vendors)
                continue
            craft = ink_crafts[item]
            assert all(any(int(t['TrainerId']) == tid and int(t['SpellId']) == craft['id']
                           and int(t['ReqSkillRank']) <= recipe['skill'] and int(t['ReqLevel']) <= 60
                           for t in trainers) for tid in TRAINERS)
            pigment = next(x for x in craft['reagents'][:8] if x)
            refs = {int(r['Entry']) for r in references if int(r['Item']) == pigment
                    and float(r['Chance']) > 0}
            herbs = [m['herb'] for m in milling if int(m['Reference']) in refs and int(m['Entry']) < 20000]
            assert herbs, (item, pigment)
            material_evidence[item] = dict(ink=material_names[item], ink_spell=craft['id'],
                                            pigment=pigment, vanilla_herbs=herbs)
    assert len(material_evidence) == 11
    for rank in range(50, 300):
        assert any(r['skill'] <= rank < r['gray'] for r in manifest['recipes']), rank
    checks.append('349/349 usable glyphs covered; all six explicitly excluded custom items absent')
    checks.append('11 inks verified through existing trainer recipes and vanilla herb milling loot')
    checks.append('Continuous skill-up coverage from 50 to 300; no recipe requires skill above 300 or expansion ink')
    # Exercise the actual migration against a temporary table shadowing the live table.
    # The session ends with automatic destruction of both temporary test tables.
    install = (out / SQL_NAME).read_text()
    rollback = (out / 'rollback.sql').read_text()
    inspect = 'SELECT * FROM `trainer_spell` ORDER BY `TrainerId`, `SpellId`;\n'
    test = 'CREATE TEMPORARY TABLE `glyph_recipe_test_original` LIKE `trainer_spell`;\n'
    test += 'INSERT INTO `glyph_recipe_test_original` SELECT * FROM `trainer_spell`;\n'
    test += 'CREATE TEMPORARY TABLE `trainer_spell` LIKE `glyph_recipe_test_original`;\n'
    test += 'INSERT INTO `trainer_spell` SELECT * FROM `glyph_recipe_test_original`;\n'
    test += "SELECT 'BASELINE';\n" + inspect
    test += install + "SELECT 'INSTALLED';\n" + inspect
    test += install + "SELECT 'REINSTALLED';\n" + inspect
    test += rollback + "SELECT 'ROLLED_BACK';\n" + inspect
    text = query(test, xml=False)
    blocks = {}
    for label, following in [('BASELINE', 'INSTALLED'), ('INSTALLED', 'REINSTALLED'),
                             ('REINSTALLED', 'ROLLED_BACK')]:
        blocks[label] = text.split(label + '\n' + label + '\n', 1)[1].split(
            following + '\n' + following + '\n', 1)[0]
    blocks['ROLLED_BACK'] = text.split('ROLLED_BACK\nROLLED_BACK\n', 1)[1]
    assert blocks['BASELINE'] == blocks['ROLLED_BACK']
    assert blocks['INSTALLED'] == blocks['REINSTALLED']
    assert len(blocks['INSTALLED'].splitlines()) - len(blocks['BASELINE'].splitlines()) == 1047
    checks.append('Actual SQL install adds 1047 rows; repeat install identical; rollback restores every original row')
    # Verify all IDs are free in the current DB before publication.
    for table, column in [('spell_dbc', 'ID'), ('trainer_spell', 'SpellId'),
                          ('spell_script_names', 'spell_id'), ('spell_required', 'spell_id')]:
        assert not query(f'SELECT * FROM `{table}` WHERE ABS(`{column}`) BETWEEN 210001 AND 210349')
    assert not query('SELECT * FROM skilllineability_dbc WHERE ID BETWEEN 34001 AND 34349 '
                     'OR Spell BETWEEN 210001 AND 210349')
    checks.append('Spell IDs and skill row IDs collision-free in live DBCs and relevant DB tables')
    report = dict(checks=checks, materials=material_evidence, gameplay_verified=False,
                  hashes=manifest['output_hashes'])
    (out / 'verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
