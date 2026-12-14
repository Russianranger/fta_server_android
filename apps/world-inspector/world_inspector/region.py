"""Bounded regional reasoning over authoritative WorldInspector observations."""

import datetime
import hashlib
import heapq
import json
import math
from collections import Counter
from pathlib import Path

from . import __version__
from .dbc import DbcCatalog
from .geometry import Geometry
from .inspector import validate_location
from .navigation import Navigation
from .region_footprints import find_footprints
from .region_occupancy import analyze_occupancy, collect_region_content
from .region_terrain import analyze_terrain


DETAIL = {"coarse": (75, 1, 400), "standard": (50, 2, 1200), "fine": (40, 3, 1800)}
BOUND_KEYS = ("min_x", "max_x", "min_y", "max_y")


def number(value, name, low, high):
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or
            not low <= value <= high):
        raise ValueError(f"{name} must be finite and between {low} and {high}")
    return float(value)


def normalize_query(map_id, center_x=None, center_y=None, width=None, height=None,
                    min_x=None, max_x=None, min_y=None, max_y=None, z=None, units="yards", detail="standard",
                    phase_mask=1, spawn_mask=1, actor_radius=0.5, actor_height=2, footprint=(20, 20),
                    max_slope=10, max_roughness=1, footprint_spacing=5, max_samples=None, candidate_limit=5):
    """Coordinates/Z always use server yards; units converts dimensions, never absolute coordinates."""
    if units not in ("yards", "meters") or detail not in DETAIL:
        raise ValueError("units must be yards or meters; detail must be coarse, standard or fine")
    factor = 1 if units == "yards" else 1 / 0.9144
    rect_values = (min_x, max_x, min_y, max_y)
    center_values = (center_x, center_y, width, height)
    if all(value is not None for value in rect_values) and all(value is None for value in center_values):
        bounds = dict(zip(BOUND_KEYS, rect_values))
    elif all(value is None for value in rect_values) and all(value is not None for value in center_values):
        validate_location(map_id, center_x, center_y, z)
        w = number(width, "width", 1 / factor, 1000 / factor) * factor
        h = number(height, "height", 1 / factor, 1000 / factor) * factor
        bounds = {"min_x": center_x - w / 2, "max_x": center_x + w / 2,
                  "min_y": center_y - h / 2, "max_y": center_y + h / 2}
    else:
        raise ValueError("use either center_x/center_y/width/height or all four min/max bounds")
    validate_location(map_id, bounds["min_x"], bounds["min_y"], z)
    validate_location(map_id, bounds["max_x"], bounds["max_y"], z)
    number(bounds["max_x"] - bounds["min_x"], "X span in yards", 1, 1000)
    number(bounds["max_y"] - bounds["min_y"], "Y span in yards", 1, 1000)
    for name, value, low, high in (("phase_mask", phase_mask, 1, 0xFFFFFFFF),
                                  ("spawn_mask", spawn_mask, 1, 0xFFFFFFFF),
                                  ("max_samples", DETAIL[detail][2] if max_samples is None else max_samples, 64, 3000),
                                  ("candidate_limit", candidate_limit, 1, 10)):
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise ValueError(f"{name} must be an integer between {low} and {high}")
    if not isinstance(footprint, (list, tuple)) or len(footprint) != 2:
        raise ValueError("footprint requires width and height")
    options = {"actor_radius_yards": number(actor_radius, "actor_radius", 0, 10 / factor) * factor,
               "actor_height_yards": number(actor_height, "actor_height", 0.1 / factor, 20 / factor) * factor,
               "footprint_width_yards": number(footprint[0], "footprint width", 1 / factor, 100 / factor) * factor,
               "footprint_height_yards": number(footprint[1], "footprint height", 1 / factor, 100 / factor) * factor,
               "max_slope_degrees": number(max_slope, "max_slope", 0, 45),
               "max_roughness_yards": number(max_roughness, "max_roughness", 0, 10 / factor) * factor,
               "footprint_spacing_yards": number(footprint_spacing, "footprint_spacing", 0.5 / factor,
                                                10 / factor) * factor,
               "candidate_limit": candidate_limit, "max_candidates_tested": 48}
    return {"map_id": map_id, "bounds": bounds, "reference_z": z, "phase_mask": phase_mask,
            "spawn_mask": spawn_mask, "detail": detail,
            "max_samples": DETAIL[detail][2] if max_samples is None else max_samples,
            "input_dimension_units": units, "coordinate_units": "yards", "dimension_to_yards": factor,
            "footprint_options": options, "scope": "bounded_area", "full_zone_exploration": False}


