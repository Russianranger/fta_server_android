"""Read-only snapshot of glyph items, recipes, materials, trainer data and client DBCs."""
import json
from common import CLIENT, DBC, SERVER, WORK, query, sha
from archive import Archive


def save(name, data):
    (WORK / (name + '.json')).write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def main():
    sql = {
        'glyphs': "SELECT entry,name,class,subclass,RequiredLevel,AllowableClass,spellid_1,"
                  "spellid_2,spellid_3,spellid_4,spellid_5 FROM item_template "
                  "WHERE class=16 ORDER BY entry",
        'trainers': 'SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId',
        'trainer_npcs': 'SELECT ct.*,c.name,c.subname,c.npcflag FROM creature_default_trainer ct '
                        'JOIN creature_template c ON c.entry=ct.CreatureId '
                        'WHERE ct.TrainerId IN (119,120,121) ORDER BY ct.CreatureId',
        'trainer_defs': 'SELECT * FROM trainer ORDER BY Id',
        'spell_overrides': 'SELECT * FROM spell_dbc ORDER BY ID',
        'skill_overrides': 'SELECT * FROM skilllineability_dbc ORDER BY ID',
        'materials': "SELECT entry,name,RequiredSkill,RequiredSkillRank,RequiredLevel FROM item_template "
                     "WHERE name LIKE '%Ink%' OR name LIKE '%Pigment%' OR name LIKE '%Parchment%' "
                     "OR entry=39505 ORDER BY entry",
        'glyph_named': "SELECT entry,name,class,RequiredLevel,spellid_1 FROM item_template "
                       "WHERE name LIKE 'Glyph of %' AND class<>16 ORDER BY entry",
        'milling': 'SELECT m.*,i.name AS herb FROM milling_loot_template m '
                   'JOIN item_template i ON i.entry=m.Entry ORDER BY m.Entry,m.Item',
        'milling_references': 'SELECT * FROM reference_loot_template '
                              'WHERE Entry BETWEEN 11900 AND 11911 ORDER BY Entry,Item',
        'vendors': 'SELECT n.entry,n.item,c.name,c.subname FROM npc_vendor n '
                   'JOIN creature_template c ON c.entry=n.entry WHERE n.item IN (39354,10648,39501,39505)',
    }
    for name, statement in sql.items():
        try:
            rows = query(statement)
            save(name, rows)
            print(name, len(rows))
        except RuntimeError as exc:
            print(name, str(exc)[:250])
    for table in ['trainer_spell', 'creature_default_trainer', 'spell_dbc', 'skilllineability_dbc']:
        try:
            (WORK / (table + '.ddl')).write_text(query('SHOW CREATE TABLE `' + table + '`')[0]
                                                ['Create Table'], encoding='utf-8')
        except RuntimeError:
            pass
    hashes = []
    for filename in ['Spell.dbc', 'SkillLineAbility.dbc', 'GlyphProperties.dbc', 'Item.dbc']:
        data = (SERVER / 'Data/dbc' / filename).read_bytes()
        dbc = DBC(data)
        (WORK / 'baseline/server').mkdir(parents=True, exist_ok=True)
        (WORK / 'baseline/server' / filename).write_bytes(data)
        hashes.append(dict(source='server', file=filename, sha256=sha(data), rows=len(dbc.rows),
                           maximum_id=max(dbc.rows)))
    for patch in sorted((CLIENT / 'Data').glob('patch*.mpq')) + list((CLIENT / 'Data/enUS').glob('patch*.mpq')):
        with Archive(patch) as archive:
            for filename in ['Spell.dbc', 'SkillLineAbility.dbc', 'GlyphProperties.dbc']:
                member = 'DBFilesClient\\' + filename
                data = archive.read(member) if archive.has(member) else None
                if data:
                    hashes.append(dict(source=str(patch), file=filename, sha256=sha(data)))
                    dest = WORK / 'baseline' / patch.parent.name / patch.name
                    dest.mkdir(parents=True, exist_ok=True)
                    (dest / filename).write_bytes(data)
    save('dbc_sources', hashes)
    print(json.dumps(hashes, indent=2))
    spells = DBC((WORK / 'baseline/server/Spell.dbc').read_bytes())
    skills = DBC((WORK / 'baseline/server/SkillLineAbility.dbc').read_bytes())
    inscription = []
    for skill in skills.rows.values():
        if skill[1] != 773:
            continue
        spell = spells.rows.get(skill[2])
        if spell:
            inscription.append(dict(id=spell[0], name=spells.string(spell[136]), skill=skill,
                                     reagents=spell[52:68], effects=spell[71:74], items=spell[107:110]))
    save('inscription', inscription)
    print('Inscription abilities:', len(inscription))


if __name__ == '__main__':
    main()
