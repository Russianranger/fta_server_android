"""Export or render a saved editable dungeon without changing a live client."""

import argparse
import json
from pathlib import Path
import sys

from world_authoring.dungeon_render import prepare_native_dungeon_render
from world_authoring.dungeon_design import build_dungeon_mesh, prepare_dungeon_scene, refresh_dungeon_placements
from world_authoring.dungeon_package import build_client_patch
from world_authoring.native_dungeon import export_dungeon
from world_authoring.native_pipeline import DEFAULT_NATIVE_BIN, validate_native_pipeline
from world_authoring.render_blender import render_scene
from world_authoring.source_metrics import ClientAssetReader


STOCK_ARCHIVES = ("patch-3.MPQ", "patch-2.MPQ", "patch.MPQ", "lichking.MPQ", "expansion.MPQ", "common-2.MPQ",
                  "common.MPQ")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-data-dir", default=r"G:\WoW Stuff\ChromieCraft_3.3.5a\Data")
    parser.add_argument("--archive", action="append", help="Explicit archive precedence, highest first")
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare", help="Regenerate and measure a changed high-level dungeon plan")
    prepare.add_argument("--plan", required=True)
    prepare.add_argument("--palette", required=True, help="Saved source-hashed asset metrics; no mesh reinspection")
    prepare.add_argument("--output", required=True)
    prepare.add_argument("--ground", action="store_true", help="Explicitly reseat props against the new floor")
    export = commands.add_parser("export", help="Write new native WMO/WDT assets from a saved export design")
    export.add_argument("--design", required=True)
    export.add_argument("--output", required=True)
    export.add_argument("--map-directory", default="CinderveinFoundry")
    render = commands.add_parser("render", help="Reimport exported native bytes and render their actual geometry")
    render.add_argument("--plan", required=True)
    render.add_argument("--export-receipt", required=True)
    render.add_argument("--output", required=True)
    render.add_argument("--map-id", type=int, default=900)
    render.add_argument("--width", type=int, default=960)
    render.add_argument("--height", type=int, default=540)
    render.add_argument("--samples", type=int, default=16)
    patch = commands.add_parser("patch", help="Create a new native client MPQ and read back every staged member")
    patch.add_argument("--payload", required=True)
    patch.add_argument("--output", required=True)
    validate = commands.add_parser("validate", help="Run installed native extractors and MMAP builder on one map")
    validate.add_argument("--export-receipt", required=True)
    validate.add_argument("--staged-map-dbc", required=True)
    validate.add_argument("--output", required=True)
    validate.add_argument("--map-id", type=int, default=900)
    validate.add_argument("--native-bin-dir", default=str(DEFAULT_NATIVE_BIN))
    validate.add_argument("--locale", choices=("enUS",), default="enUS")
    validate.add_argument("--locale-archive", action="append", help="Explicit locale precedence, highest first")
    validate.add_argument("--guard-map", default=
                          r"G:\WoW Stuff\Tools-master\World Authoring\dungeon-lab\native-guards\0002035.map")
    args = parser.parse_args(argv)
    try:
        if Path(args.output).exists():
            raise ValueError("saved dungeon versions are immutable; select a fresh output directory")
        if args.command in ("render", "validate") and not 0 <= args.map_id <= 65535:
            raise ValueError("staged map ID must be within the native 16-bit range")
        if args.command == "validate" and not 1 <= args.map_id <= 9999:
            raise ValueError("the bounded native validation pipeline requires map IDs 1-9999")
        if args.command not in ("prepare", "patch"):
            directory = Path(args.client_data_dir).resolve()
            archives = [Path(path).resolve() for path in args.archive] if args.archive else [
                directory / name for name in STOCK_ARCHIVES if (directory / name).is_file()]
            reader = ClientAssetReader(directory, archive_paths=archives)
        if args.command == "prepare":
            plan = read_json(args.plan)
            mesh = build_dungeon_mesh(plan)
            plan = refresh_dungeon_placements(plan, mesh, read_json(args.palette), ground=args.ground)
            result = prepare_dungeon_scene(plan, mesh, args.output)
            concise = {"status": "editable_dungeon_prepared", "geometry_id": result["geometry_id"],
                       "artifact_paths": {key: row["path"] for key, row in result["artifacts"].items()},
                       "object_count": len(plan["objects"]), "runtime_validated": False}
        elif args.command == "patch":
            concise = build_client_patch(args.payload, args.output)
        elif args.command == "export":
            result = export_dungeon(read_json(args.design), reader, args.output, map_directory=args.map_directory)
            measured = result["measurements"]
            concise = {"id": result["id"], "status": "native_files_exported", "payload_root": result["payload_root"],
                       "export_receipt": str(Path(args.output) / "export-receipt.json"),
                       "measurements": {key: measured[key] for key in ("vertex_count", "triangle_count",
                           "collision_triangle_count", "native_group_count", "bounds_server")},
                       "gates": result["gates"]}
        elif args.command == "validate":
            locale_names = (f"patch-{args.locale}-3.MPQ", f"patch-{args.locale}-2.MPQ", f"patch-{args.locale}.MPQ",
                            f"lichking-locale-{args.locale}.MPQ", f"expansion-locale-{args.locale}.MPQ",
                            f"locale-{args.locale}.MPQ")
            locale_archives = ([Path(path).resolve() for path in args.locale_archive] if args.locale_archive else
                               [directory / args.locale / name for name in locale_names
                                if (directory / args.locale / name).is_file()])
            locale_reader = ClientAssetReader(directory, archive_paths=locale_archives)
            result = validate_native_pipeline(args.export_receipt, args.staged_map_dbc, reader, locale_reader,
                                             args.output, map_id=args.map_id, native_bin_dir=args.native_bin_dir,
                                             guard_map_path=args.guard_map)
            concise = {"id": result["id"], "status": result["status"], "map_id": result["map_id"],
                       "server_data": result["server_data"], "mmap_generation": result["mmap_generation"],
                       "tools": [{"name": row["name"], "exit_code": row["exit_code"]}
                                 for row in result["commands"]], "runtime_validated": False,
                       "receipt": str(Path(args.output) / "native-pipeline-receipt.json")}
        else:
            scene = prepare_native_dungeon_render(read_json(args.plan), read_json(args.export_receipt), reader,
                                                   args.output, map_id=args.map_id)
            result = render_scene(scene["path"], Path(args.output) / "renders", width=args.width, height=args.height,
                                  samples=args.samples, timeout=900)
            concise = {"status": "native_dungeon_diagnostics_rendered", "scene": scene["path"],
                       "capture_count": len(result["captures"]), "warnings": result["warnings"],
                       "missing": result["missing"], "render_receipt": str(Path(args.output) / "renders" /
                                                                             "render-result.json"),
                       "runtime_validated": False}
        print(json.dumps(concise, ensure_ascii=False, allow_nan=False))
        return 0
    except (ValueError, KeyError, OSError, RuntimeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "reason": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
