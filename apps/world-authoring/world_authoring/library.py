"""Local, evidence-first environmental references; selection is not completed study."""

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


SCALES = {"macro": 1000, "meso": 300, "micro": 60}
PALETTE_ROLES = ("primary_wmo", "secondary_wmo", "major_m2", "vegetation", "rocks", "props", "textures",
                 "water", "effects")
# These are selection topics to investigate, not measured biome or cultural classifications.
REFERENCE_SELECTION = (
    ("classic", "goldshire", "safe", 106, "Goldshire and its ordinary approaches", "forest,village,roads,peaceful"),
    ("classic", "astranaar", "taxi", 28, "Astranaar and forest edges", "forest,village,roads,vegetation"),
    ("classic", "gadgetzan", "taxi", 40, "Gadgetzan desert approaches", "desert,settlement,negative_space"),
    ("classic", "kargath", "taxi", 21, "Kargath Badlands shelves", "badlands,camp,passes,roads"),
    ("classic", "ironforge", "taxi", 6, "Ironforge entrance and interior", "mountains,city,architecture,caves"),
    ("classic", "stonard", "taxi", 56, "Stonard swamp settlement", "swamp,camp,vegetation,roads"),
    ("classic", "booty-bay", "taxi", 18, "Booty Bay coastline", "coastline,settlement,vertical_layers"),
    ("classic", "thorium-point", "taxi", 74, "Thorium Point industrial terrain", "volcanic,industrial,props"),
    ("classic", "lights-hope", "taxi", 67, "Light's Hope and surrounding damaged land", "corrupted,ruins,quest_hub"),
    ("tbc", "thrallmar", "taxi", 99, "Thrallmar military layout", "military_camp,stronghold,roads"),
    ("tbc", "honor-hold", "taxi", 100, "Honor Hold approach and defenses", "stronghold,roads,landmark"),
    ("tbc", "telredor", "taxi", 117, "Telredor and marsh floor", "swamp,vegetation,vertical_layers"),
    ("tbc", "garadar", "taxi", 120, "Garadar and rolling plains", "open_plains,village,hills"),
    ("tbc", "allerian", "taxi", 121, "Allerian forest stronghold", "forest,stronghold,roads"),
    ("tbc", "area-52", "taxi", 122, "Area 52 and broken surrounding terrain", "corrupted,settlement,props"),
    ("tbc", "shadowmoon", "taxi", 123, "Shadowmoon Village and hostile landscape", "corrupted,volcanic,camp"),
    ("tbc", "shattrath", "taxi", 128, "Shattrath city spaces", "city,ruins,quest_hub,architecture"),
    ("tbc", "caverns-time", "taxi", 143, "Caverns of Time entrance sequence", "caves,dungeon_entrance,landmark"),
    ("wrath", "valgarde", "taxi", 183, "Valgarde fjord approach", "coastline,settlement,landmark"),
    ("wrath", "westguard", "taxi", 185, "Westguard Keep and mountain approaches", "mountains,passes,military_camp"),
    ("wrath", "warsong-hold", "taxi", 257, "Warsong Hold and tundra", "tundra,stronghold,open_plains"),
    ("wrath", "westfall-brigade", "taxi", 255, "Westfall Brigade forest camp", "forest,military_camp,props"),
    ("wrath", "moaki", "taxi", 294, "Moa'ki coastal village", "coastline,village,peaceful"),
    ("wrath", "wyrmrest", "taxi", 252, "Wyrmrest landmark approaches", "tundra,landmark,roads"),
    ("wrath", "dalaran", "taxi", 310, "Dalaran plazas and transitions", "city,architecture,quest_hub"),
    ("wrath", "k3", "taxi", 320, "K3 mountain camp and pass", "mountains,passes,camp"),
    ("wrath", "argent-stand", "taxi", 304, "Argent Stand and Zul'Drak ruins", "ruins,quest_hub,roads"),
)


def stable_id(prefix, value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return prefix + "-" + hashlib.sha256(encoded).hexdigest()[:20]


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def validate_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,100}", value):
        raise ValueError("local record ID must contain only lowercase letters, digits, dot, dash or underscore")
    return value


