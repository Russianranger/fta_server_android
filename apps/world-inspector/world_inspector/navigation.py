"""Read-only local support queries for AzerothCore mmap v20 / Detour v7.

The reader follows the layouts in MapDefines.h and DetourNavMesh.h, including
64-bit polygon references. It does not implement dtNavMeshQuery, runtime
obstacles, actor movement flags, swimming, transports, or off-mesh movement.
Local support is exact XY containment in the stored detail triangles, rather
than a nearest polygon-center guess. Serialized MMAP ground is evidence of
navigation support, not proof that a player or creature can reach a location.
"""

from collections import OrderedDict, deque
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import struct


GRID_SIZE = 533.3333
WRAPPER_SIZE = 56
MESH_HEADER_SIZE = 100
MAX_TILE_BYTES = 128 * 1024 * 1024
LIMITATIONS = [
    "Offline MMAP support; native Detour and runtime movement are not verified.",
    "No dynamic GameObject obstruction, creature movement filter, swimming, transport, or off-mesh query.",
    "MMAP geometry is simplified navigation geometry, not exact model collision geometry.",
]


class NavigationFormatError(ValueError):
    """An unsupported or inconsistent navigation file."""


def _world(vertex):
    # AzerothCore Detour coordinates are (world Y, world Z, world X).
    return vertex[2], vertex[0], vertex[1]


def _triangle_height(x, y, triangle):
    a, b, c = triangle
    denominator = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(denominator) < 1e-12:
        return None
    u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / denominator
    v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / denominator
    # This epsilon only absorbs floating-point errors on shared triangle edges.
    if min(u, v, 1.0 - u - v) < -1e-6:
        return None
    return u * a[2] + v * b[2] + (1.0 - u - v) * c[2]


@dataclass(frozen=True)
class Polygon:
    index: int
    vertices: tuple
    neighbors: tuple
    triangles: tuple
    flags: int
    area: int
    kind: int

    @property
    def ground(self):
        # Preserve all polygon types in inspection; only dry NAV_GROUND supports walking.
        return self.kind == 0 and bool(self.flags & 1) and not bool(self.flags & 14)


@dataclass(frozen=True)
class Tile:
    grid: tuple
    detour_grid: tuple
    polygons: tuple
    source: dict


