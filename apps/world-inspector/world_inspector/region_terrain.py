"""Measured regional terrain, water and sampled navigation support.

This layer consumes point-inspector observations. It never reads map assets,
queries the database, or claims that adjacent MMAP samples establish a path.
Terrain forms use MAP elevations; selected collision floors remain separate.
"""

import math


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _mean(values):
    return sum(values) / len(values) if values else None


def _bounds(cells):
    return {"min_x": min(c["bounds"]["min_x"] for c in cells),
            "max_x": max(c["bounds"]["max_x"] for c in cells),
            "min_y": min(c["bounds"]["min_y"] for c in cells),
            "max_y": max(c["bounds"]["max_y"] for c in cells)}


def _center(cell):
    b = cell["bounds"]
    return ((b["min_x"] + b["max_x"]) / 2, (b["min_y"] + b["max_y"]) / 2)


def shared_edge(first, second):
    """Return a positive-length shared side, excluding diagonal contact."""
    a, b = first["bounds"], second["bounds"]
    eps = 1e-6
    lo_y, hi_y = max(a["min_y"], b["min_y"]), min(a["max_y"], b["max_y"])
    lo_x, hi_x = max(a["min_x"], b["min_x"]), min(a["max_x"], b["max_x"])
    if hi_y - lo_y > eps:
        if abs(a["max_x"] - b["min_x"]) < eps:
            return {"axis": "x", "coordinate": a["max_x"], "min": lo_y, "max": hi_y}
        if abs(b["max_x"] - a["min_x"]) < eps:
            return {"axis": "x", "coordinate": b["max_x"], "min": lo_y, "max": hi_y}
    if hi_x - lo_x > eps:
        if abs(a["max_y"] - b["min_y"]) < eps:
            return {"axis": "y", "coordinate": a["max_y"], "min": lo_x, "max": hi_x}
        if abs(b["max_y"] - a["min_y"]) < eps:
            return {"axis": "y", "coordinate": b["max_y"], "min": lo_x, "max": hi_x}
    return None


def _adjacency(cells):
    graph = {c["id"]: [] for c in cells}
    edges = []
    for i, first in enumerate(cells):
        for second in cells[i + 1:]:
            edge = shared_edge(first, second)
            if edge:
                graph[first["id"]].append(second["id"])
                graph[second["id"]].append(first["id"])
                edges.append((first["id"], second["id"], edge))
    return graph, edges


def _components(ids, graph, predicate=None):
    remaining, groups = set(ids), []
    while remaining:
        # IDs can be strings or integers; sorting by text keeps the result stable.
        seed = min(remaining, key=str)
        remaining.remove(seed)
        group, pending = [], [seed]
        while pending:
            node = pending.pop()
            group.append(node)
            for neighbor in graph[node]:
                if neighbor in remaining and (predicate is None or predicate(node, neighbor)):
                    remaining.remove(neighbor)
                    pending.append(neighbor)
        groups.append(sorted(group, key=str))
    return groups


def _plane(samples):
    """Least-squares local plane and residuals, with coordinates centered first."""
    if len(samples) < 3:
        return None
    x0, y0, z0 = (_mean([s[k] for s in samples]) for k in ("x", "y", "terrain_z"))
    xx = xy = yy = xz = yz = 0.0
    for sample in samples:
        x, y, z = sample["x"] - x0, sample["y"] - y0, sample["terrain_z"] - z0
        xx += x * x
        xy += x * y
        yy += y * y
        xz += x * z
        yz += y * z
    determinant = xx * yy - xy * xy
    if determinant <= 1e-12 * max(1.0, xx * yy):
        return None
    gx, gy = (xz * yy - yz * xy) / determinant, (yz * xx - xz * xy) / determinant
    residuals = [s["terrain_z"] - z0 - gx * (s["x"] - x0) - gy * (s["y"] - y0) for s in samples]
    length = math.hypot(gx, gy)
    return {"gradient": [gx, gy], "slope_degrees": math.degrees(math.atan(length)),
            "downhill_unit_xy": [-gx / length, -gy / length] if length > 1e-9 else None,
            "downhill_angle_xy_degrees": math.degrees(math.atan2(-gy, -gx)) % 360 if length > 1e-9 else None,
            "roughness_rms_yards": math.sqrt(_mean([r * r for r in residuals])),
            "roughness_max_yards": max(abs(r) for r in residuals)}


