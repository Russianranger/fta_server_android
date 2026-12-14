"""Read-only measurements of monolithic WotLK v18 ADTs and their MPQ sources.

Measurements are observations, not screenshots, collision geometry, or evidence
of runtime traversal. An absent/corrupt measurement is never substituted by zero.
"""

import ctypes
import hashlib
import json
import math
import os
import statistics
import struct
import tempfile
from collections import Counter
from pathlib import Path

from .coordinates import CHUNK_SIZE, UNIT_SIZE, coordinate_manifest, mcnk_vertex_to_server, noggit_to_server

SCHEMA_VERSION = 1
MAX_ADT_BYTES = 64 * 1024 * 1024
DEFAULT_STORMLIB = Path("G:/WoW Stuff/Tools-master/WDBXEditor/x64/StormLib.dll")
_REPOSITORY = next((parent for parent in Path(__file__).resolve().parents
                    if (parent / "AGENTS.md").is_file() and (parent / "src/server").is_dir()),
                   Path("C:/AzerothCore/Burning_ Legacy_Server/AzerothCore-wotlk-with-NPCBots"))
_CLIENT = Path("G:/WoW Stuff/ChromieCraft_3.3.5a")
_IMPLEMENTATION_HASH = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
_COORDINATES_HASH = hashlib.sha256(Path(__file__).with_name("coordinates.py").read_bytes()).hexdigest()


def _digest(value):
    if not isinstance(value, bytes):
        value = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def _bounds(value):
    if value is None:
        return None
    result = {key: value[key] for key in ("min_x", "max_x", "min_y", "max_y")}
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in result.values()):
        raise ValueError("bounds must contain finite numeric limits")
    if result["min_x"] >= result["max_x"] or result["min_y"] >= result["max_y"]:
        raise ValueError("bounds must have positive area")
    return result


def _inside(point, bounds):
    return bounds is None or (bounds["min_x"] <= point[0] < bounds["max_x"]
                              and bounds["min_y"] <= point[1] < bounds["max_y"])


def _intersection_area(bounds, chunk_bounds):
    if bounds is None:
        return CHUNK_SIZE * CHUNK_SIZE
    return max(0, min(bounds["max_x"], chunk_bounds["max_x"]) - max(bounds["min_x"], chunk_bounds["min_x"])) * max(
        0, min(bounds["max_y"], chunk_bounds["max_y"]) - max(bounds["min_y"], chunk_bounds["min_y"]))


def _chunks(data, start=0, end=None):
    end = len(data) if end is None else end
    position = start
    while position < end:
        if position + 8 > end:
            raise ValueError(f"truncated chunk header at {position}")
        magic = data[position:position + 4][::-1].decode("ascii", "strict")
        size = struct.unpack_from("<I", data, position + 4)[0]
        finish = position + 8 + size
        if finish > end:
            raise ValueError(f"{magic} chunk exceeds container at {position}")
        yield magic, position, data[position + 8:finish]
        position = finish


def _subchunk(payload, offset, expected):
    if offset == 0:
        return None
    # MCNK offsets include its eight-byte chunk header.
    offset -= 8
    if offset < 128 or offset + 8 > len(payload):
        raise ValueError(f"invalid {expected} offset")
    magic = payload[offset:offset + 4][::-1].decode("ascii", "strict")
    size = struct.unpack_from("<I", payload, offset + 4)[0]
    if magic != expected or offset + 8 + size > len(payload):
        raise ValueError(f"invalid {expected} subchunk")
    return payload[offset + 8:offset + 8 + size]


def _strings(data):
    result = {}
    offset = 0
    while offset < len(data):
        end = data.find(b"\0", offset)
        if end == -1:
            raise ValueError("unterminated asset string")
        result[offset] = data[offset:end].decode("utf-8", "strict").replace("\\", "/")
        offset = end + 1
    return result


def _names(chunks, strings_name, offsets_name, unknowns):
    if strings_name not in chunks or offsets_name not in chunks:
        unknowns.append(f"{strings_name}/{offsets_name} asset name table missing")
        return []
    try:
        strings = _strings(chunks[strings_name][1])
        offsets = chunks[offsets_name][1]
        if len(offsets) % 4:
            raise ValueError("offset table size is not divisible by four")
        return [strings.get(offset) for offset, in struct.iter_unpack("<I", offsets)]
    except (ValueError, UnicodeError) as exc:
        unknowns.append(f"{strings_name}/{offsets_name}: {exc}")
        return []


