"""Read-only cave reference and stock decoration measurements from WotLK assets.

Names suggest study topics; they never establish a visual style. Embedded WMO
placements and M2 header bounds are source measurements, not collision proof.
"""

import hashlib
import math
from pathlib import Path
import re
import statistics
import struct

from .library import atomic_json, stable_id


REFERENCE_CAVES = (
    "World/wmo/Dungeon/MD_Goldmine/MD_Goldmine_1Room.wmo",
    "World/wmo/Dungeon/MD_Goldmine/MD_Goldmine_variantA.wmo",
    "World/wmo/Dungeon/MD_CaveTunnels/MD_CaveTunnel01.wmo",
    "World/wmo/Dungeon/MD_CaveTunnels/MD_WarmCaveTunnel01.wmo",
    "World/wmo/Northrend/ND_IceCaves/ND_IceDen.wmo",
)
PALETTE_PATTERNS = {
    "mining_cart": r"mine.*cart|mining.*cart|minecar|gemminecar",
    "crate": r"crate|crates",
    "barrel": r"barrel",
    "mining_tool": r"pickaxe|miningpick|shovel|/pick/|ropecoil|wheelbarrow",
    "rock": r"(?:rock|boulder).*(?:small|0[1-3])",
    "light": r"lantern|torch|brazier|candle",
    "bones": r"bonepile|bones|skeleton",
    "camp": r"campfire|bedroll|sleepingbag|tent",
    "ritual": r"altar|ritual|pentagram|summoning|rune|crystal",
    "workbench": r"anvil|forge|workbench",
}
CURATED_STOCK_ASSETS = {
    "mining_cart": ["WORLD/GENERIC/PASSIVEDOODADS/MISC/MINECARS/CAVEMINECAR01.m2",
                    "World/AZEROTH/ELWYNN/PASSIVEDOODADS/MineCart/ElwynnMineCart.m2"],
    "crate": ["WORLD/GENERIC/HUMAN/PASSIVE DOODADS/CRATES/STORMWINDCRATE01.m2"],
    "barrel": ["WORLD/AZEROTH/WESTFALL/PASSIVEDOODADS/BARREL/WESTFALLBARREL01.m2"],
    "mining_tool": ["WORLD/AZEROTH/ELWYNN/PASSIVEDOODADS/PICK/PICK.m2",
                    "WORLD/AZEROTH/ELWYNN/PASSIVEDOODADS/SHOVEL/SHOVEL.m2",
                    "WORLD/GENERIC/HUMAN/PASSIVE DOODADS/ROPES/CAVEKOBOLDROPECOIL.m2"],
    "light": ["WORLD/GENERIC/HUMAN/PASSIVE DOODADS/LANTERNS/GENERALLANTERN02.m2",
              "WORLD/GENERIC/PASSIVEDOODADS/LIGHTS/Candle01.m2",
              "World/Generic/Orc/Passive Doodads/VOODOOSTUFF/SkullCandle01.m2"],
    "bones": ["WORLD/AZEROTH/WESTFALL/PASSIVEDOODADS/WESTFALLSKELETON/WESTFALLSKELETON.m2"],
    "camp": ["World/GENERIC/DARKIRONDWARF/PASSIVE DOODADS/Beds/DarkIronDwarfBed01.m2",
             "World/GENERIC/DARKIRONDWARF/PASSIVE DOODADS/Chairs/DarkIronChair01.m2",
             "World/AZEROTH/ELWYNN/PASSIVEDOODADS/CAMPFIRE/ElwynnCampfire.m2"],
    "ritual": ["World/KHAZMODAN/BLACKROCK/ACTIVEDOODADS/AltarRitual/BlackrockAltarRitual.m2",
               "World/GENERIC/HUMAN/PASSIVE DOODADS/Altars/Altar01.m2",
               "World/GENERIC/DARKIRONDWARF/Active Doodads/Runes/DarkIronDwarfRune_A.m2"],
    "workbench": ["World/KHAZMODAN/BLACKROCK/ACTIVEDOODADS/ANVIL/DarkIronAnvil.m2",
                  "World/KHAZMODAN/BLACKROCK/ACTIVEDOODADS/ANVIL/DarkIronForge.m2"],
    "rock": ["World/GENERIC/OwlBear/Rocks/OwlBearRock01.m2"],
}
REFERENCE_CATEGORIES = {
    "rocks": r"rock|boulder|rubble|stonepile",
    "lights": r"lantern|torch|brazier|candle|campfire",
    "clutter": r"crate|barrel|pick|shovel|rope|wheelbarrow|minecar|dredge|machine",
    "crates": r"crate",
    "bones": r"bone|skeleton|skull|corpse",
    "vegetation": r"plant|mushroom|bush|tree|puff|vine|grass",
    "crystals": r"crystal|icicle",
    "camp": r"tent|bed|chair|campfire|cook|table",
    "ritual": r"altar|ritual|rune|summon|pentagram",
}


