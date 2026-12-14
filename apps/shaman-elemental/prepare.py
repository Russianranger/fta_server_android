"""Prepare narrowly merged Shaman DBCs, world SQL and an offline talent-reset migration.

Keep evidence and reusable tools outside runtime roots. This command does not activate
data, reset characters or write client archives. No whole-MPQ backups are created.
"""
from contextlib import contextmanager
from pathlib import Path
import argparse
import hashlib
import json
import msvcrt
import os
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
if not (REPO / 'src/server/scripts/Spells/spell_shaman.cpp').exists():
    REPO = Path(r'C:\AzerothCore\Burning_ Legacy_Server\AzerothCore-wotlk-with-NPCBots')
PACKAGE = Path(r'G:\WoW Stuff\Tools-master\ShamanElementalAuthoring\20261009')
TOOLS = Path(r'G:\WoW Stuff\Tools-master\SpellVisualAuthoring')
sys.path.insert(0, str(TOOLS))
from native_io import Archive, DBC, query, sha

CLIENTS = [Path(r'G:\WoW Stuff\ChromieCraft_3.3.5a'), Path(r'G:\From_The_Ashes_Client'),
           Path(r'G:\From_The_Ashes_Client_Updates')]
SERVERS = [Path(r'F:\Desktop\Dinklepack'), Path(r'G:\From_The_Ashes_Repack'),
           Path(r'G:\From_The_Ashes_Repack_Updates')]
TABLES = ('Spell', 'Talent', 'SkillLineAbility', 'SpellVisualEffectName')
LOCKS = Path(r'G:\Codex_AtomicDeployment')
EARTHQUAKES = (883258, 883259, 883260, 883261, 883262)
LEVELS = (60, 65, 70, 75, 80)
DAMAGE = (30, 45, 75, 100, 130)
COEFFICIENT = 0.06
KNOCKDOWN = 979503
NOVAS = (1535, 8498, 8499, 11314, 11315, 25546, 25547, 61649, 61657)
OLD_BURSTS = (8349, 8502, 8503, 11306, 11307, 25535, 25537, 61650, 61654)
BURSTS = tuple(range(979510, 979519))
ABILITIES = tuple(range(979500, 979505))
NEW_IDS = set(EARTHQUAKES[1:]) | {KNOCKDOWN} | set(BURSTS)
WORLD_SQL = REPO / 'data/sql/updates/pending_db_world/rev_20261009100000_shaman_elemental_zz_custom.sql'
CHAR_SQL = REPO / 'data/sql/updates/pending_db_characters/rev_20261009100000_shaman_talent_reset_zz_custom.sql'


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.pending')
    temporary.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8', newline='\n')
    os.replace(temporary, path)


@contextmanager
def lease(name):
    LOCKS.mkdir(parents=True, exist_ok=True)
    with (LOCKS / name).open('a+b') as stream:
        stream.seek(0)
        if not stream.read(1):
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def change(dbc, identity, fields):
    """Preserve original string offsets and every unowned field, including unknown words."""
    raw = bytearray(dbc.records[identity])
    offset = 0
    for name, kind, code in dbc.fields:
        if name in fields:
            value = fields[name]
            if kind == 'string':
                if value not in dbc.new_strings:
                    dbc.new_strings[value] = len(dbc.strings)
                    dbc.strings += value.encode('utf-8') + b'\0'
                value = dbc.new_strings[value]
            struct.pack_into('<' + code, raw, offset, value)
        offset += struct.calcsize('<' + code)
    dbc.records[identity] = bytes(raw)
    dbc.rows[identity].update(fields)


def clone(dbc, source, identity, fields):
    assert identity not in dbc.rows, (dbc.name, identity, 'ID collision')
    dbc.records[identity] = dbc.records[source]
    dbc.rows[identity] = dict(dbc.rows[source])
    change(dbc, identity, {'ID': identity, **fields})


