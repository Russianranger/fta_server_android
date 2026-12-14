"""Purposeful isolated treatments of one unchanged measured Blizzard cave.

Plans, source measurements and artistic interpretations retain separate evidence.
No operation exports an ADT or publishes into the active client/server.
"""

from copy import deepcopy
import math

from .coordinates import model_local_to_server_matrix, transform_model_point
from .library import atomic_json, local_root, stable_id, validate_id


TREATMENTS = ("abandoned-mine", "dark-iron-hideout", "cult-ritual")
ASSET_POLICY = {
    "custom_uv_textures_allowed": True, "donor_models_allowed": True,
    "current_treatments": ("stock native model/texture defaults; explicitly attributed isolated "
                           "derived materials and UV recipes are supported"),
    "derived_copy_rule": "preserve original source bytes, donor attribution and hashes; edit isolated copies only",
    "publication_allowed": False,
}


def _geometry(value):
    from .cave_geometry import CaveGeometry
    return value if hasattr(value, "floor_at") else CaveGeometry(value)


def _asset(palette, role, *, name_contains=None):
    by_id = {row["id"]: row for row in palette["assets"]}
    rows = [by_id[key] for key in palette["roles"].get(role, [])]
    if name_contains:
        rows = [row for row in rows if name_contains.casefold() in row["asset_path"].casefold()]
    if not rows:
        raise ValueError(f"verified stock palette lacks {role}: {name_contains or 'any'}")
    row = rows[0]
    if row.get("confidence") != "measured_source" or not row.get("evidence_id"):
        raise ValueError("treatments require measured source assets with evidence IDs")
    return row


def _corners(bounds):
    minimum, maximum = bounds["minimum"], bounds["maximum"]
    return [[x, y, z] for x in (minimum[0], maximum[0]) for y in (minimum[1], maximum[1])
            for z in (minimum[2], maximum[2])]


def _asset_bounds(asset):
    return asset.get("static_vertex_bounds_model_local") or asset["bounds_model_local"]


def _preserve_surface_design(source, replacement):
    """Moving a donor mesh must retain its separately attributed derived surface recipe."""
    for key in ("material_override", "uv_transform", "vertex_uv_override", "derived_asset_provenance"):
        if key in source:
            replacement[key] = deepcopy(source[key])
    return replacement


def placement_footprint(placement, asset):
    """Transform source static vertex envelope corners, with an explicit render-header fallback."""
    rotation = placement["rotation"]["adt_euler_degrees"]
    if abs(rotation[0]) > 1e-9 or abs(rotation[2]) > 1e-9:
        raise ValueError("cave planning footprint supports upright assets with native ADT yaw only")
    matrix = model_local_to_server_matrix(placement)
    corners = [list(transform_model_point(matrix, point)) for point in _corners(_asset_bounds(asset))]
    minimum = [min(point[axis] for point in corners) for axis in range(3)]
    maximum = [max(point[axis] for point in corners) for axis in range(3)]
    # Upright authored assets produce one oriented rectangle; pitch/roll are not guessed.
    local = _asset_bounds(asset)
    rectangle = [[local["minimum"][0], local["minimum"][1], 0],
                 [local["maximum"][0], local["minimum"][1], 0],
                 [local["maximum"][0], local["maximum"][1], 0],
                 [local["minimum"][0], local["maximum"][1], 0]]
    polygon = [list(transform_model_point(matrix, point))[:2] for point in rectangle]
    return {"polygon_server_xy": polygon, "bounds_server": {"minimum": minimum, "maximum": maximum},
            "height_yards": maximum[2] - minimum[2],
            "confidence": "measured_static_vertex_envelope" if asset.get("static_vertex_bounds_model_local") else
                          "measured_header_envelope", "evidence_ids": [asset["evidence_id"]],
            "basis": "rotated static source vertex envelope when measured; render header fallback; runtime can differ"}


def _segment_distance(point, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    divisor = dx * dx + dy * dy
    t = max(0, min(1, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / divisor)) if divisor else 0
    return math.hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy)


def _inside(point, polygon):
    signs = []
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        signs.append((b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0]))
    return all(value >= -1e-8 for value in signs) or all(value <= 1e-8 for value in signs)


def _polygon_distance(point, polygon):
    return 0 if _inside(point, polygon) else min(_segment_distance(point, a, b)
        for a, b in zip(polygon, polygon[1:] + polygon[:1]))


