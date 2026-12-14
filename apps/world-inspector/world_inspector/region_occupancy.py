"""Regional aggregation of the existing inspector's recorded content evidence.

No database queries or gameplay semantics are duplicated here. XY density is
static database occupancy across all height layers, never a claim of live use,
absence of use, physical emptiness, or runtime accessibility.
"""

from collections import defaultdict
from copy import deepcopy
import math


CONTENT_KINDS = ("creatures", "gameobjects", "graveyards", "patrols", "quest_hubs")
ANCHOR_KINDS = {
    "nearby_flight_nodes": "flight_node", "flight_nodes": "flight_node",
    "nearby_safe_locations": "safe_location", "safe_locations": "safe_location",
    "nearby_area_triggers": "trigger_volume", "area_triggers": "trigger_volume", "trigger_volumes": "trigger_volume",
}


def collect_region_content(point_inspector, map_id, bounds, phase_mask, spawn_mask, limit=500):
    """Fresh bounded Content.inspect circles; no persistent database cache.

    Prefer approximately 400-yard rectangles, increasing the tile dimensions
    for large inputs to retain a hard limit of sixteen existing-reader calls.
    Every circle encloses its tile's corners, and keeps outside-circle context.
    """
    bounds = _rect(bounds)
    width, height = bounds["max_x"] - bounds["min_x"], bounds["max_y"] - bounds["min_y"]
    nx, ny = max(1, math.ceil(width / 400)), max(1, math.ceil(height / 400))
    while nx * ny > 16:
        if nx >= ny and nx > 1:
            nx -= 1
        else:
            ny -= 1
    tile_width, tile_height = width / nx, height / ny
    radius = math.hypot(tile_width, tile_height) / 2
    if not 0 < radius <= 2000:
        raise ValueError("Region cannot be covered by sixteen content circles of at most 2000 yards")
    content = getattr(point_inspector, "content", None)
    reports = []
    for ix in range(nx):
        for iy in range(ny):
            x = bounds["min_x"] + (ix + 0.5) * tile_width
            y = bounds["min_y"] + (iy + 0.5) * tile_height
            if content is not None:
                reports.append(content.inspect(map_id, x, y, radius=radius, phase_mask=phase_mask,
                                               spawn_mask=spawn_mask, limit=limit))
            else:
                reports.append({"status": "unknown", "source": "existing World Inspector content adapter",
                                "reason": "database inspection disabled or configuration unavailable",
                                "query": {"map_id": map_id, "x": x, "y": y, "radius_yards": radius,
                                          "phase_mask": phase_mask, "spawn_mask": spawn_mask,
                                          "limit_per_kind": limit},
                                **{kind: {"status": "unknown", "items": None, "truncated": None}
                                   for kind in CONTENT_KINDS}})
    return reports


def _rect(value):
    if "bounds" in value:
        value = value["bounds"]
    if isinstance(value, dict):
        return {name: float(value[name]) for name in ("min_x", "max_x", "min_y", "max_y")}
    return {"min_x": float(value[0][0]), "max_x": float(value[1][0]),
            "min_y": float(value[0][1]), "max_y": float(value[1][1])}


def _area(rect):
    return (rect["max_x"] - rect["min_x"]) * (rect["max_y"] - rect["min_y"])


def _position(row):
    if "x" in row and "y" in row:
        return float(row["x"]), float(row["y"]), row.get("z")
    position = row.get("position")
    return tuple(position[:3]) if position and len(position) >= 3 else None


def _inside(row, rect):
    position = _position(row)
    return bool(position and rect["min_x"] <= position[0] <= rect["max_x"] and
                rect["min_y"] <= position[1] <= rect["max_y"])


def _inside_cell(row, rect, region_bounds):
    """Assign shared cell edges once, retaining the outer region edges."""
    position = _position(row)
    if not _inside(row, rect):
        return False
    return ((position[0] < rect["max_x"] or rect["max_x"] == region_bounds["max_x"]) and
            (position[1] < rect["max_y"] or rect["max_y"] == region_bounds["max_y"]))


def _distance(row, rect):
    position = _position(row)
    if position is None:
        return None
    return math.hypot(max(rect["min_x"] - position[0], position[0] - rect["max_x"], 0),
                      max(rect["min_y"] - position[1], position[1] - rect["max_y"], 0))