def _chunks(data):
    offset = 0
    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError("truncated WMO chunk header")
        magic = data[offset:offset + 4][::-1].decode("ascii", "strict")
        size = struct.unpack_from("<I", data, offset + 4)[0]
        end = offset + 8 + size
        if end > len(data):
            raise ValueError(f"{magic} exceeds WMO source")
        yield magic, data[offset + 8:end]
        offset = end


def _strings(data):
    values, offset = {}, 0
    while offset < len(data):
        end = data.find(b"\0", offset)
        if end < 0:
            raise ValueError("unterminated WMO filename")
        if end > offset:
            values[offset] = data[offset:end].decode("ascii", "strict").replace("\\", "/")
        offset = end + 1
    return values


def _finite(values):
    if not all(math.isfinite(value) for value in values):
        raise ValueError("nonfinite source geometry")


def inspect_wmo(data, *, member_path, source=None):
    """Measure root MOHD bounds and MODS/MODN/MODD without importing geometry."""
    chunks = dict(_chunks(data))
    header = chunks.get("MOHD", b"")
    if len(header) < 64:
        raise ValueError("WMO root requires a complete 64-byte MOHD")
    textures, groups, portals, lights, names, doodads, sets = struct.unpack_from("<7I", header)
    minimum, maximum = list(struct.unpack_from("<3f", header, 36)), list(struct.unpack_from("<3f", header, 48))
    _finite(minimum + maximum)
    if any(lo > hi for lo, hi in zip(minimum, maximum)):
        raise ValueError("WMO bounds are inverted")
    names_by_offset = _strings(chunks.get("MODN", b""))
    definitions = chunks.get("MODD", b"")
    if len(definitions) % 40:
        raise ValueError("WMO MODD size must be divisible by 40")
    records = []
    for index, definition in enumerate(struct.iter_unpack("<I3f4ffI", definitions)):
        flags, *rest = definition
        name_offset, position, rotation, scale = flags & 0xFFFFFF, rest[:3], rest[3:7], rest[7]
        _finite(position + rotation + [scale])
        if scale <= 0:
            raise ValueError("embedded doodad scale must be positive")
        asset_path = names_by_offset.get(name_offset)
        if asset_path and asset_path.lower().endswith((".mdx", ".mdl")):
            asset_path = asset_path[:-4] + ".m2"
        records.append({"id": stable_id("wmo-doodad", [member_path.casefold(), index]), "index": index,
                        "asset_path": asset_path, "name_offset": name_offset, "flags": flags >> 24,
                        "position_wmo_local": position, "rotation_quaternion_xyzw": rotation,
                        "scale": scale, "color_argb": rest[8], "confidence": "measured_source",
                        "unknowns": [] if asset_path else ["MODN filename offset is unresolved"]})
    set_data, doodad_sets = chunks.get("MODS", b""), []
    if len(set_data) % 32:
        raise ValueError("WMO MODS size must be divisible by 32")
    for index, (name, start, count, _) in enumerate(struct.iter_unpack("<20sIII", set_data)):
        if start + count > len(records):
            raise ValueError("WMO doodad set exceeds MODD records")
        doodad_sets.append({"id": stable_id("wmo-set", [member_path.casefold(), index]), "index": index,
                            "name": name.split(b"\0", 1)[0].decode("ascii", "strict"),
                            "start_index": start, "count": count,
                            "doodad_ids": [record["id"] for record in records[start:start + count]]})
    evidence_id = stable_id("wmo-source", [member_path.casefold(), hashlib.sha256(data).hexdigest()])
    return {"schema_version": 1, "id": stable_id("cave-reference", member_path.casefold()),
            "asset_path": member_path, "source": source or {"member_sha256": hashlib.sha256(data).hexdigest()},
            "evidence_id": evidence_id, "confidence": "measured_source", "group_count": groups,
            "group_count_basis": "MOHD group count; neither room count nor walkable connected components",
            "bounds_wmo_local": {"minimum": minimum, "maximum": maximum},
            "dimensions_yards": [hi - lo for lo, hi in zip(minimum, maximum)],
            "root_counts": {"textures": textures, "groups": groups, "portals": portals, "lights": lights,
                            "doodad_names": names, "doodads": doodads, "doodad_sets": sets},
            "texture_names": list(_strings(chunks.get("MOTX", b"")).values()),
            "embedded_doodad_sets": doodad_sets, "embedded_doodads": records,
            "theme": {"value": None, "confidence": "unknown", "evidence_ids": []},
            "visual_observations": [], "unknowns": [
                "Root bounds include shell and ceiling; they do not measure usable floor area.",
                "Asset names and embedded decorations do not prove rendered appearance or gameplay purpose.",
                "Doodad set selection, lighting, collision and player traversal require independent validation."]}


