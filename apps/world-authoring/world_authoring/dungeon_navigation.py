"""Bounded offline evidence from actual native-generated dungeon MMAP files.

Exact support and serialized external edge compatibility remain distinct from
native Detour queries, live collision, and actor reachability.
"""

import hashlib
import importlib.util
import math
from pathlib import Path
import re
import struct
import sys

from .dungeon_validation import _isolated
from .library import atomic_json, stable_id


_IMPLEMENTATION_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _mmap_params(data):
    if len(data) != 28:
        raise ValueError("native dtNavMeshParams must be exactly28 bytes")
    values = struct.unpack("<5f2i", data)
    # This checkout fixes DT_POLY_BITS=31 under DT_POLYREF64. MapBuilder's
    # signed int1<<31 serializes0x80000000; Detour's64-bit init does not derive
    # poly bits from maxPolys. Preserve both representations, never a guessed
    # positive signed capacity or a blanket acceptance of negative values.
    raw_polys = struct.unpack_from("<I", data, 24)[0]
    if (any(not math.isfinite(value) for value in values[:5]) or values[3] <= 0 or values[4] <= 0
            or values[5] <= 0 or not (values[6] > 0 or raw_polys == 0x80000000)):
        raise ValueError("native dtNavMeshParams dimensions/capacities invalid")
    return {"origin_detour": list(values[:3]), "tile_width": values[3], "tile_height": values[4],
            "max_tiles": values[5], "max_polys_raw_signed": values[6],
            "max_polys_uint32_bits": raw_polys, "polygon_reference_bits": 64,
            "max_polys_interpretation": "fixed31-bit polygon references" if raw_polys == 0x80000000
                                        else "positive serialized signed capacity"}


def _load_inspector(directory=None):
    roots = ([Path(directory)] if directory else
             [Path(__file__).resolve().parents[2] / name for name in ("world-inspector", "World Inspector")])
    path = next((root / "world_inspector/navigation.py" for root in roots
                 if (root / "world_inspector/navigation.py").is_file()), None)
    if path is None:
        raise ValueError("the existing World Inspector navigation reader is required")
    raw = path.read_bytes()
    name = "_authoring_navigation_" + hashlib.sha256(raw).hexdigest()[:16]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    if path.read_bytes() != raw:
        raise ValueError("navigation reader changed during import")
    return module, {"path": str(path.resolve()), "sha256": hashlib.sha256(raw).hexdigest()}


def _seam_candidates(portals, climb, coordinate_tolerance=0.005):
    """Match opposite external-edge spans, without inventing Detour links."""
    result = []
    opposite = {0: 4, 2: 6, 4: 0, 6: 2}
    for index, a in enumerate(portals):
        for b in portals[index + 1:]:
            if (a["direction"] != opposite[b["direction"]]
                    or sum(abs(a["grid"][axis] - b["grid"][axis]) for axis in range(2)) != 1):
                continue
            # Recast X is server Y; Recast Z is server X.
            constant = 1 if a["direction"] in (0, 4) else 0
            variable = 1 - constant
            av, bv = a["vertices_server"], b["vertices_server"]
            if (abs(av[0][constant] - av[1][constant]) > coordinate_tolerance
                    or abs(bv[0][constant] - bv[1][constant]) > coordinate_tolerance
                    or abs(av[0][constant] - bv[0][constant]) > coordinate_tolerance):
                continue
            low = max(min(v[variable] for v in av), min(v[variable] for v in bv))
            high = min(max(v[variable] for v in av), max(v[variable] for v in bv))
            if high - low <= coordinate_tolerance:
                continue  # A shared corner does not establish a usable opening.

            def height(vertices, value):
                delta = vertices[1][variable] - vertices[0][variable]
                if abs(delta) <= coordinate_tolerance:
                    return None
                fraction = (value - vertices[0][variable]) / delta
                return vertices[0][2] + fraction * (vertices[1][2] - vertices[0][2])

            heights = [(height(av, value), height(bv, value)) for value in (low, high)]
            if any(left is None or right is None for left, right in heights):
                continue
            delta = max(abs(left - right) for left, right in heights)
            maximum_climb = min(climb[tuple(a["grid"])], climb[tuple(b["grid"])])
            record = {"status": "geometrically_compatible_external_spans", "grid_a": a["grid"],
                      "grid_b": b["grid"], "overlap_yards": high - low,
                      "maximum_height_delta_yards": delta,
                      "within_serialized_climb": delta <= maximum_climb + coordinate_tolerance,
                      "serialized_climb_yards": maximum_climb, "native_link_verified": False,
                      "native_path_verified": False, "evidence_ids": [a["id"], b["id"]]}
            record["id"] = stable_id("mmap-seam", record)
            result.append(record)
    return result


