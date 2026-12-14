"""Combine physical geometry, local navigation support and recorded content."""

import datetime
import math
from pathlib import Path

from . import __version__
from .content import Content
from .dbc import DbcCatalog
from .geometry import Geometry
from .navigation import Navigation


def validate_location(map_id, x, y, z=None, radius=100):
    if isinstance(map_id, bool) or not isinstance(map_id, int) or not 0 <= map_id <= 0xFFFFFFFF:
        raise ValueError("map_id must be a nonnegative uint32 integer")
    for name, value in (("x", x), ("y", y), ("z", z)):
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or
                                  not math.isfinite(value) or abs(value) >= 17066.666):
            raise ValueError(f"{name} must be finite and within AzerothCore map coordinate bounds")
    if (isinstance(radius, bool) or not isinstance(radius, (int, float)) or not math.isfinite(radius) or
            not 0 < radius <= 1000):
        raise ValueError("radius must be greater than zero and at most 1000 yards")


def select_surface(candidates, reference_z=None, policy="auto"):
    """Never silently choose between stacked floors for an XY-only request."""
    floors = sorted((c for c in candidates if c.get("usable_floor", False)), key=lambda c: c["z"])
    layers = []
    for candidate in floors:
        if layers and abs(candidate["z"] - layers[-1]["z"]) < 0.05:
            if candidate.get("source", "").lower().startswith("vmap"):
                layers[-1] = candidate
        else:
            layers.append(candidate)
    if policy == "terrain":
        terrain = next((c for c in floors if c.get("source") == "map_terrain"), None)
        return terrain, "explicit terrain policy" if terrain else "terrain surface unavailable"
    if not layers:
        return None, "no usable floor established"
    if policy == "highest":
        return layers[-1], "explicit highest surface policy"
    if reference_z is not None:
        below = [c for c in layers if c["z"] <= reference_z + 0.5]
        if not below:
            return None, "no floor at or below reference Z within the 0.5-yard surface tolerance"
        return below[-1], "highest usable surface below reference Z; intent still requires verification"
    if len(layers) == 1:
        return layers[0], "only one distinct usable surface found"
    return None, "multiple usable surfaces: provide reference Z or an explicit surface policy"


def collision_coverage_complete(geometry):
    states = geometry.get("source_status", {})
    return states.get("VMAP") == "loaded" and not geometry.get("errors") and not states.get(
        "VMAP_tiles_without_file")


