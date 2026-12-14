"""Read extracted AzerothCore MAP v9 and VMAP 4.8 geometry without changing it.

Formats and transforms follow GridTerrainData.cpp, ModelInstance.cpp,
WorldModel.cpp and MapTree.cpp in this checkout. This is static geometry only:
runtime GameObject collision, transport state and phases need a live query.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import struct

import numpy as np


GRID_SIZE = float(np.float32(533.3333))
VMAP_MID = 32 * GRID_SIZE
VMAP_MAGIC = b"VMAP_4.8"
MAP_VERSION = 9
LIQUID_TILE_SIZE = float(np.float32(533.333 / 128))
MAX_FILE_SIZE = 512 * 1024 * 1024


class GeometryFormatError(ValueError):
    """The extracted file is truncated, unsupported or internally inconsistent."""


class _Reader:
    def __init__(self, data: bytes, name: str):
        self.data, self.name, self.offset = data, name, 0

    def take(self, size: int) -> bytes:
        if size < 0 or self.offset + size > len(self.data):
            raise GeometryFormatError(f"{self.name}: truncated at byte {self.offset} ({size} bytes needed)")
        result = self.data[self.offset:self.offset + size]
        self.offset += size
        return result

    def unpack(self, fmt: str):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))

    def expect(self, value: bytes):
        if self.take(len(value)) != value:
            raise GeometryFormatError(f"{self.name}: expected {value!r} at byte {self.offset - len(value)}")

    def array(self, count: int, dtype: str):
        itemsize = np.dtype(dtype).itemsize
        return np.frombuffer(self.take(count * itemsize), dtype=dtype)

    def finish(self):
        if self.offset != len(self.data):
            raise GeometryFormatError(f"{self.name}: {len(self.data) - self.offset} unexpected trailing bytes")


def _finite(values, label):
    if not np.isfinite(values).all():
        raise GeometryFormatError(f"{label}: nonfinite coordinates")


def _bounds(reader: _Reader, allow_empty=False):
    low, high = np.asarray(reader.unpack("<6f")).reshape(2, 3)
    if not allow_empty:
        _finite((low, high), reader.name)
        if np.any(low > high):
            raise GeometryFormatError(f"{reader.name}: reversed bounds")
    return low, high


def _bih(reader: _Reader):
    """Read the serial envelope; queries use triangles, not the native BIH."""
    low, high = _bounds(reader, allow_empty=True)
    count, = reader.unpack("<I")
    if count < 3 or count % 3 or count > 0x1FFFFFFF:
        raise GeometryFormatError(f"{reader.name}: invalid BIH node count")
    tree = reader.array(count, "<u4")
    primitives, = reader.unpack("<I")
    objects = reader.array(primitives, "<u4")
    if primitives:
        _finite((low, high), reader.name)
        if np.any(low > high) or primitives > 0x1FFFFFFF:
            raise GeometryFormatError(f"{reader.name}: invalid BIH bounds/count")
        if len(np.unique(objects)) != primitives or int(objects.max()) >= primitives:
            raise GeometryFormatError(f"{reader.name}: invalid BIH primitive permutation")
    elif list(tree) != [3 << 30, 0, 0]:
        raise GeometryFormatError(f"{reader.name}: invalid empty BIH")
    return primitives


def _rotation(rotation_degrees):
    """G3D::fromEulerAnglesZYX(iRot.y, iRot.x, iRot.z), for column vectors."""
    z, y, x = np.radians([rotation_degrees[1], rotation_degrees[0], rotation_degrees[2]])
    cz, sz, cy, sy, cx, sx = math.cos(z), math.sin(z), math.cos(y), math.sin(y), math.cos(x), math.sin(x)
    rz = np.array(((cz, -sz, 0), (sz, cz, 0), (0, 0, 1)))
    ry = np.array(((cy, 0, sy), (0, 1, 0), (-sy, 0, cy)))
    rx = np.array(((1, 0, 0), (0, cx, -sx), (0, sx, cx)))
    return rz @ ry @ rx


@dataclass
class _Spawn:
    flags: int
    adt_id: int
    spawn_id: int
    position: np.ndarray
    rotation: np.ndarray
    scale: float
    bounds: tuple | None
    name: str
    source: str
    primitive_index: int | None = None

    @property
    def is_m2(self):
        return bool(self.flags & 1)

    def to_world(self, vertices):
        result = np.asarray(vertices, dtype=float) @ _rotation(self.rotation).T * self.scale + self.position
        result[..., :2] = VMAP_MID - result[..., :2]
        return result

    def to_local(self, world_point):
        point = np.asarray(world_point, dtype=float).copy()
        point[:2] = VMAP_MID - point[:2]
        return (point - self.position) @ _rotation(self.rotation) / self.scale

    def world_bounds(self):
        if self.bounds is None:
            return None
        low, high = self.bounds
        return np.array((VMAP_MID - high[0], VMAP_MID - high[1], low[2])), np.array(
            (VMAP_MID - low[0], VMAP_MID - low[1], high[2]))


def _spawn(reader, source):
    flags, adt_id, spawn_id = reader.unpack("<IHI")
    position = np.asarray(reader.unpack("<3f"))
    rotation = np.asarray(reader.unpack("<3f"))
    scale, = reader.unpack("<f")
    bounds = _bounds(reader) if flags & 4 else None
    size, = reader.unpack("<I")
    if not 0 < size <= 500:
        raise GeometryFormatError(f"{reader.name}: invalid model name length")
    name = reader.take(size).decode("utf-8", "strict")
    if any(value in name for value in ("/", "\\", ":", "\0")) or name in (".", ".."):
        raise GeometryFormatError(f"{reader.name}: unsafe extracted model filename")
    _finite((position, rotation), reader.name)
    if not math.isfinite(scale) or scale <= 0:
        raise GeometryFormatError(f"{reader.name}: invalid model scale")
    return _Spawn(flags, adt_id, spawn_id, position, rotation, scale, bounds, name, source)


@dataclass
class _Liquid:
    width: int
    height: int
    corner: np.ndarray
    entry_id: int
    heights: np.ndarray
    flags: np.ndarray | None

    def at(self, point):
        if self.flags is None:
            return float(self.heights[0])
        ux, uy = (np.asarray(point[:2]) - self.corner[:2]) / LIQUID_TILE_SIZE
        ix, iy = math.floor(ux), math.floor(uy)
        if not 0 <= ix < self.width or not 0 <= iy < self.height:
            return None
        if int(self.flags[iy, ix]) & 15 == 15:
            return None
        dx, dy = ux - ix, uy - iy
        h = self.heights
        if dx > dy:
            return float(h[iy, ix] + dx * (h[iy, ix + 1] - h[iy, ix]) +
                         dy * (h[iy + 1, ix + 1] - h[iy, ix + 1]))
        return float(h[iy, ix] + dx * (h[iy + 1, ix + 1] - h[iy + 1, ix]) +
                     dy * (h[iy + 1, ix] - h[iy, ix]))


def _liquid(reader, size):
    end = reader.offset + size
    width, height, cx, cy, cz, entry_id = reader.unpack("<II3fI")
    _finite((cx, cy, cz), reader.name)
    if bool(width) != bool(height):
        raise GeometryFormatError(f"{reader.name}: invalid WMO liquid dimensions")
    if width and height:
        heights = reader.array((width + 1) * (height + 1), "<f4").reshape(height + 1, width + 1)
        flags = reader.array(width * height, "u1").reshape(height, width)
    else:
        heights, flags = reader.array(1, "<f4"), None
    _finite(heights, reader.name)
    if reader.offset != end:
        raise GeometryFormatError(f"{reader.name}: invalid WMO liquid chunk size")
    return _Liquid(width, height, np.array((cx, cy, cz)), entry_id, heights, flags)


@dataclass
class _Group:
    bounds: tuple
    mogp_flags: int
    group_id: int
    vertices: np.ndarray
    triangles: np.ndarray
    liquid: _Liquid | None


def _model(data, name):
    reader = _Reader(data, name)
    reader.expect(VMAP_MAGIC)
    reader.expect(b"WMOD")
    size, root_id = reader.unpack("<II")
    if size != 8:
        raise GeometryFormatError(f"{name}: invalid WMOD chunk size")
    groups = []
    if reader.offset < len(data):
        reader.expect(b"GMOD")
        count, = reader.unpack("<I")
        if not 0 < count <= (len(data) - reader.offset) // 44:
            raise GeometryFormatError(f"{name}: invalid group count")
        for _ in range(count):
            bounds = _bounds(reader)
            flags, group_id = reader.unpack("<II")
            reader.expect(b"VERT")
            size, vertices_count = reader.unpack("<II")
            if size != 4 + vertices_count * 12:
                raise GeometryFormatError(f"{name}: invalid VERT chunk size")
            vertices = reader.array(vertices_count * 3, "<f4").reshape(-1, 3)
            _finite(vertices, name)
            triangles = np.empty((0, 3), dtype=np.uint32)
            liquid = None
            if vertices_count:
                reader.expect(b"TRIM")
                size, triangles_count = reader.unpack("<II")
                if size != 4 + triangles_count * 12:
                    raise GeometryFormatError(f"{name}: invalid TRIM chunk size")
                triangles = reader.array(triangles_count * 3, "<u4").reshape(-1, 3)
                if triangles_count and int(triangles.max()) >= vertices_count:
                    raise GeometryFormatError(f"{name}: triangle references nonexistent vertex")
                reader.expect(b"MBIH")
                if _bih(reader) != triangles_count:
                    raise GeometryFormatError(f"{name}: triangle BIH count mismatch")
                reader.expect(b"LIQU")
                size, = reader.unpack("<I")
                if size:
                    liquid = _liquid(reader, size)
            groups.append(_Group(bounds, flags, group_id, vertices, triangles, liquid))
        reader.expect(b"GBIH")
        if _bih(reader) != count:
            raise GeometryFormatError(f"{name}: group BIH count mismatch")
    reader.finish()
    return root_id, groups


class _Terrain:
    def __init__(self, data, name):
        reader = _Reader(data, name)
        header = reader.unpack("<4s10I")
        if header[0] != b"MAPS" or header[1] != MAP_VERSION:
            raise GeometryFormatError(f"{name}: requires MAPS version {MAP_VERSION}")
        self.build = header[2]
        self.area_id, self.areas = 0, None
        self.height = None
        self.v9, self.v8 = None, None
        self.height_encoding = None
        self.liquid, self.holes = None, None
        chunks = []
        for offset, size in zip(header[3::2], header[4::2]):
            if bool(offset) != bool(size) or offset and (offset < 44 or offset + size > len(data)):
                raise GeometryFormatError(f"{name}: invalid MAP chunk offset/size")
            if offset:
                if any(offset < end and offset + size > start for start, end in chunks):
                    raise GeometryFormatError(f"{name}: overlapping MAP chunks")
                chunks.append((offset, offset + size))
        if header[3]:
            r = _Reader(data[header[3]:header[3] + header[4]], name + ":AREA")
            r.expect(b"AREA")
            flags, self.area_id = r.unpack("<HH")
            if flags & ~1:
                raise GeometryFormatError(f"{name}: unknown area flags")
            if not flags & 1:
                self.areas = r.array(256, "<u2").reshape(16, 16)
            r.finish()
        if header[5]:
            r = _Reader(data[header[5]:header[5] + header[6]], name + ":MHGT")
            r.expect(b"MHGT")
            flags, low, high = r.unpack("<Iff")
            _finite((low, high), name)
            if flags & ~15 or flags & 6 == 6 or high < low:
                raise GeometryFormatError(f"{name}: invalid height flags/range")
            self.height = low
            self.height_encoding = "flat"
            if not flags & 1:
                dtype, maximum = ("<u2", 65535) if flags & 2 else ("u1", 255) if flags & 4 else ("<f4", None)
                self.v9 = r.array(129 * 129, dtype).reshape(129, 129)
                self.v8 = r.array(128 * 128, dtype).reshape(128, 128)
                if maximum:
                    self.v9 = self.v9.astype(float) * (high - low) / maximum + low
                    self.v8 = self.v8.astype(float) * (high - low) / maximum + low
                    self.height_encoding = "uint16" if flags & 2 else "uint8"
                else:
                    _finite(self.v9, name)
                    _finite(self.v8, name)
                    self.height_encoding = "float32"
            if flags & 8:
                r.take(36)  # flight minimum/maximum int16 bounds; not a ground surface
            r.finish()
        if header[7]:
            r = _Reader(data[header[7]:header[7] + header[8]], name + ":MLIQ")
            r.expect(b"MLIQ")
            flags, liquid_flags, entry, ox, oy, width, height, level = r.unpack("<BBH4Bf")
            # MLIQ includes the far vertex: an offset + size of 129 is valid.
            if flags & ~3 or ox + width > 129 or oy + height > 129:
                raise GeometryFormatError(f"{name}: invalid MAP liquid flags/bounds")
            _finite(level, name)
            entries, types, heights = None, None, None
            if not flags & 1:
                entries = r.array(256, "<u2").reshape(16, 16)
                types = r.array(256, "u1").reshape(16, 16)
            if not flags & 2:
                heights = r.array(width * height, "<f4").reshape(height, width)
                _finite(heights, name)
            self.liquid = (liquid_flags, entry, ox, oy, width, height, level, entries, types, heights)
            r.finish()
        if header[9]:
            r = _Reader(data[header[9]:header[9] + header[10]], name + ":holes")
            self.holes = r.array(256, "<u2").reshape(16, 16)
            r.finish()

    @staticmethod
    def indices(x, y):
        # Float32 intermediates match GridTerrainData, including tile boundaries.
        ux = float(np.float32(128) * (np.float32(32) - np.float32(x) / np.float32(GRID_SIZE)))
        uy = float(np.float32(128) * (np.float32(32) - np.float32(y) / np.float32(GRID_SIZE)))
        ix, iy = int(ux), int(uy)
        return ix & 127, iy & 127, ux - ix, uy - iy

    def sample(self, x, y):
        ix, iy, fx, fy = self.indices(x, y)
        area = self.area_id if self.areas is None else int(self.areas[ix >> 3, iy >> 3])
        hole = False
        if self.holes is not None:
            hole = bool(int(self.holes[ix // 8, iy // 8]) & (1 << ((ix % 8 // 2) * 4 + iy % 8 // 2)))
        height, normal = self.height, None
        if self.v9 is not None:
            if hole:
                height = None
            else:
                h1, h2 = float(self.v9[ix, iy]), float(self.v9[ix + 1, iy])
                h3, h4 = float(self.v9[ix, iy + 1]), float(self.v9[ix + 1, iy + 1])
                h5 = 2 * float(self.v8[ix, iy])
                if fx + fy < 1:
                    a, b, c = (h2 - h1, h5 - h1 - h2, h1) if fx > fy else (h5 - h1 - h3, h3 - h1, h1)
                else:
                    a, b, c = (h2 + h4 - h5, h4 - h2, h5 - h4) if fx > fy else (h4 - h3, h3 + h4 - h5, h5 - h4)
                height = a * fx + b * fy + c
                normal = np.array((a * 128 / GRID_SIZE, b * 128 / GRID_SIZE, 1.0))
                normal /= np.linalg.norm(normal)
        elif height is not None:
            normal = np.array((0.0, 0.0, 1.0))
        liquid = None
        if self.liquid:
            flags, entry, ox, oy, width, rows, level, entries, types, heights = self.liquid
            flags = flags if types is None else int(types[ix >> 3, iy >> 3])
            entry = entry if entries is None else int(entries[ix >> 3, iy >> 3])
            lx, ly = ix - oy, iy - ox
            if flags and 0 <= lx < rows and 0 <= ly < width:
                level = level if heights is None else float(heights[lx, ly])
                liquid = {"height": level, "entry_id": entry, "type_flags": flags, "source": "MAP"}
        return area, height, hole, normal, liquid


def _vertical_intersections(vertices, triangles, x, y, is_m2=False):
    """All intersections of an infinite Z-line, including downward ceilings."""
    if not len(triangles):
        return []
    tri = vertices[triangles]
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    e1, e2 = b - a, c - a
    denom = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    good = np.abs(denom) > 1e-8
    indices = np.flatnonzero(good)
    if not len(indices):
        return []
    qx, qy = x - a[good, 0], y - a[good, 1]
    u = (qx * e2[good, 1] - qy * e2[good, 0]) / denom[good]
    v = (e1[good, 0] * qy - e1[good, 1] * qx) / denom[good]
    inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
    indices = indices[inside]
    heights = a[indices, 2] + u[inside] * e1[indices, 2] + v[inside] * e2[indices, 2]
    normals = np.cross(e1[indices], e2[indices])
    if is_m2:
        normals *= -1  # TerrainBuilder::copyIndices reverses M2 collision winding.
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    return [(float(z), normal) for z, normal in zip(heights, normals)]


class Geometry:
    """Bounded caches of extracted static data, with source hashes per query."""

    def __init__(self, data_dir):
        self.data_dir = Path(data_dir).resolve()
        self._cache = OrderedDict()
        self._sources = {}
        self._contexts = {}
        self._cache_bytes = 0

    def _read(self, path, parser):
        path = Path(path)
        stat = path.stat()
        signature = (stat.st_size, stat.st_mtime_ns)
        key = str(path)
        if stat.st_size > MAX_FILE_SIZE:
            raise GeometryFormatError(f"{path.name}: exceeds {MAX_FILE_SIZE} byte inspection limit")
        entry = self._cache.get(key)
        if entry is not None and entry[0] == signature:
            self._cache.move_to_end(key)
            self._sources[key] = entry[2]
            return entry[1]
        data = path.read_bytes()
        if (path.stat().st_size, path.stat().st_mtime_ns) != signature:
            raise GeometryFormatError(f"{path.name}: changed during read")
        source = {"path": str(path), "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        self._sources[key] = source
        parsed = parser(data, path.name)
        if entry is not None:
            self._cache_bytes -= entry[2]["size"] * 2
        self._cache[key] = signature, parsed, source
        self._cache_bytes += len(data) * 2
        self._sources[key] = source
        while len(self._cache) > 32 or self._cache_bytes > 256 * 1024 * 1024:
            _, removed = self._cache.popitem(last=False)
            self._cache_bytes -= removed[2]["size"] * 2
        return parsed

    def wmo_context(self, surface, x, y, z):
        """Exact transformed bounds checks for a surface from the latest query.

        This gates WMO flags by the reference point's instance/local bounds.
        It is not the native GetLocationInfo MAYBE_INSIDE/ABOVE group resolver.
        """
        context = self._contexts.get((surface.get("spawn_id"), surface.get("group_id")))
        if context is None or surface.get("is_m2"):
            return {"available": False}
        spawn, group = context
        instance_bounds = spawn.world_bounds()
        point = np.asarray((x, y, z))
        local = spawn.to_local(point)
        low, high = group.bounds
        instance_inside = instance_bounds is None or bool(
            np.all(point >= instance_bounds[0]) and np.all(point <= instance_bounds[1]))
        horizontal_inside = bool(np.all(local[:2] >= low[:2]) and np.all(local[:2] <= high[:2]))
        return {"available": True, "instance_contains_reference": instance_inside,
                "group_contains_reference": bool(horizontal_inside and low[2] <= local[2] <= high[2]),
                "group_inside_or_above_lower_bound": bool(horizontal_inside and local[2] + 0.1 >= low[2]),
                "reference_below_group_top": bool(local[2] <= high[2]),
                "native_group_resolution_verified": False}

    @staticmethod
    def _tree(data, name):
        reader = _Reader(data, name)
        reader.expect(VMAP_MAGIC)
        tiled, = reader.unpack("<B")
        if tiled not in (0, 1):
            raise GeometryFormatError(f"{name}: invalid tiled marker")
        reader.expect(b"NODE")
        count = _bih(reader)
        reader.expect(b"GOBJ")
        spawns = [] if tiled else [_spawn(reader, name) for _ in range(count)]
        reader.finish()
        if len({spawn.spawn_id for spawn in spawns}) != len(spawns):
            raise GeometryFormatError(f"{name}: duplicate global spawn IDs")
        return bool(tiled), count, spawns

    @staticmethod
    def _tile(data, name, primitive_count):
        reader = _Reader(data, name)
        reader.expect(VMAP_MAGIC)
        count, = reader.unpack("<I")
        if count > (len(data) - 12) // 46:
            raise GeometryFormatError(f"{name}: invalid placement count")
        spawns = []
        for _ in range(count):
            spawn = _spawn(reader, name)
            index, = reader.unpack("<I")
            if index >= primitive_count:
                raise GeometryFormatError(f"{name}: placement references missing tree primitive")
            spawn.primitive_index = index
            spawns.append(spawn)
        reader.finish()
        return spawns

    @staticmethod
    def _tile_coord(value):
        return int(np.float32(32) - np.float32(value) / np.float32(GRID_SIZE))

    def inspect(self, map_id, x, y, radius=100):
        if not isinstance(map_id, int) or isinstance(map_id, bool) or not 0 <= map_id <= 0xFFFFFFFF:
            raise ValueError("map_id must be a nonnegative uint32 integer")
        if not all(math.isfinite(float(v)) for v in (x, y, radius)) or radius < 0 or radius > 2000:
            raise ValueError("coordinates/radius must be finite; radius must be in [0, 2000]")
        if abs(x) >= VMAP_MID or abs(y) >= VMAP_MID:
            raise ValueError("coordinates lie outside AzerothCore map bounds")
        self._sources = {}
        self._contexts = {}
        gx, gy = self._tile_coord(x), self._tile_coord(y)
        result = {"terrain_height": None, "terrain_area_id": None, "terrain_hole": None,
                  "terrain_normal": None, "terrain_slope_degrees": None, "terrain_liquid": None,
                  "collision_surfaces": [], "nearby_structures": [], "source_status": {}, "errors": []}
        terrain_path = self.data_dir / "maps" / f"{map_id:03}{gx:02}{gy:02}.map"
        try:
            terrain = self._read(terrain_path, _Terrain)
            area, height, hole, normal, liquid = terrain.sample(x, y)
            result.update(terrain_area_id=area, terrain_height=height, terrain_hole=hole, terrain_liquid=liquid)
            if normal is not None:
                result["terrain_normal"] = normal.tolist()
                result["terrain_slope_degrees"] = math.degrees(math.acos(float(normal[2])))
            result["source_status"]["MAP"] = "loaded"
            result["source_status"]["MAP_encoding"] = terrain.height_encoding
            result["source_status"]["MAP_height"] = "hole" if hole else "available" if height is not None else "missing"
        except FileNotFoundError:
            result["source_status"]["MAP"] = "missing"
        except (OSError, ValueError) as exc:
            result["source_status"]["MAP"] = "error"
            result["errors"].append(str(exc))
        tree_path = self.data_dir / "vmaps" / f"{map_id:03}.vmtree"
        vmap_error_start = len(result["errors"])
        try:
            tiled, count, spawns = self._read(tree_path, self._tree)
            result["source_status"]["VMAP"] = "loaded"
            result["source_status"]["VMAP_tiled"] = tiled
            if tiled:
                spawns = []
                xs = range(max(0, self._tile_coord(x + radius) - 1), min(63, self._tile_coord(x - radius) + 1) + 1)
                ys = range(max(0, self._tile_coord(y + radius) - 1), min(63, self._tile_coord(y - radius) + 1) + 1)
                loaded_tiles, missing_tiles = [], []
                for tx in xs:
                    for ty in ys:
                        path = self.data_dir / "vmaps" / f"{map_id:03}_{ty:02}_{tx:02}.vmtile"
                        try:
                            tile_spawns = self._read(path, lambda data, name: self._tile(data, name, count))
                            if any(spawn.primitive_index >= count for spawn in tile_spawns):
                                raise GeometryFormatError(f"{path.name}: cached placement references missing primitive")
                            spawns.extend(tile_spawns)
                            loaded_tiles.append(path.name)
                        except FileNotFoundError:
                            missing_tiles.append(path.name)
                        except (OSError, ValueError) as exc:
                            result["errors"].append(str(exc))
                result["source_status"]["VMAP_tiles_loaded"] = loaded_tiles
                result["source_status"]["VMAP_tiles_without_file"] = missing_tiles
            unique = {}
            for spawn in spawns:
                old = unique.get(spawn.spawn_id)
                if old is not None:
                    bounds_differ = (old.bounds is None) != (spawn.bounds is None) or (
                        old.bounds is not None and spawn.bounds is not None and
                        not np.array_equal(old.bounds, spawn.bounds))
                    if (old.name != spawn.name or old.flags != spawn.flags or old.adt_id != spawn.adt_id or
                            old.scale != spawn.scale or not np.array_equal(old.position, spawn.position) or
                            not np.array_equal(old.rotation, spawn.rotation) or bounds_differ):
                        raise GeometryFormatError(f"{spawn.source}: conflicting placement {spawn.spawn_id}")
                else:
                    unique[spawn.spawn_id] = spawn
            for spawn in unique.values():
                bounds = spawn.world_bounds()
                if bounds is not None:
                    distance = float(np.linalg.norm(np.maximum(np.maximum(bounds[0][:2] - (x, y),
                                                                           (x, y) - bounds[1][:2]), 0)))
                    if distance > radius:
                        continue
                else:
                    distance = None
                try:
                    root_id, groups = self._read(self.data_dir / "vmaps" / (spawn.name + ".vmo"), _model)
                    if bounds is None:
                        points = [spawn.to_world(group.vertices) for group in groups if len(group.vertices)]
                        if not points:
                            continue
                        bounds = (np.min([p.min(axis=0) for p in points], axis=0),
                                  np.max([p.max(axis=0) for p in points], axis=0))
                        distance = float(np.linalg.norm(np.maximum(np.maximum(bounds[0][:2] - (x, y),
                                                                               (x, y) - bounds[1][:2]), 0)))
                        if distance > radius:
                            continue
                    position = spawn.to_world(np.zeros(3))
                    metadata = {"model": spawn.name, "spawn_id": spawn.spawn_id, "adt_id": spawn.adt_id,
                                "root_wmo_id": root_id, "is_m2": spawn.is_m2, "source": "VMAP"}
                    result["nearby_structures"].append({**metadata, "position": position.tolist(),
                        "bounds": [v.tolist() for v in bounds], "distance_to_bounds": distance,
                        "rotation_degrees": spawn.rotation.tolist(), "scale": spawn.scale})
                    if distance > 0.00001:
                        continue
                    for group in groups:
                        low, high = group.bounds
                        corners = np.array([(a, b, c) for a in (low[0], high[0])
                                            for b in (low[1], high[1]) for c in (low[2], high[2])])
                        world_corners = spawn.to_world(corners)
                        group_world_bounds = world_corners.min(axis=0), world_corners.max(axis=0)
                        if (np.any(np.array((x, y)) < group_world_bounds[0][:2] - 0.001) or
                                np.any(np.array((x, y)) > group_world_bounds[1][:2] + 0.001)):
                            continue
                        world = spawn.to_world(group.vertices)
                        for z, normal in _vertical_intersections(world, group.triangles, x, y, spawn.is_m2):
                            upward = float(normal[2]) > 0
                            slope = math.degrees(math.acos(min(1.0, abs(float(normal[2])))))
                            liquid = None
                            if group.liquid is not None and not spawn.is_m2:
                                local = spawn.to_local((x, y, z + 0.1))
                                level = group.liquid.at(local)
                                if level is not None:
                                    world_level = spawn.to_world((local[0], local[1], level))[2]
                                    liquid = {"height": float(world_level), "entry_id": group.liquid.entry_id,
                                              "source": "VMAP"}
                            surface = {**metadata, "z": z, "normal": normal.tolist(), "slope_degrees": slope,
                                       "upward_facing": upward, "usable_floor": upward and slope <= 50,
                                       "group_id": group.group_id, "mogp_flags": group.mogp_flags, "liquid": liquid,
                                       "outdoor_flag": bool(group.mogp_flags & 8),
                                       "interior_flag": bool(group.mogp_flags & 0x2000),
                                       "wmo_bounds": [v.tolist() for v in bounds],
                                       "group_bounds_world": [v.tolist() for v in group_world_bounds],
                                       "orientation_note": "M2 winding reversed as in TerrainBuilder" if spawn.is_m2
                                       else "WMO collision winding"}
                            duplicate = next((s for s in result["collision_surfaces"] if
                                s["spawn_id"] == spawn.spawn_id and s["group_id"] == group.group_id and
                                s["upward_facing"] == upward and abs(s["z"] - z) <= 0.01), None)
                            if duplicate is None:
                                result["collision_surfaces"].append(surface)
                                self._contexts[(spawn.spawn_id, group.group_id)] = spawn, group
                except (OSError, ValueError) as exc:
                    result["errors"].append(str(exc))
        except FileNotFoundError:
            result["source_status"]["VMAP"] = "missing"
        except (OSError, ValueError) as exc:
            result["source_status"]["VMAP"] = "error"
            result["errors"].append(str(exc))
        if len(result["errors"]) > vmap_error_start and result["source_status"].get("VMAP") == "loaded":
            result["source_status"]["VMAP"] = "partial_error"
        result["collision_surfaces"].sort(key=lambda surface: (surface["z"], surface["spawn_id"], surface["group_id"]))
        result["nearby_structures"].sort(key=lambda model: (model["distance_to_bounds"], model["spawn_id"]))
        result["provenance"] = list(self._sources.values())
        result["limitations"] = [
            "Static extracted geometry; runtime GameObject states, transports and phase collision are absent.",
            "Nearby structures include collision-bearing models; decorative models without collision are absent.",
            "usable_floor is an upward collision face at <=50 degrees, not a clearance or reachability guarantee.",
            "WMO flags require WMOAreaTable/AreaTable DBC rules for the final indoor/outdoor classification."]
        return result
