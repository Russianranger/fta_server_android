"""Review complete equipment on native character UVs and attachment transforms."""

from pathlib import Path
import struct
import sys
from woe_loot import common, ROOT, REPO

NATIVE = Path(r"G:\WoW Stuff\Tools-master\DK_Tier4_Authoring_20261007")
sys.path.insert(0, str(NATIVE / "PreviewTools"))
geometry = common.module("vanguard_geometry", Path(r"G:\WoW Stuff\Tools-master\DruidTextureSeamRepair\native_io.py"))
import native_io

native_io.mesh_data, native_io.arr = geometry.mesh_data, geometry.arr
import build_preview
from build_preview import cached_scene, export_scenes
from render_review import render, BG
from PIL import Image, ImageDraw, ImageFont
import numpy as np

native_parameters = build_preview.parameters


def mesh_data(model, skin):
    raw = Path(model).read_bytes()
    s = Path(skin).read_bytes()
    b = raw[8 : 8 + struct.unpack_from("<I", raw, 4)[0]] if raw[:4] == b"MD21" else raw
    assert b[:4] == b"MD20" and struct.unpack_from("<I", b, 4)[0] in (264, 272, 274) and s[:4] == b"SKIN"
    nv, ov = struct.unpack_from("<II", b, 60)
    assert ov + nv * 48 <= len(b)
    pos = np.array([struct.unpack_from("<3f", b, ov + i * 48) for i in range(nv)])
    norm = np.array([struct.unpack_from("<3f", b, ov + i * 48 + 20) for i in range(nv)])
    uv = np.array([struct.unpack_from("<2f", b, ov + i * 48 + 32) for i in range(nv)])
    ni, oi, nt, ot = struct.unpack_from("<4I", s, 4)
    ns, os = struct.unpack_from("<II", s, 28)
    nb, ob = struct.unpack_from("<II", s, 36)
    ids = np.frombuffer(s, dtype="<u2", count=ni, offset=oi)
    tris = ids[np.frombuffer(s, dtype="<u2", count=nt, offset=ot)].reshape(-1, 3)
    subs = [list(struct.unpack_from("<10H7f", s, os + i * 48)) for i in range(ns)]
    batches = [list(struct.unpack_from("<12H", s, ob + i * 24)) for i in range(nb)]
    nm, om = struct.unpack_from("<II", b, 112)
    materials = [struct.unpack_from("<HH", b, om + i * 4) for i in range(nm)]
    nl, ol = struct.unpack_from("<II", b, 128)
    lookup = list(struct.unpack_from("<" + "H" * nl, b, ol))
    return b, s, pos, norm, uv, tris, subs, batches, materials, lookup


build_preview.mesh_data = mesh_data


def bounded_parameters(data, batch, time_ms=0):
    count, _ = struct.unpack_from("<II", data, 96)
    n, o = struct.unpack_from("<II", data, 152)
    preview = bytearray(data)
    for i in range(n):
        value = struct.unpack_from("<h", preview, o + i * 2)[0]
        if value >= count:
            struct.pack_into("<h", preview, o + i * 2, -1)
    return native_parameters(preview, batch, time_ms)


build_preview.parameters = bounded_parameters
REGIONS = {
    "ArmUpper": (0, 0, 256, 128),
    "ArmLower": (0, 128, 256, 128),
    "Hand": (0, 256, 256, 64),
    "TorsoUpper": (256, 0, 256, 128),
    "TorsoLower": (256, 128, 256, 64),
    "LegUpper": (256, 192, 256, 128),
    "LegLower": (256, 320, 256, 128),
    "Foot": (256, 448, 256, 64),
}
SLOTS = ["Head", "Shoulders", "Chest", "Wrists", "Hands", "Waist", "Legs", "Feet"]


