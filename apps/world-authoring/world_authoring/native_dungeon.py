"""Bounded native WotLK indoor WMO/WDT export, with independent source-face receipts.

This is deliberately a single-group prototype. It writes real WMO17 collision,
batches, stock doodads and lights, and a global-WMO WDT18; it does not construct
portal/PVS data or claim client/gameplay verification from a successful export.
"""

from copy import deepcopy
import hashlib
import math
from pathlib import Path
import re
import struct

from .library import atomic_json, stable_id, timestamp
from .render_blender import AUTHORING_ROOT


MAX_VERTICES = 60000
MAX_TRIANGLES = 60000
MAX_DOODADS = 512
MAX_LIGHTS = 128
GROUP_FLAGS = 0x2001  # indoor + collision; doodad/light bits added when populated
FACE_FLAGS = 0x28  # native render + collision, without native detail exclusion


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _chunk(name, data):
    return name[::-1].encode("ascii") + struct.pack("<I", len(data)) + data


def chunks(data):
    """Strict little-endian chunk reader, rejecting duplicate/truncated chunks."""
    if len(data) > 128 * 1024 * 1024:
        raise ValueError("native file exceeds the bounded 128 MiB reader budget")
    result, offset = {}, 0
    while offset < len(data):
        if len(data) - offset < 8:
            raise ValueError("truncated native chunk header")
        name = data[offset:offset + 4][::-1].decode("ascii")
        size, = struct.unpack_from("<I", data, offset + 4)
        end = offset + 8 + size
        if end > len(data) or name in result:
            raise ValueError("duplicate or truncated native chunk: " + name)
        result[name] = data[offset + 8:end]
        offset = end
    return result


def _number(value, label, maximum=16000):
    if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > maximum:
        raise ValueError(label + " must be finite and within the bounded native range")
    return float(value)


def _vector(value, size, label, maximum=16000):
    if not isinstance(value, (list, tuple)) or len(value) != size:
        raise ValueError(label + " has the wrong component count")
    return [_number(component, label, maximum) for component in value]


def _member(value, extension):
    if not isinstance(value, str) or not value.isascii() or len(value) > 240:
        raise ValueError("native member path must be bounded ASCII")
    value = value.replace("\\", "/")
    if value.startswith("/") or any(part in ("", ".", "..") for part in value.split("/")) or ":" in value:
        raise ValueError("native member path must be archive-relative without traversal")
    if not value.lower().endswith(extension):
        raise ValueError("native member has the wrong extension")
    return value


def _id(value, label):
    if not isinstance(value, str) or not value or len(value) > 200:
        raise ValueError(label + " needs a bounded stable ID")
    return value


def _native(vector):
    return [-vector[0], -vector[1], vector[2]]


def _bounds(points):
    return ([min(point[axis] for point in points) for axis in range(3)],
            [max(point[axis] for point in points) for axis in range(3)])


def _normalize(vector):
    length = math.sqrt(sum(component * component for component in vector))
    if length < 1e-10:
        raise ValueError("zero-area triangle or zero native normal")
    return [component / length for component in vector]


def _face_normal(vertices, triangle):
    a, b, c = (vertices[index] for index in triangle)
    ab, ac = ([b[axis] - a[axis] for axis in range(3)], [c[axis] - a[axis] for axis in range(3)])
    normal = [ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2],
              ab[0] * ac[1] - ab[1] * ac[0]]
    _normalize(normal)
    return normal


def _strings(values, initial=b""):
    payload, offsets = bytearray(initial), {}
    for value in values:
        if value not in offsets:
            offsets[value] = len(payload)
            payload.extend(value.replace("/", "\\").encode("ascii") + b"\0")
            payload.extend(bytes((-len(payload)) % 4))
    return bytes(payload), offsets


def _source(reader, member, expected=None):
    data, evidence = reader.read(member, max_bytes=128 * 1024 * 1024)
    digest = _hash(data)
    if expected is not None and digest != expected:
        raise ValueError("native dependency differs from expected SHA256: " + member)
    return {"id": stable_id("native-dependency", {"member": member.casefold(), "sha256": digest}),
            "member": member, "sha256": digest, "size_bytes": len(data), "source": evidence,
            "source_asset_modified": False}


