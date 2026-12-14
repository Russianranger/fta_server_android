"""Bounded diagnostic renders from measured ADTs and immutable client assets.

The controller reads MPQs using an explicitly configured ClientAssetReader.
Blender receives extracted copies, never a writable client or server path.
"""

import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess

from .coordinates import coordinate_manifest, model_local_to_server_matrix
from .library import atomic_json, stable_id, timestamp


AUTHORING_ROOT = Path("G:/WoW Stuff/Tools-master/World Authoring")
DEFAULT_BLENDER = Path("G:/WoW Stuff/Tools-master/blender-3.4.1-windows-x64/blender.exe")
DEFAULT_ADDON = DEFAULT_BLENDER.parent / "3.4/scripts/addons/io_scene_wmo"
MAX_ASSET_BYTES = 128 * 1024 * 1024


def _output(path):
    root, target = AUTHORING_ROOT.resolve(), Path(path).resolve()
    if target != root and root not in target.parents:
        raise ValueError("render files and caches must stay inside the World Authoring tool directory")
    target.mkdir(parents=True, exist_ok=True)
    return target


def _member_path(root, member):
    relative = member.replace("\\", "/")
    parts = relative.split("/")
    if not relative or any(part in ("", ".", "..") or ":" in part for part in parts):
        raise ValueError("asset member must be a relative MPQ path without traversal")
    path = root.joinpath(*parts).resolve()
    if root not in path.parents:
        raise ValueError("asset member escapes the isolated render cache")
    return path


