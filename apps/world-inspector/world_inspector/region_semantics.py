"""Conservative geographic interpretations of measured regional evidence.

Labels are hypotheses with traceable measurements. Native reachability is an
access fact for a tested actor/context, never proof of a road, settlement, or
continuous terrain between the survey samples.
"""

from copy import deepcopy
import hashlib
import json
import math


LAND_FORMS = {
    "possible_valley": "valley", "possible_ridge": "ridge", "possible_plateau": "plateau",
    "possible_basin": "enclosed_basin", "possible_depression": "depression", "possible_hill": "hill",
}
SERVICE_ROLES = {"vendor", "trainer", "innkeeper", "flight_master", "banker", "auctioneer"}
GAMEPLAY_METADATA = ("quests", "quest_objectives", "waypoints", "spawn_groups", "events", "pools", "smart_scripts")


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _rect(value):
    if not isinstance(value, dict):
        return None
    keys = ("min_x", "max_x", "min_y", "max_y")
    if not all(_number(value.get(key)) for key in keys):
        return None
    if value["min_x"] > value["max_x"] or value["min_y"] > value["max_y"]:
        return None
    return {key: value[key] for key in keys}


def _distance(first, second):
    return math.hypot(max(first["min_x"] - second["max_x"], second["min_x"] - first["max_x"], 0),
                      max(first["min_y"] - second["max_y"], second["min_y"] - first["max_y"], 0))


def _overlap_area(first, second):
    return (max(0, min(first["max_x"], second["max_x"]) - max(first["min_x"], second["min_x"])) *
            max(0, min(first["max_y"], second["max_y"]) - max(first["min_y"], second["min_y"])))


def _position(row):
    values = [row.get(name) for name in ("x", "y", "z")]
    return values if all(_number(value) for value in values) else None


def _point_rect(position):
    return {"min_x": position[0], "max_x": position[0], "min_y": position[1], "max_y": position[1]}


def _evidence(*rows):
    result = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        for field in ("id", "evidence_id", "cell_id"):
            if row.get(field) is not None:
                result.add(str(row[field]))
        for field in ("evidence_ids", "sample_ids", "source_query_ids"):
            result.update(str(value) for value in row.get(field) or [])
        for values in (row.get("evidence") or {}).values():
            if isinstance(values, list):
                result.update(str(value) for value in values)
    return sorted(result)


