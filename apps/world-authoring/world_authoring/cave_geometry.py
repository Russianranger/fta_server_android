"""Measured WotLK WMO interiors, with conservative geometric placement queries.

Floor connectivity is a mesh observation. Portal links describe the WMO's
visibility structure. Neither is native navigation or actor reachability proof.
"""

import hashlib
import json
import math
import os
import statistics
import struct
import tempfile
from collections import defaultdict, deque
from pathlib import Path

from .coordinates import coordinate_manifest, model_local_to_server_matrix, server_to_noggit, transform_model_point
from .source_metrics import _chunks, _digest, _safe_cache, _strings

DEFAULT_PLACEMENT = {"kind": "WMO", "position": {"server": [0.0, 0.0, 0.0]},
                     "rotation": {"adt_euler_degrees": [0.0, 0.0, 0.0]}, "scale": 1.0}
_IMPLEMENTATION_HASH = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
_COORDINATES_HASH = hashlib.sha256(Path(__file__).with_name("coordinates.py").read_bytes()).hexdigest()
_SOURCE_READER_HASH = hashlib.sha256(Path(__file__).with_name("source_metrics.py").read_bytes()).hexdigest()


def _implementation_current():
    return (_digest(Path(__file__).read_bytes()) == _IMPLEMENTATION_HASH
            and _digest(Path(__file__).with_name("coordinates.py").read_bytes()) == _COORDINATES_HASH
            and _digest(Path(__file__).with_name("source_metrics.py").read_bytes()) == _SOURCE_READER_HASH)


def _atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         suffix=".tmp", delete=False) as output:
            temporary = Path(output.name)
            json.dump(value, output, separators=(",", ":"), sort_keys=True, allow_nan=False)
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def _vector(data, stride, fmt):
    if len(data) % stride:
        raise ValueError("array byte length is not divisible by its record size")
    values = list(struct.iter_unpack(fmt, data))
    if any(not math.isfinite(value) for row in values for value in row):
        raise ValueError("geometry contains non-finite values")
    return values


def _bounds(vertices):
    if not vertices:
        return None
    minimum = [min(point[axis] for point in vertices) for axis in range(3)]
    maximum = [max(point[axis] for point in vertices) for axis in range(3)]
    return {"min": minimum, "max": maximum, "dimensions_yards": [maximum[i] - minimum[i] for i in range(3)]}


