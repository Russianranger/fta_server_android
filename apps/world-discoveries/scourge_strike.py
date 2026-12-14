"""Append the Scourge Strike tooltip change while preserving every other original field byte."""
import argparse
from pathlib import Path
import shutil
import struct

from common import DBC, REPO, load, save

RANKS = (55090, 55265, 55270, 55271)
TEXT = '  Scourge Strike also causes your Blood Plague to instantly deal damage.'
MIGRATION = '2026_10_11_04_scourge_strike_blood_plague_zz_custom.sql'


def patch(raw):
    dbc = DBC('Spell', raw)
    offset = 0  # Locate by schema order, not a hard-coded build offset.
    for key, _, code in dbc.fields:
        if key == 'Description_Lang[0]':
            break
        offset += struct.calcsize('<' + code)
    changed = []
    for rank in RANKS:
        before = dbc.rows[rank]['Description_Lang[0]']
        if before.endswith(TEXT):
            continue
        assert '$s2%' in before and '$s3%' in before, (rank, 'Unexpected Scourge Strike tooltip')
        text = before + TEXT
        record = bytearray(dbc.records[rank])
        struct.pack_into('<I', record, offset, len(dbc.strings))
        dbc.strings += text.encode('utf-8') + b'\0'
        dbc.records[rank] = bytes(record)
        assert record[:offset] == dbc.original_records[rank][:offset]
        assert record[offset + 4:] == dbc.original_records[rank][offset + 4:]
        changed.append(dict(id=rank, before=before, after=text))
    assert all(value == dbc.records[key] for key, value in dbc.original_records.items() if key not in RANKS)
    result = dbc.encode()
    decoded = DBC('Spell', result)
    assert all(decoded.rows[rank]['Description_Lang[0]'].endswith(TEXT) for rank in RANKS)
    return result, changed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    root = parser.parse_args().root.resolve()
    target = root / 'Payload/Client/DBFilesClient/Spell.dbc'
    _, changes = patch((root / 'Baseline/Spell.dbc').read_bytes())
    raw, _ = patch(target.read_bytes())
    target.write_bytes(raw)
    save(root / 'Payload/DBC_Changes.json', {'Spell': changes})
    destination = root / 'Payload/Server/Data/data/sql/updates/db_world' / MIGRATION
    shutil.copyfile(REPO / 'data/sql/updates/pending_db_world' / MIGRATION, destination)
    print('Scourge Strike: four rank tooltips; all damage, rune and runic power fields preserved.')


if __name__ == '__main__':
    main()
