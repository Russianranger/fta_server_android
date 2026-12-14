"""Run installed native map/VMAP/MMAP tools against one isolated generated map.

The fixture projects exactly one staged Map.dbc row, copies actual dependencies,
and never opens live archives for writing. Native output is evidence of offline
extractor consumption, not an actor path test or client traversal confirmation.
"""

import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess

from .dungeon_package import build_client_patch
from .library import atomic_json, stable_id, timestamp
from .native_dungeon import NativeOverlayReader, verify_native
from .render_blender import AUTHORING_ROOT

DEFAULT_NATIVE_BIN = Path("C:/AzerothCore/Burning_Legacy_Bins/bin/Release")


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _isolated(path):
    path = Path(path).resolve()
    if AUTHORING_ROOT.resolve() not in path.parents:
        raise ValueError("native pipeline fixtures/outputs must remain beneath World Authoring")
    return path


def _verified_export_design(export, export_directory):
    path = _isolated(export["design_path"])
    if Path(export_directory).resolve() not in path.parents:
        raise ValueError("saved native design must remain beneath its export receipt directory")
    data = path.read_bytes()
    if _digest(data) != export["design_sha256"]:
        raise ValueError("saved native design differs from its export SHA256")
    return json.loads(data)


def _mmap_generation_readback(server_data, map_id):
    """Require actual selected-map params and nonempty, fully parsed native tiles."""
    from .dungeon_navigation import _load_inspector, _mmap_params

    directory = _isolated(server_data) / "mmaps"
    params_path = directory / f"{map_id:03d}.mmap"
    if not params_path.is_file() or params_path.stat().st_size != 28:
        raise ValueError("successful MMAP generation requires actual selected-map native params")
    params_bytes = params_path.read_bytes()
    params = {"path": str(params_path), "sha256": _digest(params_bytes), **_mmap_params(params_bytes)}
    pattern = re.compile(re.escape(f"{map_id:03d}") + r"(\d{2})(\d{2})\.mmtile")
    paths = sorted(path for path in directory.glob(f"{map_id:03d}*.mmtile") if pattern.fullmatch(path.name))
    if not 1 <= len(paths) <= 16:
        raise ValueError("successful MMAP generation requires 1-16 actual selected-map tiles")
    inspector, implementation = _load_inspector()
    tiles = []
    for path in paths:
        grid = tuple(int(value) for value in pattern.fullmatch(path.name).groups())
        if any(value >= 64 for value in grid):
            raise ValueError("generated MMAP tile grid exceeds the native 0-63 range")
        tile = inspector._read_tile(path, grid)
        if not tile.polygons:
            raise ValueError("successful MMAP generation requires nonempty native tile polygons")
        tiles.append({"path": str(path), "sha256": tile.source["sha256"], "grid": list(grid),
                      "polygon_count": len(tile.polygons), "ground_polygon_count": sum(
                          polygon.ground for polygon in tile.polygons)})
    if _digest(params_path.read_bytes()) != params["sha256"] or any(
            _digest(Path(row["path"]).read_bytes()) != row["sha256"] for row in tiles) or \
            _digest(Path(implementation["path"]).read_bytes()) != implementation["sha256"]:
        raise ValueError("generated MMAP files or native reader changed during readback")
    return {"status": "passed", "format": "AzerothCore MMAP v20 / Detour v7, 64-bit polygon references",
            "params": params, "tiles": tiles, "tile_count": len(tiles), "reader": implementation,
            "runtime_reachability_verified": False}


def _dbc_projection(data, selected_id=None):
    if len(data) < 20 or data[:4] != b"WDBC":
        raise ValueError("native fixture needs an actual WDBC file")
    count, fields, stride, strings = struct.unpack_from("<4I", data, 4)
    if not count or not fields or stride != fields * 4 or len(data) != 20 + count * stride + strings:
        raise ValueError("native fixture DBC layout is invalid")
    if selected_id is not None and (fields, stride) != (66, 264):
        raise ValueError("native fixture Map.dbc requires the strict Wrath 66/264 layout")
    rows = [data[20 + index * stride:20 + (index + 1) * stride] for index in range(count)
            if selected_id is not None and struct.unpack_from("<I", data, 20 + index * stride)[0] == selected_id]
    if selected_id is not None and len(rows) != 1:
        raise ValueError("native fixture requires exactly one selected Map.dbc row")
    return b"WDBC" + struct.pack("<4I", len(rows), fields, stride, strings) + b"".join(rows) + \
        data[20 + count * stride:]


