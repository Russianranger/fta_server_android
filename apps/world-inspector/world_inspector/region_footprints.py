"""Conservative, sampled footprint checks over the point inspector's observations.

Passing these checks establishes a provisional footprint, never continuous free
space, actor reachability or permission to edit the world. No geometry is parsed
here: the caller owns the observation cache and the inspection budget.
"""

import math

import numpy as np


LIMITATIONS = [
    "A finite rectangular lattice can miss obstacles, holes and cliffs between samples.",
    "Vertical collision rays and conservative model bounds do not prove continuous lateral clearance.",
    "Local MMAP support does not establish native pathfinding or player/NPC reachability.",
    "Recorded GameObject origins do not provide their display-model footprint or current collision state.",
    "Runtime collision, event state and complete scripted quest use have not been resolved.",
]


def _number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _option(options, name, default):
    return options.get(name, default) if isinstance(options, dict) else getattr(options, name, default)


def _items(collection):
    if isinstance(collection, dict):
        return collection.get("items", [])
    return collection or []


def _observation_list(observations):
    return list(observations.values()) if isinstance(observations, dict) else list(observations)


def _center(cell, observations):
    center = cell.get("center")
    if isinstance(center, dict):
        return center.get("x"), center.get("y")
    if isinstance(center, (list, tuple)) and len(center) >= 2:
        return center[0], center[1]
    if _number(cell.get("center_x")) and _number(cell.get("center_y")):
        return cell["center_x"], cell["center_y"]
    rectangle = cell.get("bounds", cell)
    if all(_number(rectangle.get(key)) for key in ("min_x", "max_x", "min_y", "max_y")):
        return (rectangle["min_x"] + rectangle["max_x"]) / 2, (rectangle["min_y"] + rectangle["max_y"]) / 2
    evidence = [observations[key] for key in cell.get("sample_ids", []) if key in observations]
    if evidence:
        return sum(row["x"] for row in evidence) / len(evidence), sum(row["y"] for row in evidence) / len(evidence)
    return None, None


def _contains(bounds, x, y):
    return bounds["min_x"] <= x <= bounds["max_x"] and bounds["min_y"] <= y <= bounds["max_y"]


def _overlap(a, b):
    return (a["min_x"] < b["max_x"] and b["min_x"] < a["max_x"] and
            a["min_y"] < b["max_y"] and b["min_y"] < a["max_y"])


def _axis(low, high, maximum_spacing, required=()):
    divisions = max(1, math.ceil((high - low) / maximum_spacing))
    return sorted({low + (high - low) * index / divisions for index in range(divisions + 1)} |
                  {coordinate for coordinate in required if low <= coordinate <= high})


def _reason(code, description, sample_ids=(), **metrics):
    return {"code": code, "description": description, "sample_ids": list(sample_ids), "metrics": metrics}


def _distance_to_rectangle(x, y, rectangle):
    return math.hypot(max(rectangle["min_x"] - x, 0, x - rectangle["max_x"]),
                      max(rectangle["min_y"] - y, 0, y - rectangle["max_y"]))


def _xy(item):
    x, y = item.get("x", item.get("position_x")), item.get("y", item.get("position_y"))
    position = item.get("position")
    if (not _number(x) or not _number(y)) and isinstance(position, (list, tuple)) and len(position) >= 2:
        x, y = position[:2]
    return x, y


def _segment_intersects_rectangle(first, second, rectangle):
    """Clip a recorded straight XY leg; this is only a patrol corridor hint."""
    x1, y1 = _xy(first)
    x2, y2 = _xy(second)
    if not all(_number(value) for value in (x1, y1, x2, y2)):
        return False
    entry, exit_ = 0, 1
    for origin, delta, low, high in ((x1, x2 - x1, rectangle["min_x"], rectangle["max_x"]),
                                    (y1, y2 - y1, rectangle["min_y"], rectangle["max_y"])):
        if delta == 0:
            if not low <= origin <= high:
                return False
            continue
        a, b = sorted(((low - origin) / delta, (high - origin) / delta))
        entry, exit_ = max(entry, a), min(exit_, b)
        if entry > exit_:
            return False
    return True


