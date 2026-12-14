"""Editable design scenes and immutable local revisions, independent of ADTs."""

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

from .library import atomic_json, local_root, stable_id, timestamp, validate_id


STAGES = ("plan", "preview", "working", "revision", "validated", "presented", "approved")
CANONICAL_FRAME = "server_axes_yards"


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _vector(value, name):
    if not isinstance(value, (list, tuple)) or len(value) != 3 or not all(_number(v) for v in value):
        raise ValueError(name + " requires three finite coordinates")


def validate_camera(camera):
    if camera.get("coordinate_frame") != CANONICAL_FRAME:
        raise ValueError("camera must use canonical server X/Y/Z axes in yards")
    for key in ("eye", "target", "up"):
        _vector(camera.get(key), "camera " + key)
    direction = [camera["target"][k] - camera["eye"][k] for k in range(3)]
    cross = [direction[1] * camera["up"][2] - direction[2] * camera["up"][1],
             direction[2] * camera["up"][0] - direction[0] * camera["up"][2],
             direction[0] * camera["up"][1] - direction[1] * camera["up"][0]]
    if sum(v * v for v in cross) < 1e-10:
        raise ValueError("camera view direction and up vector must not be parallel or zero")
    if camera.get("projection") not in ("perspective", "orthographic"):
        raise ValueError("camera projection must be perspective or orthographic")
    if camera["projection"] == "perspective" and not (
            _number(camera.get("fov_degrees")) and 10 <= camera["fov_degrees"] <= 120):
        raise ValueError("perspective camera needs a field of view between 10 and 120 degrees")
    if camera["projection"] == "orthographic" and not (
            _number(camera.get("span_yards")) and camera["span_yards"] > 0):
        raise ValueError("orthographic camera needs a positive span")


def terrain_height(terrain, x, y):
    """Evaluate deliberate broad design forms; no random noise or live geometry claim."""
    height = terrain.get("base_height", 0) + x * terrain.get("gradient_x", 0) + y * terrain.get("gradient_y", 0)
    for form in terrain.get("forms", []):
        dx, dy = (x - form["center"][0]) / form["radius_x"], (y - form["center"][1]) / form["radius_y"]
        height += form["height_yards"] * math.exp(-0.5 * (dx * dx + dy * dy))
    return height


def height_field(terrain, bounds, resolution=21):
    samples = []
    for ix in range(resolution):
        x = bounds["min_x"] + (bounds["max_x"] - bounds["min_x"]) * ix / (resolution - 1)
        for iy in range(resolution):
            y = bounds["min_y"] + (bounds["max_y"] - bounds["min_y"]) * iy / (resolution - 1)
            samples.append({"id": f"height-{ix}-{iy}", "x": x, "y": y, "z": terrain_height(terrain, x, y)})
    return {"resolution": [resolution, resolution], "bounds": dict(bounds), "samples": samples,
            "evidence_basis": "generated local scene geometry; independent of source ADT and live terrain"}


def camera_rig(bounds, terrain, focal_position=None):
    width, height = bounds["max_x"] - bounds["min_x"], bounds["max_y"] - bounds["min_y"]
    x, y = (bounds["min_x"] + bounds["max_x"]) / 2, (bounds["min_y"] + bounds["max_y"]) / 2
    span, floor = max(width, height), terrain_height(terrain, x, y)
    focal = list(focal_position or [x + span * 0.2, y - span * 0.15, floor + 5])
    poses = [("overhead", [x, y, floor + span], [x, y, floor], [1, 0, 0], "orthographic"),
             ("elevated_three_quarter", [x - span * 0.7, y - span * 0.7, floor + span * 0.6],
              [x, y, floor], [0, 0, 1], "perspective")]
    for name, px, py in (("player_entrance", x - width * 0.43, y + height * 0.3),
                         ("player_center", x - width * 0.06, y + height * 0.04),
                         ("landmark_approach", x - width * 0.28, y + height * 0.22)):
        poses.append((name, [px, py, terrain_height(terrain, px, py) + 1.7], focal, [0, 0, 1], "perspective"))
    result = []
    for name, eye, target, up, projection in poses:
        camera = {"name": name, "coordinate_frame": CANONICAL_FRAME, "eye": eye, "target": target, "up": up,
                  "projection": projection, "fov_degrees": 60, "span_yards": span * 1.1,
                  "standing_floor_verified": False, "repeatability": "fixed pose; renderer receipt still required"}
        validate_camera(camera)
        camera["id"] = stable_id("camera", camera)
        result.append(camera)
    return result


