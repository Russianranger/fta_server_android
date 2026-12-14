"""Split Shaman mail metadata from the Hunter level-40 skill entry."""
import argparse
from pathlib import Path
import struct


def patch(data):
    if len(data) < 20:
        raise ValueError("Truncated SkillRaceClassInfo.dbc")
    magic, count, fields, size, strings = struct.unpack_from("<4s4I", data)
    if (magic != b"WDBC" or fields != 8 or size != 32
            or len(data) != 20 + count * size + strings):
        raise ValueError("Unexpected SkillRaceClassInfo.dbc layout")
    rows = [list(struct.unpack_from("<8I", data, 20 + index * size)) for index in range(count)]
    ids = [row[0] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate skill metadata ID")
    mail = [row for row in rows if row[1] == 413 and row[3] & 64]
    if len(mail) != 1:
        raise ValueError("Expected exactly one Shaman Mail entry")
    original = mail[0]
    if original[3] == 64 and original[5] <= 1:
        return data
    shaman = original.copy()
    shaman[3], shaman[5] = 64, 1
    if original[3] == 64:
        original[5] = 1
    else:
        original[3] &= ~64
        shaman[0] = max(ids) + 1
        rows.append(shaman)
    return (struct.pack("<4s4I", magic, len(rows), fields, size, strings)
            + b"".join(struct.pack("<8I", *row) for row in rows)
            + data[20 + count * size:])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(patch(args.input.read_bytes()))
