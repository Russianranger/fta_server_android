#!/usr/bin/env python3
"""Package three atlas skins on the accepted native glider, without changing its UVs or animation.

Requires Pillow and warcraft-rs. Inputs are extracted from the current installed patch-ZB.
Artwork is supplied separately; this tool only resizes, restores native alpha and packages it.
"""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import struct
import subprocess

from PIL import Image


def sha(data):
    return hashlib.sha256(data).hexdigest()


def mip(raw, level):
    selected = bytearray(raw)
    width, height = struct.unpack_from("<2I", selected, 12)
    struct.pack_into("<2I", selected, 12, max(1, width >> level), max(1, height >> level))
    for start in (20, 84):
        struct.pack_into("<I", selected, start, struct.unpack_from("<I", selected, start + level * 4)[0])
    return Image.open(BytesIO(selected)).convert("RGBA")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-dir", required=True, type=Path)
    parser.add_argument("--art-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--converter", required=True, type=Path)
    parser.add_argument("--icon-dir", type=Path, help="Optional native-model 64px render directory")
    parser.add_argument("--contract", type=Path, default=Path(__file__).parents[1] / "data/variant-contract.json")
    parser.add_argument("--beginner", action="store_true", help="Package only the consumable beginner glider")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    contract = json.loads(args.contract.read_text(encoding="utf-8"))
    original_model = (args.original_dir / "DinkleGlider.m2").read_bytes()
    original_texture = (args.original_dir / "Glider.blp").read_bytes()
    assert original_model[:8] == b"MD20\x08\x01\x00\x00", "Native MD20/v264 required"
    count, descriptor = struct.unpack_from("<II", original_model, 80)
    assert count == 1 and struct.unpack_from("<I", original_model, descriptor)[0] == 0
    assert original_texture[:4] == b"BLP2" and original_texture[8:11] == bytes([2, 8, 7])
    native = Image.open(BytesIO(original_texture)).convert("RGBA")
    records = []
    variants = [contract["beginner"]] if args.beginner else contract["variants"]
    for variant in variants:
        suffix = Path(variant["texture_path"].replace("\\", "/")).stem.removeprefix("Glider")
        source_art = args.art_dir / (suffix + ".png")
        rgb = Image.open(source_art).convert("RGB").resize(native.size, Image.Resampling.LANCZOS)
        prepared = rgb.convert("RGBA")
        prepared.putalpha(native.getchannel("A"))
        png = args.output / "PreparedPNG" / (suffix + ".png")
        png.parent.mkdir(parents=True, exist_ok=True)
        prepared.save(png)
        model_path = args.output / "client-assets" / variant["model_path"].replace("\\", "/")
        model_path.parent.mkdir(parents=True, exist_ok=True)
        clone = bytearray(original_model)
        clone.extend(bytes((-len(clone)) % 4))
        name_offset = len(clone)
        name = variant["texture_path"].encode("ascii") + b"\0"
        clone.extend(name)
        struct.pack_into("<II", clone, descriptor + 8, len(name), name_offset)
        assert all(a == b or descriptor + 8 <= i < descriptor + 16
                   for i, (a, b) in enumerate(zip(original_model, clone)))
        model_path.write_bytes(clone)
        for lod in range(3):
            source = args.original_dir / ("DinkleGlider%02d.skin" % lod)
            target = model_path.with_name(model_path.stem + "%02d.skin" % lod)
            shutil.copyfile(source, target)
            assert target.read_bytes() == source.read_bytes()
        texture_path = args.output / "client-assets" / variant["texture_path"].replace("\\", "/")
        result = subprocess.run([str(args.converter), "blp", "convert", str(png), str(texture_path),
                                 "--blp-version", "blp2", "--blp-format", "dxt5", "--alpha-bits", "8",
                                 "--dxt-compression", "finest"], capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        texture = bytearray(texture_path.read_bytes())
        assert texture[8:11] == original_texture[8:11]
        levels = []
        for level in range(16):
            old_offset = struct.unpack_from("<I", original_texture, 20 + level * 4)[0]
            old_size = struct.unpack_from("<I", original_texture, 84 + level * 4)[0]
            if not old_size:
                break
            new_offset = struct.unpack_from("<I", texture, 20 + level * 4)[0]
            new_size = struct.unpack_from("<I", texture, 84 + level * 4)[0]
            assert new_size == old_size, "Native mip chain required"
            for block in range(0, old_size, 16):
                texture[new_offset + block:new_offset + block + 8] = \
                    original_texture[old_offset + block:old_offset + block + 8]
            assert mip(texture, level).getchannel("A").tobytes() == \
                mip(original_texture, level).getchannel("A").tobytes()
            levels.append(level)
        texture_path.write_bytes(texture)
        result = subprocess.run([str(args.converter), "blp", "validate", str(texture_path)],
                                capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        Image.open(texture_path).convert("RGBA").save(png.with_name(suffix + "_decoded.png"))
        if args.icon_dir:
            icon_source = args.icon_dir / (suffix + "_icon.png")
            assert Image.open(icon_source).size == (64, 64), "Native 64px icon required"
            icon_path = args.output / "client-assets" / (variant["icon_stem"].replace("\\", "/") + ".blp")
            icon_path.parent.mkdir(parents=True, exist_ok=True)
            result = subprocess.run([str(args.converter), "blp", "convert", str(icon_source), str(icon_path),
                                     "--blp-version", "blp2", "--blp-format", "dxt5", "--alpha-bits", "8",
                                     "--dxt-compression", "finest"], capture_output=True, text=True)
            assert result.returncode == 0, result.stdout + result.stderr
            result = subprocess.run([str(args.converter), "blp", "validate", str(icon_path)],
                                    capture_output=True, text=True)
            assert result.returncode == 0, result.stdout + result.stderr
        records.append({"name": variant["name"], "model": str(model_path), "model_sha256": sha(clone),
                        "texture": str(texture_path), "texture_sha256": sha(texture),
                        "artwork_sha256": sha(source_art.read_bytes()), "dimensions": list(native.size),
                        "native_uv_geometry_and_animation_bytes_preserved": True,
                        "all_three_native_skins_preserved": True, "native_alpha_preserved_mips": levels})
    manifest = {"original_model_sha256": sha(original_model), "original_texture_sha256": sha(original_texture),
                "variants": records, "rendered_client_test": "pending"}
    (args.output / "asset-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