def _feature(label, bounds, evidence, measurements, domains, unknowns, confidence="possible", **extra):
    ids = sorted(set(str(value) for value in evidence))
    identity = json.dumps([label, bounds, ids], sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {"id": "semantic:" + hashlib.sha256(identity.encode()).hexdigest()[:16],
            "classification": label, "bounds": deepcopy(bounds), "confidence": confidence,
            "evidence_ids": ids, "measurements": deepcopy(measurements),
            "supporting_domains": list(domains), "unknowns": list(dict.fromkeys(unknowns)),
            "status": "geographic_hypothesis", "safe_to_apply_automatically": False, **deepcopy(extra)}


def _terrain_forms(terrain):
    result = []
    for source in terrain.get("features") or []:
        label, bounds = LAND_FORMS.get(source.get("classification")), _rect(source.get("bounds"))
        evidence = _evidence(source)
        if not label or not bounds or not source.get("measurements") or not evidence:
            continue
        unknowns = list(source.get("unknowns") or [])
        if label == "enclosed_basin":
            unknowns.append("Enclosure describes sampled relative elevations; an unsampled outlet may exist.")
        result.append(_feature(label, bounds, evidence, source["measurements"], ["physical_terrain"], unknowns,
                               source_feature_id=source.get("id"),
                               enclosure_verified=False if label == "enclosed_basin" else None))
    return result


def _near_hub_npcs(hub, occupancy):
    bounds = _rect(hub.get("bounds"))
    if bounds is None:
        return []
    ids = set(hub.get("evidence_ids") or [])
    return [row for row in occupancy.get("creatures") or [] if row.get("evidence_id") in ids and
            row.get("inside_region") is not False and _position(row) and
            _distance(_point_rect(_position(row)), bounds) == 0]


def _near_hub_structures(hub, npcs, occupancy):
    if not npcs:
        return []
    bounds = _rect(hub.get("bounds"))
    low_z, high_z = min(row["z"] for row in npcs) - 15, max(row["z"] for row in npcs) + 15
    result = []
    for row in (occupancy.get("layers", {}).get("structures") or {}).get("items") or []:
        box = row.get("bounds")
        if not isinstance(box, (list, tuple)) or len(box) != 2 or any(len(part) < 3 for part in box):
            continue
        if not all(_number(value) for part in box for value in part[:3]):
            continue
        rect = _rect({"min_x": box[0][0], "max_x": box[1][0], "min_y": box[0][1], "max_y": box[1][1]})
        if rect and box[0][2] <= high_z and box[1][2] >= low_z and _distance(rect, bounds) <= 60:
            result.append(row)
    # Multiple reports of the same model spawn cannot establish multiple structures.
    unique = {row.get("evidence_id", row.get("spawn_id", str(row.get("bounds")))): row for row in result}
    return list(unique.values())


def _service_places(occupancy):
    result = []
    for hub in occupancy.get("hub_hints") or []:
        bounds = _rect(hub.get("bounds"))
        npcs = _near_hub_npcs(hub, occupancy)
        functions = {role for row in npcs for role in row.get("roles") or [] if role in SERVICE_ROLES}
        if any(row.get("quests_started") or row.get("quests_ended") or "questgiver" in (row.get("roles") or [])
               for row in npcs):
            functions.add("quest_endpoint")
        structures = _near_hub_structures(hub, npcs, occupancy)
        if not bounds or len(npcs) < 3 or len(functions) < 2 or len(structures) < 2:
            continue
        # Chained XY clusters can contain disconnected height levels despite each
        # pair being close. Never merge them into a single settlement inference.
        if max(row["z"] for row in npcs) - min(row["z"] for row in npcs) > 15:
            continue
        measurements = {"recorded_service_npcs": len(npcs), "functions": sorted(functions),
                        "nearby_vertical_matching_collision_models": len(structures),
                        "npc_elevation_span_yards": max(row["z"] for row in npcs) - min(row["z"] for row in npcs)}
        evidence = _evidence(hub, *npcs, *structures)
        limitations = list(hub.get("uncertainties") or []) + [
            "Collision models may be natural props; habitation and architecture need visual confirmation.",
            "Recorded NPC services do not establish current visibility, faction access, or live activity.",
        ]
        if len(structures) >= 2 and any(row.get("is_m2") is False for row in structures):
            civic = bool(functions & {"innkeeper", "banker", "auctioneer"})
            label = "settlement" if civic and len(structures) >= 3 else "camp"
            result.append(_feature(label, bounds, evidence, measurements,
                                   ["recorded_gameplay", "collision_structures"], limitations))
        endpoints = [row for row in npcs if row.get("quests_started") or row.get("quests_ended")]
        quests = sorted({quest for row in endpoints for quest in
                         (row.get("quests_started") or []) + (row.get("quests_ended") or [])}, key=str)
        if len(endpoints) >= 2 and len(quests) >= 2 and functions & SERVICE_ROLES:
            result.append(_feature("quest_hub", bounds, evidence,
                                   {**measurements, "quest_ids": quests, "recorded_quest_endpoints": len(endpoints)},
                                   ["recorded_quest_relations", "recorded_services", "collision_structures"],
                                   limitations + ["Quest availability and objective footprints are unresolved."],
                                   confidence="moderate"))
    return result


def _road_corridor(segment, terrain, occupancy):
    bounds = _rect(segment.get("bounds"))
    if not bounds:
        return None
    spans = {axis: bounds[f"max_{axis}"] - bounds[f"min_{axis}"] for axis in ("x", "y")}
    axis = max(spans, key=spans.get)
    if min(spans.values()) <= 0 or max(spans.values()) < 60 or max(spans.values()) / min(spans.values()) < 3:
        return None
    if min(spans.values()) > 50:
        return None
    cell_ids = set((segment.get("evidence") or {}).get("cell_ids") or [])
    cells = [row for row in terrain.get("cells") or [] if row.get("id") in cell_ids]
    if len(cells) < 2 or any(not _number(row.get("slope_max_degrees")) or row["slope_max_degrees"] > 12 or
                             not _number(row.get("roughness_rms_yards")) or row["roughness_rms_yards"] > 1.5 or
                             row.get("terrain_known_fraction", 0) < 0.8 or
                             (row.get("navigation_fraction") or {}).get("positive", 0) < 0.8 or
                             (row.get("navigation_fraction") or {}).get("unknown", 1) > 0.1 or
                             (row.get("water_fraction") or {}).get("positive", 1) > 0.1 for row in cells):
        return None
    supported = []
    for route in occupancy.get("patrol_routes") or []:
        for leg in route.get("segments") or []:
            endpoints = [_position(leg.get(name) or {}) for name in ("first", "second")]
            if not all(endpoints) or not leg.get("intersects_region_xy"):
                continue
            if abs(endpoints[0][0 if axis == "x" else 1] - endpoints[1][0 if axis == "x" else 1]) < spans[axis] * 0.6:
                continue
            if any(_distance(_point_rect(point), bounds) > 10 for point in endpoints):
                continue
            # MMAP strips on the surface must not combine with waypoints in a cave.
            matches = []
            for point in endpoints:
                nearest = min(cells, key=lambda cell: _distance(_point_rect(point), cell["bounds"]))
                z = nearest.get("representative_elevation")
                matches.append(_number(z) and abs(z - point[2]) <= 5)
            if all(matches):
                supported.append((route, leg))
    if not supported:
        return None
    evidence = _evidence(segment, *cells, *(row for pair in supported for row in pair))
    return _feature("likely_road", bounds, evidence,
                    {"long_axis": axis, "length_yards": spans[axis], "width_yards": min(spans.values()),
                     "maximum_slope_degrees": max(row["slope_max_degrees"] for row in cells),
                     "supporting_waypoint_legs": len(supported)},
                    ["physical_terrain", "local_mmap_support", "configured_patrol_corridor"],
                    ["A smooth supported strip and patrol waypoints suggest a route; road texture is unverified.",
                     "Straight waypoint legs do not prove actual movement or native connectivity.",
                     "Endpoints match sampled elevations; intermediate layers and outlets remain unresolved."])


def _roads_and_passes(terrain, occupancy, forms):
    result = []
    for segment in terrain.get("segments") or []:
        if segment.get("classification") not in ("relatively_flat_terrain", "gently_sloping_terrain"):
            continue
        corridor = _road_corridor(segment, terrain, occupancy)
        if not corridor:
            continue
        result.append(corridor)
        for form in forms:
            if form["classification"] != "valley" or _distance(form["bounds"], corridor["bounds"]) != 0:
                continue
            cb = corridor["bounds"]
            area = (cb["max_x"] - cb["min_x"]) * (cb["max_y"] - cb["min_y"])
            if _overlap_area(form["bounds"], cb) < area * 0.5:
                continue
            measurements = form["measurements"]
            delta = measurements.get("surrounding_elevation_delta_yards") or {}
            axis = corridor["measurements"]["long_axis"]
            sides = ("positive_y", "negative_y") if axis == "x" else ("positive_x", "negative_x")
            if all(_number(delta.get(side)) and delta[side] >= 8 for side in sides):
                result.append(_feature("pass", corridor["bounds"], form["evidence_ids"] + corridor["evidence_ids"],
                                       {**corridor["measurements"], "flanking_relief_yards":
                                        {side: delta[side] for side in sides}},
                                       ["relative_terrain_relief", "local_mmap_support", "configured_patrol_corridor"],
                                       ["A bounded corridor between higher flanks suggests a pass.",
                                        "Complete outlets and end-to-end actor reachability remain unverified."]))
                break
    return result


def _wilderness(report, terrain, occupancy):
    counts, coverage = occupancy.get("counts") or {}, occupancy.get("coverage") or {}
    bounds = _rect((report.get("query") or {}).get("bounds"))
    if not bounds or any(not (coverage.get(kind) or {}).get("complete_recorded_query")
                         for kind in ("creatures", "gameobjects", "patrols", "quest_hubs")):
        return []
    metadata = occupancy.get("metadata_availability") or {}
    if (not all(metadata.get(name) is True for name in GAMEPLAY_METADATA) or
            occupancy.get("possibly_truncated_metadata")):
        return []
    samples = (report.get("raw_evidence") or {}).get("samples") or []
    if not samples or any(row.get("geometry_complete") is not True for row in samples):
        return []
    if not (report.get("source_snapshot") or {}).get("stable"):
        return []
    if (occupancy.get("structural_clusters") or occupancy.get("hub_hints") or occupancy.get("quest_footprints") or
            any(row.get("intersects_region_xy") for row in occupancy.get("patrol_routes") or []) or
            any(row.get("quests_started") or row.get("quests_ended") or row.get("quest_objectives")
                for row in (occupancy.get("creatures") or []) + (occupancy.get("gameobjects") or []))):
        return []
    area = (bounds["max_x"] - bounds["min_x"]) * (bounds["max_y"] - bounds["min_y"])
    count = sum((counts.get(kind) or {}).get("recorded_inside_region", 0) for kind in ("creatures", "gameobjects"))
    stats = terrain.get("statistics") or {}
    unknown_area = stats.get("terrain_unknown_area_estimate_yards2", area)
    if area < 10000 or count * 10000 / area >= 5 or unknown_area > area * 0.1:
        return []
    evidence = _evidence(stats, *samples, *(coverage.get(kind) or {} for kind in coverage))
    return [_feature("lightly_used_wilderness", bounds, evidence,
                     {"recorded_spawn_origins": count, "recorded_origin_density_per_10000_square_yards":
                      count * 10000 / area, "complete_recorded_content_coverage": True,
                      "geometry_complete_samples": len(samples), "nearby_structural_clusters": 0},
                     ["physical_terrain", "complete_recorded_gameplay_queries", "sampled_static_collision"],
                     ["This describes sparse recorded evidence; it does not measure current player or NPC use.",
                      "Noncollision visual props, scripts, summons and event activity remain unresolved.",
                      "Wilderness identity requires visual confirmation; no unused-space claim is made."],
                     usage_scope="recorded_static_evidence_only")]


def _candidate_spaces(report):
    runtime = report.get("runtime_validation") or {}
    validations = {row.get("candidate_id"): row for row in runtime.get("candidates") or []}
    result, unknowns = [], []
    for candidate in (report.get("footprints") or {}).get("candidates") or []:
        bounds = _rect(candidate.get("bounds"))
        if (not bounds or candidate.get("status") != "provisional_sampled_footprint" or
                candidate.get("rejection_reasons")):
            continue
        state = validations.get(candidate.get("id")) or candidate.get("runtime_validation") or {}
        access = {name: state.get(name) if isinstance(state.get(name), bool) else None
                  for name in ("runtime_reachable", "actor_reachable", "dynamic_blocked")}
        if access["dynamic_blocked"] is True:
            unknowns.append(f"{candidate['id']}: dynamic collision blocks tested access; encounter use deferred.")
            continue
        if access["runtime_reachable"] is False and access["actor_reachable"] is True:
            unknowns.append(f"{candidate['id']}: conflicting native/actor access; resolve before semantic use.")
            continue
        sampling = candidate.get("sampling") or {}
        nav = candidate.get("navigation") or {}
        if sampling.get("complete") is not True or not sampling.get("observed_sample_count"):
            continue
        supported = nav.get("matching_ground_support_samples") == sampling["observed_sample_count"]
        limitations = list(candidate.get("unknowns") or []) + list(state.get("unknowns") or []) + [
            "Encounter suitability is a planning hypothesis; gameplay design, visibility and conflicts need review.",
            "A tested arrival path does not certify movement across every part of the footprint.",
        ]
        if access["actor_reachable"] is False or access["runtime_reachable"] is False:
            limitations.append("The tested actor or access route cannot currently reach this physical candidate.")
        if not state:
            limitations.append("Native/runtime and dynamic collision evidence is unavailable.")
        measurements = {"usable_dimensions_yards": candidate.get("usable_dimensions_yards"),
                        "maximum_slope_degrees": candidate.get("maximum_slope_degrees"),
                        "roughness": candidate.get("roughness"), "sample_count": sampling["observed_sample_count"],
                        "local_mmap_supported": supported, "nearby_content": candidate.get("nearby_content")}
        domains = ["sampled_physical_footprint", "recorded_gameplay_context"]
        if supported:
            domains.append("local_mmap_support")
        if any(value is not None for value in access.values()):
            domains.append("runtime_access_validation")
        confirmed = access == {"runtime_reachable": True, "actor_reachable": True, "dynamic_blocked": False}
        result.append(_feature("candidate_encounter_space", bounds,
                               _evidence(candidate, sampling, nav, state, candidate.get("provenance") or {}),
                               measurements, domains, limitations, "moderate" if confirmed else "possible",
                               source_candidate_id=candidate.get("id"), access_status=access,
                               runtime_context=state.get("context")))
    return result, unknowns


def interpret_region(report):
    """Combine physical, gameplay and structural evidence without forcing labels.

    Results deliberately omit labels whose prerequisites are missing. Bounds
    describe diagnostic extents, never authoritative geometry or permissions
    for editing. Existing input evidence and labels are never mutated.
    """
    terrain, occupancy = report.get("terrain") or {}, report.get("occupancy") or {}
    features = _terrain_forms(terrain)
    features.extend(_service_places(occupancy))
    features.extend(_roads_and_passes(terrain, occupancy, features))
    features.extend(_wilderness(report, terrain, occupancy))
    candidates, candidate_unknowns = _candidate_spaces(report)
    features.extend(candidates)
    if (report.get("source_snapshot") or {}).get("stable") is False:
        for feature in features:
            feature["confidence"] = "unknown"
            feature["unknowns"].append("Source bytes changed during the survey; rerun before using this inference.")
    return {"features": features, "confidence_policy": "semantic hypotheses retain measured evidence and limitations",
            "geometry_authority": "underlying point/runtime observations; semantic bounds are diagnostic",
            "full_zone_exploration_enabled": False, "safe_to_apply_automatically": False,
            "unknowns": candidate_unknowns + [
                "Native access validation does not confirm visual landform, road, camp or settlement identity.",
                "Unrepresented labels lack sufficient independent evidence; their absence is not evidence of absence.",
                "Low recorded density never establishes unused space or current live activity.",
                "Bounded landforms and semantic extents require an in-game comparison before broader exploration.",
            ]}
