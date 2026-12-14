"""Apply the accompanying DK mechanics without changing existing combat data or other tooltips."""
import struct

from native_io import DBC

RANKS = (55090, 55265, 55270, 55271)
NEW_IDS = (979616, 979617, 979618, 979619)
DESCRIPTION_IDS = RANKS + (48265, 50391, 50392)


def definitions(table, durations):
    def blank(identifier, name, duration=0, hidden=False):
        row = {key: "" if kind == "string" else 0 for key, kind, _ in table.fields}
        row.update(ID=identifier, CastingTimeIndex=1, RangeIndex=1, EquippedItemClass=-1,
                   ProcChance=100, BaseLevel=1, SpellLevel=1, SchoolMask=32,
                   DurationIndex=duration, Attributes=0x180 if hidden else 0,
                   Name_Lang_Mask=0xFF01, Description_Lang_Mask=0xFF01)
        row["Name_Lang[0]"] = name
        for index in range(3):
            row[f"EffectChainAmplitude[{index}]"] = 1.0
        return row

    duration = {value: min(row["ID"] for row in durations.rows.values()
                          if row["Duration"] == value and row["MaxDuration"] == value)
                for value in (3000, 5000)}
    surge = blank(979616, "Runic Surge", duration[3000])
    surge["SpellIconID"] = table.rows[48265]["SpellIconID"]
    surge["Description_Lang[0]"] = "Rune recharge rate increased by $s1%."
    for index in range(3):
        surge.update({f"Effect[{index}]": 6, f"ImplicitTargetA[{index}]": 1,
                      f"EffectAura[{index}]": 110, f"EffectBasePoints[{index}]": 34,
                      f"EffectDieSides[{index}]": 1, f"EffectMiscValue[{index}]": 5,
                      f"EffectMiscValueB[{index}]": index})
    cooldown = blank(979617, "Runic Surge", duration[5000], hidden=True)
    cooldown.update({"Effect[0]": 6, "EffectAura[0]": 4, "ImplicitTargetA[0]": 1})
    rows = [surge, cooldown]
    for identifier, school, visual_source in ((979618, 1, 55090), (979619, 32, 70890)):
        row = blank(identifier, "Scourge Strike")
        row.update(SchoolMask=school, RangeIndex=13, AttributesExB=0x20000000,
                   AttributesExC=0x20070000, AttributesExD=0x100)
        row.update({"Effect[0]": 3, "ImplicitTargetA[0]": 6,
                    "SpellVisualID[0]": table.rows[visual_source]["SpellVisualID[0]"]})
        rows.append(row)
    return rows


def patch(raw, duration_raw):
    table = DBC("Spell", raw)
    durations = DBC("SpellDuration", duration_raw)
    offset = 0
    for key, _, code in table.fields:
        if key == "Description_Lang[0]":
            break
        offset += struct.calcsize("<" + code)
    changed = []

    def describe(identifier, suffix):
        before = table.rows[identifier]["Description_Lang[0]"]
        if before.endswith(suffix):
            return
        record = bytearray(table.records[identifier])
        struct.pack_into("<I", record, offset, len(table.strings))
        table.strings.extend((before + suffix).encode() + b"\0")
        table.records[identifier] = bytes(record)
        assert record[:offset] == table.original_records[identifier][:offset]
        assert record[offset + 4:] == table.original_records[identifier][offset + 4:]
        changed.append(identifier)

    for rank in RANKS:
        describe(rank, "  While standing in your Death and Decay, Scourge Strike also hits all other enemies "
                 "within 8 yards for 50% of the damage dealt.")
    describe(48265, "  Death Coil and Frost Strike also increase your rune recharge rate by 35% for 3 sec. "
             "This effect does not stack and cannot occur more than once every 5 sec.")
    for rank, seconds in ((50391, 1), (50392, 2)):
        describe(rank, f"  Also increases the duration of Unholy Presence's rune recharge effect by {seconds} sec.")
    for row in definitions(table, durations):
        if row["ID"] in table.rows:
            assert table.rows[row["ID"]] == row, (row["ID"], "Custom spell ID collision")
        else:
            table.put(row)
            changed.append(row["ID"])
    output = table.encode() if changed else raw
    decoded = DBC("Spell", output)
    for identifier, record in table.original_records.items():
        if identifier not in DESCRIPTION_IDS:
            assert decoded.records[identifier] == record, identifier
    return output, dict(changed=changed, unrelated_rows_exact=True,
                        existing_combat_fields_exact=True, spell_overrides_added=0)
