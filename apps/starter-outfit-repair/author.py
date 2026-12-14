"""Fit generated artwork to native regions and stage private texture assets and display edits."""
from pathlib import Path
import json
import math
import struct
import sys
import numpy as np
from PIL import Image
from common import ROOT, EVIDENCE, REGIONS, Assets, table, save, sha, decode

sys.path.insert(0, r"G:\WoW Stuff\WotLK_PNG_to_BLP_DXT5_Converter")
from png_to_wotlk_blp_fixed_v6_exe_ready import build_blp2_paletted

DONORS = {440223: 440233, 440823: 440833, 441023: 441033, 441223: 441233,
          480503: 480483, 480823: 480803, 480643: 480663}
THEMES = {6: "Tauren", 10: "BloodElf", 17: "Tuskarr"}
# Measured boundaries in the inspected 1254px generated artwork, before native UV fitting.
CROPS = {
    6: [(0, 288), (312, 545), (548, 780), (0, 380), (380, 475), (475, 885), (885, 1094), (1094, 1254)],
    10: [(0, 278), (305, 555), (555, 741), (0, 350), (350, 475), (475, 920), (920, 1090), (1090, 1254)],
    17: [(0, 280), (295, 548), (548, 690), (0, 350), (350, 469), (469, 899), (899, 1099), (1099, 1254)],
}
ACTIVE = {5: (0, 3, 4), 20: (0, 3, 4, 5, 6), 7: (5, 6), 9: (1,), 10: (1, 2), 8: (6, 7), 6: (4, 5)}


def write_texture(member, image):
    image = image.convert("RGBA")
    mips = [image.resize((max(1, image.width >> i), max(1, image.height >> i)), Image.Resampling.BOX)
            for i in range(int(math.log2(max(image.size))) + 1)]
    raw = build_blp2_paletted(mips, 8)
    assert raw[:4] == b"BLP2" and raw[8:12] == bytes((1, 8, 8, 1))
    end = 1172
    for level, mip in enumerate(mips):
        offset = struct.unpack_from("<I", raw, 20 + level * 4)[0]
        size = struct.unpack_from("<I", raw, 84 + level * 4)[0]
        assert offset == end and size == 2 * mip.width * mip.height
        end += size
    assert end == len(raw)
    target = ROOT / "Payload" / member.replace("\\", "/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    decoded = decode(raw)
    preview = ROOT / "Decoded" / member.replace("\\", "/")
    preview = preview.with_suffix(".png")
    preview.parent.mkdir(parents=True, exist_ok=True)
    decoded.save(preview)
    return dict(member=member, path=str(target), sha256=sha(raw), png=str(preview), size=list(image.size))


def mapped_art(race):
    source = ROOT / "Artwork" / (THEMES[race] + ".png")
    art = Image.open(source).convert("RGB")
    assert art.size == (1254, 1254)
    atlas = Image.new("RGBA", (1024, 1024))
    for index, (region, (x, y, w, h)) in enumerate(REGIONS.items()):
        top, bottom = CROPS[race][index]
        left, right = (0, 627) if index < 3 else (627, 1254)
        tile = art.crop((left, top, right, bottom)).resize((w, h), Image.Resampling.LANCZOS)
        if index >= 3:
            # Generated whole-front panels become the model's mirrored half-body wrap.
            pixels = np.asarray(tile)
            tile = Image.fromarray(np.concatenate((pixels[:, w // 2:], pixels[:, :w // 2][:, ::-1]), axis=1))
        atlas.paste(tile, (x, y))
    # Pair only adjacent native region boundaries, retaining the painted detail beyond the seam.
    pixels = np.asarray(atlas).copy()
    for upper, lower in (("TorsoUpper", "TorsoLower"), ("TorsoLower", "LegUpper"),
                         ("LegUpper", "LegLower"), ("LegLower", "Foot")):
        x, y, w, h = REGIONS[upper]
        xx, yy, ww, hh = REGIONS[lower]
        shared = (pixels[y + h - 1, x:x + w, :3].astype(float) + pixels[yy, xx:xx + ww, :3]) / 2
        for k in range(8):
            weight = (8 - k) / 8
            for row in (y + h - 1 - k, yy + k):
                pixels[row, x:x + w, :3] = np.rint(pixels[row, x:x + w, :3] * (1 - weight) + shared * weight)
    atlas = Image.fromarray(pixels)
    atlas.save(ROOT / "Artwork" / (THEMES[race] + "_Mapped.png"))
    return atlas


def main():
    displays = table("ItemDisplayInfo")
    outfits = json.loads((ROOT / "Research/Druid_Outfits.json").read_text())
    assets, manifest, edits = Assets(), [], []
    try:
        for target, donor in DONORS.items():
            before = displays.rows[target]
            after = dict(before)
            stem = f"FTA_ST26_{target}_Hand"
            after["Texture[2]"] = stem
            for sex, suffix in ((0, "M"), (1, "F")):
                source, image = assets.component(displays.rows[donor]["Texture[2]"], "Hand", sex)
                member = f"Item\\TextureComponents\\HandTexture\\{stem}_{suffix}.blp"
                # Copy the validated native counterpart losslessly, including its mip chain.
                raw = assets.fetch(source)
                path = ROOT / "Payload" / member.replace("\\", "/")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                manifest.append(dict(member=member, path=str(path), sha256=sha(raw), donor=source,
                                     purpose="Replace unfinished grey palms using matching wardrobe artwork"))
            edits.append(dict(id=target, before=before, after=after, purpose="glove repair"))
        art = {race: mapped_art(race) for race in THEMES}
        for outfit in outfits:
            race, sex = outfit["outfit"]["RaceID"], outfit["outfit"]["SexID"]
            for piece in outfit["pieces"]:
                item, before = piece["item"], piece["display"]
                if item["InventoryType"] not in ACTIVE:
                    continue
                after = dict(before)
                for index in ACTIVE[item["InventoryType"]]:
                    if not before[f"Texture[{index}]"]:
                        continue
                    region = list(REGIONS)[index]
                    x, y, w, h = REGIONS[region]
                    tile = art[race].crop((x, y, x + w, y + h)).copy()
                    original, donor = assets.component(before[f"Texture[{index}]"], region, sex)
                    # Preserve genuine clothing openings, not accidental translucent material/specular noise.
                    alpha = np.asarray(donor.getchannel("A"))
                    mask = np.where(alpha >= 128, 255, alpha).astype("uint8")
                    tile.putalpha(Image.fromarray(mask))
                    stem = f"FTA_ST26_{before['ID']}_{region}"
                    after[f"Texture[{index}]"] = stem
                    for suffix in ("M", "F"):
                        member = f"Item\\TextureComponents\\{region}Texture\\{stem}_{suffix}.blp"
                        manifest.append(write_texture(member, tile))
                edits.append(dict(id=before["ID"], before=before, after=after, race=race, sex=sex,
                                  item=item["ID"], purpose="custom druid outfit"))
        assert len({row["id"] for row in edits}) == 37
        save(ROOT / "Display_Edits.json", edits)
        save(ROOT / "Asset_Manifest.json", manifest)
        save(ROOT / "Research/Authoring_Sources.json", assets.sources)
        print(f"Staged {len(manifest)} private assets; {len(edits)} existing displays; no gameplay fields changed.")
    finally:
        assets.close()


if __name__ == "__main__":
    main()
