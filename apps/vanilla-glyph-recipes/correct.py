"""Replace the over-broad v1 alternates with one directly trainable spell per glyph."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess

from archive import Archive
from common import CLIENT, DBC, ROOT, SERVER, WORK, query, sha

HERE = WORK / 'correction'
SQL_NAME = 'rev_1790181000_vanilla_glyph_trainers_deduplicate_zz_custom.sql'
ALLOWED = {39469, 39774, 43115, 43116, 43117, 43118, 43119, 43120, 43121, 43122, 43123,
           39354, 10648, 39501}
TRAINERS = (119, 120, 121)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8', newline='\n')


def trainer_delete(ids):
    sql = ('DELETE FROM `trainer_spell` WHERE `TrainerId` IN (119, 120, 121) '
           'AND `SpellId` BETWEEN 210001 AND 210349;\n')
    return sql + ''.join('DELETE FROM `trainer_spell` WHERE `TrainerId` IN (119, 120, 121) '
                         f'AND `SpellId` = {sid};\n' for sid in sorted(set(ids)))


def trainer_insert(rows):
    return ('INSERT INTO `trainer_spell`\n'
            '(`TrainerId`, `SpellId`, `MoneyCost`, `ReqSkillLine`, `ReqSkillRank`,\n'
            ' `ReqAbility1`, `ReqAbility2`, `ReqAbility3`, `ReqLevel`, `VerifiedBuild`) VALUES\n'
            + ',\n'.join('(' + ', '.join(map(str, row)) + ')' for row in rows) + ';\n')


def prepare():
    assert not (HERE / 'stage.json').exists(), 'Preserve the staged correction; use a new revision'
    HERE.mkdir(exist_ok=True)
    (HERE / 'before').mkdir(exist_ok=True)
    (HERE / 'DBC').mkdir(exist_ok=True)
    old = read_json(WORK / 'output/manifest.json')
    original = {name: DBC((WORK / 'baseline/server' / name).read_bytes())
                for name in old['output_hashes']}
    current = {}
    for name in old['output_hashes']:
        data = (SERVER / 'Data/dbc' / name).read_bytes()
        if (HERE / 'before' / name).exists():
            assert (HERE / 'before' / name).read_bytes() == data
        (HERE / 'before' / name).write_bytes(data)
        current[name] = DBC(data)
    spells, skills = current['Spell.dbc'], current['SkillLineAbility.dbc']
    abilities = {r[2]: r for r in original['SkillLineAbility.dbc'].rows.values() if r[1] == 773}
    trainers = query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
    discoveries = query('SELECT * FROM skill_discovery_template ORDER BY spellId,reqSpell')
    techniques = query('SELECT entry,RequiredSkillRank,spellid_2 FROM item_template WHERE class=9 '
                       'AND RequiredSkill=773')
    for name, data in [('trainers', trainers), ('discoveries', discoveries), ('techniques', techniques)]:
        save(HERE / 'before' / (name + '.json'), data)
    old_trainer = {(int(r['TrainerId']), int(r['SpellId'])): r for r in trainers}
    v1_spells = DBC((WORK / 'output/DBC/Spell.dbc').read_bytes())
    v1_skills = DBC((WORK / 'output/DBC/SkillLineAbility.dbc').read_bytes())
    for recipe in old['recipes']:
        assert spells.rows[recipe['spell']] == v1_spells.rows[recipe['spell']]
        assert skills.rows[recipe['skill_line_ability']] == v1_skills.rows[recipe['skill_line_ability']]
        del spells.rows[recipe['spell']]
        del skills.rows[recipe['skill_line_ability']]
    records, trainer_rows = [], []
    for recipe in old['recipes']:
        donor_id = recipe['donor']
        baseline = original['Spell.dbc'].rows[donor_id]
        if recipe['existing_craft']:
            assert spells.rows[donor_id] == baseline, 'Existing recipe was edited after v1'
        if recipe['existing_craft'] and donor_id in abilities:
            assert skills.rows[abilities[donor_id][0]] == abilities[donor_id]
        trained = [int(t['ReqSkillRank']) for t in trainers if int(t['SpellId']) == donor_id
                   and t['ReqSkillLine'] == '773']
        technique = [int(t['RequiredSkillRank']) for t in techniques if int(t['spellid_2']) == donor_id]
        discovered = [int(t['reqSkillValue']) for t in discoveries if int(t['spellId']) == donor_id
                      and int(t['reqSkillValue']) > 0]
        old_rank = min(trained or technique or discovered or [recipe['old_skill']])
        has_discovery = recipe['existing_craft'] and any(int(t['spellId']) == donor_id for t in discoveries)
        material_native = set(baseline[52:60]) <= ALLOWED | {0}
        mode = ('missing' if not recipe['existing_craft'] else
                'preserved' if old_rank <= 300 and material_native else 'converted')
        spell_id = donor_id if recipe['existing_craft'] else recipe['spell']
        rank = old_rank if old_rank <= 300 else min(300, 5 * round((225 + (old_rank - 300) * .6) / 5))
        assert 1 <= rank <= 300
        row = baseline.copy()
        row[0] = spell_id
        if mode != 'preserved':
            ink = 43122 if rank >= 250 else 43120 if rank >= 200 else 43118
            rare = 43123 if rank >= 275 else 43121 if 225 <= rank < 250 else 0
            reagents = [(ink, 1)]
            if recipe['glyph_type'] == 0 and rare:
                reagents.append((rare, 1))
            reagents.append((39501, 1))
            row[52:68] = [0] * 16
            for slot, (item, count) in enumerate(reagents):
                row[52 + slot], row[60 + slot] = item, count
        else:
            reagents = [(i, n) for i, n in zip(row[52:60], row[60:68]) if i]
        row[107] = recipe['item']
        if mode == 'missing':
            # Keep the one justified custom spell, without the v1 alternate-recipe rank label.
            row[136] = spells.add_string(recipe['name'])
            row[153:169] = [0] * 16
        spells.rows[spell_id] = row
        if recipe['existing_craft'] and donor_id in abilities:
            ability = abilities[donor_id].copy()
        else:
            ability = [recipe['skill_line_ability'], 773, spell_id, 0, 0, 0, 0, rank, 0, 0,
                       rank + 15, rank + 5, 0, 0]
        if mode != 'preserved':
            ability[7] = rank
            ability[10:12] = [rank + 30, rank + 10]
        skills.rows[ability[0]] = ability
        cost = 300 if rank < 100 else 500 if rank < 150 else 1000 if rank < 200 else (
            3000 if rank < 250 else 10000)
        for trainer in TRAINERS:
            existing = old_trainer.get((trainer, spell_id))
            if mode == 'preserved' and existing:
                trainer_rows.append([int(v) for v in existing.values()])
            else:
                trainer_rows.append([trainer, spell_id, cost, 773, rank, 0, 0, 0, 0, 0])
        records.append(dict(item=recipe['item'], name=recipe['name'], spell=spell_id,
                            removed_alternate=recipe['spell'] if recipe['existing_craft'] else None,
                            skill_line_ability=ability[0], skill=rank, old_skill=old_rank, mode=mode,
                            reagents=reagents, discovery_available=has_discovery,
                            was_discovery_only=has_discovery and not trained,
                            expansion_material_at_300=recipe['existing_craft'] and old_rank == 300
                            and not material_native,
                            expansion_material_below_300=recipe['existing_craft'] and old_rank < 300
                            and not material_native))
    ids = [r['spell'] for r in records]
    assert len(ids) == len(set(ids)) == 349
    assert {r['spell'] for r in records if r['mode'] == 'missing'} == {210272}
    for name, dbc in current.items():
        (HERE / 'DBC' / name).write_bytes(dbc.encode())
    sql = ('-- Correct v1 duplicate glyph recipes: reuse native spell IDs and teach every glyph directly.\n'
           '-- Keep native skill 1-300 recipes intact; convert expansion materials, including skill-300 bridges.\n')
    sql += trainer_delete(ids) + trainer_insert(trainer_rows)
    (ROOT / 'data/sql/updates/pending_db_world' / SQL_NAME).write_text(sql, encoding='utf-8', newline='\n')
    (HERE / SQL_NAME).write_text(sql, encoding='utf-8', newline='\n')
    scoped_before = [list(map(int, r.values())) for r in trainers if int(r['TrainerId']) in TRAINERS
                     and (int(r['SpellId']) in ids or 210001 <= int(r['SpellId']) <= 210349)]
    (HERE / 'rollback.sql').write_text(trainer_delete(ids) + trainer_insert(scoped_before),
                                       encoding='utf-8', newline='\n')
    report = dict(recipes=records, trainer_rows=trainer_rows,
                  counts=dict(Counter(r['mode'] for r in records)),
                  discovery_only_now_trainable=sum(r['was_discovery_only'] for r in records),
                  hashes={f: sha((HERE / 'DBC' / f).read_bytes()) for f in current},
                  before_hashes={f: sha((HERE / 'before' / f).read_bytes()) for f in current})
    save(HERE / 'manifest.json', report)
    print(json.dumps({k: v for k, v in report.items() if k not in ('recipes', 'trainer_rows')}, indent=2))


def verify():
    data = read_json(HERE / 'manifest.json')
    spells = DBC((HERE / 'DBC/Spell.dbc').read_bytes())
    skills = DBC((HERE / 'DBC/SkillLineAbility.dbc').read_bytes())
    before_spells = DBC((HERE / 'before/Spell.dbc').read_bytes())
    before_skills = DBC((HERE / 'before/SkillLineAbility.dbc').read_bytes())
    removed = {r['removed_alternate'] for r in data['recipes'] if r['removed_alternate']}
    assert len(removed) == 348 and not removed & spells.rows.keys()
    affected_spells = {r['spell'] for r in data['recipes']} | removed
    affected_skills = {r['skill_line_ability'] for r in data['recipes']} | set(range(34001, 34350))
    assert all(spells.rows[k] == v for k, v in before_spells.rows.items() if k not in affected_spells)
    assert all(skills.rows[k] == v for k, v in before_skills.rows.items() if k not in affected_skills)
    assert spells.strings[:len(before_spells.strings)] == before_spells.strings
    assert skills.strings == before_skills.strings
    abilities = {r[2]: r for r in skills.rows.values() if r[1] == 773}
    acquisition_ids = {int(r['SpellId']) for r in read_json(HERE / 'before/trainers.json')}
    acquisition_ids |= {int(r['spellId']) for r in read_json(HERE / 'before/discoveries.json')}
    acquisition_ids |= {int(r['spellid_2']) for r in read_json(HERE / 'before/techniques.json')}
    for recipe in data['recipes']:
        sid = recipe['spell']
        row = spells.rows[sid]
        candidates = [s[0] for s in spells.rows.values() if s[71:74] == [24, 0, 0]
                      and s[107] == recipe['item'] and s[0] in abilities]
        assert sid in candidates
        # The stock unlearnable test spell 57231 also creates Aimed Shot. It is not a player recipe.
        assert not (set(candidates) - {sid}) & acquisition_ids, (recipe['name'], candidates)
        assert row[107] == recipe['item'] and set(row[52:60]) <= ALLOWED | {0}
        assert row[71:74] == [24, 0, 0] and row[222:224] == [121, 0]
        assert row[29:31] == [0, 0] and row[116:119] == [0, 0, 0]
        if recipe['mode'] == 'preserved':
            assert row == before_spells.rows[sid]
            if recipe['skill_line_ability'] in before_skills.rows and recipe['skill_line_ability'] < 34001:
                assert abilities[sid] == before_skills.rows[recipe['skill_line_ability']]
            assert recipe['skill'] == recipe['old_skill']
        if recipe['mode'] != 'missing':
            # Existing learned recipe spell IDs remain valid for every character.
            assert sid in before_spells.rows
        for tid in TRAINERS:
            rows = [r for r in data['trainer_rows'] if r[0] == tid and r[1] == sid]
            assert len(rows) == 1 and rows[0][3] == 773 and rows[0][4] <= 300 and rows[0][8] <= 60
    assert sum(r['expansion_material_at_300'] for r in data['recipes']) == 8
    assert sum(r['expansion_material_below_300'] for r in data['recipes']) == 1
    for rank in range(75, 300):
        assert any(r['skill'] <= rank < abilities[r['spell']][10] for r in data['recipes']), rank
    ids = ','.join(str(r['spell']) for r in data['recipes'])
    assert not query('SELECT ID FROM spell_dbc WHERE ID IN (' + ids + ')')
    # Real MySQL round-trip on connection-local temporary copies; live trainer rows remain untouched.
    install = (HERE / SQL_NAME).read_text()
    rollback = (HERE / 'rollback.sql').read_text()
    inspect = 'SELECT * FROM `trainer_spell` ORDER BY `TrainerId`, `SpellId`;\n'
    setup = ('CREATE TEMPORARY TABLE `glyph_fix_original` LIKE `trainer_spell`;\n'
             'INSERT INTO `glyph_fix_original` SELECT * FROM `trainer_spell`;\n'
             'CREATE TEMPORARY TABLE `trainer_spell` LIKE `glyph_fix_original`;\n'
             'INSERT INTO `trainer_spell` SELECT * FROM `glyph_fix_original`;\n')
    sql = setup + "SELECT 'BEFORE_FIX';\n" + inspect
    sql += install + "SELECT 'AFTER_FIX';\n" + inspect
    sql += install + "SELECT 'REPEAT_FIX';\n" + inspect
    sql += rollback + "SELECT 'ROLLBACK_FIX';\n" + inspect
    text = query(sql, xml=False)
    labels = ['BEFORE_FIX', 'AFTER_FIX', 'REPEAT_FIX', 'ROLLBACK_FIX']
    blocks = []
    for index, label in enumerate(labels):
        block = text.split(label + '\n' + label + '\n', 1)[1]
        if index < len(labels) - 1:
            next_label = labels[index + 1]
            block = block.split(next_label + '\n' + next_label + '\n', 1)[0]
        blocks.append(block)
    assert blocks[0] == blocks[3] and blocks[1] == blocks[2]
    lines = [list(map(int, line.split('\t'))) for line in blocks[1].splitlines()[1:]]
    chosen = {r['spell'] for r in data['recipes']}
    actual = [r for r in lines if r[0] in TRAINERS and r[1] in chosen]
    assert sorted(actual) == sorted(data['trainer_rows'])
    assert not any(r[1] in removed for r in lines)
    for recipe in data['recipes']:
        for tid in TRAINERS:
            matching = [r for r in lines if r[0] == tid and r[1] in spells.rows
                        and spells.rows[r[1]][71:74] == [24, 0, 0]
                        and spells.rows[r[1]][107] == recipe['item']]
            assert len(matching) == 1, (tid, recipe['name'], matching)
    save(HERE / 'verification.json', dict(one_trainable_crafting_spell_per_glyph=349, preserved_native_recipes=155,
         converted_existing_recipes=193, justified_new_recipes=1, skill_300_bridges=8,
         skill_250_bridge=1, sql_install_reinstall_rollback=True, unrelated_data_preserved=True,
         continuous_skill_75_to_300=True, gameplay_verified=False))
    print('PASS: unique crafting spells, native preservation, expansion bridges, SQL round-trip and progression')


def stage():
    assert (HERE / 'verification.json').exists()
    manifest = read_json(HERE / 'manifest.json')
    backup = SERVER / 'backups/deployments' / (datetime.now().strftime('%Y%m%d-%H%M%S') + '-glyph-deduplication')
    backup.mkdir()
    patch = CLIENT / 'Data/patch-ZC.mpq'
    shutil.copy2(patch, backup / patch.name)
    shutil.copy2(patch, HERE / 'patch-ZC.mpq')
    for name, digest in manifest['before_hashes'].items():
        assert sha((SERVER / 'Data/dbc' / name).read_bytes()) == digest
        shutil.copy2(SERVER / 'Data/dbc' / name, backup / name)
    shutil.copy2(HERE / 'rollback.sql', backup / 'rollback.sql')
    with Archive(patch) as archive:
        before = archive.inventory()
        for name, digest in manifest['before_hashes'].items():
            assert sha(archive.read('DBFilesClient\\' + name)) == digest
    with Archive(HERE / 'patch-ZC.mpq', writable=True) as archive:
        for name in manifest['hashes']:
            archive.add('DBFilesClient\\' + name, HERE / 'DBC' / name)
    with Archive(HERE / 'patch-ZC.mpq') as archive:
        after = archive.inventory()
        for name, digest in manifest['hashes'].items():
            assert sha(archive.read('DBFilesClient\\' + name)) == digest
    allowed = {'dbfilesclient\\spell.dbc:0', 'dbfilesclient\\skilllineability.dbc:0',
               '(listfile):0', '(attributes):0'}
    assert before.keys() == after.keys()
    assert all(after[k] == v for k, v in before.items() if k not in allowed)
    result = dict(backup=str(backup), before_patch_hash=sha(patch.read_bytes()),
                  patch_hash=sha((HERE / 'patch-ZC.mpq').read_bytes()), members=len(after))
    save(HERE / 'stage.json', result)
    save(backup / 'archive-before.json', before)
    print(json.dumps(result, indent=2))


def deploy():
    data = read_json(HERE / 'manifest.json')
    state = read_json(HERE / 'stage.json')
    backup = Path(state['backup'])
    result = subprocess.run(['powershell', '-NoProfile', '-Command',
        '@(Get-Process worldserver,Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count'],
        capture_output=True, text=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.stdout.strip() == '0', 'Stop the server and client before deploying'
    assert not query('SELECT guid FROM characters WHERE online=1', database='Character')
    # Nobody learned v1 during this session. Refuse to delete known spells if that changes.
    assert not query('SELECT guid,spell FROM character_spell WHERE spell BETWEEN 210001 AND 210349',
                     database='Character')
    assert not query('SELECT guid,action FROM character_action WHERE action BETWEEN 210001 AND 210349',
                     database='Character')
    for name, digest in data['before_hashes'].items():
        assert sha((SERVER / 'Data/dbc' / name).read_bytes()) == digest
    patch = CLIENT / 'Data/patch-ZC.mpq'
    assert sha(patch.read_bytes()) == state['before_patch_hash']
    assert query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId') == read_json(HERE / 'before/trainers.json')
    try:
        for name in data['hashes']:
            shutil.copy2(HERE / 'DBC' / name, SERVER / 'Data/dbc' / name)
        shutil.copy2(HERE / 'patch-ZC.mpq', patch)
        query('START TRANSACTION;\n' + (HERE / SQL_NAME).read_text() + '\nCOMMIT;', xml=False)
        ids = {r['spell'] for r in data['recipes']}
        after = query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
        chosen = [list(map(int, r.values())) for r in after if int(r['TrainerId']) in TRAINERS
                  and int(r['SpellId']) in ids]
        assert sorted(chosen) == sorted(data['trainer_rows'])
        removed = {r['removed_alternate'] for r in data['recipes'] if r['removed_alternate']}
        assert not any(int(r['SpellId']) in removed for r in after)
        unaffected = lambda rows: [r for r in rows if not (int(r['TrainerId']) in TRAINERS
            and (int(r['SpellId']) in ids or 210001 <= int(r['SpellId']) <= 210349))]
        assert unaffected(after) == unaffected(read_json(HERE / 'before/trainers.json'))
        for name, digest in data['hashes'].items():
            assert sha((SERVER / 'Data/dbc' / name).read_bytes()) == digest
        assert sha(patch.read_bytes()) == state['patch_hash']
        with Archive(patch) as archive:
            for name, digest in data['hashes'].items():
                assert sha(archive.read('DBFilesClient\\' + name)) == digest
    except Exception:
        query((HERE / 'rollback.sql').read_text(), xml=False)
        for name in data['hashes']:
            shutil.copy2(backup / name, SERVER / 'Data/dbc' / name)
        shutil.copy2(backup / patch.name, patch)
        raise
    mirror = SERVER / 'Data/data/sql/updates/pending_db_world' / SQL_NAME
    assert not mirror.exists()
    shutil.copy2(HERE / SQL_NAME, mirror)
    save(HERE / 'deployment.json', dict(deployed=True, counts=data['counts'], trainer_glyphs=349,
         trainer_rows=1047, removed_duplicate_spells=348, unchanged_character_data=True,
         backup=str(backup), hashes=data['hashes'], patch_hash=state['patch_hash'], gameplay_verified=False))
    print('DEPLOYED corrected server DBCs, client MPQ DBCs and trainer rows')
    finalize_alias()


def finalize_alias():
    """Remove the misnamed legacy item alias after normalizing the actual glyph recipes."""
    result = subprocess.run(['powershell', '-NoProfile', '-Command',
        '@(Get-Process worldserver,Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count'],
        capture_output=True, text=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.stdout.strip() == '0', 'Stop server and client before finalizing the alias cleanup'
    assert not query('SELECT guid FROM characters WHERE online=1', database='Character')
    assert not query('SELECT guid,spell FROM character_spell WHERE spell=210272', database='Character')
    data = read_json(HERE / 'manifest.json')
    final = HERE / 'final'
    assert not final.exists(), 'Final alias cleanup already staged; preserve it'
    final.mkdir()
    (final / 'DBC').mkdir()
    for name, digest in data['hashes'].items():
        assert sha((SERVER / 'Data/dbc' / name).read_bytes()) == digest
    spells = DBC((SERVER / 'Data/dbc/Spell.dbc').read_bytes())
    skills = DBC((SERVER / 'Data/dbc/SkillLineAbility.dbc').read_bytes())
    assert spells.rows[210272][107] == 44432
    assert skills.rows[34272][2] == 210272
    del spells.rows[210272]
    del skills.rows[34272]
    # Resolve item application to the actual glyph property; name matching alone missed this alias.
    items = query('SELECT entry,spellid_1 FROM item_template WHERE entry IN (44432,43549) ORDER BY entry')
    assert len(items) == 2
    assert {spells.rows[int(r['spellid_1'])][110] for r in items} == {527}
    recipes = [r for r in data['recipes'] if r['item'] != 44432]
    properties = {r['item']: r['glyph'] for r in read_json(WORK / 'output/manifest.json')['recipes']}
    assert len(recipes) == len({properties[r['item']] for r in recipes}) == 348
    for name, dbc in [('Spell.dbc', spells), ('SkillLineAbility.dbc', skills)]:
        (final / 'DBC' / name).write_bytes(dbc.encode())
    patch = CLIENT / 'Data/patch-ZC.mpq'
    before_patch_hash = sha(patch.read_bytes())
    assert before_patch_hash == read_json(HERE / 'stage.json')['patch_hash']
    shutil.copy2(patch, final / 'patch-ZC.mpq')
    with Archive(patch) as archive:
        before = archive.inventory()
    with Archive(final / 'patch-ZC.mpq', writable=True) as archive:
        for name in data['hashes']:
            archive.add('DBFilesClient\\' + name, final / 'DBC' / name)
    hashes = {name: sha((final / 'DBC' / name).read_bytes()) for name in data['hashes']}
    with Archive(final / 'patch-ZC.mpq') as archive:
        after = archive.inventory()
        for name, digest in hashes.items():
            assert sha(archive.read('DBFilesClient\\' + name)) == digest
    allowed = {'dbfilesclient\\spell.dbc:0', 'dbfilesclient\\skilllineability.dbc:0',
               '(listfile):0', '(attributes):0'}
    assert before.keys() == after.keys()
    assert all(after[k] == v for k, v in before.items() if k not in allowed)
    sql_name = 'rev_1790181100_glyph_misnamed_alias_cleanup_zz_custom.sql'
    source_sql = ROOT / 'data/sql/updates/pending_db_world' / sql_name
    before_rows = query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
    alias_rows = [list(map(int, r.values())) for r in before_rows
                  if int(r['SpellId']) == 210272 and int(r['TrainerId']) in TRAINERS]
    assert len(alias_rows) == 3
    try:
        for name in hashes:
            shutil.copy2(final / 'DBC' / name, SERVER / 'Data/dbc' / name)
        shutil.copy2(final / 'patch-ZC.mpq', patch)
        query(source_sql.read_text(encoding='utf-8'), xml=False)
        after_rows = query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
        assert after_rows == [r for r in before_rows if not
                             (int(r['SpellId']) == 210272 and int(r['TrainerId']) in TRAINERS)]
        assert not query('SELECT SpellId FROM trainer_spell WHERE SpellId BETWEEN 210001 AND 210349')
        for name, digest in hashes.items():
            assert sha((SERVER / 'Data/dbc' / name).read_bytes()) == digest
        assert sha(patch.read_bytes()) == sha((final / 'patch-ZC.mpq').read_bytes())
    except Exception:
        query(source_sql.read_text(encoding='utf-8') + trainer_insert(alias_rows), xml=False)
        for name in hashes:
            shutil.copy2(HERE / 'DBC' / name, SERVER / 'Data/dbc' / name)
        shutil.copy2(HERE / 'patch-ZC.mpq', patch)
        raise
    mirror = SERVER / 'Data/data/sql/updates/pending_db_world' / sql_name
    assert not mirror.exists()
    shutil.copy2(source_sql, mirror)
    shutil.copy2(source_sql, final / sql_name)
    shutil.copy2(HERE / SQL_NAME, final / SQL_NAME)
    shutil.copy2(HERE / 'rollback.sql', final / 'rollback.sql')
    data.update(recipes=recipes, trainer_rows=[r for r in data['trainer_rows'] if r[1] != 210272],
                counts=dict(Counter(r['mode'] for r in recipes)), hashes=hashes,
                excluded_legacy_alias=dict(item=44432, duplicate_of_item=43549, glyph=527),
                removed_duplicate_spell_count=349, new_spell_count=0)
    save(final / 'manifest.json', data)
    report = read_json(HERE / 'deployment.json')
    report.update(counts=data['counts'], trainer_glyphs=348, trainer_rows=1044,
                  distinct_glyph_properties=348, removed_duplicate_spells=349,
                  new_spell_count=0, excluded_legacy_alias=data['excluded_legacy_alias'], hashes=hashes,
                  patch_hash=sha(patch.read_bytes()), skill_records=len(skills.rows), spell_records=len(spells.rows))
    save(final / 'deployment.json', report)
    save(HERE / 'deployment.json', report)
    save(final / 'verification.json', dict(distinct_glyphs=348, duplicate_trainable_glyphs=0,
         preserved_native_recipes=155, converted_existing_recipes=193, removed_extra_spells=349,
         new_spells=0, skill_300_bridges=8, skill_250_bridge=1, discovery_only_now_trainable=204,
         unchanged_character_data=True, alias_cleanup_preserves_other_trainers=True,
         archive_members_preserved=True, gameplay_verified=False))
    print('FINAL: 348 distinct glyphs; 1044 trainer rows; all 349 v1 duplicate spells removed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('operation', choices=['prepare', 'verify', 'stage', 'deploy', 'finalize_alias'])
    args = parser.parse_args()
    globals()[args.operation]()
