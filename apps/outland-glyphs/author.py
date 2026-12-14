"""Prepare native glyph/crafting rows and a narrow SQL migration; never publishes or builds."""
from pathlib import Path
import copy
import sys

from catalog import GLYPHS, HELPERS, REPO, ROOT

sys.path.insert(0, str(REPO / 'apps/glyph-mage-repairs'))
from glyph_common import query, save, sha
from native_io import DBC

SERVER_DBC = Path(r'F:\Desktop\Dinklepack\Data\dbc')
MIGRATION = REPO / 'data/sql/updates/pending_db_world/rev_20261018040000_outland_glyphs_zz_custom.sql'
FAMILY = {1: 4, 2: 10, 3: 9, 4: 8, 5: 6, 6: 15, 7: 11, 8: 3, 9: 5, 11: 7}
DISPLAY = {1: (58842, 58843), 2: (58832, 58833), 3: (58829, 59343), 4: (58836, 58837),
           5: (58834, 58835), 6: (58825, 58826), 7: (58839, 58838), 8: (58830, 58831),
           9: (58841, 58840), 11: (58828, 58827)}
NAMES = ('Spell', 'GlyphProperties', 'SkillLineAbility', 'Item')


def blank(dbc):
    return {key: '' if kind == 'string' else 0 for key, kind, code in dbc.fields}


def localized(row, field, text):
    for locale in range(16):
        row[f'{field}[{locale}]'] = text if locale == 0 else ''


def add(dbc, row):
    assert row['ID'] not in dbc.rows, ('Identity collision', dbc.name, row['ID'])
    dbc.put(row)


def modifier(row, slot, aura, operation, amount, target):
    row.update({f'Effect[{slot}]': 6, f'EffectAura[{slot}]': aura,
                f'EffectMiscValue[{slot}]': operation, f'EffectBasePoints[{slot}]': amount - 1,
                f'EffectDieSides[{slot}]': 1, f'ImplicitTargetA[{slot}]': 1})
    for word in range(3):
        row[f'EffectSpellClassMask{"ABC"[slot]}[{word}]'] = target[f'SpellClassMask[{word}]']


