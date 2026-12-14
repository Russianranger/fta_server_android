"""Author six native ADTs around the Hall's WMO, with no terrain across its chasm."""
import math
import struct

from common import AREA_ID, DIRECTORY, ROOT, WMO_MEMBER, save
from wotlkconv.adt.convert import inspect_adt
from wotlkconv.wmo.root import parse_root

MID = 1600.0 / 3.0 * 32
TILE = 1600.0 / 3.0
CHUNK = TILE / 16


def chunk(tag, raw):
    return tag[::-1].encode("ascii") + struct.pack("<I", len(raw)) + raw


def adt(tile_x, tile_y, placement):
    pieces = dict(MCIN=bytes(4096), MTEX=("World/Custom/HallOfThanes/dungeons/textures/floor/"
                  "mm_irnfg_floor_01.blp\0").replace("/", "\\").encode("ascii"),
                  MMDX=b"", MMID=b"", MWMO=WMO_MEMBER.replace("/", "\\").encode("ascii") + b"\0",
                  MWID=bytes(4), MDDF=b"", MODF=placement)
    result = bytearray(chunk("MVER", struct.pack("<I", 18)) + chunk("MHDR", bytes(64)))
    top_offsets = {}
    for tag, raw in pieces.items():
        top_offsets[tag] = len(result) - 20
        result += chunk(tag, raw)
    indices = bytearray(4096)
    for cy in range(16):
        for cx in range(16):
            header = bytearray(128)
            struct.pack_into("<4I", header, 0, 0, cx, cy, 1)
            struct.pack_into("<3I", header, 52, AREA_ID, 1, 0xFFFF)
            struct.pack_into("<3f", header, 104, MID - tile_y * TILE - cy * CHUNK,
                             MID - tile_x * TILE - cx * CHUNK, -600.0)
            body = bytearray()
            for tag, raw, field in (("MCVT", bytes(145 * 4), 20),
                                    ("MCNR", bytes([0, 0, 127]) * 145 + bytes(13), 24),
                                    ("MCLY", bytes(16), 28), ("MCRF", bytes(4), 32),
                                    ("MCAL", b"", 36), ("MCSE", b"", 88), ("MCLQ", b"", 96)):
                struct.pack_into("<I", header, field, 136 + len(body))
                if tag == "MCAL":
                    struct.pack_into("<I", header, 40, len(raw) + 8)
                if tag == "MCLQ":
                    struct.pack_into("<I", header, 100, len(raw) + 8)
                body += chunk(tag, raw)
            raw = chunk("MCNK", header + body)
            struct.pack_into("<4I", indices, (cy * 16 + cx) * 16, len(result), len(raw), 0, 0)
            result += raw
    for i, tag in enumerate(("MCIN", "MTEX", "MMDX", "MMID", "MWMO", "MWID", "MDDF", "MODF")):
        struct.pack_into("<I", result, 24 + i * 4, top_offsets[tag])
    start = 20 + top_offsets["MCIN"] + 8
    result[start:start + 4096] = indices
    info = inspect_adt(bytes(result), f"{DIRECTORY}_{tile_x}_{tile_y}.adt")
    assert info["map_chunks"] == 256, info
    return bytes(result)


def prepare():
    payload = ROOT / "Payload/Assets"
    model = parse_root((payload / WMO_MEMBER).read_bytes())
    low, high = struct.unpack_from("<3f", model.payload("MOHD"), 36), \
        struct.unpack_from("<3f", model.payload("MOHD"), 48)
    bounds_min = (MID + low[1], low[2], MID + low[0])
    bounds_max = (MID + high[1], high[2], MID + high[0])
    placement = struct.pack("<2I12f4H", 0, 9030001, MID, 0, MID, 0, 0, 0,
                            *bounds_min, *bounds_max, 0, 0, 0, 1024)
    xs = range(math.floor(bounds_min[0] / TILE), math.floor(bounds_max[0] / TILE) + 1)
    ys = range(math.floor(bounds_min[2] / TILE), math.floor(bounds_max[2] / TILE) + 1)
    main = bytearray(64 * 64 * 8)
    folder = payload / "World/Maps" / DIRECTORY
    folder.mkdir(parents=True, exist_ok=True)
    tiles = []
    for y in ys:
        for x in xs:
            struct.pack_into("<II", main, (y * 64 + x) * 8, 1, 0)
            path = folder / f"{DIRECTORY}_{x}_{y}.adt"
            path.write_bytes(adt(x, y, placement))
            tiles.append([x, y])
    (folder / f"{DIRECTORY}.wdt").write_bytes(chunk("MVER", struct.pack("<I", 18))
        + chunk("MPHD", struct.pack("<8I", 0, 0, 0, 0, 0, 0, 0, 0)) + chunk("MAIN", main))
    save(ROOT / "Reports/Terrain.json", dict(tiles=tiles, wmo_placement=list(struct.unpack("<2I12f4H", placement)),
         terrain_height=-600, terrain_holes=65535, chunks_per_tile=256,
         reason="WMO supplies floors, stairs and collision; terrain must not fill its deep chasm."))
    print("Authored", len(tiles), "ADTs and WDT", tiles, flush=True)


if __name__ == "__main__":
    prepare()