def local_root(directory):
    path = Path(directory).resolve()
    repository = next((parent for parent in Path(__file__).resolve().parents
                       if (parent / "AGENTS.md").is_file() and (parent / "src/server").is_dir()),
                      Path("C:/AzerothCore/Burning_ Legacy_Server/AzerothCore-wotlk-with-NPCBots"))
    if path == repository or repository in path.parents:
        raise ValueError("authoring research must remain outside the server repository")
    normalized = str(path).replace("\\", "/").casefold()
    for protected in ("/chromiecraft_3.3.5a", "/desktop/dinklepack/data"):
        if protected in normalized:
            raise ValueError("authoring research must remain outside active client and server DataDir")
    path.mkdir(parents=True, exist_ok=True)
    return path


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".authoring-", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {"path": str(path), "sha256": hashlib.sha256(data).hexdigest()}


def bounds_at(position, span):
    x, y = position[:2]
    return {"min_x": x - span / 2, "max_x": x + span / 2,
            "min_y": y - span / 2, "max_y": y + span / 2}


def reference_candidates(catalog):
    """Resolve selected anchors from the actual extracted DBC catalog."""
    references, missing = [], []
    for expansion, slug, kind, anchor_id, name, topics in REFERENCE_SELECTION:
        row = (catalog.taxis if kind == "taxi" else catalog.graveyards).get(anchor_id)
        if not row:
            missing.append({"selection": slug, "source_kind": kind, "anchor_id": anchor_id})
            continue
        source = next((source for source in catalog.sources if Path(source["path"]).name == row["source"]), {})
        identifier = f"ref-{expansion}-{slug}"
        evidence_id = f"dbc:{row['source']}:{anchor_id}"
        studies = {scale: {"scale": scale, "status": "pending", "query": {
            "map_id": row["map_id"], "bounds": bounds_at(row["position"], span), "coordinate_units": "yards"},
            "measurements": {}, "evidence_artifacts": [], "observations": [], "captures": [], "cameras": []}
                   for scale, span in SCALES.items()}
        references.append({"schema_version": 1, "id": identifier, "name": name, "expansion": expansion,
            "selection_topics": topics.split(","), "selection_topic_basis": "curated questions; not measured labels",
            "biome": {"value": None, "confidence": "unknown", "evidence_ids": []},
            "faction_style": {"value": None, "confidence": "unknown", "evidence_ids": []},
            "anchor": {"map_id": row["map_id"], "position_server": list(row["position"]),
                       "name": row["name"], "confidence": "verified_dbc_record", "evidence_ids": [evidence_id]},
            "sources": [{"evidence_id": evidence_id, **source}], "studies": studies,
            "asset_palette": {role: [] for role in PALETTE_ROLES}, "lessons": [], "created_at": timestamp(),
            "status": "selected_for_study", "full_zone_studied": False, "publication_allowed": False,
            "unknowns": ["DBC anchor height is not a verified standing/camera surface.",
                         "Macro window is bounded local context; whole-zone geography remains unstudied.",
                         "Visual composition, textures, assets and player traversal require actual evidence."]})
    return references, missing


def _summary(record):
    return {"id": record["id"], "name": record["name"], "expansion": record["expansion"],
            "map_id": record["anchor"]["map_id"], "selection_topics": record["selection_topics"],
            "status": record["status"],
            "study_status": {key: value["status"] for key, value in record["studies"].items()},
            "captured_views": sum(len(value["captures"]) for value in record["studies"].values()),
            "physical_evidence_count": sum(len(value["evidence_artifacts"]) for value in record["studies"].values()),
            "detail_retrieval": f"get_reference('{record['id']}')"}


