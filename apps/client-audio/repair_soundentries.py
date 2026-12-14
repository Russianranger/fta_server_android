"""Apply an explicit SoundEntries string correction manifest to an offline DBC copy.

Usage: repair_soundentries.py SOURCE OUTPUT MANIFEST [--report REPORT]
Manifest: [{"id": 123, "field": 23, "old": "Sound/old", "new": "Sound/new"}]
Only File[0..9] (fields 3..12) and DirectoryBase (field 23) are permitted.
The source file and every pre-existing byte of its string block are preserved.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parse(raw):
    require(len(raw) >= 20, "Truncated DBC header")
    magic, count, fields, record_size, string_size = struct.unpack_from("<4s4I", raw)
    require(magic == b"WDBC" and fields == 30 and record_size == 120,
            "Expected 3.3.5 SoundEntries.dbc (30 fields, 120-byte records)")
    strings_start = 20 + count * record_size
    require(len(raw) == strings_start + string_size, "DBC size/header mismatch")
    strings = raw[strings_start:]
    require(strings and strings[0] == 0 and strings[-1] == 0, "Invalid DBC string block")
    rows = {}
    for index in range(count):
        offset = 20 + index * record_size
        entry = struct.unpack_from("<I", raw, offset)[0]
        require(entry not in rows, f"Duplicate SoundEntries ID {entry}")
        rows[entry] = offset
    return rows, strings_start, strings


def get_string(strings, offset):
    require(0 <= offset < len(strings), f"Invalid string offset {offset}")
    end = strings.find(b"\0", offset)
    require(end >= 0, f"Unterminated string at {offset}")
    return strings[offset:end]


def apply(raw, manifest):
    rows, strings_start, original_strings = parse(raw)
    require(isinstance(manifest, list), "Manifest must be a JSON list")
    strings = bytearray(original_strings)
    offsets = {}
    cursor = 0
    while cursor < len(strings):
        end = strings.index(0, cursor)
        offsets.setdefault(bytes(strings[cursor:end]), cursor)
        cursor = end + 1

    records = bytearray(raw[:strings_start])
    seen = set()
    changes = []
    changed_offsets = set()
    for correction in manifest:
        require(isinstance(correction, dict), "Each correction must be an object")
        require(set(correction) == {"id", "field", "old", "new"}, "Unexpected manifest keys")
        entry, field = correction["id"], correction["field"]
        require(type(entry) is int and type(field) is int, "ID and field must be integers")
        require(field in (*range(3, 13), 23), f"Disallowed string field {field}")
        require((entry, field) not in seen, f"Duplicate correction: ID {entry}, field {field}")
        seen.add((entry, field))
        require(entry in rows, f"Missing SoundEntries ID {entry}")
        old, new = correction["old"], correction["new"]
        require(isinstance(old, str) and isinstance(new, str), "Old/new must be strings")
        require("\0" not in old and "\0" not in new, "Embedded NUL in manifest string")
        old_bytes, new_bytes = old.encode("utf-8"), new.encode("utf-8")
        location = rows[entry] + 4 * field
        previous = struct.unpack_from("<I", records, location)[0]
        actual = get_string(strings, previous)
        require(actual in (old_bytes, new_bytes),
                f"Unexpected old value for ID {entry}, field {field}: {actual!r}")
        if actual == new_bytes:
            continue
        if new_bytes not in offsets:
            offsets[new_bytes] = len(strings)
            strings.extend(new_bytes + b"\0")
        replacement = offsets[new_bytes]
        require(replacement <= 0xFFFFFFFF and len(strings) <= 0xFFFFFFFF,
                "String block exceeds uint32 limits")
        struct.pack_into("<I", records, location, replacement)
        changed_offsets.add(location)
        changes.append({**correction, "old_offset": previous, "new_offset": replacement})

    struct.pack_into("<I", records, 16, len(strings))
    repaired = bytes(records) + bytes(strings)
    require(repaired[:16] == raw[:16], "Non-string-size header fields changed")
    require(repaired[strings_start:strings_start + len(original_strings)] == original_strings,
            "Original string block changed")
    for location in range(20, strings_start, 4):
        if location not in changed_offsets:
            require(repaired[location:location + 4] == raw[location:location + 4],
                    f"Unrelated record field changed at byte {location}")
    for correction in manifest:
        location = rows[correction["id"]] + 4 * correction["field"]
        offset = struct.unpack_from("<I", repaired, location)[0]
        require(get_string(strings, offset) == correction["new"].encode("utf-8"),
                "Repaired string readback mismatch")
    parse(repaired)
    return repaired, changes


def self_test():
    strings = b"\0Wrong\0Existing\0track.ogg\0"
    row_a, row_b = [0] * 30, [0] * 30
    row_a[0], row_a[1], row_a[3], row_a[23], row_a[29] = 1, 28, 16, 1, 999
    row_b[0], row_b[23] = 2, 7
    original = struct.pack("<4s4I", b"WDBC", 2, 30, 120, len(strings))
    original += struct.pack("<60I", *(row_a + row_b)) + strings
    manifest = [{"id": 1, "field": 23, "old": "Wrong", "new": "Existing"},
                {"id": 1, "field": 3, "old": "track.ogg", "new": "fixed.ogg"},
                {"id": 2, "field": 23, "old": "Existing", "new": "NewDirectory"}]
    repaired, changes = apply(original, manifest)
    require(len(changes) == 3, "Fixture did not change all requested fields")
    require(changes[0]["new_offset"] == 7, "Existing string was not deduplicated")
    require(apply(repaired, manifest) == (repaired, []), "Repair is not idempotent")
    for bad in [{"id": 1, "field": 23, "old": "unexpected", "new": "x"},
                {"id": 1, "field": 13, "old": "Wrong", "new": "x"},
                {"id": 300, "field": 23, "old": "Wrong", "new": "x"}]:
        try:
            apply(original, [bad])
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid correction was accepted")
    print("Self-test passed: field restrictions, deduplication, preservation, idempotence, invalid inputs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("manifest", nargs="?", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    require(all((args.source, args.output, args.manifest)), "Source, output and manifest are required")
    require(args.source.resolve() != args.output.resolve(), "Source must not be modified in place")
    if args.output.exists():
        require(not args.source.samefile(args.output), "Output aliases source")
    raw = args.source.read_bytes()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    repaired, changes = apply(raw, manifest)
    second, second_changes = apply(repaired, manifest)
    require(second == repaired and not second_changes, "Idempotence verification failed")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(repaired)
    require(args.source.read_bytes() == raw, "Source changed during operation")
    require(args.output.read_bytes() == repaired, "Output file readback failed")
    report = {"source": str(args.source), "output": str(args.output),
              "source_sha256": hashlib.sha256(raw).hexdigest(),
              "output_sha256": hashlib.sha256(repaired).hexdigest(),
              "manifest_entries": len(manifest), "actual_changes": changes,
              "source_bytes": len(raw), "output_bytes": len(repaired),
              "idempotence_verified": True, "unrelated_records_preserved": True,
              "original_string_block_preserved": True}
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "actual_changes"}, indent=2))


if __name__ == "__main__":
    main()