def _model_rectangle(model):
    bounds = model.get("bounds", model.get("wmo_bounds"))
    if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
        return None
    if any(len(point) < 3 or not all(_number(value) for value in point[:3]) for point in bounds):
        return None
    if any(bounds[0][axis] > bounds[1][axis] for axis in range(3)):
        return None
    return {"min_x": bounds[0][0], "max_x": bounds[1][0], "min_y": bounds[0][1], "max_y": bounds[1][1],
            "min_z": bounds[0][2], "max_z": bounds[1][2]}


def _content_evidence(occupancy, rectangle):
    result = {}
    for kind in ("creatures", "gameobjects", "patrol_points", "access_anchors"):
        nearby = []
        for item in _items(occupancy.get(kind, [])):
            x, y = _xy(item)
            if not _number(x) or not _number(y):
                continue
            distance = _distance_to_rectangle(x, y, rectangle)
            if distance <= 50 or kind == "access_anchors":
                nearby.append({**item, "distance_to_footprint_yards": distance,
                               "inside_footprint": _contains(rectangle, x, y)})
        nearby.sort(key=lambda row: row["distance_to_footprint_yards"])
        result[kind] = {"inside_count": sum(row["inside_footprint"] for row in nearby),
                        "nearby_count": len(nearby), "items": nearby}
    corridors = []
    for route in _items(occupancy.get("patrol_routes", [])):
        for segment in route.get("segments", []):
            if _segment_intersects_rectangle(segment.get("first", {}), segment.get("second", {}), rectangle):
                corridors.append({"route_id": route.get("id"), "path_id": route.get("path_id"),
                                  "owner_guid": route.get("owner_guid"), "evidence_ids": segment.get("evidence_ids"),
                                  "first": segment.get("first"), "second": segment.get("second"),
                                  "classification": "configured_waypoint_xy_corridor_hint",
                                  "actual_movement_path": "unknown", "vertical_layer_overlap": "unknown"})
    result["patrol_corridor_hints"] = corridors
    quest_hints = []
    for kind in ("creatures", "gameobjects"):
        for item in result[kind]["items"]:
            fields = {key: item[key] for key in ("quests_started", "quests_ended", "quest_objectives",
                                                "script_hints", "events", "pools") if item.get(key)}
            if fields:
                quest_hints.append({"kind": kind, "guid": item.get("guid"), "entry": item.get("entry"),
                                    "inside_footprint": item["inside_footprint"],
                                    "distance_to_footprint_yards": item["distance_to_footprint_yards"], **fields})
    result["quest_hints"] = quest_hints
    result["quest_use_status"] = "recorded_hints_only; complete quest/script interference unknown"
    return result


def _rank(candidate):
    content = candidate["nearby_content"]
    anchor = content["access_anchors"]["items"]
    values = [
        ("recorded_quest_hint_overlap", sum(row["inside_footprint"] for row in content["quest_hints"]), "minimize"),
        ("recorded_waypoint_xy_corridors_crossing", len(content["patrol_corridor_hints"]),
         "minimize; actual movement and vertical overlap unknown"),
        ("recorded_patrol_point_overlap", content["patrol_points"]["inside_count"], "minimize"),
        ("recorded_creature_origins_inside", content["creatures"]["inside_count"], "minimize"),
        ("recorded_gameobject_origins_inside", content["gameobjects"]["inside_count"], "minimize"),
        ("maximum_plane_residual_yards", candidate["roughness"]["maximum_plane_residual_yards"], "minimize"),
        ("maximum_slope_degrees", candidate["maximum_slope_degrees"], "minimize"),
        ("nearest_recorded_access_anchor_yards", anchor[0]["distance_to_footprint_yards"] if anchor else None,
         "minimize; distance is not reachability"),
    ]
    candidate["ranking"] = {"method": "lexicographic; listed terms are compared in this order",
                            "terms": [{"name": name, "value": value, "preference": preference}
                                      for name, value, preference in values],
                            "score": None}
    return tuple(math.inf if value is None else value for _, value, _ in values)