def _encloses(query, rect):
    radius = query.get("radius_yards", query.get("radius"))
    if radius is None or "x" not in query or "y" not in query:
        return False
    return all(math.hypot(x - query["x"], y - query["y"]) <= radius + 1e-7
               for x in (rect["min_x"], rect["max_x"]) for y in (rect["min_y"], rect["max_y"]))


def _segment_intersects(first, second, rect):
    """Clip an observed consecutive waypoint segment against a rectangle."""
    a, b = _position(first), _position(second)
    if a is None or b is None:
        return False
    low, high = 0.0, 1.0
    for origin, delta, minimum, maximum in (
        (a[0], b[0] - a[0], rect["min_x"], rect["max_x"]),
        (a[1], b[1] - a[1], rect["min_y"], rect["max_y"]),
    ):
        if abs(delta) < 1e-12:
            if not minimum <= origin <= maximum:
                return False
            continue
        entry, exit_ = (minimum - origin) / delta, (maximum - origin) / delta
        low, high = max(low, min(entry, exit_)), min(high, max(entry, exit_))
        if low > high:
            return False
    return True


def _record_key(kind, item, default_map):
    map_id = item.get("map_id", default_map)
    if kind == "patrols":
        return (map_id, item.get("owner_guid"), item.get("path_id"), item.get("point"))
    return (map_id, item.get("kind") if kind == "quest_hubs" else kind, item.get("guid", item.get("id")))


def _record_id(kind, key):
    return kind + ":" + ":".join(str(value) for value in key)


def _merge_record(existing, incoming):
    """Repeated content circles must not lose relation hints or provenance."""
    for name, value in incoming.items():
        if isinstance(value, list):
            target = existing.setdefault(name, [])
            for item in value:
                if item not in target:
                    target.append(item)
        elif name not in existing:
            existing[name] = value


def _collect(reports, bounds):
    layers, queries = {}, []
    for index, report in enumerate(reports):
        query = dict(report.get("query") or {})
        query["id"] = f"content_query:{index}"
        query["status"] = report.get("status", "unknown")
        query["source"] = report.get("source", "existing World Inspector content adapter")
        query["provenance"] = report.get("provenance", {})
        query["metadata_availability"] = report.get("metadata_availability", {})
        query["collections"] = {}
        for kind in CONTENT_KINDS:
            bucket = report.get(kind) or {}
            query["collections"][kind] = {name: bucket.get(name) for name in (
                "status", "returned", "truncated", "matched_at_least", "possibly_incomplete", "reason")}
        queries.append(query)
    for kind in CONTENT_KINDS:
        records = {}
        for index, report in enumerate(reports):
            bucket = report.get(kind) or {}
            for item in bucket.get("items") or []:
                key = _record_key(kind, item, (report.get("query") or {}).get("map_id"))
                row = deepcopy(item)
                row["evidence_id"] = _record_id(kind, key)
                row["source_query_ids"] = [f"content_query:{index}"]
                row["inside_region"] = _inside(row, bounds)
                if key in records:
                    _merge_record(records[key], row)
                else:
                    records[key] = row
        values = list(records.values())
        layers[kind] = {"items": values, "inside_region": [item["evidence_id"] for item in values
                                                            if item["inside_region"]]}
    return layers, queries


def _coverage(kind, rect, queries):
    covering = [query for query in queries if _encloses(query, rect)]
    available = [query for query in covering if query["collections"][kind].get("status") == "available"]
    complete = [query for query in available if query["collections"][kind].get("truncated") is False and
                not query["collections"][kind].get("possibly_incomplete")]
    return {"complete_recorded_query": bool(complete), "available": bool(available),
            "truncated": any(query["collections"][kind].get("truncated") for query in covering),
            "evidence_ids": [query["id"] for query in covering],
            "status": "complete_recorded_query" if complete else "partial" if available else "unknown"}


def _extent(rows):
    positions = [position for row in rows if (position := _position(row)) is not None]
    return {"min_x": min(position[0] for position in positions), "max_x": max(position[0] for position in positions),
            "min_y": min(position[1] for position in positions), "max_y": max(position[1] for position in positions)}


def _clusters(rows, adjacent):
    remaining = set(range(len(rows)))
    groups = []
    while remaining:
        first = min(remaining)
        remaining.remove(first)
        group, pending = [first], [first]
        while pending:
            current = pending.pop()
            neighbors = [index for index in sorted(remaining) if adjacent(rows[current], rows[index])]
            for index in neighbors:
                remaining.remove(index)
                group.append(index)
                pending.append(index)
        groups.append([rows[index] for index in group])
    return groups


