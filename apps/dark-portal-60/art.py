"""Collect complete native Cataclysm sets for UV-aligned repaint and model review."""
from pathlib import Path
import struct
import sys

from raid60 import common, ROOT

sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
sys.path.insert(0, r"G:\WoW Stuff\WotLK_PNG_to_BLP_DXT5_Converter")
from native_io import Archive
from wotlk_blp_decoder import decode_blp
from PIL import Image

FAMILIES = [
    ("Riftbinder", "robe_dungeonrobe_c_04warlock", range(70052, 70060)),
    ("Ashtrail", "leather_dungeonleather_c_04rogue", range(70020, 70028)),
    ("Gatewatch", "mail_dungeonmail_c_04hunter", range(70036, 70044)),
    ("Firststand", "plate_dungeonplate_c_04warrior", range(70004, 70012)),
]
FOLDERS = ["ArmUpperTexture", "ArmLowerTexture", "HandTexture", "TorsoUpperTexture",
           "TorsoLowerTexture", "LegUpperTexture", "LegLowerTexture", "FootTexture"]


def prepare():
    database = common.load(ROOT / "Audit/Database.json")
    donors = {r["entry"]: r for r in database["cata_blues"]}
    inventory = {}
    for archive in sorted((common.CLIENTS["chromiecraft"] / "Data").glob("*.mpq"),
                          key=lambda p: p.name.lower(), reverse=True):
        with Archive(archive) as reader:
            if reader.has("(listfile)"):
                for member in reader.read("(listfile)").decode("utf-8", errors="replace").splitlines():
                    key = member.lower().replace("/", "\\")
                    if key.startswith(("item\\", "world\\maps\\ftadarkportalsiege\\")):
                        inventory.setdefault(key, dict(member=member, archive=str(archive)))
    common.save(ROOT / "Audit/Asset_Inventory.json", inventory)
    with common.Effective(common.CLIENTS["chromiecraft"]) as effective:
        tables = common.DBC("ItemDisplayInfo", effective.read(r"DBFilesClient\ItemDisplayInfo.dbc")[0])
        plan = []

        def extract(member):
            raw, archive = effective.read(member)
            path = ROOT / "Art/Native" / member.replace("\\", "/")
            common.publisher.install_bytes(path, raw)
            result = dict(member=member, path=str(path), sha256=common.sha(raw), archive=str(archive))
            if member.lower().endswith(".blp"):
                image = decode_blp(path)[0]
                png = ROOT / "Art/DecodedNative" / Path(member.replace("\\", "/")).with_suffix(".png")
                png.parent.mkdir(parents=True, exist_ok=True)
                image.save(png)
                result.update(png=str(png), size=list(image.size), alpha_sha256=common.sha(image.getchannel("A").tobytes()))
            return result

        for index, (name, family, ids) in enumerate(FAMILIES):
            body, objects, items = {}, [], []
            for item_id in ids:
                item = dict(donors[item_id], display=tables.rows[donors[item_id]["displayid"]])
                items.append(item)
                display = item["display"]
                for slot, folder in enumerate(FOLDERS):
                    texture = display[f"Texture[{slot}]"]
                    if not texture:
                        continue
                    stem = ("item\\texturecomponents\\" + folder + "\\" + texture + "_").lower()
                    members = [v["member"] for k,v in inventory.items() if k.startswith(stem) and k.endswith(".blp")]
                    assert members, (item_id, stem)
                    for member in members:
                        if member.lower() not in body:
                            body[member.lower()] = dict(extract(member), slot=slot, stem=texture)
                folder = {1: "Head", 3: "Shoulder"}.get(item["InventoryType"])
                if not folder:
                    continue
                for side in range(2 if folder == "Shoulder" else 1):
                    stem = Path(display[f"ModelName[{side}]"]).stem
                    prefix = ("item\\objectcomponents\\" + folder + "\\" + stem).lower()
                    model_members = [v["member"] for k,v in inventory.items()
                                     if (k.startswith(prefix + "_") or k == prefix + ".m2") and k.endswith(".m2")]
                    assert model_members, (name, prefix)
                    texture = "Item\\ObjectComponents\\" + folder + "\\" + display[f"ModelTexture[{side}]"] + ".blp"
                    obj = dict(item=item_id, folder=folder, side=side, texture=extract(texture), models=[])
                    for member in model_members:
                        model = extract(member)
                        raw = Path(model["path"]).read_bytes()
                        inner = raw[8:8+struct.unpack_from("<I",raw,4)[0]] if raw[:4] == b"MD21" else raw
                        model["skins"] = [extract(member[:-3] + f"{i:02d}.skin")
                                          for i in range(struct.unpack_from("<I",inner,68)[0])]
                        model["textures"] = []
                        count, offset = struct.unpack_from("<II",inner,80)
                        for t in range(count):
                            kind, flags, length, start = struct.unpack_from("<4I",inner,offset+t*16)
                            path = inner[start:start+length].rstrip(b"\0").decode() if length else ""
                            model["textures"].append(dict(type=kind, flags=flags, path=path,
                                dependency=extract(path) if path else None))
                        obj["models"].append(model)
                    objects.append(obj)
            # Fixed cells retain native UV coordinates. They are reference material, never shipping textures.
            parts = list(body.values())
            tiles = [dict(p, kind="body", key=k) for k,p in body.items()]
            seen = set()
            for obj in objects:
                texture = obj["texture"]
                if texture["member"].lower() not in seen:
                    seen.add(texture["member"].lower())
                    tiles.append(dict(texture, kind=obj["folder"], key=texture["member"].lower()))
            rows = (len(tiles)+3)//4
            sheet = Image.new("RGBA", (1024, rows*256), (0,0,0,0))
            for i, tile in enumerate(tiles):
                pic = Image.open(tile["png"]).convert("RGBA")
                ratio = min(256/pic.width,256/pic.height)
                width, height = round(pic.width*ratio), round(pic.height*ratio)
                x,y = i%4*256, i//4*256
                tile["rect"] = [x,y,x+width,y+height]
                sheet.paste(pic.resize((width,height),Image.Resampling.NEAREST), (x,y))
            reference = ROOT / f"Art/References/{name}.png"
            reference.parent.mkdir(parents=True, exist_ok=True)
            sheet.save(reference)
            plan.append(dict(index=index,name=name,family=family,items=items,body=parts,
                             objects=objects,tiles=tiles,reference=str(reference)))
            print(name, len(parts), "body textures;",sum(len(o["models"]) for o in objects),
                  "models;",reference,flush=True)
        common.save(ROOT / "Art/Plan.json", plan)


if __name__ == "__main__":
    {"prepare": prepare}[sys.argv[1]]()