def model_collision_header(data):
    """Read actual Wrath MD20 bounding arrays used by the installed VMAP extractor."""
    if len(data) < 240 or data[:4] != b"MD20":
        raise ValueError("native collision provenance needs a Wrath MD20 model")
    count, offset, vertices, vertex_offset, normals, normal_offset = struct.unpack_from("<6I", data, 216)
    if count % 3 or offset + count * 2 > len(data) or vertex_offset + vertices * 12 > len(data) or \
            normal_offset + normals * 12 > len(data):
        raise ValueError("native MD20 bounding arrays exceed source bytes")
    return {"bounding_index_count": count, "bounding_triangle_count": count // 3,
            "bounding_vertex_count": vertices, "source_has_collision": count > 0,
            "bounding_triangle_payload_sha256": _digest(data[offset:offset + count * 2])}


def read_spawn_directory(data):
    """Decode the extractor's exact dir_bin layout, including optional WMO bounds."""
    offset, result, directory_hash = 0, [], _digest(data)
    midpoint = struct.unpack("<f", struct.pack("<f", 533.33333 * 32))[0]
    while offset < len(data):
        if len(data) - offset < 54:
            raise ValueError("truncated native spawn directory")
        map_id, tx, ty, flags = struct.unpack_from("<4I", data, offset)
        name_set, unique = struct.unpack_from("<HI", data, offset + 16)
        values = struct.unpack_from("<7f", data, offset + 22)
        offset += 50
        bounds = None
        if flags & 4:
            if len(data) - offset < 28:
                raise ValueError("truncated native WMO spawn bounds")
            bounds = list(struct.unpack_from("<6f", data, offset))
            offset += 24
        size, = struct.unpack_from("<I", data, offset)
        offset += 4
        if not 0 < size < 500 or size > len(data) - offset or any(not math.isfinite(v) for v in values):
            raise ValueError("native spawn name/transform is invalid")
        name = data[offset:offset + size].decode("ascii")
        offset += size
        result.append({"id": stable_id("native-spawn", {"directory_sha256": directory_hash,
            "map_id": map_id, "extractor_unique_id": unique}), "extractor_unique_id": unique,
            "map_id": map_id, "tile": [tx, ty], "flags": flags,
            "name_set": name_set, "name": name, "position_vmap": list(values[:3]),
            "position_server": [midpoint - values[0], midpoint - values[1], values[2]],
            "rotation": list(values[3:6]), "scale": values[6], "bounds_pre_assembler_shift": bounds})
    return result


def _run(binary, arguments, cwd, name, output):
    before = _digest(binary.read_bytes())
    try:
        completed = subprocess.run([str(binary), *arguments], cwd=cwd, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=55, check=False)
        data, code = completed.stdout, completed.returncode
    except subprocess.TimeoutExpired as exc:
        data, code = exc.stdout or b"", "timeout"
    log = output / (name + ".log")
    log.write_bytes(data)
    if before != _digest(binary.read_bytes()):
        raise ValueError("native tool binary changed during execution")
    return {"name": name, "binary": str(binary), "binary_sha256": before, "arguments": arguments,
            "cwd": str(cwd), "exit_code": code, "log": str(log), "log_sha256": _digest(data),
            "source_snapshot": "installed binary; current source identity not inferred from binary location"}


def _files(directory):
    return [{"path": str(path), "relative_path": path.relative_to(directory).as_posix(),
             "size_bytes": path.stat().st_size, "sha256": _digest(path.read_bytes())}
            for path in sorted(directory.rglob("*")) if path.is_file()]