def _model_rect(row):
    return _rect(row) if row.get("bounds") else _extent([row])


def _rect_distance(first, second):
    return math.hypot(max(first["min_x"] - second["max_x"], second["min_x"] - first["max_x"], 0),
                      max(first["min_y"] - second["max_y"], second["min_y"] - first["max_y"], 0))


def _structure_layers(structures, bounds):
    deduplicated = {}
    for structure in structures:
        key = structure.get("spawn_id")
        if key is None:
            key = (structure.get("model"), tuple(structure.get("position") or []))
        row = dict(structure, evidence_id=f"structure:{key}")
        row["inside_or_intersects_region"] = _rect_distance(_model_rect(row), bounds) == 0
        deduplicated.setdefault(key, row)
    rows = list(deduplicated.values())
    inside = [row for row in rows if row["inside_or_intersects_region"]]
    groups = _clusters(inside, lambda a, b: _rect_distance(_model_rect(a), _model_rect(b)) <= 40)
    clusters, landmarks = [], []
    for index, group in enumerate(groups):
        rectangles = [_model_rect(row) for row in group]
        extent = {"min_x": min(row["min_x"] for row in rectangles),
                  "max_x": max(row["max_x"] for row in rectangles),
                  "min_y": min(row["min_y"] for row in rectangles),
                  "max_y": max(row["max_y"] for row in rectangles)}
        label = ("isolated_m2_collision_model" if group[0].get("is_m2") else "isolated_wmo_collision_model"
                 ) if len(group) == 1 else "dense_collision_model_cluster" if len(group) >= 6 else "structural_cluster"
        cluster = {"id": f"structure_cluster:{index}", "classification": label, "bounds": extent,
                   "center": [(extent["min_x"] + extent["max_x"]) / 2,
                              (extent["min_y"] + extent["max_y"]) / 2],
                   "model_count": len(group), "wmo_count": sum(row.get("is_m2") is False for row in group),
                   "confidence": "moderate", "source": "VMAP collision model bounds; XY gap <= 40 yards",
                   "evidence_ids": [row["evidence_id"] for row in group],
                   "uncertainties": ["Bounds overlap does not prove connected interiors or architectural semantics.",
                                     "Models without collision are not included; vertical layers may be distinct."]}
        clusters.append(cluster)
        large = max(extent["max_x"] - extent["min_x"], extent["max_y"] - extent["min_y"]) >= 60
        if large or len(group) >= 3:
            landmarks.append({"id": f"structural_landmark:{index}", "classification": "structural_landmark_candidate",
                              "center": cluster["center"], "bounds": extent,
                              "confidence": "possible", "source": "collision model extent and concentration",
                              "evidence_ids": cluster["evidence_ids"],
                              "reason": "large collision extent" if large else "multiple nearby collision models",
                              "uncertainties": ["Visual importance and building identity are unverified."]})
    return rows, clusters, landmarks


def _routes(points, bounds):
    by_route = defaultdict(list)
    for point in points:
        by_route[(point.get("map_id"), point.get("owner_guid"), point.get("path_id"))].append(point)
    routes = []
    for index, (key, values) in enumerate(sorted(by_route.items(), key=lambda item: str(item[0]))):
        values.sort(key=lambda row: row.get("point", 0))
        segments = []
        for first, second in zip(values, values[1:]):
            if second.get("point", 0) != first.get("point", 0) + 1:
                continue
            segments.append({"evidence_ids": [first["evidence_id"], second["evidence_id"]],
                             "first": {name: first.get(name) for name in ("x", "y", "z", "point")},
                             "second": {name: second.get(name) for name in ("x", "y", "z", "point")},
                             "intersects_region_xy": _segment_intersects(first, second, bounds)})
        inside = [point["evidence_id"] for point in values if _inside(point, bounds)]
        intersects = bool(inside or any(segment["intersects_region_xy"] for segment in segments))
        routes.append({"id": f"patrol_route:{index}", "owner_guid": key[1], "path_id": key[2],
                       "observed_points": len(values), "point_ids_inside_region": inside,
                       "segments": segments, "intersects_region_xy": intersects,
                       "classification": "configured_waypoint_route_evidence", "confidence": "recorded",
                       "source": "existing Content patrol query; consecutive configured waypoint points",
                       "evidence_ids": [point["evidence_id"] for point in values],
                       "uncertainties": ["Only fetched points are represented; remaining and closing legs unknown.",
                                         "Straight XY waypoint segments are corridor hints, not actual movement paths.",
                                         "Movement, vertical-layer overlap and script-driven routes are unknown."]})
    return routes