def _wet(sample):
    # in_water alone depends on actor/reference height: shallow water can be
    # below the sampled actor while still covering its supporting floor.
    status = sample.get("liquid_status")
    if status in (None, "unknown", "unknown_vertical_layer"):
        return None
    if status in ("no_liquid_found", "dry"):
        return False
    depth = sample.get("water_depth")
    if _number(depth):
        return depth > 0
    if sample.get("in_water") is True or sample.get("underwater") is True:
        return True
    return None


def _fractions(states):
    count = len(states)
    return {"positive": sum(s is True for s in states) / count if count else 0.0,
            "negative": sum(s is False for s in states) / count if count else 0.0,
            "unknown": sum(s is None for s in states) / count if count else 1.0}


def _cell_model(cell, observations):
    ids = list(dict.fromkeys(cell.get("sample_ids", []) + cell.get("corner_sample_ids", []) +
                             ([cell["center_sample_id"]] if cell.get("center_sample_id") is not None else [])))
    samples = [observations[sid] for sid in ids if sid in observations]
    terrain = [s for s in samples if all(_number(s.get(k)) for k in ("x", "y", "terrain_z"))]
    heights = [s["terrain_z"] for s in terrain]
    # Terrain normals/slopes refer to MAP terrain even when a selected VMAP
    # floor lies beneath it. Prefer the explicit terrain slope if supplied.
    slopes = [s.get("terrain_slope_degrees", s.get("slope_degrees")) for s in terrain]
    slopes = [s for s in slopes if _number(s)]
    plane = _plane(terrain)
    average_slope = _mean(slopes) if slopes else plane["slope_degrees"] if plane else None
    slope_estimates = slopes + ([plane["slope_degrees"]] if plane else [])
    maximum_slope = max(slope_estimates) if slope_estimates else None
    roughness = plane["roughness_rms_yards"] if plane else None
    height_range = max(heights) - min(heights) if heights else None
    if not terrain:
        label = "unknown_terrain"
    elif any(s.get("terrain_hole") is True for s in samples):
        label = "terrain_hole_area"
    elif maximum_slope is None or roughness is None:
        label = "incomplete_terrain"
    elif maximum_slope >= 35:
        label = "steep_terrain"
    elif maximum_slope >= 12:
        label = "sloping_terrain"
    elif roughness > 1.5:
        label = "rough_terrain"
    elif maximum_slope > 5:
        label = "gently_sloping_terrain"
    else:
        label = "relatively_flat_terrain"
    water = _fractions([_wet(s) for s in samples] + [None] * (len(ids) - len(samples)))
    nav = _fractions([s.get("nav_support") if isinstance(s.get("nav_support"), bool) else None
                      for s in samples] + [None] * (len(ids) - len(samples)))
    b = cell["bounds"]
    area = (b["max_x"] - b["min_x"]) * (b["max_y"] - b["min_y"])
    center_sample = observations.get(cell.get("center_sample_id"), {})
    center_z = center_sample.get("terrain_z")
    return {"id": cell["id"], "bounds": dict(b), "area_yards2": area,
            "depth": cell.get("depth"), "center_sample_id": cell.get("center_sample_id"),
            "sample_ids": ids, "terrain_sample_ids": [s["id"] for s in terrain],
            "terrain_class": label, "elevation_min": min(heights) if heights else None,
            "elevation_max": max(heights) if heights else None,
            "elevation_mean": _mean(heights), "elevation_range_yards": height_range,
            "representative_elevation": center_z if _number(center_z) else _mean(heights),
            "slope_mean_degrees": average_slope, "slope_max_degrees": maximum_slope,
            "roughness_rms_yards": roughness,
            "roughness_max_yards": plane["roughness_max_yards"] if plane else None,
            "plane_gradient": plane["gradient"] if plane else None,
            "plane_slope_degrees": plane["slope_degrees"] if plane else None,
            "downhill_unit_xy": plane["downhill_unit_xy"] if plane else None,
            "downhill_angle_xy_degrees": plane["downhill_angle_xy_degrees"] if plane else None,
            "angle_convention": "0 at +X; increasing toward +Y (atan2(delta_y, delta_x))",
            "terrain_known_fraction": len(terrain) / len(ids) if ids else 0.0,
            "water_fraction": water, "navigation_fraction": nav,
            "structure_ids": sorted({sid for s in samples for sid in s.get("structure_ids", [])}, key=str),
            "unknowns": sorted({u for s in samples for u in s.get("unknowns", [])}),
            "source": "WorldInspector point observations; MAP terrain elevations",
            "confidence": "sampled", "unsampled_interior_verified": False}