def spell_changes(dbc):
    assert not (NEW_IDS & dbc.rows.keys()), 'Allocated Shaman spell ID collision'
    for rank, (identity, level, damage) in enumerate(zip(EARTHQUAKES, LEVELS, DAMAGE), 1):
        fields = {
            'Name_Lang[0]': 'Earthquake', 'NameSubtext_Lang[0]': f'Rank {rank}',
            'Description_Lang[0]': 'You cause the earth at the target location to tremble and break, '
                'dealing $s1 Physical damage plus 6% of your spell power every 1 sec to enemies '
                'within 8 yards, with a 10% chance to knock them down. Lasts 10 sec.',
            'AuraDescription_Lang[0]': 'The earth trembles beneath your feet.',
            'BaseLevel': level, 'SpellLevel': level, 'MaxLevel': level,
            'Category': 0, 'RecoveryTime': 10000, 'CategoryRecoveryTime': 0,
            'CastingTimeIndex': 5, 'DurationIndex': 1, 'ManaCostPct': 20,
            'SchoolMask': 1, 'EffectRadiusIndex[0]': 14, 'EffectAuraPeriod[0]': 1000,
            'EffectDieSides[0]': 1, 'EffectBasePoints[0]': damage - 1,
            'EffectRealPointsPerLevel[0]': 0.0, 'Field227': 0.0,
        }
        if identity == EARTHQUAKES[0]:
            change(dbc, identity, fields)
        else:
            clone(dbc, EARTHQUAKES[0], identity, fields)
    clone(dbc, 13360, KNOCKDOWN, {'Mechanic': 12, 'DurationIndex': 39,
          'Name_Lang[0]': 'Earthquake', 'NameSubtext_Lang[0]': '', 'SpellLevel': 0, 'BaseLevel': 0,
          'Description_Lang[0]': 'Knocks the target down for 2 sec.'})
    for parent, donor, helper in zip(NOVAS, OLD_BURSTS, BURSTS):
        change(dbc, parent, {
            'Category': 0, 'RecoveryTime': 15000, 'CategoryRecoveryTime': 0,
            'StartRecoveryCategory': 0, 'StartRecoveryTime': 0,
            'AttributesExD': dbc.rows[parent]['AttributesExD'] | 0x80,
            'Description_Lang[0]': 'Erupts a burst of flame from each enemy affected by your Flame Shock, '
                f'dealing ${helper}s1 Fire damage to up to 6 other enemies within 10 yards. '
                'Does not harm the enemy from which it erupts. Can be cast while casting another spell '
                'and does not trigger the global cooldown.',
        })
        clone(dbc, donor, helper, {
            'ImplicitTargetA[0]': 53, 'ImplicitTargetB[0]': 16, 'MaxTargets': 6,
            'Description_Lang[0]': 'Deals $s1 Fire damage to up to 6 enemies within 10 yards '
                'of your Flame Shock target, excluding that target.',
        })
    change(dbc, 51490, {'BaseLevel': 40, 'SpellLevel': 40, 'MaxLevel': 65})
    return set(EARTHQUAKES) | {KNOCKDOWN} | set(NOVAS) | set(BURSTS) | {51490}


