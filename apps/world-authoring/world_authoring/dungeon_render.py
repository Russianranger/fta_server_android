"""Render reimported native dungeon bytes, including their actual embedded poses."""

import hashlib
import json
from pathlib import Path

from .cave_render import prepare_cave
from .cave_store import canonical
from .dungeon_design import build_dungeon_mesh
from .dungeon_package import isolated_path
from .library import atomic_json
from .native_dungeon import NativeOverlayReader


def verify_render_plan(plan, export_receipt):
    """Bind camera/scene labels to the exact exported design before any preparation."""
    path = isolated_path(export_receipt["design_path"])
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != export_receipt["design_sha256"]:
        raise ValueError("native render design differs from its export receipt")
    design = json.loads(data)
    if "plan_sha256" in design:
        if hashlib.sha256(canonical(plan).encode("utf-8")).hexdigest() != design["plan_sha256"]:
            raise ValueError("render plan differs from the exact exported design plan")
    else:
        # Earlier immutable designs lack the full-plan binding. Check actual
        # components, deriving geometry only for this legacy compatibility path.
        pairs = (("objects", "placements"), ("cameras", "cameras"), ("lights", "render_lights"),
                 ("materials", "materials"), ("id", "id"), ("name", "name"))
        if any(canonical(plan[left]) != canonical(design[right]) for left, right in pairs):
            raise ValueError("legacy render plan components differ from the exported design")
        if build_dungeon_mesh(plan)["id"] != design["geometry_id"]:
            raise ValueError("legacy render plan geometry differs from the exported design")
    if plan["geometry_id"] != design["geometry_id"]:
        raise ValueError("render plan geometry label differs from the exported design")
    return design


def prepare_native_dungeon_render(plan, export_receipt, stock_reader, output_dir, *, map_id=None):
    output = isolated_path(output_dir)
    if output.exists():
        raise ValueError("dungeon captures are immutable; select a fresh output directory")
    verify_render_plan(plan, export_receipt)
    output.mkdir(parents=True, exist_ok=True)
    payload = isolated_path(export_receipt["payload_root"])
    for record in export_receipt["files"]:
        path = Path(record["path"]).resolve()
        if payload not in path.parents or hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("exported native dungeon input differs from its accepted receipt")
    reader = NativeOverlayReader(payload, stock_reader)
    fixtures = [{"name": row["name"], "position_server": row["position_server"],
                 "power": row["blender_power_watts"], "radius": row["radius_yards"], "color": row["color"]}
                for row in plan["lights"]]
    prepared = prepare_cave(reader, export_receipt["wmo_member"], output, plan["cameras"],
                            decorations=True, decoration_budget=256,
                            source_profile="new generated native WMO and embedded MODD, with attributed stock assets",
                            lights={"mode": "authored local diagnostic fixtures", "fixtures": fixtures})
    scene = json.loads(Path(prepared["path"]).read_text(encoding="utf-8"))
    if scene["missing"] or len(scene["assets"]) - 1 != len(plan["objects"]):
        raise ValueError("native roundtrip render did not prepare every authored embedded prop")
    scene.update({"kind": "world-authoring-generated-native-dungeon", "geometry_origin": "authored_dungeon",
                  "map_id": map_id, "dungeon_plan_id": plan["id_evidence"],
                  "authored_geometry_id": plan["geometry_id"], "native_export_id": export_receipt["id"],
                  "diagnostic_roof_material_id": 2})
    by_name = {row["name"]: row for row in plan["cameras"]}
    for camera in scene["cameras"]:
        original = by_name[camera["name"]]
        for key in ("projection", "orthographic_span_yards", "hide_roof_for_diagnostic", "floor_measurements"):
            if key in original:
                camera[key] = original[key]
    scene["limitations"] = [
        "Images reimport the generated native WMO and MODD bytes; they are diagnostic representations.",
        "Native client visibility, collision, Detour reachability and actor traversal remain untested.",
        "The top-down camera hides only roof material 2 and uses an explicit diagnostic fill light.",
        "All player-height views retain the exported roof and authored static prop poses.",
        "Blender local fixtures approximate authored lighting; native MOLT is separately recorded in export evidence.",
        "Static first-SKIN M2s omit particles, animation, client shaders, fog and baked WMO illumination."]
    return atomic_json(output / "scene.json", scene)
