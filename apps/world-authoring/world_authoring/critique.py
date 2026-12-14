"""Measured criticism of intermediate plans, with visual quality kept unverified."""

from copy import deepcopy
import math
import statistics

from .library import stable_id
from .scene import height_field, terrain_height, validate_scene


def _distribution(values):
    if not values:
        return {"count": 0, "minimum": None, "maximum": None, "mean": None, "standard_deviation": None,
                "coefficient_of_variation": None}
    mean = statistics.mean(values)
    deviation = statistics.pstdev(values)
    return {"count": len(values), "minimum": min(values), "maximum": max(values), "mean": mean,
            "standard_deviation": deviation, "coefficient_of_variation": deviation / mean if abs(mean) > 1e-9 else None}


def _nearest(rows):
    return [min(math.dist(row["position"][:2], other["position"][:2]) for other in rows if other is not row)
            for row in rows] if len(rows) >= 2 else []


def _finding(code, message, evidence_ids, metrics, severity="review", confidence="measured_plan_heuristic"):
    value = {"code": code, "message": message, "evidence_ids": sorted(set(evidence_ids)), "measurements": metrics,
             "severity": severity, "confidence": confidence, "visual_confirmation": False}
    value["id"] = stable_id("criticism", value)
    return value


def _terrain_metrics(scene):
    field = scene["height_field"]
    points = field["samples"]
    heights = [row["z"] for row in points]
    nx, ny = field["resolution"]
    slopes, differences = [], []
    for ix in range(nx):
        for iy in range(ny):
            current = points[ix * ny + iy]
            for other_ix, other_iy in ((ix + 1, iy), (ix, iy + 1)):
                if other_ix < nx and other_iy < ny:
                    other = points[other_ix * ny + other_iy]
                    horizontal = math.dist([current["x"], current["y"]], [other["x"], other["y"]])
                    slopes.append(math.degrees(math.atan2(abs(other["z"] - current["z"]), horizontal)))
            if 0 < ix < nx - 1 and 0 < iy < ny - 1:
                differences.append(current["z"] - statistics.mean([
                    points[(ix - 1) * ny + iy]["z"], points[(ix + 1) * ny + iy]["z"],
                    points[ix * ny + iy - 1]["z"], points[ix * ny + iy + 1]["z"]]))
    return {"elevation": _distribution(heights), "slope_degrees": _distribution(slopes),
            "elevation_range_yards": max(heights) - min(heights) if heights else None,
            "local_height_residual_rms_yards": math.sqrt(statistics.mean([value * value for value in differences]))
            if differences else None,
            "steep_edge_fraction_above_35_degrees":
                sum(value > 35 for value in slopes) / len(slopes) if slopes else None,
            "basis": "generated height-field samples and adjacent edges; unsampled triangles/native support unknown",
            "evidence_ids": [row["id"] for row in points]}


def _road_metrics(road):
    points = road["points"]
    lengths = [math.dist(a[:2], b[:2]) for a, b in zip(points, points[1:])]
    grades = [math.degrees(math.atan2(abs(a[2] - b[2]), length))
              for a, b, length in zip(points, points[1:], lengths)]
    turns = []
    for a, b, c in zip(points, points[1:], points[2:]):
        u, v = [b[k] - a[k] for k in (0, 1)], [c[k] - b[k] for k in (0, 1)]
        turns.append(abs(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))))
    distance = math.dist(points[0][:2], points[-1][:2])
    return {"id": road["id"], "width_yards": road["width_yards"], "length_xy_yards": sum(lengths),
            "end_to_end_yards": distance, "length_to_chord_ratio": sum(lengths) / distance if distance else None,
            "turn_angle_total_degrees": sum(turns), "segment_slope_degrees": _distribution(grades),
            "evidence_ids": [road["id"]], "basis": "planned centerline; road surface and live path are unverified"}


def _focal_metrics(scene):
    identifier = scene.get("primary_focal_object_id")
    focal = next((row for row in scene["objects"] if row["id"] == identifier), None)
    if focal is None:
        return {"primary_object_id": None, "visibility": "unknown; no primary object selected", "views": []}
    position, dimensions = focal["position"], focal.get("proxy_dimensions_yards", {})
    height = dimensions.get("height", 0) * focal["scale"]
    target = [position[0], position[1], position[2] + height * 0.6]
    views = []
    for camera in scene["cameras"]:
        blocked_ids = []
        for index in range(1, 80):
            fraction = index / 80
            point = [camera["eye"][k] + fraction * (target[k] - camera["eye"][k]) for k in range(3)]
            if terrain_height(scene["terrain"], point[0], point[1]) > point[2] + 0.05:
                blocked_ids.append(f"ray-sample-{index}")
        distance = math.dist(camera["eye"], target)
        views.append({"camera_id": camera["id"], "distance_yards": distance,
                      "proxy_angular_height_degrees": math.degrees(2 * math.atan2(height / 2, distance)),
                      "sampled_terrain_blocks_ray": bool(blocked_ids), "blocked_ray_sample_ids": blocked_ids,
                      "actual_asset_visibility": "unknown", "evidence_ids": [camera["id"], focal["id"]]})
    return {"primary_object_id": identifier, "views": views,
            "basis": "planned proxy and sampled analytic terrain rays; no model occlusion or rendered silhouette proof"}


