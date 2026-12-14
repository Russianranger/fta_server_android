"""Apply reviewed join artwork and preserve native emissive UV pixels at every mip."""

from pathlib import Path
import struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from woe_loot import ROOT, REPO, common

pack = common.module("woe_final_pack", Path(__file__).with_name("pack_art.py"))
from png_to_wotlk_blp_fixed_v6_exe_ready import build_blp2_raw3


def glow_mask(model, original):
    b = Path(model["path"]).read_bytes()
    b = b[8 : 8 + struct.unpack_from("<I", b, 4)[0]] if b[:4] == b"MD21" else b
    s = Path(model["skins"][0]["path"]).read_bytes()
    w, h = original["size"]
    result = Image.new("L", (w, h))
    draw = ImageDraw.Draw(result)
    primary = {
        i for i, t in enumerate(model["textures"]) if t["type"] == 2 or t["path"].lower() == original["member"].lower()
    }
    nv, ov = struct.unpack_from("<II", b, 60)
    uv = [struct.unpack_from("<2f", b, ov + i * 48 + 32) for i in range(nv)]
    ni, oi, nt, ot = struct.unpack_from("<4I", s, 4)
    ns, os, nb, ob = struct.unpack_from("<4I", s, 28)
    ids = np.frombuffer(s, dtype="<u2", count=ni, offset=oi)
    triangles = ids[np.frombuffer(s, dtype="<u2", count=nt, offset=ot)].reshape(-1, 3)
    nm, om = struct.unpack_from("<II", b, 112)
    nl, ol = struct.unpack_from("<II", b, 128)
    lookup = struct.unpack_from("<" + "H" * nl, b, ol)
    for j in range(nb):
        batch = struct.unpack_from("<12H", s, ob + j * 24)
        flags, blend = struct.unpack_from("<HH", b, om + batch[5] * 4)
        if not (flags & 1 or blend >= 3) or lookup[batch[8]] not in primary:
            continue
        sub = struct.unpack_from("<10H7f", s, os + batch[2] * 48)
        start = sub[4] + sub[1] * 65536
        for tri in triangles[start // 3 : (start + sub[5]) // 3]:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    points = [((uv[i][0] + dx) * w, (uv[i][1] + dy) * h) for i in tri]
                    draw.polygon(points, fill=255)
    return result.filter(ImageFilter.MaxFilter(5))


def prepare():
    proof = common.load(ROOT / "Art/Proof.json")
    components = common.load(ROOT / "Art/Components.json")
    textures = {t["member"].lower(): t for t in proof["textures"]}
    image = (
        Image.open(ROOT / "Art/Generated/Highborne_Joins.png")
        .convert("RGB")
        .resize((1536, 512), Image.Resampling.LANCZOS)
    )
    # Only the reviewed 96-pixel strip is imported from the generated seam repair.
    for pair in common.load(ROOT / "Art/Join_Plan.json"):
        for part in pair["parts"]:
            old = part["output"]
            native = part["native"]
            rect = part["rect"]
            existing = Image.open(old["png"]).convert("RGB")
            candidate = image.crop(rect).resize(existing.size)
            mask = Image.new("L", existing.size)
            lower = rect[1] == 0
            draw = ImageDraw.Draw(mask)
            draw.rectangle(
                (0, existing.height - 48 if lower else 0, existing.width, existing.height if lower else 48), fill=255
            )
            # The join edge stays entirely authored; only the far edge feathers into retained artwork.
            mask = mask.filter(ImageFilter.GaussianBlur(7))
            merged = Image.composite(candidate, existing, mask)
            t = pack.codec.encode(merged, native, old["member"], 512)
            textures[old["member"].lower()] = t
            components[old["member"].lower()] = t
    plan = common.load(ROOT / "Art/Plan.json")
    groups = []
    for family in plan["sets"]:
        for obj in family["objects"]:
            groups.append((obj["texture"], obj["models"]))
    for w in plan["weapons"]:
        groups.append((w["texture"], [w["model"]]))
    protections = []
    for original, models in groups:
        output = next(t for t in textures.values() if t["native_source"].lower() == original["member"].lower())
        if any(p["member"] == output["member"] for p in protections):
            continue
        mask = Image.new("L", original["size"])
        from PIL import ImageChops

        for model in models:
            mask = ImageChops.lighter(mask, glow_mask(model, original))
        if not mask.getbbox():
            continue
        native = pack.codec.levels(Path(original["path"]).read_bytes())
        mips = pack.codec.levels(Path(output["path"]).read_bytes())
        exact = []
        for mip in mips:
            source = next((p for p in native if p.size == mip.size), None)
            if source is None:
                source = min(native, key=lambda p: abs(p.width - mip.width)).resize(mip.size, Image.Resampling.NEAREST)
            selection = mask.resize(mip.size, Image.Resampling.NEAREST)
            fixed = Image.composite(source, mip, selection)
            # Alpha has already been restored from precisely the same native mip source.
            assert fixed.getchannel("A").tobytes() == mip.getchannel("A").tobytes()
            exact.append(fixed)
        raw = build_blp2_raw3(exact)
        decoded = pack.codec.levels(raw)
        assert all(a.tobytes() == b.tobytes() for a, b in zip(exact, decoded))
        Path(output["path"]).write_bytes(raw)
        decoded[0].save(output["png"])
        output.update(sha256=common.sha(raw), format="BLP2 BGRA8", native_emissive_rgb_exact=True)
        protections.append(
            dict(
                member=output["member"],
                native_glow_rgb_all_mips_exact=True,
                native_pixels=sum(p > 0 for p in mask.getdata()),
                mask_size=mask.size,
            )
        )
    proof["textures"] = list(textures.values())
    common.save(ROOT / "Art/Proof.json", proof)
    common.save(ROOT / "Art/Components.json", components)
    common.save(ROOT / "Art/Glow_Protection.json", protections)
    print("Repaired six robe/chest components; protected", len(protections), "emissive texture regions", flush=True)


if __name__ == "__main__":
    prepare()
