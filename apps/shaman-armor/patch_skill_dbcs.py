"""Remove Shaman plate eligibility from the two WotLK skill DBCs only."""
import argparse
from pathlib import Path
import struct


def patch(data, name):
    layouts = {"SkillRaceClassInfo.dbc": (8, 3), "SkillLineAbility.dbc": (14, 4)}
    fields, mask_column = layouts[name]
    if len(data) < 20:
        raise ValueError("Truncated DBC header")
    magic, count, actual_fields, size, strings = struct.unpack_from("<4s4I", data)
    if (magic != b"WDBC" or actual_fields != fields or size != fields * 4
            or len(data) != 20 + count * size + strings):
        raise ValueError("Unexpected WotLK skill DBC layout")
    records = []
    found = False
    for index in range(count):
        row = bytearray(data[20 + index * size:20 + (index + 1) * size])
        values = struct.unpack(f"<{fields}I", row)
        if values[1] == 293 or (name == "SkillLineAbility.dbc" and values[2] == 750):
            found = True
            mask = values[mask_column]
            if mask == 64:
                continue  # A zero class mask would grant every class access.
            struct.pack_into("<I", row, mask_column * 4, (mask or 1535) & ~64)
        records.append(row)
    if not found:
        raise ValueError("Plate proficiency record missing")
    return (struct.pack("<4s4I", magic, len(records), fields, size, strings)
            + b"".join(records) + data[20 + count * size:])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(patch(args.input.read_bytes(), args.input.name))