def inspect_m2(data, *, member_path, source=None):
    """Read WotLK MD20 bounds and texture names; no guessed footprint/collision."""
    if len(data) < 240 or data[:4] != b"MD20" or struct.unpack_from("<I", data, 4)[0] != 264:
        raise ValueError("stock palette supports WotLK MD20 version 264")
    minimum, maximum = list(struct.unpack_from("<3f", data, 160)), list(struct.unpack_from("<3f", data, 172))
    collision_min = list(struct.unpack_from("<3f", data, 188))
    collision_max = list(struct.unpack_from("<3f", data, 200))
    _finite(minimum + maximum + collision_min + collision_max)
    if any(lo > hi for lo, hi in zip(minimum, maximum)):
        raise ValueError("M2 bounds are inverted")
    vertex_count, vertex_offset = struct.unpack_from("<2I", data, 60)
    if vertex_count > 1000000 or vertex_offset + vertex_count * 48 > len(data):
        raise ValueError("M2 static vertex array exceeds source")
    positions = [struct.unpack_from("<3f", data, vertex_offset + index * 48) for index in range(vertex_count)]
    for point in positions:
        _finite(point)
    static_bounds = {"minimum": [min(point[axis] for point in positions) for axis in range(3)],
                     "maximum": [max(point[axis] for point in positions) for axis in range(3)]} if positions else None
    count, offset = struct.unpack_from("<2I", data, 80)
    if count > 256 or offset + count * 16 > len(data):
        raise ValueError("M2 texture records exceed source")
    textures, unresolved = [], []
    for index in range(count):
        kind, _, length, name_offset = struct.unpack_from("<4I", data, offset + index * 16)
        if kind != 0:
            unresolved.append({"texture_index": index, "replaceable_type": kind})
        elif length:
            if name_offset + length > len(data):
                raise ValueError("M2 texture filename exceeds source")
            textures.append(data[name_offset:name_offset + length].split(b"\0", 1)[0].decode("ascii", "strict"))
    digest = hashlib.sha256(data).hexdigest()
    return {"id": stable_id("stock-asset", member_path.casefold()), "asset_path": member_path,
            "kind": "M2", "confidence": "measured_source", "source": source or {"member_sha256": digest},
            "evidence_id": stable_id("m2-source", [member_path.casefold(), digest]),
            "bounds_model_local": {"minimum": minimum, "maximum": maximum},
            "static_vertex_bounds_model_local": static_bounds, "static_vertex_count": vertex_count,
            "static_vertex_basis": ("source M2 vertex array, unanimated rest pose; "
                                    "unused SKIN vertices may enlarge envelope"),
            "dimensions_yards": [hi - lo for lo, hi in zip(minimum, maximum)],
            "collision_header_bounds": {"minimum": collision_min, "maximum": collision_max},
            "texture_names": textures, "replaceable_textures": unresolved,
            "footprint_basis": "static source vertex envelope when present; header fallback; not runtime collision",
            "visual_observations": [], "unknowns": [
                "Header bounds may differ from the static pose and animated geometry.",
                "Particles, animation and replaceable textures require renderer support.",
                "Appearance, faction identity and actual collision have not been verified by these measurements."]}