def geosets(c, rows, robe, visibility):
    selected = {0, 1302 if robe else 1301, 201 if c["sex"] == 0 else 202, 702, 1702, c["hair_geoset"]}
    selected.add(401 + rows["Hands"]["GeosetGroup[0]"])
    selected.add(501 + rows["Feet"]["GeosetGroup[0]"])
    selected.add(1101 + rows["Legs"]["GeosetGroup[0]"])
    selected.add(901 + rows["Legs"]["GeosetGroup[1]"])
    if rows["Hands"]["GeosetGroup[0]"] == 0:
        selected.add(801 + rows["Chest"]["GeosetGroup[0]"])
    selected.add(1801 + rows["Waist"]["GeosetGroup[0]"])
    v = visibility[rows["Head"][f'HelmetGeosetVis[{c["sex"]}]']]
    bit = 1 << c["race"]
    if v["HideGeoset[0]"] & bit:
        selected = {g for g in selected if g == 0 or g >= 100}
        selected.add(1)
    for i, group in [(1, 100), (2, 200), (3, 300), (4, 700)]:
        if v[f"HideGeoset[{i}]"] & bit:
            selected = {g for g in selected if not group <= g < group + 100}
    if robe:
        selected = {g for g in selected if not 900 <= g < 1000 and not 500 < g < 600}
        selected.add(501)
    return sorted(selected & set(c["geosets"]))


def child(binding, name):
    count = struct.unpack_from("<I", Path(binding["skin"]).read_bytes(), 28)[0]
    result = dict(binding, name=name, visible_sections=list(range(count)))
    raw = Path(binding["model"]).read_bytes()
    raw = raw[8 : 8 + struct.unpack_from("<I", raw, 4)[0]] if raw[:4] == b"MD21" else raw
    count, offset = struct.unpack_from("<II", raw, 28)
    embedded = [
        struct.unpack_from("<HH", raw, offset + i * 64)
        for i in range(count)
        if struct.unpack_from("<I", raw, offset + i * 64 + 12)[0] & 32
    ]
    if embedded:
        result["pose_animation_id"], result["pose_variation"] = embedded[0]
        result["pose_time_ms"] = 0
    return result


