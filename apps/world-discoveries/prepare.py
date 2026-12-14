"""Build additions and preservation proofs offline. No deployment or permanent database writes."""
import argparse
from collections import Counter
import math
from pathlib import Path
import re
import shutil
import struct

from catalogue import catalogue
from common import CLIENTS, DBC, MIGRATION, PREFIX, REPO, blank, digest, insert, load, query, save


def chunks(raw):
    cursor = 0
    result = []
    while cursor < len(raw):
        tag, length = struct.unpack_from('<4sI', raw, cursor)
        if cursor + 8 + length > len(raw):
            raise ValueError('Truncated modern M2 chunk')
        result.append((tag, cursor + 8, length))
        cursor += 8 + length
    assert cursor == len(raw)
    return result


def check_blp(raw):
    assert raw[:4] == b'BLP2' and raw[8] == 2, 'Expected native DXT BLP2'
    width, height = struct.unpack_from('<II', raw, 12)
    assert width > 0 and height > 0 and width & (width - 1) == height & (height - 1) == 0
    offsets = struct.unpack_from('<16I', raw, 20)
    sizes = struct.unpack_from('<16I', raw, 84)
    stride = 8 if raw[10] == 0 else 16
    for i, (offset, size) in enumerate(zip(offsets, sizes)):
        if not offset:
            assert size == 0
            continue
        w, h = max(1, width >> i), max(1, height >> i)
        assert size == max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * stride
        assert 148 <= offset and offset + size <= len(raw)
    return dict(width=width, height=height, alpha_depth=raw[9], alpha_encoding=raw[10],
                mipmaps=sum(bool(v) for v in offsets), source_byte_exact=True)


