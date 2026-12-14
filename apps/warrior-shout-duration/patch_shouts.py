"""Set player Battle/Commanding Shout ranks to 30 minutes without changing other DBC bytes."""

import argparse
import hashlib
import json
from pathlib import Path
import struct


BATTLE_SHOUT = (6673, 5242, 6192, 11549, 11550, 11551, 25289, 2048, 47436)
COMMANDING_SHOUT = (601300, 601301, 601302, 601303, 601304, 601305, 601306, 469, 47439, 47440)
DURATION_MS = 30 * 60 * 1000


def read_dbc(data, expected_fields):
    if len(data) < 20:
        raise ValueError("Truncated DBC header")
    magic, count, fields, size, strings = struct.unpack_from("<4s4I", data)
    if magic != b"WDBC" or fields != expected_fields or size != fields * 4:
        raise ValueError("Unexpected DBC layout")
    string_start = 20 + count * size
    if len(data) != string_start + strings:
        raise ValueError("DBC size does not match its header")
    rows = {}
    for offset in range(20, string_start, size):
        row = struct.unpack_from("<" + "I" * fields, data, offset)
        if row[0] in rows:
            raise ValueError("Duplicate DBC ID")
        rows[row[0]] = (offset, row)
    return rows, data[string_start:]


def patch_shouts(spell_data, duration_data):
    spells, strings = read_dbc(spell_data, 234)
    durations, _ = read_dbc(duration_data, 4)
    matching = [row[0] for _, row in durations.values() if row[1:] == (DURATION_MS, 0, DURATION_MS)]
    if not matching:
        raise ValueError("SpellDuration.dbc has no fixed 30-minute duration entry")
    duration_id = min(matching)
    output = bytearray(spell_data)
    changes = []
    for name, ranks in (("Battle Shout", BATTLE_SHOUT), ("Commanding Shout", COMMANDING_SHOUT)):
        for rank, spell_id in enumerate(ranks, start=1):
            if spell_id not in spells:
                raise ValueError(f"Missing {name} rank {rank}: {spell_id}")
            offset, row = spells[spell_id]
            name_offset = row[136]
            actual_name = strings[name_offset:strings.index(0, name_offset)].decode("utf-8")
            if actual_name != name or row[208] != 4:
                raise ValueError(f"Unexpected warrior spell identity for {spell_id}")
            if row[40] not in durations:
                raise ValueError(f"Missing original duration for {spell_id}")
            struct.pack_into("<I", output, offset + 40 * 4, duration_id)
            changes.append({"id": spell_id, "name": name, "rank": rank,
                            "old_duration_id": row[40], "new_duration_id": duration_id,
                            "old_duration_ms": durations[row[40]][1][1], "new_duration_ms": DURATION_MS})
    return bytes(output), changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spell_dbc", type=Path)
    parser.add_argument("duration_dbc", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.resolve() in (args.spell_dbc.resolve(), args.duration_dbc.resolve()):
        parser.error("Use a separate output path; preserve the input DBCs")
    data, changes = patch_shouts(args.spell_dbc.read_bytes(), args.duration_dbc.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(json.dumps({"spells": changes, "sha256": hashlib.sha256(data).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