def validate_scene(scene):
    validate_id(scene.get("id"))
    if scene.get("schema_version") != 1 or scene.get("coordinate_frame") != CANONICAL_FRAME:
        raise ValueError("scene requires schema version 1 and the canonical server-axis yard frame")
    if scene.get("publication_allowed") is not False or scene.get("active_world_mutation_allowed") is not False:
        raise ValueError("this scene model cannot authorize publication or active-world mutation")
    bounds = scene.get("bounds", {})
    if not all(_number(bounds.get(key)) for key in ("min_x", "max_x", "min_y", "max_y")):
        raise ValueError("scene bounds must be finite")
    for axis in ("x", "y"):
        if not 1 <= bounds[f"max_{axis}"] - bounds[f"min_{axis}"] <= 300:
            raise ValueError("initial scene dimensions must remain between 1 and 300 yards")
    if scene.get("stage", "plan") not in STAGES:
        raise ValueError("unknown local authoring stage")
    ids = set()
    for row in scene.get("objects", []):
        validate_id(row["id"])
        if row["id"] in ids:
            raise ValueError("scene object IDs must be unique")
        ids.add(row["id"])
        _vector(row.get("position"), "object position")
        _vector(row.get("rotation_degrees"), "object rotation")
        if not _number(row.get("scale")) or row["scale"] <= 0:
            raise ValueError("object scale must be positive")
    for road in scene.get("roads", []):
        if len(road.get("points", [])) < 2 or not _number(road.get("width_yards")) or road["width_yards"] <= 0:
            raise ValueError("road needs two or more points and a positive width")
        for point in road["points"]:
            _vector(point, "road point")
    for camera in scene.get("cameras", []):
        validate_camera(camera)
    json.dumps(scene, allow_nan=False)
    return scene


def _object(identifier, role, x, y, terrain, yaw, radius, height, scale=1):
    return {"id": identifier, "role": role, "asset_slot": role, "asset_id": None,
            "position": [x, y, terrain_height(terrain, x, y)], "rotation_degrees": [0, 0, yaw], "scale": scale,
            "proxy_dimensions_yards": {"radius": radius, "height": height},
            "evidence_basis": "deliberate planned placement; proxy dimensions do not certify a client asset"}