def merged(name, original):
    dbc = DBC(name, original)
    added = []
    if name == 'Spell':
        owned = spell_changes(dbc)
        added = sorted(NEW_IDS)
    elif name == 'Talent':
        assert dbc.rows[2053]['SpellRank[0]'] == 51490
        assert (dbc.rows[2053]['TierID'], dbc.rows[2053]['ColumnIndex']) == (10, 1)
        change(dbc, 2053, {'SpellRank[0]': EARTHQUAKES[0]})
        owned = {2053}
    elif name == 'SkillLineAbility':
        assert not (set(ABILITIES) & dbc.rows.keys())
        change(dbc, 17659, {'ClassMask': 64})
        for identity, spell in zip(ABILITIES, EARTHQUAKES):
            clone(dbc, 17659, identity, {'Spell': spell, 'ClassMask': 64, 'SupercededBySpell': 0})
        added, owned = list(ABILITIES), set(ABILITIES) | {17659}
    else:
        row = dbc.rows[983258]
        assert row['FileName'].casefold() == r'Spells\FTA_Earthquake_Third\shaman_earthquake_new.m2'.casefold()
        assert abs(row['Scale'] - 2.2273921966552734) < 0.00001
        change(dbc, 983258, {k: row[k] * 0.8 for k in ('Scale', 'MinAllowedScale', 'MaxAllowedScale')})
        owned = {983258}
    changed = sorted(i for i, raw in dbc.original_records.items() if dbc.records[i] != raw)
    assert set(changed) <= owned
    output = dbc.encode()
    check = DBC(name, output)
    assert all(check.records[i] == raw for i, raw in dbc.original_records.items() if i not in owned)
    proof = {'existing_rows_changed': changed, 'rows_appended': added, 'unrelated_records_byte_exact': True,
             'preimage_owned_records': {str(i): dbc.original_records[i].hex() for i in changed},
             'published_owned_records': {str(i): check.records[i].hex() for i in owned},
             'owned_rows': {str(i): check.rows[i] for i in owned}}
    return output, proof


def literal(value):
    if value is None:
        return 'NULL'
    if isinstance(value, (int, float)):
        return repr(value)
    return "'" + str(value).replace('\\', '\\\\').replace("'", "''").replace('\n', '\\n') + "'"


def insert(table, columns, rows):
    return 'INSERT INTO `' + table + '` (' + ', '.join('`' + c + '`' for c in columns) + ') VALUES\n' + \
        ',\n'.join('(' + ', '.join(literal(r[c]) for c in columns) + ')' for r in rows) + ';\n'


def talent_spell_ids(spells, talents, tabs):
    shaman_tabs = {r['ID'] for r in tabs.rows.values() if r['ClassMask'] & 64}
    identities = {r[f'SpellRank[{i}]'] for r in talents.rows.values() if r['TabID'] in shaman_tabs
                  for i in range(9) if r[f'SpellRank[{i}]']}
    # Remove ranks of talent-granted class abilities as well as their learn-spell descendants.
    ranks = query('SELECT * FROM `spell_ranks`;')
    changed = True
    while changed:
        previous = set(identities)
        firsts = {int(r['first_spell_id']) for r in ranks if int(r['spell_id']) in identities}
        identities |= {int(r['spell_id']) for r in ranks if int(r['first_spell_id']) in firsts}
        for identity in list(identities):
            row = spells.rows.get(identity)
            if row:
                identities |= {row[f'EffectTriggerSpell[{i}]'] for i in range(3)
                               if row[f'Effect[{i}]'] == 36 and row[f'EffectTriggerSpell[{i}]']}
        changed = previous != identities
    return sorted(identities | set(EARTHQUAKES))


