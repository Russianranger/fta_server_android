"""Self-contained top-down diagnostics with traceable measurement records.

Rendered cells approximate the sampled region. The SVG is never geometry, a
runtime traversal certificate, or an editing surface. No external code loads.
"""

import hashlib
import html
import json
import math
from pathlib import Path


LAYERS = (
    ("elevation", "Elevation", "physical", "MAP sample heights; cell means, never a continuous surface"),
    ("slope", "Slope", "physical", "Maximum sampled/local-plane angle, in degrees"),
    ("segmentation", "Terrain segmentation", "physical", "Connected sampled terrain classes"),
    ("barriers", "Steep barriers", "physical", "Steep cells and measured shared edges; impassability unverified"),
    ("water", "Water", "physical", "Within-cell wet/dry/unknown sample fractions"),
    ("mmap", "MMAP coverage", "physical", "Local supporting polygons; spatial adjacency is not reachability"),
    ("runtime", "Runtime reachability", "runtime", "Native query evidence only; untested space remains unknown"),
    ("structures", "Collision structures", "physical", "VMAP XY bounds; interiors and vertical overlap unknown"),
    ("creature_density", "Creature density", "gameplay", "Recorded origins per 10,000 square yards"),
    ("gameobject_density", "GameObject density", "gameplay", "Recorded origins per 10,000 square yards"),
    ("patrols", "Patrol corridors", "gameplay", "Consecutive configured waypoints; live movement unverified"),
    ("quests", "Quest hints", "gameplay", "Recorded objective-origin envelopes, not complete quest geography"),
    ("hubs", "Service hubs", "gameplay", "Recorded service clusters; settlement identity remains inferred"),
    ("candidates", "Candidate footprints", "candidate", "Sampled actor envelopes and explicit runtime statuses"),
)

CLASS_COLORS = {
    "relatively_flat_terrain": "#82bc92", "gently_sloping_terrain": "#b5c481",
    "sloping_terrain": "#d6ad71", "steep_terrain": "#d57c6f", "rough_terrain": "#a998bc",
    "terrain_hole_area": "#bd78b0", "incomplete_terrain": "#818c98", "unknown_terrain": "#667381",
}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def coordinate_transform(bounds, width=960):
    """Equal scale: +X goes up, +Y left. No unverifiable compass labels."""
    for key in ("min_x", "max_x", "min_y", "max_y"):
        if not _number(bounds.get(key)):
            raise ValueError("visual bounds require finite server-yard coordinates")
    span_x, span_y = bounds["max_x"] - bounds["min_x"], bounds["max_y"] - bounds["min_y"]
    if span_x <= 0 or span_y <= 0:
        raise ValueError("visual bounds must have positive spans")
    scale = width / span_y
    return {"width": width, "height": span_x * scale, "scale": scale, "bounds": dict(bounds),
            "coordinate_units": "server yards", "orientation": "+X upward; +Y leftward"}


def project_point(x, y, transform):
    bounds, scale = transform["bounds"], transform["scale"]
    return (bounds["max_y"] - y) * scale, (bounds["max_x"] - x) * scale


def _rect(row):
    value = row.get("bounds")
    if isinstance(value, dict) and all(_number(value.get(k)) for k in ("min_x", "max_x", "min_y", "max_y")):
        return value
    if (isinstance(value, (list, tuple)) and len(value) == 2 and
            all(isinstance(item, (list, tuple)) and len(item) >= 2 for item in value) and
            all(_number(item[index]) for item in value for index in range(2))):
        return {"min_x": value[0][0], "max_x": value[1][0], "min_y": value[0][1], "max_y": value[1][1]}
    return None


def _position(row):
    if _number(row.get("x")) and _number(row.get("y")):
        return row["x"], row["y"]
    value = row.get("center", row.get("position"))
    if isinstance(value, dict) and _number(value.get("x")) and _number(value.get("y")):
        return value["x"], value["y"]
    if isinstance(value, (list, tuple)) and len(value) >= 2 and all(_number(item) for item in value[:2]):
        return value[0], value[1]
    value = row.get("target", row.get("end"))
    if isinstance(value, dict):
        return _position(value)
    if isinstance(value, (list, tuple)) and len(value) >= 2 and all(_number(item) for item in value[:2]):
        return value[0], value[1]
    return None


def _refs(row):
    values = []
    for key in ("sample_ids", "evidence_ids", "cell_ids", "source_ids", "source_query_ids", "segment_ids"):
        values.extend(row.get(key) or [])
    for key in ("evidence", "sampling", "provenance"):
        if isinstance(row.get(key), dict):
            values.extend(_refs(row[key]))
    for key in ("center_sample_id", "cell_id", "sample_id", "candidate_id", "from_sample_id", "to_sample_id",
                "evidence_id", "runtime_job_id", "source_feature_id", "source_candidate_id"):
        if row.get(key) is not None:
            values.append(row[key])
    return list(dict.fromkeys(str(value) for value in values))


def _safe_json(value):
    # An inert application/json script can still be terminated by HTML parsing.
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            .replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _ramp(value, low, high, first, last):
    fraction = max(0, min(1, (value - low) / (high - low))) if high > low else 0.5
    colors = [round(a + (b - a) * fraction) for a, b in zip(first, last)]
    return "#" + "".join(f"{color:02x}" for color in colors)


def _runtime_state(row):
    if row.get("validation_usable") is False:
        return "unknown", "url(#unknown-hatch)"
    if row.get("blocked_by_dynamic_collision") is True or row.get("dynamic_blocked") is True:
        return "dynamic_blocked", "#ed6c75"
    if row.get("actor_reachable") is True:
        return "actor_reachable", "#62d9ac"
    if row.get("runtime_reachable") is True:
        return "runtime_reachable", "#8fbaf5"
    if row.get("actor_reachable") is False or row.get("runtime_reachable") is False:
        return "tested_unreachable", "#e8a366"
    return "unknown", "url(#unknown-hatch)"


