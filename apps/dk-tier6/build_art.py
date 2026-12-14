"""Normalize authored RGB into native UV rectangles, retaining source alpha at EVERY mip."""
from pathlib import Path
import io
import json
import shutil
import struct
import sys
from PIL import Image
from audit import ROOT, save, sha

sys.path.insert(0, r"G:\WoW Stuff\WotLK_PNG_to_BLP_DXT5_Converter")
from png_to_wotlk_blp_fixed_v6_exe_ready import build_blp2_paletted

GENERATED = {
    "Blood": "exec-eb0a4adc-8f25-4e28-9224-57c0d45cca55.png",
    "Frost": "exec-fea209f4-6b37-41c4-a378-005439aafbba.png",
    "Unholy": "exec-eefb47be-8556-49cb-8c6d-1d6d3bfc24c5.png",
}
GEN_ROOT = Path(r"C:\Users\Randall\.codex\generated_images\01a11bce-0078-7f80-8458-62c6a775752d")


def native_mips(path):
    raw = Path(path).read_bytes()
    assert raw[:4] == b"BLP2"
    w, h = struct.unpack_from("<II", raw, 12)
    mips = []
    for level in range(16):
        off = struct.unpack_from("<I", raw, 20 + 4*level)[0]
        size = struct.unpack_from("<I", raw, 84 + 4*level)[0]
        if not off:
            assert not size
            continue
        width, height = max(1, w >> level), max(1, h >> level)
        header = bytearray(raw)
        struct.pack_into("<II", header, 12, width, height)
        struct.pack_into("<16I", header, 20, off, *([0]*15))
        struct.pack_into("<16I", header, 84, size, *([0]*15))
        picture = Image.open(io.BytesIO(header)).convert("RGBA")
        if raw[8:10] == bytes((1,8)):
            count = width*height
            picture.putalpha(Image.frombytes("L", (width,height), raw[off+count:off+count*2]))
        mips.append(picture)
    assert mips
    return mips


def encode(crop, original, dest):
    source_mips = native_mips(original)
    mips = []
    for original_mip in source_mips:
        output = crop.convert("RGB").resize(original_mip.size, Image.Resampling.LANCZOS).convert("RGBA")
        output.putalpha(original_mip.getchannel("A"))
        mips.append(output)
    raw = build_blp2_paletted(mips, 8)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
    proof = []
    for i, expected in enumerate(source_mips):
        offset = struct.unpack_from("<I", raw, 20 + 4*i)[0]
        length = struct.unpack_from("<I", raw, 84 + 4*i)[0]
        count = expected.width * expected.height
        assert length == count*2
        actual = raw[offset+count:offset+count*2]
        assert actual == expected.getchannel("A").tobytes(), (dest,i)
        proof.append(dict(level=i, size=list(expected.size), alpha_sha256=sha(actual)))
    decoded = native_mips(dest)[0]
    png = ROOT / "Artwork/Decoded" / (dest.stem + ".png")
    png.parent.mkdir(parents=True, exist_ok=True)
    decoded.save(png)
    return dict(path=str(dest), sha256=sha(raw), size=list(mips[0].size),
                decoded=str(png), alpha_mips=proof, native_alpha_exact=True)


def main():
    references = json.loads((ROOT / "Artwork/Reference_Contract.json").read_text())
    assets, maps = [], {}
    for theme, name in GENERATED.items():
        source = GEN_ROOT / name
        retained = ROOT / "Artwork" / f"{theme}_Authored.png"
        shutil.copy2(source, retained)
        artwork = Image.open(retained).convert("RGB")
        maps[theme] = {}
        for index, part in enumerate(references[theme]["parts"]):
            source_member = part["member"]
            folder = source_member.rsplit("\\",1)[0]
            if source_member.startswith("item\\texturecomponents\\"):
                tail = source_member.rsplit("\\",1)[1].split("_s_01_",1)[1].split("_",1)[1]
                member = folder + f"\\DKT6_{theme}_" + tail
            else:
                member = folder + f"\\DKT6_{theme}_{index:02d}.blp"
            dest = ROOT / "Visuals/Loose" / member.replace("\\", "/")
            box = [round(value * artwork.size[i%2]/2048) for i,value in enumerate(part["box"])]
            result = encode(artwork.crop(box), part["source"]["path"], dest)
            result.update(member=member, source_member=source_member, source=part["source"], theme=theme,
                          generated_source=str(retained), generated_sha256=sha(retained.read_bytes()))
            assets.append(result)
            maps[theme][source_member] = member
        # These native shared textures are byte-identical aliases in three component directories.
        for folder in ("collections", "shoulder", "waist"):
            maps[theme][f"item\\objectcomponents\\{folder}\\armorreflect4.blp"] = maps[theme][
                "item\\objectcomponents\\head\\armorreflect4.blp"]
        maps[theme]["item\\objectcomponents\\waist\\leather_raiddemonhuntermythic_r_01_scroll.blp"] = maps[theme][
            "item\\objectcomponents\\shoulder\\leather_raiddemonhuntermythic_r_01_scroll.blp"]
    save("Visuals/Texture_Contract.json", dict(assets=assets, maps=maps, native_alpha_every_mip=True))
    print(json.dumps(dict(textures=len(assets), alpha_mips=sum(len(a["alpha_mips"]) for a in assets),
                          native_alpha_every_mip=True)))


if __name__ == "__main__":
    main()