class WorldInspector:
    def __init__(self, data_dir, config=None, database=True):
        self.data_dir = Path(data_dir).resolve()
        self.dbc = DbcCatalog(self.data_dir)
        self.geometry = Geometry(self.data_dir)
        self.navigation = Navigation(self.data_dir)
        self.content = Content(config) if database and config else None

    def inspect(self, map_id, x, y, z=None, radius=100, surface_policy="auto", phase_mask=1, spawn_mask=1,
                limit=100, collision_height=2.0, include_content=True):
        validate_location(map_id, x, y, z, radius)
        if surface_policy not in ("auto", "highest", "terrain"):
            raise ValueError("surface_policy must be auto, highest or terrain")
        Content._validation(map_id, x, y, z, radius, phase_mask, spawn_mask, limit)
        if not math.isfinite(collision_height) or not 0 < collision_height <= 20:
            raise ValueError("collision_height must be between 0 and 20 yards")
        geometry = self.geometry.inspect(map_id, x, y, radius=radius)
        candidates = list(geometry.get("collision_surfaces", []))
        terrain = geometry.get("terrain_height")
        if terrain is not None and not geometry.get("terrain_hole", False):
            slope = geometry.get("terrain_slope_degrees")
            candidates.append({"z": terrain, "source": "map_terrain", "usable_floor": slope is not None and slope <= 50,
                               "slope_degrees": slope})
        selected, selection_reason = select_surface(candidates, z, surface_policy)
        query_z = z if z is not None else selected["z"] + 0.5 if selected else None
        # A triangle hit identifies a surface. It does not by itself establish membership in a WMO room.
        wmo_context = None
        if selected and not selected.get("is_m2", True) and query_z is not None:
            wmo_context = self.geometry.wmo_context(selected, x, y, query_z)
            selected = dict(selected, wmo_context_valid=bool(
                wmo_context.get("instance_contains_reference") and wmo_context.get("group_contains_reference")))
        context = self.dbc.area_context(map_id, geometry.get("terrain_area_id"), selected)
        if not collision_coverage_complete(geometry):
            context["outdoors"] = context["indoors"] = None
            context["basis"] += "; indoor/outdoor state unknown because static collision is unavailable"
        if wmo_context:
            context["wmo_context"] = wmo_context
            context["basis"] += "; local bounds approximation, native overlapping-group resolver unverified"
        liquid = self._liquid(map_id, context, geometry, selected, query_z, collision_height)
        nav_z = selected["z"] if selected else z
        navigation = self.navigation.inspect(map_id, x, y, z=nav_z)
        content = (self.content.inspect(map_id, x, y, z=query_z, radius=radius, phase_mask=phase_mask,
                                        spawn_mask=spawn_mask, limit=limit) if self.content and include_content else
                   {"status": "unknown", "reason": "content omitted" if not include_content else
                    "database inspection disabled or config unavailable"})
        unknowns = ["Live dynamic collision "
                    "(doors, transports, destructible objects, phased platforms) is not queried.",
                    "MMAP support describes extracted local geometry; it does not prove live player/NPC reachability.",
                    "Roads, visual doodads without collision, open-space clearance and semantic site suitability "
                    "are not classified in this milestone."]
        if selected is None:
            unknowns.append(selection_reason)
        missing = [name for name in ("MAP", "VMAP") if geometry.get("source_status", {}).get(name) != "loaded"]
        if geometry.get("errors") or missing or not collision_coverage_complete(geometry):
            unknowns.append("Geometry sources are incomplete or unsupported; see geometry.source_status and errors.")
        if query_z is None:
            unknowns.append("Indoor/water state cannot be resolved for an ambiguous vertical layer.")
            context["outdoors"] = context["indoors"] = None
        result = {"schema_version": 1, "tool_version": __version__,
                  "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  "mode": "inspection", "read_only": True,
                  "query": {"map_id": map_id, "x": x, "y": y, "reference_z": z, "radius_yards": radius,
                            "surface_policy": surface_policy, "phase_mask": phase_mask, "spawn_mask": spawn_mask},
                  "map": self.dbc.maps.get(map_id, {"id": map_id, "name": None}),
                  "location": context, "geometry": geometry,
                  "placement": {"selected_surface": selected, "selection_reason": selection_reason,
                                "candidates": sorted(candidates, key=lambda c: c["z"]),
                                "reference_to_floor_delta": None if not selected or z is None else z - selected["z"],
                                "static_geometry_complete": not missing and collision_coverage_complete(geometry),
                                "safe_to_apply_automatically": False},
                  "liquid": liquid, "navigation": navigation, "content": content,
                  "nearby_flight_nodes": self.dbc.nearby(self.dbc.taxis, map_id, x, y, radius),
                  "nearby_safe_locations": self.dbc.nearby(self.dbc.graveyards, map_id, x, y, radius),
                  "nearby_area_triggers": self.dbc.nearby(self.dbc.triggers, map_id, x, y, radius),
                  "unknowns": unknowns, "dbc_errors": self.dbc.errors, "dbc_sources": self.dbc.sources,
                  "data_dir": str(self.data_dir)}
        result["description"] = describe(result)
        return result

    def _liquid(self, map_id, context, geometry, selected, query_z, collision_height):
        floor = selected["z"] if selected else None
        wmo_unresolved = bool(selected and selected.get("source", "").lower().startswith("vmap") and
                              selected.get("is_m2") is False and not selected.get("wmo_context_valid"))
        if wmo_unresolved or not collision_coverage_complete(geometry):
            candidates = [value for value in (selected.get("liquid") if selected else None,
                                              geometry.get("terrain_liquid")) if value]
            return {"status": "unknown", "underwater": None, "in_water": None,
                    "candidate_liquids": candidates, "evaluated_z": query_z,
                    "reason": "WMO membership or static collision coverage is unresolved"}
        chosen = None
        if selected and selected.get("wmo_context_valid") and selected.get("liquid"):
            if selected["liquid"].get("height", -math.inf) > floor:
                chosen = self.dbc.liquid_context(map_id, context.get("area"), selected["liquid"])
        interior = bool(selected and selected.get("wmo_context_valid") and selected.get("mogp_flags", 0) & 0x2000)
        grid_liquid = geometry.get("terrain_liquid")
        terrain = geometry.get("terrain_height")
        map_loaded = geometry.get("source_status", {}).get("MAP") == "loaded"
        # GridTerrainData::GetLiquidData excludes a different layer beneath the terrain.
        grid_eligible = map_loaded and query_z is not None and (
            terrain is not None and grid_liquid and grid_liquid["height"] >= terrain and query_z >= terrain - 0.2 or
            terrain is None and geometry.get("terrain_hole") and grid_liquid)
        wmo_floor = floor if selected and selected.get("is_m2") is False else None
        if grid_eligible and not interior and (wmo_floor is None or grid_liquid["height"] > wmo_floor):
            # Native GetFullTerrainStatus gives qualifying MAP liquid precedence, not the highest water level.
            chosen = self.dbc.liquid_context(map_id, context.get("terrain_area"), grid_liquid)
        if chosen is None:
            # Missing VMAP/terrain cannot certify absence of water.
            states = geometry.get("source_status", {})
            complete = states.get("MAP") == "loaded" and collision_coverage_complete(geometry)
            return {"status": "no_liquid_found" if complete and selected else "unknown",
                    "underwater": False if complete and selected and query_z is not None else None,
                    "in_water": False if complete and selected and query_z is not None else None}
        liquid = chosen
        delta = liquid["height"] - query_z if query_z is not None else None
        status = ("unknown_vertical_layer" if delta is None else "underwater" if delta > collision_height else
                  "in_water" if delta > 0 else "water_walk" if delta > -0.1 else "above_water")
        liquid.update(status=status, underwater=None if delta is None else delta > collision_height,
                      in_water=None if delta is None else delta > 0, depth_over_floor=None if floor is None else
                      liquid["height"] - floor, evaluated_z=query_z, collision_height=collision_height)
        return liquid


