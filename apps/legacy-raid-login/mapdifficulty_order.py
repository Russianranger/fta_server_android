#!/usr/bin/env python3
"""Validate or repair 3.3.5a MapDifficulty.dbc map grouping without changing records."""

import argparse
from collections import Counter
from pathlib import Path
import struct

HEADER = struct.Struct('<4s4I')
RECORD = struct.Struct('<23I')


def parse(raw):
    if len(raw) < HEADER.size:
        raise ValueError('Truncated DBC header')
    magic, count, fields, size, string_size = HEADER.unpack_from(raw)
    if magic != b'WDBC' or fields != 23 or size != RECORD.size:
        raise ValueError('Expected WotLK MapDifficulty.dbc (23 fields, 92-byte records)')
    end = HEADER.size + count * size
    if len(raw) != end + string_size or not string_size:
        raise ValueError('DBC length does not match its header')
    records = [raw[offset:offset + size] for offset in range(HEADER.size, end, size)]
    rows = [RECORD.unpack(record) for record in records]
    if len({row[0] for row in rows}) != count:
        raise ValueError('Duplicate MapDifficulty record IDs')
    if len({row[1:3] for row in rows}) != count:
        raise ValueError('Duplicate map/difficulty pair')
    strings = raw[end:]
    for row in rows:
        for offset in (*row[3:19], row[22]):
            if offset >= string_size or strings.find(b'\0', offset) == -1:
                raise ValueError(f'Invalid string offset in record {row[0]}')
    return records, rows, strings


def unreachable_pairs(raw):
    """Pairs the client's contiguous-map scan cannot reach in this physical order."""
    _, rows, _ = parse(raw)
    visited = set()
    current = None
    failed = []
    for row in rows:
        map_id = row[1]
        if map_id != current:
            current = map_id
            repeated = map_id in visited
            visited.add(map_id)
        if repeated:
            failed.append(row[1:3])
    return failed


def repair(raw):
    records, rows, strings = parse(raw)
    # WoW's lookup walks only the first contiguous block for a given MapID. Sorting
    # by record ID breaks that invariant, even though the server's index still works.
    grouped = sorted(zip(rows, records), key=lambda pair: pair[0][1])
    result = raw[:HEADER.size] + b''.join(record for _, record in grouped) + strings
    after, _, after_strings = parse(result)
    if Counter(after) != Counter(records) or after_strings != strings or unreachable_pairs(result):
        raise ValueError('Map grouping failed its preservation check')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, help='Write a separate repaired DBC; never overwrites a file')
    args = parser.parse_args()
    raw = args.input.read_bytes()
    failed = unreachable_pairs(raw)
    print(f'{len(parse(raw)[0])} records; {len(failed)} unreachable map/difficulty pairs')
    for map_id, difficulty in failed:
        print(f'  map {map_id}, difficulty {difficulty}')
    if args.output:
        result = repair(raw)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('xb') as stream:
            stream.write(result)
        print(f'Wrote {args.output}; all record bytes and strings preserved')
        return 0
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
