"""Append the Goblin Glider spell/item records to a current 3.3.5a DBC baseline.

Writes a staging directory only. Existing records and string offsets are preserved.
Run build_visual_data.py into the same output directory for the model/visual graph.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct


GLIDER = 126389
THRUST = 126408
ITEM = 109076
VISUAL = 981300
ICON = 981300
DISPLAY = 981300


class DBC:
    def __init__(self, path, fields):
        self.path = path
        self.original = path.read_bytes()
        magic, count, actual_fields, size, string_size = struct.unpack_from("<4s4I", self.original)
        if magic != b"WDBC" or actual_fields != fields or size != fields * 4:
            raise ValueError(f"Unexpected {path.name} layout")
        if len(self.original) != 20 + count * size + string_size:
            raise ValueError(f"Truncated or trailing data: {path.name}")
        self.fields = fields
        self.count = count
        self.records = self.original[20:20 + count * size]
        self.strings = bytearray(self.original[20 + count * size:])
        self.rows = {}
        for values in struct.iter_unpack("<" + "I" * fields, self.records):
            if values[0] in self.rows:
                raise ValueError(f"Duplicate record {values[0]} in {path.name}")
            self.rows[values[0]] = values
        self.additions = []

    def string(self, value):
        offset = len(self.strings)
        self.strings.extend(value.encode("utf-8") + b"\0")
        return offset

    def append(self, row):
        if row[0] in self.rows or any(other[0] == row[0] for other in self.additions):
            raise ValueError(f"Refusing to replace existing {self.path.name} ID {row[0]}")
        if len(row) != self.fields:
            raise ValueError("Incorrect record length")
        self.additions.append(row)

    def write(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        result = struct.pack("<4s4I", b"WDBC", self.count + len(self.additions),
                             self.fields, self.fields * 4, len(self.strings))
        result += self.records
        result += b"".join(struct.pack("<" + "I" * self.fields, *row) for row in self.additions)
        result += self.strings
        if result[20:20 + len(self.records)] != self.records:
            raise AssertionError("An original record changed")
        destination = directory / self.path.name
        destination.write_bytes(result)
        reread = DBC(destination, self.fields)
        for row in self.additions:
            assert tuple(row) == reread.rows[row[0]]
        return {"file": self.path.name, "baseline_sha256": hashlib.sha256(self.original).hexdigest(),
                "output_sha256": hashlib.sha256(result).hexdigest(),
                "preserved_records": self.count, "added_ids": [row[0] for row in self.additions],
                "original_records_byte_identical": True}


def spell_base(table, spell_id, name, description, tooltip):
    row = list(table.rows[55001])  # Native Flexweave parachute: instant, self-targeted, physical.
    row[0] = spell_id
    row[4:12] = [0] * 8
    row[5] = 0x400  # NO_THREAT.
    row[29:35] = [0] * 6
    row[40] = 0
    row[49] = 0
    row[71:131] = [0] * 60
    row[131:136] = [0] * 5
    row[133] = ICON
    for start, value in [(136, name), (153, ""), (170, description), (187, tooltip)]:
        row[start:start + 16] = [0] * 16
        row[start] = table.string(value) if value else 0
    return row


def build(dbc_dir, output):
    spells = DBC(dbc_dir / "Spell.dbc", 234)
    durations = DBC(dbc_dir / "SpellDuration.dbc", 4)
    if durations.rows[4][1:] != (120000, 0, 120000):
        raise ValueError("Native duration 4 is not two minutes")
    main = spell_base(spells, GLIDER, "Goblin Glider",
                      "Launches you into the air and deploys a glider, allowing you to steer as you descend "
                      "for up to $d. Ends upon landing.",
                      "Gliding through the air.")
    main[4] = 0x10000  # NOT_SHAPESHIFTED. No mounted/flying aura or movement permission.
    # The module applies the configured native cooldown, including zero during testing.
    main[29] = 0
    main[32] = 0x024A0080  # Landing, water, mount, map change and teleport.
    main[40] = 4
    main[71:74] = [6, 6, 64]  # Feather fall, script marker, native trigger spell.
    main[74:77] = [1, 1, 1]
    main[80:83] = [0, 0, 0]
    main[86:89] = [1, 1, 1]
    main[95:98] = [105, 4, 0]
    main[110] = 917504  # Same native feather-fall misc data as the 3.3.5 donor.
    main[118] = THRUST
    main[131] = VISUAL
    spells.append(main)
    thrust = spell_base(spells, THRUST, "Forward Thrust", "", "")
    thrust[4] = 0x100  # DO_NOT_DISPLAY: helper only.
    thrust[71] = 3  # DUMMY: facing-aware native KnockbackFrom in the bound script.
    thrust[74] = 1
    thrust[86] = 1
    spells.append(thrust)

    items = DBC(dbc_dir / "Item.dbc", 8)
    items.append([ITEM, 15, 0, 0xFFFFFFFF, 4, DISPLAY, 0, 0])
    displays = DBC(dbc_dir / "ItemDisplayInfo.dbc", 25)
    display = [0] * 25
    display[0] = DISPLAY
    display[5] = displays.string("INV_Dinkle_GoblinGlider")
    displays.append(display)

    dbc_output = output / "client-assets" / "DBFilesClient"
    manifest = [table.write(dbc_output) for table in [spells, items, displays]]
    output.mkdir(parents=True, exist_ok=True)
    (output / "spell-item-manifest.json").write_text(json.dumps({
        "schema": 1, "spell": GLIDER, "thrust_spell": THRUST, "item": ITEM,
        "visual": VISUAL, "icon": ICON, "display": DISPLAY, "tables": manifest,
        "deployment": "staged only", "gameplay_verified": False,
    }, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dbc-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.dbc_dir.resolve() == (args.output / "client-assets" / "DBFilesClient").resolve():
        raise SystemExit("Output must not overwrite the source baseline")
    build(args.dbc_dir, args.output)