class _Renderer:
    def __init__(self, report, evidence):
        self.report, self.evidence = report, evidence
        self.transform = coordinate_transform(report["query"]["bounds"])
        self.records, self.features = {}, {}
        self.groups = {key: [] for key, *_ in LAYERS}
        self.unknown_counts = {key: 0 for key, *_ in LAYERS}
        self.terrain = report.get("terrain", {})
        self.occupancy = report.get("occupancy", {})
        self.source_usable = report.get("source_snapshot", {}).get("stable") is True
        self._index()

    def record(self, identifier, row):
        key = str(identifier)
        if key not in self.records:
            self.records[key] = row
        return key

    def _index(self):
        for row in self.evidence.get("samples", []):
            self.record(row["id"], row)
        for row in self.terrain.get("cells", []):
            self.record(row["id"], row)
        for row in self.evidence.get("sampling_cells", []):
            key = str(row["id"])
            if key in self.records:
                self.records[key] = dict(self.records[key], sampling_cell=row)
            else:
                self.record(key, row)
        for name in ("segments", "features"):
            for row in self.terrain.get(name, []):
                self.record(row["id"], row)
                if name == "segments":
                    for key in row.get("evidence", {}).get("cell_ids", []):
                        if str(key) in self.records:
                            cell = self.records[str(key)]
                            self.records[str(key)] = dict(cell, segment_ids=cell.get("segment_ids", []) + [row["id"]])
        for name in ("patrol_routes", "quest_footprints", "hub_hints", "structural_clusters", "landmarks"):
            for row in self.occupancy.get(name, []):
                self.record(row["id"], row)
        for bucket in self.occupancy.get("layers", {}).values():
            for row in bucket.get("items", []):
                self.record(row.get("evidence_id", row.get("id", "record:unknown")), row)
        for row in self.occupancy.get("queries", []):
            self.record(row["id"], row)
        for row in self.report.get("source_manifest", []):
            self.record(row["id"], row)
        for row in self.report.get("footprints", {}).get("candidates", []):
            self.record(row["id"], row)
        for row in self.report.get("semantic_interpretations", {}).get("features", []):
            self.record(row["id"], row)
        self.record("region:query", self.report["query"])
        self.record("region:source_snapshot", self.report.get("source_snapshot", {}))
        self.record("region:unknowns", {"unknowns": self.report.get("unknowns", [])})
        self.record("region:runtime_verification", self.report.get("runtime_verification", {}))

    def _shape(self, layer, record_id, label, tag, attributes, row=None, unknown=False):
        seed = f"{layer}:{record_id}:{len(self.groups[layer])}"
        identifier = "visual-" + hashlib.sha256(seed.encode()).hexdigest()[:14]
        record = self.records.get(str(record_id), {}) if row is None else row
        refs = list(dict.fromkeys([str(record_id)] + _refs(record)))
        self.features[identifier] = {"id": identifier, "layer": layer, "label": label,
                                     "record_id": str(record_id), "evidence_ids": refs, "unknown": unknown}
        if unknown:
            self.unknown_counts[layer] += 1
        label = html.escape(label)
        self.groups[layer].append(f'<{tag} data-feature="{identifier}" tabindex="0" role="button" '
                                  f'aria-label="{label}" {attributes}><title>{label}</title></{tag}>')

    def rect(self, layer, record_id, label, bounds, color, opacity=0.82, row=None, unknown=False,
             stroke="#102235", extra=""):
        transform = self.transform
        x, y = project_point(bounds["max_x"], bounds["max_y"], transform)
        width = max(0.8, (bounds["max_y"] - bounds["min_y"]) * transform["scale"])
        height = max(0.8, (bounds["max_x"] - bounds["min_x"]) * transform["scale"])
        self._shape(layer, record_id, label, "rect",
                    f'x="{x:.3f}" y="{y:.3f}" width="{width:.3f}" height="{height:.3f}" '
                    f'fill="{color}" fill-opacity="{opacity:.3f}" stroke="{stroke}" stroke-width="0.65" {extra}',
                    row, unknown)

    def point(self, layer, record_id, label, position, color, row=None, unknown=False, radius=5):
        x, y = project_point(*position, self.transform)
        self._shape(layer, record_id, label, "circle",
                    f'cx="{x:.3f}" cy="{y:.3f}" r="{radius}" fill="{color}" stroke="#eff5fc" '
                    'stroke-width="1.1"', row, unknown)

    def line(self, layer, record_id, label, points, color, row=None, unknown=False, width=3, dashed=False):
        projected = " ".join(f"{x:.3f},{y:.3f}" for x, y in (project_point(*p, self.transform) for p in points))
        dashed_attribute = 'stroke-dasharray="7 4"' if dashed else ""
        self._shape(layer, record_id, label, "polyline",
                    f'points="{projected}" fill="none" stroke="{color}" stroke-width="{width}" '
                    f'{dashed_attribute} stroke-linecap="round" stroke-linejoin="round"', row, unknown)

    def terrain_layers(self):
        cells = self.terrain.get("cells", [])
        elevations = [row["elevation_mean"] for row in cells if _number(row.get("elevation_mean"))]
        low, high = min(elevations, default=0), max(elevations, default=0)
        for row in cells:
            bounds, key = row["bounds"], row["id"]
            for layer, value, label, color in (
                ("elevation", row.get("elevation_mean"), "MAP cell mean",
                 _ramp(row.get("elevation_mean") or 0, low, high, (58, 103, 153), (246, 221, 151))),
                ("slope", row.get("slope_max_degrees"), "Maximum sampled slope",
                 _ramp(row.get("slope_max_degrees") or 0, 0, 45, (81, 173, 140), (232, 114, 92))),
            ):
                unknown = not self.source_usable or not _number(value)
                unit = "yards" if layer == "elevation" else "degrees"
                text = "unknown; source snapshot changed" if not self.source_usable else (
                    "unknown" if unknown else f"{value:.2f} {unit}")
                self.rect(layer, key, f"{key}: {label} {text}", bounds,
                          "url(#unknown-hatch)" if unknown else color, unknown=unknown)
            classification = row.get("terrain_class", "unknown_terrain")
            label = classification.replace("_", " ") if self.source_usable else "unknown; source snapshot changed"
            color = CLASS_COLORS.get(classification, "url(#unknown-hatch)") if self.source_usable else (
                "url(#unknown-hatch)")
            self.rect("segmentation", key, f"{key}: {label}", bounds, color,
                      unknown=not self.source_usable or classification in ("unknown_terrain", "incomplete_terrain"))
            for layer, field, noun, positive in (("water", "water_fraction", "wet", "#529ee9"),
                                                ("mmap", "navigation_fraction", "MMAP support", "#5bba98")):
                fraction = row.get(field, {})
                if not self.source_usable:
                    self.rect(layer, key, f"{key}: {noun} unknown; source snapshot changed", bounds,
                              "url(#unknown-hatch)", unknown=True)
                    continue
                known = fraction.get("positive", 0) + fraction.get("negative", 0)
                unknown = fraction.get("unknown", 1) > 0
                fill = positive if fraction.get("positive", 0) > 0 else "#637384"
                if not known:
                    fill = "url(#unknown-hatch)"
                self.rect(layer, key, f"{key}: {noun} {fraction.get('positive', 0):.0%}; "
                          f"unknown {fraction.get('unknown', 1):.0%}", bounds, fill,
                          0.25 + 0.6 * fraction.get("positive", 0) if known else 0.8, unknown=unknown)
                if known and unknown:
                    self.rect(layer, key, f"{key}: mixed known and unknown {noun} samples", bounds,
                              "url(#unknown-hatch)", 0.38, unknown=True, stroke="none")
            if classification == "steep_terrain":
                label = "sampled steep band; traversal unverified" if self.source_usable else (
                    "historical steep band; source snapshot changed")
                self.rect("barriers", key, f"{key}: {label}", bounds,
                          "url(#barrier-hatch)" if self.source_usable else "url(#unknown-hatch)", 0.85,
                          unknown=not self.source_usable)
        for index, row in enumerate(self.terrain.get("barriers", {}).get("boundary_edges", [])):
            key = self.record(f"barrier_edge:{index}", row)
            edge = row["shared_edge"]
            points = ([(edge["coordinate"], edge["min"]), (edge["coordinate"], edge["max"])]
                      if edge["axis"] == "x" else
                      [(edge["min"], edge["coordinate"]), (edge["max"], edge["coordinate"])])
            label = ", ".join(row["classifications"]) if self.source_usable else (
                "historical boundary; source snapshot changed")
            self.line("barriers", key, label, points, "#ffb583" if self.source_usable else "#8192a6", row,
                      unknown=not self.source_usable, dashed=not self.source_usable)
        return {"elevation_min_cell_mean": min(elevations, default=None),
                "elevation_max_cell_mean": max(elevations, default=None)}

    def gameplay_layers(self):
        for row in self.occupancy.get("cells", []):
            key = self.record("occupancy:" + str(row["cell_id"]), row)
            for kind, layer, color in (("creatures", "creature_density", (238, 151, 94)),
                                       ("gameobjects", "gameobject_density", (189, 138, 226))):
                count = row.get("counts", {}).get(kind, 0)
                area = row.get("area_square_yards", 0)
                density = count * 10000 / area if area > 0 else None
                complete = row.get("coverage", {}).get(kind, {}).get("complete_recorded_query") is True
                fill = _ramp(density or 0, 0, 40, (32, 51, 71), color)
                if not complete and not count:
                    fill = "url(#unknown-hatch)"
                label = f"{row['cell_id']}: {count} recorded {kind}; "
                label += f"{density:.2f}/10,000 yd²" if density is not None else "density unknown"
                if not complete:
                    label += "; incomplete query, lower bound"
                self.rect(layer, key, label, row["bounds"], fill, unknown=not complete)
        for row in self.occupancy.get("layers", {}).get("structures", {}).get("items", []):
            key = self.record(row["evidence_id"], row)
            bounds = _rect(row)
            if bounds:
                self.rect("structures", key, f"{key}: {row.get('model', 'collision model')} XY envelope" +
                          ("; source snapshot changed" if not self.source_usable else ""), bounds,
                          "#cca7e9" if self.source_usable else "url(#unknown-hatch)", 0.2,
                          unknown=not self.source_usable, stroke="#d6b5f5" if self.source_usable else "#8192a6")
        # Existing occupancy stores collision models beside content layers.
        structures = self.occupancy.get("collision_models", self.occupancy.get("structures", []))
        if isinstance(structures, dict):
            structures = structures.get("items", [])
        for row in structures:
            key = self.record(row.get("evidence_id", f"structure:{row.get('spawn_id')}"), row)
            bounds = _rect(row)
            if bounds:
                self.rect("structures", key, f"{key}: {row.get('model', 'collision model')} XY envelope" +
                          ("; source snapshot changed" if not self.source_usable else ""), bounds,
                          "#cca7e9" if self.source_usable else "url(#unknown-hatch)", 0.2,
                          unknown=not self.source_usable, stroke="#d6b5f5" if self.source_usable else "#8192a6")
        if not self.groups["structures"]:
            for row in self.occupancy.get("structural_clusters", []):
                self.rect("structures", row["id"], f"{row['id']}: {row['classification']}",
                          row["bounds"], "#cca7e9" if self.source_usable else "url(#unknown-hatch)", 0.2,
                          unknown=not self.source_usable, stroke="#d6b5f5" if self.source_usable else "#8192a6")
        for row in self.occupancy.get("patrol_routes", []):
            for index, segment in enumerate(row.get("segments", [])):
                key = self.record(f"{row['id']}:segment:{index}", dict(segment, route_id=row["id"]))
                first, second = _position(segment["first"]), _position(segment["second"])
                if first and second:
                    self.line("patrols", key, f"{row['id']}: configured waypoint corridor", [first, second],
                              "#ffd27a", dashed=True)
        for layer, collection, color in (("quests", "quest_footprints", "#db94e4"),
                                          ("hubs", "hub_hints", "#ffde81")):
            for row in self.occupancy.get(collection, []):
                bounds, key = _rect(row), row["id"]
                label = f"{key}: {row.get('classification', collection)} ({row.get('confidence', 'unknown')})"
                if bounds:
                    self.rect(layer, key, label, bounds, color, 0.15, stroke=color,
                              extra='stroke-dasharray="7 4"')
                    center = ((bounds["min_x"] + bounds["max_x"]) / 2,
                              (bounds["min_y"] + bounds["max_y"]) / 2)
                    self.point(layer, key, label, center, color)

    def runtime_layer(self):
        runtime = self.report.get("runtime_validation", self.report.get("runtime"))
        runtime = runtime if isinstance(runtime, dict) else {"status": "unavailable"}
        metadata = {key: value for key, value in runtime.items()
                    if key not in ("samples", "points", "cells", "paths", "candidates", "candidate_results", "jobs")}
        key = self.record("runtime:status", metadata)
        status = runtime.get("status", "unknown")
        self.rect("runtime", key, f"Runtime snapshot: {status}. Untested positions remain unknown.",
                  self.report["query"]["bounds"], "url(#unknown-hatch)", 0.55, unknown=True)
        for index, job in enumerate(runtime.get("jobs", [])):
            request_id = job.get("request", {}).get("request_id", job.get("request_id", index))
            request, reply = job.get("request", {}), job.get("reply", {})
            compact = {key: value for key, value in job.items() if key not in ("request", "reply")}
            compact["request_context"] = {key: value for key, value in request.items()
                                          if key not in ("points", "paths")}
            compact["reply_context"] = {key: value for key, value in reply.items()
                                        if key not in ("points", "paths")}
            compact["request_point_count"] = len(request.get("points", []))
            compact["request_path_count"] = len(request.get("paths", []))
            compact["evidence_ids"] = [f"runtime:{request_id}:{row['id']}"
                                       for field in ("points", "paths") for row in reply.get(field, [])]
            compact["raw_evidence_retrieval"] = (
                "Individual measured replies are indexed by evidence ID. Full jobs are in the saved region report; "
                "original queue paths may rotate. This visual omits duplicate native arrays.")
            self.record(f"runtime_job:{request_id}", compact)
        rows = []
        for field in ("samples", "points", "cells", "candidates", "candidate_results", "paths"):
            bucket = runtime.get(field, [])
            if isinstance(bucket, dict):
                bucket = list(bucket.values())
            rows.extend((field, row) for row in bucket if isinstance(row, dict))
        for index, (kind, row) in enumerate(rows):
            local_id = row.get("id", row.get("cell_id", row.get("candidate_id", index)))
            identifier = row.get("evidence_id", f"runtime:{kind}:{local_id}")
            if runtime.get("context_consistent") is False or runtime.get("validation_usable") is False:
                row = dict(row, validation_usable=False)
            # Native point IDs intentionally match static sample IDs. Keep both
            # records available under the native reply's unique evidence ID.
            if kind in ("samples", "points") and row.get("id") in self.records:
                row = dict(row, sample_id=row["id"])
            if isinstance(row.get("evidence_id"), str) and row["evidence_id"].startswith("runtime:"):
                request_id = row["evidence_id"].split(":", 2)[1]
                if f"runtime_job:{request_id}" in self.records:
                    row = dict(row, runtime_job_id=f"runtime_job:{request_id}")
            native_point = row.get("runtime_point")
            if kind == "cells" and isinstance(native_point, dict):
                row = dict(row, runtime_point={"evidence_id": native_point.get("evidence_id")},
                           runtime_point_retrieval="Open the native evidence ID for the complete measured record.")
            key = self.record(identifier, row)
            if kind == "cells" and isinstance(native_point, dict):
                # The original native target is already plotted. An unknown
                # cell-center marker would obscure a measured dynamic blocker.
                continue
            state, color = _runtime_state(row)
            paths = [("runtime path", row.get("path", row.get("path_points", [])), row)]
            if isinstance(row.get("native_detour"), dict):
                paths.append(("native Detour corridor", row["native_detour"].get("points", []),
                              {"runtime_reachable": row.get("runtime_reachable"),
                               "dynamic_blocked": row.get("dynamic_blocked"),
                               "validation_usable": row.get("validation_usable")}))
            if isinstance(row.get("actor_path"), dict):
                paths.append(("actor PathGenerator corridor", row["actor_path"].get("points", []),
                              {"actor_reachable": row.get("actor_reachable"),
                               "dynamic_blocked": row.get("dynamic_blocked"),
                               "validation_usable": row.get("validation_usable")}))
            for title, path, validation in paths:
                if isinstance(path, dict):
                    path = path.get("points", [])
                if not isinstance(path, (list, tuple)):
                    continue
                positions = [_position(point) if isinstance(point, dict) else _position({"position": point})
                             for point in path if isinstance(point, (dict, list, tuple))]
                positions = [point for point in positions if point is not None]
                path_state, path_color = _runtime_state(validation)
                if len(positions) >= 2:
                    self.line("runtime", key, f"{key}: {path_state}; {title} snapshot", positions,
                              "#8192a6" if path_state == "unknown" else path_color,
                              unknown=path_state == "unknown", width=4, dashed=path_state == "unknown")
            position = _position(row)
            if position is None and row.get("cell_id") in self.records:
                bounds = _rect(self.records[row["cell_id"]])
                if bounds:
                    position = ((bounds["min_x"] + bounds["max_x"]) / 2,
                                (bounds["min_y"] + bounds["max_y"]) / 2)
            if position is None and row.get("to_sample_id") in self.records:
                position = _position(self.records[row["to_sample_id"]])
            if position is None and _rect(row):
                bounds = _rect(row)
                position = ((bounds["min_x"] + bounds["max_x"]) / 2,
                            (bounds["min_y"] + bounds["max_y"]) / 2)
            if position:
                self.point("runtime", key, f"{key}: {state}; measured target only", position, color,
                           unknown=state == "unknown", radius=6)
        return {"status": status, "rendered_query_records": len(rows),
                "representation": "measured target markers and native path polylines; untested space hatched"}

    def candidate_layer(self):
        for row in self.report.get("footprints", {}).get("candidates", []):
            validation = row.get("runtime_validation", row.get("validation", {}))
            runtime = self.report.get("runtime_validation", {})
            unusable = (not self.source_usable or runtime.get("context_consistent") is False or
                        runtime.get("validation_usable") is False or validation.get("validation_usable") is False)
            if unusable:
                validation = dict(validation, validation_usable=False)
            state, color = _runtime_state(validation)
            color = "#97d7ea" if state == "unknown" else color
            key = row["id"]
            label = f"{key}: {row.get('status', 'provisional')}; runtime {state}"
            if not self.source_usable:
                label += "; geometry and MMAP unknown because source snapshot changed"
            margin = row.get("actor_envelope_bounds")
            if margin:
                self.rect("candidates", key, label + "; sampled actor-radius margin", margin,
                          "none", 1, unknown=unusable, stroke=color, extra='stroke-dasharray="3 3"')
            self.rect("candidates", key, label + "; usable sampled footprint", row["bounds"],
                      "url(#unknown-hatch)" if unusable else color, 0.18, unknown=unusable,
                      stroke=color, extra='class="candidate-outline"')
            position = _position(row)
            if position:
                self.point("candidates", key, label, position,
                           "url(#unknown-hatch)" if unusable else color, unknown=unusable)

    def build(self):
        elevation = self.terrain_layers()
        self.gameplay_layers()
        runtime = self.runtime_layer()
        self.candidate_layer()
        return {"records": self.records, "features": self.features, "transform": self.transform,
                "elevation_legend": elevation, "runtime": runtime,
                "layers": [{"id": key, "label": label, "group": group, "description": description,
                            "feature_count": len(self.groups[key]), "unknown_features": self.unknown_counts[key]}
                           for key, label, group, description in LAYERS]}


