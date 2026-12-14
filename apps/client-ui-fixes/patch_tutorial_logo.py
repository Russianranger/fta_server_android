"""Give the stock WotLK welcome tutorial logo a fixed logical display size."""

import argparse
import hashlib
from pathlib import Path


def patch_source(data):
    text = data.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    logo = ('imageData1 = {file ="Interface\\\\TutorialFrame\\\\UI-TutorialFrame-Logo", '
            'align = "TOP", xOff = 10, yOff = -50},')
    resized_logo = logo.replace("yOff = -50}", "yOff = -50, width = 256, height = 128}")
    texture = "\t\t\timageTexture:SetTexture(imageData.file);"
    sized_texture = newline.join((
        "\t\t\t-- Reset reused image dimensions before resolving the next texture's natural size.",
        "\t\t\timageTexture:SetSize(0, 0);",
        texture,
        "\t\t\tif ( imageData.width and imageData.height ) then",
        "\t\t\t\timageTexture:SetSize(imageData.width, imageData.height);",
        "\t\t\tend",
    ))
    if resized_logo in text and sized_texture in text:
        return data
    if text.count(logo) != 1 or text.count(texture) != 1:
        raise ValueError("Unexpected TutorialFrame.lua baseline; inspect it before applying the patch")
    return text.replace(logo, resized_logo).replace(texture, sized_texture).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Use a separate output file; preserve the original Lua for rollback")
    data = patch_source(args.input.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(f"SHA256: {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