def validate_native_pipeline(export_receipt_path, staged_map_dbc, stock_reader, locale_reader, output_dir, *,
                             map_id, native_bin_dir=DEFAULT_NATIVE_BIN, guard_map_path=None):
    """Project one map, extract/assemble collision, optionally build its native MMAPs.

    guard_map_path is one existing byte-exact OTHER-map .map file used solely for
    the generator's nonempty-maps guard. It is excluded from generated outputs.
    A failed command keeps its complete log and returns an incomplete receipt.
    """
    if type(map_id) is not int or not 1 <= map_id <= 9999:
        raise ValueError("native map ID must be an integer from 1 through 9999")
    output = _isolated(output_dir)
    if output.exists():
        raise ValueError("native pipeline requires a new isolated output directory")
    export_path = _isolated(export_receipt_path)
    export_bytes = export_path.read_bytes()
    export = json.loads(export_bytes)
    design = _verified_export_design(export, export_path.parent)
    payload = _isolated(export["payload_root"])
    native = NativeOverlayReader(payload, stock_reader)
    member = export["wmo_member"]
    root, _ = native.read(member)
    group, _ = native.read(member[:-4] + "_000.wmo")
    wdt_member = f"World/Maps/{export['map_directory']}/{export['map_directory']}.wdt"
    wdt, _ = native.read(wdt_member)
    verify_native(root, group, wdt)
    for row in export["files"]:
        data, _ = native.read(row["member"])
        if _digest(data) != row["sha256"]:
            raise ValueError("exported native payload changed before validation")
    binaries = {name: Path(native_bin_dir).resolve() / filename for name, filename in (
        ("vmap-extract", "vmap4_extractor.exe"), ("map-extract", "map_extractor.exe"),
        ("vmap-assemble", "vmap4_assembler.exe"), ("mmap-generate", "mmaps_generator.exe"))}
    if any(not path.is_file() for path in binaries.values()):
        raise ValueError("installed native extractor tools are incomplete")
    output.mkdir(parents=True)
    common, localized = output / "fixture-payload/common", output / "fixture-payload/enUS"
    fixture_records, collisions = [], []

    def put(directory, path, data, source):
        target = directory.joinpath(*path.replace("\\", "/").split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        fixture_records.append({"member": path, "path": str(target), "sha256": _digest(data),
                                "source": source, "original_source_modified": False})

    for row in export["files"]:
        data, source = native.read(row["member"])
        put(common, row["member"], data, source)
    for row in export["measurements"]["dependencies"]:
        data, source = stock_reader.read(row["member"], max_bytes=128 * 1024 * 1024)
        if _digest(data) != row["sha256"]:
            raise ValueError("stock dependency changed before native fixture")
        put(common, row["member"], data, source)
        if row["member"].lower().endswith(".m2"):
            collision_id = stable_id("native-collision-source", {
                "member": row["member"].casefold(), "sha256": row["sha256"]})
            collisions.append({"id": collision_id, "source_evidence_id": row["id"],
                               "member": row["member"], "sha256": row["sha256"],
                               **model_collision_header(data)})
    staged_path = _isolated(staged_map_dbc)
    staged = staged_path.read_bytes()
    projected = _dbc_projection(staged, map_id)
    string_block = projected[20 + 264:]
    name_offset, = struct.unpack_from("<I", projected, 24)
    directory_name = string_block[name_offset:].split(b"\0", 1)[0].decode("ascii")
    if directory_name != export["map_directory"]:
        raise ValueError("staged Map.dbc directory differs from the exported WDT")
    for directory in (common, localized):
        put(directory, "DBFilesClient/Map.dbc", projected, {"kind": "one-map extractor projection",
            "source_path": str(staged_path), "source_sha256": _digest(staged), "map_id": map_id,
            "original_string_block_retained": True})
    for path in ("component.wow-enUS.txt", "DBFilesClient/LiquidType.dbc"):
        data, source = locale_reader.read(path)
        put(localized, path, data, source)
    data, source = locale_reader.read("DBFilesClient/GameObjectDisplayInfo.dbc")
    put(common, "DBFilesClient/GameObjectDisplayInfo.dbc", _dbc_projection(data),
        {"kind": "zero GameObject rows prevent unrelated content extraction", "source": source})
    client = output / "client-fixture"
    patches = [build_client_patch(common, client / "Data/common.MPQ"),
               build_client_patch(localized, client / "Data/enUS/locale-enUS.MPQ")]
    atomic_json(output / "fixture-receipt.json", {"map_id": map_id, "native_export_id": export["id"],
        "native_export_sha256": _digest(export_bytes), "assets": fixture_records, "patches": patches,
        "native_collision_sources": collisions, "active_client_modified": False})
    work, server_data = output / "vmap-run", output / "server-data"
    work.mkdir()
    server_data.mkdir()
    commands = []
    for name, args, cwd in (
        ("vmap-extract", ["-d", str(client / "Data")], work),
        ("map-extract", ["-i", str(client), "-o", str(server_data), "-e", "1"], server_data),
        ("vmap-assemble", [str(work / "Buildings"), str(server_data / "vmaps")], work),
    ):
        commands.append(_run(binaries[name], args, cwd, name, output))
        if commands[-1]["exit_code"] != 0:
            break
    spawn_receipt = None
    if len(commands) == 3 and all(row["exit_code"] == 0 for row in commands):
        directory_path = work / "Buildings/dir_bin"
        rows = read_spawn_directory(directory_path.read_bytes())
        source_poses = design["placements"]
        root_spawns = [row for row in rows if row["name"].lower().endswith(".wmo")]
        native_props = [row for row in rows if row["name"].lower().endswith(".m2")]
        distances = []
        for row in native_props:
            candidates = [pose for pose in source_poses if Path(pose["asset_path"]).name.casefold() ==
                          row["name"].casefold() and abs(pose["scale"] - row["scale"]) < 1e-5]
            distances.append(min((math.dist(pose["position"]["server"], row["position_server"])
                                  for pose in candidates), default=math.inf))
        collision_lookup = {row["member"].casefold(): row for row in collisions}
        expected_collision_doodads = sum(collision_lookup[pose["asset_path"].casefold()]["source_has_collision"]
                                         for pose in source_poses)
        omitted = [row for row in collisions if not row["source_has_collision"]]
        spawn_receipt = {"id": "native-directory:" + _digest(directory_path.read_bytes()),
            "path": str(directory_path), "sha256": _digest(directory_path.read_bytes()), "records": rows,
            "all_selected_map_global": all(row["map_id"] == map_id and row["tile"] == [65, 65] for row in rows),
            "root_origin_server": root_spawns[0]["position_server"] if len(root_spawns) == 1 else None,
            "authored_doodad_count": len(source_poses), "native_collision_doodad_count": len(native_props),
            "expected_native_collision_doodad_count": expected_collision_doodads,
            "maximum_doodad_position_error_yards": max(distances, default=0),
            "doodad_position_match": all(distance < .002 for distance in distances),
            "stock_models_without_native_collision": omitted}
        if not spawn_receipt["all_selected_map_global"] or spawn_receipt["root_origin_server"] != [0, 0, 0] or \
                not spawn_receipt["doodad_position_match"] or len(native_props) != expected_collision_doodads or \
                not (server_data / "vmaps" / f"{map_id:03d}.vmtree").is_file():
            raise ValueError("native extractor spawn placement failed bounded roundtrip verification")
        atomic_json(output / "spawn-readback.json", spawn_receipt)
    guard, mmap_readback = None, None
    if guard_map_path is not None and spawn_receipt is not None:
        original = Path(guard_map_path).resolve()
        if not re.fullmatch(r"\d{7,8}\.map", original.name) or int(original.name[:-8]) == map_id:
            raise ValueError("MMAP preflight guard must be an existing OTHER-map native map file")
        data = original.read_bytes()
        if not 40 <= len(data) <= 16 * 1024 * 1024 or data[:4] != b"MAPS":
            raise ValueError("MMAP preflight guard is not an actual bounded native MAPS file")
        target = server_data / "maps" / original.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        guard = {"source": str(original), "sha256": _digest(data), "fixture_path": str(target),
                 "reason": "nonempty maps guard only; selected map uses native WMO, no fabricated ADT",
                 "excluded_generated_outputs": True, "source_modified": False}
        config = output / "mmaps-config.yaml"
        config.write_text(_mmap_config(server_data), encoding="utf-8", newline="\n")
        commands.append(_run(binaries["mmap-generate"], [str(map_id), "--threads", "1", "--config",
            str(config), "--silent"], output, "mmap-generate", output))
        if original.read_bytes() != data:
            raise ValueError("MMAP guard source changed during proof")
        if commands[-1]["exit_code"] == 0:
            mmap_readback = _mmap_generation_readback(server_data, map_id)
    all_generated = [row for name in ("vmaps", "mmaps") for row in _files(server_data / name)]
    # This fixture projects zero GO rows, so its global dynamic-model tree is intentionally empty.
    # It must never replace the real server's shared GameObjectModels.dtree.
    excluded = [row for row in all_generated if Path(row["path"]).name.casefold() == "gameobjectmodels.dtree"]
    generated = [row for row in all_generated if row not in excluded]
    _verified_export_design(export, export_path.parent)
    result = {"schema_version": 1, "kind": "isolated-native-dungeon-pipeline", "created_at": timestamp(),
        "id": stable_id("native-pipeline", {"export": export["id"], "commands": commands, "outputs": generated}),
        "status": "passed" if commands and all(row["exit_code"] == 0 for row in commands) else "incomplete",
        "map_id": map_id, "export_id": export["id"], "server_data": str(server_data), "commands": commands,
        "saved_design_readback": {"path": export["design_path"], "sha256": export["design_sha256"],
                                  "verified_before_and_after_pipeline": True},
        "generated_outputs": generated, "native_spawn_readback": spawn_receipt, "mmap_preflight_guard": guard,
        "excluded_fixture_outputs": [{**row, "reason": "empty global GO tree from zero-row fixture; no delivery"}
                                      for row in excluded],
        "mmap_generation": "passed" if mmap_readback is not None else "unverified",
        "mmap_generation_readback": mmap_readback,
        "expected_warnings": ["Absent expansion/common archives are expected in this two-archive minimal fixture.",
            "Map extractor emits no .map files for the global-WMO WDT; its ADT flags are zero.",
            "Stock props with zero MD20 bounding triangles have visual geometry but no native collision."],
        "gates": {"client_loading_and_traversal": "pending", "live_actor_path_validation": "pending"},
        "active_client_modified": False, "active_server_modified": False}
    atomic_json(output / "native-pipeline-receipt.json", result)
    return result


def verify_collision_delivery(generated_outputs, destination_data_dir):
    """Read-only destination preflight: shared native files must be absent or byte-identical.

    Re-run immediately before any separately authorized install. This function
    does not copy files, replace conflicts, edit native tree names or deploy data.
    """
    destination = Path(destination_data_dir).resolve()
    records, conflicts = [], []
    for row in generated_outputs:
        source = _isolated(row["path"])
        data = source.read_bytes()
        if _digest(data) != row["sha256"]:
            raise ValueError("generated native source changed before collision delivery preflight")
        folder = source.parent.name.casefold()
        if folder not in ("vmaps", "mmaps") or source.name.casefold() == "gameobjectmodels.dtree":
            raise ValueError("only map-specific VMAP/MMAP outputs and referenced models may be delivered")
        target = destination / folder / source.name
        current = _digest(target.read_bytes()) if target.is_file() else None
        record = {"source": str(source), "target": str(target), "source_sha256": row["sha256"],
                  "current_target_sha256": current, "status": "absent" if current is None else
                  "identical" if current == row["sha256"] else "conflict", "read_only": True}
        records.append(record)
        if record["status"] == "conflict":
            conflicts.append(record)
    return {"status": "conflict" if conflicts else "compatible", "records": records, "conflicts": conflicts,
            "replacement_allowed": not conflicts, "deployment_performed": False,
            "rule": "refuse differing existing files; rerun this hash check immediately before authorized installation"}


def _mmap_config(data_dir):
    return """mmapsConfig:
  dataDir: %s
  skipLiquid: false
  skipContinents: false
  skipJunkMaps: false
  skipBattlegrounds: false
  offmeshConnections: []
  debugOutput: false
  meshSettings:
    walkableSlopeAngle: 60
    walkableHeight: 9
    walkableClimb: 6
    walkableRadius: 2
    verticesPerMapEdge: 3040
    verticesPerTileEdge: 80
    maxSimplificationError: 1.0
    mapsOverrides: {}
""" % json.dumps(data_dir.as_posix())