def assess_mmaps(data_dir, map_id, points, *, inspector_directory=None, output_path=None, vertical_tolerance=0.75,
                 source_documents=()):
    """Read at most16 tiles and10000 explicit measured/authored XYZ samples.

    Point support is a measured sample result. A support percentage is never a
    claim about the complete floor area, a player's route, or collision detail.
    """
    if type(map_id) is not int or not 0 <= map_id <= 65535:
        raise ValueError("map_id must be an integer in0..65535")
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != _IMPLEMENTATION_SHA256:
        raise ValueError("offline assessment implementation changed after import")
    if (type(vertical_tolerance) not in (int, float) or not math.isfinite(vertical_tolerance)
            or not 0 <= vertical_tolerance <= 5):
        raise ValueError("vertical_tolerance must be finite in0..5 yards")
    points = list(points)
    if not 1 <= len(points) <= 10000:
        raise ValueError("MMAP assessment needs1..10000 explicit sample points")
    ids = set()
    for point in points:
        identifier, coordinates = point.get("id"), point.get("position_server")
        if not isinstance(identifier, str) or not identifier or identifier in ids:
            raise ValueError("sample points require unique nonempty string IDs")
        ids.add(identifier)
        if (not isinstance(coordinates, (list, tuple)) or len(coordinates) != 3
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in coordinates)):
            raise ValueError("sample points require finite canonical server XYZ coordinates")
    inspector, implementation = _load_inspector(inspector_directory)
    source_documents = list(source_documents)
    if len(source_documents) > 16:
        raise ValueError("at most16 source documents may be bound to an assessment")
    source_manifest = []
    for document in source_documents:
        path = Path(document).resolve()
        if path.stat().st_size > 16 * 1024 * 1024:
            raise ValueError("sample source document exceeds16MiB")
        source_manifest.append({"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    data_dir = Path(data_dir).resolve()
    params_path = data_dir / "mmaps" / f"{map_id:03}.mmap"
    if params_path.stat().st_size != 28:
        raise ValueError("native dtNavMeshParams must be exactly28 bytes")
    params_bytes = params_path.read_bytes()
    values = _mmap_params(params_bytes)
    parameter_source = {"id": "mmap-params:" + hashlib.sha256(params_bytes).hexdigest()[:32],
                        "path": str(params_path), "sha256": hashlib.sha256(params_bytes).hexdigest(),
                        **values}
    filename_pattern = re.compile(re.escape(f"{map_id:03}") + r"(\d{2})(\d{2})\.mmtile")
    files = sorted(path for path in (data_dir / "mmaps").glob(f"{map_id:03}*.mmtile")
                   if filename_pattern.fullmatch(path.name))
    if not 1 <= len(files) <= 16:
        raise ValueError("MMAP assessment requires1..16 actual selected-map tiles")
    tiles, portals, errors, climb = [], [], [], {}
    tile_ids = {}
    for path in files:
        match = filename_pattern.fullmatch(path.name)
        if match is None:
            raise ValueError("unexpected selected map tile filename")
        grid = tuple(int(value) for value in match.groups())
        if any(value >= 64 for value in grid):
            raise ValueError("tile filename grid is outside0..63")
        try:
            tile = inspector._read_tile(path, grid)
        except (OSError, ValueError, struct.error):
            errors.append({"path": str(path), "grid": list(grid), "reason": "unsupported_or_corrupt_tile"})
            continue
        identifier = f"mmap-tile:{map_id}:{grid[0]}:{grid[1]}:{tile.source['sha256'][:24]}"
        tile_ids[grid] = identifier
        dry = [polygon for polygon in tile.polygons if polygon.ground]
        climb[grid] = tile.source["walkable_climb"]
        header = struct.unpack_from("<15i10f", path.read_bytes(), inspector.WRAPPER_SIZE)
        record = {"id": identifier, "grid": list(grid), "detour_grid": list(tile.detour_grid),
                  "source": tile.source, "polygon_count": len(tile.polygons), "ground_polygon_count": len(dry),
                  "detail_triangle_count": sum(len(polygon.triangles) for polygon in tile.polygons),
                  "bounds_server": {"min": [header[20], header[18], header[19]],
                                    "max": [header[23], header[21], header[22]]},
                  "native_reachable": None}
        tiles.append(record)
        for polygon in dry:
            for edge, neighbor in enumerate(polygon.neighbors):
                if not neighbor & 0x8000:
                    continue
                portal = {"tile_id": identifier, "grid": list(grid), "polygon_index": polygon.index,
                          "edge_index": edge, "direction": neighbor & 0x7FFF,
                          "vertices_server": [list(polygon.vertices[edge]),
                                              list(polygon.vertices[(edge + 1) % len(polygon.vertices)])],
                          "evidence_ids": [identifier]}
                portal["id"] = stable_id("mmap-portal-edge", portal)
                portals.append(portal)
    navigation = inspector.Navigation(data_dir)
    samples = []
    for point in points:
        result = navigation.inspect(map_id, *point["position_server"], radius=0,
                                    vertical_tolerance=vertical_tolerance)
        selected = result.get("selected")
        record = {"source_point_id": point["id"], "position_server": list(point["position_server"]),
                  "source_evidence_ids": list(point.get("evidence_ids", [])),
                  "status": result["status"], "mmap_supported": result["walkable"], "reason": result["reason"],
                  "selected_height": selected["height"] if selected else None,
                  "selected_polygon_index": selected["polygon_index"] if selected else None,
                  "selected_grid": selected["tile"] if selected else None,
                  "native_reachable": None, "actor_reachable": None,
                  "evidence_ids": [tile_ids[tuple(selected["tile"])]] if selected else []}
        record["id"] = stable_id("mmap-sample", record)
        samples.append(record)
    seams = _seam_candidates(portals, climb)
    report = {"schema_version": 1, "status": "measured" if not errors else "incomplete",
              "map_id": map_id, "params": parameter_source, "implementation": implementation,
              "assessment_implementation_sha256": _IMPLEMENTATION_SHA256, "source_documents": source_manifest,
              "vertical_tolerance_yards": vertical_tolerance, "tiles": tiles, "tile_errors": errors,
              "external_portal_edges": portals, "geometric_seam_candidates": seams, "samples": samples,
              "summary": {"tile_count": len(tiles), "ground_polygons": sum(t["ground_polygon_count"] for t in tiles),
                          "sample_count": len(samples), "supported_samples": sum(s["mmap_supported"] is True
                                                                                    for s in samples),
                          "unsupported_samples": sum(s["mmap_supported"] is False for s in samples),
                          "unknown_samples": sum(s["mmap_supported"] is None for s in samples),
                          "external_portal_edges": len(portals), "geometric_seam_candidates": len(seams)},
              "native_reachable": None, "actor_reachable": None, "unknowns": [
                  "Matching external edge spans are candidate seams, not reconstructed native Detour links.",
                  "Samples do not measure whole-floor navigation coverage or actor routes.",
                  "Live dynamic collision, actor movement filters and off-mesh traversal remain untested.",
                  "A simplified MMAP surface is navigation support, not authoritative collision geometry."]}
    # Reject a receipt made from sources changing between header/support reads.
    for tile in tiles:
        if hashlib.sha256(Path(tile["source"]["path"]).read_bytes()).hexdigest() != tile["source"]["sha256"]:
            raise ValueError("MMAP tile changed during offline assessment")
    if (params_path.read_bytes() != params_bytes
            or hashlib.sha256(Path(implementation["path"]).read_bytes()).hexdigest() != implementation["sha256"]):
        raise ValueError("MMAP params or parser changed during offline assessment")
    if (hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != _IMPLEMENTATION_SHA256
            or any(hashlib.sha256(Path(item["path"]).read_bytes()).hexdigest() != item["sha256"]
                   for item in source_manifest)):
        raise ValueError("assessment code or bound sample source changed during measurement")
    report["id"] = stable_id("dungeon-offline-navigation", report)
    if output_path:
        target = _isolated(output_path)
        if target.exists():
            raise ValueError("offline navigation receipt is immutable; select a new output path")
        atomic_json(target, report)
    return report
