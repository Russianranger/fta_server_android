"""Prepare keyed workbook additions; retain existing placed states and placement notes."""
import argparse
from pathlib import Path
import uuid

from common import DBC, load, save


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    root = parser.parse_args().root.resolve()
    original = load(root / 'Workbook_Artifact_Baseline.json')
    prior = load(Path(r'G:\Codex_Workspace\World_Discoveries_Starter_Areas_20261002') /
                 'Reports/workbook_append.json')
    data = load(root / 'Reports/Data.json')
    stock = {int(v['entry']): v for v in load(root / 'Stock_Donors.json')}
    custom = {v['entry']: v for v in data['items']}
    objects = {v['entry']: v for v in data['objects']}
    all_items = {int(v['entry']): v for v in load(root / 'discovery_items.json')}
    bop = set(data['binding_item_ids']) | set(custom)
    existing_objects = {int(row[1]) for row in original[0]['values'][5:]}
    existing_items = {int(row[0]) for row in original[2]['values'][5:]}
    placements = [row for row in prior['placements'] if row[1] not in existing_objects]
    item_rows = [row for row in prior['items'] if row[0] not in existing_items]
    existing_loot_keys = {(int(row[0]), int(row[3])) for row in original[1]['values'][5:]}
    loot_rows = [row for row in prior['loot'] if (row[0], row[3]) not in existing_loot_keys]
    restored = [len(placements), len(loot_rows), len(item_rows)]
    assert restored == [80, 96, 80]
    for row in placements:
        row[11] = ''
    for row in item_rows:
        if row[0] in bop:
            row[7] += ' Bind on pickup.'
    item_updates = {}
    for number, row in enumerate(original[2]['values'][5:], 6):
        if int(row[0]) in bop:
            source = row[7] or ''
            source = source.replace('Account-bound', 'Bind on pickup').replace('account-bound', 'bind on pickup')
            if 'bind on pickup' not in source.lower():
                source = source.rstrip() + ' Bind on pickup.'
            item_updates[f'H{number}'] = source

    def stock_description(row):
        if int(row['class']) == 2:
            low, high, speed = float(row['dmg_min1']), float(row['dmg_max1']), int(row['delay']) / 1000
            dps = (low + high) / 2 / speed
            desc = f"Requires level {row['RequiredLevel']}. {low:g}-{high:g} damage; {speed:.2f} speed; {dps:.1f} DPS."
            stats = {3: 'Agility', 4: 'Strength', 5: 'Intellect', 6: 'Spirit', 7: 'Stamina'}
            for i in range(1, 11):
                value = int(row['stat_value' + str(i)])
                if value:
                    desc += f" {value:+} {stats.get(int(row['stat_type' + str(i)]), 'rating')}."
            if int(row['RandomProperty']):
                desc += ' Random enchantment.'
            return desc
        if int(row['class']) == 7:
            return 'Existing crafting material; useful for professions at this level.'
        if int(row['class']) == 0:
            return 'Existing food, drink or medicine; requires level ' + row['RequiredLevel'] + '.'
        return 'Existing tool or supply; retains its normal requirements.'

    kind_names = {'food': 'Food', 'drink': 'Drink', 'elixir': 'Elixir', 'potion': 'Remedy / potion'}
    for obj in data['objects']:
        reward = obj['reward']
        pool = [row for row in data['loot'] if row['Entry'] == obj['entry']]
        contents = []
        for row in pool:
            native = stock.get(row['Item'])
            item = custom.get(row['Item'], native)
            count = str(row['MinCount']) if row['MinCount'] == row['MaxCount'] else (
                f"{row['MinCount']}-{row['MaxCount']}")
            chance = 'Guaranteed' if row['Chance'] == 100 else f"{row['Chance']:g}%"
            binding = ' (bind on pickup)' if row['Item'] in custom else ''
            contents.append(f"{chance}: {item['name']} x{count}{binding}")
            description = reward['description'] if row['Item'] in custom else stock_description(item)
            kind = kind_names[reward['kind']] if row['Item'] in custom else (
                'Uncommon weapon' if int(item['class']) == 2 else 'Existing supply')
            loot_rows.append([obj['entry'], obj['name'], row['GroupId'], row['Item'], item['name'],
                              row['MinCount'], row['MaxCount'], row['Chance'] / 100, kind, description])
        detail = reward['description'] if reward else 'Practical supplies for this level.'
        if obj['green_weapon']:
            detail += ' 20% chance of an uncommon weapon: ' + stock[obj['green_weapon']]['name'] + '.'
        placements.append([False, obj['entry'], obj['name'], kind_names[reward['kind']] + ' supply' if reward
                           else 'Supply cache', obj['zone'], obj['location'], obj['level'], '; '.join(contents),
                           detail, obj['scale'], '2-12', ''])
        if reward:
            item_rows.append([reward['entry'], reward['name'], kind_names[reward['kind']], reward['level'],
                              'Common', 20, reward['description'],
                              'Bind on pickup. Found in ' + obj['name'] + '. Existing icon: ' + reward['icon'] + '.'])
    assert len(placements) == 120 and len(item_rows) == 112
    assert len(existing_objects | {row[1] for row in placements}) == 306
    output = root / 'outputs' / str(uuid.uuid4()) / 'World_Discoveries_Placement_Google.xlsx'
    save(root / 'Workbook_Edits.json', dict(output=str(output), sheets=[
        dict(name='Placement', oldLast=191, lastColumn='L', rows=placements, restoredCount=restored[0],
             previewColumn='L', updates={
                 'A2': '306 lootable templates - 40 new discoveries for levels 1-20',
                 'A3': 'Placed: TRUE/FALSE in A6:A311. In Google Sheets, select A6:A311 and choose Insert > Checkbox. '
                       'Existing placed states and placement notes are preserved.'}),
        dict(name='Starter loot', oldLast=478, lastColumn='J', rows=loot_rows, restoredCount=restored[1],
             previewColumn='J', updates={'A2': str(473 + len(loot_rows)) +
                                        ' loot rows. Each new object has its own themed contents.'}),
        dict(name='Custom items', oldLast=244, lastColumn='H', rows=item_rows, restoredCount=restored[2],
             previewColumn='H', updates={'A2': str(239 + len(item_rows)) +
                                        ' custom item references. Discovery consumables bind on pickup.',
                                        **item_updates}),
    ]))
    save(root / 'Reports/Workbook_Plan.json', dict(restored_rows=restored, new_objects=40, new_items=32,
                                                  original_binding_cells=len(item_updates), output=str(output)))
    print('Prepared workbook edits: 306 placements,', 473 + len(loot_rows), 'loot rows, 351 custom items.')


if __name__ == '__main__':
    main()
