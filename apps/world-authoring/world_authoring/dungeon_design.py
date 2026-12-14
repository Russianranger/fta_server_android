"""Original, editable dungeon topology with measured generated-mesh diagnostics.

No source cave geometry is copied. Native asset measurements remain attributed;
authored geometry, encounter intent and unmeasured runtime behavior stay distinct.
"""

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

from .cave_design import placement_footprint
from .cave_store import canonical
from .coordinates import model_local_to_server_matrix, transform_model_point
from .library import atomic_json, local_root, stable_id, validate_id


SCHEMA_VERSION = 1
FRAME = "server_axes_yards"


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _area(polygon):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(polygon, polygon[1:] + polygon[:1])) / 2


def _distance(point, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    denominator = dx * dx + dy * dy
    t = max(0, min(1, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / denominator)) if denominator else 0
    return math.dist(point[:2], [a[0] + t * dx, a[1] + t * dy])


def _inside(point, polygon):
    inside = False
    x, y = point[:2]
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        if _distance(point, a, b) < 1e-8:
            return True
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside


def _edges(polygon):
    return zip(polygon, polygon[1:] + polygon[:1])


def _key(point):
    return tuple(round(value, 8) for value in point[:2])


def _overlap(a, b):
    for polygon in (a, b):
        for first, second in _edges(polygon):
            normal = [first[1] - second[1], second[0] - first[0]]
            projection_a = [sum(point[k] * normal[k] for k in (0, 1)) for point in a]
            projection_b = [sum(point[k] * normal[k] for k in (0, 1)) for point in b]
            if max(projection_a) <= min(projection_b) + 1e-8 or max(projection_b) <= min(projection_a) + 1e-8:
                return False
    return True


def _edge_splits(a, b, c, d):
    u, v = [b[k] - a[k] for k in (0, 1)], [d[k] - c[k] for k in (0, 1)]
    denominator = u[0] * v[1] - u[1] * v[0]
    w = [c[k] - a[k] for k in (0, 1)]
    if abs(denominator) > 1e-10:
        t = (w[0] * v[1] - w[1] * v[0]) / denominator
        s = (w[0] * u[1] - w[1] * u[0]) / denominator
        return [max(0, min(1, t))] if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= s <= 1 + 1e-9 else []
    if abs(u[0] * w[1] - u[1] * w[0]) > 1e-8:
        return []
    length = sum(value * value for value in u)
    return [max(0, min(1, sum((p[k] - a[k]) * u[k] for k in (0, 1)) / length))
            for p in (c, d) if _distance(p, a, b) < 1e-8]


def union_boundary(polygons):
    """Exact segment arrangement for one connected polygon union without holes.

    Reject disconnected or branching boundaries rather than inventing a joining
    floor. No external geometry library or raster approximation is involved.
    """
    segments = set()
    for polygon in polygons:
        if _area(polygon) <= 0:
            raise ValueError("authored polygons must have positive area and counterclockwise winding")
        for a, b in _edges(polygon):
            if math.dist(a, b) < 1e-8:
                raise ValueError("zero-length layout edge")
            cuts = {0.0, 1.0}
            for other in polygons:
                for c, d in _edges(other):
                    cuts.update(_edge_splits(a, b, c, d))
            direction = [b[k] - a[k] for k in (0, 1)]
            length = math.hypot(*direction)
            left = [-direction[1] / length * 1e-5, direction[0] / length * 1e-5]
            ordered = sorted(cuts)
            for start, end in zip(ordered, ordered[1:]):
                if end - start < 1e-9:
                    continue
                midpoint = [a[k] + (start + end) / 2 * direction[k] for k in (0, 1)]
                inside_left = any(_inside([midpoint[k] + left[k] for k in (0, 1)], p) for p in polygons)
                inside_right = any(_inside([midpoint[k] - left[k] for k in (0, 1)], p) for p in polygons)
                if inside_left and not inside_right:
                    segments.add((_key([a[k] + start * direction[k] for k in (0, 1)]),
                                  _key([a[k] + end * direction[k] for k in (0, 1)])))
    following = {}
    for a, b in segments:
        if a in following and following[a] != b:
            raise ValueError("branching authored boundary")
        following[a] = b
    if not following:
        raise ValueError("empty floor union")
    start, boundary = min(following), []
    current = start
    for _ in range(len(following)):
        boundary.append(list(current))
        if current not in following:
            raise ValueError("open authored boundary")
        current = following[current]
        if current == start:
            break
    if current != start or len(boundary) != len(following):
        raise ValueError("dungeon floor must be one connected union without unsupported holes")
    return boundary


def triangulate(polygon):
    """Ear clipping of the exact concave floor boundary, preserving clockwise tests."""
    polygon = deepcopy(polygon)
    while len(polygon) > 3:
        collinear = next((i for i in range(len(polygon)) if abs(_cross(
            polygon[i - 1], polygon[i], polygon[(i + 1) % len(polygon)])) < 1e-8), None)
        if collinear is None:
            break
        polygon.pop(collinear)
    indices, triangles = list(range(len(polygon))), []
    while len(indices) > 3:
        for j, current in enumerate(indices):
            previous, following = indices[j - 1], indices[(j + 1) % len(indices)]
            a, b, c = polygon[previous], polygon[current], polygon[following]
            if _cross(a, b, c) <= 1e-9:
                continue
            blocked = any(all(value >= -1e-9 for value in (_cross(a, b, polygon[k]),
                _cross(b, c, polygon[k]), _cross(c, a, polygon[k])))
                for k in indices if k not in (previous, current, following))
            if blocked:
                continue
            triangles.append([a, b, c])
            indices.pop(j)
            break
        else:
            raise ValueError("floor triangulation cannot resolve this authored boundary")
    triangles.append([polygon[k] for k in indices])
    return triangles


def _strip(a, b, width):
    length = math.dist(a, b)
    normal = [-(b[1] - a[1]) / length * width / 2, (b[0] - a[0]) / length * width / 2]
    return [[a[k] - normal[k] for k in (0, 1)], [b[k] - normal[k] for k in (0, 1)],
            [b[k] + normal[k] for k in (0, 1)], [a[k] + normal[k] for k in (0, 1)]]


def _floor_z(x, y):
    return -0.02 * x + max(0, min(0.55, (x - 96) * 0.11))


def _group(identifier, role):
    return {"id": identifier, "surface_role": role, "vertices_server": [], "triangles": [],
            "triangle_material_ids": [], "uvs_blender": [], "normals_server": [], "triangle_evidence_ids": []}


def _face(group, points, material, uvs, geometry_id):
    a, b, c = points
    u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
    normal = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    length = math.sqrt(sum(value * value for value in normal))
    if length < 1e-9:
        raise ValueError("degenerate generated triangle")
    normal = [value / length for value in normal]
    start = len(group["vertices_server"])
    group["vertices_server"].extend(points)
    group["uvs_blender"].extend(uvs)
    group["normals_server"].extend([normal] * 3)
    group["triangles"].append([start, start + 1, start + 2])
    group["triangle_material_ids"].append(material)
    group["triangle_evidence_ids"].append(f"{geometry_id}:{group['id']}:triangle:{len(group['triangles']) - 1}")


def _refine(triangles, max_edge):
    """Conforming midpoint refinement: both sides of every split edge agree."""
    for _ in range(12):
        marked = {tuple(sorted((_key(a), _key(b)))) for triangle in triangles for a, b in _edges(triangle)
                  if math.dist(a, b) > max_edge + 1e-8}
        if not marked:
            return triangles
        refined = []
        for triangle in triangles:
            flags = [tuple(sorted((_key(a), _key(b)))) in marked for a, b in _edges(triangle)]
            if not any(flags):
                refined.append(triangle)
                continue
            count = sum(flags)
            if count in (1, 2):
                start = next(i for i in range(3) if flags[i] and (count == 1 or flags[(i + 1) % 3]))
                a, b, c = [triangle[(start + i) % 3] for i in range(3)]
            else:
                a, b, c = triangle
            ab = [(a[k] + b[k]) / 2 for k in (0, 1)]
            bc = [(b[k] + c[k]) / 2 for k in (0, 1)]
            ca = [(c[k] + a[k]) / 2 for k in (0, 1)]
            if count == 1:
                refined.extend([[a, ab, c], [ab, b, c]])
            elif count == 2:
                refined.extend([[ab, b, bc], [a, ab, bc], [a, bc, c]])
            else:
                refined.extend([[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]])
        triangles = refined
    raise ValueError("authored surface refinement did not converge within the bounded budget")


def _ledge_faces(face):
    polygons = [face]
    for breakpoint in (96, 101):
        clipped = []
        for polygon in polygons:
            if min(point[0] for point in polygon) >= breakpoint or max(point[0] for point in polygon) <= breakpoint:
                clipped.append(polygon)
                continue
            for side in (-1, 1):
                half = []
                for a, b in _edges(polygon):
                    inside_a, inside_b = side * (a[0] - breakpoint) >= 0, side * (b[0] - breakpoint) >= 0
                    if inside_a:
                        half.append(a)
                    if inside_a != inside_b:
                        t = (breakpoint - a[0]) / (b[0] - a[0])
                        half.append([breakpoint, a[1] + t * (b[1] - a[1])])
                cleaned = [point for i, point in enumerate(half) if _key(point) != _key(half[i - 1])]
                if len(cleaned) >= 3 and _area(cleaned) > 1e-10:
                    clipped.append(cleaned)
        polygons = clipped
    return [[polygon[0], polygon[i], polygon[i + 1]] for polygon in polygons for i in range(1, len(polygon) - 1)]


def _bar(group, a, b, width, depth, geometry_id):
    direction = [b[k] - a[k] for k in range(3)]
    length = math.sqrt(sum(value * value for value in direction))
    axis = [value / length for value in direction]
    tangent = [1, 0, 0] if abs(axis[2]) > .9 else [-axis[1], axis[0], 0]
    tangent_length = math.sqrt(sum(value * value for value in tangent))
    tangent = [value / tangent_length for value in tangent]
    vertical = [axis[1] * tangent[2] - axis[2] * tangent[1],
                axis[2] * tangent[0] - axis[0] * tangent[2], axis[0] * tangent[1] - axis[1] * tangent[0]]
    vertices = [[p[k] + tangent[k] * s * width / 2 + vertical[k] * t * depth / 2 for k in range(3)]
                for p in (a, b) for s, t in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    for face in ([0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]):
        points = [vertices[index] for index in face]
        # Sample the measured native atlas's metal border; do not repeat its crate X on supports.
        uvs = [[.025, .05], [.11, .05], [.11, max(.15, length / 3)], [.025, max(.15, length / 3)]]
        for indices in ([0, 1, 2], [0, 2, 3]):
            _face(group, [points[i] for i in indices], 3, [uvs[i] for i in indices], geometry_id)


def build_dungeon_mesh(plan):
    validate_dungeon_plan(plan)
    polygons = [row["polygon_server_xy"] for row in plan["regions"]]
    for corridor in plan["corridors"]:
        polygons.extend(_strip(a, b, corridor["width_yards"]) for a, b in zip(
            corridor["centerline_server_xy"], corridor["centerline_server_xy"][1:]))
        for x, y in corridor["centerline_server_xy"][1:-1]:
            radius = corridor["width_yards"] * .55
            polygons.append([[x + math.cos(i * math.pi / 4) * radius,
                              y + math.sin(i * math.pi / 4) * radius] for i in range(8)])
    boundary = union_boundary(polygons)
    construction_id = stable_id("authored-dungeon-construction", [polygons, plan["construction"]])
    geometry_id = construction_id
    floor, roof, walls = [_group("cindervein-" + role, role) for role in ("floor", "roof", "walls")]

    def ceiling(x, y):
        distance = min(_distance([x, y], a, b) for a, b in _edges(boundary))
        arch = (2.3 * (1 - math.exp(-(distance / 4) ** 2)) if plan["construction"].get("smooth_vault")
                else min(2.3, distance * 0.38))
        return _floor_z(x, y) + 6.2 + arch + max(0, x - 65) * 0.025

    triangles = triangulate(boundary)
    if plan["construction"].get("refinement_max_edge_yards"):
        triangles = _refine(triangles, plan["construction"]["refinement_max_edge_yards"])
    for triangle in triangles:
        a, b, c = triangle
        ab, bc, ca = [[(p[k] + q[k]) / 2 for k in (0, 1)] for p, q in [(a, b), (b, c), (c, a)]]
        faces = [[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]]
        if plan["construction"].get("conform_ledge"):
            faces = [piece for face in faces for piece in _ledge_faces(face)]
        for face in faces:
            points = [[x, y, _floor_z(x, y)] for x, y in face]
            material = 0
            center = [sum(point[k] for point in face) / 3 for k in (0, 1)]
            if plan.get("surface_details"):
                if 46 <= center[0] <= 59 and center[1] >= 27:
                    material = 4
                elif center[0] >= 96:
                    material = 1
            scale = plan["construction"]["texture_scale_yards"]["floor"]
            _face(floor, points, material, [[x / scale, y / scale] for x, y in face], geometry_id)
            reverse = list(reversed(face))
            _face(roof, [[x, y, ceiling(x, y)] for x, y in reverse], 2,
                  [[x / 5, y / 5] for x, y in reverse], geometry_id)
            if plan["construction"].get("smooth_vault"):
                for offset, (x, y) in enumerate(reverse):
                    h = .05
                    dx = (ceiling(x + h, y) - ceiling(x - h, y)) / (2 * h)
                    dy = (ceiling(x, y + h) - ceiling(x, y - h)) / (2 * h)
                    normal = [dx, dy, -1]
                    magnitude = math.sqrt(sum(value * value for value in normal))
                    roof["normals_server"][-3 + offset] = [value / magnitude for value in normal]
    for edge_index, (a, b) in enumerate(_edges(boundary)):
        if abs(a[0] + 8) < 1e-6 and abs(b[0] + 8) < 1e-6:
            continue  # Actual entrance gap, never a transparent wall.
        distance = math.dist(a, b)
        count = max(1, math.ceil(distance / 5))
        outward = [(b[1] - a[1]) / distance, -(b[0] - a[0]) / distance]
        rings = []
        for i in range(count + 1):
            x, y = [a[k] + (b[k] - a[k]) * i / count for k in (0, 1)]
            # Outward middle facets avoid intruding into protected floor space.
            recession = 0 if i in (0, count) else (0.2, 0.55, 0.35)[(edge_index + i) % 3]
            rings.append([[x, y, _floor_z(x, y)],
                          [x + outward[0] * recession, y + outward[1] * recession,
                           _floor_z(x, y) + (ceiling(x, y) - _floor_z(x, y)) * 0.48],
                          [x, y, ceiling(x, y)]])
        for i in range(count):
            for ring in range(2):
                p, q, r, s = rings[i][ring], rings[i + 1][ring], rings[i + 1][ring + 1], rings[i][ring + 1]
                u0, u1 = i / count * distance / 4, (i + 1) / count * distance / 4
                v0, v1 = ring * 0.8, (ring + 1) * 0.8
                _face(walls, [p, r, q], 1, [[u0, v0], [u1, v1], [u1, v0]], geometry_id)
                _face(walls, [p, s, r], 1, [[u0, v0], [u0, v1], [u1, v1]], geometry_id)
    groups = [floor, roof, walls]
    if plan.get("structures"):
        if 3 not in {material["material_id"] for material in plan["materials"]}:
            raise ValueError("structural support material3 is not bound to a verified native texture")
        supports = _group("cindervein-supports", "supports")
        for frame in plan["structures"]:
            x, y = frame["center_server_xy"]
            dx, dy = frame["hall_axis_xy"]
            length = math.hypot(dx, dy)
            normal = [-dy / length, dx / length]
            posts = [[x + normal[0] * sign * frame["half_span_yards"],
                      y + normal[1] * sign * frame["half_span_yards"]] for sign in (-1, 1)]
            tops = []
            for px, py in posts:
                base = _floor_z(px, py) + .01
                top = [px, py, base + frame["height_yards"]]
                _bar(supports, [px, py, base], top, .35, .4, geometry_id)
                tops.append(top)
            _bar(supports, tops[0], tops[1], .38, .4, geometry_id)
        groups.append(supports)
    geometry_id = stable_id("authored-dungeon-geometry", {
        "groups": [{key: group[key] for key in ("vertices_server", "triangles", "triangle_material_ids",
                                                 "uvs_blender", "normals_server")} for group in groups],
        "materials": plan["materials"]})
    for group in groups:
        group["triangle_evidence_ids"] = [f"{geometry_id}:{group['id']}:triangle:{index}"
                                          for index in range(len(group["triangles"]))]
    result = {"schema_version": 1, "id": geometry_id, "construction_id": construction_id,
              "name": plan["name"], "coordinate_frame": FRAME,
              "source_profile": "original authored dungeon geometry; no measured cave geometry reused",
              "floor_boundary_server_xy": boundary, "groups": groups,
              "materials": deepcopy(plan["materials"]), "publication_allowed": False,
              "native_reachable": None, "actor_reachable": None,
              "entrance_opening": {"x": -8, "y_range": [-3, 3], "height_yards": 6.2},
              "summary": {"floor_area_square_yards": _area(boundary),
                          "vertices": sum(len(g["vertices_server"]) for g in groups),
                          "triangles": sum(len(g["triangles"]) for g in groups),
                          "connected_floor_components": 1, "actual_source_cave_meshes": 0}}
    if result["summary"]["vertices"] > 60000 or result["summary"]["triangles"] > 60000:
        raise ValueError("generated mesh exceeds native prototype budget")
    return result


def floor_at(mesh, x, y, *, surface_role="floor"):
    for group in mesh["groups"]:
        if group["surface_role"] != surface_role:
            continue
        for index, face in enumerate(group["triangles"]):
            a, b, c = [group["vertices_server"][i] for i in face]
            denominator = _cross(a, b, c)
            weights = [_cross([x, y], b, c) / denominator, _cross(a, [x, y], c) / denominator]
            weights.append(1 - sum(weights))
            if min(weights) >= -1e-8:
                return {"id": stable_id("authored-" + surface_role + "-sample", [mesh["id"], x, y]),
                        "position_server": [x, y, sum(p[2] * w for p, w in zip([a, b, c], weights))],
                        "evidence_ids": [group["triangle_evidence_ids"][index]], "native_reachable": None,
                        "basis": "barycentric height on the generated " + surface_role + " triangle"}
    return None


def validate_dungeon_plan(plan):
    validate_id(plan.get("id"))
    if plan.get("schema_version") != 1 or plan.get("coordinate_frame") != FRAME:
        raise ValueError("dungeon requires schema1 and canonical server-yard coordinates")
    if plan.get("publication_allowed") is not False or plan.get("active_world") is not False:
        raise ValueError("dungeon prototype cannot authorize live publication")
    if len(plan.get("regions", [])) < 4 or len(plan.get("materials", [])) < 3:
        raise ValueError("dungeon needs entrance, two encounters, boss and source material bindings")
    for row in plan["regions"]:
        if _area(row["polygon_server_xy"]) <= 0 or not row.get("purpose"):
            raise ValueError("region needs a purposeful positive-area polygon")
    ids = [row["material_id"] for row in plan["materials"]]
    if len(set(ids)) != len(ids) or not {0, 1, 2}.issubset(ids):
        raise ValueError("floor/wall/roof native material IDs must be unique and complete")
    for row in plan["materials"]:
        if type(row["material_id"]) is not int or not 0 <= row["material_id"] <= 254:
            raise ValueError("native material ID out of range")
        if not row.get("texture_member") or len(row.get("source_sha256", "")) != 64 or not row.get("evidence_ids"):
            raise ValueError("material needs an actual attributed native texture member/hash")
    json.dumps(plan, allow_nan=False)
    return plan


def _measurement_binding(obj, mesh):
    return stable_id("placement-measurement-binding", {
        "geometry_id": mesh["id"], "source_member": obj["source_member"], "source_sha256": obj["source_sha256"],
        "source_static_bounds_model_local": obj.get("source_static_bounds_model_local"),
        "position": obj["position"], "rotation": obj["rotation"], "scale": obj["scale"]})


def _refresh_object(obj, mesh, asset=None, *, ground=False):
    updated = deepcopy(obj)
    if asset is not None:
        if asset["asset_path"] != obj["source_member"] or asset["source"]["member_sha256"] != obj["source_sha256"]:
            raise ValueError("edited placement source identity differs from the verified palette")
        updated["source_static_bounds_model_local"] = deepcopy(asset["static_vertex_bounds_model_local"])
        updated["source_evidence_id"] = asset["evidence_id"]
    bounds = updated.get("source_static_bounds_model_local")
    if not bounds or not updated.get("source_evidence_id"):
        raise ValueError("refresh needs attributed measured static source bounds, not a cached world footprint")
    measured_asset = {"static_vertex_bounds_model_local": bounds, "evidence_id": updated["source_evidence_id"]}
    footprint = placement_footprint(updated, measured_asset)
    polygon = footprint["polygon_server_xy"]
    center = [sum(point[k] for point in polygon) / 4 for k in (0, 1)]
    probes = [center] + polygon + [[(a[k] + b[k]) / 2 for k in (0, 1)] for a, b in _edges(polygon)]
    samples = [floor_at(mesh, *point) for point in probes]
    if ground:
        if any(sample is None for sample in samples):
            raise ValueError("cannot automatically ground a prop whose measured footprint leaves the floor")
        updated["position"]["server"][2] = (
            max(sample["position_server"][2] for sample in samples) - bounds["minimum"][2] * obj["scale"] + .01)
        footprint = placement_footprint(updated, measured_asset)
    updated["footprint"], updated["floor_support_samples"] = footprint, samples
    updated["measurement_binding"] = _measurement_binding(updated, mesh)
    return updated


def refresh_dungeon_placements(plan, mesh, palette, *, ground=False):
    """Recompute all edited poses from verified source bounds; explicit regrounding is optional."""
    by_id = {asset["id"]: asset for asset in palette["assets"]}
    refreshed = deepcopy(plan)
    refreshed["objects"] = [_refresh_object(obj, mesh, by_id[obj["asset_id"]], ground=ground)
                            for obj in plan["objects"]]
    refreshed["geometry_id"] = mesh["id"]
    refreshed["id_evidence"] = stable_id("authored-layout", {key: value for key, value in refreshed.items()
                                                           if key != "id_evidence"})
    return refreshed


def create_dungeon_plan(palette, materials):
    regions = [
        ("entrance", "Entrance gallery", [[-8, -3], [12, -3], [12, 3], [-8, 3]],
         "admit players to a legible mined approach before the first task"),
        ("checkpoint", "Guarded checkpoint", [[10, -8], [14, -12], [30, -11], [35, -6],
          [34, 5], [29, 11], [16, 12], [10, 7]], "first encounter with offset inspection stores"),
        ("ore", "Ore-handling gallery", [[38, 11], [42, 8], [56, 10], [62, 16],
          [61, 28], [56, 33], [43, 32], [37, 24]], "second encounter beside a purposeful cart and ore cluster"),
        ("maintenance", "Maintenance recess", [[33, 24], [38, 24], [38, 32], [33, 32], [31, 29]],
         "off-route supply alcove; no mandatory detour or reserved combat floor"),
        ("boss", "Cindervein forge", [[73, 25], [79, 20], [92, 20], [104, 27],
          [105, 39], [99, 47], [85, 49], [74, 42], [70, 33]],
         "asymmetric final chamber: broad central combat void and a forge working ledge at its far edge")]
    route = [[-6, 0], [7, 0], [23, 0], [30, 7], [39, 10], [44, 17], [49, 21],
             [58, 26], [66, 26], [77, 33], [87, 34]]
    plan = {"schema_version": 1, "id": "cindervein-foundry", "name": "Cindervein Foundry", "stage": "plan",
            "coordinate_frame": FRAME, "origin_server": [0, 0, 0], "revision": 1,
            "kind": "original-authored-dungeon", "bounds": [-8, -12, 105, 49],
            "regions": [{"id": "region-" + identifier, "name": name, "polygon_server_xy": polygon,
                         "purpose": purpose, "confidence": "authored_intent"}
                        for identifier, name, polygon, purpose in regions],
            "corridors": [{"id": "checkpoint-ore", "centerline_server_xy": [[30, 7], [39, 10], [44, 17]],
                           "width_yards": 6, "purpose": "bent reveal separates the two encounter tasks"},
                          {"id": "ore-forge", "centerline_server_xy": [[58, 26], [66, 26], [77, 33]],
                           "width_yards": 6, "purpose": "offset approach reveals the taller final forge chamber"}],
            "construction": {"floor": "2percent descent with a 0.55yd far-forge working ledge outside combat",
                             "conform_ledge": True,
                             "walls": "chamfered/offset mined boundaries with outward rock facets",
                             "roof": "continuous varied6.2–9.5yd authored vault; no copied cave shell",
                             "texture_scale_yards": {"floor": 4, "walls": 4, "roof": 5}},
            "protected_spaces": {"route": {"id": "route-main", "centerline_server_xy": route,
                "minimum_width_yards": 2, "purpose": "continuous source-mesh floor reserve, not a native path"},
                "combat": [{"id": "combat-checkpoint", "center_server_xy": [23, 0], "radius_yards": 5},
                           {"id": "combat-ore", "center_server_xy": [49, 21], "radius_yards": 6},
                           {"id": "combat-boss", "center_server_xy": [87, 34], "radius_yards": 8}]},
            "materials": deepcopy(materials), "objects": [], "cameras": [], "lights": [],
            "encounter_intent": [{"region_id": "region-checkpoint", "role": "guard encounter"},
                                 {"region_id": "region-ore", "role": "ore crew encounter"},
                                 {"region_id": "region-boss", "role": "foundry master finale"}],
            "references": ["cave-geometry:16b59fd37cc347201ff6a0cbeda859e2"],
            "reference_use": "composition and palette lessons only; original topology is newly authored",
            "publication_allowed": False, "active_world": False, "native_reachable": None, "actor_reachable": None}
    validate_dungeon_plan(plan)
    mesh = build_dungeon_mesh(plan)
    by_name = {Path(a["asset_path"]).name.casefold(): a for a in palette["assets"]}
    specs = [
        ("entry-light", "DarkIronLight01.M2", (6, -1.5), 0, .55, "entrance", "guide the initial threshold"),
        ("checkpoint-stores-a", "DarkIronCrate01.m2", (15, -7), 12, .7, "checkpoint", "inspection stores"),
        ("checkpoint-stores-b", "DarkIronCrate01.m2", (17.3, -8), -23, .6, "checkpoint", "offset stores"),
        ("checkpoint-keg", "DarkIronKeg01.m2", (31, -4), 28, .6, "checkpoint", "guard refreshment stores"),
        ("checkpoint-anvil", "DarkIronAnvil.m2", (14, 4), -15, .36, "checkpoint", "weapons inspection task"),
        ("checkpoint-ore", "DarkIronNode.m2", (26, 8), 40, .16, "checkpoint", "confiscated ore at task edge"),
        ("checkpoint-light", "DarkIronLight01.M2", (30, -7), 0, .6, "checkpoint", "light the guard task"),
        ("ore-cart", "ElwynnMineCart.m2", (53.5, 29.3), 15, .65, "ore", "ore-loading focal cart outside combat"),
        ("ore-node", "DarkIronNode.m2", (58, 17), -35, .16, "ore", "unsorted ore beside the work line"),
        ("ore-pick", "PICK.m2", (57, 14), 17, 1, "ore", "tool next to its ore task"),
        ("ore-light", "DarkIronLight01.M2", (39.3, 23.5), 0, .6, "ore", "mark the offset passage arrival"),
        ("recess-crate", "DarkIronCrate01.m2", (34, 29), 17, .7, "maintenance", "off-route reserve supplies"),
        ("recess-keg", "DarkIronKeg01.m2", (35.8, 29.8), -22, .55, "maintenance", "maintenance consumables"),
        ("recess-light", "DarkIronLight01.M2", (36, 26), 0, .55, "maintenance", "reveal the optional recess"),
        ("boss-forge", "DarkIronForge.m2", (99.4, 34), 115, .35, "boss", "primary industrial boss focal"),
        ("boss-anvil", "DarkIronAnvil.m2", (96, 40), -30, .42, "boss", "forge working anvil"),
        ("boss-brazier", "DarkIronBrazier.m2", (100.5, 41), 0, .5, "boss", "localized banked-coal silhouette"),
        ("boss-ore", "DarkIronNode.m2", (98, 25.5), 35, .16, "boss", "feedstock at the forge side"),
        ("boss-stores", "DarkIronCrate01.m2", (78, 41), -27, .7, "boss", "guarded finished stores"),
        ("boss-keg", "DarkIronKeg01.m2", (83, 43), 22, .6, "boss", "forge consumables away from arena"),
        ("boss-light", "DarkIronLight01.M2", (99, 28), 0, .6, "boss", "expose the forge working face")]
    for identifier, member, xy, yaw, scale, region, purpose in specs:
        asset = by_name.get(member.casefold())
        if asset is None or not asset.get("static_vertex_bounds_model_local"):
            raise ValueError("verified static palette lacks " + member)
        bounds = asset["static_vertex_bounds_model_local"]
        center = [(bounds["minimum"][i] + bounds["maximum"][i]) / 2 for i in range(2)]
        placement = {"id": identifier, "kind": "M2", "asset_id": asset["id"], "asset_path": asset["asset_path"],
                     "source_member": asset["asset_path"], "source_sha256": asset["source"]["member_sha256"],
                     "position": {"server": [0, 0, 0]}, "rotation": {"adt_euler_degrees": [0, yaw, 0]},
                     "scale": scale, "purpose": purpose, "region_id": "region-" + region,
                     "scale_intent": "deliberate dwarf industrial task scale from measured static source bounds",
                     "evidence_ids": [asset["evidence_id"], mesh["id"]]}
        transformed = transform_model_point(model_local_to_server_matrix(placement), [*center, 0])
        placement["position"]["server"][:2] = [xy[k] - transformed[k] for k in (0, 1)]
        footprint = placement_footprint(placement, asset)
        polygon = footprint["polygon_server_xy"]
        probes = [list(xy)] + polygon + [[(a[k] + b[k]) / 2 for k in (0, 1)] for a, b in _edges(polygon)]
        samples = [floor_at(mesh, *point) for point in probes]
        if any(sample is None for sample in samples):
            raise ValueError("authored prop leaves its actual floor: " + identifier)
        highest = max(sample["position_server"][2] for sample in samples)
        placement["position"]["server"][2] = highest - bounds["minimum"][2] * scale + .01
        placement["footprint"] = placement_footprint(placement, asset)
        placement["floor_support_samples"] = samples
        placement["source_static_bounds_model_local"] = deepcopy(bounds)
        placement["source_evidence_id"] = asset["evidence_id"]
        placement["measurement_binding"] = _measurement_binding(placement, mesh)
        placement["confidence"] = "authored_pose_with_measured_static_source_envelope"
        plan["objects"].append(placement)
    poses = [("entrance", [-6, 0], [16, 0]), ("checkpoint", [15, 0], [29, 5]),
             ("ore", [41, 18], [52, 29]), ("forge_approach", [69, 28], [99, 34]),
             ("boss", [82, 33], [99, 34])]
    for name, eye_xy, target_xy in poses:
        eye_floor, target_floor = floor_at(mesh, *eye_xy), floor_at(mesh, *target_xy)
        if eye_floor is None or target_floor is None:
            raise ValueError("camera must stand on actual generated floor")
        plan["cameras"].append({"name": name, "position_server": [*eye_xy, eye_floor["position_server"][2] + 1.7],
            "target_server": [*target_xy, target_floor["position_server"][2] + 1.6], "lens_mm": 24,
            "evidence_ids": [eye_floor["id"], target_floor["id"]] + eye_floor["evidence_ids"],
            "floor_measurements": [eye_floor, target_floor], "confidence": "fixed_authored_mesh_pose"})
    plan["cameras"].append({"name": "top_down", "position_server": [48, 19, 145], "target_server": [48, 19, -1],
                            "lens_mm": 35, "projection": "orthographic", "orthographic_span_yards": 122,
                            "hide_roof_for_diagnostic": True, "evidence_ids": [mesh["id"]],
                            "purpose": "diagnostic cutaway only; closed native roof remains exported"})
    for identifier, xy, power, color in [("entry-key", [4, 0], 280, [.7, .8, 1]),
            ("checkpoint-key", [22, -3], 350, [.85, .85, 1]), ("ore-key", [46, 18], 350, [.75, .83, 1]),
            ("forge-approach-key", [71, 29], 280, [.75, .83, 1]),
            ("forge-fire-key", [96, 32], 430, [1, .36, .08]), ("boss-floor-key", [86, 33], 350, [.68, .77, 1])]:
        sample = floor_at(mesh, *xy)
        if sample is None:
            raise ValueError("local light must anchor to generated floor")
        plan["lights"].append({"name": identifier, "position_server": [*xy, sample["position_server"][2] + 3.4],
                               "blender_power_watts": power, "radius_yards": 1.2, "color": color,
                               "purpose": "explicit authored local preview key; native light mapping "
                                          "needs exporter receipt",
                               "floor_measurement": sample, "evidence_ids": [sample["id"], mesh["id"]]})
    plan["geometry_id"] = mesh["id"]
    plan["id_evidence"] = stable_id("authored-layout", plan)
    return plan


def critique_dungeon(plan, mesh):
    """Measure exact generated floor/prop reserves; never infer native reachability."""
    findings, samples = [], []
    boundary = mesh["floor_boundary_server_xy"]
    route = plan["protected_spaces"]["route"]
    for a, b in zip(route["centerline_server_xy"], route["centerline_server_xy"][1:]):
        count = max(1, math.ceil(math.dist(a, b) / .5))
        for index in range(count + 1):
            point = [a[k] + (b[k] - a[k]) * index / count for k in (0, 1)]
            sample = floor_at(mesh, *point)
            clearance = min(_distance(point, c, d) for c, d in _edges(boundary))
            if sample is None or clearance < route["minimum_width_yards"] / 2 - 1e-6:
                findings.append({"code": "route_floor_or_boundary", "point": point, "clearance_yards": clearance})
            samples.append({"sample": sample, "boundary_clearance_yards": clearance})
    combat = []
    for reserve in plan["protected_spaces"]["combat"]:
        center = reserve["center_server_xy"]
        clearance = min(_distance(center, a, b) for a, b in _edges(boundary))
        combat.append({**reserve, "boundary_clearance_yards": clearance})
        if not _inside(center, boundary) or clearance < reserve["radius_yards"]:
            findings.append({"code": "combat_boundary", "combat_id": reserve["id"]})
    refreshed_objects = []
    for obj in plan["objects"]:
        if obj.get("measurement_binding") != _measurement_binding(obj, mesh):
            findings.append({"code": "stale_pose_measurement", "object_id": obj["id"],
                             "reason": "pose/geometry changed after source-envelope support measurement"})
        try:
            obj = _refresh_object(obj, mesh)
        except ValueError as error:
            findings.append({"code": "unknown_source_envelope", "object_id": obj["id"], "reason": str(error)})
            continue
        polygon = obj["footprint"]["polygon_server_xy"]
        refreshed_objects.append(obj)
        top = obj["footprint"]["bounds_server"]["maximum"][2]
        wall_probes = polygon + [[(a[k] + b[k]) / 2 for k in (0, 1)] for a, b in _edges(polygon)]
        roof_samples = [floor_at(mesh, *point, surface_role="roof") for point in wall_probes]
        if any(not _inside(point, boundary) or min(_distance(point, a, b) for a, b in _edges(boundary)) < .03
               for point in wall_probes):
            findings.append({"code": "prop_wall_envelope", "object_id": obj["id"]})
        if any(sample is None or sample["position_server"][2] - top < .08 for sample in roof_samples):
            findings.append({"code": "prop_roof_envelope", "object_id": obj["id"]})
        heights = [sample["position_server"][2] for sample in obj["floor_support_samples"] if sample]
        if len(heights) != 9:
            findings.append({"code": "prop_missing_floor_support", "object_id": obj["id"]})
        if heights and max(heights) - min(heights) > .6:
            findings.append({"code": "prop_floor_variation", "object_id": obj["id"],
                             "floor_variation_yards": max(heights) - min(heights)})
        bottom = obj["footprint"]["bounds_server"]["minimum"][2]
        if any(not -.2 <= bottom - height <= .65 for height in heights):
            findings.append({"code": "prop_ground_gap", "object_id": obj["id"]})
        for reserve in plan["protected_spaces"]["combat"]:
            center = reserve["center_server_xy"]
            clearance = min(_distance(center, a, b) for a, b in _edges(polygon))
            if _inside(center, polygon) or clearance < reserve["radius_yards"]:
                findings.append({"code": "prop_combat_overlap", "object_id": obj["id"],
                                 "combat_id": reserve["id"], "clearance_yards": clearance})
        if any(_inside(sample["sample"]["position_server"], polygon) or min(_distance(
                sample["sample"]["position_server"], a, b) for a, b in _edges(polygon)) < 1
               for sample in samples if sample["sample"]):
            findings.append({"code": "prop_route_overlap", "object_id": obj["id"]})
    for i, obj in enumerate(refreshed_objects):
        for other in refreshed_objects[i + 1:]:
            if _overlap(obj["footprint"]["polygon_server_xy"], other["footprint"]["polygon_server_xy"]):
                findings.append({"code": "prop_envelope_overlap", "object_ids": [obj["id"], other["id"]]})
    for frame in plan.get("structures", []):
        x, y = frame["center_server_xy"]
        dx, dy = frame["hall_axis_xy"]
        length = math.hypot(dx, dy)
        normal = [-dy / length, dx / length]
        for sign in (-1, 1):
            point = [x + normal[0] * sign * frame["half_span_yards"],
                     y + normal[1] * sign * frame["half_span_yards"]]
            sample, roof_sample = floor_at(mesh, *point), floor_at(mesh, *point, surface_role="roof")
            clearance = min(_distance(point, a, b) for a, b in _edges(boundary))
            if sample is None or clearance < .28:
                findings.append({"code": "structure_floor_or_wall", "structure_id": frame["id"]})
            if not roof_sample or roof_sample["position_server"][2] < _floor_z(*point) + frame["height_yards"] + .28:
                findings.append({"code": "structure_roof", "structure_id": frame["id"]})
            if any(math.dist(point, reserve["center_server_xy"]) < reserve["radius_yards"] + .28
                   for reserve in plan["protected_spaces"]["combat"]):
                findings.append({"code": "structure_combat", "structure_id": frame["id"]})
            if any(_distance(point, a, b) < 1.28 for a, b in zip(route["centerline_server_xy"],
                                                               route["centerline_server_xy"][1:])):
                findings.append({"code": "structure_route", "structure_id": frame["id"]})
            for obj in refreshed_objects:
                polygon = obj["footprint"]["polygon_server_xy"]
                if _inside(point, polygon) or min(_distance(point, a, b) for a, b in _edges(polygon)) < .28:
                    findings.append({"code": "structure_prop", "structure_id": frame["id"], "object_id": obj["id"]})
    slopes = []
    floor_group = next(group for group in mesh["groups"] if group["surface_role"] == "floor")
    for face in floor_group["triangles"]:
        normal = floor_group["normals_server"][face[0]]
        slopes.append(math.degrees(math.acos(max(-1, min(1, normal[2])))))
    result = {"schema_version": 1, "id": stable_id("dungeon-critique", [plan["id_evidence"], findings]),
              "geometry_id": mesh["id"], "findings": findings, "route_samples": samples, "combat": combat,
              "floor_slope_max_degrees": max(slopes), "objects": len(plan["objects"]),
              "connected_floor_components": mesh["summary"]["connected_floor_components"],
              "basis": "exact generated triangles and measured source static envelopes; sampled route at0.5yd",
              "native_reachable": None, "actor_reachable": None, "visual_quality_verified": False,
              "publication_allowed": False, "evidence_ids": [mesh["id"], plan["id_evidence"]]}
    return result


def revise_dungeon(plan, palette, materials, review):
    """Apply the concrete revision1 render review to an immutable new construction."""
    if review.get("basis") != "direct_render_inspection" or not review.get("capture_evidence_ids"):
        raise ValueError("dungeon visual revision requires actual captured-view evidence")
    updated = deepcopy(plan)
    updated["revision"] += 1
    updated["stage"] = "revision"
    updated["materials"] = deepcopy(materials)
    updated["surface_details"] = {"ore_loading_strip": "native plank surface adjacent to the cart task",
                                  "boss_working_ledge": "darker native rock surface at the offset forge",
                                  "confidence": "authored_design", "evidence_ids": review["capture_evidence_ids"]}
    updated["construction"].update(smooth_vault=True, refinement_max_edge_yards=5)
    updated["construction"]["texture_scale_yards"]["floor"] = 2
    specs = [("entry-frame", [8, 0], [1, 0], 2.65, 5.25, "support the narrow mine entrance"),
             ("checkpoint-frame", [34, 8.3333333333], [9, 3], 2.6, 5.25, "frame the first bent reveal"),
             ("ore-hoist-frame", [49, 21], [1, 0], 9.5, 6.0, "span the ore-working bay outside its combat void"),
             ("forge-arrival-frame", [72.5, 30.1], [11, 7], 2.6, 5.25, "frame the taller forge arrival"),
             ("forge-working-frame", [98, 34], [1, 0], 9, 6.4, "support the offset furnace working ledge")]
    updated["structures"] = [{"id": identifier, "center_server_xy": center, "hall_axis_xy": axis,
                              "half_span_yards": span, "height_yards": height, "purpose": purpose,
                              "material_id": 3, "confidence": "authored_structure"}
                             for identifier, center, axis, span, height, purpose in specs]
    ore = next(obj for obj in updated["objects"] if obj["id"] == "boss-ore")
    ore["position"]["server"][0] -= 3.5
    ore["position"]["server"][1] -= 1.0
    mesh = build_dungeon_mesh(updated)
    updated = refresh_dungeon_placements(updated, mesh, palette, ground=True)
    for camera in updated["cameras"]:
        if camera["name"] == "top_down":
            camera["evidence_ids"] = [mesh["id"]]
            continue
        samples = [floor_at(mesh, *camera[key][:2]) for key in ("position_server", "target_server")]
        if any(sample is None for sample in samples):
            raise ValueError("revision would invalidate a fixed camera floor position")
        camera["floor_measurements"] = samples
        camera["evidence_ids"] = [sample["id"] for sample in samples] + samples[0]["evidence_ids"]
    for fixture in updated["lights"]:
        sample = floor_at(mesh, *fixture["position_server"][:2])
        fixture["floor_measurement"] = sample
        fixture["evidence_ids"] = [sample["id"], mesh["id"]]
    updated.setdefault("revision_history", []).append({
        "from_revision": plan["revision"], "source_plan_evidence_id": plan["id_evidence"],
        "to_revision": updated["revision"], "source_visual_review": deepcopy(review),
        "changes": ["conforming vaulted roof refinement and smooth authored normals",
                    "five source-textured support frames with a native metal-border atlas mapping",
                    "smaller floor texel scale, ore loading strip and distinct forge working ledge",
                    "move forge feedstock away from the new pillar and refresh every exact prop support measurement"],
        "fixed_camera_poses_unchanged": True, "native_or_actor_reachability_proven": False})
    updated["id_evidence"] = stable_id("authored-layout", {key: value for key, value in updated.items()
                                                         if key != "id_evidence"})
    return updated, mesh


def prepare_dungeon_scene(plan, mesh, destination):
    """Persist editable plan/native-export inputs; no source or active-world mutation."""
    root = local_root(destination)
    if root.exists() and any(root.iterdir()):
        raise FileExistsError("preserve prior dungeon revisions; preparation requires a fresh output directory")
    root.mkdir(parents=True, exist_ok=True)
    critique = critique_dungeon(plan, mesh)
    paths = {"plan": atomic_json(root / "dungeon-plan.json", plan),
             "mesh": atomic_json(root / "dungeon-mesh.json", mesh),
             "critique": atomic_json(root / "dungeon-critique.json", critique)}
    native_design = {"schema_version": 1, "name": plan["name"], "id": plan["id"], "geometry_id": mesh["id"],
                     "plan_sha256": hashlib.sha256(canonical(plan).encode("utf-8")).hexdigest(),
                     "groups": mesh["groups"], "materials": mesh["materials"], "placements": plan["objects"],
                     "cameras": plan["cameras"], "render_lights": plan["lights"], "native_lights": [],
                     "publication_allowed": False, "source_profile": "original authored dungeon geometry"}
    for fixture in plan["lights"]:
        native_design["native_lights"].append({"id": fixture["name"],
            "position_server": fixture["position_server"], "color": fixture["color"], "intensity": .8,
            "attenuation_start": 1, "attenuation_end": 12, "evidence_ids": fixture["evidence_ids"],
            "basis": "authored native-light proposal; intensity is not equivalent to Blender watts"})
    paths["native_design"] = atomic_json(root / "dungeon-native-design.json", native_design)
    manifest = {"schema_version": 1, "name": plan["name"], "geometry_id": mesh["id"], "artifacts": paths,
                "objects": plan["objects"], "cameras": plan["cameras"], "lights": plan["lights"],
                "native_export": {"status": "pending", "model_frame": "rawWMO(-serverX,-serverY,serverZ)",
                                  "uv_frame": "BlenderUV→native(u,1-v)",
                                  "collision": "one generated indoor group; native exporter must prove BSP/roundtrip"},
                "static_findings": len(critique["findings"]),
                "runtime_validated": False, "publication_allowed": False}
    atomic_json(root / "dungeon-preparation.json", manifest)
    return manifest
