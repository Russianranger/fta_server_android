"""Repair arena banner attachment records in extracted WotLK DBC files."""
from pathlib import Path
import argparse
import struct

EFFECTS = {7151: 3228, 7152: 3268, 7153: 3269, 7154: 3270}

def parse(raw):
    magic, count, fields, size, strings = struct.unpack_from('<4s4I', raw)
    assert magic == b'WDBC' and size == fields * 4
    assert len(raw) == 20 + count * size + strings
    rows = list(struct.iter_unpack('<' + 'I' * fields, raw[20:20 + count * size]))
    assert len({row[0] for row in rows}) == count
    return fields, rows, raw[20 + count * size:]

def repair(kit, attach):
    fields, rows, strings = parse(kit)
    assert fields == 38
    changed = []
    for row in rows:
        if row[0] in EFFECTS:
            assert row[4] == EFFECTS[row[0]]
            row = row[:4] + (0,) + row[5:]
        changed.append(row)
    assert sum(a != b for a, b in zip(rows, changed)) == 4
    new_kit = kit[:20] + b''.join(struct.pack('<38I', *r) for r in changed) + strings
    fields, rows, strings = parse(attach)
    assert fields == 10
    assert not any(r[1] in EFFECTS for r in rows)
    first = max(r[0] for r in rows) + 1
    additions = [(first + i, k, v, 12, 0, 0, 0, 0, 0, 0)
                 for i, (k, v) in enumerate(EFFECTS.items())]
    new_attach = struct.pack('<4s4I', b'WDBC', len(rows) + 4, 10, 40, len(strings))
    new_attach += b''.join(struct.pack('<10I', *r) for r in rows + additions) + strings
    assert parse(new_attach)[1][:-4] == rows
    assert parse(new_kit)[2] == parse(kit)[2]
    return {'SpellVisualKit.dbc': new_kit, 'SpellVisualKitModelAttach.dbc': new_attach}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='Directory with the two original DBC files')
    parser.add_argument('output', type=Path, help='New directory for the repaired DBC files')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output must be a new directory; originals are never overwritten.')
    names = ('SpellVisualKit.dbc', 'SpellVisualKitModelAttach.dbc')
    fixed = repair(*((args.input / name).read_bytes() for name in names))
    args.output.mkdir(parents=True)
    for name, raw in fixed.items():
        (args.output / name).write_bytes(raw)
    print('Repaired four arena banner kits and added four back attachments.')