def build_cave_references(reader, *, members=REFERENCE_CAVES, output_path=None):
    references, missing = [], []
    for member in members:
        try:
            data, source = reader.read(member, max_bytes=64 * 1024 * 1024)
            references.append(inspect_wmo(data, member_path=member, source=source))
        except (OSError, ValueError, UnicodeError, struct.error) as exc:
            missing.append({"asset_path": member, "status": "unavailable", "reason": str(exc)})
    report = {"schema_version": 1, "kind": "cave-reference-library", "references": references,
              "missing": missing, "reference_count": len(references), "publication_allowed": False,
              "visual_studies_complete": False}
    if output_path is not None:
        report["saved"] = atomic_json(output_path, report)
    return report


def archive_member_names(reader):
    """Read each selected archive's internal listfile with the same read-only API."""
    from .source_metrics import ClientAssetReader

    names, missing = {}, []
    for archive in reader.archive_paths:
        try:
            single = ClientAssetReader(reader.client_data_dir, archive_paths=[archive], stormlib_path=reader.dll_path)
            data, source = single.read("(listfile)", max_bytes=64 * 1024 * 1024)
            for member in data.decode("utf-8-sig", "strict").splitlines():
                member = member.strip().replace("\\", "/")
                if member:
                    names.setdefault(member.casefold(), member)
        except (OSError, ValueError, UnicodeError) as exc:
            missing.append({"archive_path": str(archive), "reason": str(exc)})
    return {"members": sorted(names.values(), key=str.casefold), "missing_listfiles": missing}


def build_stock_palette(reader, member_names, *, references=(), per_role=5, output_path=None):
    """Select names by topic then verify actual MPQ bytes; unresolved names never enter palette."""
    if type(per_role) is not int or not 1 <= per_role <= 30:
        raise ValueError("palette per-role budget must be an integer from 1 through 30")
    embedded = {row["asset_path"].casefold(): row["asset_path"] for reference in references
                for row in reference.get("embedded_doodads", []) if row.get("asset_path")}
    names = {name.replace("\\", "/").casefold(): name.replace("\\", "/") for name in member_names}
    names.update(embedded)
    roles, records, missing = {}, {}, []
    for role, expression in PALETTE_PATTERNS.items():
        candidates = [name for name in names.values() if name.casefold().endswith(".m2")
                      and name.casefold().startswith("world/") and re.search(expression, name, re.I)]
        candidates.sort(key=lambda name: (name.casefold() not in embedded,
                        "/generic/" not in name.casefold(), len(name), name.casefold()))
        selected = []
        for member in candidates:
            if len(selected) >= per_role:
                break
            try:
                key = member.casefold()
                if key not in records:
                    data, source = reader.read(member, max_bytes=16 * 1024 * 1024)
                    records[key] = inspect_m2(data, member_path=member, source=source)
                selected.append(records[key]["id"])
            except (OSError, ValueError, UnicodeError, struct.error) as exc:
                missing.append({"asset_path": member, "role": role, "reason": str(exc)})
        roles[role] = selected
    report = {"schema_version": 1, "kind": "verified-stock-cave-palette", "roles": roles,
              "assets": list(records.values()), "missing": missing, "publication_allowed": False,
              "selection_basis": "name suggests topic; actual source bytes and dimensions are verified",
              "unknowns": ["Selection topics are design suggestions, not measured appearance or lore identity."]}
    if output_path is not None:
        report["saved"] = atomic_json(output_path, report)
    return report