def critique_scene(scene, reference_metrics=None):
    validate_scene(scene)
    objects = scene["objects"]
    terrain = _terrain_metrics(scene)
    roads = [_road_metrics(road) for road in scene["roads"]]
    bounds = scene["bounds"]
    area = (bounds["max_x"] - bounds["min_x"]) * (bounds["max_y"] - bounds["min_y"])
    vegetation = [row for row in objects if row["role"] == "vegetation"]
    spacing = _distribution(_nearest(vegetation))
    yaw = [math.radians(row["rotation_degrees"][2]) for row in objects]
    resultant = (math.hypot(sum(math.cos(value) for value in yaw), sum(math.sin(value) for value in yaw)) /
                 len(yaw)) if yaw else None
    orientation_count = len({round(row["rotation_degrees"][2] % 360, 1) for row in objects})
    focal = _focal_metrics(scene)
    findings = []
    if terrain["elevation_range_yards"] < 2 and scene.get("exercise") != "camp":
        findings.append(_finding("little_terrain_relief",
                                 "Generated relief is below two yards; review whether flatness is intentional.",
                                 terrain["evidence_ids"], {"elevation_range_yards": terrain["elevation_range_yards"]}))
    if terrain["slope_degrees"]["maximum"] > 35:
        findings.append(_finding("steep_generated_edges",
                                 "Some planned edges exceed 35 degrees; actor traversal needs review.",
                                 terrain["evidence_ids"], terrain["slope_degrees"]))
    if (len(vegetation) >= 5 and spacing["coefficient_of_variation"] is not None and
            spacing["coefficient_of_variation"] < 0.18):
        findings.append(_finding("uniform_vegetation_spacing",
                                 "Nearest-neighbor distances vary little; inspect whether placement reads as a grid.",
                                 [row["id"] for row in vegetation], spacing))
    if len(objects) >= 5 and (orientation_count <= 2 or resultant > 0.92):
        findings.append(_finding("repeated_rotation",
                                 "Planned headings repeat strongly; visual intent may justify "
                                 "or contradict this pattern.",
                                 [row["id"] for row in objects], {"unique_headings": orientation_count,
                                                               "circular_resultant_length": resultant}))
    for road in roads:
        if (road["length_xy_yards"] > 60 and road["length_to_chord_ratio"] is not None and
                road["length_to_chord_ratio"] < 1.03):
            findings.append(_finding("straight_road",
                                     "A long centerline is almost straight; "
                                     "compare against terrain and reference roads.",
                                     road["evidence_ids"], road))
        if road["segment_slope_degrees"]["maximum"] > 15:
            findings.append(_finding("steep_road", "Planned road segments exceed 15 degrees; "
                                     "this is a design review trigger, not a native path result.",
                                     road["evidence_ids"], road["segment_slope_degrees"]))
    proxy_overlaps, floor_offsets = [], []
    for index, first in enumerate(objects):
        floor_offset = first["position"][2] - terrain_height(scene["terrain"], *first["position"][:2])
        floor_offsets.append({"object_id": first["id"], "planned_pivot_floor_offset_yards": floor_offset})
        for second in objects[index + 1:]:
            radius = sum(row.get("proxy_dimensions_yards", {}).get("radius", 0) * row["scale"]
                         for row in (first, second))
            distance = math.dist(first["position"][:2], second["position"][:2])
            if radius > distance:
                proxy_overlaps.append({"evidence_ids": [first["id"], second["id"]],
                                       "center_distance_yards": distance, "proxy_radius_sum_yards": radius,
                                       "actual_mesh_intersection": "unknown"})
    center = [(bounds["min_x"] + bounds["max_x"]) / 2, (bounds["min_y"] + bounds["max_y"]) / 2]
    symmetry = {}
    for axis in (0, 1):
        matches = 0
        for row in objects:
            mirrored = list(row["position"][:2])
            mirrored[axis] = 2 * center[axis] - mirrored[axis]
            matches += any(other is not row and other["role"] == row["role"] and
                           math.dist(mirrored, other["position"][:2]) <= 2 for other in objects)
        symmetry["x" if axis == 0 else "y"] = matches / len(objects) if objects else 0
    if len(objects) >= 6 and max(symmetry.values()) >= 0.8:
        findings.append(_finding("strong_layout_symmetry",
                                 "Most same-role objects have reflected partners; "
                                 "compare with the intended culture/layout.",
                                 [row["id"] for row in objects], symmetry))
    metrics = {"terrain": terrain, "roads": roads, "vegetation_nearest_neighbor_yards": spacing,
               "object_count": len(objects), "object_density_per_10000_yards2": len(objects) * 10000 / area,
               "orientation": {"unique_headings": orientation_count, "circular_resultant_length": resultant},
               "reflection_match_fraction": symmetry, "proxy_overlaps": proxy_overlaps,
               "planned_pivot_floor_offsets": floor_offsets, "focal_point": focal}
    scalar_metrics = {"elevation_range_yards": terrain["elevation_range_yards"],
                      "slope_mean_degrees": terrain["slope_degrees"]["mean"],
                      "object_density_per_10000_yards2": metrics["object_density_per_10000_yards2"],
                      "vegetation_spacing_mean_yards": spacing["mean"]}
    comparisons = []
    for name, reference in (reference_metrics or {}).items():
        if name not in scalar_metrics or not isinstance(reference, dict):
            continue
        value = reference.get("value")
        evidence = reference.get("evidence_ids")
        if (not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or
                not evidence or reference.get("confidence") not in ("measured_source", "measured", "sampled")):
            continue
        actual = scalar_metrics[name]
        comparisons.append({"metric": name, "scene_value": actual, "reference_value": value,
                            "difference": actual - value if actual is not None else None,
                            "confidence": "measured_comparison; aesthetic meaning unverified",
                            "evidence_ids": list(evidence)})
    unknowns = ["Texture appearance, silhouette, beauty and stylistic coherence require actual rendered comparison.",
                "Proxy overlaps and planned pivot heights do not establish real mesh "
                "intersections/floating/buried models.",
                "Native walkability, collision, liquid and live gameplay conflict remain unknown "
                "until authored data is validated.",
                "Numerical irregularity and curvature do not, alone, establish aesthetic quality."]
    if any(row.get("asset_id") is None for row in objects):
        unknowns.append("One or more planned objects still lack a verified real asset palette entry.")
    result = {"schema_version": 1, "scene_id": scene["id"], "basis": "generated intermediate scene measurements",
              "metrics": metrics, "findings": findings, "reference_comparisons": comparisons, "unknowns": unknowns,
              "visual_quality_verified": False, "publication_allowed": False, "safe_to_apply_automatically": False}
    result["id"] = stable_id("critique", result)
    return result