def write_sql(spells, original_spells, talents, tabs):
    assert not query('SELECT `ID` FROM `spell_dbc` WHERE `ID` IN (' + ','.join(map(str, NEW_IDS)) + ');')
    columns = [r['Field'] for r in query('SHOW COLUMNS FROM `spell_dbc`;')]
    assert len(columns) == len(spells.fields) == 234
    ids = sorted(set(EARTHQUAKES) | {KNOCKDOWN} | set(NOVAS) | set(BURSTS) | {51490})
    # Physical column order, not similarly named masks: the core's loader consumes SELECT *.
    sql_rows = [{c: spells.rows[i][f[0]] for c, f in zip(columns, spells.fields)} for i in ids]
    lines = ['-- Shaman Earthquake, trainer Thunderstorm and Flame Shock-based Fire Nova.\n',
             '-- Apply the character talent-reset migration while worldserver is stopped, before Talent.dbc.\n',
             'START TRANSACTION;\n',
             'DELETE FROM `spell_dbc` WHERE `ID` IN (' + ', '.join(map(str, ids)) + ');\n',
             insert('spell_dbc', columns, sql_rows)]
    lines += ['DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (883258, 979510);\n',
              insert('spell_ranks', ['first_spell_id', 'spell_id', 'rank'],
                [dict(first_spell_id=chain[0], spell_id=i, rank=n)
                 for chain in [EARTHQUAKES, BURSTS] for n, i in enumerate(chain, 1)])]
    lines += ["DELETE FROM `spell_script_names` WHERE `ScriptName` IN "
              "('spell_sha_earthquake', 'spell_sha_fire_nova_damage');\n",
              insert('spell_script_names', ['spell_id', 'ScriptName'], [
                dict(spell_id=-883258, ScriptName='spell_sha_earthquake'),
                dict(spell_id=-979510, ScriptName='spell_sha_fire_nova_damage')])]
    bonus_ids = list(EARTHQUAKES) + [BURSTS[0]]
    lines += ['DELETE FROM `spell_bonus_data` WHERE `entry` IN (' + ', '.join(map(str, bonus_ids)) + ');\n',
              insert('spell_bonus_data', ['entry', 'direct_bonus', 'dot_bonus', 'ap_bonus', 'ap_dot_bonus', 'comments'],
                [dict(entry=i, direct_bonus=0, dot_bonus=0, ap_bonus=0, ap_dot_bonus=0,
                      comments='Earthquake - 6% spell power per tick in the shared aura script') for i in EARTHQUAKES] +
                [dict(entry=979510, direct_bonus=0.15, dot_bonus=0, ap_bonus=0, ap_dot_bonus=0,
                      comments='Fire Nova - Flame Shock eruption damage')])]
    trainers = sorted({int(r['TrainerId']) for r in query('SELECT DISTINCT `TrainerId` FROM `trainer_spell` '
                                                        'WHERE `SpellId` = 1535;')})
    assert trainers, 'No active Shaman trainer found'
    trainer_ids = ', '.join(map(str, trainers))
    trained = [51490, *EARTHQUAKES[1:]]
    lines += ['DELETE FROM `trainer_spell` WHERE `TrainerId` IN (' + trainer_ids + ') AND `SpellId` IN (' +
              ', '.join(map(str, trained)) + ');\n',
              insert('trainer_spell', ['TrainerId', 'SpellId', 'MoneyCost', 'ReqSkillLine', 'ReqSkillRank',
                                      'ReqAbility1', 'ReqAbility2', 'ReqAbility3', 'ReqLevel', 'VerifiedBuild'],
                [dict(TrainerId=t, SpellId=i, MoneyCost=cost, ReqSkillLine=0, ReqSkillRank=0,
                      ReqAbility1=previous, ReqAbility2=0, ReqAbility3=0, ReqLevel=level, VerifiedBuild=0)
                 for t in trainers for i, previous, level, cost in [(51490, 0, 40, 16000),
                    *[(i, EARTHQUAKES[n-1], LEVELS[n], cost) for n, (i, cost) in enumerate(
                      zip(EARTHQUAKES[1:], (30000, 50000, 120000, 180000)), 1)] ]]), 'COMMIT;\n']
    WORLD_SQL.parent.mkdir(parents=True, exist_ok=True)
    WORLD_SQL.write_text(''.join(lines), encoding='utf-8', newline='\n')
    removed = talent_spell_ids(original_spells, talents, tabs)
    char_text = ('-- REQUIRED: apply with worldserver stopped BEFORE installing the revised Talent.dbc.\n'
                 '-- Clears both Shaman specializations and talent-granted ranks; preserves glyphs,\n'
                 '-- action bars, dual specialization, bonus talent points and other classes.\n'
                 'START TRANSACTION;\n'
                 'DELETE `t` FROM `character_talent` AS `t` INNER JOIN `characters` AS `c` '
                 'ON `c`.`guid` = `t`.`guid` WHERE `c`.`class` = 7;\n'
                 'DELETE `s` FROM `character_spell` AS `s` INNER JOIN `characters` AS `c` '
                 'ON `c`.`guid` = `s`.`guid` WHERE `c`.`class` = 7 AND `s`.`spell` IN (\n' +
                 ',\n'.join('    ' + ', '.join(map(str, removed[i:i+12])) for i in range(0, len(removed), 12)) +
                 '\n);\nUPDATE `characters` SET `at_login` = `at_login` | 4 WHERE `class` = 7;\nCOMMIT;\n')
    CHAR_SQL.parent.mkdir(parents=True, exist_ok=True)
    CHAR_SQL.write_text(char_text, encoding='utf-8', newline='\n')
    save(PACKAGE / 'Talent_Reset_Spells.json', removed)
    return {'world': {'path': str(WORLD_SQL), 'sha256': sha(WORLD_SQL.read_bytes())},
            'characters': {'path': str(CHAR_SQL), 'sha256': sha(CHAR_SQL.read_bytes())}}