def _quest_footprints(layers):
    objective_groups, populations = defaultdict(list), defaultdict(list)
    for kind in ("creatures", "gameobjects"):
        for row in layers[kind]["items"]:
            if not row["inside_region"]:
                continue
            populations[(kind, row.get("entry"))].append(row)
            for quest in row.get("quest_objectives") or []:
                objective_groups[(quest, kind)].append(row)
    population_rows = []
    for (kind, entry), rows in sorted(populations.items(), key=lambda item: str(item[0])):
        population_rows.append({"kind": kind, "entry": entry, "name": rows[0].get("name"),
                                "recorded_origins": len(rows), "bounds": _extent(rows),
                                "quest_ids": sorted({quest for row in rows for quest in
                                                     row.get("quest_objectives") or []}),
                                "evidence_ids": [row["evidence_id"] for row in rows]})
    footprints = []
    for (quest, kind), rows in sorted(objective_groups.items(), key=lambda item: str(item[0])):
        footprints.append({"id": f"quest_footprint:{quest}:{kind}", "quest_id": quest, "kind": kind,
                           "classification": "recorded_objective_population" if kind == "creatures" else
                                             "recorded_objective_gameobjects",
                           "recorded_origins": len(rows), "target_entries": sorted({row["entry"] for row in rows}),
                           "bounds": _extent(rows), "confidence": "recorded_relation",
                           "source": "existing Content quest_template objective and kill-credit relation hints",
                           "evidence_ids": [row["evidence_id"] for row in rows],
                           "uncertainties": ["Origin envelope is not the complete objective or movement footprint.",
                                             "Collection items, escorts and scripted events are not fully resolved."]})
    return footprints, population_rows


def _hub_hints(layers, structures):
    roles = {"questgiver", "vendor", "trainer", "innkeeper", "flight_master", "banker", "auctioneer"}
    candidates = []
    for row in layers["creatures"]["items"]:
        functions = set(row.get("roles") or []) & roles
        if "questgiver" in functions or row.get("quests_started") or row.get("quests_ended"):
            functions.discard("questgiver")
            functions.add("quest_endpoint")
        if functions and row["inside_region"]:
            candidates.append(dict(row, functions=sorted(functions)))
    def neighbors(first, second):
        a, b = _position(first), _position(second)
        return math.hypot(a[0] - b[0], a[1] - b[1]) <= 80 and (
            a[2] is not None and b[2] is not None and abs(a[2] - b[2]) <= 15)
    result = []
    for group in _clusters(candidates, neighbors):
        functions = sorted({role for row in group for role in row["functions"]})
        if len(group) < 3 or len(functions) < 2:
            continue
        bounds = _extent(group)
        near = [row for row in structures if _rect_distance(_model_rect(row), bounds) <= 60]
        result.append({"id": f"hub_hint:{len(result)}", "classification": "possible_gameplay_hub",
                       "recorded_service_npcs": len(group), "functions": functions,
                       "bounds": bounds, "nearby_collision_models": len(near),
                       "confidence": "moderate" if near else "possible",
                       "source": "at least three nearby service NPC origins with multiple recorded functions",
                       "evidence_ids": [row["evidence_id"] for row in group + near],
                       "uncertainties": ["Faction, visibility, settlement identity and runtime access unknown."]})
    return result


