"""Pack native UV references, without artistic image changes, for spec texture authoring."""
from pathlib import Path
import struct
import json
from PIL import Image
from audit import ROOT, save

def decode(path):
    raw = Path(path).read_bytes()
    image = Image.open(path).convert("RGBA")
    if raw[:4] == b"BLP2" and raw[8:10] == bytes((1,8)):
        w,h = struct.unpack_from("<II", raw, 12)
        offset = struct.unpack_from("<I", raw, 20)[0]
        image.putalpha(Image.frombytes("L", (w,h), raw[offset+w*h:offset+w*h*2]))
    return image


def main():
    sources = json.loads((ROOT / "Native_Audit/Inventory.json").read_text())["sources"]
    sheets = {}
    for theme, color in (("Blood", "red"), ("Frost", "blue"), ("Unholy", "green")):
        canvas = Image.new("RGB", (2048, 2048))
        parts = []

        def place(member, box):
            source = sources[member]
            picture = decode(source["path"])
            width, height = box[2] - box[0], box[3] - box[1]
            canvas.paste(picture.convert("RGB").resize((width, height), Image.Resampling.NEAREST), box[:2])
            parts.append(dict(member=member, source=source, box=box, native_size=list(picture.size)))

        for i, (folder, prefix) in enumerate((("head", "helm"), ("shoulder", "shoulder"),
                                               ("collections", "collections"), ("waist", "buckle"))):
            member = f"item\\objectcomponents\\{folder}\\{prefix}_plate_raiddeathknight_s_01_{color}.blp"
            place(member, [i*512, 0, (i+1)*512, 512])
        blue_body = sorted(k for k in sources if k.startswith("item\\texturecomponents\\")
                           and "_s_01_blue_" in k and k.endswith(".blp"))
        body = [k.replace("_s_01_blue_", f"_s_01_{color}_")
                if k.replace("_s_01_blue_", f"_s_01_{color}_") in sources else k for k in blue_body]
        assert len(body) == 15
        for i, member in enumerate(body):
            x, y = (i % 4)*512, 512+(i//4)*256
            place(member, [x, y, x+512, y+256])
        place("item\\objectcomponents\\head\\helm_plate_raiddeathknightmythic_s_01_blue.blp", [0,1536,512,2048])
        place("item\\objectcomponents\\shoulder\\leather_raiddemonhuntermythic_r_01_scroll.blp",
              [512,1536,768,2048])
        place("item\\objectcomponents\\head\\armorreflect4.blp", [768,1536,896,1664])
        icons = sorted(k for k in sources if k.startswith("interface\\icons\\") and "_cape_" not in k)
        assert len(icons) == 8
        for i, member in enumerate(icons):
            x, y = 1024+(i%4)*128, 1536+(i//4)*128
            place(member, [x, y, x+128, y+128])
        dest = ROOT / "Artwork" / f"{theme}_UV_Reference.png"
        dest.parent.mkdir(exist_ok=True)
        canvas.save(dest)
        sheets[theme] = dict(path=str(dest), canvas=[2048,2048], parts=parts)
    save("Artwork/Reference_Contract.json", sheets)
    print(json.dumps({k:v["path"] for k,v in sheets.items()}))


if __name__ == "__main__":
    main()
