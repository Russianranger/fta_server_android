"""Add the third cosmetic Earthquake to each target's current build-12340 DBCs.

The original two variants and every existing record/string remain byte exact.
Use a separate output directory and the maintained SpellVisualAuthoring DBC tools.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import struct


BASE_SPELL = 883256
THIRD_SPELL = 883258
THIRD_VISUAL = 983258
THIRD_NAME = 'Earthquake (MoP)'
TABLES = ('Spell', 'SpellVisual', 'SpellVisualKit', 'SpellVisualEffectName')


def apply(tables, graph):
    spell = tables['Spell']
    row = dict(spell.rows[BASE_SPELL])
    row.update(ID=THIRD_SPELL)
    row['Name_Lang[0]'] = THIRD_NAME
    row['SpellVisualID[0]'] = THIRD_VISUAL
    if THIRD_SPELL in spell.rows:
        assert spell.rows[THIRD_SPELL] == row, 'Third Earthquake ID is occupied by different data'
    else:
        spell.put(row)
    for name in TABLES[1:]:
        table = tables[name]
        rows = graph[name]
        assert len(rows) == 1 and rows[0]['ID'] == THIRD_VISUAL
        for source in rows:
            canonical = dict(source)
            assert set(canonical) == {field[0] for field in table.fields}, name
            for field, kind, _ in table.fields:
                if kind == 'float':
                    canonical[field] = struct.unpack('<f', struct.pack('<f', canonical[field]))[0]
            if THIRD_VISUAL in table.rows:
                assert table.rows[THIRD_VISUAL] == canonical, (name, 'Third visual ID is occupied')
            else:
                table.put(canonical)
    for name, table in tables.items():
        table.verify_preserved()
        old_strings = table.original[20 + len(table.original_records) * table.size:]
        assert table.strings.startswith(old_strings), (name, 'Original string block changed')
    assert tables['SpellVisual'].rows[THIRD_VISUAL]['PersistentAreaKit'] == THIRD_VISUAL
    assert tables['SpellVisualKit'].rows[THIRD_VISUAL]['WorldEffect'] == THIRD_VISUAL


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input_dir', type=Path)
    parser.add_argument('output_dir', type=Path)
    parser.add_argument('--dbc-tools', type=Path, required=True)
    args = parser.parse_args()
    assert args.input_dir.resolve() != args.output_dir.resolve(), 'Use a separate output directory'
    spec = importlib.util.spec_from_file_location('earthquake_dbc_io', args.dbc_tools / 'native_io.py')
    tools = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tools)
    tables = {name: tools.DBC(name, (args.input_dir / (name + '.dbc')).read_bytes()) for name in TABLES}
    graph = json.loads(Path(__file__).with_name('earthquake_third_rows.json').read_text(encoding='utf-8'))
    sound = tools.DBC('SoundEntries', (args.input_dir / 'SoundEntries.dbc').read_bytes())
    assert graph['SpellVisualKit'][0]['SoundID'] in sound.rows, 'Existing earthquake loop is missing'
    assert all(kit in tables['SpellVisualKit'].rows for kit in (950014, 950015)), 'Cast kits are missing'
    apply(tables, graph)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        encoded = table.encode()
        readback = tools.DBC(name, encoded)
        assert all(readback.records.get(entry) == record for entry, record in table.original_records.items())
        assert readback.rows[THIRD_SPELL if name == 'Spell' else THIRD_VISUAL] == table.rows[
            THIRD_SPELL if name == 'Spell' else THIRD_VISUAL]
        (args.output_dir / (name + '.dbc')).write_bytes(encoded)
    print('Verified third Earthquake and three visual rows; all original rows/strings preserved.')


if __name__ == '__main__':
    main()
