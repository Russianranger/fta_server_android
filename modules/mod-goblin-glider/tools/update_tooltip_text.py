"""Update glider descriptions in an existing Spell.dbc without changing spell mechanics."""

import argparse
import hashlib
import json
from pathlib import Path
import struct


DESCRIPTIONS = {
    126389: "Launches you into the air and deploys a glider, allowing you to steer as you descend "
            "for up to $d. Ends upon landing.",
    126424: "Creates an Ironwing Glider.",
    126425: "Creates a Felweave Glider.",
    126426: "Creates a Frostwind Glider.",
}
AURA_DESCRIPTION = "Gliding through the air."


def rewrite(data):
    magic, count, fields, size, string_size = struct.unpack_from("<4s4I", data)
    if magic != b"WDBC" or fields != 234 or size != 936:
        raise ValueError("Expected build-12340 Spell.dbc")
    end = 20 + count * size
    if len(data) != end + string_size:
        raise ValueError("Invalid DBC length")
    records = bytearray(data[20:end])
    strings = bytearray(data[end:])
    changed = []
    seen = set()
    for index in range(count):
        offset = index * size
        row = list(struct.unpack_from("<234I", records, offset))
        spell_id = row[0]
        if spell_id in seen:
            raise ValueError("Duplicate spell ID")
        seen.add(spell_id)
        if spell_id not in DESCRIPTIONS:
            continue
        updates = {170: DESCRIPTIONS[spell_id]}
        if spell_id == 126389:
            updates[187] = AURA_DESCRIPTION
        modified = []
        for field, value in updates.items():
            pointer = row[field]
            old = strings[pointer:strings.index(0, pointer)].decode("utf-8")
            if old == value:
                continue
            row[field] = len(strings)
            strings.extend(value.encode("utf-8") + b"\0")
            modified.append(field)
        if modified:
            struct.pack_into("<234I", records, offset, *row)
            changed.append({"id": spell_id, "fields": modified})
    if 126389 not in seen:
        raise ValueError("Goblin Glider is missing")
    result = struct.pack("<4s4I", magic, count, fields, size, len(strings)) + records + strings
    assert result[end:end + string_size] == data[end:]
    allowed = {row["id"]: set(row["fields"]) for row in changed}
    for index in range(count):
        offset = 20 + index * size
        before = struct.unpack_from("<234I", data, offset)
        after = struct.unpack_from("<234I", result, offset)
        differences = {field for field in range(fields) if before[field] != after[field]}
        assert differences == allowed.get(before[0], set())
        assert differences <= {170, 187}
    proof = {"before_sha256": hashlib.sha256(data).hexdigest(),
             "sha256": hashlib.sha256(result).hexdigest(), "changed": changed,
             "records": count, "all_other_record_fields_exact": True,
             "original_string_prefix_exact": True, "mechanics_unchanged": True}
    return result, proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve() or args.output.exists():
        raise ValueError("Use a fresh output file outside the input")
    result, proof = rewrite(args.input.read_bytes())
    assert rewrite(result)[0] == result
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(result)
    assert hashlib.sha256(args.output.read_bytes()).hexdigest() == proof["sha256"]
    args.output.with_suffix(".proof.json").write_text(json.dumps(proof, indent=2) + "\n")
    print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()