STYLE = """
:root{color-scheme:dark;--bg:#0c1420;--panel:#142133;--line:#2a3b50;--text:#e8eef6;--muted:#a9b7c8;--a:#86d9cb}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 system-ui,sans-serif}
header{padding:26px 30px 20px;border-bottom:1px solid var(--line);background:linear-gradient(110deg,#16283b,#0c1420)}
h1{margin:0;font-size:25px;letter-spacing:-.4px}p{margin:8px 0}.eyebrow{color:var(--a);font-size:12px;
letter-spacing:2px}
.subtitle,.muted{color:var(--muted)}.warning{color:#ffd28c}.layout{display:grid;grid-template-columns:245px 1fr 355px}
aside{padding:22px 18px;background:var(--panel);min-width:0}.left{border-right:1px solid var(--line)}
.right{border-left:1px solid var(--line)}h2{margin:0 0 12px;font-size:16px}h3{font-size:11px;text-transform:uppercase;
letter-spacing:1.7px;color:var(--muted);margin:22px 0 8px}.toggle{display:flex;gap:8px;padding:6px 0;align-items:center}
.toggle span{flex:1}.count{font-size:11px;color:var(--muted)}input{accent-color:var(--a)}
button{color:var(--text);background:#21344a;border:1px solid #3a506b;border-radius:6px;padding:7px 11px;cursor:pointer}
button:hover{background:#2e455e}button:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--a)}
.legend{border-top:1px solid var(--line);padding-top:14px;font-size:12px}.swatch{display:inline-block;width:18px;
height:10px;margin-right:6px;vertical-align:middle;border-radius:2px}.hatch{background:repeating-linear-gradient(
135deg,#788494 0,#788494 1px,#21344a 1px,#21344a 5px)}main{min-width:0;padding:20px}.toolbar{display:flex;
gap:8px;justify-content:space-between;flex-wrap:wrap;margin-bottom:12px}.canvas{border:1px solid var(--line);
background:#101d2c;border-radius:9px;overflow:hidden;position:relative}.canvas svg{display:block;width:100%;
max-height:75vh;min-height:360px;touch-action:none}.map-layer[hidden]{display:none}svg [data-feature]{cursor:pointer}
svg [data-feature]:hover,svg .selected{stroke:#fff;stroke-width:2.3;filter:drop-shadow(0 0 2px #fff)}
.candidate-outline{stroke-width:2.2}.readout{padding:8px 12px;font-size:12px;color:var(--muted);border-top:1px solid
var(--line);font-variant-numeric:tabular-nums}.axis{font-size:14px;fill:#d4dfec;pointer-events:none}
#feature-title{overflow-wrap:anywhere}#record{font:11px/1.5 ui-monospace,monospace;white-space:pre-wrap;
overflow-wrap:anywhere;max-height:48vh;overflow:auto;background:#0b1724;padding:12px;border-radius:6px}
.evidence-links{display:flex;gap:5px;flex-wrap:wrap;max-height:20vh;overflow:auto}.evidence-links button{font-size:11px;
padding:4px 7px}.evidence-links .missing{border-style:dashed;color:#ffcb86}.search{width:100%;color:var(--text);
border:1px solid var(--line);border-radius:6px;background:#0c1826;padding:9px;margin:12px 0 8px}.status{font-size:12px;
padding:9px 12px;border:1px solid var(--line);border-radius:6px;margin:8px 0}.export-note{margin:15px 0;
color:var(--muted);
font-size:12px}footer{padding:16px 30px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
.semantic-list{display:flex;flex-direction:column;gap:6px;max-height:220px;overflow:auto}.semantic-list button{
text-align:left;font-size:12px}.semantic-list small{display:block;color:var(--muted)}
@media(max-width:1150px){.layout{grid-template-columns:210px 1fr}.right{grid-column:1/-1;
border-top:1px solid var(--line);
border-left:0}#record{max-height:300px}.right .evidence-links{max-height:160px}}
@media(max-width:680px){.layout{display:block}.left{border-bottom:1px solid var(--line)}header{padding:20px}
.toggles{display:grid;grid-template-columns:1fr 1fr;gap:0 10px}.toggles h3{grid-column:1/-1}main{padding:12px}}
"""


