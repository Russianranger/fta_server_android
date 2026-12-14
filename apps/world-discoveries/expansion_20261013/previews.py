"""Decode textures for inspection and assemble labelled sheets from offline model renders."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from support import ROOT, load


def main():
    assets = load(ROOT / "Reports/Assets.json")["models"]
    objects = load(ROOT / "Reports/Data.json")["objects"]
    textures = ROOT / "Previews/Textures"
    textures.mkdir(parents=True, exist_ok=True)
    for source in {v for model in assets for v in model["textures"]}:
        with Image.open(source) as image:
            image.convert("RGBA").save(textures / Path(source).with_suffix(".png").name)
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 17)
    for start, end, label in ((0, 24, "Scenery"), (24, 46, "Equipment"), (46, 60, "Statues")):
        rows = (end - start + 3) // 4
        sheet = Image.new("RGB", (1400, rows * 265), "#20252d")
        draw = ImageDraw.Draw(sheet)
        for i in range(start, end):
            source = ROOT / "Previews/Models" / (assets[i]["key"] + ".png")
            with Image.open(source) as original:
                image = original.convert("RGBA")
                image.thumbnail((340, 225))
                x, y = (i - start) % 4 * 350, (i - start) // 4 * 265
                sheet.paste(image, (x + (350 - image.width) // 2, y), image)
                draw.text((x + 8, y + 229), str(objects[i]["entry"]) + " " + objects[i]["name"],
                          font=font, fill="white")
        sheet.save(ROOT / "Previews" / (label + "_Contact.png"))
    print("Decoded all textures and assembled three labelled model review sheets.")


if __name__ == "__main__":
    main()