def _geometry(design, material_count):
    vertices, normals, uvs, faces, group_ids = [], [], [], [], set()
    groups = design.get("groups")
    if not isinstance(groups, list) or not 1 <= len(groups) <= 128:
        raise ValueError("authored mesh needs 1 through 128 bounded source groups")
    for group in groups:
        gid = _id(group.get("id"), "source group")
        if gid in group_ids:
            raise ValueError("duplicate source group ID")
        group_ids.add(gid)
        points = group.get("vertices_server", [])
        triangles = group.get("triangles", [])
        mids = group.get("triangle_material_ids", [])
        if not isinstance(points, list) or not isinstance(triangles, list) or not points or not triangles:
            raise ValueError("source group needs vertices and triangles")
        if len(vertices) + len(points) > MAX_VERTICES or len(faces) + len(triangles) > MAX_TRIANGLES:
            raise ValueError("native mesh exceeds 60000 vertices or triangles")
        if len(mids) != len(triangles):
            raise ValueError("triangle material count differs from triangle count")
        triangle_evidence = group.get("triangle_evidence_ids")
        if triangle_evidence is not None and (len(triangle_evidence) != len(triangles) or any(
                not isinstance(value, str) or not value for value in triangle_evidence)):
            raise ValueError("source triangle evidence count/IDs are invalid")
        points = [_vector(point, 3, "server vertex") for point in points]
        local_normals = [[0.0, 0.0, 0.0] for _ in points]
        start_vertex = len(vertices)
        for index, triangle in enumerate(triangles):
            if not isinstance(triangle, (list, tuple)) or len(triangle) != 3 or any(
                    type(vertex) is not int or not 0 <= vertex < len(points) for vertex in triangle):
                raise ValueError("triangle references an invalid source vertex")
            mid = mids[index]
            if type(mid) is not int or not 0 <= mid < material_count:
                raise ValueError("triangle references an absent native material")
            face_normal = _face_normal(points, triangle)
            for vertex in triangle:
                for axis in range(3):
                    local_normals[vertex][axis] += face_normal[axis]
            evidence = deepcopy(group.get("evidence_ids", []))
            if triangle_evidence is not None:
                evidence.append(triangle_evidence[index])
            faces.append({"source_group_id": gid, "source_triangle_index": index, "material_id": mid,
                          "vertex_indices": [vertex + start_vertex for vertex in triangle],
                          "source_vertex_indices": list(triangle), "evidence_ids": evidence})
        if "normals_server" in group:
            if len(group["normals_server"]) != len(points):
                raise ValueError("vertex normal count differs from vertex count")
            local_normals = [_vector(normal, 3, "server normal", 1) for normal in group["normals_server"]]
        local_normals = [_normalize(normal) for normal in local_normals]
        local_uvs = group.get("uvs_blender")
        if local_uvs is None:
            raise ValueError("authored geometry requires explicit seam-aware uvs_blender")
        if len(local_uvs) != len(points):
            raise ValueError("vertex UV count differs from vertex count")
        local_uvs = [_vector(uv, 2, "authored UV", 1024) for uv in local_uvs]
        vertices.extend(_native(point) for point in points)
        normals.extend(_native(normal) for normal in local_normals)
        uvs.extend([uv[0], 1 - uv[1]] for uv in local_uvs)
    # Grouping indices into native material batches never changes a vertex or face winding.
    faces.sort(key=lambda face: face["material_id"])
    for index, face in enumerate(faces):
        face["native_triangle_index"] = index
    return vertices, normals, uvs, faces


def _quaternion(angles):
    # Rz(ADT.y) * Ry(ADT.x) * Rx(ADT.z); native WMO root transform remains identity.
    pitch, yaw, roll = [math.radians(value) / 2 for value in angles]
    cp, sp, cy, sy, cr, sr = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw), \
        math.cos(roll), math.sin(roll)
    return [sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy]


