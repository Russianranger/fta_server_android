"""Restore Goblin/Worgen eligibility on inherited nonracial SkillLineAbility rows."""

import argparse
import hashlib
from pathlib import Path
import struct


# New race, existing gameplay lineage, lineage racial skill excluded from inheritance.
INHERITANCE = ((9, 2, 125), (22, 4, 126))


def patch_race_masks(data):
    if len(data) < 20:
        raise ValueError("Truncated DBC header")
    magic, count, fields, record_size, string_size = struct.unpack_from("<4s4I", data)
    if magic != b"WDBC" or fields != 14 or record_size != 56:
        raise ValueError("Expected WotLK SkillLineAbility.dbc: 14 fields, 56-byte records")
    if len(data) != 20 + count * record_size + string_size:
        raise ValueError("DBC size does not match its header")

    output = bytearray(data)
    changed = []
    ids = set()
    for index in range(count):
        offset = 20 + index * record_size
        row = struct.unpack_from("<14I", data, offset)
        if row[0] in ids:
            raise ValueError("Duplicate SkillLineAbility ID")
        ids.add(row[0])
        mask = row[3]
        for race, donor, racial_skill in INHERITANCE:
            if row[1] != racial_skill and row[3] & (1 << (donor - 1)):
                mask |= 1 << (race - 1)
        if mask != row[3]:
            struct.pack_into("<I", output, offset + 3 * 4, mask)
            changed.append(row[0])
    return bytes(output), changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Use a separate output file; preserve the original DBC for rollback")
    data, changed = patch_race_masks(args.input.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(f"Updated {len(changed)} nonracial skill ability race masks")
    print(f"SHA256: {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
