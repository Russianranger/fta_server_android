"""Data-only helpers for shared starting quests, friendly cities, and caster wands.

No server build is required. Deployment must preserve the other DBC records and
run the character migration once while worldserver is stopped.
"""

import struct

CUSTOM_LINEAGE = {9: 2, 14: 11, 17: 6, 22: 4, 23: 4, 24: 2, 25: 1, 26: 2}
STARTING_AREAS = {1, 9, 12, 14, 85, 130, 141, 154, 215, 3430, 3431, 3433, 3524, 3525, 3526}
CLASS_SORTS = {-81, -82, -141, -161, -162, -261, -262, -263, -61}
# Racial ability tutorials and complementary narrative versions keep their lineage.
PROTECTED_STARTING_QUESTS = {8346, 9283, 9280, 9369, 9327, 9329}
CITY_FACTIONS = {0: (72, 47, 69, 54, 930), 1: (76, 68, 81, 530, 911)}
CASTER_CLASSES = {5, 8, 9}
STARTER_WAND = 811287


def faction_masks(races):
    return {team: sum(1 << (race - 1) for race, info in races.items() if info['team'] == team)
            for team in (0, 1)}


def shared_starting_quest(quest):
    if quest['ID'] in PROTECTED_STARTING_QUESTS:
        return False
    return quest['QuestSortID'] in STARTING_AREAS or (
        quest['QuestSortID'] in CLASS_SORTS and quest['MinLevel'] == 1
        and 1 <= quest['QuestLevel'] <= 4)


def expanded_quest_mask(quest, races):
    mask = quest['AllowableRaces']
    if not mask or not shared_starting_quest(quest):
        return mask
    masks = faction_masks(races)
    present = [team for team in (0, 1) if mask & masks[team]]
    # A quest that names races on both teams is left unchanged.
    if len(present) != 1:
        return mask
    return mask | masks[present[0]]


def repair_faction_dbc(data, races):
    magic, count, fields, size, strings = struct.unpack_from('<4s4I', data)
    assert magic == b'WDBC' and size == fields * 4
    assert len(data) == 20 + count * size + strings
    result = bytearray(data)
    changed = []
    masks = faction_masks(races)
    for index in range(count):
        offset = 20 + index * size
        row = list(struct.unpack_from('<' + 'I' * fields, data, offset))
        team = next((team for team, cities in CITY_FACTIONS.items() if row[0] in cities), None)
        if team is None:
            continue
        assert row[6:10] == [0, 0, 0, 0]
        for slot in range(4):
            race_mask = row[2 + slot]
            old_base = struct.unpack('<i', struct.pack('<I', row[10 + slot]))[0]
            if not race_mask & masks[team] or old_base >= 3000:
                continue
            assert not race_mask & masks[1 - team] and row[14 + slot] & 0x10
            # Only allied Neutral slots change. Home-race and enemy values retain their identity.
            struct.pack_into('<i', result, offset + (10 + slot) * 4, 3100)
            changed.append({'faction': row[0], 'slot': slot, 'old_base': old_base, 'new_base': 3100})
    assert len(changed) == 5
    return bytes(result), changed


def repair_outfit_dbc(data, playable, item_templates):
    magic, count, fields, size, strings = struct.unpack_from('<4s4I', data)
    assert magic == b'WDBC' and fields == 77 and size == 296
    assert len(data) == 20 + count * size + strings
    wand = item_templates[STARTER_WAND]
    assert wand['class'] == 2 and wand['subclass'] == 19 and wand['InventoryType'] == 26
    assert wand['RequiredLevel'] <= 1 and wand['AllowableClass'] == -1 and wand['AllowableRace'] == -1
    result = bytearray(data)
    changed = []
    for index in range(count):
        offset = 20 + index * size
        row = struct.unpack_from('<I4B72i', data, offset)
        if row[1] not in playable or row[2] not in CASTER_CLASSES:
            continue
        items = row[5:29]
        if any(item_templates.get(item, {}).get('subclass') == 19
               and item_templates.get(item, {}).get('class') == 2 for item in items):
            continue
        slot = next((i for i, item in enumerate(items) if item <= 0), None)
        assert slot is not None, ('No free outfit item slot', row[0])
        struct.pack_into('<i', result, offset + 8 + slot * 4, STARTER_WAND)
        struct.pack_into('<i', result, offset + 104 + slot * 4, wand['displayid'])
        struct.pack_into('<i', result, offset + 200 + slot * 4, wand['InventoryType'])
        changed.append({'id': row[0], 'race': row[1], 'class': row[2], 'sex': row[3], 'slot': slot + 1})
    return bytes(result), changed