def assets(root, objects):
    exports = {Path(v['path']).stem: Path(v['path']) for v in load(root / 'Export_Models.json')}
    members, models, textures = {}, [], []

    def allocate(member):
        assert member not in members
        members[member] = 1991100000 + len(members)
        return members[member]

    for obj in objects:
        source = exports[obj['model']]
        original = source.read_bytes()
        assert original[:4] == b'MD21' and original[8:12] == b'MD20'
        assert struct.unpack_from('<I', original, 12)[0] == 274
        data = bytearray(original)
        manifest = load(source.with_suffix('.manifest.json'))
        stem = 'WD20_' + re.sub(r'[^a-z0-9]+', '_', obj['asset_name'].lower()).strip('_')
        member = PREFIX + stem + '.m2'
        allocate(member)
        allowed = set()
        skin_map, texture_ids, skin_paths, texture_paths = {}, [], [], []
        baseline = root / 'Original/Assets' / stem
        baseline.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, baseline / source.name)
        shutil.copyfile(source.with_suffix('.manifest.json'), baseline / 'source.manifest.json')
        for kind in ('skins', 'lodSkins'):
            for i, skin in enumerate(manifest.get(kind, [])):
                suffix = f'{i:02}' if kind == 'skins' else f'_lod{i + 1:02}'
                skin_member = PREFIX + stem + suffix + '.skin'
                target = root / 'Payload/Client' / skin_member
                target.parent.mkdir(parents=True, exist_ok=True)
                source_skin = source.parent / skin['file']
                raw_skin = source_skin.read_bytes()
                assert raw_skin[:4] == b'SKIN'
                target.write_bytes(raw_skin)
                shutil.copyfile(source_skin, baseline / source_skin.name)
                skin_map[skin['fileDataID']] = allocate(skin_member)
                skin_paths.append(str(target))
                assert digest(target) == digest(source_skin)
        for i, tex in enumerate(manifest['textures']):
            source_texture = source.parent / tex['file']
            raw_texture = source_texture.read_bytes()
            proof = check_blp(raw_texture)
            tex_member = PREFIX + stem + f'_texture{i}.blp'
            target = root / 'Payload/Client' / tex_member
            target.write_bytes(raw_texture)
            shutil.copyfile(source_texture, baseline / source_texture.name)
            texture_ids.append(allocate(tex_member))
            texture_paths.append(str(target))
            textures.append(dict(member=tex_member, source=str(source_texture), sha256=digest(target), **proof))
        texture_count, texture_offset = struct.unpack_from('<II', data, 8 + 80)
        assert texture_count == len(texture_ids)
        for tag, offset, length in chunks(original):
            if tag not in (b'TXID', b'SFID'):
                continue
            assert length % 4 == 0
            for position in range(offset, offset + length, 4):
                old, = struct.unpack_from('<I', data, position)
                value = texture_ids[(position - offset) // 4] if tag == b'TXID' else skin_map[old] if old else 0
                struct.pack_into('<I', data, position, value)
                allowed.update(range(position, position + 4))
        for i in range(texture_count):
            position = 8 + texture_offset + i * 16
            struct.pack_into('<I', data, position, 0)
            allowed.update(range(position, position + 4))
        changed = {i for i, (a, b) in enumerate(zip(original, data)) if a != b}
        assert len(original) == len(data) and changed <= allowed
        count, offset = struct.unpack_from('<II', original, 8 + 60)
        vertices = [struct.unpack_from('<3f4B4B3f2f2f', original, 8 + offset + i * 48) for i in range(count)]
        assert all(math.isfinite(v) for row in vertices for v in (*row[:3], *row[11:]))
        low = [min(v[i] for v in vertices) for i in range(3)]
        high = [max(v[i] for v in vertices) for i in range(3)]
        extent = max(b - a for a, b in zip(low, high))
        assert extent > 0
        obj.update(member=member, display=796000 + obj['entry'] - 996000,
                   scale=round(obj['extent'] / extent, 6), bounds=[low, high])
        target = root / 'Payload/Client' / member
        target.write_bytes(data)
        # Validate all skin lookup and triangle references against the preserved vertex array.
        for skin_path in skin_paths:
            skin = Path(skin_path).read_bytes()
            ni, oi, nt, ot = struct.unpack_from('<4I', skin, 4)
            indices = struct.unpack_from('<' + 'H' * ni, skin, oi)
            triangles = struct.unpack_from('<' + 'H' * nt, skin, ot)
            assert len(indices) and nt % 3 == 0 and max(indices) < count and max(triangles) < ni
        models.append(dict(entry=obj['entry'], key=stem, model=str(target), source=str(source),
                           skins=skin_paths, textures=texture_paths, scale=obj['scale'], bounds=obj['bounds'],
                           vertices=count, sha256=digest(target), geometry_uv_animations_materials_exact=True,
                           only_changed_file_references=True))
    ids = set(members.values())
    paths = {v.casefold() for v in members}
    for client in CLIENTS.values():
        for line in (client / 'Utils/WarcraftXL/FileDataID.csv').read_text(encoding='utf-8-sig').splitlines():
            value, _, member = line.partition(';')
            assert not (value.isdigit() and int(value) in ids), ('FileDataID collision', client, value)
            assert member.replace('\\', '/').casefold() not in paths
    csv = root / 'Payload/Client/WorldDiscoveries_Level1_20_FileDataID_append.csv'
    csv.write_text(''.join(f'{v};{k.replace(chr(47), chr(92))}\n' for k, v in members.items()), encoding='utf-8')
    save(root / 'Reports/Assets.json', dict(models=models, textures=textures, fdids=members))
    return members


def spells_and_data(root, objects):
    names = ['Spell', 'SpellDuration', 'SpellIcon', 'Item', 'GameObjectDisplayInfo']
    dbcs = {name: DBC(name, (root / 'Baseline' / (name + '.dbc')).read_bytes()) for name in names}
    displays = DBC('ItemDisplayInfo', (root / 'Baseline/ItemDisplayInfo.dbc').read_bytes())
    stock_ids = {v[0] for obj in objects for v in obj['supplies']}
    stock_ids |= {obj['reward']['donor'] for obj in objects if obj['reward']}
    stock = query('SELECT * FROM item_template WHERE entry IN (' + ','.join(map(str, sorted(stock_ids))) + ')')
    by_id = {int(v['entry']): v for v in stock}
    assert set(by_id) == stock_ids
    save(root / 'Stock_Donors.json', stock)
    additions = {name: [] for name in names}
    items, gos, loot, discoveries, bonuses, groups = [], [], [], [], [], []
    for obj in objects:
        entry = obj['entry']
        display = blank(dbcs['GameObjectDisplayInfo'])
        display.update(ID=obj['display'], ModelName=obj['member'].replace('/', '\\'))
        for i, axis in enumerate('XYZ'):
            display['GeoBoxMin' + axis] = obj['bounds'][0][i]
            display['GeoBoxMax' + axis] = obj['bounds'][1][i]
        additions['GameObjectDisplayInfo'].append(display)
        gos.append(dict(entry=entry, type=3, displayId=obj['display'], name=obj['name'],
                        castBarCaption='Search', size=obj['scale'], Data0=1689, Data1=entry,
                        Data2=0, Data3=1, Data9=0, Data12=1, Data15=0, VerifiedBuild=12340))
        discoveries.append(dict(entry=entry, min_xp=2, max_xp=12, enabled=1))
        custom = obj['reward']
        if custom:
            donor = by_id[custom['donor']]
            spell_id = custom['spell']
            icon = displays.rows[int(donor['displayid'])]['InventoryIcon[0]']
            icon_row = dict(ID=spell_id, TextureFilename='Interface\\Icons\\' + icon)
            additions['SpellIcon'].append(icon_row)
            donor_spell = dbcs['Spell'].rows[int(donor['spellid_1'])]
            row = blank(dbcs['Spell'])
            for key in ('Attributes', 'AttributesEx', 'AttributesExB', 'AttributesExC', 'AttributesExD',
                        'AttributesExE', 'AttributesExF', 'InterruptFlags', 'AuraInterruptFlags',
                        'SpellVisualID[0]', 'SpellVisualID[1]', 'SchoolMask', 'DefenseType', 'SpellClassSet'):
                row[key] = donor_spell[key]
            row.update(ID=spell_id, CastingTimeIndex=1, RangeIndex=1, EquippedItemClass=-1,
                       BaseLevel=custom['level'], SpellLevel=custom['level'], ProcChance=100,
                       SpellIconID=spell_id, SpellPriority=50)
            kind = custom['kind']
            category = 4 if kind == 'potion' else 79 if kind == 'elixir' else 59 if kind == 'drink' else 11
            cooldown = 120000 if kind == 'potion' else 3000 if kind == 'elixir' else 1000
            row.update(Category=category, CategoryRecoveryTime=cooldown)
            if custom['duration']:
                duration = custom['duration'] * 1000
                row['DurationIndex'] = spell_id
                additions['SpellDuration'].append(dict(ID=spell_id, Duration=duration,
                                                       DurationPerLevel=0, MaxDuration=duration))
            for i, effect in enumerate(custom['effects']):
                row[f'Effect[{i}]'] = effect['effect']
                row[f'EffectDieSides[{i}]'] = 1
                row[f'EffectBasePoints[{i}]'] = effect['amount'] - 1
                row[f'ImplicitTargetA[{i}]'] = 1
                row[f'EffectAura[{i}]'] = effect.get('aura', 0)
                row[f'EffectMiscValue[{i}]'] = effect.get('misc', 0)
                row[f'EffectAuraPeriod[{i}]'] = effect.get('period', 0)
                row[f'EffectMultipleValue[{i}]'] = 1.0
            for i in range(3):
                row[f'EffectChainAmplitude[{i}]'] = 1.0
            row.update({'Name_Lang[0]': custom['name'], 'Description_Lang[0]': custom['description'],
                        'AuraDescription_Lang[0]': custom['description'] if custom['duration'] else ''})
            additions['Spell'].append(row)
            custom.update(icon=icon, display=int(donor['displayid']), category=category, cooldown=cooldown)
            item = dict(entry=entry, **{'class': 0}, subclass=1 if kind == 'potion' else 2 if kind == 'elixir' else 5,
                        SoundOverrideSubclass=-1, name=custom['name'], displayid=custom['display'], Quality=1,
                        Flags=0, FlagsExtra=0, BuyCount=1, BuyPrice=0, SellPrice=custom['level'] * 2,
                        InventoryType=0, AllowableClass=-1, AllowableRace=-1, ItemLevel=custom['level'] + 4,
                        RequiredLevel=custom['level'], maxcount=0, stackable=20, spellid_1=spell_id,
                        spelltrigger_1=0, spellcharges_1=-1, spellcooldown_1=0,
                        spellcategory_1=category, spellcategorycooldown_1=cooldown, bonding=1,
                        description='', Material=0, FoodType=0, VerifiedBuild=12340)
            items.append(item)
            item_row = dict(ID=entry, ClassID=0, SubclassID=item['subclass'], Sound_Override_Subclassid=-1,
                            Material=0, DisplayInfoID=custom['display'], InventoryType=0, SheatheType=0)
            additions['Item'].append(item_row)
            if custom['group']:
                groups.append(dict(id=custom['group'], spell_id=spell_id))
            if any(v['effect'] == 10 or v.get('aura') == 8 for v in custom['effects']):
                bonuses.append(dict(entry=spell_id, direct_bonus=0, dot_bonus=0, ap_bonus=0, ap_dot_bonus=0,
                                    comments=custom['name'] + ' - fixed discovery healing'))
            loot.append(dict(Entry=entry, Item=entry, Reference=0, Chance=100, QuestRequired=0,
                             LootMode=1, GroupId=0, MinCount=1, MaxCount=2, Comment=obj['name']))
        for item_id, low, high, chance in obj['supplies']:
            assert int(by_id[item_id]['RequiredLevel']) <= obj['level'], (entry, item_id, 'level mismatch')
            loot.append(dict(Entry=entry, Item=item_id, Reference=0, Chance=chance, QuestRequired=0,
                             LootMode=1, GroupId=0, MinCount=low, MaxCount=high, Comment=obj['name']))
    for name, rows in additions.items():
        dbc = dbcs[name]
        for row in rows:
            assert row['ID'] not in dbc.rows, (name, row['ID'], 'collision')
            dbc.put(row)
        dbc.verify_preserved()
        out = root / 'Payload/Client/DBFilesClient' / (name + '.dbc')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(dbc.encode())
    current = load(root / 'discovery_items.json')
    bound = [int(v['entry']) for v in current if int(v['class']) == 0]
    assert len(bound) == 116 and all(int(v['bonding']) == 1 for v in current if int(v['class']) == 0)
    sql = [
        '-- Level 1-20 World Discoveries: namespaced props, BOP consumables, no permanent placements.\n',
        '-- Spell definitions live in the client/server DBCs; no spell_dbc overrides are introduced.\n',
        '-- Clear only the account-bound flag on the existing discovery consumables. Gear is unchanged.\n',
        'UPDATE `item_template` SET `bonding` = 1, `Flags` = `Flags` & ~134217728\nWHERE `entry` IN (\n',
        ',\n'.join(', '.join(map(str, bound[i:i + 12])) for i in range(0, len(bound), 12)) + ');\n',
    ]
    for table, rows, key in [('item_template', items, 'entry'), ('spell_bonus_data', bonuses, 'entry'),
                             ('gameobject_template', gos, 'entry'), ('gameobject_loot_template', loot, 'Entry'),
                             ('world_discovery_template', discoveries, 'entry')]:
        values = sorted({v[key] for v in rows})
        # Split the ID lists so long migrations remain readable without broadening their ownership scope.
        for chunk in (values[i:i + 10] for i in range(0, len(values), 10)):
            sql.append(f'DELETE FROM `{table}` WHERE `{key}` IN (' + ', '.join(map(str, chunk)) + ');\n')
        sql.append(insert(table, rows))
    ids = [v['spell_id'] for v in groups]
    for chunk in (ids[i:i + 10] for i in range(0, len(ids), 10)):
        sql.append('DELETE FROM `spell_group` WHERE `id` IN (1, 2) AND `spell_id` IN ('
                   + ', '.join(map(str, chunk)) + ');\n')
    sql.append(insert('spell_group', groups))
    target = REPO / 'data/sql/updates/pending_db_world' / MIGRATION
    target.write_text(''.join(sql), encoding='utf-8', newline='\n')
    copy = root / 'Payload/Server/Data/data/sql/updates/db_world' / MIGRATION
    copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(target, copy)
    save(root / 'Payload/DBC_Additions.json', additions)
    save(root / 'Reports/Data.json', dict(objects=objects, items=items, gameobjects=gos, loot=loot,
                                        discoveries=discoveries, bonuses=bonuses, groups=groups,
                                        binding_item_ids=bound, spell_dbc_new_rows=0))
    pools = [tuple((v['Item'], v['Chance'], v['MinCount'], v['MaxCount']) for v in loot if v['Entry'] == o['entry'])
             for o in objects]
    assert len(set(pools)) == 40
    print(f'Prepared {len(gos)} objects, {len(items)} custom items, {len(loot)} loot rows; 116 binding fixes.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    root = parser.parse_args().root.resolve()
    (root / 'Reports').mkdir(exist_ok=True)
    objects = catalogue()
    assert set(v['level'] for v in objects) == set(range(1, 21))
    assert set(Counter(tuple(v['band']) for v in objects).values()) == {10}
    assets(root, objects)
    spells_and_data(root, objects)


if __name__ == '__main__':
    main()
