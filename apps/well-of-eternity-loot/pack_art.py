"""Keep native UVs, skins and alpha while binding isolated repainted raid textures."""

from pathlib import Path
from copy import deepcopy
import struct
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from woe_loot import ROOT, REPO, common

sys.path.insert(0, str(REPO / "apps/dark-portal-60"))
codec = common.module("woe_alpha_codec", REPO / "apps/dark-portal-60/pack_art.py")
codec.ROOT = ROOT


def repaired_binding(model, siblings, repairs):
    missing = [i for i, t in enumerate(model["textures"]) if t["type"] == 0 and not t["path"]]
    if not missing:
        return model
    assert "helm_plate_draenorhonors2_c_01_" in model["member"].lower() and missing == [0, 2]
    ref = next(m for m in siblings if m["member"].lower().endswith("_hum.m2"))

    def inner(raw):
        return raw[8 : 8 + struct.unpack_from("<I", raw, 4)[0]] if raw[:4] == b"MD21" else raw

    original = Path(model["path"]).read_bytes()
    raw = inner(original)
    reference = inner(Path(ref["path"]).read_bytes())
    assert [t["type"] for t in model["textures"]] == [t["type"] for t in ref["textures"]]
    for b in (raw, reference):
        n, o = struct.unpack_from("<II", b, 128)
        assert struct.unpack_from("<" + "H" * n, b, o) == (0, 1, 2)
    data = bytearray(raw)
    _, offset = struct.unpack_from("<II", data, 80)
    result = deepcopy(model)
    allowed = set()
    for i in missing:
        result["textures"][i] = deepcopy(ref["textures"][i])
        name = (ref["textures"][i]["path"] + "\0").encode("ascii")
        struct.pack_into("<II", data, offset + i * 16 + 8, len(name), len(data))
        data.extend(name)
        allowed.update(range(offset + i * 16 + 8, offset + i * 16 + 16))
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(raw, data)))
    final = (
        struct.pack("<4sI", b"MD21", len(data)) + data + original[8 + len(raw) :]
        if original[:4] == b"MD21"
        else bytes(data)
    )
    path = ROOT / "Art/Repaired" / Path(model["member"].replace("\\", "/")).name
    common.publisher.install_bytes(path, final)
    result["path"] = str(path)
    repairs.append(
        dict(
            source=model["member"],
            reference=ref["member"],
            empty_slots=missing,
            before_sha256=common.sha(original),
            sha256=common.sha(final),
            only_binding_offsets_changed=True,
        )
    )
    return result


def paint(sheet, tile):
    result = sheet.crop(tile["rect"]).convert("RGB")
    # Keep the native UV boundary colors, including joins between body atlas regions.
    # The artwork is never used as an alpha source.
    original = Image.open(tile["png"]).convert("RGB").resize(result.size, Image.Resampling.LANCZOS)
    mask = Image.new("L", result.size, 0)
    edge = max(4, round(min(result.size) * 0.025))
    ImageDraw.Draw(mask).rectangle((edge, edge, result.width - edge - 1, result.height - edge - 1), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(edge / 2))
    return Image.composite(result, original, mask)


def prepare():
    plan = common.load(ROOT / "Art/Plan.json")
    textures = []
    models = []
    overrides = {}
    components = {}
    bindings = {}
    repairs = []
    for family in plan["sets"]:
        sheet = Image.open(ROOT / f'Art/Generated/{family["name"]}.png').convert("RGB")
        sheet = sheet.resize(Image.open(family["reference"]).size, Image.Resampling.LANCZOS)
        tiles = {t["member"].lower(): t for t in family["tiles"]}
        stems = {}
        for part in family["body"]:
            key = (part["slot"], part["stem"])
            stems.setdefault(key, f'WOE6_{family["name"]}_{len(stems):02d}')
            suffix = Path(part["member"].replace("\\", "/")).stem[len(part["stem"]) :]
            member = part["member"].rsplit("\\", 1)[0] + "\\" + stems[key] + suffix + ".blp"
            tile = tiles[part["member"].lower()]
            t = codec.encode(paint(sheet, tile), part, member, 512)
            textures.append(t)
            components[member.lower()] = t
        for item in family["items"]:
            overrides[str(item["id"])] = {
                f"Texture[{slot}]": stems[(slot, item["display"][f"Texture[{slot}]"])]
                for slot in range(8)
                if item["display"][f"Texture[{slot}]"]
            }
        object_textures = {}
        for obj in family["objects"]:
            identity = obj["id"]
            original = obj["texture"]
            key = original["member"].lower()
            if key not in object_textures:
                member = f'Item\\ObjectComponents\\{obj["folder"]}\\WOE6_{identity}.blp'
                t = codec.encode(paint(sheet, tiles[key]), original, member, 512)
                textures.append(t)
                object_textures[key] = t
            t = object_textures[key]
            side = obj["side"]
            new_stem = f"woe6_{identity}_{side}"
            overrides[str(identity)].update(
                {
                    f"ModelName[{side}]": new_stem + ".mdx",
                    f"ModelTexture[{side}]": Path(t["member"].replace("\\", "/")).stem,
                }
            )
            for model in obj["models"]:
                model = repaired_binding(model, obj["models"], repairs)
                suffix = Path(model["member"].replace("\\", "/")).stem[len(obj["stem"]) :]
                member = f'Item\\ObjectComponents\\{obj["folder"]}\\{new_stem}{suffix}.m2'
                bindings[member.lower()] = codec.clone(model, member, t, original, models)
        print("Packaged", family["name"], flush=True)
    for w in plan["weapons"]:
        identity = w["id"]
        folder = w["folder"]
        selected = "Kagraz_Green.png" if identity == 564201 else Path(w["reference"]).name
        sheet = Image.open(ROOT / "Art/Generated" / selected).convert("RGB")
        # The image tool letterboxed the 4:1 final sheet into a 3:1 output.
        # Remove only that uniform outer padding before applying the fixed UV tile rectangles.
        if Path(w["reference"]).name == "Weapons_3.png":
            assert sheet.size == (2172, 724)
            sheet = sheet.crop((0, 89, 2172, 635))
        size = tuple(w["texture"]["size"]) if identity == 564201 else Image.open(w["reference"]).size
        sheet = sheet.resize(size, Image.Resampling.LANCZOS)
        rect = (0, 0, *size) if identity == 564201 else w["rect"]
        member = f"Item\\ObjectComponents\\{folder}\\WOE6_{identity}.blp"
        t = codec.encode(
            paint(sheet, dict(w["texture"], rect=rect)), w["texture"], member, 512 if folder == "Shield" else 1024
        )
        textures.append(t)
        new_stem = f"woe6_{identity}"
        member = f"Item\\ObjectComponents\\{folder}\\{new_stem}.m2"
        bindings[member.lower()] = codec.clone(w["model"], member, t, w["texture"], models)
        overrides[str(identity)] = {"ModelName[0]": new_stem + ".mdx", "ModelTexture[0]": f"WOE6_{identity}"}
        assert not w["display"]["ModelName[1]"], identity
    common.save(ROOT / "Art/Display_Overrides.json", overrides)
    common.save(ROOT / "Art/Components.json", components)
    common.save(ROOT / "Art/Bindings.json", bindings)
    common.save(ROOT / "Art/Proof.json", dict(textures=textures, models=models))
    common.save(ROOT / "Art/Binding_Repairs.json", repairs)
    print("Verified", len(textures), "alpha-preserving BLPs and", len(models), "native model clones", flush=True)


if __name__ == "__main__":
    prepare()
