"""Reduce only the two front flame emitters on the private Felstalker Warhood.

Read each current M2 from an extracted asset root. Geometry, native helmet fits,
textures, emitter flags, RGB, bones, timing keys and all other bytes are preserved.
The output is a loose payload; this script never opens a live client for writing.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

FACTORS = {"speed": 0.7, "lifespan": 0.7, "rate": 0.6, "size": 0.65, "alpha": 0.7}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def reduce(raw):
    """Return the native model with smaller, sparser, shorter-lived front flames."""
    assert raw[:4] == b"MD20" and struct.unpack_from("<I", raw, 4)[0] == 264
    count, offset = struct.unpack_from("<II", raw, 296)
    assert count == 2, "Unexpected Warhood emitter layout"
    result = bytearray(raw)
    allowed = set()
    edits = []

    def scale_values(pointer, count, fmt, factor, label):
        width = struct.calcsize("<" + fmt)
        assert pointer >= 304 and pointer + width * count <= len(raw)
        for i in range(count):
            at = pointer + i * width
            before = struct.unpack_from("<" + fmt, raw, at)
            after = [round(v * factor) if fmt == "H" else v * factor for v in before]
            struct.pack_into("<" + fmt, result, at, *after)
            allowed.update(range(at, at + width))
            edits.append({"field": label, "offset": at, "before": before, "after": after})

    for emitter in range(count):
        at = offset + emitter * 476
        assert at + 476 <= len(raw)
        texture = struct.unpack_from("<H", raw, at + 22)[0]
        texture_count, textures = struct.unpack_from("<II", raw, 80)
        assert texture < texture_count
        kind, flags, length, name_at = struct.unpack_from("<4I", raw, textures + texture * 16)
        name = raw[name_at:name_at + length].rstrip(b"\0").decode().lower()
        assert kind == 0 and name.endswith("fire_2x2_sharp_mod4x_softred_talador.blp")
        assert raw[at + 40:at + 42] == bytes([4, 1])
        assert struct.unpack_from("<3f", raw, at + 8)[0] > 0, "Unexpected front emitter position"
        for name, relative in (("speed", 52), ("lifespan", 152), ("rate", 176)):
            n, pointer = struct.unpack_from("<II", raw, at + relative + 12)
            assert n > 0 and pointer + n * 8 <= len(raw)
            for sequence in range(n):
                keys, key_pointer = struct.unpack_from("<II", raw, pointer + sequence * 8)
                scale_values(key_pointer, keys, "f", FACTORS[name], f"{emitter}.{name}.{sequence}")
        for name, relative, fmt in (("alpha", 276, "H"), ("size", 292, "2f")):
            n, pointer = struct.unpack_from("<II", raw, at + relative + 8)
            assert n > 0
            scale_values(pointer, n, fmt, FACTORS[name], f"{emitter}.{name}")
    assert len(raw) == len(result)
    changed = {i for i, (a, b) in enumerate(zip(raw, result)) if a != b}
    assert changed and changed <= allowed
    return bytes(result), {"before": digest(raw), "after": digest(result), "emitters": count,
        "changed_bytes": len(changed), "only_selected_emitter_values_changed": True,
        "geometry_uv_skin_fit_textures_bones_rgb_flags_timestamps_exact": True, "edits": edits}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    records = []
    for source in sorted((args.inputs / "Item/ObjectComponents/Head").glob("dp_siege_901127_*.m2")):
        raw, proof = reduce(source.read_bytes())
        relative = source.relative_to(args.inputs)
        target = args.output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        records.append({"member": str(relative), **proof})
    assert len(records) == 31, "Incomplete native Warhood race/sex family"
    report = {"item": 901127, "factors": FACTORS, "models": records,
        "native_validation_passed": True, "gameplay_verified": False}
    (args.output.parent / "Validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Validated {len(records)} Warhood variants; {sum(r['emitters'] for r in records)} front emitters")


if __name__ == "__main__":
    main()
