"""Portable, standard-library DBC merger for the share package. Keeps unrelated records byte exact."""
import argparse
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET


def merge(name, source, additions, changes, schema):
    fields = []
    for field in schema.findall('Field'):
        label, kind, count = field.get('Name'), field.get('Type'), int(field.get('ArraySize', '1'))
        if kind == 'loc':
            fields.extend((f'{label}[{i}]', 'string', 'I') for i in range(16))
            fields.append((label + '_Mask', 'uint', 'I'))
        elif kind == 'ulong':
            fields.extend(((label + '_Low', 'uint', 'I'), (label + '_High', 'uint', 'I')))
        else:
            code = {'int': 'i', 'uint': 'I', 'float': 'f', 'string': 'I', 'byte': 'B',
                    'short': 'h', 'ushort': 'H'}[kind]
            fields.extend((f'{label}[{i}]' if count > 1 else label, kind, code) for i in range(count))
    fmt = '<' + ''.join(v[2] for v in fields)
    magic, count, columns, size, string_size = struct.unpack_from('<4s4I', source)
    assert magic == b'WDBC' and size == struct.calcsize(fmt) and columns == len(fields), name
    assert len(source) == 20 + count * size + string_size
    strings = bytearray(source[20 + count * size:])
    records, rows = {}, {}
    for offset in range(20, 20 + count * size, size):
        record = source[offset:offset + size]
        values = struct.unpack(fmt, record)
        assert values[0] not in records, (name, values[0], 'Duplicate ID')
        rows[values[0]] = {key: strings[value:strings.index(0, value)].decode('utf-8')
                          if kind == 'string' else value for (key, kind, _), value in zip(fields, values)}
        records[values[0]] = record
    original = dict(records)
    for row in additions:
        if row['ID'] in rows:
            assert rows[row['ID']] == row, (name, row['ID'], 'Conflicting existing record')
            continue
        values = []
        for key, kind, _ in fields:
            value = row[key]
            if kind == 'string':
                value = len(strings)
                strings += row[key].encode('utf-8') + b'\0'
            values.append(value)
        records[row['ID']] = struct.pack(fmt, *values)
    approved = set()
    for change in changes:
        entry = change['id']
        assert rows[entry]['Description_Lang[0]'] in (change['before'], change['after']), (name, entry)
        if rows[entry]['Description_Lang[0]'] == change['after']:
            continue
        offset = 0
        for key, _, code in fields:
            if key == 'Description_Lang[0]':
                break
            offset += struct.calcsize('<' + code)
        record = bytearray(records[entry])
        struct.pack_into('<I', record, offset, len(strings))
        strings += change['after'].encode('utf-8') + b'\0'
        records[entry] = bytes(record)
        assert record[:offset] == original[entry][:offset]
        assert record[offset + 4:] == original[entry][offset + 4:]
        approved.add(entry)
    assert all(records[entry] == raw for entry, raw in original.items() if entry not in approved)
    return struct.pack('<4s4I', b'WDBC', len(records), columns, size, len(strings)) \
        + b''.join(records.values()) + strings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dbc_directory', type=Path, help='Current extracted client or server DBC directory')
    parser.add_argument('output_directory', type=Path, help='New directory for merged DBCs')
    parser.add_argument('--package', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--filedata', type=Path, help='Optional current WarcraftXL FileDataID.csv to extend')
    args = parser.parse_args()
    assert not args.output_directory.exists(), 'Use a new output directory; existing files will not be overwritten'
    additions = json.loads((args.package / 'DBC_Additions.json').read_text(encoding='utf-8'))
    changes = json.loads((args.package / 'DBC_Changes.json').read_text(encoding='utf-8'))
    schemas = {node.get('Name'): node for node in ET.parse(args.package / 'Tools/definitions.xml').getroot()}
    outputs = {name: merge(name, (args.dbc_directory / (name + '.dbc')).read_bytes(), rows,
                           changes.get(name, []), schemas[name]) for name, rows in additions.items()}
    csv = None
    if args.filedata:
        csv = args.filedata.read_bytes()
        original = dict(line.split(';', 1) for line in csv.decode('utf-8-sig').splitlines() if ';' in line)
        reverse = {path.replace('\\', '/').casefold(): key for key, path in original.items()}
        append = []
        for line in (args.package / 'Client/WorldDiscoveries_Level1_20_FileDataID_append.csv').read_text().splitlines():
            key, member = line.split(';', 1)
            assert key not in original or original[key] == member, ('FileDataID collision', key)
            path = member.replace('\\', '/').casefold()
            assert path not in reverse or reverse[path] == key, ('File path collision', member)
            if key not in original:
                append.append(line + '\n')
        csv += (b'' if csv.endswith(b'\n') else b'\n') + ''.join(append).encode('utf-8')
    args.output_directory.mkdir(parents=True)
    for name, raw in outputs.items():
        (args.output_directory / (name + '.dbc')).write_bytes(raw)
    if csv is not None:
        (args.output_directory / 'FileDataID.csv').write_bytes(csv)
    print('Merged five DBCs. Unrelated records and Scourge Strike tuning are preserved.')


if __name__ == '__main__':
    main()