def curated_palette(reader, *, selections=CURATED_STOCK_ASSETS, output_path=None):
    """Resolve an explicit authored palette; unsupported names are reported, never invented."""
    assets, roles, missing = {}, {}, []
    for role, members in selections.items():
        roles[role] = []
        for member in members:
            try:
                key = member.casefold()
                if key not in assets:
                    data, source = reader.read(member, max_bytes=16 * 1024 * 1024)
                    assets[key] = inspect_m2(data, member_path=member, source=source)
                roles[role].append(assets[key]["id"])
            except (OSError, ValueError, UnicodeError, struct.error) as exc:
                missing.append({"asset_path": member, "role": role, "reason": str(exc)})
    result = {"schema_version": 1, "kind": "verified-stock-cave-palette", "roles": roles,
              "assets": list(assets.values()), "missing": missing, "publication_allowed": False,
              "selection_basis": "curated design topics; measured asset existence and M2 header dimensions",
              "unknowns": ["Theme and visual suitability remain artist interpretations requiring captured review."]}
    if output_path is not None:
        result["saved"] = atomic_json(output_path, result)
    return result


def _spacing(records):
    distances = [min(math.dist(row["position_wmo_local"][:2], other["position_wmo_local"][:2])
                     for other in records if other["id"] != row["id"]) for row in records] if len(records) > 1 else []
    return {"count": len(distances), "minimum_yards": min(distances) if distances else None,
            "mean_yards": statistics.mean(distances) if distances else None,
            "maximum_yards": max(distances) if distances else None,
            "standard_deviation_yards": statistics.pstdev(distances) if distances else None,
            "basis": "nearest embedded doodad origins in WMO local horizontal plane; not mesh edge clearance"}


def _rotation_summary(records):
    yaws = []
    for row in records:
        x, y, z, w = row["rotation_quaternion_xyzw"]
        magnitude = math.sqrt(x * x + y * y + z * z + w * w)
        if magnitude < 1e-8:
            continue
        x, y, z, w = [value / magnitude for value in (x, y, z, w)]
        yaws.append(math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))))
    histogram = {str(start): sum(start <= angle % 360 < start + 45 for angle in yaws) for start in range(0, 360, 45)}
    return {"count": len(yaws), "yaw_45_degree_bins": histogram,
            "unique_rounded_yaws": len({round(angle, 1) for angle in yaws}),
            "basis": "derived from measured normalized MODD quaternion; local Z yaw, not converted ADT rotation"}


