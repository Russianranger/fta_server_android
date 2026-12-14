"""Extend WotLK player TalentTab race masks without changing other DBC bytes."""

import argparse
import hashlib
from pathlib import Path
import struct


PLAYABLE_RACES = (*range(1, 12), 14, 17, 22, 23, 24, 25, 26)
PLAYABLE_CLASSES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 11)


def patch_race_masks(data, races):
    if len(data) < 20:
        raise ValueError("Truncated DBC header")
    magic, count, fields, record_size, string_size = struct.unpack_from("<4s4I", data)
    if magic != b"WDBC" or fields != 24 or record_size != 96:
        raise ValueError("Expected the WotLK TalentTab.dbc layout: 24 fields, 96-byte records")
    if len(data) != 20 + count * record_size + string_size:
        raise ValueError("DBC size does not match its header")
    if not races or any(race < 1 or race > 32 for race in races):
        raise ValueError("Race IDs must be in the 32-bit mask range 1 through 32")

    race_mask = sum(1 << (race - 1) for race in set(races))
    class_mask = sum(1 << (class_id - 1) for class_id in PLAYABLE_CLASSES)
    output = bytearray(data)
    changed = []
    pages = {class_id: [] for class_id in PLAYABLE_CLASSES}
    ids = set()
    for index in range(count):
        offset = 20 + index * record_size
        row = struct.unpack_from("<24I", data, offset)
        if row[0] in ids:
            raise ValueError("Duplicate talent tab ID")
        ids.add(row[0])
        if row[20] & class_mask and row[21] == 0:
            for class_id in PLAYABLE_CLASSES:
                if row[20] & (1 << (class_id - 1)):
                    pages[class_id].append(row[22])
            # Zero means unrestricted; keep that meaning if another baseline uses it.
            updated_mask = (row[19] | race_mask) if row[19] else 0
            if updated_mask != row[19]:
                struct.pack_into("<I", output, offset + 19 * 4, updated_mask)
                changed.append(row[0])

    if any(sorted(orders) != [0, 1, 2] for orders in pages.values()):
        raise ValueError("Expected three ordered player talent tabs per playable class")
    return bytes(output), changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--races", type=int, nargs="+", default=PLAYABLE_RACES)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Use a separate output file; preserve the original DBC for rollback")
    data, changed = patch_race_masks(args.input.read_bytes(), args.races)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(f"Updated {len(changed)} player talent tab race masks")
    print(f"SHA256: {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