def _doodads(design, reader, dependencies):
    placements = design.get("placements", [])
    if not isinstance(placements, list) or len(placements) > MAX_DOODADS:
        raise ValueError("native doodad count exceeds the 512-placement budget")
    rows, seen = [], set()
    for placement in placements:
        pid = _id(placement.get("id"), "native doodad")
        if pid in seen or placement.get("kind") != "M2":
            raise ValueError("native doodad IDs must be unique and placements must be M2")
        seen.add(pid)
        member = _member(placement.get("asset_path"), ".m2")
        source = _source(reader, member, placement.get("source_sha256"))
        dependencies.append(source)
        position = _vector(placement["position"]["server"], 3, "doodad position")
        angles = _vector(placement["rotation"]["adt_euler_degrees"], 3, "doodad rotation", 3600)
        scale = _number(placement.get("scale"), "doodad scale", 100)
        if scale <= 0:
            raise ValueError("native doodad scale must be positive")
        rows.append({"id": pid, "member": member, "name": member[:-3] + ".MDX",
                     "position_native": _native(position), "quaternion_xyzw": _quaternion(angles),
                     "scale": scale, "source": source, "evidence_ids": placement.get("evidence_ids", [])})
    names, offsets = _strings([row["name"] for row in rows])
    data = b"".join(struct.pack("<I3f4ff4B", offsets[row["name"]], *row["position_native"],
                            *row["quaternion_xyzw"], row["scale"], 255, 255, 255, 255) for row in rows)
    return rows, names, data


def _lights(design):
    rows = design.get("native_lights", [])
    if not isinstance(rows, list) or len(rows) > MAX_LIGHTS:
        raise ValueError("native lights exceed the 128-fixture budget")
    result, seen, data = [], set(), bytearray()
    for row in rows:
        lid = _id(row.get("id"), "native light")
        if lid in seen:
            raise ValueError("duplicate native light ID")
        seen.add(lid)
        position = _native(_vector(row.get("position_server"), 3, "light position"))
        color = _vector(row.get("color"), 3, "light color", 1)
        intensity = _number(row.get("intensity"), "native light intensity", 100)
        start = _number(row.get("attenuation_start", 0), "light attenuation start", 1000)
        end = _number(row.get("attenuation_end"), "light attenuation end", 1000)
        if any(value < 0 for value in color) or intensity < 0 or not 0 <= start < end:
            raise ValueError("native light needs positive attenuation and nonnegative color/intensity")
        bgra = [round(color[2] * 255), round(color[1] * 255), round(color[0] * 255), 255]
        data.extend(struct.pack("<8B3f7f", 0, 1, 1, 1, *bgra, *position, intensity, start, end, 0, 0, 0, 0))
        result.append({"id": lid, "native_index": len(result), "position_native": position, "color": color,
                       "intensity": intensity, "attenuation_start": start, "attenuation_end": end,
                       "evidence_ids": row.get("evidence_ids", [])})
    return result, bytes(data)