def _segment_crosses(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def _route_distance(polygon, route):
    distance = float("inf")
    for a, b in zip(route, route[1:]):
        if _inside(a, polygon) or _inside(b, polygon):
            return 0
        for c, d in zip(polygon, polygon[1:] + polygon[:1]):
            if _segment_crosses(a, b, c, d):
                return 0
            distance = min(distance, _segment_distance(a, c, d), _segment_distance(b, c, d),
                           _segment_distance(c, a, b), _segment_distance(d, a, b))
    return distance


def _polygons_overlap(first, second):
    for polygon in (first, second):
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            axis = [a[1] - b[1], b[0] - a[0]]
            if math.hypot(*axis) < 1e-9:
                continue
            projections = [[sum(point[i] * axis[i] for i in range(2)) for point in shape]
                           for shape in (first, second)]
            if min(max(values) for values in projections) <= max(min(values) for values in projections) + 1e-8:
                return False
    return True


def _box_triangle_overlap(placement, asset, vertices):
    """Separating-axis test of a source triangle against the transformed header box."""
    matrix = model_local_to_server_matrix(placement)
    bounds = _asset_bounds(asset)
    center_local = [(bounds["minimum"][i] + bounds["maximum"][i]) / 2 for i in range(3)]
    center = transform_model_point(matrix, center_local)
    scale = placement["scale"]
    axes = [[matrix[row][column] / scale for row in range(3)] for column in range(3)]
    half = [(bounds["maximum"][i] - bounds["minimum"][i]) * scale / 2 for i in range(3)]
    triangle = [[sum((vertex[j] - center[j]) * axis[j] for j in range(3)) for axis in axes]
                for vertex in vertices]
    edges = [[triangle[(i + 1) % 3][axis] - triangle[i][axis] for axis in range(3)] for i in range(3)]

    def cross(a, b):
        return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

    basis = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    separating_axes = basis + [cross(edges[0], edges[1])] + [cross(edge, axis) for edge in edges for axis in basis]
    for axis in separating_axes:
        if sum(value * value for value in axis) < 1e-16:
            continue
        projection = [sum(point[i] * axis[i] for i in range(3)) for point in triangle]
        radius = sum(half[i] * abs(axis[i]) for i in range(3))
        if min(projection) >= radius - 1e-8 or max(projection) <= -radius + 1e-8:
            return False
    return True


def _support(placement, footprint, geometry):
    minimum, maximum = footprint["bounds_server"]["minimum"], footprint["bounds_server"]["maximum"]
    polygon = footprint["polygon_server_xy"]
    center = [sum(point[axis] for point in polygon) / 4 for axis in range(2)]
    probes = [center] + polygon + [[(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
                                 for a, b in zip(polygon, polygon[1:] + polygon[:1])]
    samples = [geometry.floor_at(*point, near_z=minimum[2], max_height_difference=0.8) for point in probes]
    known = [sample for sample in samples if sample]
    floor_variation = (max(s["floor_height_yards"] for s in known) -
                       min(s["floor_height_yards"] for s in known)) if known else None
    ground_gap = [minimum[2] - s["floor_height_yards"] for s in known]
    reasons = []
    if len(known) != len(probes):
        reasons.append("at least one rotated source footprint probe lacks support at proposed height")
    if floor_variation is not None and floor_variation > 0.6:
        reasons.append("rotated footprint floor variation exceeds 0.6 yard planning tolerance")
    if ground_gap and (min(ground_gap) < -0.2 or max(ground_gap) > 0.6):
        reasons.append("source envelope sinks more than 0.2 or floats more than 0.6 yard at support probes")
    if any(s.get("ceiling_clearance_yards") is not None and
           s["floor_height_yards"] + s["ceiling_clearance_yards"] < maximum[2] for s in known):
        reasons.append("source envelope exceeds measured overhead clearance")
    evidence = sorted({e for sample in known for e in sample.get("evidence_ids", [])})
    radius = max(math.dist(center, point) for point in polygon)
    cylinder = geometry.validate_footprint([*center, minimum[2]], max(radius, 0.05),
        height_yards=max(maximum[2] - minimum[2], 0.05), max_floor_variation=0.8)
    static_blockers = []
    rectangle_tested = hasattr(geometry, "nearby_faces")
    if rectangle_tested:
        for face, vertices in geometry.nearby_faces(*center, radius):
            if face["category"] in ("floor_candidate", "degenerate"):
                continue
            if _box_triangle_overlap(placement, placement["source_asset"], vertices):
                static_blockers.append(face["id"])
        if static_blockers:
            reasons.append("rotated source envelope intersects measured cave wall or overhead collision")
    # A failing enclosing circle can reject a rectangle which fits. An explicit
    # oriented-box test of all nearby source wall/ceiling faces resolves that case.
    confirmed = not reasons and geometry.report.get("geometry_complete") is True and (
        rectangle_tested or cylinder["geometry_plausible"] is True)
    return {"geometry_plausible": False if reasons else True if confirmed else None,
            "support_probes": len(probes), "support_samples": len(known),
            "floor_variation_yards": floor_variation, "ground_gap_yards": ground_gap,
            "enclosing_cylinder": cylinder, "rotated_box_static_tested": rectangle_tested,
            "rotated_box_static_blockers": static_blockers,
            "evidence_ids": sorted(set(evidence + cylinder["evidence_ids"] + static_blockers)),
            "reasons": reasons, "native_reachable": None, "actor_reachable": None,
            "unknowns": ["static source envelope does not prove animated mesh or runtime collision",
                         "nine support probes do not prove continuous floor or wall separation"]}


def _place(asset, identifier, cluster, purpose, xy, yaw, geometry, role, *, scale=1, scale_intent=None,
           grounding_strategy="pivot_floor"):
    if not isinstance(scale, (int, float)) or isinstance(scale, bool) or not math.isfinite(scale) or not 0 < scale <= 4:
        raise ValueError("authored asset scale must be finite and within the bounded preview range")
    if scale != 1 and not scale_intent:
        raise ValueError("non-nominal asset scale needs an explicit design intent")
    if grounding_strategy not in ("pivot_floor", "highest_footprint_probe"):
        raise ValueError("unsupported authored grounding strategy")
    floor = geometry.floor_at(*xy, near_z=1, max_height_difference=4)
    if floor is None:
        raise ValueError(f"no measured cave floor for authored placement {identifier}")
    minimum_z = _asset_bounds(asset)["minimum"][2]
    position = [*xy, floor["floor_height_yards"] - minimum_z * scale]
    placement = {"id": identifier, "kind": "M2", "asset_path": asset["asset_path"], "asset_id": asset["id"],
                 "position": {"server": position}, "rotation": {"adt_euler_degrees": [0, yaw, 0]}, "scale": scale,
                 "role": role, "cluster_id": cluster, "purpose": purpose,
                 "evidence_ids": [asset["evidence_id"], floor["id"]] + floor["evidence_ids"],
                 "source_asset": {key: deepcopy(asset[key]) for key in
                                  ("id", "evidence_id", "bounds_model_local", "dimensions_yards", "source")},
                 "design_confidence": "authored_proposal", "scale_intent": scale_intent or "stock nominal scale one",
                 "grounding_strategy": grounding_strategy,
                 "grounding_basis": "render header minimum Z fallback; source static vertices unavailable",
                 "floor_sample": {key: deepcopy(floor[key]) for key in
                                  ("id", "position_server", "floor_island_id", "evidence_ids")}}
    placement["footprint"] = placement_footprint(placement, asset)
    if asset.get("static_vertex_bounds_model_local"):
        placement["source_asset"]["static_vertex_bounds_model_local"] = deepcopy(
            asset["static_vertex_bounds_model_local"])
        placement["source_asset"]["static_vertex_count"] = asset["static_vertex_count"]
        placement["grounding_basis"] = "actual source rest-pose vertex minimum Z; not particle/header minimum Z"
    if grounding_strategy == "highest_footprint_probe":
        polygon = placement["footprint"]["polygon_server_xy"]
        center = [sum(point[axis] for point in polygon) / 4 for axis in range(2)]
        probes = [center] + polygon + [[(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
                                     for a, b in zip(polygon, polygon[1:] + polygon[:1])]
        minimum_z = placement["footprint"]["bounds_server"]["minimum"][2]
        samples = [geometry.floor_at(*point, near_z=minimum_z, max_height_difference=.8) for point in probes]
        placement["support_floor_samples"] = deepcopy(samples)
        if all(samples):
            shift = max(sample["floor_height_yards"] for sample in samples) + .01 - minimum_z
            placement["position"]["server"][2] += shift
            placement["seating_shift_yards"] = shift
            placement["footprint"] = placement_footprint(placement, asset)
            placement["evidence_ids"] += [sample["id"] for sample in samples]
            placement["grounding_basis"] += "; seated 0.01 yard above highest measured footprint probe"
    placement["validation"] = _support(placement, placement["footprint"], geometry)
    return placement


def _specs(theme):
    # Explicit functional clusters and unequal counts replace decorative scatter.
    common = [("crate", "supplies", "sealed supplies identify a former work site", 34, 27, 13),
              ("crate", "supplies", "second container belongs to the same storage task", 35.5, 28.3, -9),
              ("barrel", "supplies", "water storage is separate from dry supplies", 33, 26.6, 0),
              ("light", "threshold", "small fixture marks the room threshold", 34, 20, 17),
              ("mining_tool", "supplies", "hand tool makes the storage cluster legible", 34.6, 28.8, 34)]
    if theme == "abandoned-mine":
        return [("mining_cart", "focal", "parked cart anchors the abandoned extraction story", 44, 15, 22),
                ("crate", "focal", "one uncollected crate explains the interrupted load", 42.2, 14.7, -8),
                ("mining_tool", "focal", "left-behind pick connects cart and worked stone", 44.8, 13.7, 48),
                ("bones", "focal", "one remains clue gives abandonment a human consequence", 46, 17, 34),
                ("rock", "focal", "small loose rock suggests localized debris", 42.8, 13, 19),
                ("rock", "focal", "second rock broadens debris without filling the combat floor", 44.4, 12.7, 66),
                ("light", "focal", "discarded fixture belongs to the work cluster", 45, 14, -20),
                ("barrel", "side-cache", "a reserve barrel separates resource storage from extraction", 49, 20, 14),
                ("crate", "side-cache", "small cache provides an optional exploration reward location", 50.5, 20.4, 39),
                ("mining_tool", "side-cache", "shovel is a task-specific detail rather than uniform clutter",
                 50, 21.8, 55),
                ("mining_tool", "supplies", "rope coil implies hauling and belongs near supplies",
                 36.2, 27.3, 0)] + common
    if theme == "dark-iron-hideout":
        return [("camp", "focal", "Dark Iron bed establishes habitation with a recognizable stock asset", 44, 15, 30),
                ("camp-chair", "focal", "chair faces the room as a lookout or overseer seat", 46, 18, -35),
                ("crate", "focal", "personal stores support the living cluster", 42, 14, 12),
                ("light", "focal", "warm light distinguishes inhabited space from abandoned mine", 43, 12.8, 0),
                ("mining_cart", "work", "compact ore cart explains why inhabitants occupy a mine", 49, 20, -21),
                ("mining_tool", "work", "pick belongs beside the ore cart", 50, 22, 54),
                ("barrel", "work", "work supplies form a subordinate industrial cluster", 51, 20.6, -17),
                ("crate", "work", "spare materials make the work cluster coherent", 49.5, 21.8, 9),
                ("light", "work", "work light gives the secondary task a readable edge", 48, 20, 0),
                ("ritual-rune", "threshold", "one native Dark Iron rune suggests affiliation at the threshold",
                 31, 26, 0),
                ("mining_tool", "supplies", "rope supports ongoing hauling rather than random decoration",
                 36.2, 27.3, 0)] + common
    return [("ritual", "focal", "native Blackrock altar gives the ritual one dominant object", 44, 15, 20),
            ("candle", "focal", "one close candle directs attention to the offering surface", 42.8, 14.1, 0),
            ("candle", "focal", "offset candle forms an uneven ritual boundary", 45.5, 13.8, 31),
            ("candle", "focal", "third candle completes a deliberately incomplete arc", 44.6, 17, -17),
            ("bones", "focal", "single remains clue implies sacrifice without a repeated bone field", 46, 18, 68),
            ("ritual-rune", "focal", "one native rune reinforces the altar's ritual vocabulary", 41, 15.5, 10),
            ("light", "threshold", "threshold lantern supports navigation before the ritual reveal", 32, 26, 0),
            ("crate", "side-cache", "practical stores show cultists still occupy physical space", 49, 20, -12),
            ("barrel", "side-cache", "provisions create a subordinate ordinary activity cluster", 50.5, 21, 0),
            ("mining_tool", "side-cache", "one abandoned mine tool records the previous occupation", 49, 22, 42),
            ("candle", "side-cache", "small vigil light marks the secondary cache", 51.4, 20.2, 0)] + common


def _protected_spaces(geometry):
    route_xy = [(-30, -6), (-20, -4), (0, 4), (6, 22), (30, 24), (36, 24), (46, 25)]
    points, evidence = [], []
    for xy in route_xy:
        floor = geometry.floor_at(*xy, near_z=0.5, max_height_difference=3)
        if floor is None:
            raise ValueError("protected approach requires measured floor at every waypoint")
        points.append(floor["position_server"])
        evidence += [floor["id"]] + floor["evidence_ids"]
    center = geometry.floor_at(46, 25, near_z=1, max_height_difference=3)
    combat = {"id": "combat-void", "center_server": center["position_server"], "radius_yards": 3.5,
              "purpose": "keep the widest measured room floor open for movement and a small encounter",
              "validation": geometry.validate_footprint(center["position_server"], 3.5,
                height_yards=2, max_floor_variation=0.8), "evidence_ids": [center["id"]] + center["evidence_ids"]}
    return {"navigation": {"id": "entrance-approach", "points_server": points, "width_yards": 2,
                            "purpose": "preserve an entrance-to-room corridor in each treatment",
                            "evidence_ids": sorted(set(evidence)), "native_reachable": None,
                            "actor_reachable": None, "continuous_floor_confirmed": False}, "combat_void": combat}


def create_treatments(geometry_report, palette, cameras=None):
    """Create three editable plans on identical original geometry and fixed cameras."""
    geometry = _geometry(geometry_report)
    report = geometry.report
    if not report.get("geometry_complete"):
        raise ValueError("cave treatments require complete source groups, not a partial cave shell")
    assets = {role: _asset(palette, role, name_contains={"light": "GENERALLANTERN02", "mining_cart": "CAVEMINECAR01",
              "camp": "DarkIronDwarfBed01", "ritual": "BlackrockAltarRitual", "mining_tool": "/PICK/"}.get(role))
              for role in ("mining_cart", "crate", "barrel", "mining_tool", "rock", "light", "bones", "camp", "ritual")}
    assets["camp-chair"] = _asset(palette, "camp", name_contains="DarkIronChair01")
    assets["candle"] = _asset(palette, "light", name_contains="/Candle01")
    assets["ritual-rune"] = _asset(palette, "ritual", name_contains="DarkIronDwarfRune_A")
    scenes = []
    for theme in TREATMENTS:
        source = report.get("source", {})
        scene = {"schema_version": 1, "id": "cave-" + theme, "kind": "isolated-cave-treatment",
                 "revision_number": 1, "stage": "working", "theme": theme, "coordinate_frame": "server_axes_yards",
                 "cave_source": {"id": report["id"], "asset_path": source.get("member_path"),
                                  "source_sha256": source.get("member_sha256", source.get("sha256")),
                                  "geometry_evidence_path": report.get("evidence_path"), "unchanged": True},
                 "placements": [], "protected_spaces": _protected_spaces(geometry), "cameras": deepcopy(cameras or []),
                 "material_treatment": None, "terrain_generation": False, "adt_export": False,
                 "asset_policy": deepcopy(ASSET_POLICY),
                 "publication_allowed": False, "active_world": False, "visual_reviews": [], "revision_history": [],
                 "design_intent": {"basis": "authored proposal; stock names suggest vocabulary; "
                                            "captures test readability",
                                   "focal_cluster": "focal",
                                   "approach": "threshold then secondary stores then room reveal",
                                   "negative_space": "broadest measured chamber disk and two-yard entrance approach",
                                   "confidence": "proposed", "evidence_ids": [report["id"]]}}
        for index, (role, cluster, purpose, x, y, yaw) in enumerate(_specs(theme)):
            scene["placements"].append(_place(assets[role], f"{theme}-prop-{index:02d}", cluster,
                purpose, [x, y], yaw, geometry, role))
        focal = next(row for row in scene["placements"] if row["cluster_id"] == "focal")
        light_positions = [("threshold", [34, 21, 2.8], 160, [1, .7, .4]),
                           ("room-fill", [46, 25, 4.5], 400, [.72, .8, 1]),
                           ("focal", [44, 15, 4], 280,
                            {"abandoned-mine": [1, .72, .38], "dark-iron-hideout": [1, .24, .06],
                             "cult-ritual": [.52, .3, 1]}[theme])]
        scene["lights"] = {"mode": "authored", "fixtures": [{"name": name, "position_server": position,
                "power": power, "radius": 1.2, "color": color,
                "purpose": "local preview light for cluster readability; not exported to the client",
                "evidence_ids": [focal["id"]]} for name, position, power, color in light_positions],
                "client_lighting_verified": False}
        # Low, explicitly diagnostic passage fill is held fixed across treatments.
        for index, camera in enumerate(scene["cameras"][:3]):
            scene["lights"]["fixtures"].append({"name": "inspection-passage-" + str(index),
                "position_server": [camera["position_server"][0], camera["position_server"][1],
                                    camera["position_server"][2] + 1],
                "power": 80, "radius": 2.5, "color": [.75, .8, 1],
                "purpose": "constant diagnostic passage fill; not an authored client fixture",
                "evidence_ids": camera.get("evidence_ids", [])})
        scene["critique"] = critique_treatment(scene, geometry)
        scenes.append(scene)
    return scenes


def critique_treatment(scene, geometry_report):
    """Measure planned header envelopes and measured cave support, not visual quality."""
    geometry = _geometry(geometry_report)
    navigation, combat = scene["protected_spaces"]["navigation"], scene["protected_spaces"]["combat_void"]
    findings, rows = [], []
    for placement in scene["placements"]:
        footprint = placement["footprint"]
        route_clearance = _route_distance(footprint["polygon_server_xy"], navigation["points_server"])
        route_clearance -= navigation["width_yards"] / 2
        combat_clearance = _polygon_distance(combat["center_server"][:2], footprint["polygon_server_xy"])
        combat_clearance -= combat["radius_yards"]
        validation = _support(placement, footprint, geometry)
        row = {"placement_id": placement["id"], "cluster_id": placement["cluster_id"],
               "route_envelope_clearance_yards": route_clearance, "combat_envelope_clearance_yards": combat_clearance,
               "support": validation, "evidence_ids": placement["evidence_ids"] + footprint["evidence_ids"]}
        rows.append(row)
        for code, condition, value in (("route-encroachment", route_clearance < 0, route_clearance),
                ("combat-encroachment", combat_clearance < 0, combat_clearance),
                ("unsupported-placement", validation["geometry_plausible"] is False, None),
                ("unresolved-placement", validation["geometry_plausible"] is None, None)):
            if condition:
                findings.append({"id": stable_id("cave-finding", [placement["id"], code]), "code": code,
                                 "placement_id": placement["id"], "value_yards": value,
                                 "confidence": "measured_planning_envelope", "evidence_ids": row["evidence_ids"]})
    assets = {placement["asset_id"] for placement in scene["placements"]}
    overlaps = []
    for index, first in enumerate(scene["placements"]):
        for second in scene["placements"][index + 1:]:
            if _polygons_overlap(first["footprint"]["polygon_server_xy"], second["footprint"]["polygon_server_xy"]):
                pair = [first["id"], second["id"]]
                overlaps.append(pair)
                findings.append({"id": stable_id("cave-finding", [pair, "object-envelope-overlap"]),
                                 "code": "object-envelope-overlap", "placement_id": second["id"],
                                 "other_placement_id": first["id"], "confidence": "measured_planning_envelope",
                                 "evidence_ids": first["evidence_ids"] + second["evidence_ids"]})
    critique = {"schema_version": 1, "scene_id": scene["id"], "revision_number": scene["revision_number"],
                "geometry_id": geometry.report["id"], "placement_count": len(rows), "unique_assets": len(assets),
                "cluster_counts": {cluster: sum(row["cluster_id"] == cluster for row in rows)
                                   for cluster in sorted({row["cluster_id"] for row in rows})},
                "placements": rows, "findings": findings, "header_envelope_overlaps": overlaps,
                "combat_void": deepcopy(combat),
                "basis": "source-derived cave geometry and rotated actual M2 header bounds",
                "visual_quality_verified": False, "native_reachable": None, "actor_reachable": None,
                "continuous_approach_confirmed": False, "publication_allowed": False,
                "unknowns": ["Header envelopes are conservative planning approximations of render geometry.",
                             "Continuous approach, embedded doodads, dynamic collision and actors are not validated.",
                             "Composition, story readability, lighting and mood require direct render review."]}
    critique["id"] = stable_id("cave-critique", critique)
    return critique


def _candidate_positions(original, radius=3):
    yield original
    # Bounded purposeful local fitting, ordered by minimal displacement; no random scatter.
    for distance in (0.75, 1.5, 2.25, radius):
        for angle in (90, 180, 0, 270, 135, 45, 225, 315):
            radians = math.radians(angle)
            yield [original[0] + distance * math.cos(radians), original[1] + distance * math.sin(radians)]


def fit_placement(scene, geometry_report, asset, placement_id, preferred_xy, yaw_degrees):
    """Find a supported local pose within three yards of an explicitly chosen design position."""
    geometry = _geometry(geometry_report)
    current = next(row for row in scene["placements"] if row["id"] == placement_id)
    candidates = []
    for xy in _candidate_positions(preferred_xy):
        if geometry.floor_at(*xy, near_z=1, max_height_difference=4) is None:
            continue
        row = _place(asset, current["id"], current["cluster_id"], current["purpose"],
                     xy, yaw_degrees, geometry, current["role"], scale=current["scale"],
                     scale_intent=current["scale_intent"],
                     grounding_strategy=current.get("grounding_strategy", "pivot_floor"))
        _preserve_surface_design(current, row)
        if row["validation"]["geometry_plausible"] is not True:
            continue
        critique = critique_treatment({**scene, "placements": [row]}, geometry)
        if critique["findings"]:
            continue
        if any(_polygons_overlap(row["footprint"]["polygon_server_xy"], other["footprint"]["polygon_server_xy"])
               for other in scene["placements"] if other["id"] != placement_id):
            continue
        candidates.append((math.dist(xy, preferred_xy), row))
    return min(candidates, key=lambda value: value[0])[1] if candidates else None


def revise_treatment(scene, geometry_report, palette, critique=None, visual_review=None):
    """Apply traceable geometric fixes and explicit artist proposals to a new revision."""
    geometry = _geometry(geometry_report)
    critique = critique or critique_treatment(scene, geometry)
    updated, changes = deepcopy(scene), []
    by_asset = {row["id"]: row for row in palette["assets"]}
    if updated["cave_source"]["id"] != geometry.report["id"]:
        source = geometry.report["source"]
        source_hash = source.get("member_sha256", source.get("sha256"))
        if source_hash != updated["cave_source"]["source_sha256"]:
            raise ValueError("source cave bytes changed; create a new isolated study instead of rebinding evidence")
        old_id = updated["cave_source"]["id"]
        updated["cave_source"]["id"] = geometry.report["id"]
        updated["cave_source"]["geometry_evidence_path"] = geometry.report.get("evidence_path")
        updated["placements"] = [_preserve_surface_design(row, _place(
            by_asset[row["asset_id"]], row["id"], row["cluster_id"], row["purpose"],
            row["position"]["server"][:2], row["rotation"]["adt_euler_degrees"][1], geometry, row["role"],
            scale=row["scale"], scale_intent=row["scale_intent"],
            grounding_strategy=row.get("grounding_strategy", "pivot_floor")))
            for row in updated["placements"]]
        updated["protected_spaces"] = _protected_spaces(geometry)
        changes.append({"kind": "source-evidence-refresh", "before_geometry_id": old_id,
                        "after_geometry_id": geometry.report["id"], "unchanged_source_sha256": source_hash,
                        "reason": "bind final analysis implementation and group-specific triangle IDs "
                                  "to unchanged source"})
    critique = critique_treatment(updated, geometry)
    findings = {row["placement_id"] for row in critique["findings"]}
    for index, placement in enumerate(updated["placements"]):
        if placement["id"] not in findings:
            continue
        asset = by_asset[placement["asset_id"]]
        options = []
        for xy in _candidate_positions(placement["position"]["server"][:2]):
            floor = geometry.floor_at(*xy, near_z=1, max_height_difference=4)
            if floor is None:
                continue
            candidate = _place(asset, placement["id"], placement["cluster_id"], placement["purpose"],
                xy, placement["rotation"]["adt_euler_degrees"][1], geometry, placement["role"],
                scale=placement["scale"], scale_intent=placement["scale_intent"],
                grounding_strategy=placement.get("grounding_strategy", "pivot_floor"))
            _preserve_surface_design(placement, candidate)
            probe_scene = {**updated, "placements": [candidate]}
            probe = critique_treatment(probe_scene, geometry)
            reasons = len(probe["findings"])
            reasons += sum(_polygons_overlap(candidate["footprint"]["polygon_server_xy"],
                                              other["footprint"]["polygon_server_xy"])
                           for other in updated["placements"] if other["id"] != placement["id"])
            # Confirmed geometric placement takes precedence over minimal movement.
            uncertain = candidate["validation"]["geometry_plausible"] is not True
            score = (reasons, uncertain, math.dist(xy, placement["position"]["server"][:2]))
            options.append((score, candidate))
        if options:
            _, selected = min(options, key=lambda item: item[0])
            if selected["position"] != placement["position"]:
                changes.append({"placement_id": placement["id"], "kind": "measured-envelope-fit",
                    "before": placement["position"], "after": selected["position"],
                    "reason": "reduce support, route or combat envelope findings within its functional cluster",
                    "evidence_ids": [critique["id"]] + selected["evidence_ids"]})
                updated["placements"][index] = selected
    if visual_review is not None:
        captures = visual_review.get("capture_evidence_ids", [])
        if not captures or visual_review.get("basis") != "direct_render_inspection":
            raise ValueError("artist revision requires direct render inspection and actual capture evidence IDs")
        updated["visual_reviews"].append(deepcopy(visual_review))
        for proposal in visual_review.get("proposals", []):
            identifier = proposal.get("placement_id")
            if proposal.get("action") == "remove":
                existing = next((row for row in updated["placements"] if row["id"] == identifier), None)
                if existing:
                    updated["placements"].remove(existing)
                    changes.append({"placement_id": identifier, "kind": "artist-removal", "reason": proposal["reason"],
                                    "confidence": "artist_judgment", "evidence_ids": captures})
            elif proposal.get("action") == "light-power":
                power = proposal.get("power")
                if not isinstance(power, (int, float)) or not math.isfinite(power) or not 0 <= power <= 10000:
                    raise ValueError("reviewed light power must be finite and within preview budget")
                fixture = next((row for row in updated["lights"]["fixtures"] if row["name"] == proposal["name"]), None)
                if fixture is None:
                    raise ValueError("artist light proposal references an unknown fixture")
                before, fixture["power"] = fixture["power"], power
                changes.append({"kind": "artist-light-power", "name": fixture["name"], "before": before,
                                "after": power, "reason": proposal["reason"], "confidence": "artist_judgment",
                                "evidence_ids": captures})
            elif proposal.get("action") == "pose":
                existing = next((row for row in updated["placements"] if row["id"] == identifier), None)
                xy, yaw = proposal.get("position_server_xy"), proposal.get("yaw_degrees")
                if existing is None or not isinstance(xy, (list, tuple)) or len(xy) != 2 or not all(
                        isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                        for value in list(xy) + [yaw]):
                    raise ValueError("artist pose requires a known placement, finite XY and native ADT yaw")
                replacement = _place(by_asset[existing["asset_id"]], identifier, existing["cluster_id"],
                    existing["purpose"], xy, yaw, geometry, existing["role"], scale=existing["scale"],
                    scale_intent=existing["scale_intent"],
                    grounding_strategy=existing.get("grounding_strategy", "pivot_floor"))
                _preserve_surface_design(existing, replacement)
                index = updated["placements"].index(existing)
                updated["placements"][index] = replacement
                changes.append({"placement_id": identifier, "kind": "artist-pose", "before": existing["position"],
                    "after": replacement["position"], "reason": proposal["reason"], "confidence": "artist_judgment",
                    "evidence_ids": captures + replacement["evidence_ids"]})
            elif proposal.get("action") == "add-light":
                fixture = deepcopy(proposal["fixture"])
                values = fixture.get("position_server", []) + fixture.get("color", []) + [fixture.get("power"),
                                                                                         fixture.get("radius")]
                if len(values) != 8 or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                              and math.isfinite(v) for v in values):
                    raise ValueError("artist fixture requires finite position, color, power and radius")
                if not 0 <= fixture["power"] <= 10000 or not 0 < fixture["radius"] <= 20:
                    raise ValueError("artist fixture exceeds bounded preview lighting limits")
                if not fixture.get("purpose") or not fixture.get("evidence_ids"):
                    raise ValueError("artist fixture needs a purpose and source object evidence")
                if any(row["name"] == fixture["name"] for row in updated["lights"]["fixtures"]):
                    raise ValueError("artist fixture names must be unique")
                updated["lights"]["fixtures"].append(fixture)
                changes.append({"kind": "artist-local-light", "fixture_name": fixture["name"],
                                "reason": proposal["reason"], "confidence": "artist_judgment",
                                "evidence_ids": captures})
    updated["revision_number"] += 1
    updated["stage"] = "revision"
    updated["revision_history"].append({"from_revision": scene["revision_number"],
        "to_revision": updated["revision_number"], "critique_id": critique["id"],
        "source_critique": deepcopy(critique), "changes": changes,
        "cave_geometry_unchanged": True, "cameras_unchanged": True,
        "aesthetic_improvement_proven": False})
    updated["critique"] = critique_treatment(updated, geometry)
    return updated


def write_treatment_revision(scene, directory):
    if scene.get("publication_allowed") is not False or scene.get("active_world") is not False:
        raise ValueError("cave lab rejects active-world publication")
    validate_id(scene["id"])
    root = local_root(directory)
    identifier = stable_id("revision", scene)
    path = root / "treatments" / scene["id"] / f"{scene['revision_number']:02d}-{identifier}.json"
    if path.exists():
        import hashlib
        import json
        expected = (json.dumps(scene, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        if path.read_bytes() != expected:
            raise ValueError("immutable cave design bytes changed")
        return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "revision_id": identifier}
    saved = atomic_json(path, scene)
    saved["revision_id"] = identifier
    return saved


def render_treatment_revision(scene, reader, base_scene_path, directory, *, width=640, height=360, samples=12,
                              capture_version=None):
    """Persist a plan and actual native-asset captures; no visual approval is inferred."""
    import hashlib
    import json
    from pathlib import Path

    from .cave_render import prepare_cave_treatment
    from .render_blender import render_scene

    if capture_version is not None:
        validate_id(capture_version)
    root = local_root(directory)
    saved = write_treatment_revision(scene, root)
    suffix = "-capture-" + capture_version if capture_version else ""
    output = root / "treatments" / scene["id"] / (f"render-revision-{scene['revision_number']:02d}" + suffix)
    if (output / "renders" / "render-result.json").exists():
        raise FileExistsError("render revision already exists; preserve it and create a new revision")
    base = json.loads(Path(base_scene_path).read_text(encoding="utf-8"))
    pose_keys = ("name", "position_server", "target_server", "lens_mm")
    poses = lambda cameras: [{key: row[key] for key in pose_keys} for row in cameras]
    if poses(base["cameras"]) != poses(scene["cameras"]):
        raise ValueError("design camera poses do not match the controlled baseline")
    base["cameras"] = deepcopy(scene["cameras"])
    base_input = atomic_json(output / "baseline-input.json", base)
    material_arguments = {"wmo_material_overrides": scene["wmo_material_overrides"]} if scene.get(
        "wmo_material_overrides") else {}
    prepared = prepare_cave_treatment(base_input["path"], reader, output, scene["placements"],
        lights=scene["lights"], material_treatment=scene["material_treatment"], treatment_id=scene["id"],
        **material_arguments)
    result = render_scene(prepared["path"], width=width, height=height, samples=samples, timeout=600)
    captures = []
    for capture in result["captures"]:
        copied = deepcopy(capture)
        copied["evidence_id"] = "capture:" + copied["sha256"]
        captures.append(copied)
    critique_path = atomic_json(output / "critique.json", scene["critique"])
    receipt = {"schema_version": 1, "revision": scene["revision_number"], "revision_id": saved["revision_id"],
               "capture_version": capture_version,
               "design_path": saved["path"], "design_sha256": saved["sha256"],
               "render_result": str(output / "renders" / "render-result.json"),
               "render_scene_path": prepared["path"], "render_scene_sha256": prepared["sha256"],
               "baseline_input": base_input,
               "critique_path": critique_path["path"], "captures": captures,
               "source_geometry_id": scene["cave_source"]["id"], "source_geometry_unchanged": True,
               "source_sha256": scene["cave_source"]["source_sha256"],
               "camera_pose_sha256": hashlib.sha256(__import__("json").dumps(
                   scene["cameras"], sort_keys=True).encode()).hexdigest(),
               "publication_allowed": False, "visual_review_status": "pending direct pixel inspection"}
    receipt["contact_sheet"] = make_contact_sheet(captures, output / "contact-sheet.png",
        title=f"{scene['theme']} / revision {scene['revision_number']} / native cave and stock props")
    atomic_json(output / "revision-receipt.json", receipt)
    return receipt


def make_contact_sheet(captures, destination, *, title):
    """Compose actual captured pixels with labels, preserving IDs in adjacent manifest."""
    import hashlib
    from pathlib import Path
    from PIL import Image, ImageDraw, ImageFont

    columns, cell_width, cell_height = 2, 640, 395
    rows = math.ceil(len(captures) / columns)
    sheet = Image.new("RGB", (columns * cell_width, 50 + rows * cell_height), "#101722")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    draw.text((15, 15), title, font=font, fill="white")
    evidence = []
    for index, capture in enumerate(captures):
        path = Path(capture["path"])
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if capture.get("sha256") != digest:
            raise ValueError("capture changed before contact sheet composition")
        with Image.open(path) as source:
            image = source.convert("RGB")
            image.thumbnail((cell_width, 360))
            x, y = index % columns * cell_width, 50 + index // columns * cell_height
            sheet.paste(image, (x, y + 27))
        name = capture.get("view", capture.get("name", str(index)))
        draw.text((x + 10, y + 7), name + " / " + digest[:12], font=font, fill="#d8e4ed")
        evidence.append({"view": name, "path": str(path), "sha256": digest,
                         "evidence_id": capture.get("evidence_id", "capture:" + digest),
                         "sheet_rectangle": [x, y + 27, x + image.width, y + 27 + image.height]})
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target)
    manifest = {"path": str(target), "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "captures": evidence, "basis": "contact sheet of actual renderer pixel files; no image synthesis"}
    atomic_json(target.with_suffix(".evidence.json"), manifest)
    return manifest


def visual_review(receipt, observations, proposals=()):
    """Record a caller's direct render review, tied to verified unchanged capture bytes."""
    import hashlib
    from pathlib import Path

    captures = receipt.get("captures", [])
    if not captures or not observations:
        raise ValueError("direct render review needs actual captures and concrete observations")
    for capture in captures:
        if hashlib.sha256(Path(capture["path"]).read_bytes()).hexdigest() != capture["sha256"]:
            raise ValueError("review capture bytes do not match renderer receipt")
    capture_ids = [row["evidence_id"] for row in captures]
    return {"id": stable_id("artist-review", [receipt["revision_id"], capture_ids, observations, proposals]),
            "basis": "direct_render_inspection", "confidence": "artist_judgment",
            "capture_evidence_ids": capture_ids,
            "observations": list(observations), "proposals": list(proposals),
            "geometry_or_runtime_proof": False}