def _anchors(anchors, layers, routes, bounds):
    result, seen = [], set()
    for name, kind in ANCHOR_KINDS.items():
        bucket = (anchors or {}).get(name) or []
        rows = bucket.get("items") or [] if isinstance(bucket, dict) else bucket
        for row in rows:
            key = (kind, row.get("map_id"), row.get("id"))
            if key in seen:
                continue
            seen.add(key)
            result.append({"id": f"access_anchor:{kind}:{row.get('id')}", "kind": kind,
                           "position": list(_position(row)) if _position(row) else None,
                           "name": row.get("name"), "inside_region": _inside(row, bounds),
                           "distance_to_region_xy_yards": _distance(row, bounds),
                           "confidence": "recorded", "source": row.get("source", "existing DBC catalog"),
                           "evidence_ids": [f"anchor:{kind}:{row.get('id')}"], "raw_evidence": dict(row),
                           "uncertainties": ["DBC location does not establish active travel access or reachability."]})
    for row in layers["creatures"]["items"] + layers["gameobjects"]["items"]:
        if not (row.get("quests_started") or row.get("quests_ended") or set(row.get("roles") or []) &
                {"vendor", "trainer", "innkeeper", "flight_master"}):
            continue
        result.append({"id": "access_anchor:" + row["evidence_id"], "kind": "recorded_content_endpoint",
                       "position": list(_position(row)), "name": row.get("name"),
                       "inside_region": row["inside_region"], "distance_to_region_xy_yards": _distance(row, bounds),
                       "confidence": "recorded", "source": "existing Content roles and quest endpoint hints",
                       "evidence_ids": [row["evidence_id"]],
                       "uncertainties": ["Service and quest roles do not establish travel connectivity."]})
    for row in layers["graveyards"]["items"]:
        result.append({"id": "access_anchor:" + row["evidence_id"], "kind": "recorded_graveyard",
                       "position": list(_position(row)), "inside_region": row["inside_region"],
                       "distance_to_region_xy_yards": _distance(row, bounds), "confidence": "recorded",
                       "source": "existing Content graveyard query", "evidence_ids": [row["evidence_id"]],
                       "uncertainties": ["Team/zone links and current graveyard accessibility require verification."]})
    for route in routes:
        if route["intersects_region_xy"]:
            result.append({"id": "access_anchor:" + route["id"], "kind": "configured_waypoint_corridor",
                           "confidence": "possible", "source": route["source"],
                           "evidence_ids": route["evidence_ids"], "uncertainties": route["uncertainties"]})
    return result


