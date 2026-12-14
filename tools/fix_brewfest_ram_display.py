"""Use the existing armored Brewfest ram display for the rental racing ram.

Usage: python tools/fix_brewfest_ram_display.py INPUT.dbc OUTPUT.dbc
"""

import argparse
import struct
from pathlib import Path


RENTAL_DISPLAY = 22630
DONOR_DISPLAY = 22631
VISUAL_FIELDS = (1, 6, 7, 8)  # model and its three texture variations


def repair(raw: bytes) -> bytes:
    if len(raw) < 20:
        raise ValueError("DBC is too short")
    magic, count, fields, record_size, string_size = struct.unpack_from("<4s4I", raw)
    if magic != b"WDBC" or fields != 16 or record_size != 64:
        raise ValueError("Unexpected CreatureDisplayInfo.dbc layout")
    if len(raw) != 20 + count * record_size + string_size:
        raise ValueError("DBC length does not match its header")

    rows = {}
    for index in range(count):
        start = 20 + index * record_size
        display_id = struct.unpack_from("<I", raw, start)[0]
        if display_id in (RENTAL_DISPLAY, DONOR_DISPLAY):
            if display_id in rows:
                raise ValueError(f"Duplicate display {display_id}")
            rows[display_id] = (start, struct.unpack_from("<16I", raw, start))
    if set(rows) != {RENTAL_DISPLAY, DONOR_DISPLAY}:
        raise ValueError("Rental or armored Brewfest ram display is absent")

    rental_start, rental = rows[RENTAL_DISPLAY]
    _, donor = rows[DONOR_DISPLAY]
    if rental[1] != 1371 or donor[1] != 4007:
        raise ValueError("Unexpected Brewfest ram models")
    if any(rental[field] != donor[field] for field in range(1, 16) if field not in VISUAL_FIELDS):
        raise ValueError("Ram displays differ outside model and texture fields")

    strings = raw[20 + count * record_size:]

    def name(offset: int) -> bytes:
        if offset >= len(strings):
            raise ValueError(f"Invalid texture offset {offset}")
        return strings[offset:].split(b"\0", 1)[0]

    expected_rental = (b"ridingram2skin_Brewfest", b"RamSkinBrewfestAlpha", b"")
    expected_donor = (b"pvpridingram2skin_Brewfest", b"pvpridingram2armor_Brewfest",
                      b"pvpridingram2glow_green")
    if tuple(name(rental[field]) for field in (6, 7, 8)) != expected_rental:
        raise ValueError("Unexpected rental texture variations")
    if tuple(name(donor[field]) for field in (6, 7, 8)) != expected_donor:
        raise ValueError("Unexpected armored Brewfest ram texture variations")

    updated = bytearray(raw)
    for field in VISUAL_FIELDS:
        struct.pack_into("<I", updated, rental_start + 4 * field, donor[field])
    changed = {i for i, (before, after) in enumerate(zip(raw, updated)) if before != after}
    allowed = {rental_start + 4 * field + byte for field in VISUAL_FIELDS for byte in range(4)}
    if not changed or changed - allowed or len(updated) != len(raw):
        raise AssertionError("Unexpected DBC changes")
    return bytes(updated)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(repair(args.input.read_bytes()))
    print(f"Display {RENTAL_DISPLAY} now uses armored Brewfest ram display {DONOR_DISPLAY}")


if __name__ == "__main__":
    main()