class SampleBudgetExceeded(RuntimeError):
    pass


def _compact(point, identifier, source_ids):
    geometry, placement, liquid = point["geometry"], point["placement"], point["liquid"]
    surface, nav, location = placement["selected_surface"], point["navigation"], point["location"]
    floor = surface["z"] if surface else None
    selected_nav = nav.get("selected")
    nav_source = next((row for row in nav.get("sources", [])
                       if selected_nav and row["path"] == selected_nav.get("source")), {})
    raw = {key: point[key] for key in ("query", "geometry", "placement", "liquid", "navigation", "location")}
    raw["geometry"] = {key: value for key, value in geometry.items() if key != "provenance"}
    raw["navigation"] = {key: value for key, value in nav.items() if key != "sources"}
    area, zone = location.get("area") or {}, location.get("zone") or {}
    return {"id": identifier, "x": point["query"]["x"], "y": point["query"]["y"], "z": floor,
            "terrain_z": geometry.get("terrain_height"), "terrain_hole": geometry.get("terrain_hole"),
            "slope_degrees": geometry.get("terrain_slope_degrees"), "normal": geometry.get("terrain_normal"),
            "surface_slope_degrees": surface.get("slope_degrees") if surface else None,
            "surface_normal": surface.get("normal", geometry.get("terrain_normal")) if surface else None,
            "selected_surface": surface, "surface_source": surface.get("source") if surface else None,
            "surface_model": surface.get("model") if surface else None,
            "surface_spawn_id": surface.get("spawn_id") if surface else None,
            "collision_layers": geometry.get("collision_surfaces", []),
            "structure_ids": [row["spawn_id"] for row in geometry.get("nearby_structures", [])],
            "geometry_complete": placement["static_geometry_complete"], "source_status": geometry["source_status"],
            "liquid_status": liquid["status"], "in_water": liquid.get("in_water"),
            "underwater": liquid.get("underwater"), "water_height": liquid.get("height"),
            "water_depth": None if floor is None or liquid.get("height") is None else liquid["height"] - floor,
            "nav_support": nav["walkable"] if surface else None, "nav_selected": selected_nav,
            "nav_agent_settings": {key: nav_source.get(key) for key in
                                   ("walkable_height", "walkable_radius", "walkable_climb")},
            "area_id": area.get("id"), "zone_id": zone.get("id"), "area_name": area.get("name"),
            "zone_name": zone.get("name"), "indoors": location.get("indoors"),
            "source_ids": source_ids, "point_evidence": raw}


def _cell(identifier, bounds, depth, observe):
    cx, cy = (bounds["min_x"] + bounds["max_x"]) / 2, (bounds["min_y"] + bounds["max_y"]) / 2
    corners = [observe(x, y)["id"] for x in (bounds["min_x"], bounds["max_x"])
               for y in (bounds["min_y"], bounds["max_y"])]
    center = observe(cx, cy)["id"]
    return {"id": identifier, "bounds": bounds, "depth": depth, "center": {"x": cx, "y": cy},
            "area_yards2": (bounds["max_x"] - bounds["min_x"]) * (bounds["max_y"] - bounds["min_y"]),
            "center_sample_id": center, "corner_sample_ids": corners, "sample_ids": corners + [center]}


def _priority(cell, observations, content_reports):
    samples = [observations[key] for key in cell["sample_ids"]]
    heights = [row["terrain_z"] for row in samples if row["terrain_z"] is not None]
    slopes = [row["slope_degrees"] for row in samples if row["slope_degrees"] is not None]
    reasons, score = [], 0
    span = min(cell["bounds"]["max_x"] - cell["bounds"]["min_x"],
               cell["bounds"]["max_y"] - cell["bounds"]["min_y"])
    if heights and max(heights) - min(heights) > max(2, span * 0.15):
        reasons.append("elevation_change")
        score += 3
    if slopes and max(slopes) > 25:
        reasons.append("steep_terrain")
        score += 2
    for key in ("terrain_hole", "nav_support", "liquid_status", "indoors", "surface_source"):
        if len({row[key] for row in samples}) > 1:
            reasons.append(key + "_boundary")
            score += 3
    if any(row["collision_layers"] or row["structure_ids"] for row in samples):
        reasons.append("collision_or_structure")
        score += 2
    if all(row["z"] is not None and row["nav_support"] is True for row in samples) and slopes and max(slopes) < 12:
        reasons.append("potential_build_site")
        score += 1
    b = cell["bounds"]
    content_keys = set()
    for report in content_reports:
        for kind in ("creatures", "gameobjects", "patrols"):
            for row in report.get(kind, {}).get("items") or []:
                x, y = row.get("x"), row.get("y")
                if x is not None and y is not None and b["min_x"] <= x <= b["max_x"] and b["min_y"] <= y <= b["max_y"]:
                    content_keys.add((kind, row.get("guid"), row.get("owner_guid"), row.get("path_id"),
                                      row.get("point"), x, y))
    if len(content_keys) >= 3:
        reasons.append("recorded_content_concentration")
        score += 2
    return score, reasons