def spells(dbc):
    # These custom abilities formerly had no family flags. Reserve a currently unused family bit.
    bit = 0x40000000
    for sid in (979610, 979634):
        if sid not in dbc.rows:
            reference = DBC('Spell', (ROOT / 'Before/dbc/Spell.dbc').read_bytes())
            dbc.put(reference.rows[sid])
        row = dict(dbc.rows[sid])
        assert not any(r['SpellClassSet'] == row['SpellClassSet'] and r['SpellClassMask[2]'] & bit
                       for i, r in dbc.rows.items() if i != sid), ('Family bit in use', sid)
        assert row['SpellClassMask[2]'] in (0, bit)
        row['SpellClassMask[2]'] = bit
        if sid == 979610:
            row['EffectRadiusIndex[0]'] = 9  # Existing native 20-yard radius.
            description = row['Description_Lang[0]'].replace('within 20 yards', 'within $a1 yards')
            if 'Ignores targets affected by' not in description:
                description += (' Ignores targets affected by Polymorph, Hex, Freezing Trap, '
                                'Freezing Arrow, or Repentance.')
            localized(row, 'Description_Lang', description)
        else:
            localized(row, 'Description_Lang', 'Let out a wild roar, increasing the movement speed of all '
                      'party and raid members within $a1 yards by $s1% for $d.')
        dbc.put(row)
    for glyph in GLYPHS:
        aura = copy.deepcopy(dbc.rows[64199])
        aura.update(ID=glyph['aura'], SpellClassSet=FAMILY[glyph['character_class']],
                    SpellIconID=dbc.rows[58276]['SpellIconID'])
        for key in aura:
            if key.startswith(('EffectSpellClassMask', 'SpellClassMask')):
                aura[key] = 0
        localized(aura, 'Name_Lang', glyph['name'])
        localized(aura, 'Description_Lang', glyph['description'])
        localized(aura, 'AuraDescription_Lang', '')
        if glyph['key'] == 'ROLLING_THUNDER':
            modifier(aura, 1, 107, 14, -50, dbc.rows[6343])
        elif glyph['key'] == 'HUNTERS_REFUGE':
            modifier(aura, 1, 107, 11, 30000, dbc.rows[19263])
        elif glyph['key'] == 'GOREBOUND_CIRCLE':
            modifier(aura, 1, 107, 6, 5, dbc.rows[979610])
            modifier(aura, 2, 107, 11, 15000, dbc.rows[979610])
        elif glyph['key'] == 'FAR_ROAR':
            modifier(aura, 1, 107, 6, 10, dbc.rows[979634])
        add(dbc, aura)
        application = copy.deepcopy(dbc.rows[58276])
        application.update(ID=glyph['application'], SpellClassSet=aura['SpellClassSet'])
        application['EffectMiscValue[0]'] = glyph['property']
        localized(application, 'Name_Lang', glyph['name'])
        localized(application, 'Description_Lang', glyph['description'])
        add(dbc, application)
        craft = copy.deepcopy(dbc.rows[57151])
        craft.update(ID=glyph['craft'], SpellLevel=0, BaseLevel=0, MaxLevel=0)
        craft['EffectItemType[0]'] = glyph['item']
        for i in range(8):
            craft[f'Reagent[{i}]'] = craft[f'ReagentCount[{i}]'] = 0
        materials = [(43124, 3), (43125, 1), (39501, 1)] if glyph['major'] else [(43124, 2), (39501, 1)]
        for i, (item, count) in enumerate(materials):
            craft[f'Reagent[{i}]'], craft[f'ReagentCount[{i}]'] = item, count
        localized(craft, 'Name_Lang', glyph['name'])
        localized(craft, 'Description_Lang', 'Creates ' + glyph['name'] + '.')
        add(dbc, craft)
    duration = {'INTERVENING_ABSORB': 32, 'OVERFLOWING_ABSORB': 8, 'EARTHEN_ABSORB': 28,
                'WRAITHWARD_ABSORB': 35, 'GUIDING_HEAL': 32, 'QUIVER_AIMED': 32, 'QUIVER_MULTI': 32,
                'RUSH_TAIL': 28, 'VENOMOUS_READY': 32, 'LEGION_READY': 28, 'LEGION_COOLDOWN': 8,
                'PURSUIT_SPEED': 27, 'PURSUIT_COOLDOWN': 32, 'FAULTS_SLOW': 39,
                'SEARING_STACK': 21, 'TURNING_STARFIRE': 21, 'TURNING_WRATH': 21, 'BOND_DEFENSE': 32}
    for key, sid in HELPERS.items():
        row = blank(dbc)
        row.update(ID=sid, CastingTimeIndex=1, RangeIndex=6, EquippedItemClass=-1, SchoolMask=1,
                   Attributes=0x10, AttributesExC=0x20010000, ProcChance=100,
                   DurationIndex=duration.get(key, 0), SpellIconID=dbc.rows[58276]['SpellIconID'])
        row.update({'Name_Lang[0]': key.replace('_', ' ').title(), 'Effect[0]': 6,
                    'EffectAura[0]': 4, 'EffectDieSides[0]': 1, 'EffectBasePoints[0]': 0,
                    'ImplicitTargetA[0]': 1, 'EffectChainAmplitude[0]': 1.0})
        if key.endswith('_ABSORB'):
            row.update({'EffectAura[0]': 69, 'EffectMiscValue[0]': 127, 'ImplicitTargetA[0]': 21,
                        'AuraDescription_Lang[0]': 'Absorbs damage.'})
        elif key in ('FANGS_NATURE', 'FANGS_CHIMERA', 'SPLITTING_FROST'):
            row.update({'Effect[0]': 2, 'EffectAura[0]': 0, 'ImplicitTargetA[0]': 6,
                        'AttributesExB': 0x20000000, 'SchoolMask':
                        {'FANGS_NATURE': 8, 'FANGS_CHIMERA': 8, 'SPLITTING_FROST': 16}[key]})
        elif key == 'RUSH_TAIL':
            row.update({'EffectAura[0]': 35, 'EffectMiscValue[0]': 3, 'EffectBasePoints[0]': 24,
                        'AuraDescription_Lang[0]': 'Maximum Energy increased by 25.'})
        elif key in ('TURNING_STARFIRE', 'TURNING_WRATH', 'SEARING_STACK'):
            target = dbc.rows[2912 if key == 'TURNING_STARFIRE' else 5176 if key == 'TURNING_WRATH' else 6353]
            row['SpellClassSet'] = target['SpellClassSet']
            row['ProcCharges'] = 1
            modifier(row, 0, 107 if key == 'SEARING_STACK' else 108, 10,
                     -200 if key == 'SEARING_STACK' else -20, target)
            if key == 'SEARING_STACK':
                row['CumulativeAura'] = 3
        elif key == 'PURSUIT_SPEED':
            row.update({'EffectAura[0]': 31, 'EffectBasePoints[0]': 19,
                        'AuraDescription_Lang[0]': 'Movement speed increased by 20%.'})
        elif key in ('REFUGE_HEAL', 'RETURNED_HEAL'):
            row.update({'Effect[0]': 10, 'EffectAura[0]': 0, 'ImplicitTargetA[0]': 21,
                        'AttributesExB': 0x20000000, 'AttributesExF': 0x08000000})
        elif key == 'FAULTS_SLOW':
            row.update({'EffectAura[0]': 33, 'EffectBasePoints[0]': -31, 'ImplicitTargetA[0]': 6,
                        'SpellVisualID[0]': dbc.rows[3600]['SpellVisualID[0]'],
                        'AuraDescription_Lang[0]': 'Movement speed reduced by 30%.'})
        elif key == 'BOND_DEFENSE':
            row.update({'EffectAura[0]': 87, 'EffectBasePoints[0]': -11,
                        'EffectMiscValue[0]': 127, 'AuraDescription_Lang[0]': 'Damage taken reduced by 10%.'})
        add(dbc, row)


