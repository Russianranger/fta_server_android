"""Apply reviewed music references to each installation's own offline DBC baseline."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from repair_soundentries import apply as apply_sound_strings

INTEGER_FIELDS = {'AreaTable': {8}, 'WMOAreaTable': {7}, 'ZoneMusic': {6, 7}}


def apply_integers(raw, table, changes):
    magic, count, fields, size, string_size = struct.unpack_from('<4s4I', raw)
    assert magic == b'WDBC' and size == fields * 4
    assert len(raw) == 20 + count * size + string_size
    positions = {}
    for index in range(count):
        position = 20 + index * size
        entry = struct.unpack_from('<I', raw, position)[0]
        assert entry not in positions
        positions[entry] = position
    result = bytearray(raw)
    seen = set()
    allowed = set()
    actual = []
    for change in changes:
        if change['table'] != table:
            continue
        entry, field = change['id'], change['field']
        assert field in INTEGER_FIELDS[table]
        assert (entry, field) not in seen
        seen.add((entry, field))
        assert entry in positions, (table, entry)
        location = positions[entry] + field * 4
        current = struct.unpack_from('<I', raw, location)[0]
        assert current in (change['old'], change['new']), (table, entry, field, current)
        struct.pack_into('<I', result, location, change['new'])
        allowed.update(range(location, location + 4))
        if current != change['new']:
            actual.append(change)
    assert all(a == b or index in allowed for index, (a, b) in enumerate(zip(raw, result)))
    return bytes(result), actual


def repair_table(raw, table, manifest):
    if table == 'SoundEntries':
        return apply_sound_strings(raw, manifest['sound_entries_strings'])
    assert table in INTEGER_FIELDS
    return apply_integers(raw, table, manifest['integer_fields'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    assert args.source.resolve() != args.output.resolve()
    manifest = json.loads(args.manifest.read_text(encoding='utf-8-sig'))
    receipt = []
    args.output.mkdir(parents=True, exist_ok=True)
    for table in ['SoundEntries', *INTEGER_FIELDS]:
        source = args.source / (table + '.dbc')
        destination = args.output / source.name
        assert source.resolve() != destination.resolve()
        if destination.exists():
            assert not source.samefile(destination)
        raw = source.read_bytes()
        repaired, changes = repair_table(raw, table, manifest)
        repeated, second_changes = repair_table(repaired, table, manifest)
        assert repeated == repaired and not second_changes
        destination.write_bytes(repaired)
        assert source.read_bytes() == raw and destination.read_bytes() == repaired
        receipt.append(dict(table=table, changes=len(changes), bytes=len(repaired),
                            before=hashlib.sha256(raw).hexdigest(),
                            after=hashlib.sha256(repaired).hexdigest()))
    args.report.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
