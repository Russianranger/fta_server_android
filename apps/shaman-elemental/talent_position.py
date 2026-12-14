"""Restore Earthquake's capstone position while preserving every unrelated DBC byte."""
import struct

from native_io import DBC

EARTHQUAKES = tuple(range(883258, 883263))
LEVELS = (60, 65, 70, 75, 80)
MOONFIRES = (8921, 8924, 8925, 8926, 8927, 8928, 8929, 9833, 9834, 9835,
             26987, 26988, 48462, 48463)


def change(table, identifier, values):
    record = bytearray(table.records[identifier])
    offset = 0
    for key, _, code in table.fields:
        if key in values:
            struct.pack_into("<" + code, record, offset, values[key])
        offset += struct.calcsize("<" + code)
    table.records[identifier] = bytes(record)
    table.rows[identifier].update(values)


def patch(name, raw, reference=None):
    table = DBC(name, raw)
    allowed = {}
    added = []
    if name == "Talent":
        row = table.rows[2053]
        assert row["TabID"] == 261 and row["SpellRank[0]"] in (EARTHQUAKES[0], 51490)
        assert (row["TierID"], row["ColumnIndex"]) in ((6, 0), (10, 1))
        assert not any(r["ID"] != 2053 and r["TabID"] == 261 and
                       (r["TierID"], r["ColumnIndex"]) == (10, 1) for r in table.rows.values())
        allowed[2053] = {"TierID": 10, "ColumnIndex": 1, "SpellRank[0]": EARTHQUAKES[0]}
    elif name == "Spell":
        if reference is not None:
            for identifier in (*EARTHQUAKES, 979503):
                if identifier not in table.rows:
                    table.put(reference.rows[identifier])
                    added.append(identifier)
        for identifier, level in zip(EARTHQUAKES, LEVELS):
            assert table.rows[identifier]["Name_Lang[0]"] == "Earthquake"
            allowed[identifier] = dict(BaseLevel=level, SpellLevel=level, MaxLevel=level)
        for identifier in MOONFIRES:
            row = table.rows[identifier]
            allowed[identifier] = dict(ShapeshiftMask_Low=row["ShapeshiftMask_Low"] | 0x91,
                                      ShapeshiftExclude_Low=row["ShapeshiftExclude_Low"] & ~0x91,
                                      AttributesExB=row["AttributesExB"] | 0x80000)
    else:
        raise ValueError(name)
    for identifier, values in allowed.items():
        change(table, identifier, values)
    changed = [identifier for identifier in allowed if identifier not in table.original_records or
               table.records[identifier] != table.original_records[identifier]]
    output = table.encode() if changed or added else raw
    result = DBC(name, output)
    for identifier, record in table.original_records.items():
        if identifier not in allowed:
            assert result.records[identifier] == record
        else:
            offset = 0
            for key, _, code in table.fields:
                width = struct.calcsize("<" + code)
                if key not in allowed[identifier]:
                    assert result.records[identifier][offset:offset + width] == record[offset:offset + width]
                offset += width
    before = DBC(name, raw)
    assert result.strings[:len(before.strings)] == before.strings
    return output, dict(changed=changed, added=added, unrelated_records_exact=True, unowned_fields_exact=True,
                        original_string_block_exact=True)


def verify_moonfire(raw):
    table = DBC("Spell", raw)
    for identifier in MOONFIRES:
        row = table.rows[identifier]
        assert row["ShapeshiftMask_Low"] & 0x91 == 0x91, identifier
        assert not row["ShapeshiftExclude_Low"] & 0x91, identifier
        assert row["AttributesExB"] & 0x80000, identifier
    return dict(ranks=list(MOONFIRES), cat_bear_dire_bear=True, unshifted_casting_preserved=True)