def _decode_alpha(data, big_alpha, compressed, fix_edge):
    if compressed:
        output = bytearray()
        position = 0
        while len(output) < 4096:
            if position >= len(data):
                raise ValueError("truncated compressed alpha map")
            token = data[position]
            position += 1
            count = token & 127
            if count == 0 or len(output) + count > 4096:
                raise ValueError("invalid compressed alpha run")
            if token & 128:
                if position >= len(data):
                    raise ValueError("truncated compressed alpha fill")
                output.extend([data[position]] * count)
                position += 1
            else:
                if position + count > len(data):
                    raise ValueError("truncated compressed alpha literals")
                output.extend(data[position:position + count])
                position += count
    elif big_alpha:
        if len(data) != 4096:
            raise ValueError("eight-bit alpha map must contain 4096 bytes")
        output = bytearray(data)
    else:
        if len(data) != 2048:
            raise ValueError("four-bit alpha map must contain 2048 bytes")
        output = bytearray(v for byte in data for v in ((byte & 15) * 17, (byte >> 4) * 17))
    if fix_edge:
        for row in range(64):
            output[row * 64 + 63] = output[row * 64 + 62]
        output[63 * 64:] = output[62 * 64:63 * 64]
    return output


def _texture_metrics(payload, palette, position, flags, layer_count, bounds, big_alpha, geometry, unknowns):
    records = []
    try:
        layers_data = _subchunk(payload, struct.unpack_from("<I", payload, 28)[0], "MCLY")
        if layers_data is None or len(layers_data) != layer_count * 16 or not 1 <= layer_count <= 4:
            raise ValueError("MCLY missing or layer count invalid")
        layers = list(struct.iter_unpack("<4I", layers_data))
        for index, (texture_id, layer_flags, alpha_offset, effect_id) in enumerate(layers):
            records.append({"layer_index": index, "texture_index": texture_id,
                            "asset_path": palette[texture_id] if texture_id < len(palette) else None,
                            "flags": layer_flags, "alpha_offset": alpha_offset, "ground_effect_id": effect_id})
        if any(record["asset_path"] is None for record in records):
            raise ValueError("MCLY references an unresolved MTEX texture")
        if layer_count > 1 and big_alpha is None:
            raise ValueError("WDT MPHD big-alpha mode unknown; texture coverage withheld")
        alphamaps = []
        if layer_count > 1:
            raw = _subchunk(payload, struct.unpack_from("<I", payload, 36)[0], "MCAL")
            if raw is None:
                raise ValueError("MCAL missing")
            for index, (_, layer_flags, offset, _) in enumerate(layers[1:], 1):
                if not layer_flags & 0x100:
                    raise ValueError("non-base layer lacks use-alpha flag")
                end = layers[index + 1][2] if index + 1 < layer_count else len(raw)
                if not 0 <= offset < end <= len(raw):
                    raise ValueError("MCAL layer offsets invalid")
                alphamaps.append(_decode_alpha(raw[offset:end], big_alpha, bool(layer_flags & 0x200),
                                               not big_alpha and not flags & 0x8000))
        totals = [0.0] * layer_count
        atlas = [[] for _ in layers] if geometry else None
        count = 0
        for pixel in range(4096):
            row, column = divmod(pixel, 64)
            point = (position[0] - (row + 0.5) * CHUNK_SIZE / 64,
                     position[1] - (column + 0.5) * CHUNK_SIZE / 64)
            alpha = [amap[pixel] / 255.0 for amap in alphamaps]
            if big_alpha:
                if sum(alpha) > 1.0 + 1e-12:
                    raise ValueError("big-alpha layer weights exceed one; coverage withheld")
                weights = [max(0.0, 1.0 - sum(alpha))] + alpha
            else:
                # Old-client layer alphas blend successively over the preceding layers.
                weights = [1.0]
                for amount in alpha:
                    weights = [value * (1.0 - amount) for value in weights] + [amount]
            if atlas is not None:
                for layer, value in zip(atlas, weights):
                    layer.append(round(value, 6))
            if _inside(point, bounds):
                count += 1
                for index, weight in enumerate(weights):
                    totals[index] += weight
        for index, record in enumerate(records):
            record["coverage_fraction"] = totals[index] / count if count else None
        result = {"status": "measured" if count else "no_samples_in_bounds", "layers": records,
                  "sample_count": count, "sample_area_yards2": count * (CHUNK_SIZE / 64) ** 2,
                  "blend_model": "big_alpha_linear" if big_alpha else "small_alpha_sequential",
                  "representation": "diagnostic layer weights; lighting, texture scale and shader effects excluded"}
        if geometry:
            result["weights"] = atlas
            result["atlas"] = {"width": 64, "height": 64, "row_axis": "decreasing server x",
                               "column_axis": "decreasing server y", "sampling": "texel centers"}
        return result
    except (ValueError, UnicodeError, struct.error) as exc:
        unknowns.append(f"texture coverage: {exc}")
        return {"status": "unknown", "layers": records, "sample_count": 0, "sample_area_yards2": None}