def _read_tile(path, grid):
    if path.stat().st_size > MAX_TILE_BYTES:
        raise NavigationFormatError("Tile exceeds the read-only reader's size limit")
    data = path.read_bytes()
    if len(data) < WRAPPER_SIZE + MESH_HEADER_SIZE:
        raise NavigationFormatError("Truncated MMAP wrapper or Detour header")
    magic, detour_version, mmap_version, size = struct.unpack_from("<4I", data)
    if (magic, detour_version, mmap_version) != (0x4D4D4150, 7, 20):
        raise NavigationFormatError("Only AzerothCore mmap v20 / Detour v7 little-endian tiles are supported")
    if size != len(data) - WRAPPER_SIZE:
        raise NavigationFormatError("MMAP payload length does not match its wrapper")
    if data[16] not in (0, 1):
        raise NavigationFormatError("Invalid MMAP usesLiquids flag")
    h = struct.unpack_from("<15i10f", data, WRAPPER_SIZE)
    if (h[0], h[1]) != (0x444E4156, 7):
        raise NavigationFormatError("Unsupported Detour mesh magic or version")
    counts = h[6:15]
    if any(value < 0 or value > 2_000_000 for value in counts):
        raise NavigationFormatError("Invalid or excessive Detour counts")
    pc, vc, lc, dc, dvc, dtc, bvc, occ, off_base = counts
    if off_base > pc or dc != off_base or pc != off_base + occ:
        raise NavigationFormatError("Inconsistent ground/detail/off-mesh polygon counts")
    if not all(math.isfinite(value) for value in h[15:]):
        raise NavigationFormatError("Nonfinite Detour bounds or agent dimensions")
    if any(value < 0 for value in h[15:18]) or any(h[18 + i] > h[21 + i] for i in range(3)):
        raise NavigationFormatError("Invalid Detour bounds or agent dimensions")

    # dtLink is 16 bytes with this checkout's DT_POLYREF64, not the 12-byte variant.
    offset = WRAPPER_SIZE + MESH_HEADER_SIZE
    offsets = []
    for count, stride in ((vc, 12), (pc, 32), (lc, 16), (dc, 12), (dvc, 12),
                          (dtc, 4), (bvc, 16), (occ, 36)):
        offsets.append(offset)
        offset += count * stride
    if offset != len(data):
        raise NavigationFormatError("Detour array lengths do not match the 64-bit-reference layout")
    vo, po, _, do, dvo, dto, _, _ = offsets
    vertices = tuple(_world(v) for v in struct.iter_unpack("<3f", data[vo:po]))
    detail_vertices = tuple(_world(v) for v in struct.iter_unpack("<3f", data[dvo:dto]))
    if not all(math.isfinite(value) for vertex in vertices + detail_vertices for value in vertex):
        raise NavigationFormatError("Nonfinite Detour vertex")

    polygons = []
    for index in range(pc):
        p = struct.unpack_from("<I12HHBB", data, po + index * 32)
        count, packed = p[14:16]
        kind = packed >> 6
        if kind not in (0, 1) or not (2 <= count <= 6) or (kind == 0 and count < 3) or \
                (kind == 1 and count != 2):
            raise NavigationFormatError("Unsupported polygon type or vertex count")
        if (kind == 0) != (index < off_base):
            raise NavigationFormatError("Polygon type disagrees with off-mesh base")
        ids = p[1:1 + count]
        neighbors = p[7:7 + count]
        if any(vertex >= vc for vertex in ids):
            raise NavigationFormatError("Polygon vertex index is out of range")
        for neighbor in neighbors:
            if neighbor & 0x8000:
                if neighbor & 0x7FFF not in (0, 2, 4, 6):
                    raise NavigationFormatError("Unsupported external portal direction")
            elif neighbor > pc:
                raise NavigationFormatError("Polygon neighbor index is out of range")
        points = tuple(vertices[vertex] for vertex in ids)
        triangles = []
        if kind == 0:
            vb, tb, vn, tn = struct.unpack_from("<IIBB", data, do + index * 12)
            if vb + vn > dvc or tb + tn > dtc or tn == 0:
                raise NavigationFormatError("Detail mesh range or triangle count is invalid")
            for ti in range(tb, tb + tn):
                indices = struct.unpack_from("<4B", data, dto + ti * 4)[:3]
                if any(j >= count + vn for j in indices):
                    raise NavigationFormatError("Detail triangle vertex index is out of range")
                triangles.append(tuple(points[j] if j < count else detail_vertices[vb + j - count]
                                       for j in indices))
        polygons.append(Polygon(index, points, neighbors, tuple(triangles), p[13], packed & 63, kind))
    source = {
        "path": str(path.resolve()), "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data), "mmap_version": mmap_version, "detour_version": detour_version,
        "polygon_reference_bits": 64, "uses_liquids": bool(data[16]),
        "walkable_height": h[15], "walkable_radius": h[16], "walkable_climb": h[17],
        "off_mesh_connection_count": occ,
    }
    return Tile(grid, tuple(h[2:5]), tuple(polygons), source)


