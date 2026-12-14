"""Append vanilla recipes without changing any existing spell or skill record."""
import json
from collections import Counter
from common import DBC, ROOT, WORK, sha

SQL_NAME = 'rev_1790180000_vanilla_glyph_recipes_zz_custom.sql'
TRAINERS = (119, 120, 121)
EXCLUDED_CUSTOM = {841105, 841106, 842752, 843374, 845604, 845770}
# Minimum skill, common ink, optional rare ink and its minimum skill.
INKS = [(35, 39469, 0, 0), (75, 39774, 43115, 85), (100, 43116, 43117, 125),
        (150, 43118, 43119, 175), (200, 43120, 43121, 225), (250, 43122, 43123, 275)]


def load(name):
    return json.loads((WORK / (name + '.json')).read_text(encoding='utf-8'))


def build():
    spells = DBC((WORK / 'baseline/server/Spell.dbc').read_bytes())
    skills = DBC((WORK / 'baseline/server/SkillLineAbility.dbc').read_bytes())
    properties = DBC((WORK / 'baseline/server/GlyphProperties.dbc').read_bytes())
    items = DBC((WORK / 'baseline/server/Item.dbc').read_bytes())
    trainers = load('trainers')
    abilities = {r[2]: r for r in skills.rows.values() if r[1] == 773}
    crafts = {}
    for row in spells.rows.values():
        if row[71:74] == [24, 0, 0]:
            crafts.setdefault(row[107], []).append(row)
    reserved_spells = set(spells.rows) | {int(r['ID']) for r in load('spell_overrides')}
    reserved_skills = set(skills.rows) | {int(r['ID']) for r in load('skill_overrides')}
    manifest, excluded, additions, skill_additions, trainer_rows = [], [], [], [], []
    for item in load('glyphs'):
        entry = int(item['entry'])
        if entry in EXCLUDED_CUSTOM or not item['name'].startswith('Glyph of '):
            excluded.append(dict(item=entry, name=item['name'], reason='Unimplemented custom glyph'
                                 if entry in EXCLUDED_CUSTOM else 'Deprecated or NPC/test item'))
            continue
        apply = spells.rows.get(int(item['spellid_1']))
        assert apply and apply[71] == 74 and apply[110] in properties.rows, item
        glyph = properties.rows[apply[110]]
        assert glyph[1] in spells.rows and entry in items.rows
        assert int(item['RequiredLevel']) <= 60
        donors = sorted(crafts.get(entry, []), key=lambda r: (r[0] not in abilities, r[0]))
        donor = donors[0] if donors else spells.rows[57228]
        old_skills = [int(t['ReqSkillRank']) for t in trainers if int(t['SpellId']) == donor[0]
                      and int(t['ReqSkillLine']) == 773]
        ability = abilities.get(donor[0])
        original_skill = min(old_skills) if old_skills else max(75, ability[11] - 5) if ability else (
            75 if glyph[2] == 1 else 300)
        # Preserve the relative order of the original 75..425 profession progression.
        rank = max(50, min(300, 5 * round((50 + (original_skill - 75) * 250 / 350) / 5)))
        _, ink, rare, rare_rank = max(t for t in INKS if t[0] <= rank)
        parchment = 39354 if rank < 100 else 10648 if rank < 200 else 39501
        reagents = [(ink, 1), (parchment, 1)]
        if glyph[2] == 0 and rare and rank >= rare_rank:
            reagents.insert(1, (rare, 1))
        spell_id = 210001 + len(manifest)
        skill_id = 34001 + len(manifest)
        assert 200000 < spell_id < 2 ** 24 < 2 ** 31
        assert spell_id not in reserved_spells and skill_id not in reserved_skills
        row = donor.copy()
        row[0] = spell_id
        row[37:40] = [0, 0, 0]
        row[52:68] = [0] * 16
        for slot, (reagent, count) in enumerate(reagents):
            row[52 + slot], row[60 + slot] = reagent, count
        row[107] = entry
        row[74] = 1
        row[80] = 0
        # Each locale falls back to the existing item's English name; no wrong donor text.
        row[136:204] = [0] * 68
        row[136] = spells.add_string(item['name'])
        row[152] = donor[152]
        row[153] = spells.add_string('Azeroth')
        row[169] = donor[169]
        assert row[71:74] == [24, 0, 0] and row[74] == 1 and row[80] == 0
        assert row[222:224] == [121, 0] and row[4] & 32
        spells.rows[spell_id] = row
        skill = [skill_id, 773, spell_id, 0, 0, 0, 0, rank, 0, 0, rank + 30, rank + 10, 0, 0]
        skills.rows[skill_id] = skill
        additions.append(row)
        skill_additions.append(skill)
        cost = 100 if rank < 75 else 300 if rank < 100 else 500 if rank < 150 else (
            1000 if rank < 200 else 3000 if rank < 250 else 10000)
        for trainer in TRAINERS:
            trainer_rows.append([trainer, spell_id, cost, 773, rank, 0, 0, 0, 0, 0])
        manifest.append(dict(item=entry, name=item['name'], glyph=apply[110], glyph_type=glyph[2],
                             spell=spell_id, skill_line_ability=skill_id, skill=rank, yellow=rank + 10,
                             gray=rank + 30, reagents=reagents, money=cost, donor=donor[0],
                             existing_craft=bool(donors), existing_skill_link=bool(ability),
                             old_skill=original_skill))
    assert len(manifest) == 349 and len({r['item'] for r in manifest}) == 349
    out = WORK / 'output'
    (out / 'DBC').mkdir(parents=True, exist_ok=True)
    for filename, table in [('Spell.dbc', spells), ('SkillLineAbility.dbc', skills)]:
        (out / 'DBC' / filename).write_bytes(table.encode())
    first, last = manifest[0]['spell'], manifest[-1]['spell']
    delete = f'DELETE FROM `trainer_spell` WHERE `TrainerId` IN (119, 120, 121) ' \
             f'AND `SpellId` BETWEEN {first} AND {last};\n'
    sql = '-- Vanilla recipes for every usable glyph; requires the matching Spell and SkillLineAbility DBCs.\n'
    sql += '-- Existing recipes, discovery paths, glyph effects, and item requirements are preserved.\n'
    sql += delete + 'INSERT INTO `trainer_spell`\n'
    sql += '(`TrainerId`, `SpellId`, `MoneyCost`, `ReqSkillLine`, `ReqSkillRank`,\n'
    sql += ' `ReqAbility1`, `ReqAbility2`, `ReqAbility3`, `ReqLevel`, `VerifiedBuild`) VALUES\n'
    sql += ',\n'.join('(' + ', '.join(map(str, r)) + ')' for r in trainer_rows) + ';\n'
    sql_path = ROOT / 'data/sql/updates/pending_db_world' / SQL_NAME
    sql_path.write_text(sql, encoding='utf-8', newline='\n')
    (out / SQL_NAME).write_text(sql, encoding='utf-8', newline='\n')
    (out / 'rollback.sql').write_text('-- Remove only the new trainer recipes before restoring the DBCs.\n' + delete,
                                      encoding='utf-8', newline='\n')
    result = dict(recipes=manifest, excluded=excluded, trainer_rows=trainer_rows,
                  baseline_hashes={f: sha((WORK / 'baseline/server' / f).read_bytes())
                                   for f in ('Spell.dbc', 'SkillLineAbility.dbc')},
                  output_hashes={f: sha((out / 'DBC' / f).read_bytes())
                                 for f in ('Spell.dbc', 'SkillLineAbility.dbc')})
    (out / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    (ROOT / 'apps/vanilla-glyph-recipes/recipes.json').write_text(
        json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(recipes=len(manifest), trainer_rows=len(trainer_rows),
                          skills=dict(sorted(Counter(r['skill'] for r in manifest).items())),
                          primary_inks=Counter(r['reagents'][0][0] for r in manifest),
                          missing_craft=[r for r in manifest if not r['existing_craft']],
                          missing_link=[r['item'] for r in manifest if not r['existing_skill_link']]), indent=2))


if __name__ == '__main__':
    raise SystemExit('Superseded: use correct.py. The v1 generator creates unwanted duplicate recipes.')
