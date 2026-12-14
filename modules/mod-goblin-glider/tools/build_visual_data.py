#!/usr/bin/env python3
"""Stage the Goblin Glider visual from a current 3.3.5 DBC snapshot and Legion assets.

This does not modify input files or install into any client. The four visual DBCs
and SpellIcon are extended without changing any pre-existing record/string bytes.
Without --converter the model remains MD21/v272. The staged client package uses
the verified MultiConverter2 conversion to native MD20/v264 with audited lookup
metadata and does not require modern-model loading for its visual assets.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess


MODEL_PATH = r"Creature\DinkleGlider\DinkleGlider.m2"
TEXTURE_PATH = r"Creature\DinkleGlider\Glider.blp"
ICON_STEM = r"Interface\Icons\INV_Dinkle_GoblinGlider"
LEGION_MODEL_SHA256 = "ecc241f51358063ba6d193b181af0b3a4cb094763bbc234fb1c58903469ee4f3"
LEGION_ICON_SHA256 = "29ebae9f3b551eec5872350e48ab2e5d0e4aec2ec4b90b98fde47fd1446b8ed1"

# Build 12340 layouts. Every field is four bytes, including float bit patterns.
FIELDS = {
    "SpellVisual": 32,
    "SpellVisualKit": 38,
    "SpellVisualEffectName": 7,
    "SpellVisualKitModelAttach": 10,
    "SpellIcon": 2,
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def f32(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


class Dbc:
    def __init__(self, path, expected_fields):
        self.path = Path(path)
        self.original = data = self.path.read_bytes()
        if data[:4] != b"WDBC":
            raise ValueError(f"Not a WDBC file: {path}")
        self.count, self.fields, self.record_size, self.string_size = struct.unpack_from("<4I", data, 4)
        if self.fields != expected_fields or self.record_size != self.fields * 4:
            raise ValueError(f"Unexpected build-12340 layout: {path}")
        end = 20 + self.count * self.record_size
        if len(data) != end + self.string_size:
            raise ValueError(f"Unexpected/truncated WDBC size: {path}")
        self.record_bytes = data[20:end]
        self.original_strings = self.strings = data[end:]
        self.rows = {}
        for offset in range(0, len(self.record_bytes), self.record_size):
            row = list(struct.unpack_from(f"<{self.fields}I", self.record_bytes, offset))
            if row[0] in self.rows:
                raise ValueError(f"Duplicate ID {row[0]} in {path}")
            self.rows[row[0]] = row
        self.added = []

    def add_string(self, value):
        encoded = value.encode("utf-8") + b"\0"
        offset = len(self.strings)
        self.strings += encoded
        return offset

    def reserve(self):
        return next(value for value in range(981300, 981400) if value not in self.rows)

    def add(self, row):
        if len(row) != self.fields or row[0] in self.rows:
            raise ValueError(f"Invalid or occupied new row in {self.path}")
        self.rows[row[0]] = row
        self.added.append(struct.pack(f"<{self.fields}I", *row))

    def serialize(self):
        header = b"WDBC" + struct.pack(
            "<4I", self.count + len(self.added), self.fields, self.record_size, len(self.strings)
        )
        return header + self.record_bytes + b"".join(self.added) + self.strings

    def write(self, output):
        data = self.serialize()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
        check = Dbc(output, self.fields)
        if check.record_bytes[:len(self.record_bytes)] != self.record_bytes:
            raise AssertionError("Pre-existing DBC rows changed")
        if check.strings[:len(self.original_strings)] != self.original_strings:
            raise AssertionError("Pre-existing DBC strings changed")
        if self.path.read_bytes() != self.original:
            raise RuntimeError(f"Source changed during packaging: {self.path}")
        return {
            "source": str(self.path), "source_sha256": sha256(self.original),
            "output": str(output), "output_sha256": sha256(data),
            "original_record_count": self.count, "added_ids": [struct.unpack_from("<I", row)[0]
                                                                  for row in self.added],
            "original_rows_byte_identical": True, "original_strings_byte_identical": True,
        }


def stage_model(source, output):
    """Use an M2 animation alias so Stand resolves to the original Opened tracks."""
    original = source.read_bytes()
    if sha256(original) != LEGION_MODEL_SHA256:
        raise ValueError("Expected the verified Legion 7.3.5.26972 GoblinGlider model")
    chunk_size = struct.unpack_from("<I", original, 4)[0]
    model = bytearray(original[8:8 + chunk_size])
    if original[:4] != b"MD21" or model[:4] != b"MD20" or struct.unpack_from("<I", model, 4)[0] != 272:
        raise ValueError("Expected MD21 with inner version 272")
    count, offset = struct.unpack_from("<II", model, 28)
    sequences = [struct.unpack_from("<HHIfI", model, offset + index * 64) for index in range(count)]
    stand = next(index for index, value in enumerate(sequences) if value[:2] == (0, 0))
    opened = next(index for index, value in enumerate(sequences) if value[:2] == (149, 0))
    if sequences[opened][4] & 0x40 or not sequences[opened][4] & 0x20:
        raise ValueError("Opened must be an embedded non-alias animation")
    src, dest = offset + opened * 64, offset + stand * 64
    model[dest:dest + 64] = model[src:src + 64]
    struct.pack_into("<H", model, dest, 0)
    struct.pack_into("<I", model, dest + 12, sequences[opened][4] | 0x40)
    struct.pack_into("<H", model, dest + 62, opened)

    # Alias-next is a sequence INDEX. It preserves every bone/material track's
    # source index. Editing sequenceLookup[0] would violate its hashed contract
    # and the WarcraftXL loader would rebuild it from the sequence IDs anyway.
    if struct.unpack_from("<H", model, dest + 62)[0] != opened:
        raise AssertionError("Stand alias does not resolve to Opened")
    if model[src:src + 64] != original[8 + src:8 + src + 64]:
        raise AssertionError("Original Opened sequence was altered")

    texture_count, texture_offset = struct.unpack_from("<II", model, 80)
    if texture_count != 1:
        raise ValueError("Unexpected texture dependency count")
    path_length, path_offset = struct.unpack_from("<II", model, texture_offset + 8)
    texture_name = TEXTURE_PATH.encode("ascii") + b"\0"
    if len(texture_name) > path_length:
        raise ValueError("Unique texture path does not fit existing storage")
    model[path_offset:path_offset + path_length] = texture_name.ljust(path_length, b"\0")
    struct.pack_into("<I", model, texture_offset + 8, len(texture_name))

    allowed = set(range(dest, dest + 64)) | set(range(path_offset, path_offset + path_length))
    allowed.update(range(texture_offset + 8, texture_offset + 12))
    differences = [index for index, (a, b) in enumerate(zip(original[8:8 + chunk_size], model)) if a != b]
    if not set(differences).issubset(allowed):
        raise AssertionError("Unexpected geometry/track change")

    # SFID points at retail skin FileDataIDs. Strip this optional chunk from the
    # uniquely named derivative, which uses matching path-based .skin files.
    trailer = original[8 + chunk_size:]
    if trailer[:4] != b"SFID" or len(trailer) != 20:
        raise ValueError("Unexpected source chunks; inspect before adapting")
    data = b"MD21" + struct.pack("<I", len(model)) + model
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    return {
        "source": str(source), "source_sha256": sha256(original), "output": str(output),
        "output_sha256": sha256(data), "source_sequence": opened, "stand_sequence": stand,
        "stand_animation_id": 0, "alias_target_animation_id": 149, "alias_flag": 64,
        "animation_duration_ms": sequences[opened][2], "removed_chunks": ["SFID"],
        "geometry_and_animation_tracks_byte_identical": True,
        "changed_inner_byte_offsets": differences,
    }


def copy_asset(source, output):
    data = source.read_bytes()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    if output.read_bytes() != data:
        raise AssertionError(f"Asset readback failed: {output}")
    return {"source": str(source), "output": str(output), "sha256": sha256(data), "bytes": len(data)}


def convert_native_model(model_file, converter):
    """Run the installed converter, then repair its omitted native sequence hash table."""
    converter = Path(converter).resolve()
    expected = "1c49bb5ca8abe1f4d915921bed7772ac486161260ac108b80beff4cabb1fc7e5"
    if sha256(converter.read_bytes()) != expected:
        raise ValueError("Unverified MultiConverter executable; inspect it before conversion")
    prepared = model_file.read_bytes()
    original = prepared[8:8 + struct.unpack_from("<I", prepared, 4)[0]]
    result = subprocess.run([str(converter), str(model_file)], input="\n", text=True,
                            capture_output=True, cwd=model_file.parent, check=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    error_log = model_file.parent / "error.log"
    if error_log.exists():
        if error_log.stat().st_size:
            raise ValueError(f"Converter reported errors in {error_log}")
        error_log.unlink()
    converted = bytearray(model_file.read_bytes())
    if converted[:4] != b"MD20" or struct.unpack_from("<I", converted, 4)[0] != 264:
        raise ValueError("Converter did not produce native MD20 version 264")
    for label, header, stride in (("vertices", 60, 48), ("bones", 44, 88), ("sequences", 28, 64)):
        count, offset = struct.unpack_from("<II", converted, header)
        before_count, before_offset = struct.unpack_from("<II", original, header)
        if count != before_count or converted[offset:offset + count * stride] != \
                original[before_offset:before_offset + before_count * stride]:
            raise ValueError(f"Converter changed original {label}")
    converter_sha = sha256(converted)
    count, offset = struct.unpack_from("<II", converted, 28)
    ids = [struct.unpack_from("<H", converted, offset + index * 64)[0] for index in range(count)]
    if len(set(ids)) != len(ids):
        raise ValueError("Inspect duplicate animation IDs before building the lookup")
    capacity = 2 * len(ids)
    while any(capacity % divisor == 0 for divisor in range(2, int(capacity ** 0.5) + 1)):
        capacity += 1
    table = [0xFFFF] * capacity
    for index, animation in enumerate(ids):
        slot = animation % capacity
        for probe in range(capacity):
            if table[slot] == 0xFFFF:
                table[slot] = index
                break
            slot = (slot + (probe + 1) ** 2) % capacity
        else:
            raise ValueError("Unable to place animation hash entry")
    lookup_offset = (len(converted) + 3) & ~3
    converted.extend(b"\0" * (lookup_offset - len(converted)))
    converted.extend(struct.pack(f"<{capacity}H", *table))
    struct.pack_into("<II", converted, 36, capacity, lookup_offset)
    for index, animation in enumerate(ids):
        slot = animation % capacity
        for probe in range(capacity):
            if table[slot] == index:
                break
            if table[slot] == 0xFFFF:
                raise AssertionError("Animation lookup ended early")
            slot = (slot + (probe + 1) ** 2) % capacity
        else:
            raise AssertionError("Animation lookup failed")
    model_file.write_bytes(converted)
    return {"converter": str(converter), "converter_sha256": expected,
            "converter_library_sha256": sha256(converter.with_name("MultiConverterLib.dll").read_bytes()),
            "converter_output": result.stdout.strip(), "prepared_md21_sha256": sha256(prepared),
            "raw_converted_md20_sha256": converter_sha, "final_native_sha256": sha256(converted),
            "native_version": 264, "lookup_slots": capacity, "lookup_offset": lookup_offset,
            "lookup_contract": "WarcraftXL Animations.cpp cumulative quadratic probe",
            "all_animation_ids_resolve": True, "geometry_uvs_bones_sequences_unchanged": True}


def build_visual_data(dbc_dir, asset_dir, icon, output, converter=None):
    dbc_dir, asset_dir, icon, output = map(lambda path: Path(path).resolve(), (dbc_dir, asset_dir, icon, output))
    for source_root in (dbc_dir, asset_dir):
        if output == source_root or source_root in output.parents:
            raise ValueError("Output must be separate from input asset/DBC trees")
    tables = {name: Dbc(dbc_dir / f"{name}.dbc", fields) for name, fields in FIELDS.items()}
    ids = {name: table.reserve() for name, table in tables.items()}

    visual = tables["SpellVisual"].rows[9999].copy()
    if visual[4] != 8582 or any(visual[index] for index in (1, 2, 3, 5, 6, 7)):
        raise ValueError("Parachute visual 9999 differs from the inspected donor")
    visual[0], visual[4] = ids["SpellVisual"], ids["SpellVisualKit"]
    tables["SpellVisual"].add(visual)

    kit = tables["SpellVisualKit"].rows[8582].copy()
    kit[0], kit[1], kit[2] = ids["SpellVisualKit"], 0xFFFFFFFF, 91
    kit[3:17] = [0] * 14  # Remove donor model, sound and other direct effects.
    kit[17:21] = [0xFFFFFFFF] * 4
    kit[21:] = [0] * 17
    tables["SpellVisualKit"].add(kit)

    effects = tables["SpellVisualEffectName"]
    effects.add([
        ids["SpellVisualEffectName"], effects.add_string("Dinkle Goblin Glider"),
        effects.add_string(MODEL_PATH), f32(0), f32(1), f32(0.1), f32(10),
    ])
    tables["SpellVisualKitModelAttach"].add([
        ids["SpellVisualKitModelAttach"], ids["SpellVisualKit"], ids["SpellVisualEffectName"],
        19, f32(0), f32(0), f32(-1), f32(0), f32(0), f32(0),
    ])
    tables["SpellIcon"].add([ids["SpellIcon"], tables["SpellIcon"].add_string(ICON_STEM)])
    if sha256(icon.read_bytes()) != LEGION_ICON_SHA256:
        raise ValueError("Expected exact spell-126389 icon FileDataID 237276 from Legion")

    model_source = asset_dir / "Creature" / "GoblinGlider" / "GoblinGlider.m2"
    model_output = output / Path(MODEL_PATH.replace("\\", "/"))
    model_receipt = stage_model(model_source, model_output)
    asset_receipts = []
    for suffix in ("00.skin", "01.skin", "02.skin"):
        asset_receipts.append(copy_asset(model_source.with_name("GoblinGlider" + suffix),
                                         model_output.with_name("DinkleGlider" + suffix)))
    asset_receipts.append(copy_asset(model_source.with_name("GoblinHangGlider.blp"),
                                     output / Path(TEXTURE_PATH.replace("\\", "/"))))
    asset_receipts.append(copy_asset(icon, output / Path((ICON_STEM + ".blp").replace("\\", "/"))))
    conversion = convert_native_model(model_output, converter) if converter else None
    if conversion:
        model_receipt["output_sha256"] = sha256(model_output.read_bytes())
        for receipt in asset_receipts:
            staged = Path(receipt["output"]).read_bytes()
            receipt["staged_sha256"] = sha256(staged)
            receipt["source_bytes_preserved"] = receipt["sha256"] == receipt["staged_sha256"]
    dbc_receipts = [table.write(output / "DBFilesClient" / f"{name}.dbc") for name, table in tables.items()]
    manifest = {
        "status": "staged; not installed or verified in game",
        "build": "3.3.5.12340 native visual" if conversion else "3.3.5.12340 + WarcraftXL modern assets",
        "ids": ids, "spell_visual_id": ids["SpellVisual"], "spell_icon_id": ids["SpellIcon"],
        "icon_stem": ICON_STEM, "model_path": MODEL_PATH, "model": model_receipt,
        "assets": asset_receipts, "dbc": dbc_receipts, "native_conversion": conversion,
        "retail_reference": {"spell": 126389, "visual": 26338, "active_kit": 26973,
                             "model_attach": 15782, "effect_name": 13025, "model_file_data_id": 609830,
                             "player_animation": 91, "player_attachment": 19, "offset": [0, 0, -1]},
        "runtime_gates": ["seated pose and attachment fit across races/sexes", "opened animation loops",
                          "visual clears on every aura removal", "fresh client restart after archive installation"],
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "visual-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dbc-dir", required=True, type=Path)
    parser.add_argument("--asset-dir", required=True, type=Path, help="Extracted Legion archive-root asset tree")
    parser.add_argument("--icon", required=True, type=Path, help="Extracted FileDataID 237276 BLP")
    parser.add_argument("--output", required=True, type=Path, help="Separate staging archive-root directory")
    parser.add_argument("--converter", type=Path, help="Verified MultiConverter console for native-v264 standalone MPQ")
    args = parser.parse_args()
    result = build_visual_data(args.dbc_dir, args.asset_dir, args.icon, args.output, args.converter)
    print(json.dumps({"ids": result["ids"], "manifest": str(args.output / "visual-manifest.json")}, indent=2))


if __name__ == "__main__":
    main()