def adaptive_cells(bounds, observe, observations, content_reports, detail, survey_budget):
    spacing, max_depth, _ = DETAIL[detail]
    width, height = bounds["max_x"] - bounds["min_x"], bounds["max_y"] - bounds["min_y"]
    nx, ny = max(1, math.ceil(width / spacing)), max(1, math.ceil(height / spacing))
    while (nx + 1) * (ny + 1) + nx * ny > survey_budget * 0.7:
        if nx >= ny and nx > 1:
            nx -= 1
        elif ny > 1:
            ny -= 1
        else:
            break
    leaves, heap = {}, []
    def enqueue(cell):
        score, reasons = _priority(cell, observations, content_reports)
        cell["refinement_evidence"] = reasons
        leaves[cell["id"]] = cell
        if score and cell["depth"] < max_depth:
            heapq.heappush(heap, (-score, cell["depth"], cell["id"]))
    for ix in range(nx):
        for iy in range(ny):
            b = {"min_x": bounds["min_x"] + width * ix / nx, "max_x": bounds["min_x"] + width * (ix + 1) / nx,
                 "min_y": bounds["min_y"] + height * iy / ny, "max_y": bounds["min_y"] + height * (iy + 1) / ny}
            enqueue(_cell(f"cell-{ix}-{iy}", b, 0, observe))
    while heap and len(observations) + 8 <= survey_budget:
        _, _, key = heapq.heappop(heap)
        parent = leaves.pop(key)
        b = parent["bounds"]
        xs = (b["min_x"], parent["center"]["x"], b["max_x"])
        ys = (b["min_y"], parent["center"]["y"], b["max_y"])
        for ix in range(2):
            for iy in range(2):
                child = {"min_x": xs[ix], "max_x": xs[ix + 1], "min_y": ys[iy], "max_y": ys[iy + 1]}
                enqueue(_cell(f"{key}-{ix}{iy}", child, parent["depth"] + 1, observe))
    return sorted(leaves.values(), key=lambda row: row["id"]), {
        "initial_grid": [nx, ny], "initial_spacing_yards": [width / nx, height / ny],
        "maximum_refinement_depth": max_depth, "survey_budget": survey_budget,
        "pending_refinements": len(heap), "method": "priority quadtree, shared corners and centers",
        "coverage": "entire rectangle represented by nonoverlapping sampled leaf cells"}


