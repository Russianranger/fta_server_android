"""Append Bound in a Flash and its title without changing any existing DBC row.

Writes a staged package only. Requires the supplied MPQ writer module path.
"""

import argparse
import hashlib
import importlib.util
import json
import shutil
import struct
import sys
from pathlib import Path

ACHIEVEMENT_ID = 60000
TITLE_ID = 178
TITLE_BIT = 143


def read_dbc(data):
    magic, count, fields, size, strings_size = struct.unpack_from('<4s4I', data)
    if magic != b'WDBC' or size != fields * 4 or len(data) != 20 + count * size + strings_size:
        raise ValueError('Invalid WDBC file')
    rows = [list(struct.unpack_from('<' + 'I' * fields, data, 20 + i * size)) for i in range(count)]
    if len({row[0] for row in rows}) != count:
        raise ValueError('Duplicate DBC IDs')
    return rows, bytearray(data[20 + count * size:])


def append_row(data, title=False):
    rows, strings = read_dbc(data)
    ident = TITLE_ID if title else ACHIEVEMENT_ID
    fields = 37 if title else 62
    if len(rows[0]) != fields or any(row[0] == ident for row in rows):
        raise ValueError('Unexpected schema or reserved ID already in use')

    def text(value):
        offset = len(strings)
        strings.extend(value.encode('utf-8') + b'\0')
        return offset

    row = [0] * fields
    row[0] = ident
    if title:
        if any(existing[36] == TITLE_BIT for existing in rows) or not 0 < TITLE_BIT < 192:
            raise ValueError('Title bit collides or exceeds the 3.3.5 title mask')
        row[2] = row[19] = text('%s the Thunderbound')
        row[18] = row[35] = 16712190
        row[36] = TITLE_BIT
    else:
        donor = next(existing for existing in rows if existing[0] == 686)
        row[1] = 0xFFFFFFFF  # Both factions.
        row[2] = 409         # Molten Core.
        row[4] = text('Bound in a Flash')
        row[21] = text('Defeat Baron Geddon and Garr within 12 seconds of each other in Molten Core. '
                       'Both Bindings of the Windseeker are guaranteed to drop.')
        row[20] = row[37] = row[59] = 16712190
        row[38] = donor[38]  # Classic raids category.
        row[39] = 10
        row[40] = donor[40] + 1
        row[42] = donor[42]
        row[43] = text('Title: the Thunderbound')
        # No automatic criteria: the instance awards this script-only achievement.
        # A plain Garr/Geddon kill criterion would allow cross-lockout completion.
        row[60] = 1
    rows.append(row)
    payload = b''.join(struct.pack('<' + 'I' * fields, *existing) for existing in rows)
    result = struct.pack('<4s4I', b'WDBC', len(rows), fields, fields * 4, len(strings)) + payload + strings
    original_rows, original_strings = read_dbc(data)
    output_rows, output_strings = read_dbc(result)
    assert output_rows[:-1] == original_rows
    assert output_strings[:len(original_strings)] == original_strings
    assert output_rows[-1] == row
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server-dbc', type=Path, required=True)
    parser.add_argument('--client-dbc', type=Path, required=True)
    parser.add_argument('--mpq-writer', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location('bound_flash_mpq', args.mpq_writer)
    mpq = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mpq
    spec.loader.exec_module(mpq)
    records = []
    files = []
    for side, source in [('Server', args.server_dbc), ('Client', args.client_dbc)]:
        for name in ['Achievement.dbc', 'CharTitles.dbc']:
            data = (source / name).read_bytes()
            result = append_row(data, name == 'CharTitles.dbc')
            target = args.output / side / 'DBFilesClient' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result)
            original = args.output / 'Rollback' / side / name
            original.parent.mkdir(parents=True, exist_ok=True)
            original.write_bytes(data)
            records.append({'side': side, 'file': name, 'source': str(source / name),
                            'source_sha256': hashlib.sha256(data).hexdigest(),
                            'output_sha256': hashlib.sha256(result).hexdigest(),
                            'existing_records_unchanged': True})
            if side == 'Client':
                files.append(mpq.MpqFileEntry('DBFilesClient\\' + name, result))
    archive = mpq.build_mpq_v1(tuple(files))
    for member in files:
        assert mpq.read_mpq_file(archive, member.path) == member.data
    patch = args.output / 'Client' / 'patch-ZZC.mpq'
    patch.write_bytes(archive)
    report = {'achievement': ACHIEVEMENT_ID, 'title': TITLE_ID, 'title_bit': TITLE_BIT,
              'records': records, 'mpq_roundtrip_verified': True,
              'patch_sha256': hashlib.sha256(archive).hexdigest(), 'deployed': False}
    (args.output / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    shutil.copy2(__file__, args.output / 'build_package.py')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