def patch(name, raw, items):
    dbc = DBC(name, raw)
    if name == 'Spell':
        spells(dbc)
    elif name == 'GlyphProperties':
        for g in GLYPHS:
            add(dbc, dict(ID=g['property'], SpellID=g['aura'], GlyphSlotFlags=0 if g['major'] else 1,
                          SpellIconID=3110))
    elif name == 'SkillLineAbility':
        for g in GLYPHS:
            row = blank(dbc)
            row.update(ID=g['skill_ability'], SkillLine=773, Spell=g['craft'], MinSkillLineRank=g['skill'],
                       AcquireMethod=0, TrivialSkillLineRankLow=g['skill'] + 15,
                       TrivialSkillLineRankHigh=g['skill'] + 30)
            add(dbc, row)
    elif name == 'Item':
        for item in items:
            row = blank(dbc)
            row.update(ID=int(item['entry']), ClassID=int(item['class']), SubclassID=int(item['subclass']),
                       DisplayInfoID=int(item['displayid']), Sound_Override_Subclassid=-1, Material=-1)
            add(dbc, row)
    else:
        raise ValueError(name)
    result = dbc.encode()
    check = DBC(name, result)
    owned = {979610, 979634} if name == 'Spell' else set()
    assert all(check.records[i] == old for i, old in dbc.original_records.items() if i not in owned)
    assert check.strings[:len(DBC(name, raw).strings)] == DBC(name, raw).strings
    return result


def literal(value):
    if value is None:
        return 'NULL'
    if isinstance(value, str) and not value.lstrip('-').replace('.', '', 1).isdigit():
        return "'" + value.replace('\\', '\\\\').replace("'", "''") + "'"
    return str(value)


def wrap(values, indent='    '):
    lines, line = [], indent
    for index, value in enumerate(values):
        token = value + (',' if index + 1 < len(values) else '')
        if len(line) + len(token) > 118:
            lines.append(line)
            line = indent
        line += token
    lines.append(line)
    return '\n'.join(lines)


def migration_sql(items, vendors, conditions, script_rows):
    sql = '-- Outland glyphs: 19 major recipes at Revered, 9 minor recipes at Honored.\n'
    script_names = sorted({row['ScriptName'] for row in script_rows})
    owned_scripts = '`ScriptName` IN (\n' + wrap([literal(name) for name in script_names]) + '\n)'
    for table, rows, predicate in (
        ('item_template', items, '`entry` BETWEEN 985000 AND 985027 OR `entry` BETWEEN 985400 AND 985427'),
        ('npc_vendor', vendors, '`item` BETWEEN 985400 AND 985427'),
        ('conditions', conditions, '`SourceTypeOrReferenceId` = 23 AND `SourceEntry` BETWEEN 985400 AND 985427'),
        ('spell_script_names', script_rows, owned_scripts)):
        columns = list(rows[0])
        sql += '\nDELETE FROM `' + table + '` WHERE ' + predicate + ';\n'
        sql += 'INSERT INTO `' + table + '` (\n' + wrap(['`' + c + '`' for c in columns]) + '\n) VALUES\n'
        sql += ',\n'.join('(\n' + wrap([literal(r[c]) for c in columns]) + '\n)' for r in rows) + ';\n'
    # Only Gorefiend's Grasp already has a runtime override. Keep its other fields exact.
    description = DBC('Spell', (ROOT / 'Payload/dbc/Spell.dbc').read_bytes()).rows[979610]['Description_Lang[0]']
    sql += '\nUPDATE `spell_dbc` SET `SpellClassMask_3` = 1073741824, `EffectRadiusIndex_1` = 9,\n'
    sql += '    `Description_Lang_enUS` =\n    '
    sql += '\n    '.join(literal(description[i:i + 96]) for i in range(0, len(description), 96))
    return sql + '\nWHERE `ID` = 979610;\n'