def _sample_failures(sample, settings):
    z, failures = sample.get("z"), []
    if not _number(z):
        return ["surface_unresolved"], None
    if sample.get("geometry_complete") is not True:
        failures.append("geometry_incomplete")
    if (sample.get("liquid_status") in (None, "unknown", "unknown_vertical_layer") or
            sample.get("in_water") is None or sample.get("underwater") is None):
        failures.append("liquid_unknown")
    if (sample.get("in_water") or sample.get("underwater") or
            _number(sample.get("water_height")) and sample["water_height"] > z + 0.05):
        failures.append("water")
    if settings.get("require_navigation", True) is False:
        pass
    elif sample.get("nav_support") is None:
        failures.append("navigation_unknown")
    elif sample.get("nav_support") is not True:
        failures.append("navigation_unsupported")
    else:
        profile = sample.get("nav_agent_settings") or {}
        if not all(_number(profile.get(key)) for key in ("walkable_height", "walkable_radius")):
            failures.append("navigation_actor_profile_unknown")
        elif (settings["actor_height_yards"] > profile["walkable_height"] + 0.000001 or
              settings["actor_radius_yards"] > profile["walkable_radius"] + 0.000001):
            failures.append("navigation_actor_profile_exceeded")
    slope = sample.get("surface_slope_degrees", sample.get("slope_degrees"))
    if not _number(slope):
        failures.append("slope_unknown")
    elif slope > settings["max_slope_degrees"]:
        failures.append("steep")
    layers = sample.get("collision_layers", [])
    if sample.get("terrain_hole") and not any(
            layer.get("usable_floor") and layer.get("is_m2") is False and
            _number(layer.get("z")) and abs(layer["z"] - z) <= 0.05
            for layer in layers):
        failures.append("terrain_hole_without_collision_floor")
    overhead = [layer["z"] - z for layer in layers if _number(layer.get("z")) and layer["z"] > z + 0.05]
    minimum_headroom = min(overhead) if overhead else None
    if minimum_headroom is not None and minimum_headroom < settings["actor_height_yards"]:
        failures.append("insufficient_headroom")
    return failures, minimum_headroom


