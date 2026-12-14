"""Apply the owned shaman changes to a target's existing build-12340 DBCs.

The schema-aware portlib path is explicit; every unrelated record stays byte exact.
Earthquake's visual graph and models are prepared separately from the Legion source.
"""
from pathlib import Path
import argparse
import importlib
import json
import struct


ELEMENTAL_BLAST = 89088
ELEMENTAL_MASTERY = 16166
NATURES_SWIFTNESS = 16188
EARTHQUAKE = 883256
EARTHQUAKE_LEGION = 883257
BLAST_MASK = 0x10000
COOLDOWN_ON_EVENT = 0x02000000

TALENT_EFFECTS = {
    **dict.fromkeys([16035, 16105, 16106, 16107, 16108], 0),  # Concussion
    **dict.fromkeys([16038, 16160, 16161], 1),  # Call of Flame
    **dict.fromkeys([16039, 16109, 16110, 16111, 16112], 0),  # Convection
    **dict.fromkeys([16089, 60184, 60185, 60187, 60188], 0),  # Elemental Fury
    **dict.fromkeys([16578, 16579, 16580, 16581, 16582], 0),  # Lightning Mastery
    **dict.fromkeys([28999, 29000], 0),  # Elemental Reach
    **dict.fromkeys([29062, 29064, 29065], 0),  # Eye of the Storm pushback protection
    **dict.fromkeys([51480, 51481, 51482], 1),  # Lava Flows
    **dict.fromkeys([62097, 62098, 62099, 62100, 62101], 1),  # Shamanism
    ELEMENTAL_MASTERY: 0,
    NATURES_SWIFTNESS: 0,
    16246: 0,  # Clearcasting cost modifier; damage modifier is handled below.
    53817: 0,  # Maelstrom cast time
    838437: 0,  # Custom Lava Burst / Elemental Blast bonus
    839436: 0,  # Custom Elemental Blast bonus
}


def sql_spell_row(table, row, columns):
    """Match DBCDatabaseLoader's SELECT * positional layout, including mask words.

    spell_dbc's nine mask column labels are grouped A/B/C. The C++ loader consumes
    their physical order as effect0ABC, effect1ABC, effect2ABC. Renaming or mapping
    these columns by their labels transposes the masks and breaks spell modifiers.
    """
    assert len(columns) == len(table.fields) == 234
    return {column: row[field[0]] for column, field in zip(columns, table.fields)}


def spell_changes(table, earthquake_visual):
    owned = set(TALENT_EFFECTS) | {ELEMENTAL_BLAST, EARTHQUAKE_LEGION}
    blast = dict(table.rows[ELEMENTAL_BLAST])
    # Native SpellEntry's direct coefficient (field 227) agrees with spell_bonus_data.
    blast['Field227'] = 0.94215
    table.put(blast)
    for spell, effect in TALENT_EFFECTS.items():
        row = dict(table.rows[spell])
        key = f'EffectSpellClassMaskC[{effect}]'
        row[key] |= BLAST_MASK
        if spell == 16246:
            row['EffectSpellClassMaskC[1]'] |= BLAST_MASK
        if spell == 53817:
            row['EffectSpellClassMaskC[1]'] |= BLAST_MASK  # Keep the Maelstrom melee swing timer.
        if spell in (29062, 29064, 29065) and 'Elemental Blast' not in row['Description_Lang[0]']:
            row['Description_Lang[0]'] = row['Description_Lang[0]'].replace(
                'Lightning Bolt', 'Elemental Blast, Lightning Bolt')
        if 16578 <= spell <= 16582:
            row['Description_Lang[0]'] = (
                'Reduces the cast time of your Lightning Bolt, Chain Lightning, Lava Burst, '
                'and Elemental Blast spells by $/1000;S1 sec.')
        if spell == 53817 and 'Elemental Blast' not in row['Description_Lang[0]']:
            row['Description_Lang[0]'] = row['Description_Lang[0]'].replace(
                'Lesser Healing Wave', 'Elemental Blast, Lesser Healing Wave')
        if spell in (ELEMENTAL_MASTERY, NATURES_SWIFTNESS):
            row['Attributes'] &= ~COOLDOWN_ON_EVENT
            if spell == ELEMENTAL_MASTERY:
                # The core deliberately restricts the native broad mask to Bolt / CL / LvB.
                for word, mask in zip('ABC', (3, 0x1000, BLAST_MASK)):
                    row[f'EffectSpellClassMask{word}[0]'] = mask
            description = row['Description_Lang[0]']
            if '3 shared charges.' not in description:
                row['Description_Lang[0]'] = description + '\n\n3 shared charges.'
        table.put(row)

    clone = dict(table.rows[EARTHQUAKE])
    clone.update(ID=EARTHQUAKE_LEGION)
    clone['Name_Lang[0]'] = 'Earthquake (Legion)'
    clone['SpellVisualID[0]'] = earthquake_visual
    if EARTHQUAKE_LEGION in table.rows:
        assert table.rows[EARTHQUAKE_LEGION] == clone, 'Earthquake variant ID is already occupied'
    table.put(clone)
    assert all(table.records.get(spell) == record for spell, record in table.original_records.items()
               if spell not in owned), 'Unrelated Spell record changed'
    assert table.strings.startswith(table.original[20 + len(table.original_records) * table.size:])
    return owned


def append_visual_rows(table, rows):
    for row in rows:
        canonical = dict(row)
        for key, kind, _ in table.fields:
            if kind == 'float':
                canonical[key] = struct.unpack('<f', struct.pack('<f', canonical[key]))[0]
        if row['ID'] in table.rows:
            assert table.rows[row['ID']] == canonical, (table.name, row['ID'], 'ID already occupied')
        else:
            table.put(canonical)
    assert all(table.records[entry] == record for entry, record in table.original_records.items())
    assert table.strings.startswith(table.original[20 + len(table.original_records) * table.size:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--portlib', type=Path, required=True)
    parser.add_argument('--earthquake-visual', type=int, required=True)
    args = parser.parse_args()
    import sys
    sys.path.insert(0, str(args.portlib))
    module = importlib.import_module('portlib')
    table = module.DBC('Spell', args.input.read_bytes())
    owned = spell_changes(table, args.earthquake_visual)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(table.encode())
    print('Verified', len(owned), 'owned rows and byte-exact unrelated Spell records.')
    visual_rows = json.loads(Path(__file__).with_name('earthquake_rows.json').read_text(encoding='utf-8'))
    for name, rows in visual_rows.items():
        visual = module.DBC(name, args.input.with_name(name + '.dbc').read_bytes())
        append_visual_rows(visual, rows)
        args.output.with_name(name + '.dbc').write_bytes(visual.encode())
        print('Verified additive', name, 'rows with unchanged originals.')


if __name__ == '__main__':
    main()
