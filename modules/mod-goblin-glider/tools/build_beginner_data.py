"""Append the beginner glider and update only the shared glider's mounted/landing policy.

Use independently for each client/server baseline. Reapplying identical rows is byte-idempotent;
occupied IDs with different contents are rejected. Writes staging files only.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct

from build_client_data import DBC


CONTRACT = Path(__file__).resolve().parents[1] / "data/variant-contract.json"
FIELDS = {"Spell": 234, "Item": 8, "ItemDisplayInfo": 25, "SpellVisual": 32,
          "SpellVisualKit": 38, "SpellVisualEffectName": 7, "SpellVisualKitModelAttach": 10, "SpellIcon": 2}


def movement_policy(raw, spell_id):
    """Change only mounted use and automatic landing interruption on the shared movement spell."""
    data = bytearray(raw)
    count, fields, size = struct.unpack_from("<3I", data, 4)
    assert fields == 234 and size == fields * 4
    offsets = [20 + i * size for i in range(count) if struct.unpack_from("<I", data, 20 + i * size)[0] == spell_id]
    assert len(offsets) == 1
    start = offsets[0]
    attributes = struct.unpack_from("<I", data, start + 4 * 4)[0]
    interrupts = struct.unpack_from("<I", data, start + 32 * 4)[0]
    assert attributes & ~0x01000000 == 0x00010000, "Unexpected glider attributes"
    assert interrupts | 0x02000000 == 0x024A0080, "Unexpected glider interrupts"
    changes = []
    for field, before, after in ((4, attributes, attributes | 0x01000000),
                                 (32, interrupts, interrupts & ~0x02000000)):
        struct.pack_into("<I", data, start + field * 4, after)
        if before != after:
            changes.append({"id": spell_id, "field": field, "before": before, "after": after})
    return bytes(data), changes


def string(table, value):
    encoded = value.encode("utf-8") + b"\0"
    start = 0
    while True:
        at = table.strings.find(encoded, start)
        if at < 0:
            return table.string(value)
        if at == 0 or table.strings[at - 1] == 0:
            return at
        start = at + 1


def append(table, row):
    existing = table.rows.get(row[0])
    if existing is not None:
        if tuple(row) != existing:
            raise ValueError(f"Occupied {table.path.name} ID {row[0]} differs from the beginner contract")
    else:
        table.append(row)


def build(dbc_dir, output, selected=None):
    dbc_dir, output = Path(dbc_dir).resolve(), Path(output).resolve()
    if output == dbc_dir or dbc_dir in output.parents:
        raise ValueError("Output must be outside the current baseline")
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    beginner, legacy = contract["beginner"], contract["legacy"]
    selected = list(FIELDS) if selected is None else selected
    tables = {name: DBC(dbc_dir / (name + ".dbc"), FIELDS[name]) for name in selected}
    if "Spell" in tables:
        table = tables["Spell"]
        common = table.rows[contract["movement_spell"]]
        if common[71:74] != (6, 6, 64) or common[95:98] != (105, 4, 0) \
                or common[118] != contract["thrust_spell"] or common[131] != 0:
            raise ValueError("Movement spell does not match the installed glider family")
        row = list(table.rows[legacy["visual_spell"]])
        if row[29] != 0 or row[40] != 25 or row[71] != 6 or row[95] != 4:
            raise ValueError("Legacy presentation aura differs from the expected baseline")
        row[0], row[131], row[133] = beginner["visual_spell"], beginner["visual"], beginner["icon"]
        for start in (136, 153, 170, 187):
            row[start:start + 16] = [0] * 16
        row[136] = string(table, beginner["name"] + " Presentation")
        append(table, row)
    if "Item" in tables:
        append(tables["Item"], [beginner["item"], 0, 8, 0xFFFFFFFF, 4, beginner["display"], 0, 0])
    if "ItemDisplayInfo" in tables:
        table = tables["ItemDisplayInfo"]
        row = [0] * 25
        row[0], row[5] = beginner["display"], string(table, beginner["icon_stem"].split("\\")[-1])
        append(table, row)
    for name in ("SpellVisual", "SpellVisualKit", "SpellVisualEffectName", "SpellVisualKitModelAttach"):
        if name not in tables:
            continue
        table = tables[name]
        row = list(table.rows[legacy["visual"]])
        row[0] = beginner["visual"]
        if name == "SpellVisual":
            row[4] = beginner["visual_kit"]
        elif name == "SpellVisualEffectName":
            row[1], row[2] = string(table, beginner["name"]), string(table, beginner["model_path"])
        elif name == "SpellVisualKitModelAttach":
            row[1:3] = [beginner["visual_kit"], beginner["visual_effect"]]
        append(table, row)
    if "SpellIcon" in tables:
        table = tables["SpellIcon"]
        append(table, [beginner["icon"], string(table, beginner["icon_stem"])])

    receipts = []
    for name, table in tables.items():
        receipt = table.write(output / "DBFilesClient")
        expected = dict(table.rows)
        if name == "Spell":
            path = output / "DBFilesClient/Spell.dbc"
            patched, changes = movement_policy(path.read_bytes(), contract["movement_spell"])
            path.write_bytes(patched)
            row = list(expected[contract["movement_spell"]])
            row[4] |= 0x01000000
            row[32] &= ~0x02000000
            expected[row[0]] = tuple(row)
            receipt["authorized_existing_field_changes"] = changes
            receipt["original_records_byte_identical"] = not changes
            receipt["preserved_records"] -= bool(changes)
            receipt["output_sha256"] = hashlib.sha256(patched).hexdigest()
        reread = DBC(output / "DBFilesClient" / (name + ".dbc"), table.fields)
        original_strings = table.original[20 + table.count * table.fields * 4:]
        assert bytes(reread.strings[:len(original_strings)]) == original_strings
        assert all(reread.rows[key] == row for key, row in expected.items())
        receipt["original_string_prefix_identical"] = True
        receipts.append(receipt)
    manifest = {"schema": 1, "contract": beginner, "tables": receipts,
                "contract_sha256": hashlib.sha256(CONTRACT.read_bytes()).hexdigest(),
                "status": "staged only; runtime and gameplay verification pending"}
    (output / "beginner-dbc-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dbc-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--tables", nargs="+", choices=FIELDS)
    args = parser.parse_args()
    print(json.dumps(build(args.dbc_dir, args.output, args.tables), indent=2))
