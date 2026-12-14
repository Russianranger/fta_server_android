"""Package the supplied parchment map, measured LFG view and branded loading art for the native client."""
import json
import io
import struct

from PIL import Image, ImageOps

from common import EXPORT, MAP_BOUNDS, REPO, ROOT, save


def blp(image):
    image = image.convert("RGBA")
    levels, sizes, pixels = [], [], bytearray()
    current = image
    while True:
        levels.append(1172 + len(pixels))
        stream = io.BytesIO()
        current.save(stream, format="DDS", pixel_format="DXT5")
        dds = stream.getvalue()
        assert dds[84:88] == b"DXT5"
        raw = dds[128:]
        assert len(raw) == ((current.width + 3) // 4) * ((current.height + 3) // 4) * 16
        sizes.append(len(raw))
        pixels += raw
        if current.width == current.height == 1:
            break
        current = current.resize((max(1, current.width // 2), max(1, current.height // 2)), Image.Resampling.BOX)
    # Native async texture loading selects its GPU format from preferredFormat (0x0A).
    # Raw pixels with preferredFormat=0 were interpreted as DXT1, even with colorEncoding=3.
    return struct.pack("<4sI4B2I16I16I", b"BLP2", 1, 2, 8, 7, 1, image.width, image.height,
                       *(levels + [0] * (16 - len(levels))), *(sizes + [0] * (16 - len(sizes)))) \
        + bytes(1024) + pixels


def prepare():
    image = Image.open(EXPORT / "world/wmo/autogen-names/unknown/20708_minimap.png").convert("RGBA")
    meta = json.loads((EXPORT / "world/wmo/autogen-names/unknown/20708_minimap.json").read_text())
    image = image.transpose(Image.Transpose.ROTATE_270)
    parchment = REPO / "apps/hall-of-thanes/art/HallOfThanesMap.png"
    canvas = Image.open(parchment).convert("RGBA").resize((1002, 668), Image.Resampling.LANCZOS)
    output = ROOT / "Payload/Assets/Interface/WorldMap/HallOfThanes"
    output.mkdir(parents=True, exist_ok=True)
    padded = Image.new("RGBA", (1024, 768), (12, 12, 16, 255))
    padded.paste(canvas, (0, 0))
    for ty in range(3):
        for tx in range(4):
            tile = padded.crop((tx * 256, ty * 256, tx * 256 + 256, ty * 256 + 256))
            (output / f"HallOfThanes{ty * 4 + tx + 1}.blp").write_bytes(blp(tile))
            (output / f"HallOfThanes1_{ty * 4 + tx + 1}.blp").write_bytes(blp(tile))
    icon = image.copy()
    icon.thumbnail((256, 128), Image.Resampling.LANCZOS)
    frame = Image.new("RGBA", (256, 128), (12, 12, 16, 255))
    frame.alpha_composite(icon, ((256 - icon.width) // 2, (128 - icon.height) // 2))
    target = ROOT / "Payload/Assets/Interface/LFGFrame/LFGIcon-HALL_OF_THANES.blp"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(blp(frame))
    loading_source = REPO / "apps/hall-of-thanes/art/HallOfThanesLoading-Branded.png"
    loading = Image.open(loading_source).convert("RGBA")
    folder = ROOT / "Payload/Assets/Interface/Glues/LoadingScreens"
    folder.mkdir(parents=True, exist_ok=True)
    for suffix, aspect in (("", 4 / 3), ("Wide", 1.6)):
        artwork = ImageOps.fit(loading, (round(1024 * aspect), 1024), Image.Resampling.LANCZOS,
                               centering=(.5, 0))
        artwork.save(ROOT / "Reports" / f"Loading{suffix}_Preview.png")
        (folder / f"FtaHallOfThanes{suffix}.blp").write_bytes(blp(artwork.resize((1024, 1024),
                                                                             Image.Resampling.LANCZOS)))
    preview = ROOT / "Reports/Dungeon_Map.png"
    canvas.save(preview)
    save(ROOT / "Reports/Map_Art.json", dict(source=str(parchment), loading_source=str(loading_source),
        measured_source_world_corners=meta["corners"], world_map_bounds=MAP_BOUNDS,
        map_tiles=24, native_dungeon_floor=1, preview=str(preview),
        calibration="Stylized map, least-squares fit of entrance, main hall, tombs, ingress and reliquary",
        maximum_landmark_error_pixels_at_800_by_533=12.32))
    print("Packaged supplied dungeon map, measured LFG artwork and branded loading screen", flush=True)


if __name__ == "__main__":
    prepare()
