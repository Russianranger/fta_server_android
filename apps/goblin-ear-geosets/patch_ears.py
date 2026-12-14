"""Repair the audited playable Goblin ear-base selectors without changing other DBC bytes."""

import argparse
import hashlib
import json
from pathlib import Path
import struct


# Zero-based saved facial-style IDs; UI labels are one-based.
TARGETS = {(0, 9), (0, 21), (1, 7), (1, 9), (1, 19)}
RACE_GOBLIN = 9
EAR_FIELD = 5  # Facial DBC fields 3/4/5 select model groups 100/300/200.


def patch_ears(data):
    if len(data) < 20:
        raise ValueError("Truncated DBC header")
    magic, count, fields, size, strings = struct.unpack_from("<4s4I", data)
    if magic != b"WDBC" or fields != 8 or size != 32:
        raise ValueError("Expected the 3.3.5a CharacterFacialHairStyles layout")
    if len(data) != 20 + count * size + strings:
        raise ValueError("DBC size does not match its header")
    output = bytearray(data)
    found, identities, changes = set(), set(), []
    for offset in range(20, 20 + count * size, size):
        row = struct.unpack_from("<8I", data, offset)
        if row[0] != RACE_GOBLIN:
            continue
        key = row[1:3]
        if key in identities:
            raise ValueError(f"Duplicate Goblin gender/style: {key}")
        identities.add(key)
        if key not in TARGETS:
            if row[EAR_FIELD] == 1:
                raise ValueError(f"Unaudited ear-base selector at Goblin gender/style {key}")
            continue
        found.add(key)
        if row[EAR_FIELD] not in (1, 2):
            raise ValueError(f"Unexpected ear selector at Goblin gender/style {key}")
        if row[EAR_FIELD] == 1:
            struct.pack_into("<I", output, offset + EAR_FIELD * 4, 2)
            changes.append({"gender": row[1], "style_id": row[2], "ui_choice": row[2] + 1,
                            "old_geoset": 201, "new_geoset": 202})
    if found != TARGETS:
        raise ValueError("Missing one or more audited Goblin facial styles")
    return bytes(output), changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Use a separate output file to preserve rollback")
    data, changes = patch_ears(args.input.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(json.dumps({"changes": changes, "sha256": hashlib.sha256(data).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