def prepare():
    characters = common.load(NATIVE / "Visuals/Native_Character_Contract.json")
    plans = common.load(ROOT / "Art/Plan.json")["sets"]
    rows = common.load(ROOT / "Owned_DBC_Rows.json")["ItemDisplayInfo"]
    overrides = common.load(ROOT / "Art/Display_Overrides.json")
    displays = {r["ID"]: dict(r, **overrides.get(str(r["ID"]), {})) for r in rows}
    components = common.load(ROOT / "Art/Components.json")
    bindings = common.load(ROOT / "Art/Bindings.json")
    visibility = common.DBC(
        "HelmetGeosetVisData", (common.SERVERS["dinklepack"] / "Data/dbc/HelmetGeosetVisData.dbc").read_bytes()
    ).rows
    out = ROOT / "Art/SetReview"
    out.mkdir(parents=True, exist_ok=True)
    cache = {}
    scenes = []
    jobs = []
    proof = []
    font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 18)
    for family in plans:
        rows = {slot: displays[identity] for slot, identity in zip(SLOTS, family["ids"])}
        for c in characters["models"]:
            assert common.digest(c["model"]) == c["source"]["sha256"]
            name = family["name"] + "_" + c["label"].lower()
            suffix = "m" if c["sex"] == 0 else "f"
            atlas = Image.open(c["base_atlas"]).convert("RGBA")
            layers = []
            for slot in ["Legs", "Feet", "Chest", "Waist", "Wrists", "Hands"]:
                for i, (region, (x, y, w, h)) in enumerate(REGIONS.items()):
                    stem = rows[slot][f"Texture[{i}]"]
                    if not stem:
                        continue
                    candidates = [
                        f"item\\texturecomponents\\{region}texture\\{stem}_{sex}.blp".lower() for sex in (suffix, "u")
                    ]
                    key = next((k for k in candidates if k in components), None)
                    assert key, candidates
                    pic = Image.open(components[key]["png"]).convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
                    atlas.alpha_composite(pic, (x, y))
                    layers.append(components[key]["member"])
            atlasfile = out / (name + "_atlas.png")
            atlas.save(atlasfile)
            textures = dict(c["textures"])
            raw = Path(c["model"]).read_bytes()
            nt, ot = struct.unpack_from("<II", raw, 80)
            for i in range(nt):
                if struct.unpack_from("<I", raw, ot + i * 16)[0] == 1:
                    textures[str(i)] = str(atlasfile)
            job = dict(
                name=name,
                label=family["name"] + " / " + c["label"] + " / complete eight-piece set",
                variant=family["name"].lower(),
                model=c["model"],
                skin=c["skin"],
                textures=textures,
                visible_geosets=geosets(c, rows, family["name"] == "Highborne", visibility),
                pose_animation_id=0,
                pose_variation=0,
                pose_time_ms=0,
                preview_time_ms=0,
                attachments=[],
            )
            helm = (
                "Item\\ObjectComponents\\Head\\" + Path(rows["Head"]["ModelName[0]"]).stem + "_" + c["suffix"] + ".m2"
            )
            job["attachments"].append(
                dict(id=11, slot="Head", optional_equipment=True, job=child(bindings[helm.lower()], name + "_head"))
            )
            for side, anchor in [(0, 6), (1, 5)]:
                member = (
                    "Item\\ObjectComponents\\Shoulder\\" + Path(rows["Shoulders"][f"ModelName[{side}]"]).stem + ".m2"
                )
                job["attachments"].append(
                    dict(
                        id=anchor,
                        slot="Shoulders",
                        optional_equipment=True,
                        job=child(bindings[member.lower()], name + "_shoulder" + str(side)),
                    )
                )
            member = "Item\\ObjectComponents\\Waist\\" + Path(rows["Waist"]["ModelName[0]"]).stem + ".m2"
            job["attachments"].append(
                dict(id=53, slot="Waist", optional_equipment=True, job=child(bindings[member.lower()], name + "_waist"))
            )
            scene = cached_scene(job, cache)
            scenes.append(scene)
            jobs.append(job)
            sheet = Image.new("RGB", (1200, 810), BG)
            draw = ImageDraw.Draw(sheet)
            draw.text((15, 10), job["label"], font=font, fill="#dbecbc")
            for i, angle in enumerate([0, 45, 180]):
                sheet.paste(render(job, scene, angle, 400, 760), (400 * i, 45))
            sheet.save(out / (name + ".jpg"), quality=94)
            proof.append(
                dict(
                    name=name,
                    layers=layers,
                    geosets=job["visible_geosets"],
                    native_attachments=scene.get("attachment_transforms"),
                    sheet=str(out / (name + ".jpg")),
                )
            )
            print("Rendered", name, flush=True)
    weapon_items = common.load(ROOT / "Art/Plan.json")["weapons"]
    weapon_sheet = Image.new("RGB", (1760, ((len(weapon_items) + 3) // 4) * 320), BG)
    item_records = common.load(ROOT / "Items.json") + common.load(ROOT / "Extra_Items.json")
    for i, item in enumerate(weapon_items):
        member = f'Item\\ObjectComponents\\{item["folder"]}\\woe6_{item["id"]}.m2'
        item["name"] = next(
            r["item"]["name"] for r in item_records if r["item"]["entry"] == item["id"]
        )
        job = child(bindings[member.lower()], "weapon_" + str(item["id"]))
        job["label"] = item["name"]
        job["variant"] = "weapons"
        scene = cached_scene(job, cache)
        scenes.append(scene)
        jobs.append(job)
        cell = Image.new("RGB", (440, 320), BG)
        draw = ImageDraw.Draw(cell)
        draw.text((5, 5), item["name"], font=font, fill="#dbecbc")
        for n, angle in enumerate([45, 135]):
            cell.paste(render(job, scene, angle, 220, 290), (220 * n, 30))
        weapon_sheet.paste(cell, (i % 4 * 440, i // 4 * 320))
        print("Rendered weapon", item["id"], flush=True)
    weapon_sheet.save(out / "Weapons.jpg", quality=94)
    export_scenes(scenes, cache, ROOT / "Native_3D_Review")
    viewer = common.module("woe_viewer_fix", REPO / "apps/dark-portal-60/viewer_fix.py")
    viewer.apply(ROOT / "Native_3D_Review")
    for filename in ("Race_3D_Preview.html", "Race_3D_Preview_Standalone.html"):
        page = ROOT / "Native_3D_Review" / filename
        text = page.read_text(encoding="utf-8").replace("Dark Portal Vanguard", "Well of Eternity")
        for old, new in [
            ("riftbinder", "highborne"),
            ("Riftbinder", "Last Highborne"),
            ("ashtrail", "shadowwalker"),
            ("Ashtrail", "Shadowwalker"),
            ("gatewatch", "moonward"),
            ("Gatewatch", "Elune's Vigil"),
            ("firststand", "unbowed"),
            ("Firststand", "Unbowed"),
        ]:
            text = text.replace(old, new)
        text = text.replace('<option value="cloaks">Cloaks</option>', "")
        page.write_text(text, encoding="utf-8")
    common.save(ROOT / "Art/Preview_Jobs.json", jobs)
    common.save(ROOT / "Art/Preview_Proof.json", proof)


if __name__ == "__main__":
    prepare()
