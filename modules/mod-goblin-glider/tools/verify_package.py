#!/usr/bin/env python3
"""Independently verify staged glider DBC references, asset closure and baseline preservation."""

import argparse
import hashlib
import json
from pathlib import Path
import struct


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_dbc(path, fields):
    data = path.read_bytes()
    magic, count, actual, size, strings = struct.unpack_from("<4s4I", data)
    require(magic == b"WDBC" and actual == fields and size == fields * 4, f"Bad layout: {path}")
    end = 20 + count * size
    require(len(data) == end + strings, f"Bad file size: {path}")
    rows = {}
    for row in struct.iter_unpack(f"<{fields}I", data[20:end]):
        require(row[0] not in rows, f"Duplicate ID in {path}")
        rows[row[0]] = row
    return rows, data[end:], data[20:end], data


def string(block, offset):
    require(0 <= offset < len(block), "String offset outside string table")
    end = block.find(b"\0", offset)
    require(end >= 0, "Unterminated string")
    return block[offset:end].decode("utf-8")


def member(root, archive_path):
    path = Path(archive_path.replace("\\", "/"))
    require(not path.is_absolute() and ".." not in path.parts, "Unsafe archive member")
    result = root / path
    require(result.is_file(), f"Missing archive member: {archive_path}")
    return result


def array(data, offset, stride):
    count, start = struct.unpack_from("<II", data, offset)
    require(start + count * stride <= len(data), f"Array beyond file at {offset}")
    return count, start


