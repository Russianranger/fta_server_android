"""Render the actual private M2/SKIN assets, native poses and decoded alpha-bearing BLPs."""
from pathlib import Path
import argparse
import base64
import hashlib
import importlib.util
import json
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"G:\WoW Stuff\Tools-master\DK_Tier6_Gravebound_20261009")
PREVIOUS = ROOT.parent / "DK_Tier5_Necrotic_Boneplate_20261007"
sys.path.insert(0, str(PREVIOUS / "PreviewTools"))
import build_preview
from render_review import render, BG

adapter_path = ROOT.parent / "HallowEndCostumeAuthoring/20261006_Review1/Research/Revision8_Pirate_Collection/native_preview_adapter.py"
spec = importlib.util.spec_from_file_location("dk6_native_adapter", adapter_path)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
adapter.install(build_preview)

REGIONS = {"ArmUpper": (0, 0, 256, 128), "ArmLower": (0, 128, 256, 128),
           "Hand": (0, 256, 256, 64), "TorsoUpper": (256, 0, 256, 128),
           "TorsoLower": (256, 128, 256, 64), "LegUpper": (256, 192, 256, 128),
           "LegLower": (256, 320, 256, 128), "Foot": (256, 448, 256, 64)}
SLOTS = ("Helm", "Shoulders", "Chest", "Gloves", "Legs", "Bracers", "Belt", "Boots")
NAMES = {"Blood": "Crimson Revenant", "Frost": "Hoarfrost Reaper", "Unholy": "Viridian Harbinger"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--theme")
    ap.add_argument("--race", choices=("be", "br"))
    args = ap.parse_args()
    char = json.loads((PREVIOUS / "Visuals/Native_Character_Contract.json").read_text())
    vis = json.loads((ROOT / "DBCs/Helmet_Visibility.json").read_text())
    textures = json.loads((ROOT / "Visuals/Texture_Contract.json").read_text())
    models = json.loads((ROOT / "Visuals/Model_Contract.json").read_text())["models"]
    displays = {r["ID"]: r for r in json.loads((ROOT / "DBCs/Owned_Rows.json").read_text())["ItemDisplayInfo"]}
    assets = {a["member"].lower(): a for a in textures["assets"]}
    for asset in assets.values():
        assert sha(asset["path"]) == asset["sha256"]
    out = ROOT / "Previews"
    captures = ROOT / "Captures"
    decoded = ROOT / "Visuals/Preview_Decoded"
    for path in (out, captures, decoded):
        path.mkdir(parents=True, exist_ok=True)

    def child(model, name, display, index=0):
        raw = Path(model["path"]).read_bytes()
        n, o = struct.unpack_from("<II", raw, 80)
        tx = {}
        for i in range(n):
            kind, _, length, offset = struct.unpack_from("<4I", raw, o+i*16)
            member = raw[offset:offset+length].split(b"\0")[0].decode() if kind == 0 else (
                f"Item\\ObjectComponents\\{model['slot']}\\{display[f'ModelTexture[{index}]']}.blp")
            tx[str(i)] = assets[member.lower()]["decoded"]
        skin = Path(model["skins"][0]["path"]).read_bytes()
        ns, os = struct.unpack_from("<II", skin, 28)
        geosets = sorted({struct.unpack_from("<H", skin, os+i*48)[0] for i in range(ns)})
        return dict(name=name, model=model["path"], skin=model["skins"][0]["path"], textures=tx,
                    visible_geosets=geosets, pose_animation_id=0, pose_variation=0, pose_time_ms=0,
                    preview_time_ms=800)

    jobs, proofs = [], []
    for ti, theme in enumerate(NAMES):
        rows = {slot: displays[931400+ti*8+si] for si, slot in enumerate(SLOTS)}
        for character in char["models"]:
            assert sha(character["model"]) == character["source"]["sha256"]
            assert sha(character["skin"]) == character["skin_source"]["sha256"]
            sex = "m" if character["sex"] == 0 else "f"
            race = "be" if character["race"] == 10 else "br"
            name = f"{theme.lower()}_{race}_{sex}"
            assembled = Image.open(character["base_atlas"]).convert("RGBA")
            layers = []
            for slot in ("Legs", "Boots", "Chest", "Belt", "Bracers", "Gloves"):
                for i, (region, box) in enumerate(REGIONS.items()):
                    stem = rows[slot][f"Texture[{i}]"]
                    if not stem:
                        continue
                    choices = [f"item\\texturecomponents\\{region}texture\\{stem}_{s}.blp".lower()
                               for s in (sex, "u")]
                    member = next((m for m in choices if m in assets), None)
                    assert member, choices
                    asset = assets[member]
                    picture = Image.open(asset["decoded"]).convert("RGBA").resize(box[2:], Image.Resampling.LANCZOS)
                    assembled.alpha_composite(picture, box[:2])
                    layers.append(dict(slot=slot, region=region, member=member, sha256=asset["sha256"]))
            atlas = decoded / (name+"_body.png")
            assembled.save(atlas)
            tx = dict(character["textures"])
            raw = Path(character["model"]).read_bytes()
            n, o = struct.unpack_from("<II", raw, 80)
            for i in range(n):
                if struct.unpack_from("<I", raw, o+i*16)[0] == 1:
                    tx[str(i)] = str(atlas)
            selected = {0, 1301, 702, 1702, character["hair_geoset"],
                        401+rows["Gloves"]["GeosetGroup[0]"], 501+rows["Boots"]["GeosetGroup[0]"],
                        1101+rows["Legs"]["GeosetGroup[0]"], 901+rows["Legs"]["GeosetGroup[1]"],
                        1801+rows["Belt"]["GeosetGroup[0]"]}
            selected.add((101 if sex == "m" else 102) if race == "br" else (201 if sex == "m" else 202))
            if race == "br" and sex == "f":
                selected.add(201)
            hide = vis[str(rows["Helm"][f"HelmetGeosetVis[{character['sex']}]"])]
            bit = 1 << character["race"]
            if hide["HideGeoset[0]"] & bit:
                selected = {g for g in selected if g == 0 or g >= 100}
                selected.add(1)
            for i, group in ((1, 100), (2, 200), (3, 300), (4, 700)):
                if hide[f"HideGeoset[{i}]"] & bit:
                    selected = {g for g in selected if not group <= g < group+100}
            available = set(character["geosets"])
            job = dict(name=name, label=f"{NAMES[theme]} / {character['label']} {character['race_label']}",
                       model=character["model"], skin=character["skin"], textures=tx,
                       visible_geosets=sorted(selected & available), pose_animation_id=0, pose_variation=0,
                       pose_time_ms=0, preview_time_ms=800, variant=theme.lower(), attachments=[], collections=[],
                       notes="Native poses, UVs, SKIN palettes and alpha. Offline reflection approximation; client equip pending.")
            matching = [m for m in models if m["theme"] == theme]
            for slot, anchor, key, suffix, col in (("Helm", 11, "Head", race+sex, 0),
                    ("Shoulders", 6, "LShoulder", None, 0), ("Shoulders", 5, "RShoulder", None, 1),
                    ("Belt", 53, "Buckle", None, 0)):
                model = next(m for m in matching if (m["slot"] == key and m["suffix"] == suffix)
                             if suffix) if suffix else next(m for m in matching if m["member"].endswith(key+".m2"))
                job["attachments"].append(dict(id=anchor, slot=slot, label="Native "+slot,
                    optional_equipment=True, job=child(model, name+"_"+key, rows[slot], col)))
            collection = next((m for m in matching if m["slot"] == "Collections" and m["suffix"] == race+"_"+sex), None)
            # The installed WXL resolver excludes Broken and Tuskarr collection attachments.
            # Reflect its current behavior; the native glove body geoset and textures still apply.
            if collection and character["race"] not in (14,17):
                cj = child(collection, name+"_gloves", rows["Gloves"])
                cj["native_parent_model"] = character["model"]
                job["collections"].append(dict(slot="Gloves", coordinate_space="character_native", job=cj))
            jobs.append(job)
            proofs.append(dict(name=name, body_layers=layers, helmet_visibility=hide,
                               missing_geosets=sorted(selected-available), collection_available=bool(job["collections"])))
    (ROOT / "Preview_Jobs.json").write_text(json.dumps(jobs, indent=2)+"\n")
    cache = {}
    scenes = []
    font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 17)
    for job, proof in zip(jobs, proofs):
        scene = build_preview.cached_scene(job, cache)
        for mesh in scene["meshes"]:
            assert np.isfinite(np.frombuffer(base64.b64decode(mesh["vertex"]), dtype="<f4")).all()
        proof["collection_pose"] = scene["native_collection_proofs"]
        proof["triangles"] = sum(m["triangles"] for m in scene["meshes"])
        if args.render and (not args.theme or job["variant"] == args.theme.lower()) and (
                not args.race or "_"+args.race+"_" in job["name"]):
            sheet = Image.new("RGB", (1440, 810), BG)
            d = ImageDraw.Draw(sheet)
            d.text((15, 10), job["label"], font=font, fill="#edc087")
            for i, (angle, label) in enumerate(((0, "Front"), (45, "Quarter"), (90, "Side"), (180, "Back"))):
                picture = render(job, scene, angle, 360, 755)
                sheet.paste(picture, (i*360, 40))
                picture.save(captures / (job["name"]+"_"+label+".png"))
            sheet.save(captures / (job["name"]+"_Review.png"))
            print("Rendered "+job["name"], flush=True)
        scenes.append(scene)
    build_preview.export_scenes(scenes, cache, out)
    (ROOT / "Visuals/Preview_Proof.json").write_text(json.dumps(dict(scenes=proofs,
        client_runtime_tested=False, particle_simulation=False, native_collection_remap=adapter.POSE_PROOFS), indent=2)+"\n")


if __name__ == "__main__":
    main()