def build_native(design, reader):
    """Return WMO root/group bytes and a measurement receipt; no filesystem writes."""
    _id(design.get("id"), "design")
    materials = design.get("materials", [])
    if not isinstance(materials, list) or not 1 <= len(materials) <= 255 or any(
            not isinstance(material, dict) or type(material.get("material_id")) is not int
            for material in materials) or [
            material.get("material_id") for material in materials] != list(range(len(materials))):
        raise ValueError("native materials must use dense ordered IDs 0 through count minus one")
    dependencies, material_rows = [], []
    for material in materials:
        member = _member(material.get("texture_member"), ".blp")
        source = _source(reader, member, material.get("source_sha256"))
        dependencies.append(source)
        material_rows.append({**deepcopy(material), "texture_member": member, "source": source})
    motx, texture_offsets = _strings([row["texture_member"] for row in material_rows])
    momt = bytearray()
    for material in material_rows:
        # Opaque diffuse shader 0; no implicit global tint or material reinterpretation.
        record = bytearray(64)
        struct.pack_into("<4I", record, 0, 0, 0, 0, texture_offsets[material["texture_member"]])
        struct.pack_into("<I", record, 28, 0xFFFFFFFF)
        momt.extend(record)
    vertices, normals, uvs, faces = _geometry(design, len(materials))
    low, high = _bounds(vertices)
    doodads, modn, modd = _doodads(design, reader, dependencies)
    lights, molt = _lights(design)
    flags = GROUP_FLAGS | (0x800 if doodads else 0) | (0x200 if lights else 0)
    mogn, name_offsets = _strings(["CinderveinFoundry_Indoor"], initial=b"\0\0")
    group_name = name_offsets["CinderveinFoundry_Indoor"]
    batches, offset = [], 0
    while offset < len(faces):
        mid = faces[offset]["material_id"]
        end = offset + 1
        while end < len(faces) and faces[end]["material_id"] == mid and end - offset < 20000:
            end += 1
        indices = [index for face in faces[offset:end] for index in face["vertex_indices"]]
        bound_low, bound_high = _bounds([vertices[index] for index in indices])
        box = [math.floor(value) for value in bound_low] + [math.ceil(value) for value in bound_high]
        batches.append(struct.pack("<6hI3H2B", *box, offset * 3, len(indices), min(indices), max(indices), 0, mid))
        offset = end
    mogp = struct.pack("<3I6f6H4B4I", group_name, 0, flags, *low, *high, 0, 0, 0, len(batches), 0, 0,
                       0, 0, 0, 0, 0, 0, 0, 0)
    movi = struct.pack("<" + "H" * (len(faces) * 3), *[v for face in faces for v in face["vertex_indices"]])
    subchunks = [
        ("MOPY", bytes(value for face in faces for value in (FACE_FLAGS, face["material_id"]))),
        ("MOVI", movi), ("MOVT", b"".join(struct.pack("<3f", *vertex) for vertex in vertices)),
        ("MONR", b"".join(struct.pack("<3f", *normal) for normal in normals)),
        ("MOTV", b"".join(struct.pack("<2f", *uv) for uv in uvs)), ("MOBA", b"".join(batches)),
    ]
    # Wrath's native loader consumes these optional arrays in positional order.
    # ID-based parsers accept other orders, but the client then mistakes MOLR for MOBR.
    if lights:
        subchunks.append(("MOLR", struct.pack("<" + "h" * len(lights), *range(len(lights)))))
    if doodads:
        subchunks.append(("MODR", struct.pack("<" + "h" * len(doodads), *range(len(doodads)))))
    subchunks.extend([
        # One valid native leaf covers every collision face. Partitioning is an explicit future optimization.
        ("MOBN", struct.pack("<3hHIf", 4, -1, -1, len(faces), 0, 0)),
        ("MOBR", struct.pack("<" + "H" * len(faces), *range(len(faces)))),
        ("MOCV", bytes((96, 96, 96, 255)) * len(vertices)),
    ])
    flags |= 0x4  # native indoor vertex color is intentional, not a Blender-only light substitute
    struct.pack_into("<I", buffer := bytearray(mogp), 8, flags)
    mogp = bytes(buffer)
    group = _chunk("MVER", struct.pack("<I", 17)) + _chunk(
        "MOGP", mogp + b"".join(_chunk(name, data) for name, data in subchunks))
    mohd = struct.pack("<7I4BI6f2H", len(materials), 1, 0, len(lights), len(set(row["name"] for row in doodads)),
                       len(doodads), 1, 96, 96, 96, 255, 0, *low, *high, 0, 0)
    mogi = struct.pack("<I6fI", flags, *low, *high, group_name)
    mods = b"Set_$DefaultGlobal\0".ljust(20, b"\0") + struct.pack("<3I", 0, len(doodads), 0)
    fog = struct.pack("<I3f4f4B2f4B", 0, 0, 0, 0, 0, 1000, 1000, 1, 96, 96, 96, 255,
                      1000, 1, 96, 96, 96, 255)
    root_chunks = [("MVER", struct.pack("<I", 17)), ("MOHD", mohd), ("MOTX", motx), ("MOMT", bytes(momt)),
                   ("MOGN", mogn), ("MOGI", mogi), ("MOSB", bytes(4)), ("MOPV", b""), ("MOPT", b""),
                   ("MOPR", b""), ("MOVV", b""), ("MOVB", b""), ("MOLT", molt), ("MODS", mods),
                   ("MODN", modn), ("MODD", modd), ("MFOG", fog)]
    root = b"".join(_chunk(name, data) for name, data in root_chunks)
    group_hash, root_hash = _hash(group), _hash(root)
    for face in faces:
        face["native_group_sha256"] = group_hash
        face["native_root_sha256"] = root_hash
        face["id"] = stable_id("native-face", {"group_sha256": face["native_group_sha256"],
            "root_sha256": face["native_root_sha256"], "triangle_index": face["native_triangle_index"]})
    receipt = {"design_id": design["id"], "vertex_count": len(vertices), "triangle_count": len(faces),
        "native_group_count": 1, "native_group_flags": flags, "batch_count": len(batches),
        "collision_triangle_count": len(faces), "bsp": {"nodes": 1, "leaves": 1, "references": len(faces),
            "kind": "all-face native leaf; correct coverage, deliberately unoptimized spatial partition"},
        "materials": material_rows, "doodads": doodads, "native_lights": lights,
        "dependencies": list({row["id"]: row for row in dependencies}.values()),
        "bounds_native": {"min": low, "max": high}, "bounds_server": dict(zip(("min", "max"),
            _bounds([_native(vertex) for vertex in vertices]))), "faces": faces,
        "geometry_payload_sha256": {name: _hash(data) for name, data in subchunks
                                    if name in ("MOVT", "MOVI", "MONR", "MOTV", "MOPY")}}
    verify_native(root, group)
    return root, group, receipt