def prepare():
    other = Path(r'G:\WoW Stuff\Tools-master\DK_Tier6_Gravebound_20261009\Delivery')
    assert (other / 'Server_Data.json').exists() and (other / 'Client_Deployment.json').exists()
    rows, cache, written = [], {}, {}
    for side, roots, lock in [('client', CLIENTS, 'client-archive-write.lock'),
                              ('server', SERVERS, 'server-dbc-write.lock')]:
        with lease(lock):
            for root in roots:
                if side == 'client':
                    source = root / 'Data/Patch-I.mpq'
                    with Archive(source) as archive:
                        originals = {t: archive.read('DBFilesClient\\' + t + '.dbc') for t in TABLES}
                else:
                    source = root / 'Data/dbc'
                    originals = {}
                    for table in TABLES:
                        target = source / (table + '.dbc')
                        baseline = target if target.exists() else SERVERS[0] / 'Data/dbc' / (table + '.dbc')
                        assert target.exists() or root == SERVERS[-1], ('Missing runtime DBC', str(target))
                        originals[table] = baseline.read_bytes()
                for table, original in originals.items():
                    key = (table, sha(original))
                    if key not in cache:
                        cache[key] = merged(table, original)
                    encoded, proof = cache[key]
                    digest = sha(encoded)
                    target = PACKAGE / 'DBC' / (table + '_' + digest[:12] + '.dbc')
                    if digest not in written:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(encoded)
                        written[digest] = target
                    existed = side == 'client' or (source / (table + '.dbc')).exists()
                    rows.append({'side': side, 'root': str(root), 'table': table, 'path': str(target),
                                 'preimage': str(source), 'preimage_sha256': key[1] if existed else None,
                                 'seeded_from_active_server': not existed, 'sha256': digest,
                                 'proof': proof})
                if side == 'server' and root == SERVERS[0]:
                    with Archive(CLIENTS[0] / 'Data/Patch-I.mpq') as archive:
                        tabs = DBC('TalentTab', archive.read('DBFilesClient\\TalentTab.dbc'))
                    spell_path = next(r['path'] for r in rows if r['side'] == 'server' and r['table'] == 'Spell')
                    sql = write_sql(DBC('Spell', Path(spell_path).read_bytes()), DBC('Spell', originals['Spell']),
                                    DBC('Talent', originals['Talent']), tabs)
    manifest = {'rows': rows, 'sql': sql, 'earthquake': {'spells': EARTHQUAKES, 'levels': LEVELS,
                'damage_per_second': DAMAGE, 'spell_power_coefficient': COEFFICIENT},
                'new_full_mpq_backups': False, 'client_gameplay_verified': False}
    save(PACKAGE / 'Prepared.json', manifest)
    print(json.dumps({'dbc_targets': len(rows), 'distinct_payloads': len(written), 'sql': sql,
                      'talent_reset_spells': len(json.loads((PACKAGE / 'Talent_Reset_Spells.json').read_text()))}))


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    prepare()