def reference_patterns(references, *, geometry_reports=None, capture_reviews=None, output_path=None):
    """Summarize source placement patterns, with visual judgments kept separately traceable."""
    references = references.get("references", []) if isinstance(references, dict) else references
    geometry_reports, capture_reviews = geometry_reports or {}, capture_reviews or {}
    result = {"schema_version": 1, "kind": "cave-reference-patterns", "references": [],
              "publication_allowed": False, "category_basis": "filename topic classification of measured MODD records",
              "limits": ["Categories can overlap and do not classify built-in WMO shapes or database spawns.",
                         "No embedded record in a category does not establish absence in the rendered cave.",
                         "MODD inventory spans all sets; source set selection must be retained in comparisons.",
                         "MOLT count is source metadata, not a measurement of visible lit fixtures."]}
    for reference in references:
        records = reference["embedded_doodads"]
        categories = {}
        for category, expression in REFERENCE_CATEGORIES.items():
            rows = [row for row in records if row.get("asset_path") and re.search(
                expression, row["asset_path"].replace("\\", "/").split("/")[-1], re.I)]
            categories[category] = {"embedded_record_count": len(rows),
                "unique_asset_paths": sorted({row["asset_path"] for row in rows}),
                "evidence_ids": [reference["evidence_id"]] + [row["id"] for row in rows],
                "inventory_status": "measured_embedded_records" if rows else "not_present_in_embedded_MODD",
                "visual_presence": "unmeasured", "confidence": "measured_source_inventory; category_by_name",
                "origin_spacing": _spacing(rows), "rotations": _rotation_summary(rows)}
        measured = geometry_reports.get(reference["asset_path"], geometry_reports.get(reference["id"]))
        reviews = capture_reviews.get(reference["asset_path"], capture_reviews.get(reference["id"], []))
        for review in reviews:
            if review.get("basis") != "direct_render_inspection" or not review.get("capture_evidence_ids"):
                raise ValueError("reference visual interpretation requires direct captured render evidence")
        empty_space = {"area_yards2": None, "confidence": "unknown", "evidence_ids": [],
                       "unknowns": ["usable empty floor is not the WMO root bounding rectangle",
                                    "embedded source clutter and runtime occupants require "
                                    "separate clearance analysis"]}
        entrance = {"confidence": "unknown", "evidence_ids": [], "interpretation": None}
        if measured:
            summary = measured.get("summary", {})
            empty_space["source_floor_summary"] = {key: value for key, value in summary.items()
                if not isinstance(value, list) or len(value) < 15}
            empty_space["source_floor_triangle_area_yards2"] = sum(
                face["area_yards2"] for group in measured["groups"] for face in group["triangles"]
                if face["category"] == "floor_candidate")
            empty_space["floor_area_basis"] = "sum of source floor-candidate surface triangles; includes slope/layers"
            empty_space["confidence"] = "measured_source_floor; usable_empty_area_unknown"
            empty_space["evidence_ids"] = [measured["id"]]
            entrance = {"confidence": "measured_portal_candidates; visual_sequence_uninterpreted",
                        "evidence_ids": [measured["id"]],
                        "portal_candidates": [{key: value for key, value in candidate.items()
                            if key in ("id", "position_server", "groups", "confidence", "evidence_ids")}
                            for candidate in measured.get("entrance_candidates", [])], "interpretation": None}
        focal_structure = {"interpretation": None, "confidence": "unknown", "evidence_ids": []}
        for review in reviews:
            if review.get("focal_structure"):
                focal_structure = {"interpretation": review["focal_structure"], "confidence": "artist_judgment",
                                   "evidence_ids": review["capture_evidence_ids"]}
        floor_area = empty_space.get("source_floor_triangle_area_yards2")
        inventory_density = {"value_per_1000_source_floor_yards2": len(records) * 1000 / floor_area
                             if floor_area else None,
                             "confidence": "measured_source_inventory_ratio" if floor_area else "unknown",
                             "evidence_ids": [reference["evidence_id"]] + ([measured["id"]] if measured else []),
                             "basis": ("all MODD sets / summed sloped floor triangles; "
                                       "not visible or usable-floor density")}
        result["references"].append({"reference_id": reference["id"], "asset_path": reference["asset_path"],
            "source_evidence_id": reference["evidence_id"], "source_sha256": reference["source"]["member_sha256"],
            "dimensions_yards": reference["dimensions_yards"], "groups_not_rooms": reference["group_count"],
            "embedded_doodad_record_count": len(records), "embedded_sets": reference["embedded_doodad_sets"],
            "overall_origin_spacing": _spacing(records), "overall_rotations": _rotation_summary(records),
            "categories": categories, "empty_space": empty_space, "entrance": entrance,
            "focal_structure": focal_structure, "inventory_density": inventory_density,
            "visual_reviews": reviews,
            "visual_study_status": "captured_review" if reviews else "pending_capture_review"})
    if output_path is not None:
        result["saved"] = atomic_json(output_path, result)
    return result