class Navigation:
    """Offline read-only navigation evidence, with bounded parsed-tile caching."""

    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self._cache = OrderedDict()

    def _tile(self, map_id, gx, gy):
        path = self.data_dir / "mmaps" / f"{map_id:03}{gx:02}{gy:02}.mmtile"
        stat = path.stat()
        key = str(path), stat.st_mtime_ns, stat.st_size
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        tile = _read_tile(path, (gx, gy))
        self._cache[key] = tile
        while len(self._cache) > 32:
            self._cache.popitem(last=False)
        return tile

    @staticmethod
    def _grid(x, y):
        return math.floor(32 - x / GRID_SIZE), math.floor(32 - y / GRID_SIZE)

    def inspect(self, map_id, x, y, z=None, radius=2, vertical_tolerance=2):
        """Return exact XY support surfaces and select by reference Z when supplied.

        ``radius`` loads neighboring tiles near seams; it never snaps the input
        point horizontally onto a polygon. ``vertical_tolerance`` is in yards.
        No reference Z means that multiple stacked ground surfaces remain ambiguous.
        """
        if not isinstance(map_id, int) or isinstance(map_id, bool) or not 0 <= map_id <= 0xFFFFFFFF:
            raise ValueError("map_id must be a nonnegative uint32")
        values = (x, y, radius, vertical_tolerance) if z is None else (x, y, z, radius, vertical_tolerance)
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values):
            raise ValueError("Coordinates and query limits must be finite numbers")
        if not 0 <= radius <= 128 or vertical_tolerance < 0:
            raise ValueError("radius must be 0..128 and vertical_tolerance must be nonnegative")
        result = {"status": "unknown", "walkable": None, "reason": "", "surfaces": [],
                  "selected": None, "sources": [], "errors": [], "limitations": list(LIMITATIONS),
                  "reference_z": z, "vertical_tolerance": vertical_tolerance,
                  "method": "exact_xy_detail_triangle_support"}
        gx, gy = self._grid(x, y)
        if not (0 <= gx < 64 and 0 <= gy < 64):
            result["reason"] = "coordinate_outside_azerothcore_grid"
            return result
        grids = {self._grid(px, py) for px in (x - radius, x, x + radius)
                 for py in (y - radius, y, y + radius)}
        grids = sorted((tx, ty) for tx, ty in grids if 0 <= tx < 64 and 0 <= ty < 64)
        for tx, ty in grids:
            try:
                tile = self._tile(map_id, tx, ty)
            except (OSError, NavigationFormatError, struct.error) as error:
                result["errors"].append({"tile": [tx, ty], "message": str(error),
                                         "path": str(self.data_dir / "mmaps" /
                                                     f"{map_id:03}{tx:02}{ty:02}.mmtile")})
                continue
            result["sources"].append(tile.source)
            for polygon in tile.polygons:
                heights = [_triangle_height(x, y, triangle) for triangle in polygon.triangles]
                heights = [height for height in heights if height is not None]
                if not heights:
                    continue
                if max(heights) - min(heights) > 0.05:
                    result["errors"].append({"tile": [tx, ty], "polygon": polygon.index,
                                             "message": "Overlapping detail triangles disagree on height"})
                    continue
                height = sum(heights) / len(heights)
                result["surfaces"].append({
                    "height": height, "ground": polygon.ground, "flags": polygon.flags,
                    "navigation_area": polygon.area, "polygon_type": polygon.kind,
                    "polygon_index": polygon.index, "tile": [tx, ty],
                    "detour_tile": list(tile.detour_grid), "source": tile.source["path"],
                    "reference_z_delta": None if z is None else height - z,
                })
        result["surfaces"].sort(key=lambda surface: surface["height"])
        grounds = [surface for surface in result["surfaces"] if surface["ground"]]
        supported = grounds if z is None else [surface for surface in grounds
                                               if abs(surface["height"] - z) <= vertical_tolerance]
        if z is None and supported:
            levels = []
            for surface in supported:
                if not levels or abs(levels[-1]["height"] - surface["height"]) > 0.05:
                    levels.append(surface)
            if len(levels) > 1:
                result["status"] = "available"
                result["reason"] = "multiple_ground_levels_require_reference_z"
                return result
        if supported:
            if z is not None:
                supported.sort(key=lambda surface: abs(surface["height"] - z))
                closest = supported[0]
                ties = [surface for surface in supported[1:]
                        if abs(abs(surface["height"] - z) - abs(closest["height"] - z)) <= 0.05
                        and abs(surface["height"] - closest["height"]) > 0.05]
                if ties:
                    result["status"] = "available"
                    result["reason"] = "equally_close_ground_levels_require_more_precise_reference_z"
                    return result
            result["status"] = "available"
            result["walkable"] = True
            result["selected"] = min(supported, key=lambda surface: abs(surface["height"] - z)
                                     if z is not None else surface["height"])
            result["reason"] = "ground_navigation_surface_contains_xy"
        elif result["errors"]:
            result["reason"] = "missing_or_unsupported_navigation_data"
        else:
            result["status"] = "available"
            result["walkable"] = False
            result["reason"] = "no_ground_navigation_support_at_reference_z" if z is not None else \
                "no_ground_navigation_support_at_xy"
        return result

    def path(self, map_id, start, end, max_tiles=16):
        """Bounded same-tile internal polygon corridor evidence.

        Cross-tile seams, off-mesh links, full Detour filters and movement remain
        unknown. A failed internal search does not prove two points unreachable.
        """
        if not isinstance(max_tiles, int) or not 1 <= max_tiles <= 64:
            raise ValueError("max_tiles must be 1..64")
        if len(start) != 3 or len(end) != 3:
            raise ValueError("start and end must be world (x, y, z) triples")
        a = self.inspect(map_id, *start, radius=0)
        b = self.inspect(map_id, *end, radius=0)
        result = {"status": "unknown", "connected": None, "reason": "", "corridor": [],
                  "start": a, "end": b, "native_path_verified": False,
                  "method": "offline_same_tile_internal_polygon_corridor",
                  "limitations": list(LIMITATIONS) + [
                      "Cross-tile portal reconstruction and off-mesh corridor search are deferred.",
                      "A polygon corridor is not a collision-checked movement path or a reachability proof."]}
        if a["walkable"] is not True or b["walkable"] is not True:
            result["reason"] = "endpoints_do_not_have_selected_ground_support"
            return result
        sa, sb = a["selected"], b["selected"]
        if sa["tile"] != sb["tile"]:
            result["reason"] = "cross_tile_query_requires_native_detour"
            return result
        tile = self._tile(map_id, *sa["tile"])
        target = sb["polygon_index"]
        todo = deque([sa["polygon_index"]])
        previous = {sa["polygon_index"]: None}
        while todo:
            current = todo.popleft()
            if current == target:
                corridor = [current]
                while previous[corridor[-1]] is not None:
                    corridor.append(previous[corridor[-1]])
                result.update(status="available", connected=True, reason="internal_ground_corridor_found",
                              corridor=[{"tile": sa["tile"], "polygon_index": index}
                                        for index in reversed(corridor)])
                return result
            if len(previous) > 100_000:
                result["reason"] = "polygon_search_budget_exceeded"
                return result
            polygon = tile.polygons[current]
            for edge, neighbor in enumerate(polygon.neighbors):
                if not neighbor or neighbor & 0x8000:
                    continue
                index = neighbor - 1
                target_polygon = tile.polygons[index]
                a_edge = polygon.vertices[edge], polygon.vertices[(edge + 1) % len(polygon.vertices)]
                shared_edge = any(
                    math.dist(a_edge[0], target_polygon.vertices[j]) <= 0.001 and
                    math.dist(a_edge[1], target_polygon.vertices[(j + 1) % len(target_polygon.vertices)]) <= 0.001
                    or math.dist(a_edge[1], target_polygon.vertices[j]) <= 0.001 and
                    math.dist(a_edge[0], target_polygon.vertices[(j + 1) % len(target_polygon.vertices)]) <= 0.001
                    for j in range(len(target_polygon.vertices)))
                if target_polygon.ground and shared_edge and index not in previous:
                    previous[index] = current
                    todo.append(index)
        result["reason"] = "no_internal_corridor_found_external_or_off_mesh_routes_unknown"
        return result