def create_exercise_plans():
    """Three original small design constructions, pending real-asset rendering and comparison."""
    specs = [
        ("wilderness", "Offset Foothill Clearing", 100,
         {"base_height": 2, "gradient_x": 0.02, "forms": [
             {"center": [24, -18], "radius_x": 31, "radius_y": 19, "height_yards": 9},
             {"center": [-27, 30], "radius_x": 23, "radius_y": 16, "height_yards": 4},
             {"center": [-5, -2], "radius_x": 20, "radius_y": 38, "height_yards": -3}]},
         ["ref-classic-goldshire", "ref-classic-astranaar", "ref-tbc-garadar"]),
        ("road-landmark", "Bent Road and Weathered Watch", 200,
         {"base_height": 3, "gradient_x": 0.025, "forms": [
             {"center": [62, -38], "radius_x": 32, "radius_y": 41, "height_yards": 7},
             {"center": [-62, -47], "radius_x": 25, "radius_y": 35, "height_yards": 5}]},
         ["ref-classic-goldshire", "ref-classic-kargath", "ref-wrath-westguard"]),
        ("camp", "Foothill Survey Camp", 150,
         {"base_height": 3, "gradient_x": 0.01, "forms": [
             {"center": [50, -43], "radius_x": 24, "radius_y": 38, "height_yards": 4},
             {"center": [-34, -54], "radius_x": 28, "radius_y": 17, "height_yards": 3}]},
         ["ref-classic-thorium-point", "ref-tbc-thrallmar", "ref-wrath-westfall-brigade"]),
    ]
    scenes = []
    for kind, name, span, terrain, references in specs:
        bounds = {"min_x": -span / 2, "max_x": span / 2, "min_y": -span / 2, "max_y": span / 2}
        scene = {"schema_version": 1, "id": "scene-" + kind, "name": name, "exercise": kind,
            "stage": "plan", "coordinate_frame": CANONICAL_FRAME,
            "world_assignment": None, "origin_server": [0, 0, 0], "bounds": bounds,
            "terrain": terrain, "height_field": height_field(terrain, bounds), "roads": [], "objects": [],
            "reference_ids": references, "style_intent": "Classic composition; other eras are comparison references",
            "palette": {"status": "selection_required", "reference_ids": references, "asset_ids": [],
                        "unknowns": ["Real model and texture palette must be selected "
                                     "and verified before publication."]},
            "primary_focal_object_id": None, "negative_space_intent": "keep an offset traversable central opening",
            "publication_allowed": False, "active_world_mutation_allowed": False,
            "visual_proof": {"rendered_with_actual_assets": False, "reference_compared": False},
            "validation": {"collision": "unknown", "navigation": "unknown", "in_game": "not_applied"},
            "unknowns": ["Designed geometry is a local intermediate construction, not a modified ADT.",
                         "Proxy rendering cannot establish WoW style, real-asset collision, or navigation."]}
        if kind == "wilderness":
            positions = [(-34, 20, 17), (-26, 30, 73), (-38, 36, 136), (-15, 33, 204), (31, -31, 288),
                         (38, -20, 32), (25, -37, 112), (41, -35, 221), (-31, -25, 154)]
            scene["objects"] = [_object(f"tree-{i}", "vegetation", x, y, terrain, yaw, 3, 13, 0.9 + i % 3 * 0.12)
                                for i, (x, y, yaw) in enumerate(positions)]
            scene["objects"].extend([_object("rock-0", "rocks", 28, -10, terrain, 38, 4, 3),
                                      _object("rock-1", "rocks", 32, -5, terrain, 113, 2, 1.8)])
        if kind == "road-landmark":
            xy = [(-85, 65), (-61, 41), (-28, 32), (4, 2), (48, -6), (81, -26)]
            scene["roads"] = [{"id": "road-approach", "width_yards": 7,
                               "points": [[x, y, terrain_height(terrain, x, y)] for x, y in xy],
                               "texture_asset_id": None, "basis": "designed road centerline; collision unverified"}]
            scene["objects"] = [_object("landmark-watch", "primary_wmo", 67, -32, terrain, 31, 7, 18),
                                 _object("rock-frame", "rocks", -37, 48, terrain, 108, 5, 4),
                                 _object("roadside-prop", "props", 30, 1, terrain, 192, 2, 2.5)]
            scene["primary_focal_object_id"] = "landmark-watch"
        if kind == "camp":
            layout = [("shelter-0", "secondary_wmo", 25, -29, 35, 6, 7),
                      ("shelter-1", "secondary_wmo", 31, 18, 208, 5, 6),
                      ("shelter-2", "secondary_wmo", -13, 30, 145, 5, 6),
                      ("workshop", "primary_wmo", 42, -1, 277, 7, 10),
                      ("campfire", "props", 10, -4, 12, 2, 2),
                      ("supplies-0", "props", 31, -22, 63, 2, 2),
                      ("supplies-1", "props", 34, -19, 105, 1.5, 1.8)]
            scene["objects"] = [_object(identifier, role, x, y, terrain, yaw, radius, height)
                                for identifier, role, x, y, yaw, radius, height in layout]
            xy = [(-66, 33), (-35, 15), (-9, 9), (9, -2)]
            scene["roads"] = [{"id": "road-camp-entrance", "width_yards": 5,
                               "points": [[x, y, terrain_height(terrain, x, y)] for x, y in xy],
                               "texture_asset_id": None, "basis": "designed approach; real entrances unverified"}]
            scene["primary_focal_object_id"] = "workshop"
        focal = next((row for row in scene["objects"] if row["id"] == scene["primary_focal_object_id"]), None)
        target = ([*focal["position"][:2], focal["position"][2] + focal["proxy_dimensions_yards"]["height"] * 0.6]
                  if focal else None)
        scene["cameras"] = camera_rig(bounds, terrain, target)
        scenes.append(validate_scene(scene))
    return scenes