def _mesh(position, heights, holes):
    vertices = []
    outer = []
    inner = []
    index = 0
    for row in range(9):
        outer.append(list(range(index, index + 9)))
        for column in range(9):
            vertices.append(mcnk_vertex_to_server(position, row, column, heights[index]))
            index += 1
        if row < 8:
            inner.append(list(range(index, index + 8)))
            for column in range(8):
                vertices.append(mcnk_vertex_to_server(position, row + 0.5, column + 0.5, heights[index]))
                index += 1
    triangles = []
    for row in range(8):
        for column in range(8):
            if holes & (1 << ((row // 2) * 4 + column // 2)):
                continue
            a, b = outer[row][column:column + 2]
            d, c = outer[row + 1][column:column + 2]
            center = inner[row][column]
            triangles.extend([(a, b, center), (b, c, center), (c, d, center), (d, a, center)])
    return vertices, triangles


def _triangle_slope(vertices, indices):
    a, b, c = (vertices[index] for index in indices)
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    normal = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    return math.degrees(math.atan2(math.hypot(normal[0], normal[1]), abs(normal[2])))


def _summary(values):
    if not values:
        return {"count": 0, "min": None, "max": None, "mean": None, "median": None, "stddev": None}
    return {"count": len(values), "min": min(values), "max": max(values), "mean": statistics.fmean(values),
            "median": statistics.median(values), "stddev": statistics.pstdev(values)}


def _nearest_distances(points):
    """Exact XY nearest neighbors using a balanced tree rather than quadratic scans."""
    def build(items, depth=0):
        if not items:
            return None
        axis = depth % 2
        items.sort(key=lambda item: item[1][axis])
        middle = len(items) // 2
        return items[middle], axis, build(items[:middle], depth + 1), build(items[middle + 1:], depth + 1)

    tree = build(list(enumerate(points)))
    output = []
    for index, point in enumerate(points):
        best = math.inf

        def visit(node):
            nonlocal best
            if node is None or best == 0:
                return
            (other_index, other), axis, left, right = node
            if index != other_index:
                best = min(best, math.hypot(point[0] - other[0], point[1] - other[1]))
            delta = point[axis] - other[axis]
            near, far = (left, right) if delta < 0 else (right, left)
            visit(near)
            if abs(delta) < best:
                visit(far)

        visit(tree)
        if math.isfinite(best):
            output.append(best)
    return output


def _placements(chunks, kind, names, bounds, source_id, unknowns):
    chunk = chunks.get(kind)
    if chunk is None:
        unknowns.append(f"{kind} placement chunk missing; absence of assets is unconfirmed")
        return [], False
    size = 36 if kind == "MDDF" else 64
    offset, data = chunk
    complete = not len(data) % size
    if not complete:
        unknowns.append(f"{kind} has a truncated placement record")
    records = []
    for index in range(len(data) // size):
        record_offset = index * size
        name_id, unique_id, *floats = struct.unpack_from("<2I6f", data, record_offset)
        raw_position, rotation = floats[:3], floats[3:]
        if not all(math.isfinite(value) for value in floats):
            complete = False
            unknowns.append(f"{kind} record {index} contains non-finite position or rotation")
            continue
        server_position = noggit_to_server(*raw_position)
        if not _inside(server_position, bounds):
            continue
        scale_raw, flags = struct.unpack_from("<2H", data, record_offset + 32) if kind == "MDDF" else (None, None)
        record = {"id": f"{source_id}:{kind}:{index}", "kind": "M2" if kind == "MDDF" else "WMO",
                  "byte_offset": offset + 8 + record_offset, "unique_id": unique_id, "name_index": name_id,
                  "asset_path": names[name_id] if name_id < len(names) else None,
                  "position": {"server": list(server_position), "noggit": raw_position},
                  "rotation": {"adt_euler_degrees": rotation, "frame": "ADT/Noggit; preserved without axis conversion"},
                  "scale": scale_raw / 1024.0 if kind == "MDDF" else 1.0,
                  "scale_raw": scale_raw, "flags": flags}
        if kind == "MODF":
            extents = struct.unpack_from("<6f", data, record_offset + 32)
            flags, doodad_set, name_set, raw_scale = struct.unpack_from("<4H", data, record_offset + 56)
            record.update({"flags": flags, "doodad_set": doodad_set, "name_set": name_set,
                           "scale_raw": raw_scale, "bounds_noggit": list(extents),
                           "scale_note": "WotLK vmap extractor uses WMO scale 1; raw trailing field preserved"})
            if not all(math.isfinite(value) for value in extents):
                record["bounds_noggit"] = None
                unknowns.append(f"MODF record {index} contains non-finite bounds")
            if flags & 4:
                record["scale"] = None
                unknowns.append(f"MODF record {index} requests an unsupported scaled-WMO format")
        if flags & (0x40 | 0x80) or record["asset_path"] is None:
            record["asset_path"] = None
            unknowns.append(f"{kind} record {index} asset name unresolved or newer file-data-ID flags unsupported")
        records.append(record)
    return records, complete


def analyze_adt(data, *, source=None, bounds=None, big_alpha=None, include_geometry=False):
    """Measure immutable ADT bytes; optional meshes/alpha atlases support diagnostics.

    Bounds are canonical server XY limits. Slopes select triangle centroids;
    elevation selects measured vertices, texture coverage selects texel centers.
    Selection is explicit and does not pretend to be polygon-clipped geometry.
    """
    if not isinstance(data, bytes) or len(data) > MAX_ADT_BYTES:
        raise ValueError("ADT input must be bytes no larger than 64 MiB")
    if big_alpha is not None and type(big_alpha) is not bool:
        raise ValueError("big_alpha must be a boolean or None")
    bounds = _bounds(bounds)
    sha256 = _digest(data)
    source_id = "adt:" + sha256
    unknowns = []
    chunks = {}
    terrain_chunks = []
    try:
        for magic, offset, payload in _chunks(data):
            if magic == "MCNK":
                terrain_chunks.append((offset, payload))
            elif magic in chunks:
                unknowns.append(f"duplicate root {magic} chunk; first chunk retained")
            else:
                chunks[magic] = offset, payload
    except (ValueError, UnicodeError) as exc:
        unknowns.append(f"root chunks: {exc}")
    version = struct.unpack("<I", chunks["MVER"][1])[0] if "MVER" in chunks and len(chunks["MVER"][1]) == 4 else None
    if version != 18:
        raise ValueError("only monolithic WotLK-compatible ADT MVER 18 is supported")
    palette = []
    try:
        if "MTEX" not in chunks:
            raise ValueError("MTEX missing")
        palette = list(_strings(chunks["MTEX"][1]).values())
    except (ValueError, UnicodeError) as exc:
        unknowns.append(f"texture palette: {exc}")
    m2_names = _names(chunks, "MMDX", "MMID", unknowns)
    wmo_names = _names(chunks, "MWMO", "MWID", unknowns)
    measured_chunks = []
    elevations = []
    slopes = []
    full_bounds = None
    relevant_area = 0.0
    covered_area = 0.0
    hole_area = 0.0
    texture_areas = Counter()
    texture_measured_area = 0.0
    seen = set()
    for offset, payload in terrain_chunks:
        chunk_unknowns = []
        if len(payload) < 128:
            unknowns.append(f"MCNK at {offset} header truncated")
            continue
        flags, index_x, index_y, layer_count = struct.unpack_from("<4I", payload)
        if index_x >= 16 or index_y >= 16 or (index_x, index_y) in seen:
            unknowns.append(f"MCNK at {offset} invalid or duplicate grid index")
            continue
        seen.add((index_x, index_y))
        position = struct.unpack_from("<3f", payload, 104)
        if not all(math.isfinite(value) for value in position):
            unknowns.append(f"MCNK {index_x},{index_y} has a non-finite origin")
            continue
        chunk_bounds = {"min_x": position[0] - CHUNK_SIZE, "max_x": position[0],
                        "min_y": position[1] - CHUNK_SIZE, "max_y": position[1]}
        if full_bounds is None:
            full_bounds = dict(chunk_bounds)
        else:
            for key in ("min_x", "min_y"):
                full_bounds[key] = min(full_bounds[key], chunk_bounds[key])
            for key in ("max_x", "max_y"):
                full_bounds[key] = max(full_bounds[key], chunk_bounds[key])
        selected_area = _intersection_area(bounds, chunk_bounds)
        if not selected_area:
            continue
        relevant_area += selected_area
        chunk_id = f"{source_id}:MCNK:{index_x}:{index_y}"
        record = {"id": chunk_id, "byte_offset": offset, "index": [index_x, index_y], "flags": flags,
                  "origin_server": list(position), "bounds": chunk_bounds,
                  "area_id": struct.unpack_from("<I", payload, 52)[0],
                  "unknowns": chunk_unknowns}
        holes = struct.unpack_from("<H", payload, 60)[0]
        record["hole_mask"] = holes
        try:
            raw = _subchunk(payload, struct.unpack_from("<I", payload, 20)[0], "MCVT")
            if raw is None or len(raw) != 145 * 4:
                raise ValueError("MCVT missing or does not contain 145 heights")
            heights = struct.unpack("<145f", raw)
            if not all(math.isfinite(height) for height in heights):
                raise ValueError("MCVT contains non-finite heights")
            vertices, triangles = _mesh(position, heights, holes)
            chunk_elevations = [vertex[2] for vertex in vertices if _inside(vertex, bounds)]
            chunk_slopes = []
            for triangle in triangles:
                centroid = [sum(vertices[index][axis] for index in triangle) / 3.0 for axis in range(2)]
                if _inside(centroid, bounds):
                    chunk_slopes.append(_triangle_slope(vertices, triangle))
            elevations.extend(chunk_elevations)
            slopes.extend(chunk_slopes)
            selected_hole_area = 0.0
            for row in range(4):
                for column in range(4):
                    if holes & (1 << (row * 4 + column)):
                        hb = {"max_x": position[0] - row * 2 * UNIT_SIZE,
                              "min_x": position[0] - (row + 1) * 2 * UNIT_SIZE,
                              "max_y": position[1] - column * 2 * UNIT_SIZE,
                              "min_y": position[1] - (column + 1) * 2 * UNIT_SIZE}
                        if bounds is None:
                            selected_hole_area += (2 * UNIT_SIZE) ** 2
                        else:
                            selected_hole_area += _intersection_area(bounds, hb)
            hole_area += selected_hole_area
            covered_area += selected_area - selected_hole_area
            record["terrain"] = {"status": "measured", "elevation_yards": _summary(chunk_elevations),
                                 "slope_degrees": _summary(chunk_slopes), "hole_area_yards2": selected_hole_area}
            if include_geometry:
                record["mesh"] = {"vertices": [list(v) for v in vertices], "triangles": [list(t) for t in triangles],
                                  "frame": "server_xyz_yards", "selection": "whole intersecting chunk; holes excluded"}
        except (ValueError, UnicodeError, struct.error) as exc:
            record["terrain"] = {"status": "unknown"}
            chunk_unknowns.append(f"terrain: {exc}")
        record["textures"] = _texture_metrics(payload, palette, position, flags, layer_count, bounds,
                                                big_alpha, include_geometry, chunk_unknowns)
        if record["textures"]["status"] == "measured":
            area = record["textures"]["sample_area_yards2"]
            texture_measured_area += area
            for layer in record["textures"]["layers"]:
                texture_areas[layer["asset_path"]] += layer["coverage_fraction"] * area
        measured_chunks.append(record)
    if len(seen) != 256:
        unknowns.append(f"ADT contains {len(seen)} unique MCNK chunks of 256; terrain gaps are unknown")
    placements_m2, m2_complete = _placements(chunks, "MDDF", m2_names, bounds, source_id, unknowns)
    placements_wmo, wmo_complete = _placements(chunks, "MODF", wmo_names, bounds, source_id, unknowns)
    placements = placements_m2 + placements_wmo
    spatial_bounds = bounds or full_bounds
    area = ((spatial_bounds["max_x"] - spatial_bounds["min_x"]) *
            (spatial_bounds["max_y"] - spatial_bounds["min_y"])) if spatial_bounds else None
    if bounds is not None and area and relevant_area + 0.01 < area:
        unknowns.append(f"requested bounds extend beyond observed ADT chunks: "
                        f"{area - relevant_area:.3f} square yards unobserved")
    unique_positions = {}
    for placement in placements:
        unique_positions.setdefault((placement["kind"], placement["unique_id"]), placement)
    positions = [record["position"]["server"] for record in unique_positions.values()]
    nearest = _nearest_distances(positions)
    placement_summary = {
        "M2_count": len(placements_m2) if m2_complete else None,
        "WMO_count": len(placements_wmo) if wmo_complete else None,
        "observed_M2_count": len(placements_m2), "observed_WMO_count": len(placements_wmo),
        "unique_placement_count": len(unique_positions), "area_yards2": area,
        "density_per_10000_yards2": (len(unique_positions) / area * 10000
                                    if area and m2_complete and wmo_complete else None),
        "nearest_neighbor_xy_yards": _summary(nearest),
        "asset_counts": dict(Counter(record["asset_path"] for record in unique_positions.values()
                                     if record["asset_path"])),
        "selection": "placement origins inside half-open server bounds; WMO extents and embedded doodads excluded",
    }
    for chunk in measured_chunks:
        unknowns.extend(f"{chunk['id']}: {value}" for value in chunk["unknowns"])
    source_record = dict(source or {})
    source_record.update({"id": source_id, "sha256": sha256, "size_bytes": len(data), "mver": version})
    return {"schema_version": SCHEMA_VERSION, "status": "measured" if elevations or placements else "unknown",
        "report_id": "source-study:" + _digest(
        {"source": source_record, "bounds": bounds, "big_alpha": big_alpha, "include_geometry": include_geometry})[:32],
        "source": source_record, "coordinate_system": coordinate_manifest(), "bounds": spatial_bounds,
        "big_alpha": big_alpha, "include_geometry": include_geometry,
        "terrain": {"elevation_yards": _summary(elevations), "slope_degrees": _summary(slopes),
                    "roughness_height_stddev_yards": statistics.pstdev(elevations) if elevations else None,
                    "roughness_note": "height variation; includes regional relief and is not detrended micro-roughness",
                    "observed_chunk_count": len(measured_chunks), "requested_area_yards2": area,
                    "observed_chunk_area_yards2": relevant_area, "measured_surface_area_yards2": covered_area,
                    "hole_area_yards2": hole_area,
                    "sampling": ("elevations at MCVT vertices; slopes at retained triangle centroids; "
                                 "holes are excluded from slopes")},
        "textures": {"palette": palette, "measured_sample_area_yards2": texture_measured_area,
                     "coverage": [{"asset_path": path, "weighted_area_yards2": amount,
                                   "fraction_of_measured_area": (amount / texture_measured_area
                                                                 if texture_measured_area else None)}
                                  for path, amount in sorted(texture_areas.items())]},
        "placement_summary": placement_summary, "placements": placements, "chunks": measured_chunks,
        "unknowns": sorted(set(unknowns)),
        "limitations": ["Diagnostic measurements are not authoritative collision geometry or rendered appearance.",
                        ("MVER 18 alone cannot distinguish Classic/TBC/WotLK; "
                         "caller must establish source client provenance."),
                        ("Water, lighting, shader flags, texture UV animation, embedded WMO doodads "
                         "and ground-effect instances are unmeasured."),
                        "Texture metrics measure alpha contribution, not visual color, quality or biome suitability."]}


def _safe_cache(cache_dir, protected_roots=()):
    cache = Path(cache_dir).resolve()
    for root in (_REPOSITORY, _CLIENT, *protected_roots):
        root = Path(root).resolve()
        if cache == root or root in cache.parents:
            raise ValueError("metrics cache must be outside source repository and client roots")
    return cache


def analyze_adt_file(path, *, bounds=None, big_alpha=None, include_geometry=False, cache_dir=None,
                     protected_roots=(), source=None):
    path = Path(path).resolve()
    before = path.stat()
    if before.st_size > MAX_ADT_BYTES:
        raise ValueError("ADT exceeds 64 MiB")
    data = path.read_bytes()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("ADT source changed while being read")
    source = {**(source or {}), "file_path": str(path), "file_mtime_ns": after.st_mtime_ns}
    return analyze_adt_cached(data, source=source, bounds=bounds, big_alpha=big_alpha,
                              include_geometry=include_geometry, cache_dir=cache_dir,
                              protected_roots=(*protected_roots, path.parent))


def analyze_adt_cached(data, *, source=None, bounds=None, big_alpha=None, include_geometry=False,
                       cache_dir=None, protected_roots=()):
    """Hash-keyed derived cache for MPQ bytes; source hashes and all parameters matter."""
    parameters = {"bounds": _bounds(bounds), "big_alpha": big_alpha, "include_geometry": include_geometry,
                  "source": source, "sha256": _digest(data), "implementation": _IMPLEMENTATION_HASH,
                  "coordinates": _COORDINATES_HASH}
    unchanged = (_digest(Path(__file__).read_bytes()) == _IMPLEMENTATION_HASH
                 and _digest(Path(__file__).with_name("coordinates.py").read_bytes()) == _COORDINATES_HASH)
    cache = _safe_cache(cache_dir, protected_roots) if cache_dir else None
    target = cache / (_digest(parameters) + ".json") if cache else None
    if unchanged and target and target.is_file():
        try:
            envelope = json.loads(target.read_text(encoding="utf-8"))
            if envelope.get("parameters") == parameters and envelope.get("value_sha256") == _digest(envelope["value"]):
                return envelope["value"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    report = analyze_adt(data, source=source, bounds=bounds, big_alpha=big_alpha, include_geometry=include_geometry)
    unchanged = (_digest(Path(__file__).read_bytes()) == _IMPLEMENTATION_HASH
                 and _digest(Path(__file__).with_name("coordinates.py").read_bytes()) == _COORDINATES_HASH)
    if unchanged and target:
        cache.mkdir(parents=True, exist_ok=True)
        envelope = {"parameters": parameters, "value_sha256": _digest(report), "value": report}
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=cache, delete=False, suffix=".tmp") as output:
            temporary = Path(output.name)
            json.dump(envelope, output, sort_keys=True, separators=(",", ":"), allow_nan=False)
        try:
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    return report


def wdt_alpha_mode(data):
    """Return measured MPHD big-alpha flag or None when the WDT is unrecognized."""
    try:
        chunks = {magic: payload for magic, _, payload in _chunks(data)}
        if chunks.get("MVER") != struct.pack("<I", 18) or len(chunks.get("MPHD", b"")) < 4:
            return None
        return bool(struct.unpack_from("<I", chunks["MPHD"])[0] & 4)
    except (ValueError, UnicodeError):
        return None


class ClientAssetReader:
    """StormLib MPQ reads with caller-specified precedence, highest first.

    No archive mutation or disk extraction API is exposed. Archive precedence
    must be supplied from the actual project configuration, never inferred from
    filenames. The member hash is the cache dependency; archive stat is provenance.
    """

    def __init__(self, client_data_dir, *, archive_paths, stormlib_path=DEFAULT_STORMLIB):
        self.client_data_dir = Path(client_data_dir).resolve()
        self.archive_paths = [Path(path).resolve() for path in archive_paths]
        if not self.archive_paths:
            raise ValueError("an explicit archive precedence list is required")
        if len(set(self.archive_paths)) != len(self.archive_paths):
            raise ValueError("archive precedence contains duplicates")
        for archive in self.archive_paths:
            if self.client_data_dir not in archive.parents or not archive.is_file():
                raise ValueError("every archive must be an existing file inside the selected client Data directory")
        if os.name != "nt":
            raise OSError("the installed StormLib adapter requires Windows")
        self.dll_path = Path(stormlib_path).resolve()
        self.dll = ctypes.WinDLL(str(self.dll_path), use_last_error=True)
        handle = ctypes.c_void_p
        uint = ctypes.c_uint32
        self.dll.SFileOpenArchive.argtypes = [ctypes.c_wchar_p, uint, uint, ctypes.POINTER(handle)]
        self.dll.SFileOpenArchive.restype = ctypes.c_bool
        self.dll.SFileCloseArchive.argtypes = [handle]
        self.dll.SFileCloseArchive.restype = ctypes.c_bool
        self.dll.SFileHasFile.argtypes = [handle, ctypes.c_char_p]
        self.dll.SFileHasFile.restype = ctypes.c_bool
        self.dll.SFileOpenFileEx.argtypes = [handle, ctypes.c_char_p, uint, ctypes.POINTER(handle)]
        self.dll.SFileOpenFileEx.restype = ctypes.c_bool
        self.dll.SFileCloseFile.argtypes = [handle]
        self.dll.SFileCloseFile.restype = ctypes.c_bool
        self.dll.SFileGetFileSize.argtypes = [handle, ctypes.POINTER(uint)]
        self.dll.SFileGetFileSize.restype = uint
        self.dll.SFileReadFile.argtypes = [handle, ctypes.c_void_p, uint, ctypes.POINTER(uint), ctypes.c_void_p]
        self.dll.SFileReadFile.restype = ctypes.c_bool

    def read(self, member, *, max_bytes=MAX_ADT_BYTES):
        member = member.replace("/", "\\")
        if (not member or "\0" in member or ":" in member or member.startswith("\\")
                or any(part in ("", ".", "..") for part in member.split("\\"))):
            raise ValueError("member must be a relative MPQ path without traversal")
        encoded = member.encode("ascii", "strict")
        for priority, path in enumerate(self.archive_paths):
            before = path.stat()
            archive = ctypes.c_void_p()
            if not self.dll.SFileOpenArchive(str(path), 0, 0x100, ctypes.byref(archive)):
                raise OSError(ctypes.get_last_error(), f"cannot open MPQ read-only: {path}")
            try:
                if not self.dll.SFileHasFile(archive, encoded):
                    continue
                file = ctypes.c_void_p()
                if not self.dll.SFileOpenFileEx(archive, encoded, 0, ctypes.byref(file)):
                    raise OSError(ctypes.get_last_error(), f"cannot open member: {member}")
                try:
                    high = ctypes.c_uint32()
                    low = self.dll.SFileGetFileSize(file, ctypes.byref(high))
                    size = (high.value << 32) | low
                    if low == 0xFFFFFFFF or size > max_bytes:
                        raise ValueError("MPQ member size unavailable or exceeds measurement limit")
                    buffer = ctypes.create_string_buffer(size)
                    count = ctypes.c_uint32()
                    if size and (not self.dll.SFileReadFile(file, buffer, size, ctypes.byref(count), None)
                                 or count.value != size):
                        raise OSError(ctypes.get_last_error(), "MPQ member read incomplete")
                    data = buffer.raw[:size]
                finally:
                    self.dll.SFileCloseFile(file)
            finally:
                self.dll.SFileCloseArchive(archive)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError("MPQ source changed while being read")
            return data, {"archive_path": str(path), "member_path": member.replace("\\", "/"),
                          "archive_priority": priority, "archive_size_bytes": after.st_size,
                          "archive_mtime_ns": after.st_mtime_ns, "member_sha256": _digest(data),
                          "reader": "StormLib read-only", "precedence": [str(p) for p in self.archive_paths]}
        raise FileNotFoundError(f"MPQ member not found: {member}")

    def read_adt(self, map_name, tile_x, tile_y):
        if (not map_name or not map_name.replace("_", "").isalnum()
                or any(type(v) is not int or not 0 <= v < 64 for v in (tile_x, tile_y))):
            raise ValueError("invalid map directory or ADT indices")
        return self.read(f"World/Maps/{map_name}/{map_name}_{tile_x}_{tile_y}.adt")

    def read_wdt(self, map_name):
        if not map_name or not map_name.replace("_", "").isalnum():
            raise ValueError("invalid map directory")
        return self.read(f"World/Maps/{map_name}/{map_name}.wdt")
