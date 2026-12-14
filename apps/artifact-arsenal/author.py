"""Author a narrow, forward-only item/proc migration; spell definitions remain in DBCs."""
import json
import sys
from data import BINDINGS, BURSTS, ITEMS, PROCS, ROOT, SQL


def literal(value):
    if isinstance(value,str):
        return "'"+value.replace('\\','\\\\').replace("'","''")+"'"
    return str(value)


def statements():
    audit = json.loads((ROOT/'Audit/Database.json').read_text())
    existing = {int(row['entry']):row for row in audit['items']}
    references = {int(row['entry']):row for row in audit['references']}
    expected = {}
    text = '-- Artifact-level combat identities for the three existing Legion artifact item entries.\n'
    text += '-- Spell definitions are appended to every client/server Spell.dbc, without spell_dbc mirrors.\n'
    text += 'START TRANSACTION;\n'
    for entry,spec in ITEMS.items():
        values = dict(Quality=6,ItemLevel=296,RequiredLevel=0,RequiredSkill=0,RequiredSkillRank=0,
            requiredspell=0,requiredhonorrank=0,RequiredCityRank=0,RequiredReputationFaction=0,
            RequiredReputationRank=0,ScalingStatDistribution=0,
            ScalingStatValue=0,dmg_min1=spec['damage'][0],dmg_max1=spec['damage'][1],dmg_type1=0,
            dmg_min2=0,dmg_max2=0,dmg_type2=0,delay=spec['delay'],armor=spec.get('armor',0),
            block=spec.get('block',0),description=spec['description'])
        for index in range(1,11):
            stat,amount = spec['stats'][index-1] if index <= len(spec['stats']) else (0,0)
            values.update({f'stat_type{index}':stat,f'stat_value{index}':amount})
        for index in range(1,6):
            values.update({f'spellid_{index}':spec['spell'] if index == 1 else 0,
                f'spelltrigger_{index}':1,f'spellcharges_{index}':0,f'spellppmRate_{index}':0,
                f'spellcooldown_{index}':-1,f'spellcategory_{index}':0,f'spellcategorycooldown_{index}':-1})
        for index,color in enumerate(spec['sockets'],1):
            values.update({f'socketColor_{index}':color,f'socketContent_{index}':0})
        values['socketBonus'] = int(references[49623 if entry == 900960 else 50729]['socketBonus'])
        assert set(values).issubset(existing[entry]), sorted(set(values)-set(existing[entry]))
        expected[entry] = values
        text += 'UPDATE `item_template` SET\n'
        text += ',\n'.join(f'    `{key}` = {literal(value)}' for key,value in values.items())
        text += f'\nWHERE `entry` = {entry};\n'
    bindings = sorted(BINDINGS.items())
    for offset in range(0,len(bindings),5):
        group = bindings[offset:offset+5]
        ids = ', '.join(str(row[0]) for row in group)
        text += f'DELETE FROM `spell_script_names` WHERE `spell_id` IN ({ids});\n'
        text += 'INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES\n'
        text += ',\n'.join(f'({sid}, {literal(name)})' for sid,name in group)+';\n'
    ids = ', '.join(str(row[0]) for row in PROCS)
    text += f'DELETE FROM `spell_proc` WHERE `SpellId` IN ({ids});\n'
    text += 'INSERT INTO `spell_proc` (\n'
    text += '    `SpellId`, `ProcFlags`, `SpellTypeMask`, `SpellPhaseMask`, `HitMask`,\n'
    text += '    `DisableEffectsMask`, `Chance`, `Cooldown`, `AttributesMask`\n) VALUES\n'
    text += ',\n'.join(f'({sid}, {flags}, {0 if sid == 901612 else 1}, {0 if sid == 901612 else 2}, '
        f'{mask}, {disabled}, 100, {cooldown}, '
        '0)' for sid,flags,mask,cooldown,disabled in PROCS)+';\n'
    ids = ', '.join(map(str,BURSTS))
    text += f'DELETE FROM `spell_bonus_data` WHERE `entry` IN ({ids});\n'
    text += 'INSERT INTO `spell_bonus_data` (\n    `entry`, `direct_bonus`, `dot_bonus`, '
    text += '`ap_bonus`, `ap_dot_bonus`, `comments`\n) VALUES\n'
    text += ',\n'.join(f'({sid}, 0, 0, 0, 0, \'Artifact Arsenal - scripted attack power scaling\')'
        for sid in BURSTS)+';\n'
    text += 'COMMIT;\n'
    return text,expected


if __name__ == '__main__':
    text,expected = statements()
    assert not SQL.exists() or '--refresh' in sys.argv, 'Explicitly refresh the owned pending migration'
    assert not (ROOT/'Deployment_Receipt.json').exists(), 'Create a forward revision after deployment'
    SQL.write_text(text,encoding='utf-8',newline='\n')
    (ROOT/'Expected_Items.json').write_text(json.dumps(expected,indent=2)+'\n')
    print('Authored',SQL.name,'for',len(expected),'existing items')
