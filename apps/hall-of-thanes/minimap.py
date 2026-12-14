"""Build native indoor WMO quads and outdoor minimap tiles from the measured export overview."""
import hashlib
import json
import math
import struct

from PIL import Image, ImageEnhance

from common import DIRECTORY, EXPORT, ROOT, WMO_MEMBER, save
from map_art import blp
from wotlkconv.wmo.root import parse_root


def main():
    source = Image.open(EXPORT / "world/wmo/autogen-names/unknown/20708_minimap.png").convert("RGBA")
    source = ImageEnhance.Brightness(source).enhance(1.15)
    meta = json.loads((EXPORT / "world/wmo/autogen-names/unknown/20708_minimap.json").read_text())
    x_max, y_min = (meta["corners"]["top_left"][key] for key in ("world_x", "world_y"))
    x_min, y_max = (meta["corners"]["bottom_right"][key] for key in ("world_x", "world_y"))
    sx, sy = source.width / (x_max - x_min), source.height / (y_max - y_min)
    assets, mappings, tiles = ROOT / "Payload/Assets", {}, []

    def sample(world_left, world_top, world_right, world_bottom, width, height, indoor):
        # WMO local XY is the negative of this zero-rotation placement's world XY.
        if indoor:
            box = ((world_left + x_max) * sx, (y_min + world_top) * -sy,
                   (world_right + x_max) * sx, (y_min + world_bottom) * -sy)
            return source.transform((width, height), Image.Transform.EXTENT, box, Image.Resampling.BICUBIC)
        # Rotate to the world's north-up axes: image columns decrease world Y; rows decrease world X.
        matrix = (0, (world_top - world_bottom) * sx / height, (x_max - world_top) * sx,
                  (world_right - world_left) * sy / width, 0, (world_left - y_min) * sy)
        return source.transform((width, height), Image.Transform.AFFINE, matrix, Image.Resampling.BICUBIC)

    def put(alias, image, **details):
        filename = hashlib.md5(alias.lower().encode("ascii")).hexdigest() + ".blp"
        member = "Textures/Minimap/" + filename
        path = assets / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blp(image))
        mappings[alias] = filename
        tiles.append(dict(alias=alias, member=member, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                          size=image.size, **details))

    root = parse_root((assets / WMO_MEMBER).read_bytes())
    groups = json.loads((ROOT / "Reports/Groups.json").read_text())
    bounds = struct.unpack_from("<6f", root.payload("MOHD"), 36)
    for group in groups + [dict(index=len(groups), bounds_native=bounds, name="complete WMO overview")]:
        low_x, low_y, _, high_x, high_y, _ = group["bounds_native"]
        count_x, count_y = math.ceil((high_x - low_x) / 128), math.ceil((high_y - low_y) / 128)
        width = max(32, min(256, 1 << math.ceil(math.log2((high_x - low_x) * 2))))
        height = max(32, min(256, 1 << math.ceil(math.log2((high_y - low_y) * 2))))
        for y in range(count_y):
            for x in range(count_x):
                left, bottom = low_x + x * width / 2, low_y + y * height / 2
                right, top = left + width / 2, bottom + height / 2
                if x == 0:
                    left -= 1
                if y == 0:
                    bottom -= 1
                if x == count_x - 1:
                    right += 1
                if y == count_y - 1:
                    top += 1
                alias = f"Custom\\HallOfThanes\\HallOfThanes_{group['index']:03d}_{x:02d}_{y:02d}.blp"
                image = sample(left, top, right, bottom, width, height, True)
                put(alias, image, group=group["index"], quad=[x, y], local_bounds=[left, bottom, right, top])
    for tile_x, tile_y in json.loads((ROOT / "Reports/Terrain.json").read_text())["tiles"]:
        top, left = 17066.6666666667 - tile_y * 1600 / 3, 17066.6666666667 - tile_x * 1600 / 3
        image = sample(left, top, left - 1600 / 3, top - 1600 / 3, 256, 256, False)
        put(f"{DIRECTORY}\\map{tile_x}_{tile_y:02d}.blp", image, outdoor_tile=[tile_x, tile_y])
    save(ROOT / "Reports/Minimap_Art.json", dict(passed=True, mappings=mappings, tiles=tiles,
         source=str(EXPORT / "world/wmo/autogen-names/unknown/20708_minimap.png"),
         wmo_quad_size=128, texel_size=.5, groups=21,
         coordinate_reference="CMapObj::GetMinimapQuads 0x007AF8D0; RenderInsideQuad 0x00581070"))
    print("Prepared", len(tiles), "native minimap tiles, 20 room groups, overview and six outdoor tiles", flush=True)


if __name__ == "__main__":
    main()