class SceneStore:
    def __init__(self, directory):
        self.directory = local_root(directory)

    def _manifest(self, identifier):
        return self.directory / "scenes" / validate_id(identifier) / "scene.json"

    def create(self, scene):
        validate_scene(scene)
        if self._manifest(scene["id"]).exists():
            raise FileExistsError("scene already exists; append a revision to preserve earlier work")
        return self.save_revision(scene, "plan", reason="initial independent design construction")

    def save_revision(self, scene, stage="revision", reason="local design revision"):
        validate_scene(scene)
        if stage not in STAGES or stage == "approved":
            raise ValueError("use a local authoring stage; approval needs an explicit approval receipt")
        path = self._manifest(scene["id"])
        manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
            "schema_version": 1, "id": scene["id"], "revisions": [], "approved_revision": None,
            "publication_allowed": False, "active_world_mutation_allowed": False}
        value = deepcopy(scene)
        value["stage"] = stage
        revision_id = stable_id("revision", value)
        previous = manifest.get("current_revision")
        existing = next((row for row in manifest["revisions"] if row["id"] == revision_id), None)
        if existing:
            return existing
        revision_path = path.parent / "revisions" / (revision_id + ".json")
        if revision_path.exists():
            raise ValueError("immutable revision already exists outside the manifest")
        artifact = atomic_json(revision_path, value)
        revision = {"id": revision_id, "sequence": len(manifest["revisions"]) + 1, "stage": stage,
                    "previous_revision": previous, "reason": str(reason), "created_at": timestamp(), **artifact}
        manifest["revisions"].append(revision)
        manifest["current_revision"] = revision_id
        manifest["previous_revision"] = previous
        atomic_json(path, manifest)
        return revision

    def load(self, identifier, revision_id=None):
        path = self._manifest(identifier)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        revision_id = revision_id or manifest["current_revision"]
        revision = next((row for row in manifest["revisions"] if row["id"] == revision_id), None)
        if not revision:
            raise KeyError(revision_id)
        source = Path(revision["path"]).resolve()
        if (self.directory not in source.parents or
                hashlib.sha256(source.read_bytes()).hexdigest() != revision["sha256"]):
            raise ValueError("scene revision is outside the local store or its bytes changed")
        return validate_scene(json.loads(source.read_text(encoding="utf-8")))

    def approve(self, identifier, revision_id, approval):
        if (not isinstance(approval, dict) or approval.get("user_authorized") is not True or
                not approval.get("approved_by")):
            raise ValueError("approval requires a direct user authorization receipt and named approver")
        self.load(identifier, revision_id)
        path = self._manifest(identifier)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["approved_revision"] = revision_id
        manifest["approval"] = dict(deepcopy(approval), recorded_at=timestamp(), scope="local_scene_revision_only")
        atomic_json(path, manifest)
        return {"approved_revision": revision_id, "publication_allowed": False,
                "active_world_mutation_allowed": False, "approval": manifest["approval"]}


IntermediateSceneModel = SceneStore