def _evaluate(rectangle, observe, structures, occupancy, settings):
    radius = settings["actor_radius_yards"]
    expanded = {"min_x": rectangle["min_x"] - radius, "max_x": rectangle["max_x"] + radius,
                "min_y": rectangle["min_y"] - radius, "max_y": rectangle["max_y"] + radius}
    x_axis = sorted(set(_axis(rectangle["min_x"], rectangle["max_x"], settings["footprint_spacing_yards"],
                              ((rectangle["min_x"] + rectangle["max_x"]) / 2,))) |
                    {expanded["min_x"], expanded["max_x"]})
    y_axis = sorted(set(_axis(rectangle["min_y"], rectangle["max_y"], settings["footprint_spacing_yards"],
                              ((rectangle["min_y"] + rectangle["max_y"]) / 2,))) |
                    {expanded["min_y"], expanded["max_y"]})
    grid, reasons, budget_exhausted, early_rejected = {}, [], False, False
    for ix, x in enumerate(x_axis):
        for iy, y in enumerate(y_axis):
            try:
                sample = observe(x, y)
            except (RuntimeError, ValueError) as exc:
                reasons.append(_reason("observation_unavailable", "Footprint sampling could not finish.",
                                       error_type=type(exc).__name__))
                budget_exhausted = True
                break
            if not sample:
                reasons.append(_reason("observation_unavailable", "Footprint sample unavailable or budget exhausted."))
                budget_exhausted = True
                break
            grid[ix, iy] = sample
            if _sample_failures(sample, settings)[0]:
                early_rejected = True
                break
        if budget_exhausted or early_rejected:
            break
    samples = list(grid.values())
    ids = [sample.get("id") for sample in samples]
    invalid = {"surface_unresolved": [], "geometry_incomplete": [], "liquid_unknown": [], "water": [],
               "navigation_unknown": [], "navigation_unsupported": [], "slope_unknown": [], "steep": [],
               "navigation_actor_profile_unknown": [], "navigation_actor_profile_exceeded": [],
               "terrain_hole_without_collision_floor": [], "insufficient_headroom": []}
    headrooms = []
    for sample in samples:
        failures, headroom = _sample_failures(sample, settings)
        for code in failures:
            invalid[code].append(sample.get("id"))
        if headroom is not None:
            headrooms.append(headroom)
    descriptions = {
        "surface_unresolved": "A usable vertical layer is unresolved at one or more footprint samples.",
        "geometry_incomplete": "Static geometry coverage is incomplete at one or more footprint samples.",
        "liquid_unknown": "Dry-ground status is unknown at one or more footprint samples.",
        "water": "Water reaches above the selected floor at one or more footprint samples.",
        "navigation_unknown": "Local navigation support is unknown at one or more footprint samples.",
        "navigation_unsupported": "Local navigation does not support one or more footprint samples.",
        "navigation_actor_profile_unknown": "The baked navigation actor dimensions are unavailable.",
        "navigation_actor_profile_exceeded": "The requested actor exceeds the baked navigation radius or height.",
        "slope_unknown": "Selected-surface slope is unknown at one or more footprint samples.",
        "steep": "Selected-surface slope exceeds the requested limit.",
        "terrain_hole_without_collision_floor": "A terrain hole has no matching usable WMO collision floor.",
        "insufficient_headroom": "An overhead collision face leaves less clearance than the actor height.",
    }
    reasons.extend(_reason(code, descriptions[code], keys) for code, keys in invalid.items() if keys)
    good = [sample for sample in samples if _number(sample.get("z"))]
    roughness = {"maximum_plane_residual_yards": None, "rms_plane_residual_yards": None}
    edge_slopes, discontinuities = [], []
    if len(good) >= 3:
        # Center coordinates for a well-conditioned least-squares plane even on large map coordinates.
        cx = (rectangle["min_x"] + rectangle["max_x"]) / 2
        cy = (rectangle["min_y"] + rectangle["max_y"]) / 2
        matrix = np.array([(sample["x"] - cx, sample["y"] - cy, 1) for sample in good])
        heights = np.array([sample["z"] for sample in good])
        plane, _, rank, _ = np.linalg.lstsq(matrix, heights, rcond=None)
        if rank < 3:
            reasons.append(_reason("insufficient_surface_coverage", "Samples do not span a footprint plane.", ids))
        else:
            residual = heights - matrix @ plane
            roughness = {"maximum_plane_residual_yards": float(np.max(np.abs(residual))),
                         "rms_plane_residual_yards": float(np.sqrt(np.mean(residual ** 2))),
                         "plane_gradient": plane[:2].tolist(), "plane_elevation_at_center": float(plane[2]),
                         "plane_slope_degrees": math.degrees(math.atan(math.hypot(*plane[:2])))}
            if roughness["maximum_plane_residual_yards"] > settings["max_roughness_yards"]:
                reasons.append(_reason("roughness", "Whole-footprint plane residual exceeds the roughness limit.",
                                       ids, **roughness))
            if roughness["plane_slope_degrees"] > settings["max_slope_degrees"]:
                reasons.append(_reason("steep_plane", "Whole-footprint plane exceeds the slope limit.", ids))
        for position, sample in grid.items():
            if not _number(sample.get("z")):
                continue
            for neighbor_position in ((position[0] + 1, position[1]), (position[0], position[1] + 1)):
                neighbor = grid.get(neighbor_position)
                if not neighbor or not _number(neighbor.get("z")):
                    continue
                distance = math.hypot(sample["x"] - neighbor["x"], sample["y"] - neighbor["y"])
                delta = abs(sample["z"] - neighbor["z"])
                edge_slopes.append(math.degrees(math.atan2(delta, distance)))
                # The 0.05-yard allowance merges equivalent MAP/VMAP floors, not stair or cliff jumps.
                if delta > math.tan(math.radians(settings["max_slope_degrees"])) * distance + 0.05:
                    discontinuities.append({"sample_ids": [sample.get("id"), neighbor.get("id")],
                                            "distance_yards": distance, "elevation_delta_yards": delta,
                                            "surface_sources": [sample.get("surface_source"),
                                                                neighbor.get("surface_source")]})
        if discontinuities:
            reasons.append(_reason("surface_discontinuity", "Adjacent samples imply a steep edge or layer jump.",
                                   ids, edges=discontinuities))
    else:
        reasons.append(_reason("insufficient_surface_coverage", "Too few known floors to evaluate a footprint.", ids))
    nearby_structures, obstacles = [], []
    for model in structures:
        model_bounds = _model_rectangle(model)
        if model_bounds is None:
            if model.get("spawn_id") in {value for sample in samples for value in sample.get("structure_ids", [])}:
                obstacles.append({"spawn_id": model.get("spawn_id"), "model": model.get("model"),
                                  "reason": "intersecting structure bounds unavailable"})
            continue
        distance = math.hypot(max(expanded["min_x"] - model_bounds["max_x"], 0,
                                  model_bounds["min_x"] - expanded["max_x"]),
                              max(expanded["min_y"] - model_bounds["max_y"], 0,
                                  model_bounds["min_y"] - expanded["max_y"]))
        if distance > 50:
            continue
        nearby_structures.append({**model, "distance_to_footprint_yards": distance})
        if not good or not _overlap(expanded, model_bounds):
            continue
        min_z, max_z = min(row["z"] for row in good), max(row["z"] for row in good)
        if model_bounds["max_z"] <= min_z + 0.05 or model_bounds["min_z"] >= max_z + settings["actor_height_yards"]:
            continue
        supplies_floor = model.get("is_m2") is False and any(
            layer.get("spawn_id") == model.get("spawn_id") and layer.get("usable_floor") and
            _number(layer.get("z")) and abs(layer["z"] - sample["z"]) <= 0.05
            for sample in good for layer in sample.get("collision_layers", []))
        if not supplies_floor:
            obstacles.append({"spawn_id": model.get("spawn_id"), "model": model.get("model"),
                              "reason": "conservative collision model bounds intersect the actor volume",
                              "bounds": model.get("bounds")})
    if obstacles:
        reasons.append(_reason("obstacle_bounds", "Collision-model bounds imply an obstacle or unresolved risk.",
                               ids, obstacles=obstacles))
    slopes = [sample.get("surface_slope_degrees", sample.get("slope_degrees")) for sample in good
              if _number(sample.get("surface_slope_degrees", sample.get("slope_degrees")))]
    complete = len(samples) == len(x_axis) * len(y_axis)
    measured_failures = {"water", "steep", "roughness", "steep_plane", "surface_discontinuity",
                         "terrain_hole_without_collision_floor", "insufficient_headroom", "obstacle_bounds"}
    geometry_reasons = [row for row in reasons if not row["code"].startswith("navigation_")]
    plausible = False if any(row["code"] in measured_failures for row in geometry_reasons) else (
        True if complete and not geometry_reasons else None)
    result = {
        "status": "rejected_sampled_footprint" if reasons else "provisional_sampled_footprint",
        "bounds": rectangle, "actor_envelope_bounds": expanded,
        "center": {"x": (rectangle["min_x"] + rectangle["max_x"]) / 2,
                   "y": (rectangle["min_y"] + rectangle["max_y"]) / 2},
        "usable_dimensions_yards": {"width": rectangle["max_x"] - rectangle["min_x"],
                                    "height": rectangle["max_y"] - rectangle["min_y"]},
        "elevation": {"minimum": min((row["z"] for row in good), default=None),
                      "maximum": max((row["z"] for row in good), default=None),
                      "average": sum(row["z"] for row in good) / len(good) if good else None},
        "average_slope_degrees": sum(slopes) / len(slopes) if slopes else None,
        "maximum_slope_degrees": max(slopes + edge_slopes) if slopes or edge_slopes else None,
        "roughness": roughness,
        "navigation": {"matching_ground_support_samples": sum(row.get("nav_support") is True for row in samples),
                       "sample_count": len(samples), "reachability": "unknown",
                       "baked_actor_profiles": sorted({
                           (row["nav_agent_settings"].get("walkable_height"),
                            row["nav_agent_settings"].get("walkable_radius"),
                            row["nav_agent_settings"].get("walkable_climb"))
                           for row in samples if row.get("nav_agent_settings")}, key=repr),
                       "baked_actor_profile_columns": ["height_yards", "radius_yards", "climb_yards"],
                       "actor_specific_runtime_query": False},
        "headroom": {"minimum_observed_yards": min(headrooms) if headrooms else None,
                     "no_overhead_hit_samples": len(good) - len(headrooms),
                     "required_actor_height_yards": settings["actor_height_yards"]},
        "sampling": {"sample_ids": ids, "expected_sample_count": len(x_axis) * len(y_axis),
                     "observed_sample_count": len(samples), "complete": len(samples) == len(x_axis) * len(y_axis),
                     "maximum_spacing_yards": settings["footprint_spacing_yards"],
                     "actor_radius_yards": radius, "includes_requested_corners_and_edges":
                     not budget_exhausted and not early_rejected,
                     "includes_actor_radius_margin": not budget_exhausted and not early_rejected,
                     "continuous_coverage": False, "early_rejected": early_rejected},
        "nearby_obstacles": obstacles, "nearby_structures": nearby_structures,
        "nearby_content": _content_evidence(occupancy, rectangle),
        "rejection_reasons": reasons, "unknowns": list(LIMITATIONS),
        "confidence": "moderate sampled physical evidence" if not reasons else "unsuitable or unresolved",
        "safe_to_apply_automatically": False,
        "assessment": {
            "geometrically_plausible": plausible,
            "mmap_supported": True if complete and samples and all(
                row.get("nav_support") is True for row in samples) else
            False if any(row.get("nav_support") is False for row in samples) else None,
            "runtime_reachable": None, "actor_reachable": None, "blocked_by_dynamic_collision": None},
        "provenance": {"source": "World Inspector observations and bounded recorded occupancy",
                       "sample_ids": ids},
    }
    if not reasons:
        result["center"]["z"] = roughness["plane_elevation_at_center"]
        _rank(result)
    return result, budget_exhausted


