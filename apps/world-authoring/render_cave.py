"""Regenerate isolated stock cave diagnostics from saved cameras and editable treatments."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from world_authoring.cave_render import prepare_cave, prepare_cave_treatment
from world_authoring.library import atomic_json
from world_authoring.render_blender import DEFAULT_ADDON, DEFAULT_BLENDER, render_scene
from world_authoring.source_metrics import ClientAssetReader, DEFAULT_STORMLIB


STOCK_PRECEDENCE = (
    "patch-3.MPQ", "patch-2.MPQ", "patch.MPQ", "lichking.MPQ", "expansion.MPQ", "common-2.MPQ", "common.MPQ")


def inspector_directory(override=None):
    """Resolve the source sibling or installed tool without requiring server access."""
    sibling = Path(__file__).resolve().parent.parent
    candidates = [Path(override)] if override else [sibling / "world-inspector", sibling / "World Inspector"]
    for directory in candidates:
        if (directory / "world_inspector/__init__.py").is_file():
            return str(directory.resolve())
    if override:
        raise ValueError("the explicit Inspector directory lacks its world_inspector package")
    return None


def load_json(path):
    source = Path(path).resolve()
    data = source.read_bytes()
    return json.loads(data), {"path": str(source), "sha256": hashlib.sha256(data).hexdigest()}


def camera_signature(cameras):
    if not isinstance(cameras, list):
        raise ValueError("saved cameras must be a list")
    return [{key: camera[key] for key in ("name", "position_server", "target_server", "lens_mm")}
            for camera in cameras]


def validate_treatment(design, base):
    if not isinstance(design.get("placements"), list):
        raise ValueError("editable treatment JSON must contain a placements list")
    if "cameras" in design and camera_signature(design["cameras"]) != camera_signature(base["cameras"]):
        raise ValueError("treatment cameras differ from the supplied fixed baseline; supply a matching baseline")
    cave = next((asset for asset in base["assets"] if asset["id"] == base["cave_geometry_evidence_id"]), None)
    if not cave:
        raise ValueError("the baseline lacks its required cave asset")
    expected = design.get("cave_source", {})
    if expected.get("asset_path", cave["asset_path"]).replace("\\", "/").casefold() != (
            cave["asset_path"].replace("\\", "/").casefold()):
        raise ValueError("treatment references a different source cave")
    source = next(row for row in base["asset_sources"] if row["local_path"] == cave["local_path"])
    if expected.get("source_sha256", source["sha256"]) != source["sha256"]:
        raise ValueError("treatment cave source hash differs from the supplied baseline")


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    commands = result.add_subparsers(dest="command", required=True)
    for name in ("treatment", "base", "scene"):
        command = commands.add_parser(name)
        command.add_argument("--output", required=True,
                             help="Isolated output beneath the World Authoring tool directory")
        command.add_argument("--blender", default=str(DEFAULT_BLENDER))
        command.add_argument("--addon", default=str(DEFAULT_ADDON), help="Installed io_scene_wmo reader directory")
        command.add_argument("--engine", choices=("CYCLES", "BLENDER_EEVEE"), default="CYCLES")
        command.add_argument("--width", type=int, default=640)
        command.add_argument("--height", type=int, default=360)
        command.add_argument("--samples", type=int, default=16)
        command.add_argument("--timeout", type=int, default=300)
        command.add_argument("--no-blend", action="store_true")
        command.add_argument("--inspector-dir", help="Optional source or installed Inspector tool, for provenance only")
        command.add_argument("--data-dir", help="Optional extracted server DataDir context; no server query or write")
        if name == "scene":
            command.add_argument("--scene", required=True, help="Existing prepared scene; original scene is unchanged")
        else:
            command.add_argument("--client-data-dir", required=True, help="Explicit client MPQ Data folder")
            command.add_argument("--stormlib", default=str(DEFAULT_STORMLIB),
                                 help="Verified 64-bit read-only StormLib DLL")
        if name == "treatment":
            command.add_argument("--base-scene", required=True)
            command.add_argument("--design", required=True, help="Existing editable treatment JSON")
            command.add_argument("--asset-budget", type=int, default=128)
        elif name == "base":
            command.add_argument("--wmo", required=True, help="Stock MPQ-relative WMO root member")
            command.add_argument("--cameras-json", required=True, help="Measured camera receipt, scene or camera list")
            command.add_argument("--decorations", action="store_true")
            command.add_argument("--decoration-set", type=int, default=0)
            command.add_argument("--decoration-budget", type=int, default=256)
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        output = Path(args.output).resolve()
        inspector = inspector_directory(args.inspector_dir)
        data_dir = Path(args.data_dir).resolve() if args.data_dir else None
        if data_dir and (not data_dir.is_dir() or output == data_dir or data_dir in output.parents):
            raise ValueError("server DataDir must exist and cannot contain render output")
        dependencies = []
        if args.command == "scene":
            _, receipt = load_json(args.scene)
            dependencies.append(receipt)
            scene_path, render_output = receipt["path"], output
        else:
            data = Path(args.client_data_dir).resolve()
            reader = ClientAssetReader(data, archive_paths=[data / name for name in STOCK_PRECEDENCE],
                                       stormlib_path=args.stormlib)
            if args.command == "treatment":
                base, base_receipt = load_json(args.base_scene)
                design, design_receipt = load_json(args.design)
                dependencies.extend((base_receipt, design_receipt))
                if output / "scene.json" in (Path(base_receipt["path"]), Path(design_receipt["path"])):
                    raise ValueError("output would overwrite an original base scene or editable treatment")
                validate_treatment(design, base)
                scene = prepare_cave_treatment(base_receipt["path"], reader, output, design["placements"],
                    lights=design.get("lights", design.get("lighting")),
                    material_treatment=design.get("material_treatment"), asset_budget=args.asset_budget,
                    treatment_id=design.get("id"), wmo_material_overrides=design.get("wmo_material_overrides"))
            else:
                saved, receipt = load_json(args.cameras_json)
                dependencies.append(receipt)
                if output / "scene.json" == Path(receipt["path"]):
                    raise ValueError("output would overwrite the original camera input")
                cameras = saved["cameras"] if isinstance(saved, dict) else saved
                scene = prepare_cave(reader, args.wmo, output, cameras, decorations=args.decorations,
                    decoration_set=args.decoration_set, decoration_budget=args.decoration_budget,
                    source_profile="stock Wrath archives, explicit precedence; no custom patches or live placement")
            scene_path, render_output = scene["path"], output / "renders"
        rendered = render_scene(scene_path, render_output, blender_path=args.blender, addon_path=args.addon,
            engine=args.engine, width=args.width, height=args.height, samples=args.samples,
            timeout=args.timeout, save_blend=not args.no_blend)
        for dependency in dependencies:
            if hashlib.sha256(Path(dependency["path"]).read_bytes()).hexdigest() != dependency["sha256"]:
                raise ValueError("an original scene, camera input or editable treatment changed during regeneration")
        context = {"inputs": dependencies, "inspector_dir": inspector,
                   "server_data_dir_context_only": str(data_dir) if data_dir else None}
        receipt = atomic_json(render_output / "regeneration-receipt.json", context)
        print(json.dumps({"status": "rendered", "scene": scene_path, "result": rendered["artifact"]["path"],
            "regeneration_receipt": receipt, "source_assets_unchanged": True, "runtime_validated": False,
            "authoritative_geometry": False, "warnings": len(rendered["warnings"]),
            "missing": len(rendered["missing"]), "captures": [{"view": row["name"], "path": row["path"],
                "sha256": row["sha256"]} for row in rendered["captures"]]}, allow_nan=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "reason": str(exc)}, allow_nan=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