SCRIPT = """
'use strict';
const data=JSON.parse(document.getElementById('diagnostic-data').textContent);
const map=document.getElementById('map'), title=document.getElementById('feature-title');
const record=document.getElementById('record'), links=document.getElementById('evidence-links');
const description=document.getElementById('selection-description'), readout=document.getElementById('readout');
let selected=null, box=[0,0,data.transform.width,data.transform.height], drag=null, moved=false;
function setBox(){map.setAttribute('viewBox',box.join(' '));}
function owns(object,key){return Object.prototype.hasOwnProperty.call(object,key);}
function references(value){
  if(!value||typeof value!=='object')return [];
  const found=[];
  for(const key of ['sample_ids','evidence_ids','cell_ids','source_ids','source_query_ids','segment_ids']){
    if(Array.isArray(value[key]))found.push(...value[key]);}
  for(const key of ['center_sample_id','cell_id','sample_id','candidate_id','from_sample_id','to_sample_id',
    'evidence_id','runtime_job_id','source_feature_id','source_candidate_id']){
    if(value[key]!==undefined&&value[key]!==null)found.push(value[key]);}
  for(const key of ['evidence','sampling','provenance']){found.push(...references(value[key]));}
  return [...new Set(found.map(String))];
}
function selectRecord(id,label,explicitReferences){
  title.textContent=label||id;links.replaceChildren();
  const value=owns(data.records,id)?data.records[id]:undefined;record.textContent=value===undefined?
    'Referenced evidence is absent from this artifact. Retrieve it from the saved measurement bundle.':
    JSON.stringify(value,null,2);
  description.textContent='Record ID: '+id;
  for(const ref of explicitReferences||references(value)){
    const button=document.createElement('button');button.textContent=ref;
    if(!owns(data.records,ref)){button.classList.add('missing');button.title='Evidence not embedded';}
    button.addEventListener('click',()=>selectRecord(ref));links.append(button);
  }
}
function showFeature(id){
  if(!owns(data.features,id))return;const feature=data.features[id];
  if(selected)selected.classList.remove('selected');
  selected=map.querySelector('[data-feature="'+id+'"]');if(selected)selected.classList.add('selected');
  selectRecord(feature.record_id,feature.label,feature.evidence_ids);
  description.textContent='Visual ID: '+id+' · '+feature.layer+' · Diagnostic representation';
}
map.addEventListener('click',event=>{if(moved)return;const target=event.target.closest('[data-feature]');
  if(target)showFeature(target.dataset.feature);});
map.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){
  const target=event.target.closest('[data-feature]');if(target){event.preventDefault();
    showFeature(target.dataset.feature);}}});
document.querySelectorAll('input[data-layer]').forEach(input=>input.addEventListener('change',()=>{
  document.getElementById('layer-'+input.dataset.layer).toggleAttribute('hidden',!input.checked);
}));
document.getElementById('physical-preset').addEventListener('click',()=>preset(['elevation','barriers',
  'structures','candidates']));
document.getElementById('gameplay-preset').addEventListener('click',()=>preset(['segmentation',
  'patrols','quests','hubs','candidates']));
document.getElementById('runtime-preset').addEventListener('click',()=>preset(['runtime','structures','candidates']));
function preset(ids){document.querySelectorAll('input[data-layer]').forEach(input=>{
  input.checked=ids.includes(input.dataset.layer);input.dispatchEvent(new Event('change'));});}
function local(event){const matrix=map.getScreenCTM();if(!matrix)return null;
  const point=new DOMPoint(event.clientX,event.clientY);return point.matrixTransform(matrix.inverse());}
map.addEventListener('pointermove',event=>{const p=local(event);if(!p)return;
  const bounds=data.transform.bounds,scale=data.transform.scale;
  readout.textContent='X '+(bounds.max_x-p.y/scale).toFixed(2)+' · Y '+
    (bounds.max_y-p.x/scale).toFixed(2)+' server yards · +X up, +Y left';
  if(drag){const point=new DOMPoint(event.clientX,event.clientY).matrixTransform(drag.matrix);
    const dx=point.x-drag.point.x,dy=point.y-drag.point.y;
    moved=moved||Math.abs(event.clientX-drag.x)+Math.abs(event.clientY-drag.y)>3;
    if(moved&&!drag.captured){map.setPointerCapture(event.pointerId);drag.captured=true;}
    box[0]=drag.box[0]-dx;box[1]=drag.box[1]-dy;setBox();}});
map.addEventListener('pointerdown',event=>{if(event.button!==0)return;moved=false;
  const matrix=map.getScreenCTM().inverse();
  drag={x:event.clientX,y:event.clientY,box:[...box],matrix,
    point:new DOMPoint(event.clientX,event.clientY).matrixTransform(matrix),captured:false};});
map.addEventListener('pointerup',()=>{drag=null;});map.addEventListener('pointercancel',()=>{drag=null;});
window.addEventListener('pointerup',()=>{drag=null;});
function zoom(factor,point){const center=point||{x:box[0]+box[2]/2,y:box[1]+box[3]/2};
  const width=box[2]*factor,height=box[3]*factor;if(width<data.transform.width/20||width>data.transform.width*3)return;
  box=[center.x-(center.x-box[0])*factor,center.y-(center.y-box[1])*factor,width,height];setBox();}
map.addEventListener('wheel',event=>{event.preventDefault();zoom(event.deltaY>0?1.12:1/1.12,local(event));},
  {passive:false});
document.getElementById('zoom-in').addEventListener('click',()=>zoom(.8));
document.getElementById('zoom-out').addEventListener('click',()=>zoom(1.25));
document.getElementById('reset').addEventListener('click',()=>{box=[0,0,data.transform.width,data.transform.height];
  setBox();});
document.getElementById('find-record').addEventListener('submit',event=>{event.preventDefault();
  const id=document.getElementById('evidence-search').value.trim();
  if(owns(data.features,id))showFeature(id);else selectRecord(id);});
document.querySelectorAll('button[data-record]').forEach(button=>button.addEventListener('click',()=>{
  if(selected){selected.classList.remove('selected');selected=null;}
  selectRecord(button.dataset.record,button.textContent.trim());
}));
"""


