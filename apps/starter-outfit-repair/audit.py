"""Inspect every starter glove and export native outfit references without editing game data."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from common import ROOT, EVIDENCE, REGIONS, Assets, table, save, data


def main():
    outfits, items, displays = [table(name) for name in ("CharStartOutfit", "Item", "ItemDisplayInfo")]
    assets = Assets()
    gloves, targets = [], []
    try:
        for outfit in outfits.rows.values():
            pieces = []
            for index in range(24):
                item = items.rows.get(outfit[f"ItemID[{index}]"])
                if not item:
                    continue
                display = displays.rows.get(item["DisplayInfoID"])
                if not display:
                    continue
                if item["InventoryType"] == 10 and display["Texture[2]"]:
                    member, image = assets.component(display["Texture[2]"], "Hand", outfit["SexID"])
                    rgb = np.asarray(image.convert("RGB"), dtype=np.int16)
                    mask = ((rgb.max(2) - rgb.min(2) <= 8) & (rgb.mean(2) > 40) & (rgb.mean(2) < 86))
                    path = ROOT / "Inspection/Gloves" / f"{display['ID']}_{outfit['SexID']}.png"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    image.save(path)
                    gloves.append(dict(outfit=outfit["ID"], race=outfit["RaceID"], sex=outfit["SexID"],
                        class_id=outfit["ClassID"], item=item["ID"], display=display["ID"], member=member,
                        grey_fraction=float(mask.mean()), png=str(path)))
                if outfit["RaceID"] in (6, 10, 17) and outfit["ClassID"] == 11:
                    pieces.append(dict(item=item, display=display))
            if pieces:
                targets.append(dict(outfit=outfit, pieces=pieces))
        unique = {g["member"]: g for g in gloves}
        suspects = sorted((g for g in unique.values() if g["grey_fraction"] > .3),
                          key=lambda g: -g["grey_fraction"])
        save(ROOT / "Research/Gloves.json", gloves)
        save(ROOT / "Research/Druid_Outfits.json", targets)
        selected = {piece["item"]["ID"] for target in targets for piece in target["pieces"]}
        rows = data.query("SELECT * FROM item_template WHERE entry IN (" + ",".join(map(str, sorted(selected))) + ")")
        save(EVIDENCE / "druid-items-before.json", rows)
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 14)
        for offset in range(0, len(suspects), 32):
            subset = suspects[offset:offset + 32]
            sheet = Image.new("RGB", (1024, ((len(subset) + 3) // 4) * 96), "#171b22")
            draw = ImageDraw.Draw(sheet)
            for i, g in enumerate(subset):
                x, y = i % 4 * 256, i // 4 * 96
                image = Image.open(g["png"]).convert("RGB").resize((256, 64))
                sheet.paste(image, (x, y + 26))
                draw.text((x + 3, y + 3), f"{g['display']} r{g['race']} c{g['class_id']} {g['grey_fraction']:.0%}",
                          fill="white", font=font)
            sheet.save(ROOT / f"Inspection/Grey_Hands_{offset // 32}.png")
        for target in targets:
            outfit = target["outfit"]
            atlas = Image.new("RGBA", (1024, 1024))
            bindings = {}
            for piece in target["pieces"]:
                slot, display = piece["item"]["InventoryType"], piece["display"]
                active = {5: (0, 3, 4), 20: (0, 3, 4, 5, 6), 7: (5, 6), 9: (1,),
                          10: (1, 2), 8: (6, 7), 6: (4, 5)}.get(slot, ())
                for index in active:
                    stem = display[f"Texture[{index}]"]
                    if not stem:
                        continue
                    region = list(REGIONS)[index]
                    member, image = assets.component(stem, region, outfit["SexID"])
                    x, y, w, h = REGIONS[region]
                    assert image.size == (w, h), (member, image.size)
                    # The same layering order the six-piece starter outfit uses.
                    atlas.alpha_composite(image, (x, y))
                    bindings.setdefault(region, []).append(member)
            target["atlas"] = str(ROOT / f"Inspection/Druid_{outfit['RaceID']}_{outfit['SexID']}.png")
            target["bindings"] = bindings
            atlas.save(target["atlas"])
        save(ROOT / "Research/Druid_Outfits.json", targets)
        save(ROOT / "Research/Asset_Sources.json", assets.sources)
        print(json.dumps(dict(gloves=len(gloves), unique=len(unique), suspects=len(suspects),
            druid_outfits=len(targets),
            suspects_by_race_class=[(s['display'], s['race'], s['class_id']) for s in suspects])))
    finally:
        assets.close()


if __name__ == "__main__":
    main()