def _evidence(cells):
    return {"cell_ids": [c["id"] for c in cells],
            "sample_ids": sorted({sid for c in cells for sid in c["sample_ids"]}, key=str)}


def _segment(group, by_id, index):
    cells = [by_id[cid] for cid in group]
    heights = [c["representative_elevation"] for c in cells if _number(c["representative_elevation"])]
    area = sum(c["area_yards2"] for c in cells)
    elevation = (sum(c["representative_elevation"] * c["area_yards2"] for c in cells
                     if _number(c["representative_elevation"])) /
                 sum(c["area_yards2"] for c in cells if _number(c["representative_elevation"]))) if heights else None
    return {"id": f"terrain_segment_{index}", "classification": cells[0]["terrain_class"],
            "bounds": _bounds(cells), "area_yards2": area, "elevation_mean": elevation,
            "elevation_min": min(c["elevation_min"] for c in cells if c["elevation_min"] is not None)
            if heights else None,
            "elevation_max": max(c["elevation_max"] for c in cells if c["elevation_max"] is not None)
            if heights else None, "evidence": _evidence(cells), "confidence": "sampled",
            "source": "shared-side terrain-cell segmentation",
            "unknowns": ["Cell boundaries approximate sampled terrain forms; "
                         "interiors between samples are unverified."]}


def _landforms(segments, by_id, graph, bounds):
    features = []
    for segment in segments:
        ids = segment["evidence"]["cell_ids"]
        cells = [by_id[cid] for cid in ids]
        z = segment["elevation_mean"]
        if z is None or segment["classification"] in ("unknown_terrain", "incomplete_terrain", "terrain_hole_area"):
            continue
        b = segment["bounds"]
        width, height = b["max_x"] - b["min_x"], b["max_y"] - b["min_y"]
        elongation = max(width, height) / min(width, height)
        neighboring = sorted({nid for cid in ids for nid in graph[cid] if nid not in ids}, key=str)
        surrounding = {"positive_x": [], "negative_x": [], "positive_y": [], "negative_y": []}
        for cid in ids:
            cell = by_id[cid]
            x, y = _center(cell)
            for nid in graph[cid]:
                if nid in ids or by_id[nid]["representative_elevation"] is None:
                    continue
                other = by_id[nid]
                ox, oy = _center(other)
                edge = shared_edge(cell, other)
                direction = (("positive_x" if ox > x else "negative_x") if edge["axis"] == "x" else
                             ("positive_y" if oy > y else "negative_y"))
                surrounding[direction].append(other["representative_elevation"] - cell["representative_elevation"])
        deltas = {direction: _mean(values) for direction, values in surrounding.items()}
        higher = {d for d, v in deltas.items() if v is not None and v >= 3}
        lower = {d for d, v in deltas.items() if v is not None and v <= -3}
        opposite_high = {"positive_y", "negative_y"} <= higher if width >= height else {
            "positive_x", "negative_x"} <= higher
        opposite_low = {"positive_y", "negative_y"} <= lower if width >= height else {
            "positive_x", "negative_x"} <= lower
        touches_boundary = any(abs(b[key] - bounds[key]) < 1e-6 for key in bounds)
        form = None
        if elongation >= 2 and opposite_high and len(ids) >= 2:
            form = "possible_valley"
        elif len(higher) == 4 and not touches_boundary:
            form = "possible_basin"
        elif len(higher) >= 3 and not touches_boundary:
            form = "possible_depression"
        elif elongation >= 2 and opposite_low and len(ids) >= 2:
            form = "possible_ridge"
        elif len(lower) >= 3 and segment["classification"] == "relatively_flat_terrain":
            form = "possible_plateau"
        elif len(lower) >= 3 and not touches_boundary:
            form = "possible_hill"
        if form:
            evidence = _evidence(cells + [by_id[nid] for nid in neighboring])
            features.append({"id": f"terrain_feature_{len(features) + 1}", "classification": form,
                             "bounds": dict(b), "area_yards2": segment["area_yards2"],
                             "confidence": "possible", "source": "surrounding sampled MAP terrain",
                             "evidence": evidence,
                             "measurements": {"elongation": elongation, "surrounding_elevation_delta_yards": deltas,
                                              "touches_region_boundary": touches_boundary},
                             "unknowns": ["Landform identity is inferred from bounded samples; verify in-game.",
                                          "Unsampled outlets, vertical layers and paths are unresolved."]})
    return features


