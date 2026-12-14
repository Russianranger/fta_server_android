"""Extract full installed HFC sets and weapon dependencies into fixed native UV sheets."""

from pathlib import Path
import struct
import sys
from woe_loot import ROOT, REPO, common
from catalog import FAMILIES, WEAPONS, EXTRA_WEAPONS

sys.path.insert(0, r"G:\WoW Stuff\WotLK_PNG_to_BLP_DXT5_Converter")
from wotlk_blp_decoder import decode_blp
from PIL import Image
from native_io import Archive

FOLDERS = (
    "ArmUpperTexture",
    "ArmLowerTexture",
    "HandTexture",
    "TorsoUpperTexture",
    "TorsoLowerTexture",
    "LegUpperTexture",
    "LegLowerTexture",
    "FootTexture",
)


def prepare():
    data = common.load(ROOT / "Audit/Database.json")
    donors = {r["entry"]: r for r in data["candidates"]}
    inv = {}
    for path in sorted((common.CLIENTS["chromiecraft"] / "Data").glob("*.mpq"), reverse=True):
        with Archive(path) as ar:
            if ar.has("(listfile)"):
                for member in ar.read("(listfile)").decode("utf-8", errors="replace").splitlines():
                    key = member.replace("/", "\\").lower()
                    if key.startswith("item\\"):
                        inv.setdefault(key, member)
    common.save(ROOT / "Art/Inventory.json", inv)
    assets = {}
    with common.Effective(common.CLIENTS["chromiecraft"]) as effective:
        displays = common.DBC("ItemDisplayInfo", effective.read(r"DBFilesClient\ItemDisplayInfo.dbc")[0])

        def extract(member):
            key = member.lower()
            if key in assets:
                return assets[key]
            raw, archive = effective.read(member)
            assert raw, (member, "Missing installed asset")
            path = ROOT / "Art/Native" / member.replace("\\", "/")
            common.publisher.install_bytes(path, raw)
            r = dict(member=member, path=str(path), sha256=common.sha(raw), archive=archive)
            if member.lower().endswith(".blp"):
                im = decode_blp(path)[0]
                png = ROOT / "Art/DecodedNative" / Path(member.replace("\\", "/")).with_suffix(".png")
                png.parent.mkdir(parents=True, exist_ok=True)
                im.save(png)
                r.update(png=str(png), size=list(im.size), alpha_sha256=common.sha(im.getchannel("A").tobytes()))
            assets[key] = r
            return r

        def model(member):
            m = dict(extract(member))
            raw = Path(m["path"]).read_bytes()
            inner = raw[8 : 8 + struct.unpack_from("<I", raw, 4)[0]] if raw[:4] == b"MD21" else raw
            assert inner[:4] == b"MD20", (member, raw[:8])
            m["skins"] = [extract(member[:-3] + f"{i:02d}.skin") for i in range(struct.unpack_from("<I", inner, 68)[0])]
            n, o = struct.unpack_from("<II", inner, 80)
            m["textures"] = []
            for i in range(n):
                kind, flags, length, start = struct.unpack_from("<4I", inner, o + 16 * i)
                name = inner[start : start + length].rstrip(b"\0").decode() if length else ""
                m["textures"].append(
                    dict(type=kind, flags=flags, path=name, dependency=extract(name) if name else None)
                )
            return m

        sets = []
        for family in FAMILIES:
            body = {}
            objects = []
            items = []
            for identity, donor in zip(family["ids"], family["donors"]):
                item = donors[donor]
                d = displays.rows[item["displayid"]]
                assert item["subclass"] == family["subclass"], (donor, item["subclass"], family["subclass"])
                items.append(dict(id=identity, donor=donor, display=d, slot=item["InventoryType"]))
                for slot, folder in enumerate(FOLDERS):
                    stem = d[f"Texture[{slot}]"]
                    if not stem:
                        continue
                    prefix = f"item\\texturecomponents\\{folder}\\{stem}_".lower()
                    matches = [member for k, member in inv.items() if k.startswith(prefix) and k.endswith(".blp")]
                    assert matches, (identity, prefix)
                    for member in matches:
                        body.setdefault(member.lower(), dict(extract(member), slot=slot, stem=stem))
                for side in range(2):
                    name = d[f"ModelName[{side}]"]
                    if not name:
                        continue
                    folder = {1: "Head", 3: "Shoulder", 6: "Waist"}.get(item["InventoryType"])
                    assert folder, (identity, name, "Unexpected collection needs explicit mapping")
                    stem = Path(name).stem
                    prefix = f"item\\objectcomponents\\{folder}\\{stem}".lower()
                    models = [
                        member
                        for k, member in inv.items()
                        if k.endswith(".m2")
                        and (k == prefix + ".m2" or (folder == "Head" and k.startswith(prefix + "_")))
                    ]
                    assert models, (identity, prefix)
                    texture = extract(f"Item\\ObjectComponents\\{folder}\\" + d[f"ModelTexture[{side}]"] + ".blp")
                    objects.append(
                        dict(
                            id=identity,
                            side=side,
                            folder=folder,
                            stem=stem,
                            texture=texture,
                            models=[model(member) for member in sorted(models)],
                        )
                    )
            tiles = list(body.values())
            seen = {t["member"].lower() for t in tiles}
            for obj in objects:
                t = obj["texture"]
                if t["member"].lower() not in seen:
                    seen.add(t["member"].lower())
                    tiles.append(dict(t))
            path = sheet(family["name"], tiles, 512)
            sets.append(
                dict(family, items=items, body=list(body.values()), objects=objects, tiles=tiles, reference=str(path))
            )
            print(
                family["name"], len(body), "body textures", sum(len(o["models"]) for o in objects), "models", flush=True
            )
        weapons = []
        for identity, donor, reference, name, role in WEAPONS + EXTRA_WEAPONS:
            item = donors[donor]
            d = displays.rows[item["displayid"]]
            folder = "Shield" if item["class"] == 4 and item["subclass"] == 6 else "Weapon"
            stem = Path(d["ModelName[0]"]).stem
            member = f"Item\\ObjectComponents\\{folder}\\{stem}.m2"
            m = model(member)
            if d["ModelTexture[0]"]:
                texture = extract(f"Item\\ObjectComponents\\{folder}\\" + d["ModelTexture[0]"] + ".blp")
            else:
                # Later models can bind their diffuse directly instead of using a display texture slot.
                diffuse = [t for t in m["textures"] if t["path"] and
                           Path(t["path"].replace("\\", "/")).stem.lower() == stem.lower()]
                assert len(diffuse) == 1, (identity, "Ambiguous named diffuse")
                texture = diffuse[0]["dependency"]
            weapons.append(
                dict(id=identity, donor=donor, display=d, folder=folder, stem=stem, model=m, texture=texture)
            )
        for index in range(0, len(weapons), 8):
            tiles = [dict(w["texture"], id=w["id"]) for w in weapons[index : index + 8]]
            path = sheet(f"Weapons_{index//8+1}", tiles, 512)
            for w, t in zip(weapons[index : index + 8], tiles):
                w.update(rect=t["rect"], reference=str(path))
        common.save(ROOT / "Art/Plan.json", dict(sets=sets, weapons=weapons, assets=assets))


def sheet(name, tiles, cell):
    im = Image.new("RGB", (4 * cell, ((len(tiles) + 3) // 4) * cell), (12, 12, 12))
    for i, t in enumerate(tiles):
        src = Image.open(t["png"]).convert("RGB")
        factor = min(cell / src.width, cell / src.height)
        w, h = round(src.width * factor), round(src.height * factor)
        x, y = i % 4 * cell, i // 4 * cell
        t["rect"] = [x, y, x + w, y + h]
        im.paste(src.resize((w, h), Image.Resampling.NEAREST), (x, y))
    p = ROOT / f"Art/References/{name}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p)
    return p


if __name__ == "__main__":
    prepare()