def verify(baseline, generated, source_model):
    root = generated / "client-assets"
    dbc = root / "DBFilesClient"
    sizes = {"Spell": 234, "Item": 8, "ItemDisplayInfo": 25, "SpellVisual": 32,
             "SpellVisualKit": 38, "SpellVisualEffectName": 7, "SpellVisualKitModelAttach": 10,
             "SpellIcon": 2}
    expected = {"Spell": {126389, 126408}, "Item": {109076}}
    tables, receipts = {}, []
    for name, fields in sizes.items():
        old, old_strings, old_records, old_bytes = read_dbc(baseline / f"{name}.dbc", fields)
        new, new_strings, new_records, new_bytes = read_dbc(dbc / f"{name}.dbc", fields)
        require(set(new) - set(old) == expected.get(name, {981300}), f"Unexpected additions: {name}")
        require(set(old) <= set(new), f"Existing IDs removed: {name}")
        require(new_records.startswith(old_records), f"Original record bytes changed: {name}")
        require(new_strings.startswith(old_strings), f"Original string bytes changed: {name}")
        tables[name] = (new, new_strings)
        receipts.append({"table": name, "existing_rows_preserved": len(old),
                         "source_sha256": digest(old_bytes), "output_sha256": digest(new_bytes)})

    spells = tables["Spell"][0]
    main, thrust = spells[126389], spells[126408]
    require(main[71:74] == (6, 6, 64) and main[95:98] == (105, 4, 0), "Unexpected glider effects")
    require(main[118] == 126408 and thrust[71] == 3, "Missing trigger to dummy forward-thrust helper")
    require(main[40] == 4 and main[29] == 0, "Wrong duration or module-controlled cooldown baseline")
    require(main[131] == 981300 and main[133] == 981300, "Main visual/icon not linked")
    duration = read_dbc(baseline / "SpellDuration.dbc", 4)[0][main[40]]
    require(duration[1:] == (120000, 0, 120000), "Duration reference is not 120 seconds")
    item = tables["Item"][0][109076]
    require(item[5] == 981300, "Wrong item display")
    display = tables["ItemDisplayInfo"][0][item[5]]
    icon_name = string(tables["ItemDisplayInfo"][1], display[5])
    icon_row = tables["SpellIcon"][0][main[133]]
    icon_path = string(tables["SpellIcon"][1], icon_row[1])
    require(icon_path == "Interface\\Icons\\" + icon_name, "Spell/item icon mismatch")
    member(root, icon_path + ".blp")

    visual = tables["SpellVisual"][0][main[131]]
    require(visual[4] == 981300 and not visual[7], "Visual is not the dedicated aura state kit")
    kit = tables["SpellVisualKit"][0][visual[4]]
    require(kit[1:3] == (0xFFFFFFFF, 91), "Player does not use seated ANIM_MOUNT91")
    require(not any(kit[3:17]), "Donor visual or sound unexpectedly retained")
    attaches = [row for row in tables["SpellVisualKitModelAttach"][0].values() if row[1] == kit[0]]
    require(len(attaches) == 1, "Expected exactly one glider model attachment")
    attach = attaches[0]
    floats = struct.unpack("<6f", struct.pack("<6I", *attach[4:]))
    require(attach[3] == 19 and floats == (0, 0, -1, 0, 0, 0), "Wrong retail attachment/offset")
    effect = tables["SpellVisualEffectName"][0][attach[2]]
    model_path = string(tables["SpellVisualEffectName"][1], effect[2])
    model_file = member(root, model_path)
    container = model_file.read_bytes()
    native = container[:4] == b"MD20"
    if native:
        require(struct.unpack_from("<I", container, 4)[0] == 264, "Native model version is not 264")
        model = container
    else:
        require(container[:4] == b"MD21", "Expected native MD20 or intermediate MD21 asset")
        chunk_size = struct.unpack_from("<I", container, 4)[0]
        require(len(container) == 8 + chunk_size, "Unexpected model chunks")
        model = container[8:]
    original_bytes = source_model.read_bytes()
    original = original_bytes[8:8 + struct.unpack_from("<I", original_bytes, 4)[0]]
    require(digest(original_bytes) == "ecc241f51358063ba6d193b181af0b3a4cb094763bbc234fb1c58903469ee4f3",
            "Unrecognized source model")
    vertex_count, vertex_offset = array(model, 60, 48)
    require((vertex_count, vertex_offset) == array(original, 60, 48), "Vertex array changed")
    require(model[vertex_offset:vertex_offset + vertex_count * 48] ==
            original[vertex_offset:vertex_offset + vertex_count * 48], "Vertex positions/weights/UVs changed")
    texture_count, texture_offset = array(model, 80, 16)
    require(texture_count == 1, "Unexpected texture count")
    path_size, path_offset = struct.unpack_from("<II", model, texture_offset + 8)
    texture_path = string(model, path_offset)
    member(root, texture_path)
    seq_count, seq_offset = array(model, 28, 64)
    ids = [struct.unpack_from("<H", model, seq_offset + i * 64)[0] for i in range(seq_count)]
    stand = ids.index(0)
    index, visited = stand, set()
    while struct.unpack_from("<I", model, seq_offset + index * 64 + 12)[0] & 0x40:
        require(index not in visited, "Animation alias cycle")
        visited.add(index)
        index = struct.unpack_from("<H", model, seq_offset + index * 64 + 62)[0]
        require(index < seq_count, "Animation alias outside sequence table")
    require(ids[index] == 149, "Stand does not resolve to Opened149")
    source_duration = struct.unpack_from("<I", model, seq_offset + index * 64 + 4)[0]
    require(source_duration == 2000, "Wrong Opened animation duration")
    original_texture_length = struct.unpack_from("<I", original, texture_offset + 8)[0]
    allowed = set(range(seq_offset + stand * 64, seq_offset + (stand + 1) * 64))
    allowed.update(range(path_offset, path_offset + original_texture_length))
    allowed.update(range(texture_offset + 8, texture_offset + 12))
    if native:
        # Existing converter changes only these format contracts outside our private
        # animation alias and texture path: version, camera116->camera100, texture
        # coordinate lookup, and the appended native animation hash lookup.
        allowed.update(range(4, 8))
        allowed.update(range(36, 44))
        allowed.update(range(136, 144))
        camera_count, camera_offset = array(original, 272, 116)
        allowed.update(range(camera_offset, camera_offset + camera_count * 116))
        lookup_count, lookup_offset = array(model, 36, 2)
        lookup = struct.unpack_from(f"<{lookup_count}H", model, lookup_offset)
        require(lookup_count == 11, "Unexpected native sequence hash capacity")
        for sequence_index, animation_id in enumerate(ids):
            slot = animation_id % lookup_count
            for probe in range(lookup_count):
                if lookup[slot] == sequence_index:
                    break
                require(lookup[slot] != 0xFFFF, "Native sequence hash misses an animation")
                slot = (slot + (probe + 1) ** 2) % lookup_count
            else:
                raise ValueError("Native animation hash does not resolve every ID")
    else:
        require(len(model) == len(original), "Inner model resized")
    require(all(a == b or i in allowed for i, (a, b) in enumerate(zip(model, original))),
            "Original animation tracks or geometry changed outside adaptation")

    skin_checks = []
    profiles = struct.unpack_from("<I", model, 68)[0]
    require(profiles == 3, "Unexpected skin profile count")
    for profile in range(profiles):
        skin_file = model_file.with_name(model_file.stem + f"{profile:02}.skin")
        skin = skin_file.read_bytes()
        require(skin[:4] == b"SKIN", "Invalid skin magic")
        ni, oi = array(skin, 4, 2)
        nt, ot = array(skin, 12, 2)
        indices = struct.unpack_from(f"<{ni}H", skin, oi)
        triangles = struct.unpack_from(f"<{nt}H", skin, ot)
        require(nt % 3 == 0 and all(i < ni for i in triangles), "Invalid skin triangle reference")
        require(all(i < vertex_count for i in indices), "Invalid skin vertex reference")
        original_skin = source_model.with_name(source_model.stem + f"{profile:02}.skin").read_bytes()
        if native:
            require(len(skin) == len(original_skin), "Converted skin resized")
            batch_count, batch_offset = array(skin, 36, 24)
            shader_bytes = set()
            for batch in range(batch_count):
                offset = batch_offset + batch * 24 + 2
                require(struct.unpack_from("<H", original_skin, offset)[0] == 16,
                        "Source shader differs from inspected Goblin model")
                require(struct.unpack_from("<H", skin, offset)[0] == 0, "Native shader was not normalized")
                shader_bytes.update((offset, offset + 1))
            require(all(a == b or offset in shader_bytes for offset, (a, b) in enumerate(zip(skin, original_skin))),
                    "Skin topology/weights changed beyond shader format normalization")
        else:
            require(skin == original_skin, "Original skin changed")
        skin_checks.append({"profile": profile, "triangles": nt // 3, "sha256": digest(skin),
                            "topology_unchanged": True, "native_shader_normalized": native})

    return {"status": "static package validation passed", "gameplay_verified": False,
            "original_dbc_rows_and_strings_preserved": True, "tables": receipts,
            "model": model_path, "texture": texture_path, "vertex_count": vertex_count,
            "uvs_geometry_original_animation_tracks_unchanged": True,
            "model_native_v264": native, "native_animation_hash_verified": native,
            "stand_alias_resolves_to_opened149": True, "skins": skin_checks,
            "full_spell_item_visual_model_texture_icon_reference_closure": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--generated", required=True, type=Path)
    parser.add_argument("--source-model", required=True, type=Path)
    args = parser.parse_args()
    report = verify(args.baseline, args.generated, args.source_model)
    report_path = args.generated / "package-verification.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