class EnvironmentReferenceLibrary:
    def __init__(self, directory):
        self.directory = local_root(directory)

    def _path(self, identifier):
        return self.directory / "references" / (validate_id(identifier) + ".json")

    def _save(self, record):
        atomic_json(self._path(record["id"]), record)
        records = [json.loads(path.read_text(encoding="utf-8"))
                   for path in sorted((self.directory / "references").glob("*.json"))]
        atomic_json(self.directory / "index.json", {"schema_version": 1,
            "library": "Environment Reference Library", "references": [_summary(row) for row in records],
            "publication_allowed": False, "updated_at": timestamp()})

    def seed(self, catalog):
        references, missing = reference_candidates(catalog)
        added = []
        for record in references:
            if not self._path(record["id"]).exists():
                self._save(record)
                added.append(record["id"])
        return {"selected_count": len(references), "added_ids": added, "missing_anchors": missing,
                "status": "references_selected; visual and physical studies remain evidence-dependent"}

    def list_references(self, expansion=None, topic=None, limit=30):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("reference limit must be 1–100")
        path = self.directory / "index.json"
        rows = json.loads(path.read_text(encoding="utf-8"))["references"] if path.exists() else []
        selected = [row for row in rows if (expansion is None or row["expansion"] == expansion) and
                    (topic is None or topic in row["selection_topics"])]
        return {"items": selected[:limit], "total": len(selected), "truncated": len(selected) > limit}

    def get_reference(self, identifier, detail="full"):
        record = json.loads(self._path(identifier).read_text(encoding="utf-8"))
        if detail == "summary":
            return _summary(record)
        if detail in SCALES:
            return {"id": record["id"], "name": record["name"], "anchor": record["anchor"],
                    "study": record["studies"][detail], "asset_palette": record["asset_palette"]}
        if detail != "full":
            raise ValueError("detail must be summary, full, macro, meso or micro")
        return record

    def _study(self, identifier, scale):
        if scale not in SCALES:
            raise ValueError("scale must be macro, meso or micro")
        record = self.get_reference(identifier)
        return record, record["studies"][scale]

    def _evidence(self, identifier, scale, kind, value, original_path=None):
        evidence_id = stable_id("evidence", {"kind": kind, "value": value})
        path = self.directory / "evidence" / validate_id(identifier) / scale / (evidence_id + ".json")
        artifact = atomic_json(path, value)
        return dict(artifact, id=evidence_id, kind=kind, original_path=str(original_path) if original_path else None)

    def ingest_region_report(self, identifier, scale, report, evidence_path=None):
        record, study = self._study(identifier, scale)
        if report.get("mode") != "region" or report.get("query", {}).get("map_id") != record["anchor"]["map_id"]:
            raise ValueError("region evidence must use the selected reference map")
        artifact = self._evidence(identifier, scale, "region_understanding", report, evidence_path)
        stable = report.get("source_snapshot", {}).get("stable") is True
        terrain, occupancy = report.get("terrain", {}), report.get("occupancy", {})
        study["measurements"]["region"] = {"confidence": "sampled" if stable else "unknown",
            "evidence_ids": [artifact["id"]], "actual_query": report["query"],
            "terrain_statistics": terrain.get("statistics"), "water": terrain.get("water"),
            "mmap_coverage": terrain.get("navigation_coverage"), "recorded_occupancy": occupancy.get("counts"),
            "runtime_status": report.get("runtime_validation", {}).get("status", "unknown"),
            "source_snapshot": report.get("source_snapshot"), "in_game_compared":
                report.get("runtime_verification", {}).get("in_game_compared") is True}
        if not any(row["id"] == artifact["id"] for row in study["evidence_artifacts"]):
            study["evidence_artifacts"].append(artifact)
        study["status"] = "physical_measured_visual_pending" if stable else "physical_snapshot_unverified"
        record["status"] = "study_in_progress"
        self._save(record)
        return artifact

    def ingest_source_metrics(self, identifier, scale, metrics, evidence_path=None):
        record, study = self._study(identifier, scale)
        artifact = self._evidence(identifier, scale, "source_adt_measurements", metrics, evidence_path)
        concise = {key: deepcopy(metrics.get(key)) for key in (
            "status", "terrain", "textures", "placement_summary", "limits", "sources", "source", "unknowns")
                   if key in metrics}
        study["measurements"]["source_adt"] = {"evidence_ids": [artifact["id"]], "summary": concise,
            "confidence": "measured_source" if metrics.get("status") in ("available", "measured") else "unknown"}
        if not any(row["id"] == artifact["id"] for row in study["evidence_artifacts"]):
            study["evidence_artifacts"].append(artifact)
        record["status"] = "study_in_progress"
        self._save(record)
        return artifact

    def read_evidence(self, identifier, evidence_id):
        record = self.get_reference(identifier)
        artifact = next((row for study in record["studies"].values() for row in study["evidence_artifacts"]
                         if row["id"] == evidence_id), None)
        if not artifact:
            raise KeyError(evidence_id)
        path = Path(artifact["path"]).resolve()
        if self.directory not in path.parents or hashlib.sha256(path.read_bytes()).hexdigest() != artifact["sha256"]:
            raise ValueError("stored evidence is outside the library or its bytes changed")
        return json.loads(path.read_text(encoding="utf-8"))

    def save_camera(self, identifier, scale, camera):
        from .scene import validate_camera
        validate_camera(camera)
        record, study = self._study(identifier, scale)
        camera = dict(deepcopy(camera), id=stable_id("camera", camera))
        if not any(row["id"] == camera["id"] for row in study["cameras"]):
            study["cameras"].append(camera)
        self._save(record)
        return camera["id"]

    def record_capture(self, identifier, scale, camera_id, image_path, renderer, camera_verified=False):
        from PIL import Image
        record, study = self._study(identifier, scale)
        if not any(row["id"] == camera_id for row in study["cameras"]):
            raise ValueError("capture must reference a saved repeatable camera")
        path = Path(image_path).resolve()
        with Image.open(path) as image:
            image.verify()
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        capture_id = stable_id("capture", [camera_id, digest, renderer])
        destination = self.directory / "captures" / identifier / (capture_id + path.suffix.lower())
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            destination.write_bytes(data)
        capture = {"id": capture_id, "camera_id": camera_id, "path": str(destination), "sha256": digest,
                   "renderer": str(renderer), "camera_pose_verified": camera_verified is True,
                   "confidence": "captured_pixels; pose_verified" if camera_verified else
                                 "captured_pixels; pose_unknown",
                   "geometry_validation": "independent World Inspector/runtime evidence required",
                   "recorded_at": timestamp()}
        if not any(row["id"] == capture_id for row in study["captures"]):
            study["captures"].append(capture)
        self._save(record)
        return capture

    def record_observation(self, identifier, scale, text, kind, confidence, evidence_ids):
        record, study = self._study(identifier, scale)
        if kind not in ("visual", "design_hypothesis", "literature") or not isinstance(text, str) or not text.strip():
            raise ValueError("observation needs text and visual, design_hypothesis or literature kind")
        known = {row["id"] for row in study["captures"] + study["evidence_artifacts"]}
        if kind == "visual" and (not evidence_ids or not any(row["id"] in evidence_ids for row in study["captures"])):
            raise ValueError("a visual observation requires an actual registered capture")
        if kind != "literature" and (not evidence_ids or not set(evidence_ids) <= known):
            raise ValueError("observation evidence must belong to this reference study")
        if confidence not in ("observed", "possible", "unknown", "not_measured"):
            raise ValueError("observation confidence must remain explicit")
        value = {"text": text.strip(), "kind": kind, "confidence": confidence, "evidence_ids": list(evidence_ids),
                 "basis": "visual interpretation" if kind == "visual" else "unverified design proposition"}
        value["id"] = stable_id("observation", value)
        if not any(row["id"] == value["id"] for row in study["observations"]):
            study["observations"].append(value)
        self._save(record)
        return value

    def add_palette_asset(self, identifier, role, asset):
        if role not in PALETTE_ROLES:
            raise ValueError("unknown asset palette role")
        record = self.get_reference(identifier)
        if not isinstance(asset.get("asset_path"), str) or not asset.get("evidence_ids") or not asset.get("confidence"):
            raise ValueError("palette asset needs a source path, evidence IDs and explicit confidence")
        value = dict(deepcopy(asset), id=stable_id("asset", asset["asset_path"].replace("\\", "/").casefold()))
        if not any(row["id"] == value["id"] for row in record["asset_palette"][role]):
            record["asset_palette"][role].append(value)
        self._save(record)
        return value