def render_region(report, evidence, destination_path):
    """Write an offline HTML/SVG diagnostic; return its hash and layer inventory."""
    if evidence is None:
        evidence = report.get("raw_evidence", {})
    if not isinstance(evidence, dict):
        raise ValueError("visual evidence must be a mapping")
    renderer = _Renderer(report, evidence)
    payload = renderer.build()
    transform, query = renderer.transform, report["query"]
    width, height = transform["width"], transform["height"]
    enabled = {"elevation", "barriers", "structures", "candidates"}
    toggles, prior_group = [], None
    for key, label, group, description in LAYERS:
        if group != prior_group:
            toggles.append(f"<h3>{html.escape(group)}</h3>")
            prior_group = group
        checked = " checked" if key in enabled else ""
        count = len(renderer.groups[key])
        toggles.append(f'<label class="toggle" title="{html.escape(description)}"><input type="checkbox" '
                       f'data-layer="{key}"{checked}><span>{html.escape(label)}</span>'
                       f'<small class="count">{count}</small></label>')
    groups = []
    for key, *_ in LAYERS:
        hidden = "" if key in enabled else ' hidden="hidden"'
        groups.append(f'<g id="layer-{key}" class="map-layer" clip-path="url(#region-clip)"{hidden}>' +
                      "".join(renderer.groups[key]) + "</g>")
    bounds = query["bounds"]
    span_x, span_y = bounds["max_x"] - bounds["min_x"], bounds["max_y"] - bounds["min_y"]
    name = report.get("map", {}).get("name") or f"Map {query['map_id']}"
    geography = [str(row["name"]) for row in report.get("geography", [])[:3] if row.get("name")]
    map_name = html.escape(str(name) + (" · " + " / ".join(geography) if geography else ""))
    map_id = html.escape(str(query["map_id"]))
    phase_mask, spawn_mask = (html.escape(str(query.get(key, "?"))) for key in ("phase_mask", "spawn_mask"))
    timestamp = html.escape(report.get("generated_at", "unknown time"))
    source_stable = report.get("source_snapshot", {}).get("stable")
    snapshot = ("Source files passed end-of-survey verification." if source_stable is True else
                "Source snapshot is unverified or changed; all conclusions require a fresh survey.")
    scale_yards = min(100, max(1, math.floor(span_y / 4 / 10) * 10))
    scale_pixels = scale_yards * transform["scale"]
    hypotheses = []
    for row in report.get("semantic_interpretations", {}).get("features", []):
        key = html.escape(str(row["id"]))
        label = html.escape(str(row.get("classification", "unknown interpretation")).replace("_", " "))
        confidence = html.escape(str(row.get("confidence", "unknown"))) if renderer.source_usable else "unknown"
        hypotheses.append(f'<button data-record="{key}">{label}<small>Confidence: {confidence}</small></button>')
    hypotheses = ("".join(hypotheses) or '<p class="muted">No semantic labels supplied by this survey.</p>')
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline';
style-src 'unsafe-inline'; img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>{map_name} · Region diagnostics</title><style>{STYLE}</style></head><body>
<header><div class="eyebrow">WORLD INSPECTOR · READ-ONLY DIAGNOSTICS</div>
<h1>{map_name} · bounded region</h1>
<p class="subtitle">{span_x:.0f} × {span_y:.0f} server yards · Map {map_id} ·
phase {phase_mask} · spawn {spawn_mask}</p>
<p class="warning">Diagnostic representation of measurements. Visual boundaries are never authoritative geometry.</p>
<p class="muted">Historical survey snapshot: {timestamp}. Runtime evidence expires as the world changes.</p></header>
<div class="layout"><aside class="left"><h2>Measurement layers</h2><div class="toggles">{''.join(toggles)}</div>
<div class="legend"><p><span class="swatch hatch"></span>Unknown or untested evidence</p>
<p><span class="swatch" style="background:#62d9ac"></span>Actor reachable at measured target</p>
<p><span class="swatch" style="background:#8fbaf5"></span>Runtime reachable at measured target</p>
<p><span class="swatch" style="background:#ed6c75"></span>Dynamic collision blocker observed</p>
<p><span class="swatch" style="background:#e8a366"></span>Tested unreachable</p>
<p>Elevation: blue (low) → sand (high). Slope: green (low) → red (45°).</p>
<p>Density colors strengthen toward 40 recorded origins / 10,000 yd². Incomplete queries show lower bounds.</p>
<p>Dashed patrol lines connect configured points; they never certify a traversable route.</p></div></aside>
<main><div class="toolbar"><div><button id="physical-preset">Physical</button>
<button id="gameplay-preset">Gameplay</button><button id="runtime-preset">Runtime</button></div>
<div><button id="zoom-in" aria-label="Zoom in">＋</button><button id="zoom-out" aria-label="Zoom out">−</button>
<button id="reset">Reset view</button></div></div><div class="canvas">
<svg id="map" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.3f} {height:.3f}"
role="group" aria-label="Top-down bounded region measurement diagnostics">
<defs><pattern id="unknown-hatch" width="9" height="9" patternUnits="userSpaceOnUse">
<rect width="9" height="9" fill="#27374b"/><path d="M-2 2L2-2M0 9L9 0M7 11L11 7"
stroke="#8896a7" stroke-width="1"/></pattern>
<pattern id="barrier-hatch" width="10" height="10" patternUnits="userSpaceOnUse">
<rect width="10" height="10" fill="#a64d50"/><path d="M0 10L10 0" stroke="#f5a18f" stroke-width="2"/></pattern>
<clipPath id="region-clip"><rect width="{width:.3f}" height="{height:.3f}"/></clipPath></defs>
<rect width="{width:.3f}" height="{height:.3f}" fill="#152436"/>{''.join(groups)}
<g class="axis"><text x="12" y="24">+X ↑ · +Y ←</text>
<text x="12" y="{height - 12:.3f}">X {bounds['min_x']:.1f} · Y {bounds['max_y']:.1f}</text>
<text x="{width - 12:.3f}" y="24" text-anchor="end">X {bounds['max_x']:.1f} · Y {bounds['min_y']:.1f}</text>
<path d="M{width - scale_pixels - 22:.3f} {height - 36:.3f}h{scale_pixels:.3f}"
stroke="#e0e9f4" stroke-width="3"/><text x="{width - 22:.3f}" y="{height - 44:.3f}"
text-anchor="end">{scale_yards} yards</text></g></svg>
<div id="readout" class="readout">+X upward · +Y leftward · equal coordinate scale · drag to pan, wheel to zoom</div>
</div><p class="export-note">Cell fills summarize sparse sampled evidence. Unknown hatch remains visible under
runtime target markers. No interpolation supplies authority between measurements.
Zero plotted hints means no plotted evidence; it never establishes absence of use.</p>
<div class="status">{html.escape(snapshot)} Local MMAP support and runtime traversal remain separate claims.</div>
</main><aside class="right"><h2 id="feature-title">Trace a measurement</h2>
<p id="selection-description" class="muted">Select a visual feature to inspect its record and evidence IDs.</p>
<form id="find-record"><label for="evidence-search" class="muted">Open an exact evidence or visual ID</label>
<input id="evidence-search" class="search" placeholder="cell-… / p-… / footprint-…" autocomplete="off">
<button type="submit">Open evidence</button></form><h3>Evidence references</h3>
<div id="evidence-links" class="evidence-links"></div><h3>Measured record</h3>
<pre id="record">No feature selected. Every rendered feature retains an ID and measurement references.</pre>
<h3>Geographic hypotheses</h3>
<p class="muted">Labels retain confidence and evidence; diagnostic extents remain inferred.</p>
<div class="semantic-list">{hypotheses}</div>
</aside></div><footer>Generated offline. No network, world editing, spawn changes, or traversal execution occurs
in this diagnostic. Compare claims with the visible and traversable world before expanding the survey scope.</footer>
<script id="diagnostic-data" type="application/json">{_safe_json(payload)}</script><script>{SCRIPT}</script>
</body></html>
"""
    destination = Path(destination_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(page, encoding="utf-8", newline="\n")
    return {"path": str(destination), "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
            "format": "self-contained HTML/SVG", "diagnostic_only": True,
            "feature_count": len(payload["features"]), "embedded_evidence_records": len(payload["records"]),
            "layers": payload["layers"], "runtime": payload["runtime"],
            "coordinate_transform": transform, "source_snapshot": report.get("source_snapshot", {})}


def render_static_preview(report, evidence, destination_path):
    """Render vector measurements directly to a compact PNG and evidence index.

    This plotting helper never invokes a browser. Pixel coordinates are a
    diagnostic projection; the sidecar retains feature and measured-record IDs.
    """
    from PIL import Image, ImageColor, ImageDraw, ImageFont
    from PIL.PngImagePlugin import PngInfo
    import xml.etree.ElementTree as ET

    evidence = report.get("raw_evidence", {}) if evidence is None else evidence
    renderer = _Renderer(report, evidence)
    payload = renderer.build()
    transform = renderer.transform
    panel_size, gap, top = 400, 18, 83
    height = top + panel_size + 71
    destination = Path(destination_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("RGB", (panel_size * 3 + gap * 4, height), "#0c1420")
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 16)
        small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 11)
    except OSError:
        font, small = ImageFont.load_default(), ImageFont.load_default()
    name = str(report.get("map", {}).get("name") or f"Map {report['query']['map_id']}")
    geography = [str(row["name"]) for row in report.get("geography", [])[:3] if row.get("name")]
    if geography:
        name += " | " + " / ".join(geography)
    draw.text((gap, 12), name[:70] + " | bounded measurement diagnostics", fill="#e8eef6", font=font)
    stamp = str(report.get("generated_at", "unknown timestamp"))
    bounds = report["query"]["bounds"]
    extent = (f"X {bounds['min_x']:.1f} to {bounds['max_x']:.1f}; "
              f"Y {bounds['min_y']:.1f} to {bounds['max_y']:.1f} yards")
    draw.text((gap, 36), extent + " | snapshot " + stamp[:32] + " | +X up, +Y left | equal coordinate scale",
              fill="#a9b7c8", font=small)
    presets = [("Physical measurements", {"elevation", "barriers", "structures", "candidates"}),
               ("Gameplay evidence", {"segmentation", "patrols", "quests", "hubs", "candidates"}),
               ("Native runtime evidence", {"runtime", "structures", "candidates"})]
    panels, features = [], {}
    scale = panel_size / max(transform["width"], transform["height"])
    map_width, map_height = max(1, round(transform["width"] * scale)), max(1, round(transform["height"] * scale))

    def color(value, opacity=1):
        if value == "none" or value.startswith("url("):
            return None
        return ImageColor.getrgb(value) + (round(max(0, min(1, opacity)) * 255),)

    patterns = {}
    for key, background, foreground in (("unknown", "#27374b", "#8896a7"),
                                        ("barrier", "#a64d50", "#f5a18f")):
        pattern = Image.new("RGBA", (map_width, map_height), background)
        pattern_draw = ImageDraw.Draw(pattern)
        for start in range(-map_height, map_width + map_height, 5):
            pattern_draw.line([(start, 0), (start - map_height, map_height)], fill=foreground, width=1)
        patterns[key] = pattern

    def dashed_line(target, points, fill, width):
        for first, second in zip(points, points[1:]):
            distance = math.dist(first, second)
            if not distance:
                continue
            for start in range(0, math.ceil(distance), 6):
                low, high = start / distance, min(distance, start + 3) / distance
                a = tuple(first[k] + (second[k] - first[k]) * low for k in (0, 1))
                b = tuple(first[k] + (second[k] - first[k]) * high for k in (0, 1))
                target.line([a, b], fill=fill, width=width)

    for index, (label, layers) in enumerate(presets):
        x = gap + index * (panel_size + gap)
        y = top
        draw.text((x, top - 24), label, font=font, fill="#e8eef6")
        map_image = Image.new("RGBA", (map_width, map_height), "#152436")
        for key, *_ in LAYERS:
            if key not in layers:
                continue
            overlay = Image.new("RGBA", map_image.size, (0, 0, 0, 0))
            painter = ImageDraw.Draw(overlay)
            for shape in renderer.groups[key]:
                element = ET.fromstring(shape)
                identifier = element.attrib["data-feature"]
                attributes = {key: value for key, value in element.attrib.items()
                              if key not in ("data-feature", "aria-label", "role", "tabindex")}
                features[identifier] = dict(payload["features"][identifier],
                                            vector_shape={"tag": element.tag, "attributes": attributes})
                fill_value = element.get("fill", "none")
                opacity = float(element.get("fill-opacity", 1))
                fill = color(fill_value, opacity)
                stroke = color(element.get("stroke", "none"))
                line_width = max(1, round(float(element.get("stroke-width", 1)) * scale))
                mask = None
                if fill_value.startswith("url("):
                    mask = Image.new("L", map_image.size, 0)
                target = ImageDraw.Draw(mask) if mask is not None else painter
                paint_fill = round(opacity * 255) if mask is not None else fill
                paint_stroke = None if mask is not None else stroke
                if element.tag == "rect":
                    sx, sy, sw, sh = [float(element.get(k, 0)) * scale for k in ("x", "y", "width", "height")]
                    target.rectangle((sx, sy, sx + sw, sy + sh), fill=paint_fill, outline=paint_stroke,
                                     width=line_width)
                elif element.tag == "circle":
                    sx, sy, radius = [float(element.get(k, 0)) * scale for k in ("cx", "cy", "r")]
                    target.ellipse((sx - radius, sy - radius, sx + radius, sy + radius), fill=paint_fill,
                                   outline=paint_stroke, width=line_width)
                elif element.tag == "polyline":
                    points = [tuple(float(v) * scale for v in point.split(","))
                              for point in element.get("points", "").split()]
                    if len(points) > 1:
                        if element.get("stroke-dasharray"):
                            dashed_line(painter, points, stroke, line_width)
                        else:
                            painter.line(points, fill=stroke, width=line_width, joint="curve")
                if mask is not None:
                    pattern = patterns["unknown" if "unknown" in fill_value else "barrier"]
                    overlay.paste(pattern, (0, 0), mask)
            map_image = Image.alpha_composite(map_image, overlay)
        offset_x, offset_y = x + (panel_size - map_width) // 2, y + (panel_size - map_height) // 2
        canvas.paste(map_image.convert("RGB"), (offset_x, offset_y))
        draw.rectangle((x, y, x + panel_size, y + panel_size), outline="#2a3b50", width=1)
        panels.append({"label": label, "layers": sorted(layers), "pixel_origin": [offset_x, offset_y],
                       "pixel_scale_per_vector_unit": scale, "rendered_map_pixels": [map_width, map_height]})
    caption = "Diagnostic representations, never authoritative geometry. Hatching means unknown or untested."
    draw.text((gap, top + panel_size + 13), caption, font=small, fill="#a9b7c8")
    state = "Source snapshot verified" if renderer.source_usable else "Source changed: derived geometry/MMAP unknown"
    runtime = payload["runtime"]["status"]
    draw.text((gap, top + panel_size + 35), state + " | runtime: " + str(runtime) +
              " | green=actor; blue=native route; red=dynamic blocker; orange=tested unreachable",
              font=small, fill="#ffd28c")
    manifest_path = destination.with_suffix(".evidence.json")
    manifest = {"diagnostic_only": True, "query": report["query"], "transform": transform, "panels": panels,
                "features": features, "raw_evidence_retrieval":
                "Use record/evidence IDs in the saved region report or HTML diagnostic to retrieve measurements."}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    digest = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    metadata = PngInfo()
    metadata.add_text("DiagnosticOnly", "true")
    metadata.add_text("EvidenceIndex", manifest_path.name)
    metadata.add_text("EvidenceIndexSHA256", digest)
    canvas.save(destination, pnginfo=metadata)
    return {"path": str(destination), "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
            "diagnostic_only": True, "format": "PNG measurement contact sheet", "panels": panels,
            "feature_count": len(features), "evidence_index": {"path": str(manifest_path), "sha256": digest}}