def main():
    assert not (ROOT / 'Manifest.json').exists(), 'Keep the original staged data and before-state'
    assert not query('SELECT entry FROM item_template WHERE entry BETWEEN 985000 AND 985999')
    assert not query('SELECT ID FROM spell_dbc WHERE ID BETWEEN 985000 AND 985999')
    overrides = query('SELECT * FROM spell_dbc WHERE ID IN (979610,979634)')
    assert {int(r['ID']) for r in overrides} == {979610}, 'Review changed override ownership'
    save(ROOT / 'Before/Overrides.json', overrides)
    donors = query('SELECT * FROM item_template WHERE entry IN (2406,43395)')
    source = {int(r['entry']): r for r in donors}
    items, vendors, conditions = [], [], []
    for g in GLYPHS:
        glyph = copy.deepcopy(source[43395])
        glyph.update(entry=g['item'], name=g['name'], subclass=g['character_class'],
                     displayid=DISPLAY[g['character_class']][0 if g['major'] else 1],
                     AllowableClass=1 << (g['character_class'] - 1), RequiredLevel=15,
                     spellid_1=g['application'], description='', BuyPrice=0, SellPrice=100,
                     RequiredReputationFaction=0, RequiredReputationRank=0, VerifiedBuild=12340)
        items.append(glyph)
        recipe = copy.deepcopy(source[2406])
        # WotLK has no Inscription recipe subclass; techniques use the native Book recipe category.
        recipe.update(entry=g['recipe'], name='Technique: ' + g['name'], subclass=0, Quality=3 if g['major'] else 2,
                      RequiredSkill=773, RequiredSkillRank=g['skill'], spellid_2=g['craft'],
                      description='Teaches you how to inscribe ' + g['name'] + '.', bonding=1,
                      BuyPrice=300000 if g['major'] else 150000, SellPrice=0, BagFamily=16, VerifiedBuild=12340)
        items.append(recipe)
        for vendor, faction in g['vendors']:
            vendors.append(dict(entry=vendor, slot=0, item=g['recipe'], maxcount=0, incrtime=0,
                                ExtendedCost=0, VerifiedBuild=12340))
            conditions.append(dict(SourceTypeOrReferenceId=23, SourceGroup=vendor, SourceEntry=g['recipe'],
                SourceId=0, ElseGroup=0, ConditionTypeOrReference=5, ConditionTarget=0,
                ConditionValue1=faction, ConditionValue2=192 if g['major'] else 224,
                ConditionValue3=0, NegativeCondition=0, ErrorType=0, ErrorTextId=0, ScriptName='',
                Comment=g['name'] + (' - Revered reputation' if g['major'] else ' - Honored reputation')))
    save(ROOT / 'Payload/Items.json', items)
    for name in NAMES:
        raw = (SERVER_DBC / (name + '.dbc')).read_bytes()
        before, candidate = ROOT / 'Before/dbc' / (name + '.dbc'), ROOT / 'Payload/dbc' / (name + '.dbc')
        before.parent.mkdir(parents=True, exist_ok=True)
        candidate.parent.mkdir(parents=True, exist_ok=True)
        before.write_bytes(raw)
        candidate.write_bytes(patch(name, raw, items))
    bindings = [(sid, 'spell_outland_glyph_hits') for sid in (
        -6343, 20271, 53408, 53407, -25914, 601650, 53209, -19434, -2643,
        5938, -8676, -5676, -30455, -601418, -30153, -30213, -33876, -5221, -601404, 47193)]
    bindings += [(sid, script) for sid, script in (
        (-8921, 'spell_outland_moonfire'), (51713, 'spell_outland_shadow_dance'),
        (13750, 'spell_outland_rush_tail'), (-32645, 'spell_outland_envenom'),
        (11129, 'spell_outland_combustion'), (48517, 'spell_outland_eclipse'),
        (48518, 'spell_outland_eclipse'), (979600, 'spell_outland_wraithward'),
        (19263, 'spell_outland_refuge'), (-601418, 'spell_outland_seed_radius'))]
    script_rows = [dict(spell_id=sid, ScriptName=script) for sid, script in bindings]
    sql = migration_sql(items, vendors, conditions, script_rows)
    assert not MIGRATION.exists()
    MIGRATION.write_text(sql, encoding='utf-8', newline='\n')
    save(ROOT / 'Manifest.json', dict(glyphs=GLYPHS, helpers=HELPERS, items=len(items),
        vendors=vendors, conditions=conditions, bindings=script_rows, migration=str(MIGRATION),
        migration_sha256=sha(sql.encode()), staged_only=True, existing_spell_rows=[979610, 979634]))
    print('Prepared 28 glyphs, 56 items, four native DBCs and recipe/vendor/script SQL; nothing published', flush=True)


if __name__ == '__main__':
    main()