def _barriers(cells, by_id, graph, edges):
    barriers = []
    steep = [c["id"] for c in cells if c["terrain_class"] == "steep_terrain"]
    for group in _components(steep, graph):
        members = [by_id[cid] for cid in group]
        if len(group) < 2:
            continue
        max_slope = max(c["slope_max_degrees"] for c in members)
        relief = max(c["elevation_max"] for c in members) - min(c["elevation_min"] for c in members)
        kind = "likely_cliff_band" if max_slope >= 50 and relief >= 5 else "continuous_steep_terrain"
        barriers.append({"id": f"terrain_barrier_{len(barriers) + 1}", "classification": kind,
                         "bounds": _bounds(members), "evidence": _evidence(members),
                         "measurements": {"max_slope_degrees": max_slope, "elevation_range_yards": relief},
                         "confidence": "possible", "source": "adjacent steep sampled terrain cells",
                         "unknowns": ["Steepness alone does not establish impassability; native paths are untested."]})
    boundary_edges = []
    for first_id, second_id, edge in edges:
        first, second = by_id[first_id], by_id[second_id]
        z1, z2 = first["representative_elevation"], second["representative_elevation"]
        distance = math.dist(_center(first), _center(second))
        gradient = math.degrees(math.atan(abs(z1 - z2) / distance)) if z1 is not None and z2 is not None else None
        types = []
        if gradient is not None and gradient >= 35:
            types.append("sharp_elevation_boundary")
        if first["water_fraction"]["positive"] > 0 and second["water_fraction"]["negative"] > 0 or (
                second["water_fraction"]["positive"] > 0 and first["water_fraction"]["negative"] > 0):
            types.append("sampled_water_boundary")
        if (first["terrain_class"] == "terrain_hole_area") != (second["terrain_class"] == "terrain_hole_area"):
            types.append("sampled_terrain_hole_edge")
        if types:
            boundary_edges.append({"cell_ids": [first_id, second_id], "shared_edge": edge,
                                   "classifications": types, "center_gradient_degrees": gradient,
                                   "sample_ids": _evidence([first, second])["sample_ids"]})
    # Shared boundaries, unlike steep cell bands, are not resolved collision
    # walls. Keep their coordinates and provenance instead of asserting a wall.
    return {"connected_features": barriers, "boundary_edges": boundary_edges,
            "collision_walls": [], "collision_wall_status": "unknown",
            "unknowns": ["Vertical collision-wall continuity and dynamic blockers "
                         "are not established by point floors."]}


def _coverage(cells, field, graph, by_id):
    area = sum(c["area_yards2"] for c in cells)
    values = {key: sum(c["area_yards2"] * c[field][key] for c in cells)
              for key in ("positive", "negative", "unknown")}
    supported = [c["id"] for c in cells if c[field]["positive"] > 0.5]
    components = [{"id": f"sampled_component_{index + 1}",
                   "classification": "sampled_support_patch" if field == "navigation_fraction" else
                   "sampled_water_patch", "bounds": _bounds([by_id[cid] for cid in group]),
                   "area_yards2": sum(by_id[cid]["area_yards2"] for cid in group),
                   "evidence": _evidence([by_id[cid] for cid in group]), "confidence": "sampled",
                   "native_reachability_verified": False}
                  for index, group in enumerate(_components(supported, graph))]
    return {"positive_area_estimate_yards2": values["positive"],
            "negative_area_estimate_yards2": values["negative"], "unknown_area_estimate_yards2": values["unknown"],
            "positive_fraction": values["positive"] / area if area else 0.0,
            "negative_fraction": values["negative"] / area if area else 0.0,
            "unknown_fraction": values["unknown"] / area if area else 1.0,
            "sampled_components": components,
            "evidence": _evidence(cells),
            "source": "area-weighted within-cell sample fractions", "confidence": "sampled_estimate",
            "boundary_resolution_yards": max((max(c["bounds"]["max_x"] - c["bounds"]["min_x"],
                                                  c["bounds"]["max_y"] - c["bounds"]["min_y"]) for c in cells),
                                             default=None),
            "unsampled_interior_verified": False}