class RegionInspector:
    def __init__(self, point_inspector):
        self.point = point_inspector

    def inspect(self, include_evidence=False, evidence_dir=None, cache_dir=None, visual=None, store_dir=None,
                runtime_dir=None, runtime_actor_kind=None, runtime_actor_guid=None, runtime_anchor=None,
                runtime_instance_id=0, runtime_max_points=512, runtime_timeout=120, **arguments):
        if not isinstance(include_evidence, bool):
            raise ValueError("include_evidence must be boolean")
        query = normalize_query(**arguments)
        if runtime_dir:
            query["footprint_options"]["require_navigation"] = False
        point, b = self.point, query["bounds"]
        store = None
        if store_dir:
            from .evidence_store import EvidenceStore
            store = EvidenceStore(point.data_dir, store_dir)
        derived = {}
        # Recreate cheap catalogs/read caches per region. Long-running JSONL must see changed source bytes.
        if isinstance(point.dbc, DbcCatalog):
            point.dbc = DbcCatalog(point.data_dir)
            point.geometry = Geometry(point.data_dir)
            point.navigation = Navigation(point.data_dir)
        cache, cached = None, None
        if cache_dir:
            from .region_cache import RegionCache
            cache = RegionCache(point.data_dir, cache_dir, query)
            cached = cache.load()
        observations, sources, structures, used, hits = {}, {}, {}, {}, 0
        previous = cached.get("observations", {}) if cached else {}
        if cached:
            sources.update({row["id"]: row for row in cached.get("sources", [])})
            structures.update({str(row["spawn_id"]): row for row in cached.get("structures", [])})
        def register(report):
            ids = []
            for row in report["geometry"].get("provenance", []) + report["navigation"].get("sources", []) + report.get(
                    "dbc_sources", []):
                key = "source-" + hashlib.sha256((row["path"] + row.get("sha256", "")).encode()).hexdigest()[:16]
                sources[key] = dict(row, id=key)
                ids.append(key)
            for row in report["geometry"].get("nearby_structures", []):
                structures[str(row["spawn_id"])] = row
            return ids
        def observe(x, y, reference_z=None):
            nonlocal hits
            x, y = round(x, 9), round(y, 9)
            ref = query["reference_z"] if reference_z is None else reference_z
            key = "p-" + hashlib.sha256(json.dumps([x, y, ref], separators=(",", ":")).encode()).hexdigest()[:16]
            if key in observations:
                return observations[key]
            if len(observations) >= query["max_samples"]:
                raise SampleBudgetExceeded("bounded region sample budget exhausted")
            if key in previous:
                row = previous[key]
                hits += 1
            else:
                report = point.inspect(query["map_id"], x, y, z=ref, radius=0.01,
                                       phase_mask=query["phase_mask"], spawn_mask=query["spawn_mask"],
                                       collision_height=query["footprint_options"]["actor_height_yards"],
                                       include_content=False)
                row = _compact(report, key, register(report))
            observations[key] = row
            used[key] = row
            return row
        cx, cy = (b["min_x"] + b["max_x"]) / 2, (b["min_y"] + b["max_y"]) / 2
        radius = math.hypot(b["max_x"] - b["min_x"], b["max_y"] - b["min_y"]) / 2
        broad = point.inspect(query["map_id"], cx, cy, z=query["reference_z"], radius=radius,
                              phase_mask=query["phase_mask"], spawn_mask=query["spawn_mask"], include_content=False)
        register(broad)
        reports = collect_region_content(point, query["map_id"], b, query["phase_mask"], query["spawn_mask"])
        survey_budget = max(32, int(query["max_samples"] * 0.55))
        cells, sampling = adaptive_cells(b, observe, observations, reports, query["detail"], survey_budget)
        terrain = store.load_terrain(query, cells) if store else None
        if store:
            derived["terrain"] = dict(store.cache_metadata)
        if terrain is None:
            terrain = analyze_terrain(cells, observations, b)
            if store:
                derived["terrain"] = store.save_terrain(query, cells, observations, terrain,
                                                      list(sources.values()), list(structures.values()))
        anchors = {"flight_nodes": broad["nearby_flight_nodes"], "safe_locations": broad["nearby_safe_locations"],
                   "trigger_volumes": broad["nearby_area_triggers"]}
        occupancy_inputs = {"bounds": b, "cells": cells, "observations": list(observations.values()),
                            "content_reports": reports, "structures": list(structures.values()), "anchors": anchors}
        occupancy = store.load_derivation("occupancy", query, occupancy_inputs) if store else None
        if store:
            derived["occupancy"] = dict(store.cache_metadata)
        if occupancy is None:
            occupancy = analyze_occupancy(b, cells, list(observations.values()), reports,
                                          list(structures.values()), anchors)
            if store:
                derived["occupancy"] = store.save_derivation(
                    "occupancy", query, occupancy_inputs, occupancy, list(sources.values()), observations,
                    list(structures.values()))
        footprints = find_footprints(b, cells, observations, observe, occupancy, list(structures.values()),
                                     query["footprint_options"])
        sampling.update({"survey_sample_count": len({key for cell in cells for key in cell["sample_ids"]}),
                         "total_unique_samples": len(observations), "maximum_unique_samples": query["max_samples"],
                         "cached_samples_reused": hits, "new_point_inspections": len(observations) - hits})
        caves = []
        for row in observations.values():
            below = row["z"] is not None and row["terrain_z"] is not None and row["terrain_z"] - row["z"] > 3
            layers = len({round(layer["z"], 1) for layer in row["collision_layers"]}) > 1
            if below or row["indoors"] is True or layers:
                caves.append({"classification": "possible_interior_or_stacked_space", "confidence": "possible",
                              "x": row["x"], "y": row["y"], "sample_ids": [row["id"]],
                              "evidence": {"floor_below_terrain": below, "multiple_collision_layers": layers,
                                           "indoors": row["indoors"]},
                              "unknowns": ["May be a building or overhang; verify cave identity visually."]})
        unknowns = list(dict.fromkeys(terrain["unknowns"] + occupancy["unknowns"] + footprints["unknowns"] + [
            "Road textures and visual asset semantics are unavailable; no roads are confirmed.",
            "Wall orientation and continuous collision barriers need horizontal/native collision queries.",
            "This bounded report needs an in-game comparison before full-zone autonomous exploration."]))
        source_state = _verify_sources(list(sources.values()))
        if not source_state["stable"]:
            unknowns.append("Source bytes changed or vanished during this survey; rerun before using conclusions.")
            for candidate in footprints["candidates"]:
                candidate["status"] = "unverified_source_snapshot"
                candidate["confidence"] = "unknown"
                candidate["assessment"]["geometrically_plausible"] = None
                candidate["assessment"]["mmap_supported"] = None
        cache_meta = {"status": "disabled", "database_content": "fresh bounded queries every run"}
        if cache:
            cache_meta = cache.save({"observations": used, "sources": list(sources.values()),
                                     "structures": list(structures.values())}, list(sources.values()))
            cache_meta.update({"cached_samples_reused": hits, "database_content": "fresh bounded queries every run"})
        names = Counter(row["zone_name"] or row["area_name"] or "unknown geography" for row in observations.values())
        result = {"schema_version": 1, "tool_version": __version__, "mode": "region", "read_only": True,
                  "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "query": query,
                  "map": broad["map"], "geography": [{"name": name, "sample_count": count}
                                                       for name, count in names.most_common()],
                  "sampling": sampling, "terrain": terrain, "occupancy": occupancy, "footprints": footprints,
                  "interior_hints": caves,
                  "roads_and_paths": {"confirmed_roads": [], "configured_movement_corridors": [row["id"]
                                      for row in occupancy["patrol_routes"] if row["intersects_region_xy"]],
                                      "confidence": "unknown road identity; recorded waypoint evidence",
                                      "unknowns": ["Waypoints do not identify a road or prove live movement."]},
                  "source_manifest": list(sources.values()), "source_snapshot": source_state, "cache": cache_meta,
                  "derived_cache": derived,
                  "unknowns": unknowns, "safe_to_apply_automatically": False,
                  "runtime_verification": {"in_game_compared": False, "native_paths_verified": False,
                                           "full_zone_exploration_enabled": False},
                  "evidence": {"sample_count": len(observations), "cell_count": len(cells),
                               "retrieval": "include_evidence=true or evidence_dir"}}
        result["description"] = describe_region(result)
        evidence = {"samples": list(observations.values()), "sampling_cells": cells,
                    "raw_content_queries": reports, "broad_point_report": broad}
        from .runtime import RuntimeClient, validate_region_runtime
        actor = None
        if runtime_actor_kind is not None or runtime_actor_guid is not None:
            if (runtime_actor_kind not in ("player", "creature") or isinstance(runtime_actor_guid, bool) or
                    not isinstance(runtime_actor_guid, int) or not 1 <= runtime_actor_guid <= 0xFFFFFFFF):
                raise ValueError("runtime actor requires player/creature kind and a positive uint32 GUID")
            actor = {"kind": runtime_actor_kind, "guid": runtime_actor_guid}
        elif runtime_dir:
            # A recorded origin selects an existing actor; the adapter verifies its live identity/context.
            rows = [row for row in occupancy["creatures"] if row.get("inside_region")]
            nearest = min(rows, key=lambda row: math.hypot(row["x"] - cx, row["y"] - cy), default=None)
            if nearest:
                actor = {"kind": "creature", "guid": nearest["guid"], "entry": nearest["entry"]}
        client = RuntimeClient(runtime_dir, point.data_dir, runtime_timeout) if runtime_dir else None
        result["runtime_validation"] = validate_region_runtime(
            result, evidence, client, actor, runtime_anchor, runtime_instance_id, runtime_max_points)
        result["runtime_verification"]["native_paths_verified"] = any(
            row.get("native_detour_reachable") is True and row.get("validation_usable") is not False
            for row in result["runtime_validation"]["paths"])
        result["raw_evidence"] = evidence
        from .region_semantics import interpret_region
        result["semantic_interpretations"] = interpret_region(result)
        result["unknowns"] = list(dict.fromkeys(result["unknowns"] + result["runtime_validation"]["unknowns"]))
        result["description"] = describe_region(result)
        if visual:
            from .region_visual import render_region
            path = Path(visual).resolve()
            if path == point.data_dir or point.data_dir in path.parents:
                raise ValueError("visual output must stay outside DataDir")
            result["visual_diagnostics"] = render_region(result, evidence, path)
        if evidence_dir:
            result["evidence"]["artifacts"] = save_evidence(result, evidence, evidence_dir, point.data_dir)
        if store:
            result["persistence"] = store.save(result, evidence)
        if include_evidence:
            result["raw_evidence"] = evidence
        else:
            result.pop("raw_evidence", None)
        return result