def analyze_occupancy(bounds, cells, observations, content_reports, structures, anchors=None):
    """Analyze recorded region activity, preserving unknown and truncated states.

    All queried circle records survive in layers; density counts only the region
    rectangle. External endpoint/waypoint evidence remains available for access
    hints. A complete query never means gameplay absence.
    """
    bounds = _rect(bounds)
    reports = ([content_reports] if isinstance(content_reports, dict) else list(content_reports or []))
    layers, queries = _collect(reports, bounds)
    model_rows, clusters, landmarks = _structure_layers(structures or [], bounds)
    layers["structures"] = {"items": model_rows}
    routes = _routes(layers["patrols"]["items"], bounds)
    footprints, populations = _quest_footprints(layers)
    hubs = _hub_hints(layers, model_rows)
    unknowns = [
        "Gameplay density describes recorded static origins and waypoint evidence across all height layers.",
        "Few or zero database rows never prove unused or physically empty space.",
        "Current spawn positions, random wander, summons, transports, scripts and live dynamic collision are unknown.",
        "Event/pool membership, phase and spawn filters do not establish current activity.",
        "Quest hints reuse the point inspector; full collection, escort and scripted footprints are unresolved.",
        "Access anchors do not prove connectivity; local MMAP support is not runtime reachability.",
    ]
    summary_coverage, counts = {}, {}
    for kind in CONTENT_KINDS:
        states = [_coverage(kind, _rect(cell), queries) for cell in cells] if cells else []
        direct = _coverage(kind, bounds, queries)
        complete = direct["complete_recorded_query"] or bool(states) and all(
            state["complete_recorded_query"] for state in states)
        covered_area = _area(bounds) if direct["complete_recorded_query"] else sum(
            _area(_rect(cell)) for cell, state in zip(cells, states) if state["complete_recorded_query"])
        summary_coverage[kind] = {"status": "complete_recorded_query" if complete else "partial" if any(
            query["collections"][kind].get("status") == "available" for query in queries) else "unknown",
            "complete_recorded_query": complete,
            "any_truncated_query": any(query["collections"][kind].get("truncated") for query in queries),
            "complete_recorded_area_square_yards": covered_area,
            "complete_recorded_area_fraction": covered_area / _area(bounds) if _area(bounds) > 0 else None,
            "query_count": len(queries), "evidence_ids": [query["id"] for query in queries]}
        count = len(layers[kind]["inside_region"])
        counts[kind] = {"recorded_inside_region": count, "exact_recorded_count": count if complete else None,
                        "lower_bound": count, "complete_recorded_query": complete,
                        "evidence_ids": layers[kind]["inside_region"]}
        if not complete:
            unknowns.append(f"{kind} coverage incomplete, truncated or unavailable; count is a recorded lower bound.")
    density_cells = []
    patrol_point_index = {row["evidence_id"]: row for row in layers["patrols"]["items"]}
    for index, cell in enumerate(cells):
        rect = _rect(cell)
        selected = {kind: [row for row in layers[kind]["items"] if row["inside_region"] and
                          _inside_cell(row, rect, bounds)]
                    for kind in CONTENT_KINDS}
        structure_rows = [row for row in model_rows if _rect_distance(_model_rect(row), rect) == 0]
        route_ids = [route["id"] for route in routes if any(_inside(patrol_point_index[identifier], rect)
                     for identifier in route["evidence_ids"]) or any(
                     _segment_intersects(segment["first"], segment["second"], rect) for segment in route["segments"])]
        area = _area(rect)
        origins = len(selected["creatures"]) + len(selected["gameobjects"])
        density = origins * 10000 / area if area > 0 else None
        state = {kind: _coverage(kind, rect, queries) for kind in CONTENT_KINDS}
        complete = all(state[kind]["complete_recorded_query"] for kind in ("creatures", "gameobjects"))
        label = ("unknown_recorded_origin_density" if not complete and not origins else
                 "no_recorded_spawn_origins" if not origins else "few_recorded_spawn_origins" if density < 5 else
                 "moderate_recorded_spawn_origins" if density < 20 else "many_recorded_spawn_origins")
        evidence = [row["evidence_id"] for rows in selected.values() for row in rows]
        evidence.extend(row["evidence_id"] for row in structure_rows)
        evidence.extend(identifier for route in routes if route["id"] in route_ids
                        for identifier in route["evidence_ids"])
        density_cells.append({"cell_id": cell.get("id", f"occupancy_cell:{index}"), "bounds": rect,
                              "area_square_yards": area, "classification": label,
                              "confidence": "recorded" if complete else "recorded_lower_bound",
                              "counts": {kind: len(rows) for kind, rows in selected.items()},
                              "origin_density_per_10000_square_yards":
                                  round(density, 4) if density is not None else None,
                              "collision_model_count": len(structure_rows), "patrol_route_ids": route_ids,
                              "quest_ids": sorted({quest for kind in ("creatures", "gameobjects")
                                                   for row in selected[kind]
                                                   for quest in row.get("quest_objectives") or []}),
                              "coverage": state, "evidence_ids": sorted(set(evidence)),
                              "sample_ids": [row.get("id") for row in observations if _inside(row, rect)],
                              "interpretation": "recorded content activity; no gameplay absence conclusion",
                              "uncertainties": ["XY combines vertical layers; scripts and current activity unknown."]})
    metadata = {name: all(query["metadata_availability"].get(name) is True for query in queries) if queries else False
                for name in ("quests", "quest_objectives", "waypoints", "spawn_groups", "events", "pools",
                             "smart_scripts")}
    for name, available in metadata.items():
        if not available:
            unknowns.append(f"{name} metadata is missing or incomplete in at least one content query.")
    metadata_truncated = sorted({name for kind in ("creatures", "gameobjects") for row in layers[kind]["items"]
                                 for name in row.get("possibly_truncated_metadata") or []})
    if metadata_truncated:
        unknowns.append("Relation hints may be truncated: " + ", ".join(metadata_truncated) + ".")
    return {"source": "existing World Inspector content, VMAP models and DBC anchor observations",
            "density_basis": "recorded content activity across horizontal XY and all height layers",
            "layers": layers, "queries": queries, "counts": counts, "coverage": summary_coverage,
            "metadata_availability": metadata, "possibly_truncated_metadata": metadata_truncated,
            "cells": density_cells, "patrol_routes": routes, "quest_footprints": footprints,
            "populations": populations, "hub_hints": hubs, "structural_clusters": clusters, "landmarks": landmarks,
            "access_anchors": _anchors(anchors, layers, routes, bounds), "unknowns": unknowns,
            "creatures": layers["creatures"]["items"], "gameobjects": layers["gameobjects"]["items"],
            "patrol_points": layers["patrols"]["items"],
            "unresolved_uncertainties": unknowns,
            "script_event_pool_hints": [{"evidence_id": row["evidence_id"], **{name: row.get(name) for name in
                                         ("events", "pools", "spawn_groups", "script_hints", "movement_type",
                                          "wander_distance", "waypoint_bounds")}}
                                        for kind in ("creatures", "gameobjects") for row in layers[kind]["items"]
                                        if any(row.get(name) for name in ("events", "pools", "spawn_groups",
                                                                         "script_hints", "movement_type"))]}
