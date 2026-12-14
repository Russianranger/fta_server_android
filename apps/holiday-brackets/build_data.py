"""Build deterministic SQL and additive build-12340 DBC payloads from audited baselines."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import struct

from profiles import LOOT_MODES, NEW_ITEMS, NEW_SPELLS, REWARDS


def literal(value):
    if value is None:
        return 'NULL'
    if isinstance(value, str):
        return "'" + value.replace('\\', '\\\\').replace("'", "''") + "'"
    return str(value)


def item_rows(baseline):
    result = []
    for profile in NEW_ITEMS:
        row = copy.deepcopy(baseline[profile['donor']])
        row.update(entry=profile['entry'], name=row['name'] + f" ({profile['level']})",
                   ItemLevel=profile['ilvl'], RequiredLevel=profile['level'], Quality=4,
                   DisenchantID={60: 65, 70: 67, 80: 68}[profile['level']],
                   RequiredDisenchantSkill={60: 225, 70: 300, 80: 375}[profile['level']], BuyPrice=0)
        row['SellPrice'] = round(row['SellPrice'] * profile['ilvl'] / baseline[profile['donor']]['ItemLevel'])
        for i in range(1, 11):
            stat, value = profile['stats'][i - 1] if i <= len(profile['stats']) else (0, 0)
            row[f'stat_type{i}'], row[f'stat_value{i}'] = stat, value
        for slot, spell in profile.get('spells', {}).items():
            row[f'spellid_{slot}'] = spell
        if 'armor' in profile:
            row['armor'] = profile['armor']
            row['ArmorDamageModifier'] = 0
        if 'dps' in profile:
            old_average = (row['dmg_min1'] + row['dmg_max1']) / 2
            factor = profile['dps'] * row['delay'] / 1000 / old_average
            row['dmg_min1'] = round(row['dmg_min1'] * factor, 3)
            row['dmg_max1'] = round(row['dmg_max1'] * factor, 3)
            row['dmg_min2'] = row['dmg_max2'] = 0
            if profile['entry'] == 812619:
                row['ArmorDamageModifier'] = baseline[39256]['ArmorDamageModifier']
        if profile['level'] == 60:
            row['socketBonus'] = row['GemProperties'] = 0
            for i in range(1, 4):
                row[f'socketColor_{i}'] = row[f'socketContent_{i}'] = 0
        result.append(row)
    return result


def insert_rows(table, rows):
    columns = list(rows[0])
    lines = [f'INSERT INTO `{table}` (']
    for start in range(0, len(columns), 4):
        suffix = ',' if start + 4 < len(columns) else ') VALUES'
        lines.append('    ' + ', '.join('`' + c + '`' for c in columns[start:start + 4]) + suffix)
    for index, row in enumerate(rows):
        values = [literal(row[column]) for column in columns]
        for start in range(0, len(values), 8):
            prefix = '(' if start == 0 else '    '
            suffix = ',' if start + 8 < len(values) else (');' if index == len(rows) - 1 else '),')
            lines.append(prefix + ', '.join(values[start:start + 8]) + suffix)
    return '\n'.join(lines)


def loot_row(entry, item, chance=0, mode=1, group=1, count=1, quest=0, comment='Seasonal bracket reward'):
    return dict(Entry=entry, Item=item, Reference=0, Chance=chance, QuestRequired=quest,
                LootMode=mode, GroupId=group, MinCount=count, MaxCount=count, Comment=comment)


def loot_rows(event, entry):
    rows = []
    for level, rewards in REWARDS[event].items():
        for item in rewards['regular']:
            rows.append(loot_row(entry, item, mode=LOOT_MODES[level], comment=f'{event} - level {level} gear'))
        for item in rewards['rare']:
            if level == 80:
                continue  # Keep the native daily-bag gate; lower brackets cannot use that queue.
            chance = 8 if event == 'coren' else 2 if event == 'horseman' else 1.4
            rows.append(loot_row(entry, item, chance, LOOT_MODES[level], 0,
                                 comment=f'{event} - level {level} rare gear'))
    return rows


def sql(rows):
    def delete_items(table, column):
        return '\n'.join(f'DELETE FROM `{table}` WHERE `{column}` IN (' +
                         ', '.join(str(r['entry']) for r in rows[start:start + 8]) + ');'
                         for start in range(0, len(rows), 8))

    parts = ['-- Seasonal bosses: locked 60/70/80 loot (Ahune 70/80); initial raid-tier item budgets.',
             '-- Existing item templates and already-owned equipment are not rewritten.',
             delete_items('item_template', 'entry'), insert_rows('item_template', rows)]
    # Item.dbc mirrors are useful to server tooling too; clients receive the identical metadata via Patch-I.
    dbc = [dict(ID=r['entry'], ClassID=r['class'], SubclassID=r['subclass'],
                Sound_Override_Subclassid=r['SoundOverrideSubclass'],
                Material=r['Material'], DisplayInfoID=r['displayid'], InventoryType=r['InventoryType'],
                SheatheType=r['sheath']) for r in rows]
    parts.extend([delete_items('item_dbc', 'ID'), insert_rows('item_dbc', dbc)])
    for event, table, entries in [('coren', 'creature_loot_template', [23872]),
                                  ('horseman', 'creature_loot_template', [23682]),
                                  ('ahune', 'gameobject_loot_template', [28682, 28683])]:
        for entry in entries:
            reward_rows = loot_rows(event, entry)
            if event == 'coren':
                # Keep the existing reference alive and apply bracket modes inside it.
                regular = [r for r in reward_rows if r['GroupId'] == 1]
                for row in regular:
                    row['Entry'] = 34284
                parts += ['DELETE FROM `reference_loot_template` WHERE `Entry` = 34284;',
                          insert_rows('reference_loot_template', regular)]
                reward_rows = [r for r in reward_rows if r['GroupId'] == 0]
                reference = loot_row(entry, 1, 100, 7, 0)
                reference['Reference'] = 34284
                reward_rows.append(reference)
                reward_rows += [loot_row(entry, item, chance, 6, 0) for item, chance in
                                [(33977, 4), (37828, 4), (37863, 8)]]
                reward_rows += [loot_row(entry, item, 100, 7, 0) for item in (38280, 38281)]
            elif event == 'horseman':
                reward_rows += [loot_row(entry, 33277, 100, 7, 0, quest=1),
                                loot_row(entry, 34068, 30, 7, 0, 3)]
                reward_rows += [loot_row(entry, item, chance, 6, 0) for item, chance in
                                [(33154, 8), (33176, 10), (33292, 8), (37011, 20), (37012, 1)]]
                reward_rows[-6]['MaxCount'] = 6  # Preserve the native 3-6 weighted lanterns.
                recipe = loot_row(entry, 50501, 0.2, 1, 0, comment='Preserved native random recipe reference')
                recipe['Reference'] = 50501
                reward_rows.append(recipe)
            else:
                reward_rows += [loot_row(entry, item, chance, 3, 0, count) for item, chance, count in
                                [(35498, 3, 1), (35557, 100, 2), (35720, 3, 6), (35723, 100, 1)]]
                reward_rows.append(loot_row(entry, 53641, 3, 2, 0))
                if entry == 28683:
                    for row in reward_rows:
                        if row['Item'] == 35557:
                            row.update(Chance=28, MinCount=1, MaxCount=2)
                        elif row['Item'] == 35720:
                            row.update(MinCount=5, MaxCount=6)
            parts += [f'DELETE FROM `{table}` WHERE `Entry` = {entry};', insert_rows(table, reward_rows)]
    # Daily bags remain native level-80 rewards, but cannot bypass the new gear budget.
    for bag, old_item, replacement in [(54535, 48663, 812611), (54536, 54806, 812619)]:
        chance = 8 if bag == 54535 else 1.4
        parts += [f'DELETE FROM `item_loot_template` WHERE `Entry` = {bag} '
                  f'AND `Item` IN ({old_item}, {replacement});',
                  insert_rows('item_loot_template', [loot_row(bag, replacement, chance, 1, 0)])]
    parts += [
        '-- Access quests and faction hand-ins; leave RDF reward quests 25482-25484 at their native gate.',
        'UPDATE `quest_template` SET `MinLevel` = 60, `QuestLevel` = -1\n'
        'WHERE `ID` IN (11135, 11220, 11392, 11401, 11404, 11405, 12062, 12318, 12491, 12492);',
        'UPDATE `quest_template` SET `MinLevel` = 70, `QuestLevel` = -1\n'
        'WHERE `ID` IN (11691, 11696, 11955, 11972);',
        'UPDATE `item_template` SET `RequiredLevel` = 60 WHERE `entry` IN (38280, 38281);',
    ]
    return parts[0] + ''.join(('\n' if part.startswith('INSERT INTO') else '\n\n') + part
                             for part in parts[1:]) + '\n'


def dbc_payload(name, original, rows):
    magic, count, fields, size, string_size = struct.unpack_from('<4s4I', original)
    expected = 8 if name == 'Item' else 234
    assert magic == b'WDBC' and fields == expected and size == expected * 4
    assert len(original) == 20 + count * size + string_size
    records = [original[20 + i * size:20 + (i + 1) * size] for i in range(count)]
    lookup = {struct.unpack_from('<I', r)[0]: r for r in records}
    assert len(lookup) == count
    additions = []
    reserved = set(lookup)
    if name == 'Item':
        for r in rows:
            assert r['entry'] not in reserved, f'Item ID collision: {r["entry"]}'
            reserved.add(r['entry'])
            additions.append(struct.pack('<8i', r['entry'], r['class'], r['subclass'], r['SoundOverrideSubclass'],
                                         r['Material'], r['displayid'], r['InventoryType'], r['sheath']))
    else:
        for profile in NEW_SPELLS:
            assert profile['entry'] not in reserved, f'Spell ID collision: {profile["entry"]}'
            reserved.add(profile['entry'])
            record = bytearray(lookup[profile['donor']])
            struct.pack_into('<I', record, 0, profile['entry'])
            for effect, value in profile['points'].items():
                struct.pack_into('<i', record, (80 + effect) * 4, value)
            additions.append(bytes(record))
    strings = original[20 + count * size:]
    output = struct.pack('<4s4I', magic, count + len(additions), fields, size, string_size)
    output += b''.join(records + additions) + strings
    assert output[20:20 + count * size] == original[20:20 + count * size]
    assert output[-string_size:] == strings
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--items', type=Path, required=True, help='Audited full item_template rows as JSON')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, help='Directory containing existing Item.dbc and Spell.dbc')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    baseline = {r['entry']: r for r in json.loads(args.items.read_text(encoding='utf-8'))}
    rows = item_rows(baseline)
    (args.output / 'items.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
    (args.output / 'world.sql').write_text(sql(rows), encoding='utf-8', newline='\n')
    if args.baseline:
        for name in ('Item', 'Spell'):
            original = (args.baseline / (name + '.dbc')).read_bytes()
            output = dbc_payload(name, original, rows)
            (args.output / (name + '.dbc')).write_bytes(output)
            print(name, hashlib.sha256(output).hexdigest())


if __name__ == '__main__':
    main()
