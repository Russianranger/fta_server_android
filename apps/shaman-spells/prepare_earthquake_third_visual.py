"""Reproduce the pinned third Earthquake native port from the unmodified wow.export folder.

Only writes a private eight-member asset graph plus its manifest inside --output-dir.
The emitted v264/SKIN bytes are pinned to the actual production WXL downport/rebuild fixture.
This recipe does not require a compiler or change a client, database, archive, or source input.
"""
import argparse
import hashlib
import json
import math
import struct
from pathlib import Path

MODEL = "spells/shaman_earthquake_new.m2"
SKIN = "spells/shaman_earthquake_new00.skin"
NAMESPACE = "Spells/FTA_Earthquake_Third/"
SOURCE_HASHES = {
    MODEL: "a21755aa10966bf3233376c61e03bb34100beca89266a25f41b3b881cec66337",
    SKIN: "5733b261bff731baf9cd6d7233e6c78c1d4999ea8048b71eba0524f87efde2d0",
    "creature/t_robot/t_vfx_smokeanim01_blured.blp": "1bbdb5ff81b5ab3c923fb6052f9712a2490e8c0ae1c0763784e828b0e8c5843f",
    "spells/rock1.blp": "03e2dd71684ce71a93551111d81a756e9cb7620b62b8cce8875e53facbe9c7c5",
    "spells/t_vfx_ring_bow_blured_contrast.blp": "ca3bb53fa7b9fb3ad03831bf7ca6db4ff892f983f75bed88ae2782f726091955",
    "spells/t_vfx_ring_ff.blp": "1ffde2fa9b77747ae199810f9f71f9e157727795c72c25739df40d87abbe2162",
    "spells/t_vfx_fire01_a64_blank4.blp": "be9c1183bb856f54b9cdf9af4c0798dd9082f6b781bd688526220bd67497bfc8",
    "spells/t_vfx_flare05_32.blp": "624be87d6db3bb878e9d5b4a8bdc1d7b2956ee4e5dd837d678f6baa4ca9c5058",
}
TEXTURE_IDS = [387311, 166738, 241074, 167074, 167025, 167036]
TEXTURES = list(SOURCE_HASHES)[2:]
COMPACTED_HASH = "479bf4f3fc2a813a86d2ead711c8c4dd7f4024e9fd155212ccdd45ce7e7e589b"
OUTPUT_MODEL_HASH = "8a71f2c3ce97f1443287ff2978866d372d7980dfd788a04f91f86c9adec9acc3"
OUTPUT_SKIN_HASH = "2309b105256f6fcbe05052a53f069b798c9cdeb3c13d0d35272fcec5058c1074"
NATIVE_BATCH = bytes.fromhex("140000000000000000000000000001000000000000000000")
NATIVE_SECTION = bytes.fromhex(
    "00000000000004000000060001000000010000000000000000000000398ee33c"
    "0000000000000000398ee33c8f2ccb40"
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def array(data, off, stride):
    count, start = struct.unpack_from("<II", data, off)
    if count and (not start or start > len(data) or count > (len(data) - start) // stride):
        raise ValueError(f"Array outside image at {off:#x}")
    return count, start, data[start:start + count * stride]


def append(data, block, align=4):
    data.extend(b"\0" * (-len(data) % align))
    off = len(data)
    data.extend(block)
    if len(data) > 0xFFFFFFFF:
        raise ValueError("Native offset overflow")
    return off


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def build(inputs):
    """Exact bounded asset-specific bake; checks against the frozen production output at each phase."""
    raw, skin = inputs[MODEL], inputs[SKIN]
    chunks = []
    off = 0
    while off < len(raw):
        if len(raw) - off < 8:
            raise ValueError("Truncated chunk header")
        tag, size = struct.unpack_from("<4sI", raw, off)
        if size > len(raw) - off - 8:
            raise ValueError("Truncated chunk payload")
        chunks.append((tag, raw[off + 8:off + 8 + size]))
        off += 8 + size
    if [tag for tag, _ in chunks] != [b"MD21", b"SFID", b"TXID"]:
        raise ValueError("Unreviewed wrapper graph")
    if struct.unpack("<I", chunks[1][1]) != (492324,) or list(struct.unpack("<6I", chunks[2][1])) != TEXTURE_IDS:
        raise ValueError("Source FileDataID graph changed")
    source = chunks[0][1]
    if source[:4] != b"MD20" or u32(source, 4) != 272 or u32(source, 16) != 0x90:
        raise ValueError("Unreviewed version/layout")
    if len(source) != 12528 or len(skin) != 192 or skin[:4] != b"SKIN":
        raise ValueError("Pinned layout length changed")
    if array(source, 0x3C, 48)[0] != 4 or array(source, 0x60, 60)[0] != 0:
        raise ValueError("Ground geometry or animation contract changed")
    seq_count, seq_off, seq_bytes = array(source, 0x1C, 64)
    if seq_count != 3 or [struct.unpack_from("<H", seq_bytes, i * 64)[0] for i in range(3)] != [0, 158, 159]:
        raise ValueError("Spell lifetime sequences changed")
    if not all(u32(seq_bytes, i * 64 + 12) & 0x20 for i in range(3)):
        raise ValueError("External animation dependency is unsupported")
    body = bytearray(source)
    tex_count, tex_off, _ = array(source, 0x50, 16)
    if tex_count != 6:
        raise ValueError("Source texture count changed")
    journal = []
    for i, relative in enumerate(TEXTURES):
        record = tex_off + i * 16
        if struct.unpack_from("<II", source, record) != (0, 0) or u32(source, record + 8):
            raise ValueError("Unexpected hardcoded texture record")
        name = (NAMESPACE.replace("/", "\\") + Path(relative).name).encode("ascii") + b"\0"
        start = append(body, name, align=1)
        struct.pack_into("<II", body, record + 8, len(name), start)
        journal.append({"operation": "resolve_exact_TXID_to_private_path", "texture": i,
                        "file_data_id": TEXTURE_IDS[i], "record_range": [record + 8, record + 16],
                        "append_range": [start, start + len(name)]})
    prepared = bytes(body)
    count, particle_off, records = array(source, 0x128, 492)
    if count != 7:
        raise ValueError("Particle graph changed")
    gravity_blocks = set()
    for i in range(count):
        old = particle_off + i * 492
        new = particle_off + i * 476
        flags = u32(source, old + 4)
        tex = struct.unpack_from("<H", source, old + 22)[0]
        if flags & 0x10000000 or tex != [0, 1, 2, 3, 4, 4, 1][i] or not flags & 0x800000:
            raise ValueError("Particle encoding changed")
        body[new:new + 476] = source[old:old + 476]
        struct.pack_into("<I", body, new + 4, flags & ~0x800000)
        # The source gravity M2Track is +0x84; its value descriptor is +0x90 in source and native.
        if struct.unpack_from("<h", source, old + 0x86)[0] != -1:
            raise ValueError("Unexpected particle global clock")
        outer_count, outer_off, _ = array(source, old + 0x90, 8)
        for o in range(outer_count):
            key_count, key_off, _ = array(source, outer_off + o * 8, 4)
            gravity_blocks.add((key_off, key_count))
        # Match production atlas wrapping; retain the exact source atlas and all other flags/tracks.
        rows, cols = struct.unpack_from("<HH", source, old + 0x30)
        if not rows or not cols or rows * cols > 32767:
            raise ValueError("Invalid source atlas")
        if rows * cols > 1:
            for track_off in [0x13C, 0x14C]:
                keys, key_off, _ = array(source, old + track_off + 8, 2)
                for key in range(keys):
                    value = struct.unpack_from("<h", body, key_off + 2 * key)[0]
                    if value >= rows * cols:
                        struct.pack_into("<h", body, key_off + 2 * key, value % (rows * cols))
        journal.append({"operation": "production_particle_stride_and_gravity_flag", "emitter": i,
                        "source_range": [old, old + 492], "native_range": [new, new + 476],
                        "cleared_flag": "0x800000", "texture_id": tex})
    for key_off, keys in sorted(gravity_blocks):
        for i in range(keys):
            at = key_off + 4 * i
            dxraw, dyraw, zraw = struct.unpack_from("<bbh", source, at)
            dx, dy = f32(dxraw / 128), f32(dyraw / 128)
            planar = f32(f32(dx * dx) + f32(dy * dy))
            zc = f32(math.sqrt(f32(1 - planar) if planar < 1 else 0))
            mag = f32(zraw * f32(0.04238648))
            if mag < 0:
                zc, mag = -zc, -mag
            scalar = -f32(zc * mag)
            struct.pack_into("<f", body, at, scalar)
        journal.append({"operation": "production_compressed_gravity_to_native_float",
                        "range": [key_off, key_off + keys * 4]})
    # Native coord lookup followed by the client's prime quadratic-probe animation lookup.
    uv = append(body, b"\0\0", align=1)
    struct.pack_into("<II", body, 0x88, 1, uv)
    lookup = [0xFFFF] * 7
    for i, animation in enumerate([0, 158, 159]):
        slot = animation % 7
        for probe in range(7):
            if lookup[slot] == 0xFFFF:
                lookup[slot] = i
                break
            slot = (slot + (probe + 1) ** 2) % 7
        else:
            raise ValueError("Native animation lookup cannot place sequence")
    lookup_off = append(body, struct.pack("<7H", *lookup))
    struct.pack_into("<II", body, 0x24, 7, lookup_off)
    struct.pack_into("<I", body, 4, 0x40000108)
    if sha(body) != COMPACTED_HASH:
        raise ValueError("Python compaction differs from actual production WXL fixture")
    compacted = bytes(body)
    struct.pack_into("<I", body, 4, 264)
    # Actual production Rebuild produces UVlookup[0], no combiner array and unchanged material.
    native_uv = append(body, b"\0\0")
    struct.pack_into("<II", body, 0x88, 1, native_uv)
    body.extend(b"WXLC" + struct.pack("<III", 8, 1, 0))
    result_skin = bytearray(skin)
    if array(skin, 36, 24)[2] != bytes.fromhex("140010000000000000000000000001000000000000000000"):
        raise ValueError("Authored projected source batch changed")
    section = bytearray(array(skin, 28, 48)[2])
    if section[16:18] != b"\0\0":
        raise ValueError("Unexpected bone influence field")
    section[16] = 1
    if section != NATIVE_SECTION:
        raise ValueError("Rebuilt section does not match the actual native contract")
    start = u32(skin, 32)
    result_skin[start:start + 48] = section
    start = u32(skin, 40)
    result_skin[start:start + 24] = NATIVE_BATCH
    if sha(body) != OUTPUT_MODEL_HASH or sha(result_skin) != OUTPUT_SKIN_HASH:
        raise ValueError("Final native assets differ from the actual production fixture")
    journal += [{"operation": "native_hash_lookup", "header_ranges": [[0x24, 0x2C], [0x88, 0x90]],
                 "lookup": lookup, "sequence_records_byte_exact": True},
                {"operation": "native_cold_skin_contract", "changes":
                 "shader0x10 -> prefinalize0; native boneInfluences0 ->1; preserve authored projection flag0x14"},
                {"operation": "native_cold_version_and_WXLC", "version": 264, "tag_flags": 1}]
    return bytes(body), bytes(result_skin), journal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True,
                        help="Original wow.export root containing spells and creature")
    parser.add_argument("--output-dir", type=Path, required=True,
                        help="Isolated output folder, never a source/client root")
    args = parser.parse_args()
    source = args.source_dir.resolve(strict=True)
    root = args.output_dir.resolve()
    if root == Path(root.anchor) or root == source or root.is_relative_to(source):
        raise ValueError("Output must be a separate isolated subfolder")
    input_paths = [(source / relative).resolve(strict=True) for relative in SOURCE_HASHES]
    inputs = {}
    for relative, path in zip(SOURCE_HASHES, input_paths):
        if not path.is_relative_to(source):
            raise ValueError("Input escapes source root")
        data = path.read_bytes()
        if sha(data) != SOURCE_HASHES[relative]:
            raise ValueError(f"Unreviewed source hash: {relative}")
        inputs[relative] = data
    model, skin, journal = build(inputs)
    values = {NAMESPACE + Path(MODEL).name: model, NAMESPACE + Path(SKIN).name: skin}
    values.update({NAMESPACE + Path(relative).name: inputs[relative] for relative in TEXTURES})
    manifest = {
        "status": "Native production-contract verified; in-game appearance remains a deployment test",
        "source_hashes": SOURCE_HASHES, "namespace": NAMESPACE,
        "model_format": "MD20/version264, cold WXLC converted1; no modern runtime material rebuild",
        "source_format": "MD21/version272, user export; expansion origin not conclusively proven",
        "production_compacted_sha256": COMPACTED_HASH, "projection":
        "Authored0x4 retained in native SKIN; static one-texture ground uses stock terrain/WMO path. "
        "Requires projectedTextures1, +/-2 native Z window, M2 props excluded.",
        "unchanged": "Original vertex/bone/color/opacity/lifetime tracks, six BLPs; original spell variants untouched",
        "write_journal": journal,
        "assets": [{"member": path.replace("/", "\\"), "sha256": sha(data), "bytes": len(data)}
                   for path, data in values.items()],
        "recipe_sha256": sha(Path(__file__).read_bytes()),
    }
    values["earthquake-third-assets-manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    destinations = [root / path for path in values]
    # Preflight EVERY destination, including the manifest, before mkdir or any asset writes.
    for path in destinations:
        resolved = path.resolve()
        if not resolved.is_relative_to(root) or resolved in input_paths:
            raise ValueError(f"Output escapes isolated root or overwrites input: {path}")
        if path.exists() and path.is_dir():
            raise ValueError(f"Output target is a directory/reparse target: {path}")
    for path, data in zip(destinations, values.values()):
        if not path.resolve().is_relative_to(root):
            raise ValueError("Destination containment changed before mkdir")
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.resolve().is_relative_to(root) or path.resolve() in input_paths:
            raise ValueError("Destination containment changed before write")
        path.write_bytes(data)
        if path.read_bytes() != data:
            raise ValueError(f"Output readback mismatch: {path}")
    print(json.dumps({"passed": True, "output_dir": str(root), "assets": manifest["assets"]}, indent=2))


if __name__ == "__main__":
    main()