def find_footprints(bounds, cells, observations, observe, occupancy, structures, options):
    """Find spatially distinct rectangular candidates using dense sampled actor envelopes.

    ``observe(x, y)`` must retain the query's surface/reference policy. Its cache
    and sample budget remain authoritative; unavailable samples reject candidates.
    Bounds, footprints, actor sizes and spacing are all in server-coordinate yards.
    """
    settings = {name: _option(options, name, default) for name, default in (
        ("footprint_width_yards", 20), ("footprint_height_yards", 20), ("actor_radius_yards", 0.5),
        ("actor_height_yards", 2), ("max_slope_degrees", 10), ("max_roughness_yards", 1),
        ("footprint_spacing_yards", 5), ("candidate_limit", 5), ("max_candidates_tested", 24))}
    settings["require_navigation"] = _option(options, "require_navigation", True)
    if not isinstance(settings["require_navigation"], bool):
        raise ValueError("require_navigation must be boolean")
    for name, value in settings.items():
        if name == "require_navigation":
            continue
        if (not _number(value) or value < 0 or value == 0 and
                name not in ("actor_radius_yards", "max_roughness_yards", "max_slope_degrees")):
            raise ValueError(f"{name} must be finite and positive (radius and roughness may be zero)")
    if settings["max_slope_degrees"] >= 90:
        raise ValueError("max_slope_degrees must be below 90")
    for name in ("candidate_limit", "max_candidates_tested"):
        if not isinstance(settings[name], int) or isinstance(settings[name], bool):
            raise ValueError(f"{name} must be an integer")
    original = _observation_list(observations)
    indexed = {row.get("id"): row for row in original}
    points = [_center(cell, indexed) for cell in cells] or [(row.get("x"), row.get("y")) for row in original]
    points = sorted({(x, y) for x, y in points if _number(x) and _number(y)})
    half_width, half_height = settings["footprint_width_yards"] / 2, settings["footprint_height_yards"] / 2
    margin = settings["actor_radius_yards"]
    points = [(x, y) for x, y in points if _contains(bounds, x - half_width - margin, y - half_height - margin) and
              _contains(bounds, x + half_width + margin, y + half_height + margin)]
    # Prefer centers with valid low-slope evidence, then spread inspections across the region.
    def quality(point):
        nearest = min(original, key=lambda row: math.hypot(row["x"] - point[0], row["y"] - point[1]), default={})
        slope = nearest.get("surface_slope_degrees", nearest.get("slope_degrees"))
        return (not _number(nearest.get("z")), nearest.get("nav_support") is not True,
                slope if _number(slope) else math.inf)

    points.sort(key=lambda point: (quality(point), point))
    passed, rejected, tested_centers, exhausted = [], [], [], False
    while (points and len(tested_centers) < settings["max_candidates_tested"] and
           len(passed) < settings["candidate_limit"]):
        if tested_centers:
            # Coverage comes first after the initial promising center; local quality breaks ties.
            point = min(points, key=lambda row: (-min(math.hypot(row[0] - old[0], row[1] - old[1])
                                                      for old in tested_centers), quality(row), row))
        else:
            point = points[0]
        points.remove(point)
        x, y = point
        rectangle = {"min_x": x - half_width, "max_x": x + half_width,
                     "min_y": y - half_height, "max_y": y + half_height}
        if any(_overlap(rectangle, row["bounds"]) for row in passed):
            continue
        tested_centers.append(point)
        result, exhausted = _evaluate(rectangle, observe, structures, occupancy, settings)
        result["id"] = f"footprint-{len(tested_centers)}"
        (passed if result["status"] == "provisional_sampled_footprint" else rejected).append(result)
        if exhausted:
            break
    passed.sort(key=lambda candidate: (_rank(candidate), candidate["id"]))
    candidates = passed[:settings["candidate_limit"]]
    for rank, candidate in enumerate(candidates, 1):
        candidate["rank"] = rank
    return {"candidates": candidates, "rejected_candidates": rejected, "unknowns": list(LIMITATIONS),
            "coverage": {"candidates_tested": len(tested_centers), "provisional_candidates_found": len(passed),
                         "candidates_returned": len(candidates), "candidates_rejected": len(rejected),
                         "remaining_center_count": len(points), "sample_budget_exhausted": exhausted,
                         "maximum_candidates_tested": settings["max_candidates_tested"],
                         "search_stopped_after_requested_candidates": len(passed) >= settings["candidate_limit"],
                         "ranking_scope": "tested candidates only; search stops once requested count is found",
                         "exhaustive_site_search": False, "settings_yards": settings}}