def describe(result):
    query = result["query"]
    map_name = result["map"].get("name") or "Unknown map"
    area = (result["location"].get("area") or {}).get("name", "unknown area")
    zone = (result["location"].get("zone") or {}).get("name", "unknown zone")
    terrain = result["geometry"].get("terrain_height")
    surface = result["placement"]["selected_surface"]
    words = [f"{map_name} (map {query['map_id']}), {zone} / {area}, at X={query['x']:.3f}, Y={query['y']:.3f}."]
    words.append("Terrain height unavailable." if terrain is None else f"Terrain Z={terrain:.3f}.")
    if surface:
        words.append(f"Selected surface Z={surface['z']:.3f} from {surface['source']}.")
    else:
        words.append(f"Surface unresolved: {result['placement']['selection_reason']}.")
    indoor = result["location"]["indoors"]
    words.append("Indoor/outdoor state unknown." if indoor is None else "Indoors." if indoor else "Outdoors.")
    words.append(f"Liquid: {result['liquid']['status']}.")
    walkable = result["navigation"].get("walkable")
    words.append("Local navigation support unknown." if walkable is None else
                 "Ground navigation polygon supports this surface." if walkable else
                 "No matching ground navigation polygon found in the inspected tiles.")
    for label, key in (("creatures", "creatures"), ("GameObjects", "gameobjects")):
        collection = result["content"].get(key)
        if collection and collection.get("status") == "available":
            count = collection.get("returned", len(collection.get("items", [])))
            suffix = "+ (result capped)" if collection.get("truncated") else ""
            words.append(f"{count}{suffix} recorded nearby {label} within {query['radius_yards']:g} yards.")
        else:
            words.append(f"Nearby {label} unavailable.")
    structures = result["geometry"].get("nearby_structures", [])
    words.append(f"{len(structures)} nearby static collision model instances found.")
    return " ".join(words)