def build_wdt(wmo_member, native_bounds):
    """Native global WMO: zero MODF origin, no ADT tiles; local bounds use placement axes."""
    member = _member(wmo_member, ".wmo")
    low, high = native_bounds["min"], native_bounds["max"]
    low, high = [low[1], low[2], low[0]], [high[1], high[2], high[0]]
    # Match observed Wrath global WDT: unique ID FFFFFFFF, reserved scale field zero.
    # The local Wrath VMAP extractor intentionally uses effective WMO scale 1.0.
    modf = struct.pack("<2I3f3f3f3f4H", 0, 0xFFFFFFFF, 0, 0, 0, 0, 0, 0, *low, *high, 0, 0, 0, 0)
    return b"".join(_chunk(name, data) for name, data in (
        ("MVER", struct.pack("<I", 18)), ("MPHD", struct.pack("<8I", 1, 0, 0, 0, 0, 0, 0, 0)),
        ("MAIN", bytes(64 * 64 * 8)), ("MWMO", member.replace("/", "\\").encode("ascii") + b"\0"),
        ("MODF", modf)))


def verify_native(root, group, wdt=None):
    """Re-read binary counts/references/collision coverage, independently of writer records."""
    r, g = chunks(root), chunks(group)
    if r.get("MVER") != struct.pack("<I", 17) or g.get("MVER") != struct.pack("<I", 17):
        raise ValueError("native WMO version must be 17")
    if len(r.get("MOHD", b"")) != 64 or len(g.get("MOGP", b"")) < 68:
        raise ValueError("native root/group header size is invalid")
    material_count, group_count, portals, light_count, models, doodad_count, set_count = struct.unpack_from(
        "<7I", r["MOHD"])
    if group_count != 1 or portals != 0 or len(r.get("MOGI", b"")) != 32 or set_count != 1:
        raise ValueError("prototype requires one native group, no guessed portals and one doodad set")
    s = chunks(g["MOGP"][68:])
    expected_order = ["MOPY", "MOVI", "MOVT", "MONR", "MOTV", "MOBA"]
    if light_count:
        expected_order.append("MOLR")
    if doodad_count:
        expected_order.append("MODR")
    expected_order.extend(["MOBN", "MOBR", "MOCV"])
    if list(s) != expected_order:
        raise ValueError("native group chunk order differs from the Wrath client loading contract")
    expected_flags = GROUP_FLAGS | 0x4 | (0x200 if light_count else 0) | (0x800 if doodad_count else 0)
    if struct.unpack_from("<I", g["MOGP"], 8)[0] != expected_flags or \
            struct.unpack_from("<I", r["MOGI"])[0] != expected_flags:
        raise ValueError("native group flags disagree with optional chunk presence")
    sizes = {"MOVT": 12, "MOVI": 6, "MONR": 12, "MOTV": 8, "MOPY": 2, "MOBA": 24,
             "MOBN": 16, "MOBR": 2, "MOCV": 4}
    for name, size in sizes.items():
        if name not in s or len(s[name]) % size:
            raise ValueError("native subchunk count/stride is invalid: " + name)
    vc, tc = len(s["MOVT"]) // 12, len(s["MOVI"]) // 6
    if not 0 < vc <= MAX_VERTICES or not 0 < tc <= MAX_TRIANGLES or len(s["MONR"]) != vc * 12 or \
            len(s["MOTV"]) != vc * 8 or len(s["MOPY"]) != tc * 2 or len(s["MOCV"]) != vc * 4:
        raise ValueError("native mesh arrays have inconsistent counts")
    vertices = list(struct.iter_unpack("<3f", s["MOVT"]))
    normals = list(struct.iter_unpack("<3f", s["MONR"]))
    uvs = list(struct.iter_unpack("<2f", s["MOTV"]))
    triangles = list(struct.iter_unpack("<3H", s["MOVI"]))
    if any(not math.isfinite(value) for points in (vertices, normals, uvs) for point in points for value in point):
        raise ValueError("nonfinite native geometry")
    for triangle in triangles:
        if max(triangle) >= vc:
            raise ValueError("native index exceeds MOVT")
        _face_normal(vertices, triangle)
    if len(r.get("MOMT", b"")) != material_count * 64 or len(r.get("MODD", b"")) != doodad_count * 40 or \
            len(r.get("MODS", b"")) != set_count * 32 or len(r.get("MOLT", b"")) != light_count * 48:
        raise ValueError("native root arrays differ from MOHD counts")
    for flags, mid in struct.iter_unpack("<2B", s["MOPY"]):
        if flags != FACE_FLAGS or mid >= material_count:
            raise ValueError("native collision flags/material references changed")
    expected_index = 0
    batches = list(struct.iter_unpack("<6hI3H2B", s["MOBA"]))
    for batch in batches:
        start, count, low_vertex, high_vertex, _, mid = batch[6:]
        if start != expected_index or not count or count % 3 or start + count > tc * 3 or \
                not 0 <= low_vertex <= high_vertex < vc or mid >= material_count:
            raise ValueError("native batch coverage is invalid")
        batch_triangles = triangles[start // 3:(start + count) // 3]
        if any(not low_vertex <= index <= high_vertex for triangle in batch_triangles for index in triangle):
            raise ValueError("native batch vertex interval excludes a face")
        if any(s["MOPY"][2 * index + 1] != mid for index in range(start // 3, (start + count) // 3)):
            raise ValueError("native batch material differs from MOPY")
        expected_index += count
    if expected_index != tc * 3 or struct.unpack_from("<H", g["MOGP"], 42)[0] != len(batches):
        raise ValueError("native batch count/coverage differs from MOGP")
    expected_bsp = struct.pack("<3hHIf", 4, -1, -1, tc, 0, 0)
    references = list(value[0] for value in struct.iter_unpack("<H", s["MOBR"]))
    if s["MOBN"] != expected_bsp or references != list(range(tc)):
        raise ValueError("native collision BSP must cover every face exactly once")
    for name, count in (("MODR", doodad_count), ("MOLR", light_count)):
        if list(value[0] for value in struct.iter_unpack("<h", s.get(name, b""))) != list(range(count)):
            raise ValueError("native group light/doodad references differ from root records")
    low, high = _bounds(vertices)
    if tuple(low + high) != struct.unpack_from("<6f", g["MOGP"], 12) or \
            tuple(low + high) != struct.unpack_from("<6f", r["MOHD"], 36):
        raise ValueError("native root/group bounds differ from MOVT")
    if wdt is not None:
        w = chunks(wdt)
        if w.get("MVER") != struct.pack("<I", 18) or len(w.get("MPHD", b"")) != 32 or \
                struct.unpack_from("<I", w["MPHD"])[0] != 1 or w.get("MAIN") != bytes(64 * 64 * 8):
            raise ValueError("native WDT must be version 18, global-WMO flag, no ADT tiles")
        if len(w.get("MODF", b"")) != 64 or struct.unpack_from("<6f", w["MODF"], 8) != (0,) * 6 or \
                struct.unpack_from("<4H", w["MODF"], 56) != (0, 0, 0, 0):
            raise ValueError("native global placement is not canonical identity")
        if struct.unpack_from("<6f", w["MODF"], 32) != (low[1], low[2], low[0], high[1], high[2], high[0]):
            raise ValueError("native global MODF bounds have the wrong placement axes")
    return {"vertex_count": vc, "triangle_count": tc, "material_count": material_count,
            "native_doodad_count": doodad_count, "native_light_count": light_count,
            "geometry_payload_sha256": {name: _hash(s[name]) for name in ("MOVT", "MOVI", "MONR", "MOTV", "MOPY")},
            "bounds_native": {"min": low, "max": high}, "root_sha256": _hash(root), "group_sha256": _hash(group)}


class NativeOverlayReader:
    """Read generated loose native assets first; stock dependency reads remain immutable."""

    def __init__(self, payload_root, stock_reader):
        self.root = Path(payload_root).resolve()
        self.stock_reader = stock_reader
        self.archive_paths = [self.root, *stock_reader.archive_paths]

    def read(self, member, max_bytes=128 * 1024 * 1024):
        member = _member(member, Path(member).suffix.lower())
        path = self.root.joinpath(*member.split("/")).resolve()
        if self.root not in path.parents:
            raise ValueError("native overlay member escapes payload root")
        if not path.is_file():
            return self.stock_reader.read(member, max_bytes=max_bytes)
        if path.stat().st_size > max_bytes:
            raise ValueError("native overlay member exceeds read budget")
        data = path.read_bytes()
        return data, {"kind": "authored-native-overlay", "member_path": member, "local_path": str(path),
                      "sha256": _hash(data), "size_bytes": len(data), "source_asset_modified": False}


def export_dungeon(design, reader, output_dir, *, map_directory="CinderveinFoundry",
                   wmo_member="World/wmo/Custom/CinderveinFoundry/CinderveinFoundry.wmo"):
    """Write a new isolated payload and re-read the exported bytes before returning."""
    if not isinstance(map_directory, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{2,63}", map_directory):
        raise ValueError("map directory must be a bounded ASCII identifier")
    output = Path(output_dir).resolve()
    allowed = AUTHORING_ROOT.resolve()
    if allowed not in output.parents or output.exists():
        raise ValueError("native export needs a new directory beneath isolated World Authoring")
    member = _member(wmo_member, ".wmo")
    source_hash = _hash(Path(__file__).read_bytes())
    root, group, measured = build_native(deepcopy(design), reader)
    wdt = build_wdt(member, measured["bounds_native"])
    payload = output / "native-payload"
    members = {member: root, member[:-4] + "_000.wmo": group,
               f"World/Maps/{map_directory}/{map_directory}.wdt": wdt}
    records = []
    for path, data in members.items():
        target = payload.joinpath(*path.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        records.append({"id": "native-file:" + _hash(data), "member": path, "path": str(target),
                        "sha256": _hash(data), "size_bytes": len(data), "original_asset_modified": False})
    reread = verify_native(*(payload.joinpath(*path.split("/")).read_bytes() for path in members))
    if source_hash != _hash(Path(__file__).read_bytes()):
        raise ValueError("exporter source changed during export; receipt cannot identify executed version")
    design_path, face_path = output / "authored-design.json", output / "native-face-evidence.json"
    atomic_json(design_path, design)
    atomic_json(face_path, {
        "id": stable_id("native-face-evidence", measured["faces"]), "faces": measured.pop("faces")})
    receipt = {"schema_version": 1, "kind": "native-wotlk-dungeon-export", "created_at": timestamp(),
        "id": stable_id("native-dungeon-export", {"design": design, "files": records, "writer": source_hash}),
        "map_directory": map_directory, "map_id": None, "wmo_member": member, "payload_root": str(payload),
        "design_path": str(design_path), "design_sha256": _hash(Path(design_path).read_bytes()),
        "face_evidence": {"path": str(face_path), "sha256": _hash(Path(face_path).read_bytes())},
        "exporter": {"path": str(Path(__file__).resolve()), "sha256": source_hash},
        "files": records, "measurements": measured, "binary_readback": reread,
        "coordinate_contract": {"authored_frame": "server XYZ yards", "raw_WMO": "(-server.x,-server.y,server.z)",
            "MODF_position": [0, 0, 0], "MODF_rotation": [0, 0, 0], "MODF_scale_raw": 0,
            "effective_WMO_scale": 1,
            "MODF_bounds": "raw WMO (x,y,z) reordered to placement (y,z,x)",
            "verified_from": ["src/tools/vmap4_extractor/wmo.h:74", "src/tools/vmap4_extractor/wmo.cpp:553",
                              "src/common/Collision/Maps/TileAssembler.cpp:182"]},
        "gates": {"native_binary_readback": "passed", "independent_native_parser": "pending",
                  "client_load_and_traversal": "pending", "server_extractors_and_navigation": "pending"},
        "limitations": ["One indoor group has no portal/PVS culling and one unoptimized all-face native BSP leaf.",
            "This WMO-only instance has no ADT terrain, zone exploration or generated navigation data.",
            "Stock BLP/M2 dependencies are referenced by native paths and hashes; source archives remain unchanged.",
            "Native lights/vertex colors are authored data; diagnostic Blender lighting is a separate representation.",
            "Native material IDs are prototype diffuse bindings; client shaders/fog require an actual client review.",
            "Map and WMO area registration, extractor outputs, collision and pathing need separate staged validation."]}
    atomic_json(output / "export-receipt.json", receipt)
    return receipt