def _extract(reader, member, root, manifest):
    key = member.replace("\\", "/").casefold()
    if key in manifest:
        return manifest[key]["local_path"]
    data, source = reader.read(member, max_bytes=MAX_ASSET_BYTES)
    path = _member_path(root, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    manifest[key] = {"evidence_id": stable_id("asset", source), "local_path": str(path),
                     "sha256": hashlib.sha256(data).hexdigest(), "source": source}
    return str(path)


def _wmo_chunks(data):
    offset = 0
    while offset + 8 <= len(data):
        name = data[offset:offset + 4][::-1].decode("ascii")
        size = struct.unpack_from("<I", data, offset + 4)[0]
        end = offset + 8 + size
        if end > len(data):
            raise ValueError("WMO chunk exceeds source size")
        yield name, data[offset + 8:end]
        offset = end
    if offset != len(data):
        raise ValueError("WMO source has a truncated chunk header")


def _dependencies(member, data, kind):
    if kind == "M2":
        if len(data) < 88 or data[:4] != b"MD20" or struct.unpack_from("<I", data, 4)[0] != 264:
            raise ValueError("diagnostic M2 extraction supports WotLK MD20 version 264 only")
        skins = struct.unpack_from("<I", data, 68)[0]
        count, offset = struct.unpack_from("<2I", data, 80)
        if not 1 <= skins <= 16 or count > 256 or offset + count * 16 > len(data):
            raise ValueError("M2 skin/texture dependency counts are invalid")
        # Static geometry uses the first actual SKIN profile; animation is deliberately omitted.
        dependencies = [member[:-3] + "00.skin"]
        textures = []
        for index in range(count):
            texture_type, _, length, string_offset = struct.unpack_from("<4I", data, offset + index * 16)
            if texture_type == 0 and length:
                if string_offset + length > len(data):
                    raise ValueError("M2 texture filename exceeds source size")
                textures.append(data[string_offset:string_offset + length].split(b"\0", 1)[0].decode("ascii"))
        return dependencies, textures
    chunks = dict(_wmo_chunks(data))
    if "MOHD" not in chunks or len(chunks["MOHD"]) < 8:
        raise ValueError("WMO root lacks a complete MOHD")
    groups = struct.unpack_from("<I", chunks["MOHD"], 4)[0]
    if not 1 <= groups <= 256:
        raise ValueError("WMO group count exceeds the render budget")
    textures = [value.decode("ascii") for value in chunks.get("MOTX", b"").split(b"\0") if value]
    return [member[:-4] + f"_{index:03d}.wmo" for index in range(groups)], textures


def prepare_scene(reports, reader, output_dir, *, bounds=None, anchor_server=None, asset_budget=8,
                  chunk_budget=512, map_id=None, source_profile="explicit archive precedence"):
    """Export measured geometry and a bounded set of copied client assets.

    reports is one source_metrics.analyze_adt report or a sequence, each created
    with include_geometry=True. Budget omissions remain explicit in the manifest.
    """
    if type(asset_budget) is not int or not 0 <= asset_budget <= 64:
        raise ValueError("asset budget must be an integer from 0 through 64")
    if type(chunk_budget) is not int or not 1 <= chunk_budget <= 4096:
        raise ValueError("chunk budget must be an integer from 1 through 4096")
    reports = [reports] if isinstance(reports, dict) else list(reports)
    if not reports or any(not report.get("include_geometry") for report in reports):
        raise ValueError("rendering requires measured ADT reports with include_geometry=True")
    output = _output(output_dir)
    cache = _output(output / "assets")
    bounds = bounds or reports[0]["bounds"]
    extent = [float(bounds[key]) for key in ("min_x", "max_x", "min_y", "max_y")]
    if not all(math.isfinite(value) for value in extent) or extent[0] >= extent[1] or extent[2] >= extent[3]:
        raise ValueError("render bounds must be finite and increasing")
    center = [(extent[0] + extent[1]) / 2, (extent[2] + extent[3]) / 2]
    chunks, placements, seen_chunks, seen_assets = [], [], set(), set()
    for report in reports:
        for chunk in report["chunks"]:
            if "mesh" in chunk and chunk["id"] not in seen_chunks:
                chunks.append(chunk)
                seen_chunks.add(chunk["id"])
        for placement in report["placements"]:
            key = placement["kind"], placement["unique_id"]
            if key not in seen_assets:
                placements.append(placement)
                seen_assets.add(key)
    chunks.sort(key=lambda row: sum((row["origin_server"][i] - center[i]) ** 2 for i in range(2)))
    selected_chunks = chunks[:chunk_budget]
    if not selected_chunks:
        raise ValueError("no measured terrain mesh is available for rendering")
    measured_vertices = [vertex for row in selected_chunks for vertex in row["mesh"]["vertices"]]
    standing = min(measured_vertices, key=lambda vertex: sum((vertex[i] - center[i]) ** 2 for i in range(2)))
    anchor = list(anchor_server) if anchor_server is not None else [*center, standing[2]]
    if len(anchor) != 3 or not all(type(v) in (int, float) and math.isfinite(v) for v in anchor):
        raise ValueError("anchor must contain three finite server coordinates")
    manifest, missing = {}, []
    texture_paths = {}

    def extract_texture(member):
        key = member.replace("\\", "/").casefold()
        if key not in texture_paths:
            try:
                texture_paths[key] = _extract(reader, member, cache, manifest)
            except (OSError, ValueError, UnicodeError) as exc:
                missing.append({"kind": "texture", "member": member, "error": str(exc)})
        return texture_paths.get(key)

    for chunk in selected_chunks:
        for layer in chunk.get("textures", {}).get("layers", []):
            if layer.get("asset_path"):
                extract_texture(layer["asset_path"])
    placements.sort(key=lambda row: (row["kind"] != "WMO",
                    sum((row["position"]["server"][i] - anchor[i]) ** 2 for i in range(2))))
    selected_assets = []
    for placement in placements[:asset_budget]:
        try:
            member = placement["asset_path"]
            if not member:
                raise ValueError("placement asset name is unresolved")
            local_path = _extract(reader, member, cache, manifest)
            dependencies, textures = _dependencies(member, Path(local_path).read_bytes(), placement["kind"])
            for dependency in dependencies:
                _extract(reader, dependency, cache, manifest)
            for texture in textures:
                extract_texture(texture)
            selected_assets.append({**placement, "local_path": local_path,
                                    "matrix_server": model_local_to_server_matrix(placement)})
        except (OSError, ValueError, UnicodeError, struct.error) as exc:
            missing.append({"kind": "asset", "evidence_id": placement["id"],
                            "member": placement.get("asset_path"), "error": str(exc)})
    scene = {"schema_version": 1, "kind": "world-authoring-diagnostic-scene", "created_at": timestamp(),
             "map_id": map_id, "bounds": bounds, "anchor_server": anchor,
             "coordinate_system": coordinate_manifest(), "source_profile": source_profile,
             "archive_precedence": [str(path) for path in reader.archive_paths],
             "source_reports": [{"report_id": row["report_id"], "source": row["source"]} for row in reports],
             "terrain": selected_chunks, "assets": selected_assets, "texture_paths": texture_paths,
             "asset_sources": list(manifest.values()), "missing": missing,
             "budgets": {"asset_budget": asset_budget, "chunk_budget": chunk_budget,
                         "observed_chunks": len(chunks), "rendered_chunks": len(selected_chunks),
                         "observed_placements": len(placements), "prepared_assets": len(selected_assets),
                         "omitted_placements": max(0, len(placements) - asset_budget),
                         "asset_selection": "WMO first, then distance from anchor; model size is unmeasured"},
             "limitations": ["Diagnostic appearance is not authoritative geometry or traversal evidence.",
                 "Whole intersecting terrain chunks are rendered; image edges can extend beyond measured bounds.",
                 "Terrain UV uses the ordinary eight repeats per chunk; texture flags and animation are omitted.",
                 "Assets use static first SKIN geometry and first diffuse texture; animation omitted.",
                 "Embedded WMO doodads, water, skyboxes, client lighting and shader-specific effects are omitted.",
                 "An asset outside bounds whose extents enter the region is not selected by this origin-based study."]}
    return atomic_json(output / "scene.json", scene)


def render_scene(scene_path, output_dir=None, *, blender_path=DEFAULT_BLENDER, addon_path=DEFAULT_ADDON,
                 engine="CYCLES", width=640, height=360, samples=16, timeout=300, save_blend=True):
    """Run the isolated headless worker and return hashed captures with camera metadata."""
    scene_path = Path(scene_path).resolve()
    output = _output(output_dir or scene_path.parent / "renders")
    if not scene_path.is_file():
        raise FileNotFoundError(scene_path)
    if engine not in ("CYCLES", "BLENDER_EEVEE"):
        raise ValueError("diagnostic rendering supports Cycles or Eevee")
    if any(type(v) is not int for v in (width, height, samples, timeout)) or not (
            64 <= width <= 1920 and 64 <= height <= 1080 and 1 <= samples <= 128 and 1 <= timeout <= 1800):
        raise ValueError("render resolution, sample count or timeout exceeds the bounded budget")
    source_scene = json.loads(scene_path.read_text(encoding="utf-8"))
    expected_views = len(source_scene.get("cameras", [])) if source_scene.get("camera_rig") == "cave_interior" else 5
    if not 1 <= expected_views <= 12:
        raise ValueError("a cave render requires 1 through 12 fixed interior cameras")
    worker = Path(__file__).with_name("blender_worker.py")
    options = {"scene_path": str(scene_path), "scene_sha256": hashlib.sha256(scene_path.read_bytes()).hexdigest(),
               "output_dir": str(output), "addon_path": str(Path(addon_path).resolve()), "engine": engine,
               "width": width, "height": height, "samples": samples, "save_blend": bool(save_blend),
               "expected_views": expected_views, "worker_sha256": hashlib.sha256(worker.read_bytes()).hexdigest()}
    job = atomic_json(output / "render-job.json", options)
    command = [str(Path(blender_path).resolve()), "--background", "--factory-startup", "--disable-autoexec",
               "--python-exit-code", "23", "--python", str(worker), "--", job["path"]]
    log_path = output / "blender.log"
    try:
        with log_path.open("w", encoding="utf-8") as log:
            completed = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as exc:
        atomic_json(output / "failure.json", {"status": "timeout", "timeout_seconds": timeout, "command": command})
        raise RuntimeError(f"Blender exceeded {timeout} seconds; see {log_path}") from exc
    result_path = output / "render-result.json"
    if completed.returncode or not result_path.is_file():
        raise RuntimeError(f"Blender exited {completed.returncode}; see {log_path}")
    result = json.loads(result_path.read_text(encoding="utf-8"))
    if result.get("scene_sha256") != options["scene_sha256"] or len(result.get("captures", [])) != expected_views:
        raise ValueError("Blender returned an incomplete or mismatched diagnostic render")
    for capture in result["captures"]:
        path = Path(capture["path"]).resolve()
        if output not in path.parents or not path.is_file():
            raise ValueError("capture path is missing or outside the isolated output")
        capture["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    if result.get("worker_sha256") != options["worker_sha256"]:
        raise ValueError("Blender worker implementation differs from the invocation receipt")
    if source_scene.get("camera_rig") == "cave_interior":
        cave_result = next((row for row in result["asset_results"] if row.get("evidence_id") ==
                            source_scene.get("cave_geometry_evidence_id")), {})
        if cave_result.get("status") != "imported_static_geometry" or not cave_result.get("triangle_count"):
            raise ValueError("the cave render lacks its required full WMO geometry")
    by_id = {row["evidence_id"]: row for row in result["asset_results"]}
    wmo_overrides = source_scene.get("wmo_material_overrides")
    if wmo_overrides:
        cave = by_id.get(source_scene.get("cave_geometry_evidence_id"), {})
        applied = cave.get("authoring_overrides") or {}
        expected = {int(key) for key in wmo_overrides} if isinstance(wmo_overrides, dict) else {
                    row["material_id"] for row in wmo_overrides}
        rows = applied.get("material_overrides", [])
        if (cave.get("status") != "imported_static_geometry" or not applied.get("geometry_unchanged")
                or not applied.get("source_normals_preserved")
                or not applied.get("unselected_material_bindings_and_uvs_unchanged")
                or {row["material_id"] for row in rows} != expected):
            raise ValueError("required cave per-material surface edits were not completely applied")
        for row in rows:
            proof = row["uv_readback"]
            path = Path(proof["path"]).resolve()
            if output not in path.parents or not path.is_file() or not proof.get("loop_count") or (
                    hashlib.sha256(path.read_bytes()).hexdigest() != proof["sha256"]):
                raise ValueError("WMO material UV readback is missing or differs from its receipt")
    for asset in source_scene["assets"]:
        if any(key in asset for key in ("material_override", "uv_transform", "vertex_uv_override")):
            row = by_id.get(asset["id"], {})
            applied = row.get("authoring_overrides") or {}
            if row.get("status") != "imported_static_geometry" or not applied.get("geometry_unchanged"):
                raise ValueError("a required authored donor texture/UV override was not applied")
            if "material_override" in asset and not applied.get("retextured_sections"):
                raise ValueError("a required authored donor diffuse texture was not applied")
    result["command"] = command
    result["log_path"] = str(log_path)
    result["visual_review"] = "pending; generated files alone do not prove visual correctness"
    result["artifact"] = atomic_json(result_path, result)
    return result