def analyze_terrain(cells, observations, bounds):
    """Analyze bounded adaptive leaves and retain traceable point evidence.

    All dimensions and elevations use server yards. Coverage and landforms are
    estimates at the sampling resolution, never whole-surface certification.
    """
    modeled = [_cell_model(cell, observations) for cell in cells]
    by_id = {c["id"]: c for c in modeled}
    graph, edges = _adjacency(modeled)

    def coherent(first_id, second_id):
        first, second = by_id[first_id], by_id[second_id]
        if first["terrain_class"] != second["terrain_class"]:
            return False
        a, b = first["representative_elevation"], second["representative_elevation"]
        if a is None or b is None:
            return a is b
        # Same-class flats at different levels must not collapse into one area.
        tolerance = max(3.0, math.dist(_center(first), _center(second)) * 0.15)
        return abs(a - b) <= tolerance or first["terrain_class"] in ("steep_terrain", "sloping_terrain")

    segments = [_segment(group, by_id, index + 1)
                for index, group in enumerate(_components(by_id, graph, coherent))]
    area = sum(c["area_yards2"] for c in modeled)
    known = sum(c["area_yards2"] * c["terrain_known_fraction"] for c in modeled)
    mean = sum(c["elevation_mean"] * c["area_yards2"] * c["terrain_known_fraction"] for c in modeled
               if c["elevation_mean"] is not None) / known if known else None
    variance = sum(c["area_yards2"] * c["terrain_known_fraction"] * (c["elevation_mean"] - mean) ** 2
                   for c in modeled if c["elevation_mean"] is not None) / known if known else None
    elevations = [s["terrain_z"] for c in modeled for sid in c["terrain_sample_ids"]
                  for s in [observations[sid]] if _number(s.get("terrain_z"))]
    water = _coverage(modeled, "water_fraction", graph, by_id)
    used_samples = {sid for cell in modeled for sid in cell["sample_ids"]}
    wet_samples = [observations[sid] for sid in sorted(used_samples, key=str) if sid in observations and
                   _wet(observations[sid]) is True and _number(observations[sid].get("water_depth"))]
    water.update({"basis": "liquid above the selected supporting floor; actor submersion is separate",
                  "depth_min_yards": min((s["water_depth"] for s in wet_samples), default=None),
                  "depth_max_yards": max((s["water_depth"] for s in wet_samples), default=None),
                  "depth_sample_ids": [s["id"] for s in wet_samples],
                  "waterbody_type": "unknown",
                  "unknowns": ["Pond, lake, river and coastline semantics "
                               "require broader geometry or visual evidence."]})
    navigation = _coverage(modeled, "navigation_fraction", graph, by_id)
    navigation.update({"basis": "local MMAP support samples; shared-side adjacency is spatial only",
                       "reachability": "unknown", "native_paths_tested": False,
                       "unknowns": ["Adjacent supported cells do not establish a Detour path or live reachability.",
                                    "Navigation islands, chokepoints and entrances need native/runtime path queries."]})
    return {"units": "yards", "statistics": {
                "area_yards2": area, "terrain_known_area_estimate_yards2": known,
                "terrain_unknown_area_estimate_yards2": area - known,
                "elevation_min": min(elevations) if elevations else None,
                "elevation_max": max(elevations) if elevations else None,
                "elevation_range_yards": max(elevations) - min(elevations) if elevations else None,
                "elevation_mean": mean,
                "between_cell_elevation_stddev_yards": math.sqrt(variance) if variance is not None else None,
                "basis": "MAP terrain; sample extrema and area-weighted cell means",
                "evidence": _evidence(modeled),
                "confidence": "sampled_estimate"},
            "cells": modeled, "segments": segments, "features": _landforms(segments, by_id, graph, bounds),
            "barriers": _barriers(modeled, by_id, graph, edges), "water": water,
            "navigation_coverage": navigation,
            "unknowns": ["Subcell terrain, thin barriers and structures between samples may be missed.",
                         "Landform names are inferred; an in-game comparison remains required.",
                         "Selected stacked floors are separate from the MAP terrain landform model."]}
