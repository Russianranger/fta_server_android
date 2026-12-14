"""Check every staged spell definition against the script contracts and existing native references."""
import json
from pathlib import Path
from data import BINDINGS, BURSTS, DBC, ITEMS, ROOT, REPO, SPELL_IDS, spell_rows


def main():
    staged = json.loads((ROOT/'Staged_Data.json').read_text())
    reference_root = Path(r'F:\Desktop\Dinklepack\Data\dbc')
    references = {}
    for name in ('SpellDuration','SpellRadius','SpellVisual','SpellIcon'):
        references[name] = set(DBC(name,(reference_root/(name+'.dbc')).read_bytes()).rows)
    cpp = (REPO/'src/server/scripts/Custom/artifact_arsenal.cpp').read_text()
    for script in set(BINDINGS.values()):
        assert f'class {script} :' in cpp and f'RegisterSpellScript({script});' in cpp,script
    checks = 0
    for entry in staged['entries']:
        candidate = Path(entry['candidate'])
        raw = (candidate.parent/'DBFilesClient/Spell.dbc').read_bytes() if entry['kind'] == 'client-archive' else (
            candidate.read_bytes())
        table = DBC('Spell',raw)
        wanted = {r['ID']:r for r in spell_rows(table)}
        assert set(wanted) == set(SPELL_IDS)
        for sid,row in wanted.items():
            assert table.rows[sid] == row,(entry['target'],sid)
            for key,name in (('DurationIndex','SpellDuration'),('SpellIconID','SpellIcon'),
                ('SpellVisualID[0]','SpellVisual')):
                assert row[key] == 0 or row[key] in references[name],(sid,key,row[key])
            for index in range(3):
                radius = row[f'EffectRadiusIndex[{index}]']
                assert not radius or radius in references['SpellRadius']
                assert not row[f'EffectTriggerSpell[{index}]'], 'All trigger routing is explicit in scripts'
            assert row['BaseLevel'] == row['SpellLevel'] == 1
            if sid in BURSTS:
                assert row['Effect[0]'] == 2 and row['ImplicitTargetA[0]'] == 16
                assert row['AttributesExC'] & 0x10000 and row['AttributesExD'] & 0x800000
                assert row['MaxTargets'] == 0, 'Script must filter before selecting its five targets'
            checks += 1
    expected = json.loads((ROOT/'Expected_Items.json').read_text())
    assert set(map(int,expected)) == set(ITEMS)
    assert all(row['ItemLevel'] == 296 and row['Quality'] == 6 and row['RequiredLevel'] == 0
        for row in expected.values())
    report = dict(passed=True,recipient_spell_checks=checks,new_spells=len(SPELL_IDS),
        registered_scripts=len(set(BINDINGS.values())),bindings=len(BINDINGS),
        native_visual_icon_duration_radius_references_valid=True,
        proc_recursion_suppression=True,required_level=0,item_level=296,rendered_gameplay_verified=False)
    (ROOT/'Reports/Data_Validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',checks,'recipient spell contracts, native references and all three artifact item budgets')


if __name__ == '__main__':
    main()
