"""Generate five isolated WarcraftXL-compatible Legion Earthquake members.

Pure Python 3; no third-party dependencies, live files, DBCs or archives.
Input is the original shipping MD21/v274 model, skin, two flare BLPs and glow BLP.
Output retains the MD21 wrapper so production WXL performs Skin::Rebuild.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct


PREFIX = r"Spells\FTA_Earthquake_Legion"
MODEL = "shaman_earthquake_v3.m2"
SKIN = "shaman_earthquake_v300.skin"
SOURCE_HASHES = {
    MODEL: "5c57e92091464f75acd670dc4a3f22ab9e033ad84a430a1754a5f313d77f6c47",
    SKIN: "9f7498ac885a82d68284e76f04d64ed9b086d6eb825e88e7788c664e2f48a31b",
    "flarefiftypercentalpha.blp": "2e463fa9426f56e8b1ba272607e22da3430b7308192aeb409d6a19c4860d558e",
    "flarefiftypercentalphaoutline.blp": "92d0b1dc60e2855b96ecc03b408d48bbe1fcfd34a6502d7373acdb756aad0cb3",
    "cracks_regular_2_glow.blp": "5f6686aab5aad85ce1925ea38ffaf357e4512564f0536fc2f81cb09d92a998f4",
}
OUTPUT_HASHES = {
    MODEL: "dd614803ebd95e92a3010636b04b3367d7134097fef1219d582b11cf474494b6",
    SKIN: "668ab4e2af896f76d251294d28fbafcdf31ef0eb6aba804a7e921e25a3c80623",
    "fta_eq_mask_soft.blp": "46407eb4b47c56866dc6352b26d7480d92623df189eafce6f878afc16a077332",
    "fta_eq_mask_outline.blp": "46407eb4b47c56866dc6352b26d7480d92623df189eafce6f878afc16a077332",
    "fta_eq_mask_cracks.blp": "7ecf3a88e099735b1cee0c470753f9a8e0bf726dd6e79573d79549f212589967",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def chunks(data):
    position = 0
    result = []
    while position < len(data):
        require(position + 8 <= len(data), "Incomplete chunk header")
        magic, size = struct.unpack_from("<4sI", data, position)
        block = data[position + 8:position + 8 + size]
        require(len(block) == size, "Incomplete chunk body")
        result.append((magic, block))
        position += 8 + size
    require(position == len(data), "Chunk array does not end at EOF")
    require([magic for magic, _ in result] == [b"MD21", b"SFID"], "Unexpected chunk layout")
    return result


def array(data, field, stride, expected=None):
    require(field + 8 <= len(data), "Array header outside model")
    count, offset = struct.unpack_from("<II", data, field)
    if expected is not None:
        require(count == expected, "Unexpected array count at " + hex(field))
    require(offset and offset + count * stride <= len(data), "Array body outside model")
    return count, offset, bytes(data[offset:offset + count * stride])


def white_mask(raw):
    """BC3 white RGB view; preserve every source alpha block and mip header."""
    require(len(raw) >= 148 and raw[:4] == b"BLP2", "Expected BLP2")
    require(raw[8:11] == bytes([2, 8, 7]), "Expected BC3/DXT5 RGBA texture")
    candidate = bytearray(raw)
    width, height = struct.unpack_from("<II", raw, 12)
    require(width == height and width in (512, 1024), "Unexpected mask dimensions")
    proof = []
    intervals = []
    for level in range(16):
        offset = struct.unpack_from("<I", raw, 20 + level * 4)[0]
        size = struct.unpack_from("<I", raw, 84 + level * 4)[0]
        if not offset:
            require(not size, "Mip size without offset")
            continue
        w, h = max(1, width >> level), max(1, height >> level)
        require(size == ((w + 3) // 4) * ((h + 3) // 4) * 16, "Wrong BC3 mip size")
        require(offset >= 148 and offset + size <= len(raw), "Mip outside BLP")
        require(all(offset + size <= begin or offset >= end for begin, end in intervals), "Mip overlap")
        intervals.append((offset, offset + size))
        alpha = bytearray()
        for position in range(offset, offset + size, 16):
            alpha.extend(raw[position:position + 8])
            # RGB565 endpoint65535 is GPU unit-white; all selectors choose endpoint0.
            struct.pack_into("<HHI", candidate, position + 8, 65535, 65535, 0)
            require(candidate[position:position + 8] == raw[position:position + 8], "Alpha modified")
        proof.append({"level": level, "dimensions": [w, h], "alpha_bytes": len(alpha),
                      "alpha_block_sha256": sha(alpha), "alpha_preserved": True})
    require(len(proof) == width.bit_length(), "Expected complete mip chain")
    require(candidate[:148] == raw[:148] and len(candidate) == len(raw), "BLP header/length modified")
    return bytes(candidate), proof


def model_candidate(raw):
    parts = chunks(raw)
    original = parts[0][1]
    require(original[:4] == b"MD20", "MD21 inner must be MD20")
    require(struct.unpack_from("<I", original, 4)[0] == 274, "Expected source version274")
    require(len(original) == 16069, "Unexpected source body length")
    body = bytearray(original)
    deltas = []
    allowed = set()

    def patch(offset, data, purpose):
        require(offset + len(data) <= len(original), "Patch outside original body")
        before = bytes(body[offset:offset + len(data)])
        body[offset:offset + len(data)] = data
        allowed.update(range(offset, offset + len(data)))
        deltas.append({"offset": offset, "bytes": len(data), "before_hex": before.hex(),
                       "after_hex": data.hex(), "purpose": purpose})

    _, texture_offset, _ = array(body, 80, 16, 13)
    for texture_id, name in ((1, "fta_eq_mask_soft.blp"), (3, "fta_eq_mask_outline.blp")):
        filename = (PREFIX + "\\" + name).encode("ascii") + b"\0"
        offset = len(body)
        body.extend(filename)
        patch(texture_offset + texture_id * 16 + 8, struct.pack("<II", len(filename), offset),
              "Private white-RGB/original-alpha mask; source type/flags unchanged")

    _, _, material_bytes = array(body, 112, 4, 2)
    require(list(struct.iter_unpack("<HH", material_bytes)) == [(0x14, 2), (0x11, 2)],
            "Unexpected source materials")
    while len(body) % 4:
        body.append(0)
    offset = len(body)
    body.extend(material_bytes + struct.pack("<HH", 0x11, 4))
    patch(112, struct.pack("<II", 3, offset), "Append unlit/no-depth-write AddAlpha glow material")

    _, particle_offset, _ = array(body, 296, 492, 8)
    primary_ids = [5, 5, 5, 5, 8, 9, 11, 12]
    clear_count = 0
    for index, texture_id in enumerate(primary_ids):
        record = particle_offset + index * 492
        flags = struct.unpack_from("<I", body, record + 4)[0]
        raw_id = struct.unpack_from("<H", body, record + 22)[0]
        require((raw_id & 31 if flags & 0x10000000 else raw_id) == texture_id,
                "Primary atlas does not match expected packed source")
        if flags & 0x10000000:
            clear_count += 1
            patch(record + 4, struct.pack("<I", flags & ~0x10000000),
                  "Clear only modern MultiTexture after adapting to one plain atlas")
        patch(record + 22, struct.pack("<H", texture_id), "Flatten packed primary atlas ID")
    require(clear_count == 7, "Expected exactly seven modern multi-texture emitters")

    unlisted = [i for i in range(len(original)) if body[i] != original[i] and i not in allowed]
    require(not unlisted, "Unlisted source body bytes changed")
    for field, stride, count in ((60, 48, 8), (128, 2, 5), (144, 2, 1), (152, 2, 5)):
        _, _, before = array(original, field, stride, count)
        _, _, after = array(body, field, stride, count)
        require(before == after, "Original geometry/lookup data changed")
    candidate = b"".join(struct.pack("<4sI", magic, len(block)) + block
                         for magic, block in [(b"MD21", bytes(body)), *parts[1:]])
    require(chunks(candidate)[1:] == parts[1:], "Non-model chunk/SFID changed")
    return candidate, {"source_body_bytes": len(original), "field_deltas": deltas,
                       "unlisted_source_body_bytes_modified": 0,
                       "source_track_geometry_and_other_flag_bytes_preserved": True,
                       "multitexture_flag_cleared_emitters": clear_count,
                       "primary_particle_atlas_ids": primary_ids}


def skin_candidate(raw):
    require(raw[:4] == b"SKIN" and len(raw) == 288, "Unexpected source SKIN")
    count, offset = struct.unpack_from("<II", raw, 36)
    require((count, offset) == (2, 240), "Unexpected batch layout")
    candidate = bytearray(raw)
    rows = [list(struct.unpack_from("<BB11H", raw, offset + i * 24)) for i in range(count)]
    require([row[2] for row in rows] == [0x4013, 0x4013], "Unexpected shader contract")
    require([row[8] for row in rows] == [2, 3], "Unexpected source texture count")
    require([row[9] for row in rows] == [0, 2] and [row[12] for row in rows] == [0, 2],
            "Unexpected source texture/transform mapping")
    deltas = []
    for index, row in enumerate(rows):
        before = list(row)
        row[0], row[2], row[8] = 0, 0x4011, 2
        struct.pack_into("<BB11H", candidate, offset + index * 24, *row)
        deltas.append({"batch": index, "before": before, "after": row,
                       "purpose": "Explicit native Mod_Mod; preserve separateUV0/UV1 and original transforms"})
    glow = list(rows[1])
    glow[1], glow[2], glow[6], glow[7], glow[8] = 3, 0x0010, 2, 0, 1
    glow[9], glow[10], glow[11], glow[12] = 4, 0, 0, 4
    candidate.extend(struct.pack("<BB11H", *glow))
    struct.pack_into("<II", candidate, 36, 3, offset)
    deltas.append({"batch": 2, "after": glow, "purpose": "Separate original static glow on section1/color1"})
    # All original SKIN geometry/index/bone/section bytes remain byte-exact.
    require(candidate[:36] == raw[:36] and candidate[44:offset] == raw[44:offset],
            "Original SKIN geometry changed")
    return bytes(candidate), deltas


def aligned(data, value, align=4):
    while len(data) % align:
        data.append(0)
    offset = len(data)
    data.extend(value)
    return offset


def fissure_candidate(v1_model, v1_skin):
    """Append static authored-fissure mask bindings; keep all old data intact."""
    parts = chunks(v1_model)
    original = parts[0][1]
    body = bytearray(original)
    _, _, old_transforms = array(body, 96, 60, 3)
    sequence_count = struct.unpack_from("<I", body, 28)[0]
    require(sequence_count == 3, "Expected three original model sequences")
    _, vertex_offset, _ = array(body, 60, 48, 8)
    uv_deltas = []
    for index in range(8):
        uv0 = struct.unpack_from("<2f", body, vertex_offset + index * 48 + 32)
        uv1 = struct.unpack_from("<2f", body, vertex_offset + index * 48 + 40)
        require(uv0[1] == uv1[1], "Unexpected UV1 V offset")
        uv_deltas.append(uv0[0] - uv1[0])
    correction = uv_deltas[0]
    require(max(abs(delta - correction) for delta in uv_deltas) < 3e-8, "Nonconstant UV1 U offset")
    stamp = aligned(body, struct.pack("<I", 0))
    value = aligned(body, struct.pack("<3f", correction, 0, 0))
    stamps = aligned(body, struct.pack("<II", 1, stamp) * sequence_count)
    values = aligned(body, struct.pack("<II", 1, value) * sequence_count)
    translation = struct.pack("<Hh4I", 0, -1, sequence_count, stamps, sequence_count, values)
    empty = struct.pack("<Hh4I", 0, -1, 0, 0, 0, 0)
    transform_offset = aligned(body, old_transforms + translation + empty + empty)
    _, _, old_textures = array(body, 80, 16, 13)
    filename = (PREFIX + "\\fta_eq_mask_cracks.blp").encode("ascii") + b"\0"
    filename_offset = aligned(body, filename)
    texture = struct.pack("<4I", 0, 0, len(filename), filename_offset)
    texture_offset = aligned(body, old_textures + texture)
    _, _, old_combos = array(body, 128, 2, 5)
    combo_offset = aligned(body, old_combos + struct.pack("<HH", 2, 13), 2)
    _, _, old_transform_combos = array(body, 152, 2, 5)
    transform_combo_offset = aligned(body, old_transform_combos + struct.pack("<hh", 1, 3), 2)
    allowed = set()
    deltas = []
    for field, data in ((96, struct.pack("<II", 4, transform_offset)),
                        (80, struct.pack("<II", 14, texture_offset)),
                        (128, struct.pack("<II", 7, combo_offset)),
                        (152, struct.pack("<II", 7, transform_combo_offset))):
        before = bytes(body[field:field + 8])
        body[field:field + 8] = data
        allowed.update(range(field, field + 8))
        deltas.append({"field_offset": field, "before_hex": before.hex(), "after_hex": data.hex()})
    require(all(body[i] == original[i] for i in range(len(original)) if i not in allowed),
            "Unlisted prior geometry/track/material/particle data changed")
    model = b"".join(struct.pack("<4sI", magic, len(block)) + block
                     for magic, block in [(b"MD21", bytes(body)), *parts[1:]])
    require(chunks(model)[1:] == parts[1:], "SFID or other non-model chunk changed")
    skin = bytearray(v1_skin)
    count, offset = struct.unpack_from("<II", skin, 36)
    require(count == 3, "Expected native three-pass candidate")
    row = list(struct.unpack_from("<BB11H", skin, offset + 24))
    require(row[2] == 0x4011 and row[8] == 2 and row[9] == 2 and row[12] == 2,
            "Unexpected lava batch contract")
    row[9], row[12] = 5, 5
    struct.pack_into("<BB11H", skin, offset + 24, *row)
    changed = {offset + 24 + index for index in (16, 17, 22, 23)}
    require(all(skin[i] == v1_skin[i] for i in range(len(skin)) if i not in changed),
            "Skin changed beyond lava texture/transform indices")
    return model, bytes(skin), {
        "model_header_deltas": deltas, "all_prior_vertices_tracks_materials_particles_and_SFID_preserved": True,
        "constant_mask_U_correction": correction,
        "mask_UV_alignment_max_error": max(abs(delta - correction) for delta in uv_deltas),
        "mask": "Exact original glow alpha; static and aligned to existing fissures",
        "lava": "Original animated UV0 and3333ms global loop retained",
        "tradeoff": "Radial outline growth no longer applies to lava; original base reveal and mesh decay remain",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True,
                        help="Original shipping model, skin, two flare BLPs and glow BLP; read-only")
    parser.add_argument("--output-dir", type=Path, required=True,
                        help="Isolated output member directory, never the source directory")
    args = parser.parse_args()
    source = args.source_dir.resolve()
    output = args.output_dir.absolute()
    resolved_output = output.resolve()
    require(source.is_dir(), "Source directory missing")
    require(resolved_output != source and source not in resolved_output.parents,
            "Output must be separate from the source directory")
    inputs = {}
    for name, expected in SOURCE_HASHES.items():
        data = (source / name).read_bytes()
        require(sha(data) == expected, "Source hash mismatch: " + name)
        inputs[name] = data

    model, model_proof = model_candidate(inputs[MODEL])
    skin, skin_proof = skin_candidate(inputs[SKIN])
    model, skin, fissure_proof = fissure_candidate(model, skin)
    cracks, cracks_proof = white_mask(inputs["cracks_regular_2_glow.blp"])
    soft, soft_proof = white_mask(inputs["flarefiftypercentalpha.blp"])
    outline, outline_proof = white_mask(inputs["flarefiftypercentalphaoutline.blp"])
    payload = {MODEL: model, SKIN: skin, "fta_eq_mask_soft.blp": soft,
               "fta_eq_mask_outline.blp": outline, "fta_eq_mask_cracks.blp": cracks}
    # Validate every output in memory before creating directories or writing files.
    for name, data in payload.items():
        require(sha(data) == OUTPUT_HASHES[name], "Candidate reproduction hash mismatch: " + name)
    manifest_path = output / "earthquake-visual-manifest.json"
    for destination in [*(output / name for name in payload), manifest_path]:
        require(destination.resolve().parent == resolved_output, "Output escaped target directory")
    output.mkdir(parents=True, exist_ok=True)
    journal = []
    members = []
    for name, data in payload.items():
        destination = output / name
        require(destination.resolve().parent == resolved_output, "Output escaped target directory")
        before = sha(destination.read_bytes()) if destination.exists() else None
        destination.write_bytes(data)
        require(destination.read_bytes() == data, "Output readback mismatch: " + name)
        journal.append({"file": str(destination), "before_sha256": before, "after_sha256": sha(data),
                        "bytes": len(data), "action": "write one named isolated member"})
        members.append({"member": PREFIX + "\\" + name, "file": str(destination), "bytes": len(data),
                        "sha256": sha(data), "archive": "Patch-ZB.mpq"})
    manifest = {
        "scope": "Generation only; no archive/DBC/repository/deployment writes",
        "source_dir": str(source), "output_dir": str(output), "source_hashes": SOURCE_HASHES,
        "asset_members": members, "write_journal": journal, "model_proof": model_proof,
        "skin_batch_deltas": skin_proof, "fissure_pass_proof": fissure_proof,
        "mask_alpha_proof": {"soft": soft_proof, "outline": outline_proof, "cracks": cracks_proof},
        "preserved": ["SFID", "geometry", "UV0 and UV1 including original Uoffset", "bone and animation tracks",
                      "original lava scroll and base reveal; unused outline tracks preserved",
                      "mesh color/opacity and decay tracks",
                      "every particle flag except modern MultiTexture", "all existing texture and sound members"],
        "runtime_contract": "MD21/v274 deliberately retained; production Dechunk/Downport plus Skin::Rebuild required",
        "native_passes": ["cracks+whiteRGB/originalAlpha softmask:Mod_Mod/Alpha",
                          "scrollinglava+static authoredGlowAlpha fissures:Mod_Mod/Alpha",
                          "originalstaticglow:AddAlpha4 (SRC_ALPHA,ONE), UV0/noTransform"],
        "tradeoffs": ["One extra ground draw restores the third texture without animation-dependent flattening",
                      "Radial outline growth no longer applies to lava; existing mesh spawn/decay "
                      "and base reveal retained",
                      "Native particles use original primary atlases; secondary modern packed "
                      "texture/color operations omitted"],
        "gameplay_status": "Generation and hash replay do not prove in-game rendering or expiration",
    }
    require(manifest_path.resolve().parent == resolved_output, "Manifest escaped target directory")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"manifest": str(manifest_path), "members": len(members), "all_reference_hashes_match": True},
                     indent=2))


if __name__ == "__main__":
    main()