def _verify_sources(sources):
    changed = []
    for source in sources:
        try:
            actual = hashlib.sha256(Path(source["path"]).read_bytes()).hexdigest()
            if source.get("sha256") != actual:
                changed.append(source["path"])
        except OSError:
            changed.append(source["path"])
    return {"stable": not changed, "verified_file_count": len(sources), "changed_paths": changed,
            "database_snapshot": "fresh per-query read-only transactions; not a single region-wide transaction"}


def describe_region(report):
    b, terrain, occupancy = report["query"]["bounds"], report["terrain"], report["occupancy"]
    stats, nav, water = terrain["statistics"], terrain["navigation_coverage"], terrain["water"]
    names = ", ".join(row["name"] for row in report["geography"][:3])
    lines = [f"{report['map'].get('name') or 'Map'} ({report['query']['map_id']}): {names}.",
             f"Bounds: X {b['min_x']:.1f} to {b['max_x']:.1f}, Y {b['min_y']:.1f} to {b['max_y']:.1f} yards."]
    if stats["elevation_min"] is not None:
        lines.append(f"Sampled MAP elevation {stats['elevation_min']:.1f}–{stats['elevation_max']:.1f} yards; "
                     f"area-weighted average {stats['elevation_mean']:.1f}. "
                     f"{len(terrain['segments'])} connected terrain segments.")
    else:
        lines.append("Terrain elevation is unknown in this region.")
    for segment in sorted(terrain["segments"], key=lambda row: row["area_yards2"], reverse=True)[:4]:
        sb = segment["bounds"]
        lines.append(f"{segment['classification'].replace('_', ' ')}: {segment['area_yards2']:.0f} square yards, "
                     f"X {sb['min_x']:.0f}–{sb['max_x']:.0f}, Y {sb['min_y']:.0f}–{sb['max_y']:.0f} "
                     f"({segment['id']}; sampled inference).")
    for feature in terrain["features"][:3]:
        fb = feature["bounds"]
        lines.append(f"{feature['classification'].replace('_', ' ')} near "
                     f"({(fb['min_x'] + fb['max_x']) / 2:.0f}, {(fb['min_y'] + fb['max_y']) / 2:.0f}); "
                     f"extent {fb['max_x'] - fb['min_x']:.0f} × {fb['max_y'] - fb['min_y']:.0f} yards "
                     f"({feature['id']}, confidence {feature['confidence']}).")
    barriers = terrain["barriers"]["connected_features"]
    if barriers:
        lines.append(f"{len(barriers)} connected steep bands suggest terrain barriers; "
                     "cliff identity and impassability remain inferred.")
    lines.append(f"Local ground MMAP coverage estimate: {nav['positive_fraction']:.0%}; "
                 f"unknown {nav['unknown_fraction']:.0%}. Supported patches show spatial adjacency; access is unknown.")
    lines.append(f"Water-covered floor estimate: {water['positive_fraction']:.0%}; "
                 f"unknown {water['unknown_fraction']:.0%}. Thin or unsampled water may be missed.")
    for kind in ("creatures", "gameobjects"):
        count = occupancy["counts"][kind]
        qualifier = "recorded" if count["complete_recorded_query"] else "at least"
        lines.append(f"{kind.capitalize()}: {qualifier} {count['recorded_inside_region']} origins inside the rectangle;"
                     " all height layers combined.")
    lines.append(f"Collision: {len(occupancy['structural_clusters'])} structural clusters; "
                 f"{len(occupancy['landmarks'])} geometry landmark hints. "
                 f"{sum(row['intersects_region_xy'] for row in occupancy['patrol_routes'])} configured patrol routes "
                 "overlap the area.")
    lines.append(f"Quest evidence: {len(occupancy['quest_footprints'])} recorded objective-population footprints; "
                 f"{len(occupancy['hub_hints'])} service cluster hints. Few origins never establish unused space.")
    populations = sorted((row for row in occupancy["populations"] if row.get("kind") == "creatures"),
                         key=lambda row: row["recorded_origins"], reverse=True)
    if populations:
        lines.append("Prominent recorded populations: " + ", ".join(
            f"{row.get('name') or row['entry']} ({row['recorded_origins']} origins)" for row in populations[:4]) + ".")
    for hub in occupancy["hub_hints"][:2]:
        hb = hub["bounds"]
        lines.append(f"Possible service hub near ({(hb['min_x'] + hb['max_x']) / 2:.0f}, "
                     f"{(hb['min_y'] + hb['max_y']) / 2:.0f}): {hub['recorded_service_npcs']} NPCs with "
                     f"{', '.join(hub['functions'])} functions ({hub['id']}; settlement identity unverified).")
    candidates = report["footprints"]["candidates"]
    if report["source_snapshot"]["stable"]:
        lines.append(f"{len(candidates)} provisional whole-footprint candidates passed the requested sampled checks.")
    else:
        lines.append("Source files changed during the survey. Candidate checks and geography require a fresh run.")
    for row in candidates:
        lines.append(f"{row['id']}: center ({row['center']['x']:.1f}, {row['center']['y']:.1f}, "
                     f"{row['center']['z']:.1f}); {row['usable_dimensions_yards']['width']:.0f} × "
                     f"{row['usable_dimensions_yards']['height']:.0f} yards; max slope "
                     f"{row['maximum_slope_degrees']:.1f}°, roughness "
                     f"{row['roughness']['maximum_plane_residual_yards']:.2f} yards; "
                     f"{row['sampling']['observed_sample_count']} samples.")
        state = row.get("assessment", {})
        if report.get("runtime_validation"):
            def label(value):
                return "yes" if value is True else "no" if value is False else "unknown"
            lines.append(f"  Native route: {label(state.get('runtime_reachable'))}; "
                         f"actor and footprint: {label(state.get('actor_reachable'))}; "
                         f"dynamic blocker: {label(state.get('blocked_by_dynamic_collision'))}.")
    if not candidates:
        reasons = Counter(reason["code"] for row in report["footprints"]["rejected_candidates"]
                          for reason in row["rejection_reasons"])
        lines.append("Rejection evidence: " + (", ".join(f"{key} ({count})" for key, count in reasons.most_common(5))
                                              or "footprint does not fit inside the bounded region"))
    lines.append(f"Survey: {report['sampling']['total_unique_samples']} unique observations; "
                 f"{report['sampling']['pending_refinements']} refinements deferred by resolution/budget.")
    lines.append("In-game comparison and continuous clearance remain unverified; "
                 "native results apply to tested routes.")
    return "\n".join(lines)


def save_evidence(report, evidence, directory, data_dir):
    directory, data_dir = Path(directory).resolve(), Path(data_dir).resolve()
    if directory == data_dir or data_dir in directory.parents:
        raise ValueError("evidence_dir must be outside the server DataDir")
    directory.mkdir(parents=True, exist_ok=True)
    name = "region-" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destination = directory / name
    destination.mkdir()
    artifacts = {}
    values = {"summary.json": report, "samples.json": evidence["samples"],
              "sampling_cells.json": evidence["sampling_cells"],
              "content_queries.json": evidence["raw_content_queries"],
              "broad_point.json": evidence["broad_point_report"], "source_manifest.json": report["source_manifest"]}
    for filename, value in values.items():
        path = destination / filename
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
        artifacts[filename] = {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    text = destination / "summary.txt"
    text.write_text(report["description"] + "\n\nUnknowns:\n" + "\n".join("- " + row for row in report["unknowns"]) +
                    "\n", encoding="utf-8")
    artifacts["summary.txt"] = {"path": str(text), "sha256": hashlib.sha256(text.read_bytes()).hexdigest()}
    (destination / "checksums.json").write_text(json.dumps(artifacts, indent=2) + "\n", encoding="utf-8")
    return artifacts
