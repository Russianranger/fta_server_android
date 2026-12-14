"""Render the exact current native character meshes with decoded staged outfit textures."""
from pathlib import Path
import importlib.util
import json
import struct
import sys
from PIL import Image, ImageDraw, ImageFont
from common import ROOT, REGIONS, Assets, table, save, decode
from author import ACTIVE

PREVIEW = Path(r"G:\WoW Stuff\Tools-master\HallowEndCostumeAuthoring\20261006_Review1\PreviewTools")
sys.path.insert(0, str(PREVIEW))
import build_preview
spec = importlib.util.spec_from_file_location("outfit_render", PREVIEW.parent / "render_review.py")
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)


def main():
    outfits = json.loads((ROOT / "Research/Druid_Outfits.json").read_text())
    gloves_only = "--gloves" in sys.argv
    if gloves_only:
        items, displays = table("Item"), table("ItemDisplayInfo")
        outfits = []
        for outfit in table("CharStartOutfit").rows.values():
            if (outfit["RaceID"], outfit["SexID"], outfit["ClassID"]) not in ((2, 0, 2), (5, 0, 2)):
                continue
            pieces = []
            for index in range(24):
                item = items.rows.get(outfit[f"ItemID[{index}]"])
                if item and item["DisplayInfoID"] in displays.rows:
                    pieces.append(dict(item=item, display=displays.rows[item["DisplayInfoID"]]))
            outfits.append(dict(outfit=outfit, pieces=pieces))
    edits = {r["id"]: r["after"] for r in json.loads((ROOT / "Display_Edits.json").read_text())}
    race_table, display_table, model_table, sections = [table(n) for n in
        ("ChrRaces", "CreatureDisplayInfo", "CreatureModelData", "CharSections")]
    assets = Assets()
    jobs = []
    try:
        for target in outfits:
            outfit = target["outfit"]
            race, sex = outfit["RaceID"], outfit["SexID"]
            name = f"{'Gloves' if gloves_only else 'Druid'}_{race}_{sex}"
            records = [r for r in sections.rows.values() if r["RaceID"] == race and r["SexID"] == sex]

            def section(kind):
                rows = [r for r in records if r["BaseSection"] == kind]
                return min(rows, key=lambda r: (r["ColorIndex"], r["VariationIndex"])) if rows else None

            body, face, hair = section(0), section(1), section(3)
            base = decode(assets.fetch(body["TextureName[0]"])).resize((1024, 1024), Image.Resampling.LANCZOS)
            base.putalpha(255)
            if face:
                for i, y, h in ((0, 768, 256), (1, 640, 128)):
                    source = face[f"TextureName[{i}]"]
                    if source:
                        layer = decode(assets.fetch(source)).resize((512, h), Image.Resampling.LANCZOS)
                        base.alpha_composite(layer, (0, y))
            di = display_table.rows[race_table.rows[race]["MaleDisplayId" if sex == 0 else "FemaleDisplayId"]]
            member = model_table.rows[di["ModelID"]]["ModelName"].replace(".mdx", ".m2").replace("/", "\\")
            blob = assets.fetch(member)
            skin_member = member[:-3] + "00.skin"
            skin = assets.fetch(skin_member)
            model_path = ROOT / "Native" / member.replace("\\", "/")
            skin_path = ROOT / "Native" / skin_member.replace("\\", "/")
            ns, os = struct.unpack_from("<II", skin, 28)
            available = {struct.unpack_from("<H", skin, os + i * 48)[0] for i in range(ns)}
            glove = next(p for p in target["pieces"] if p["item"]["InventoryType"] == 10)
            boot = next(p for p in target["pieces"] if p["item"]["InventoryType"] == 8)
            visible = {0, 702, 1702, 1301, 401 + glove["display"]["GeosetGroup[0]"],
                       501 + boot["display"]["GeosetGroup[0]"]}
            visible.add(min(g for g in available if 0 < g < 100))
            if race == 6:
                visible.update((102, 202, 302))
            if race == 5:
                visible.update((201, 302))
            visible &= available
            for version in ("Before", "After"):
                atlas = base.copy()
                for piece in target["pieces"]:
                    slot = piece["item"]["InventoryType"]
                    display = piece["display"]
                    if version == "After":
                        display = edits.get(display["ID"], display)
                    for index in ACTIVE.get(slot, ()):
                        stem = display[f"Texture[{index}]"]
                        if not stem:
                            continue
                        region = list(REGIONS)[index]
                        if version == "After" and stem.startswith("FTA_ST26_"):
                            path = ROOT / "Payload/Item/TextureComponents" / (region + "Texture") / (stem + "_M.blp")
                            image = decode(path.read_bytes())
                        else:
                            _, image = assets.component(stem, region, sex)
                        x, y, w, h = REGIONS[region]
                        atlas.alpha_composite(image.resize((w, h)), (x, y))
                path = ROOT / "Previews" / (name + "_" + version + "_Atlas.png")
                path.parent.mkdir(parents=True, exist_ok=True)
                atlas.save(path)
                textures = {}
                nt, ot = struct.unpack_from("<II", blob, 80)
                for i in range(nt):
                    kind, flags, count, offset = struct.unpack_from("<4I", blob, ot + i * 16)
                    if kind == 1:
                        textures[str(i)] = str(path)
                        continue
                    source = (body["TextureName[1]"] if kind == 8 else
                              hair["TextureName[0]"] if kind == 6 and hair else
                              blob[offset:offset + count].split(b"\0")[0].decode() if count else "")
                    if not source:
                        continue
                    image = decode(assets.fetch(source))
                    texture = ROOT / "Previews" / (name + f"_texture_{i}.png")
                    image.save(texture)
                    textures[str(i)] = str(texture)
                job = dict(name=name + "_" + version, label=f"Race {race}, sex {sex}, {version}",
                    model=str(model_path), skin=str(skin_path), textures=textures, visible_geosets=sorted(visible),
                    pose_animation_id=0, pose_time_ms=0, preview_time_ms=0)
                scene = build_preview.scene(job)
                save(ROOT / "Previews" / (job["name"] + "_Scene.json"), scene)
                sheet = Image.new("RGB", (1200, 650), "#171b22")
                draw = ImageDraw.Draw(sheet)
                font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 18)
                label = job["label"] + " | Native model and final decoded BLPs | Offline preview"
                draw.text((12, 10), label, font=font, fill="white")
                for i, angle in enumerate((0, 45, 180)):
                    sheet.paste(renderer.render(job, scene, angle, w=400, h=600), (i * 400, 40))
                sheet.save(ROOT / "Previews" / (job["name"] + ".png"))
                jobs.append(job)
                print("Rendered", job["name"], flush=True)
        prefix = "Gloves_" if gloves_only else ""
        save(ROOT / "Previews" / (prefix + "Jobs.json"), jobs)
        save(ROOT / "Research" / (prefix + "Preview_Sources.json"), assets.sources)
    finally:
        assets.close()


if __name__ == "__main__":
    main()
