"""Adopt generated paint without changing native UVs, alpha masks, or material/animation semantics."""
import argparse
import io
from pathlib import Path
import shutil
import struct
import sys

import numpy as np
from PIL import Image

import batch as b

sys.path.insert(0, r"G:\WoW Stuff\WotLK_PNG_to_BLP_DXT5_Converter")
from png_to_wotlk_blp_fixed_v6_exe_ready import build_blp2_paletted


def decode(raw):
    image = Image.open(io.BytesIO(raw)).convert("RGBA")
    if raw[8:10] == bytes((1, 8)):
        at = struct.unpack_from("<I", raw, 20)[0]
        count = image.width * image.height
        image.putalpha(Image.frombytes("L", image.size, raw[at + count:at + count * 2]))
    return image


def blp(image):
    """Proven native paletted BLP2 with a complete mip chain and lossless per-pixel alpha."""
    image = image.convert("RGBA")
    width, height = image.size
    assert max(image.size) <= 1024 and all(v > 0 and not v & (v - 1) for v in image.size)
    levels = []
    while True:
        levels.append(image)
        if image.size == (1, 1):
            break
        image = image.resize((max(1, image.width // 2), max(1, image.height // 2)), Image.Resampling.LANCZOS)
    raw = build_blp2_paletted(levels, 8)
    for i, level in enumerate(levels):
        at = struct.unpack_from("<I", raw, 20 + i * 4)[0]
        count = level.width * level.height
        assert raw[at + count:at + count * 2] == level.getchannel("A").tobytes()
    error = np.abs(np.asarray(decode(raw).convert("RGB"), dtype=float) -
                   np.asarray(levels[0].convert("RGB"), dtype=float)).mean()
    assert error < 12, ("Unexpected palette degradation", error)
    return raw


def adopt():
    rows = b.s.load(b.ROOT / "Artwork/Manifest.json")
    for row in rows:
        folder = "GeneratedTextures" if row["kind"] == "texture" else "GeneratedIcons"
        target = b.ROOT / "Artwork" / folder / (str(row["entry"]) + ".png")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(row["path"], target)


def textures():
    adopt()
    report = b.s.load(b.ROOT / "Reports/Assets.json")
    prior_path = b.ROOT / "Reports/Texture_Refresh.json"
    prior = {r["entry"]: r for r in b.s.load(prior_path)["completed"]} if prior_path.exists() else {}
    completed = []
    for model in report["models"]:
        generated = b.ROOT / "Artwork/GeneratedTextures" / (str(model["entry"]) + ".png")
        if not generated.exists():
            continue
        target = Path(model["textures"][model["primary_texture"]])
        generated_sha = b.s.digest(generated)
        if model["entry"] in prior and prior[model["entry"]].get("generated_sha256") == generated_sha:
            assert b.s.digest(target) == prior[model["entry"]]["sha256"]
            completed.append(prior[model["entry"]])
            continue
        source = b.ROOT / "Original/Assets" / model["key"] / f"texture{model['primary_texture']:02}.blp"
        with Image.open(generated) as image:
            original, image = decode(source.read_bytes()), image.convert("RGB")
            original_ratio = original.width / original.height
            if abs(image.width / image.height / original_ratio - 1) > 0.1:
                # Some very wide atlases are returned with black letterboxing; remove only that border.
                pixels = np.asarray(image)
                occupied = np.max(pixels, axis=2) > 18
                ys = np.flatnonzero(np.mean(occupied, axis=1) > 0.05)
                xs = np.flatnonzero(np.mean(occupied, axis=0) > 0.05)
                assert len(xs) and len(ys)
                image = image.crop((int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1))
            size = tuple(round(v * 1024 / max(original.size)) for v in original.size)
            assert all(v and not v & (v - 1) for v in size)
            image = image.resize(size, Image.Resampling.LANCZOS).convert("RGBA")
            alpha = original.getchannel("A").resize(size, Image.Resampling.LANCZOS)
            image.putalpha(alpha)
            assert image.getchannel("A").tobytes() == alpha.tobytes()
            b.s.publisher.install_bytes(target, blp(image))
            preview = b.ROOT / "Artwork/FinalTextures" / (str(model["entry"]) + ".png")
            preview.parent.mkdir(parents=True, exist_ok=True)
            decode(target.read_bytes()).save(preview)
            completed.append(dict(entry=model["entry"], size=size, sha256=b.s.digest(target),
                                  generated_sha256=generated_sha, source_alpha_preserved=True,
                                  native_uvs_preserved=True))
    previews = b.ROOT / "Previews/Textures"
    previews.mkdir(parents=True, exist_ok=True)
    for path in {path for model in report["models"] for path in model["textures"]}:
        decode(Path(path).read_bytes()).save(previews / Path(path).with_suffix(".png").name)
    refreshed = {row["entry"]: row for row in completed}
    texture_metadata = {row["member"]: row for row in report["textures"]}
    for model in report["models"]:
        if model["entry"] not in refreshed:
            continue
        path = Path(model["textures"][model["primary_texture"]])
        member = path.relative_to(b.ROOT / "Payload/Client").as_posix()
        texture_metadata[member].update(b.assets.inspect_blp(path.read_bytes()))
        texture_metadata[member].update(sha256=b.s.digest(path), painted_pixels_and_alpha_exact=False,
                                        generated_paint=True, source_alpha_preserved=True)
    b.s.save(b.ROOT / "Reports/Assets.json", report)
    b.s.save(b.ROOT / "Reports/Texture_Refresh.json", dict(completed=completed, count=len(completed),
        method="Built-in image generation, native UV layout, original alpha masks and native paletted BLP2 mipmaps"))
    print("Refreshed textures:", len(completed), "/ 25")


def item_models():
    data = b.s.load(b.ROOT / "Reports/Data.json")
    report = b.s.load(b.ROOT / "Reports/Assets.json")
    registry = report["fdids"]
    additions = b.s.load(b.ROOT / "Payload/DBC_Additions.json")
    item_prefix = "Item/ObjectComponents/Weapon/WDWeapons20261014/"
    files = []

    def write(member, raw):
        target = b.ROOT / "Payload/Client" / member
        b.s.publisher.install_bytes(target, raw)
        if member not in registry:
            registry[member] = 1991140000 + len(registry)
        files.append(dict(member=member.replace("/", "\\"), path=str(target), sha256=b.s.sha(raw)))
        return target

    for model, obj, appearance in zip(report["models"], data["objects"], additions["ItemDisplayInfo"]):
        private = Path(model["model"]).read_bytes()
        original = (b.ROOT / "Original/Assets" / model["key"] / "source.m2").read_bytes()
        body, baseline = b.inner(private), b.inner(original)
        # Bind-space anchors must follow the scenery translation just as the mesh and bone pivots do.
        anchors = ((240, 40, 8), (256, 36, 12), (296, 476, 8))
        for location, stride, extra in anchors:
            count, start = struct.unpack_from("<2I", baseline, location)
            if location == 296 and count:
                assert model["source_version"] == 264, "Review any new modern particle layout explicitly"
            for i in range(count):
                at = start + i * stride + extra
                point = struct.unpack_from("<3f", baseline, at)
                assert all(np.isfinite(v) for v in point)
                struct.pack_into("<3f", body, at, *(v + t for v, t in zip(point, model["geometry_translation"])))
        scenery = bytes(body)
        if private[:4] == b"MD21":
            scenery = struct.pack("<4sI", b"MD21", len(body)) + scenery + private[8 + len(body):]
        scenery = b.selection_bounds(scenery, original, model["geometry_translation"])
        b.s.publisher.install_bytes(model["model"], scenery)
        model["scenery_effect_anchors_translated"] = True
        positions = ((60, 48, 12, 0), (224, 12, 12, 0), (44, 88, 12, 76))
        positions += tuple((location, stride, 12, extra) for location, stride, extra in anchors)
        for location, stride, size, extra in positions:
            count, start = struct.unpack_from("<2I", baseline, location)
            for i in range(count):
                at = start + i * stride + extra
                body[at:at + size] = baseline[at:at + size]
        native = bytes(body)
        if private[:4] == b"MD21":
            native = struct.pack("<4sI", b"MD21", len(body)) + native + private[8 + len(body):]
        native = b.selection_bounds(native, original)
        member = item_prefix + model["key"] + ".m2"
        path = write(member, native)
        for source in model["skins"]:
            source = Path(source)
            write(item_prefix + source.name, source.read_bytes())
        appearance["ModelName[0]"] = "WDWeapons20261014\\" + model["key"] + ".m2"
        appearance["ModelName[1]"] = ""
        appearance["ModelTexture[0]"] = ""
        appearance["ModelTexture[1]"] = ""
        appearance["InventoryIcon[0]"] = "INV_" + model["key"]
        if "InventoryIcon[1]" in appearance:
            appearance["InventoryIcon[1]"] = ""
        model["item_model"] = str(path)
        original_vertices = struct.unpack_from("<2I", baseline, 60)
        count, start = original_vertices
        after = b.inner(native)
        assert after[start:start + count * 48] == baseline[start:start + count * 48]
        obj["reward"]["icon"] = appearance["InventoryIcon[0]"]
    b.s.save(b.ROOT / "Reports/Assets.json", report)
    b.s.save(b.ROOT / "Reports/Item_Models.json", files)
    b.s.save(b.ROOT / "Reports/Data.json", data)
    b.s.save(b.ROOT / "Payload/DBC_Additions.json", additions)
    print("Prepared 25 private equipped models with original grip pivots and exact vertices/UVs.")


def icons():
    adopt()
    rows = []
    report = b.s.load(b.ROOT / "Reports/Assets.json")
    for model in report["models"]:
        source = b.ROOT / "Artwork/GeneratedIcons" / (str(model["entry"]) + ".png")
        assert source.exists(), source
        with Image.open(source) as original:
            image = original.convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
            image.putalpha(255)
            member = "Interface/Icons/INV_" + model["key"] + ".blp"
            target = b.ROOT / "Payload/Client" / member
            b.s.publisher.install_bytes(target, blp(image))
            rows.append(dict(entry=model["entry"], member=member, path=str(target), sha256=b.s.digest(target)))
            if member not in report["fdids"]:
                report["fdids"][member] = 1991140000 + len(report["fdids"])
    b.s.save(b.ROOT / "Reports/Icons.json", rows)
    b.s.save(b.ROOT / "Reports/Assets.json", report)
    print("Prepared 25 unique, native-size item icons with full mipmaps.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("textures", "models", "icons"))
    {"textures": textures, "models": item_models, "icons": icons}[parser.parse_args().action]()