def _normal(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    cross = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    length = math.sqrt(sum(value * value for value in cross))
    return ([value / length for value in cross], length / 2) if length > 1e-10 else (None, 0)


def collision_face(flags, material_id):
    """Match the local vmap4 WMO extractor's collision inclusion predicate."""
    render_face = bool(flags & 0x20) and not bool(flags & 0x04)
    return bool(flags & 0x08) or render_face or material_id == 255


def _parse_group(data, group_index, source, matrix, slope_limit):
    roots = {magic: payload for magic, _, payload in _chunks(data)}
    if roots.get("MVER") != struct.pack("<I", 17):
        raise ValueError("WotLK WMO MVER 17 required")
    header = roots.get("MOGP", b"")
    if len(header) < 68:
        raise ValueError("MOGP header truncated")
    nested = {magic: payload for magic, _, payload in _chunks(header, 68)} if len(header) > 68 else roots
    vertices_local = _vector(nested.get("MOVT", b""), 12, "<3f")
    if not vertices_local:
        raise ValueError("MOVT vertices missing")
    vertices = [transform_model_point(matrix, point) for point in vertices_local]
    indices = _vector(nested.get("MOVI", b""), 6, "<3H")
    materials = _vector(nested.get("MOPY", b""), 2, "<2B")
    if not indices or len(materials) != len(indices):
        raise ValueError("MOVI/MOPY triangle arrays missing or lengths disagree")
    if any(index >= len(vertices) for face in indices for index in face):
        raise ValueError("MOVI index outside vertex array")
    normals = _vector(nested.get("MONR", b""), 12, "<3f")
    unknowns = []
    if len(normals) != len(vertices):
        unknowns.append("MONR shading normals missing or disagree with vertex count")
    group_id = f"wmo-group:{_digest(data)}:{group_index}"
    triangles = []
    for index, (face, (flags, material_id)) in enumerate(zip(indices, materials)):
        normal, area = _normal(*(vertices[v] for v in face))
        collision = collision_face(flags, material_id)
        slope = math.degrees(math.acos(min(1, abs(normal[2])))) if normal else None
        category = "degenerate"
        if normal:
            if collision and normal[2] > 0 and slope <= slope_limit:
                category = "floor_candidate"
            elif collision and normal[2] < 0 and slope <= slope_limit:
                category = "ceiling"
            elif collision:
                category = "wall_or_steep_surface"
            else:
                category = "noncollision_visual"
        triangles.append({"id": f"{group_id}:triangle:{index}", "indices": list(face), "flags": flags,
                          "material_id": material_id, "collision": collision,
                          "render": material_id != 255 and bool(flags & 0x20),
                          "normal_server": normal, "slope_degrees": slope, "area_yards2": area,
                          "category": category,
                          "centroid_server": [sum(vertices[v][axis] for v in face) / 3 for axis in range(3)]})
    name_offset, description_offset, flags = struct.unpack_from("<3I", header)
    portal_start, portal_count = struct.unpack_from("<2H", header, 36)
    return {"id": group_id, "index": group_index, "source": {**source, "sha256": _digest(data)},
            "flags": flags, "outdoor": bool(flags & 8), "indoor": bool(flags & 0x2000),
            "name_offset": name_offset, "description_offset": description_offset,
            "portal_start": portal_start, "portal_count": portal_count, "bounds_server": _bounds(vertices),
            "vertices_local": [list(v) for v in vertices_local], "vertices_server": [list(v) for v in vertices],
            "shading_normals_local": [list(v) for v in normals], "triangles": triangles,
            "collision_triangle_count": sum(face["collision"] for face in triangles),
            "floor_triangle_count": sum(face["category"] == "floor_candidate" for face in triangles),
            "unknowns": unknowns}


def _floor_islands(groups):
    floors = {}
    edge_faces = defaultdict(list)
    for group in groups:
        vertices = group["vertices_server"]
        for face in group["triangles"]:
            if face["category"] != "floor_candidate":
                continue
            floors[face["id"]] = group, face
            points = [tuple(round(value, 5) for value in vertices[index]) for index in face["indices"]]
            for a, b in ((0, 1), (1, 2), (2, 0)):
                edge_faces[tuple(sorted((points[a], points[b])))].append(face["id"])
    adjacency = {face_id: set() for face_id in floors}
    boundaries = []
    for edge, faces in edge_faces.items():
        if len(faces) == 1:
            boundaries.append({"vertices_server": [list(v) for v in edge], "triangle_id": faces[0]})
        elif len(faces) == 2:
            adjacency[faces[0]].add(faces[1])
            adjacency[faces[1]].add(faces[0])
        # Non-manifold edges are not automatically considered traversable.
    remaining = set(floors)
    islands = []
    while remaining:
        first = min(remaining)
        pending = [first]
        ids = []
        remaining.remove(first)
        while pending:
            current = pending.pop()
            ids.append(current)
            for neighbor in sorted(adjacency[current]):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    pending.append(neighbor)
        points = [floors[face_id][1]["centroid_server"] for face_id in ids]
        boundary_points = [floors[face_id][0]["vertices_server"][index]
                           for face_id in ids for index in floors[face_id][1]["indices"]]
        area = sum(floors[face_id][1]["area_yards2"] * floors[face_id][1]["normal_server"][2] for face_id in ids)
        islands.append({"id": "floor-island:" + _digest(sorted(ids))[:24], "triangle_ids": sorted(ids),
                        "triangle_count": len(ids), "group_indices": sorted(set(floors[i][0]["index"] for i in ids)),
                        "projected_area_yards2": area, "bounds_server": _bounds(boundary_points),
                        "representative_server": points[len(points) // 2],
                        "confidence": "geometric", "native_reachable": None,
                        "unknowns": [("shared floor edges do not establish actor width, headroom, "
                                      "obstacles or native navigation")]})
    islands.sort(key=lambda island: (-island["projected_area_yards2"], island["id"]))
    return islands, {key: sorted(value) for key, value in adjacency.items()}, boundaries


def parse_cave(root_data, group_data, *, root_source=None, group_sources=None, placement=None,
               slope_limit_degrees=35.0, sample_spacing_yards=4.0, minimum_headroom_yards=2.5):
    """Read complete root/groups bytes into an evidence-backed geometric report."""
    if not 0 < slope_limit_degrees < 90 or not 0.5 <= sample_spacing_yards <= 20 or minimum_headroom_yards <= 0:
        raise ValueError("invalid geometry sampling settings")
    roots = {magic: payload for magic, _, payload in _chunks(root_data)}
    if roots.get("MVER") != struct.pack("<I", 17) or len(roots.get("MOHD", b"")) < 64:
        raise ValueError("WotLK WMO root MVER 17/MOHD required")
    header = roots["MOHD"]
    material_count, group_count, portal_count = struct.unpack_from("<3I", header)
    if group_count > 256:
        raise ValueError("WMO group count exceeds bounded analysis limit")
    placement = json.loads(json.dumps(placement or DEFAULT_PLACEMENT))
    matrix = model_local_to_server_matrix(placement)
    root_id = "wmo-root:" + _digest(root_data)
    unknowns = ["native Detour reachability and actor reachability are unmeasured",
                "embedded WMO doodads and dynamic collision are excluded from the static mesh analysis"]
    names = _strings(roots.get("MOGN", b""))
    groups = []
    for index in range(group_count):
        if index not in group_data:
            unknowns.append(f"group {index} source missing; geometry incomplete")
            continue
        try:
            group = _parse_group(group_data[index], index, (group_sources or {}).get(index, {}),
                                 matrix, slope_limit_degrees)
            group["name"] = names.get(group["name_offset"])
            groups.append(group)
        except (ValueError, UnicodeError, struct.error) as exc:
            unknowns.append(f"group {index}: {exc}")
    geometry_complete = len(groups) == group_count
    vertices = [point for group in groups for point in group["vertices_server"]]
    portals = []
    relations = []
    try:
        pvertices = _vector(roots.get("MOPV", b""), 12, "<3f")
        pinfos = _vector(roots.get("MOPT", b""), 20, "<2H4f")
        relations = _vector(roots.get("MOPR", b""), 8, "<2HhH")
        if len(pinfos) != portal_count:
            unknowns.append("MOHD/MOPT portal counts disagree")
        owners = defaultdict(set)
        for group in groups:
            start, count = group["portal_start"], group["portal_count"]
            if start + count > len(relations):
                unknowns.append(f"group {group['index']} portal relation slice invalid")
                continue
            for relation in relations[start:start + count]:
                portal, other_group, side, padding = relation
                if portal >= len(pinfos) or other_group >= group_count:
                    unknowns.append("portal relation references missing portal/group")
                    continue
                owners[portal].update([group["index"], other_group])
        for index, (start, count, nx, ny, nz, distance) in enumerate(pinfos):
            if count < 3 or start + count > len(pvertices):
                unknowns.append(f"portal {index} vertex slice invalid")
                continue
            points = [transform_model_point(matrix, point) for point in pvertices[start:start + count]]
            portals.append({"id": f"{root_id}:portal:{index}", "index": index,
                            "vertices_server": [list(p) for p in points],
                            "center_server": [statistics.fmean(p[axis] for p in points) for axis in range(3)],
                            "group_indices": sorted(owners[index]), "normal_local": [nx, ny, nz],
                            "plane_distance_local": distance, "bounds_server": _bounds(points),
                            "role": "visibility_portal", "native_reachable": None})
    except (ValueError, struct.error) as exc:
        unknowns.append(f"portals: {exc}")
    islands, adjacency, boundaries = _floor_islands(groups)
    island_for_face = {face_id: island["id"] for island in islands for face_id in island["triangle_ids"]}
    for group in groups:
        for face in group["triangles"]:
            face["floor_island_id"] = island_for_face.get(face["id"])
    group_flags = {group["index"]: group for group in groups}
    entrances = []
    for portal in portals:
        connected = [group_flags[i] for i in portal["group_indices"] if i in group_flags]
        if any(group["outdoor"] for group in connected) and any(group["indoor"] for group in connected):
            entrances.append({"id": portal["id"] + ":entrance-candidate", "portal_id": portal["id"],
                              "position_server": portal["center_server"], "confidence": "possible",
                              "evidence_ids": [portal["id"]] + [group["id"] for group in connected],
                              "unknowns": [("visibility portal between outdoor/indoor groups; "
                                            "physical entrance and traversal require validation")]})
    report = {"schema_version": 1, "status": "measured" if geometry_complete else "partial",
              "id": "cave-geometry:" + _digest({"root": root_id, "groups": [g["id"] for g in groups],
                                                "placement": placement, "slope": slope_limit_degrees,
                                                "spacing": sample_spacing_yards, "headroom": minimum_headroom_yards,
                                                "implementation": _IMPLEMENTATION_HASH,
                                                "coordinates": _COORDINATES_HASH,
                                                "reader": _SOURCE_READER_HASH,
                                                "source_provenance": root_source,
                                                "group_provenance": group_sources})[:32],
              "source": {**(root_source or {}), "id": root_id, "sha256": _digest(root_data)},
              "placement": placement, "coordinate_system": coordinate_manifest(),
              "model_local_to_server": matrix, "geometry_complete": geometry_complete,
              "material_count": material_count, "group_count": group_count, "bounds_server": _bounds(vertices),
              "groups": groups, "portals": portals, "entrance_candidates": entrances,
              "floor_islands": islands, "floor_adjacency": adjacency, "floor_boundary_edges": boundaries,
              "settings": {"slope_limit_degrees": slope_limit_degrees, "sample_spacing_yards": sample_spacing_yards,
                           "minimum_headroom_yards": minimum_headroom_yards},
              "unknowns": unknowns,
              "limits": ["floor islands use position-matched shared edges rounded to 0.00001 yard",
                         ("isolated floor islands may be shelves, rock tops or rooms; "
                          "none is labeled accessible or inaccessible"),
                         "triangle normals are measured winding normals; MONR shading normals are retained separately",
                         "portal graph is WMO visibility topology, not a navigation graph",
                         "walkable slope is a configurable geometric estimate, not native actor movement policy"]}
    query = CaveGeometry(report)
    samples = []
    box = report["bounds_server"]
    if box:
        x = math.ceil(box["min"][0] / sample_spacing_yards) * sample_spacing_yards
        while x <= box["max"][0]:
            y = math.ceil(box["min"][1] / sample_spacing_yards) * sample_spacing_yards
            while y <= box["max"][1]:
                samples.extend(query.floor_samples(x, y))
                y += sample_spacing_yards
            x += sample_spacing_yards
    report["floor_samples"] = samples
    report["summary"] = {"measured_groups": len(groups), "vertices": len(vertices),
                         "triangles": sum(len(group["triangles"]) for group in groups),
                         "collision_triangles": sum(group["collision_triangle_count"] for group in groups),
                         "floor_triangles": sum(group["floor_triangle_count"] for group in groups),
                         "floor_islands": len(islands), "floor_sample_count": len(samples),
                         "headroom_blocked_samples": sum(sample["geometry_headroom_ok"] is False for sample in samples),
                         "portal_count": len(portals), "entrance_candidate_count": len(entrances),
                         "native_reachable": None}
    return report


def _segment_distance(point, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    denominator = dx * dx + dy * dy
    amount = max(0, min(1, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / denominator)) if denominator else 0
    return math.hypot(point[0] - a[0] - amount * dx, point[1] - a[1] - amount * dy)


def _height(point, vertices):
    a, b, c = vertices
    determinant = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(determinant) < 1e-12:
        return None
    u = ((b[1] - c[1]) * (point[0] - c[0]) + (c[0] - b[0]) * (point[1] - c[1])) / determinant
    v = ((c[1] - a[1]) * (point[0] - c[0]) + (a[0] - c[0]) * (point[1] - c[1])) / determinant
    if min(u, v, 1 - u - v) < -1e-7:
        return None
    return u * a[2] + v * b[2] + (1 - u - v) * c[2]


class CaveGeometry:
    """Spatial mesh queries reusable across prop placement and camera planning."""

    def __init__(self, report):
        self.report = report
        self.cell_size = 8.0
        self.faces = {}
        self.grid = defaultdict(set)
        self.render_faces = {}
        self.render_grid = defaultdict(set)
        for group in report["groups"]:
            for face in group["triangles"]:
                if face["normal_server"] is None:
                    continue
                vertices = [group["vertices_server"][index] for index in face["indices"]]
                if face["collision"]:
                    self.faces[face["id"]] = face, vertices
                if face["render"]:
                    self.render_faces[face["id"]] = face, vertices
                bounds = _bounds(vertices)
                for x in range(math.floor(bounds["min"][0] / self.cell_size),
                               math.floor(bounds["max"][0] / self.cell_size) + 1):
                    for y in range(math.floor(bounds["min"][1] / self.cell_size),
                                   math.floor(bounds["max"][1] / self.cell_size) + 1):
                        if face["collision"]:
                            self.grid[x, y].add(face["id"])
                        if face["render"]:
                            self.render_grid[x, y].add(face["id"])

    def nearby_faces(self, x, y, radius=0, *, collision_only=True):
        ids = set()
        grid = self.grid if collision_only else self.render_grid
        faces = self.faces if collision_only else self.render_faces
        for ix in range(math.floor((x - radius) / self.cell_size), math.floor((x + radius) / self.cell_size) + 1):
            for iy in range(math.floor((y - radius) / self.cell_size), math.floor((y + radius) / self.cell_size) + 1):
                ids.update(grid.get((ix, iy), ()))
        return [faces[face_id] for face_id in sorted(ids)]

    def segment_visibility(self, start_server, end_server, *, collision_only=False):
        """Two-sided static triangle ray; embedded doodads/material alpha excluded."""
        direction = [end_server[i] - start_server[i] for i in range(3)]
        length = math.sqrt(sum(v * v for v in direction))
        if not length or not all(math.isfinite(v) for v in [*start_server, *end_server]):
            raise ValueError("visibility segment must have finite distinct endpoints")
        faces = {}
        steps = max(1, math.ceil(math.hypot(direction[0], direction[1]) / (self.cell_size / 2)))
        for index in range(steps + 1):
            t = index / steps
            for face, vertices in self.nearby_faces(start_server[0] + t * direction[0],
                                                     start_server[1] + t * direction[1],
                                                     collision_only=collision_only):
                faces[face["id"]] = face, vertices
        hits = []
        for face, vertices in faces.values():
            t = _ray_fraction(start_server, direction, vertices)
            if t is not None and 1e-5 < t < 1 - 1e-5:
                hits.append((t, face["id"]))
        nearest = min(hits) if hits else None
        return {"geometry_line_clear": False if nearest else True if self.report["geometry_complete"] else None,
                "distance_yards": length, "hit_triangle_id": nearest[1] if nearest else None,
                "hit_distance_yards": nearest[0] * length if nearest else None,
                "evidence_ids": [nearest[1]] if nearest else [group["id"] for group in self.report["groups"]],
                "mode": "collision_mesh" if collision_only else "render_flag_mesh",
                "native_line_of_sight": None,
                "unknowns": [("texture transparency, one-sided materials, embedded doodads "
                              "and dynamic blockers are excluded")]}

    def floor_samples(self, x, y, *, headroom=None, wall_probe=8.0):
        headroom = headroom or self.report["settings"]["minimum_headroom_yards"]
        hits = []
        near = self.nearby_faces(x, y)
        for face, vertices in near:
            if face["category"] != "floor_candidate":
                continue
            height = _height((x, y), vertices)
            if height is not None:
                hits.append((height, face))
        hits.sort(key=lambda hit: (hit[0], hit[1]["id"]))
        output = []
        for height, face in hits:
            if output and abs(output[-1]["floor_height_yards"] - height) < 0.01:
                output[-1]["evidence_ids"].append(face["id"])
                continue
            above = []
            for other, vertices in near:
                candidate = _height((x, y), vertices)
                if candidate is not None and candidate > height + 0.05:
                    above.append((candidate - height, other["id"]))
            clearance, ceiling_id = min(above) if above else (None, None)
            walls = []
            for other, vertices in self.nearby_faces(x, y, wall_probe):
                if other["category"] != "wall_or_steep_surface":
                    continue
                if max(v[2] for v in vertices) < height + 0.05 or min(v[2] for v in vertices) > height + headroom:
                    continue
                distance = 0 if _height((x, y), vertices) is not None else min(
                    _segment_distance((x, y), vertices[a], vertices[b]) for a, b in ((0, 1), (1, 2), (2, 0)))
                if distance <= wall_probe:
                    walls.append((distance, other["id"]))
            wall_distance, wall_id = min(walls) if walls else (None, None)
            evidence = [face["id"]] + ([ceiling_id] if ceiling_id else []) + ([wall_id] if wall_id else [])
            output.append({"id": "floor-sample:" + _digest({"report": self.report["id"], "x": x, "y": y,
                                                           "z": round(height, 6),
                                                           "island": face["floor_island_id"]})[:24],
                           "position_server": [x, y, height], "position_noggit": list(server_to_noggit(x, y, height)),
                           "floor_height_yards": height, "slope_degrees": face["slope_degrees"],
                           "floor_island_id": face["floor_island_id"], "ceiling_clearance_yards": clearance,
                           "geometry_headroom_ok": ((clearance is None or clearance >= headroom)
                                                    if self.report["geometry_complete"] else None),
                           "wall_distance_xy_yards": wall_distance,
                           "wall_distance_lower_bound_yards": wall_probe if wall_distance is None else wall_distance,
                           "evidence_ids": evidence, "native_reachable": None,
                           "unknowns": [("embedded doodads, dynamic objects, actor width "
                                         "and native path are unmeasured")]})
        return output

    def floor_at(self, x, y, near_z=None, max_height_difference=2.0):
        samples = self.floor_samples(x, y)
        if near_z is None:
            return max(samples, key=lambda sample: sample["floor_height_yards"], default=None)
        candidates = [sample for sample in samples
                      if abs(sample["floor_height_yards"] - near_z) <= max_height_difference]
        return min(candidates, key=lambda sample: abs(sample["floor_height_yards"] - near_z), default=None)

    def validate_footprint(self, center_server, radius_yards, *, height_yards=2.5, max_floor_variation=0.35):
        values = [*center_server, radius_yards, height_yards, max_floor_variation]
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
            raise ValueError("footprint dimensions and coordinates must be finite numbers")
        if len(center_server) != 3 or radius_yards <= 0 or height_yards <= 0 or max_floor_variation < 0:
            raise ValueError("footprint dimensions must be positive")
        x, y, z = center_server
        points = [(x, y)] + [(x + radius_yards * math.cos(i * math.pi / 4),
                             y + radius_yards * math.sin(i * math.pi / 4)) for i in range(8)]
        samples = [self.floor_at(px, py, z, max_floor_variation + 0.05) for px, py in points]
        reasons = []
        missing_support = any(sample is None for sample in samples)
        if missing_support:
            reasons.append("footprint samples lack a floor at the proposed elevation")
        known = [sample for sample in samples if sample]
        if len(set(sample["floor_island_id"] for sample in known)) > 1:
            reasons.append("footprint crosses separate observed floor islands")
        floor_variation = (max(sample["floor_height_yards"] for sample in known)
                           - min(sample["floor_height_yards"] for sample in known)) if known else 0
        if floor_variation > max_floor_variation:
            reasons.append("floor height variation exceeds the requested tolerance")
        blockers = []
        for face, vertices in self.nearby_faces(x, y, radius_yards):
            if (max(v[2] for v in vertices) <= z + max_floor_variation
                    or min(v[2] for v in vertices) >= z + height_yards):
                continue
            distance = 0 if _height((x, y), vertices) is not None else min(
                _segment_distance((x, y), vertices[a], vertices[b]) for a, b in ((0, 1), (1, 2), (2, 0)))
            if distance < radius_yards:
                blockers.append(face["id"])
        if blockers:
            reasons.append("proposed vertical footprint intersects static collision surfaces")
        low_ceiling = any(sample["ceiling_clearance_yards"] is not None
                          and sample["ceiling_clearance_yards"] < height_yards for sample in known)
        if low_ceiling:
            reasons.append("measured overhead collision is too low")
        known_failure = (blockers or len(set(sample["floor_island_id"] for sample in known)) > 1
                         or floor_variation > max_floor_variation or low_ceiling)
        plausible = False if known_failure or (missing_support and self.report["geometry_complete"]) else (
            None if missing_support or not self.report["geometry_complete"] else True)
        return {"geometry_plausible": plausible, "center_server": list(center_server), "radius_yards": radius_yards,
                "height_yards": height_yards, "sample_ids": [sample["id"] for sample in known],
                "support_samples": known,
                "evidence_ids": sorted(set(blockers + [e for sample in known for e in sample["evidence_ids"]])),
                "reasons": reasons, "native_reachable": None, "actor_reachable": None,
                "unknowns": ["nine support samples and conservative projected cylinder test are geometric estimates",
                             ("runtime collision, embedded doodads, actor navigation and interpolation "
                              "between support samples remain unmeasured")]}


def read_cave(reader, root_member, *, placement=None, slope_limit_degrees=35.0,
              sample_spacing_yards=4.0, minimum_headroom_yards=2.5, output_dir=None, cache_dir=None):
    if not _implementation_current():
        raise ValueError("cave implementation changed after import; restart analysis before reading or writing caches")
    root_data, root_source = reader.read(root_member)
    chunks = {magic: payload for magic, _, payload in _chunks(root_data)}
    if len(chunks.get("MOHD", b"")) < 64:
        raise ValueError("not a WMO root")
    count = struct.unpack_from("<I", chunks["MOHD"], 4)[0]
    if count > 256:
        raise ValueError("WMO group count exceeds bounded analysis limit")
    groups, sources = {}, {}
    for index in range(count):
        member = root_member[:-4] + f"_{index:03}.wmo"
        try:
            groups[index], sources[index] = reader.read(member)
        except FileNotFoundError:
            pass
    parameters = {"root_sha256": _digest(root_data), "root_source": root_source,
                  "groups": [{"index": index, "sha256": _digest(data), "source": sources[index]}
                             for index, data in sorted(groups.items())],
                  "missing_groups": [index for index in range(count) if index not in groups],
                  "placement": placement or DEFAULT_PLACEMENT, "slope_limit_degrees": slope_limit_degrees,
                  "sample_spacing_yards": sample_spacing_yards, "minimum_headroom_yards": minimum_headroom_yards,
                  "implementation": _IMPLEMENTATION_HASH, "coordinates": _COORDINATES_HASH,
                  "reader": _SOURCE_READER_HASH}
    output = _safe_cache(output_dir, [reader.client_data_dir]) if output_dir else None
    cache = (_safe_cache(cache_dir, [reader.client_data_dir]) if cache_dir
             else output / "analysis-cache" if output else None)
    target = cache / (_digest(parameters) + ".json") if cache else None
    report = None
    if target and target.is_file():
        try:
            envelope = json.loads(target.read_text(encoding="utf-8"))
            if (envelope.get("parameters") == parameters
                    and envelope.get("report_sha256") == _digest(envelope["report"])):
                report = envelope["report"]
        except (OSError, ValueError, TypeError, KeyError):
            pass
    if not _implementation_current():
        raise ValueError("cave implementation changed while reading sources/cache; restart analysis")
    if report is None:
        report = parse_cave(root_data, groups, root_source=root_source, group_sources=sources, placement=placement,
                            slope_limit_degrees=slope_limit_degrees, sample_spacing_yards=sample_spacing_yards,
                            minimum_headroom_yards=minimum_headroom_yards)
        if not _implementation_current():
            raise ValueError("cave implementation changed during analysis; derived result was not cached")
        if target:
            _atomic_json(target, {"parameters": parameters, "report_sha256": _digest(report), "report": report})
    if output_dir:
        target = output / (report["id"].replace(":", "-") + ".json")
        report["evidence_path"] = str(target)
        if not _implementation_current():
            raise ValueError("cave implementation changed before evidence persistence")
        _atomic_json(target, report)
    return report


def _ray_fraction(origin, direction, vertices):
    a, b, c = vertices
    edge1 = [b[i] - a[i] for i in range(3)]
    edge2 = [c[i] - a[i] for i in range(3)]
    cross = [direction[1] * edge2[2] - direction[2] * edge2[1],
             direction[2] * edge2[0] - direction[0] * edge2[2],
             direction[0] * edge2[1] - direction[1] * edge2[0]]
    determinant = sum(edge1[i] * cross[i] for i in range(3))
    if abs(determinant) < 1e-12:
        return None
    offset = [origin[i] - a[i] for i in range(3)]
    u = sum(offset[i] * cross[i] for i in range(3)) / determinant
    if u < -1e-7 or u > 1 + 1e-7:
        return None
    q = [offset[1] * edge1[2] - offset[2] * edge1[1], offset[2] * edge1[0] - offset[0] * edge1[2],
         offset[0] * edge1[1] - offset[1] * edge1[0]]
    v = sum(direction[i] * q[i] for i in range(3)) / determinant
    if v < -1e-7 or u + v > 1 + 1e-7:
        return None
    return sum(edge2[i] * q[i] for i in range(3)) / determinant


def interpret_cave(report):
    """Cautious room/route/ledge/placement interpretations from measured geometry."""
    if not report["floor_islands"]:
        return {"features": [], "unknowns": ["no collision-qualified upward floor island measured"]}
    main = report["floor_islands"][0]
    query = CaveGeometry(report)
    sample_groups = defaultdict(list)
    floor_group = {face["id"]: group["index"] for group in report["groups"] for face in group["triangles"]}
    for sample in report.get("floor_samples", []):
        if sample["floor_island_id"] == main["id"]:
            sample_groups[floor_group[sample["evidence_ids"][0]]].append(sample)
    features = [{"id": report["id"] + ":main-floor-network", "label": "connected floor network",
                 "confidence": "geometric", "evidence_ids": [main["id"]] + main["triangle_ids"],
                 "supporting_measurements": {"projected_area_yards2": main["projected_area_yards2"],
                                             "group_indices": main["group_indices"],
                                             "triangle_count": main["triangle_count"]},
                 "unknowns": ["actor width, embedded obstacles, runtime paths and dynamic collision are unmeasured"]}]
    group_area = {group["index"]: sum(face["area_yards2"] * face["normal_server"][2]
                                     for face in group["triangles"] if face["floor_island_id"] == main["id"])
                  for group in report["groups"]}
    largest = max(group_area, key=group_area.get)
    for group in report["groups"]:
        samples = sample_groups[group["index"]]
        if not samples or group["outdoor"]:
            continue
        points = [sample["position_server"] for sample in samples]
        dims = _bounds(points)["dimensions_yards"]
        broad = len(samples) >= 6 and min(dims[:2]) >= 12
        label = "primary chamber candidate" if broad and group["index"] == largest else (
            "secondary interior space" if broad else "interior corridor or bay")
        portals = [p["id"] for p in report["portals"] if group["index"] in p["group_indices"]]
        features.append({"id": report["id"] + f":interior-space:{group['index']}", "label": label,
                         "confidence": "possible", "evidence_ids": [group["id"], main["id"], *portals,
                                                                       *[s["id"] for s in samples]],
                         "supporting_measurements": {"group_name": group["name"], "sample_count": len(samples),
                                                     "floor_sample_extent_yards": dims,
                                                     "projected_main_floor_area_yards2": group_area[group["index"]],
                                                     "visibility_portal_degree": len(portals)},
                         "unknowns": [("WMO groups are rendering partitions; room boundaries "
                                       "and visual readability require captured review")]})
    ledges = [island for island in report["floor_islands"][1:]
              if island["bounds_server"]["min"][2] > main["bounds_server"]["max"][2] + 1]
    for island in ledges:
        features.append({"id": report["id"] + ":ledge:" + island["id"].split(":")[-1],
                         "label": "isolated elevated surface; possible ledge", "confidence": "possible",
                         "evidence_ids": [island["id"], *island["triangle_ids"]],
                         "supporting_measurements": {"projected_area_yards2": island["projected_area_yards2"],
                                                     "bounds_server": island["bounds_server"]},
                         "unknowns": [("disconnected mesh does not prove inaccessibility; "
                                       "jumping, climbing and external terrain are unmeasured")]})
    candidate_sites = []
    for sample in report.get("floor_samples", []):
        if sample["floor_island_id"] != main["id"] or sample["slope_degrees"] > 12:
            continue
        validation = query.validate_footprint(sample["position_server"], 1.0, height_yards=2.5, max_floor_variation=0.5)
        if validation["geometry_plausible"] is True:
            candidate_sites.append({"id": sample["id"] + ":placement-candidate",
                                    "position_server": sample["position_server"],
                                    "confidence": "geometric", "radius_yards": 1.0, "height_yards": 2.5,
                                    "evidence_ids": [sample["id"], *validation["evidence_ids"]],
                                    "validation": validation,
                                    "unknowns": validation["unknowns"]})
    return {"features": features, "placement_candidates": candidate_sites,
            "entrance_candidates": report["entrance_candidates"],
            "unknowns": ["focal hierarchy and visual beauty require interior captures",
                         "no surface is labeled native navigable or inaccessible without runtime evidence"]}


def write_cave_diagnostics(report, output_dir):
    """Top-down SVG of measured floor triangles and visibility portals with IDs."""
    import html
    output = _safe_cache(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    bounds = report["bounds_server"]
    if not bounds:
        raise ValueError("no cave bounds to visualize")
    scale = 6
    width = math.ceil(bounds["dimensions_yards"][0] * scale + 40)
    height = math.ceil(bounds["dimensions_yards"][1] * scale + 80)

    def point(p):
        return (20 + (p[0] - bounds["min"][0]) * scale, 50 + (bounds["max"][1] - p[1]) * scale)

    main_id = report["floor_islands"][0]["id"] if report["floor_islands"] else None
    lines = [(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
              f'viewBox="0 0 {width} {height}">'),
             '<rect width="100%" height="100%" fill="#111b29"/>',
             ('<text x="20" y="22" fill="white" font-family="sans-serif" font-size="14">'
              'Measured cave floors and visibility portals</text>'),
             ('<text x="20" y="40" fill="#b9c8d5" font-family="sans-serif" font-size="11">'
              'Diagnostic projection; native reachability unknown. Server X right, Y up.</text>')]
    for group in report["groups"]:
        for face in group["triangles"]:
            if face["category"] != "floor_candidate":
                continue
            positions = [point(group["vertices_server"][index]) for index in face["indices"]]
            coordinates = " ".join(f"{x:.2f},{y:.2f}" for x, y in positions)
            color = "#547a58" if face["floor_island_id"] == main_id else "#796090"
            lines.append(f'<polygon points="{coordinates}" fill="{color}" stroke="#b4c4b4" stroke-width="0.3" '
                         f'data-evidence-id="{html.escape(face["id"], quote=True)}"/>')
    for portal in report["portals"]:
        points = [point(p) for p in portal["vertices_server"]]
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        lines.append(f'<polygon points="{coords}" fill="none" stroke="#ffe5a4" stroke-width="3" '
                     f'data-evidence-id="{html.escape(portal["id"], quote=True)}"/>')
    for sample in report.get("floor_samples", []):
        if sample["floor_island_id"] == main_id:
            x, y = point(sample["position_server"])
            lines.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.7" fill="#91d9e8" '
                         f'data-evidence-id="{html.escape(sample["id"], quote=True)}"/>')
    lines.append("</svg>")
    target = output / "cave-floor-diagnostic.svg"
    target.write_text("\n".join(lines), encoding="utf-8")
    return str(target)
