"""Prepare one unchanged WotLK cave WMO for isolated interior comparison renders."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import math
import re
import struct

from .coordinates import coordinate_manifest, model_local_to_server_matrix, transform_model_point
from .library import atomic_json, stable_id, timestamp
from .render_blender import AUTHORING_ROOT, _dependencies, _extract, _output, _wmo_chunks


MAX_OVERRIDE_BYTES = 16 * 1024 * 1024
MAX_UV_VERTICES = 100000
MAX_WMO_OVERRIDE_LOOPS = 100000


def _uv_pair(value, label):
    if not isinstance(value, (list, tuple)) or len(value) != 2 or any(
            type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 64 for v in value):
        raise ValueError(label + " needs two finite components within plus/minus 64")
    return list(value)


def _uv_parameters(value):
    if not isinstance(value, dict) or set(value) - {"scale", "offset", "pivot", "rotation_degrees"}:
        raise ValueError("UV transform supports scale, offset, pivot and rotation_degrees only")
    rotation = value.get("rotation_degrees", 0)
    if type(rotation) not in (int, float) or not math.isfinite(rotation) or abs(rotation) > 3600:
        raise ValueError("UV rotation must be finite and within plus/minus 3600 degrees")
    scale = _uv_pair(value.get("scale", [1, 1]), "UV scale")
    if any(abs(component) < 1e-6 for component in scale):
        raise ValueError("UV scale cannot collapse an axis")
    return {"scale": scale, "offset": _uv_pair(value.get("offset", [0, 0]), "UV offset"),
            "pivot": _uv_pair(value.get("pivot", [0, 0]), "UV pivot"), "rotation_degrees": rotation}


def _override_file(path, expected_sha256, *, extensions):
    allowed = (AUTHORING_ROOT / "cave-lab").resolve()
    source = Path(path).resolve()
    if allowed not in source.parents or not source.is_file() or source.suffix.lower() not in extensions:
        raise ValueError("authored overrides must be existing supported files beneath isolated cave-lab")
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", expected_sha256):
        raise ValueError("authored overrides require an explicit SHA256")
    if source.stat().st_size > MAX_OVERRIDE_BYTES:
        raise ValueError("authored override exceeds the 16 MiB input budget")
    data = source.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected_sha256.casefold():
        raise ValueError("authored override file differs from its expected SHA256")
    return source, data, actual


def _snapshot_override(scene, output, path, expected, extensions, kind):
    derived = scene.setdefault("derived_sources", [])
    source, data, digest = _override_file(path, expected, extensions=extensions)
    target = output / "derived-inputs" / (digest + source.suffix.lower())
    if (AUTHORING_ROOT / "cave-lab").resolve() not in target.resolve().parents:
        raise ValueError("authored snapshots must remain beneath isolated cave-lab")
    existing = {row["sha256"]: (row["size_bytes"] if "size_bytes" in row else
                Path(row["local_path"]).stat().st_size) for row in derived}
    if digest not in existing and sum(existing.values()) + len(data) > 64 * 1024 * 1024:
        raise ValueError("combined authored diffuse/UV inputs exceed the 64 MiB scene budget")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    evidence = stable_id("derived-input", {"sha256": digest, "kind": kind})
    record = {"evidence_id": evidence, "local_path": str(target), "sha256": digest, "size_bytes": len(data),
              "source": {"kind": kind, "original_path": str(source), "sha256": digest,
                         "source_asset_modified": False}}
    if not any(row["evidence_id"] == evidence for row in derived):
        derived.append(record)
    return data, record


def _texture_dimensions(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 33 and data[12:16] == b"IHDR":
        width, height = struct.unpack_from(">2I", data, 16)
    elif data[:4] in (b"BLP1", b"BLP2") and len(data) >= 20:
        width, height = struct.unpack_from("<2I", data, 12)
    else:
        raise ValueError("authored diffuse must be a PNG or native BLP texture")
    if not 1 <= width <= 4096 or not 1 <= height <= 4096:
        raise ValueError("authored texture dimensions exceed the 4096 by 4096 budget")
    return [width, height]


def _prepare_overrides(item, model_bytes, scene, output):
    """Snapshot authored diffuse/UV inputs, keeping original model bytes immutable."""
    if "uv_transform" in item and "vertex_uv_override" in item:
        raise ValueError("use affine uv_transform OR explicit vertex_uv_override, not both")

    if "uv_transform" in item:
        item["uv_transform"] = _uv_parameters(item["uv_transform"])
    if "material_override" in item:
        override = item["material_override"]
        if not isinstance(override, dict) or not {"texture_local_path", "sha256"} <= override.keys():
            raise ValueError("material_override must describe an explicit authored texture")
        data, record = _snapshot_override(scene, output, override["texture_local_path"], override["sha256"],
                                         (".png", ".blp"), "authored per-prop diffuse texture")
        only = override.get("source_diffuse_member")
        if only is not None:
            textures = _dependencies(item["asset_path"], model_bytes, "M2")[1]
            if not isinstance(only, str) or only.replace("\\", "/").casefold() not in (
                    texture.replace("\\", "/").casefold() for texture in textures):
                raise ValueError("source_diffuse_member does not match a native donor texture")
        item["material_override"] = {**override, "texture_local_path": record["local_path"],
            "sha256": record["sha256"], "evidence_id": record["evidence_id"], "dimensions": _texture_dimensions(data)}
    if "vertex_uv_override" in item:
        override = item["vertex_uv_override"]
        if not isinstance(override, dict) or not {"path", "sha256"} <= override.keys():
            raise ValueError("vertex_uv_override must identify a hashed JSON file")
        data, record = _snapshot_override(scene, output, override["path"], override["sha256"],
                                         (".json",), "authored original-index UV map")
        saved = json.loads(data)
        count = struct.unpack_from("<I", model_bytes, 60)[0]
        if (not isinstance(saved, dict) or saved.get("schema_version") != 1
                or saved.get("coordinate_frame") != "blender_uv"
                or type(saved.get("vertex_count")) is not int or saved["vertex_count"] != count
                or not 1 <= count <= MAX_UV_VERTICES or not isinstance(saved.get("uv_by_vertex"), list)
                or len(saved["uv_by_vertex"]) != count):
            raise ValueError("explicit UV map must match the full native M2 vertex count in Blender UV coordinates")
        for uv in saved["uv_by_vertex"]:
            _uv_pair(uv, "explicit vertex UV")
        item["vertex_uv_override"] = {**override, "path": record["local_path"], "sha256": record["sha256"],
            "evidence_id": record["evidence_id"], "coordinate_frame": "blender_uv", "vertex_count": count}


def _wmo_material_bindings(model_bytes):
    chunks = dict(_wmo_chunks(model_bytes))
    materials, textures = chunks.get("MOMT", b""), chunks.get("MOTX", b"")
    if not materials or len(materials) % 64 or len(materials) // 64 > 255:
        raise ValueError("WMO lacks a bounded native MOMT material table")
    bindings = {}
    for material_id in range(len(materials) // 64):
        offset = struct.unpack_from("<I", materials, material_id * 64 + 12)[0]
        if offset >= len(textures):
            raise ValueError("WMO material diffuse binding exceeds MOTX")
        bindings[material_id] = textures[offset:].split(b"\0", 1)[0].decode("ascii")
    return bindings


def _wmo_override_items(value):
    if value is None:
        return {}
    if isinstance(value, list):
        pairs = [(row.get("material_id") if isinstance(row, dict) else None, row) for row in value]
    elif isinstance(value, dict):
        pairs = list(value.items())
    else:
        raise ValueError("wmo_material_overrides must be a native material-ID map or list")
    if len(pairs) > 64:
        raise ValueError("WMO surface edits exceed the 64-material budget")
    result = {}
    for key, row in pairs:
        if type(key) is int:
            material_id = key
        elif isinstance(key, str) and re.fullmatch(r"0|[1-9][0-9]{0,2}", key):
            material_id = int(key)
        else:
            raise ValueError("WMO override selector must be a canonical native material ID")
        if not 0 <= material_id < 255 or str(material_id) in result:
            raise ValueError("WMO override material ID is duplicate or outside its native byte range")
        if not isinstance(row, dict) or not {"texture_local_path", "sha256"} <= row.keys():
            raise ValueError("WMO surface override requires a hashed authored diffuse")
        if "material_id" in row and (type(row["material_id"]) is not int or row["material_id"] != material_id):
            raise ValueError("WMO override material ID differs from its map selector")
        result[str(material_id)] = {**row, "material_id": material_id}
    return result


def _prepare_wmo_overrides(scene, output, value):
    overrides = _wmo_override_items(value)
    cave = next(row for row in scene["assets"] if row["id"] == scene["cave_geometry_evidence_id"])
    bindings = _wmo_material_bindings(Path(cave["local_path"]).read_bytes()) if overrides else {}
    for key, row in overrides.items():
        material_id = row["material_id"]
        if material_id not in bindings:
            raise ValueError("WMO override selector is absent from the native material table")
        source = bindings[material_id]
        expected = row.get("source_diffuse_member", source)
        if not isinstance(expected, str) or expected.replace("\\", "/").casefold() != (
                source.replace("\\", "/").casefold()):
            raise ValueError("WMO override source_diffuse_member differs from the native binding")
        if "source_diffuse_sha256" in row:
            native = scene["texture_paths"].get(source.replace("\\", "/").casefold())
            expected_hash = row["source_diffuse_sha256"]
            if not isinstance(expected_hash, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", expected_hash) or (
                    not native or hashlib.sha256(Path(native).read_bytes()).hexdigest() != expected_hash.casefold()):
                raise ValueError("WMO override source diffuse hash differs from the native texture")
        data, record = _snapshot_override(scene, output, row["texture_local_path"], row["sha256"],
                                         (".png", ".blp"), "authored WMO per-material diffuse texture")
        overrides[key] = {**row, "texture_local_path": record["local_path"], "sha256": record["sha256"],
            "evidence_id": record["evidence_id"], "dimensions": _texture_dimensions(data),
            "source_diffuse_member": source, "scope": "selected cave native MOMT material ID only"}
        if "uv_transform" in row:
            overrides[key]["uv_transform"] = _uv_parameters(row["uv_transform"])
    scene["wmo_material_overrides"] = overrides


def _vector(value, label):
    if not isinstance(value, (list, tuple)) or len(value) != 3 or any(
            type(v) not in (int, float) or not math.isfinite(v) for v in value):
        raise ValueError(label + " needs three finite coordinates")
    return list(value)


def fixed_camera(name, eye, target, *, frame="server", model_matrix=None, lens_mm=24, evidence_ids=()):
    """Normalize an analysis-provided interior camera into the canonical server frame."""
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,70}", name):
        raise ValueError("camera name must be a safe lowercase artifact name")
    eye, target = _vector(eye, "camera eye"), _vector(target, "camera target")
    if frame == "wmo_local":
        if model_matrix is None:
            raise ValueError("local camera conversion requires the shared canonical model matrix")
        eye, target = list(transform_model_point(model_matrix, eye)), list(transform_model_point(model_matrix, target))
    elif frame != "server":
        raise ValueError("camera frame must be server or wmo_local")
    if sum((eye[i] - target[i]) ** 2 for i in range(3)) < 1e-8:
        raise ValueError("camera eye and target must differ")
    if type(lens_mm) not in (int, float) or not math.isfinite(lens_mm) or not 12 <= lens_mm <= 100:
        raise ValueError("camera focal length must be 12 through 100 mm")
    return {"name": name, "position_server": eye, "target_server": target, "lens_mm": lens_mm,
            "evidence_ids": list(evidence_ids), "position_basis": "analysis-selected fixed interior camera",
            "clearance_status": "not runtime validated"}


def prepare_cave(reader, wmo_member, output_dir, cameras, *, canonical_origin_server=(0, 0, 0),
                 rotation_adt=(0, 0, 0), decorations=False, decoration_set=0, decoration_budget=128,
                 source_profile="explicit immutable WotLK archive precedence", lights=None):
    """Copy root, every group and material textures without changing a source asset.

    cameras must already use fixed_camera's canonical server schema. Optional
    reference decorations use a selected MODS set plus the global set; omissions
    remain explicit. No terrain is substituted for the interior WMO geometry.
    """
    if type(decorations) is not bool or type(decoration_set) is not int or decoration_set < 0:
        raise ValueError("decoration toggle and MODS set must be explicit")
    if type(decoration_budget) is not int or not 0 <= decoration_budget <= 512:
        raise ValueError("decoration budget must be 0 through 512")
    if not 1 <= len(cameras) <= 12 or len({camera["name"] for camera in cameras}) != len(cameras):
        raise ValueError("a cave comparison requires 1 through 12 uniquely named fixed cameras")
    normalized_cameras = [fixed_camera(camera["name"], camera["position_server"], camera["target_server"],
                         lens_mm=camera.get("lens_mm", 24), evidence_ids=camera.get("evidence_ids", []))
                          for camera in cameras]
    output = _output(output_dir)
    cache = _output(output / "assets")
    manifest, texture_paths, missing = {}, {}, []
    local_path = _extract(reader, wmo_member, cache, manifest)
    data = Path(local_path).read_bytes()
    chunks = dict(_wmo_chunks(data))
    dependencies, textures = _dependencies(wmo_member, data, "WMO")
    for dependency in dependencies:
        _extract(reader, dependency, cache, manifest)

    def texture(member):
        key = member.replace("\\", "/").casefold()
        if key not in texture_paths:
            try:
                texture_paths[key] = _extract(reader, member, cache, manifest)
            except (OSError, UnicodeError, ValueError) as exc:
                missing.append({"kind": "texture", "member": member, "error": str(exc)})

    for member in textures:
        texture(member)
    root_source = manifest[wmo_member.replace("\\", "/").casefold()]
    cave_id = root_source["evidence_id"]
    placement = {"id": cave_id, "kind": "WMO", "asset_path": wmo_member, "local_path": local_path,
                 "position": {"server": _vector(canonical_origin_server, "canonical cave origin")},
                 "rotation": {"adt_euler_degrees": _vector(rotation_adt, "cave rotation")}, "scale": 1.0}
    placement["matrix_server"] = model_local_to_server_matrix(placement)
    if len(chunks["MOHD"]) < 60:
        raise ValueError("cave WMO root lacks spatial bounds")
    low, high = struct.unpack_from("<3f", chunks["MOHD"], 36), struct.unpack_from("<3f", chunks["MOHD"], 48)
    corners = [transform_model_point(placement["matrix_server"], (x, y, z))
               for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
    bounds = {"min_x": min(point[0] for point in corners), "max_x": max(point[0] for point in corners),
              "min_y": min(point[1] for point in corners), "max_y": max(point[1] for point in corners)}
    assets, decoration_count = [placement], 0
    if decorations:
        mods, modd, names = chunks.get("MODS", b""), chunks.get("MODD", b""), chunks.get("MODN", b"")
        if len(mods) % 32 or len(modd) % 40 or decoration_set >= len(mods) // 32:
            raise ValueError("selected WMO decoration set or source records are invalid")
        indices = set()
        for set_index in {0, decoration_set}:
            start, count = struct.unpack_from("<2I", mods, set_index * 32 + 20)
            if start + count > len(modd) // 40:
                raise ValueError("MODS set exceeds MODD source count")
            indices.update(range(start, start + count))
        decoration_count = len(indices)
        for index in sorted(indices)[:decoration_budget]:
            try:
                offset = index * 40
                name_offset = struct.unpack_from("<I", modd, offset)[0] & 0xFFFFFF
                if name_offset >= len(names):
                    raise ValueError("decoration name exceeds MODN source")
                member = names[name_offset:].split(b"\0", 1)[0].decode("ascii")
                member = str(Path(member).with_suffix(".m2"))
                local = _extract(reader, member, cache, manifest)
                required, material_textures = _dependencies(member, Path(local).read_bytes(), "M2")
                for dependency in required:
                    _extract(reader, dependency, cache, manifest)
                for material_texture in material_textures:
                    texture(material_texture)
                position = list(struct.unpack_from("<3f", modd, offset + 4))
                quaternion = list(struct.unpack_from("<4f", modd, offset + 16))
                scale = struct.unpack_from("<f", modd, offset + 32)[0]
                if not all(math.isfinite(value) for value in position + quaternion + [scale]) or scale <= 0:
                    raise ValueError("decoration transform is non-finite or non-positive")
                assets.append({"id": f"{cave_id}:MODD:{index}", "kind": "M2", "asset_path": member,
                    "local_path": local, "reference_decoration": True, "position": {
                        "server": list(transform_model_point(placement["matrix_server"], position))},
                    "matrix_server": placement["matrix_server"],
                    "decoration_local_transform": {"position": position, "quaternion_xyzw": quaternion,
                                                   "scale": scale}})
            except (OSError, UnicodeError, ValueError, struct.error) as exc:
                missing.append({"kind": "reference_decoration", "index": index, "error": str(exc)})
    scene = {"schema_version": 1, "kind": "world-authoring-cave-scene", "created_at": timestamp(),
        "camera_rig": "cave_interior", "cameras": normalized_cameras, "cave_geometry_evidence_id": cave_id,
        "map_id": None, "bounds": bounds, "anchor_server": placement["position"]["server"],
        "coordinate_system": coordinate_manifest(), "source_profile": source_profile,
        "archive_precedence": [str(path) for path in reader.archive_paths], "terrain": [], "assets": assets,
        "texture_paths": texture_paths, "asset_sources": list(manifest.values()), "missing": missing,
        "lighting": lights or {"mode": "inspection", "point_power": 250, "point_radius": 1.2},
        "budgets": {"WMO_groups": len(dependencies), "reference_decorations_enabled": decorations,
                    "selected_decoration_set": decoration_set if decorations else None,
                    "observed_reference_decorations": decoration_count,
                    "prepared_reference_decorations": len(assets) - 1,
                    "decoration_budget": decoration_budget,
                    "omitted_decorations": max(0, decoration_count - decoration_budget)},
        "limitations": ["The unchanged source cave geometry is displayed in an isolated canonical placement.",
            "Diagnostic Blender appearance is not authoritative collision, gameplay or client rendering evidence.",
            "WMO materials use first diffuse texture and alpha mode; client-specific shaders are omitted.",
            "Water, particles, client fog and WMO baked lighting are omitted; inspection lights are synthetic.",
            "Reference decoration visibility is an explicit toggle; static M2 geometry has no animation.",
            "Interior cameras are analysis-selected and still require visual and clearance review."]}
    return atomic_json(output / "scene.json", scene)


def prepare_cave_treatment(base_scene_path, reader, output_dir, placements, *, lights=None,
                           material_treatment=None, asset_budget=128, treatment_id=None, wmo_material_overrides=None):
    """Keep the cave/cameras fixed and copy verified decorative M2 treatment assets."""
    if type(asset_budget) is not int or not 0 <= asset_budget <= 256 or len(placements) > asset_budget:
        raise ValueError("treatment placements exceed the explicit bounded asset budget")
    base = json.loads(Path(base_scene_path).read_text(encoding="utf-8"))
    if base.get("camera_rig") != "cave_interior":
        raise ValueError("a cave treatment requires the measured baseline interior scene")
    if [str(path) for path in reader.archive_paths] != base["archive_precedence"]:
        raise ValueError("treatment assets must use the same explicit archive precedence as the baseline cave")
    scene = deepcopy(base)
    output = _output(output_dir)
    cache = _output(output / "assets")
    manifest = {row["source"]["member_path"].replace("\\", "/").casefold(): row
                for row in scene["asset_sources"]}
    prepared = []
    for placement in placements:
        if placement.get("kind") != "M2":
            raise ValueError("cave treatments currently support actual M2 prop placements only")
        item = deepcopy(placement)
        try:
            member = item["asset_path"]
            item["local_path"] = _extract(reader, member, cache, manifest)
            model_bytes = Path(item["local_path"]).read_bytes()
            dependencies, textures = _dependencies(member, model_bytes, "M2")
            for dependency in dependencies:
                _extract(reader, dependency, cache, manifest)
            for member_texture in textures:
                key = member_texture.replace("\\", "/").casefold()
                if key not in scene["texture_paths"]:
                    scene["texture_paths"][key] = _extract(reader, member_texture, cache, manifest)
            _prepare_overrides(item, model_bytes, scene, output)
            item["matrix_server"] = model_local_to_server_matrix(item)
            prepared.append(item)
        except (OSError, UnicodeError, ValueError, struct.error) as exc:
            if any(key in item for key in ("material_override", "uv_transform", "vertex_uv_override")):
                raise ValueError(f"required authored prop {item.get('id')} could not be prepared: {exc}") from exc
            scene["missing"].append({"kind": "treatment_prop", "id": item.get("id"),
                                     "member": item.get("asset_path"), "error": str(exc)})
    scene["assets"].extend(prepared)
    scene["asset_sources"] = list(manifest.values())
    scene["created_at"] = timestamp()
    scene["treatment_id"] = treatment_id
    scene["base_scene_sha256"] = hashlib.sha256(Path(base_scene_path).read_bytes()).hexdigest()
    if lights is not None:
        scene["lighting"] = deepcopy(lights)
    scene["material_treatment"] = deepcopy(material_treatment or {})
    tint = scene["material_treatment"].get("cave_tint", [1, 1, 1])
    if len(tint) != 3 or any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 2 for v in tint):
        raise ValueError("cave tint must contain three finite components from zero through two")
    _prepare_wmo_overrides(scene, output, (wmo_material_overrides if wmo_material_overrides is not None else
                                          scene.get("wmo_material_overrides")))
    if scene["wmo_material_overrides"] and list(tint) != [1, 1, 1]:
        raise ValueError("per-material WMO edits require neutral cave_tint so unselected rock stays native")
    scene["budgets"]["treatment_asset_budget"] = asset_budget
    scene["budgets"]["requested_treatment_props"] = len(placements)
    scene["budgets"]["prepared_treatment_props"] = len(prepared)
    scene["budgets"]["derived_input_count"] = len(scene.get("derived_sources", []))
    scene["budgets"]["max_derived_input_bytes"] = 64 * 1024 * 1024
    scene["budgets"]["max_explicit_uv_vertices_per_prop"] = MAX_UV_VERTICES
    scene["budgets"]["wmo_material_override_count"] = len(scene["wmo_material_overrides"])
    scene["budgets"]["max_wmo_override_loops"] = MAX_WMO_OVERRIDE_LOOPS
    scene["limitations"].append(
        "Treatment props, tint and lights are authored Blender scene proposals; source cave is unchanged.")
    if scene.get("derived_sources") or any("uv_transform" in item for item in prepared):
        scene["limitations"].append(
            "Per-prop diffuse/UV overrides affect derived Blender meshes only; native M2/MPQ bytes are unchanged.")
    if scene["wmo_material_overrides"]:
        scene["limitations"].append(
            "WMO surface edits follow explicit native material IDs; source geometry/normals and other IDs stay native.")
        scene["limitations"].append(
            "Original MONR vectors are retained exactly; imported Blender shading normals use approximate encoding.")
    return atomic_json(output / "scene.json", scene)