def revise_exercise(scene, critique=None):
    """Propose reversible local changes only when measured planning problems support them."""
    critique = critique or critique_scene(scene)
    revised, changes = deepcopy(scene), []
    codes = {row["code"] for row in critique["findings"]}
    if "uniform_vegetation_spacing" in codes:
        for index, row in enumerate(r for r in revised["objects"] if r["role"] == "vegetation"):
            row["position"][0] += (index % 3 - 1) * 2.1
            row["position"][1] += (index % 2 * 2 - 1) * (1.3 + index % 3)
        changes.append("Offset repeated vegetation positions into small groups; "
                       "visual clustering remains a hypothesis.")
    if "repeated_rotation" in codes:
        for index, row in enumerate(revised["objects"]):
            row["rotation_degrees"][2] = (row["rotation_degrees"][2] + index * 37) % 360
        changes.append("Varied repeated planned headings; cultural/functional orientation still needs visual review.")
    if "straight_road" in codes:
        for road in revised["roads"]:
            first, last = road["points"][0], road["points"][-1]
            distance = math.dist(first[:2], last[:2])
            if distance <= 60:
                continue
            normal = [-(last[1] - first[1]) / distance, (last[0] - first[0]) / distance]
            points = []
            for fraction, offset in ((0, 0), (0.3, 0.07), (0.65, -0.035), (1, 0)):
                x, y = [first[k] + fraction * (last[k] - first[k]) + normal[k] * distance * offset for k in (0, 1)]
                points.append([x, y, terrain_height(revised["terrain"], x, y)])
            road["points"] = points
        changes.append("Replaced almost straight approaches with deliberate bends; "
                       "terrain response needs rendering review.")
    if "steep_generated_edges" in codes:
        for form in revised["terrain"].get("forms", []):
            form["height_yards"] *= 0.75
        changes.append("Reduced generated form relief by one quarter to lower measured adjacent-edge slopes.")
    if "little_terrain_relief" in codes:
        revised["terrain"].setdefault("forms", []).append(
            {"center": [22, -17], "radius_x": 31, "radius_y": 22, "height_yards": 3})
        changes.append("Added one offset broad shelf as a design hypothesis; flatness may still be appropriate.")
    revised["height_field"] = height_field(revised["terrain"], revised["bounds"])
    for row in revised["objects"]:
        row["position"][2] = terrain_height(revised["terrain"], *row["position"][:2])
    revised["stage"] = "revision"
    revised["revision_basis"] = {"critique_id": critique["id"], "changes": changes,
                                "camera_poses_preserved": True, "aesthetic_success_verified": False}
    validate_scene(revised)
    return {"scene": revised, "changes": changes, "before": critique, "after": critique_scene(revised),
            "publication_allowed": False, "no_automatic_change_needed": not changes}
