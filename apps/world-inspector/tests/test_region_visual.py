import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET

from world_inspector.region_visual import LAYERS, coordinate_transform, project_point, render_region
from world_inspector.region_visual import render_static_preview


class PayloadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.values = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("id") == "diagnostic-data":
            self.active = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False

    def handle_data(self, data):
        if self.active:
            self.values.append(data)


def fixture():
    bounds = {"min_x": -100, "max_x": 100, "min_y": -50, "max_y": 50}
    first = {"min_x": -100, "max_x": 0, "min_y": -50, "max_y": 50}
    second = {"min_x": 0, "max_x": 100, "min_y": -50, "max_y": 50}
    cells = [
        {"id": "cell-1", "bounds": first, "elevation_mean": 10, "slope_max_degrees": 40,
         "terrain_class": "steep_terrain", "sample_ids": ["p-1"], "center_sample_id": "p-1",
         "water_fraction": {"positive": 0.2, "negative": 0.6, "unknown": 0.2},
         "navigation_fraction": {"positive": 1, "negative": 0, "unknown": 0}},
        {"id": "cell-2", "bounds": second, "elevation_mean": None, "slope_max_degrees": None,
         "terrain_class": "unknown_terrain", "sample_ids": ["p-2"], "center_sample_id": "p-2",
         "water_fraction": {"positive": 0, "negative": 0, "unknown": 1},
         "navigation_fraction": {"positive": 0, "negative": 0, "unknown": 1}},
    ]
    creature = {"evidence_id": "creatures:0:1", "x": -20, "y": 0, "z": 10,
                "source_query_ids": ["content_query:0"], "name": "Fixture creature"}
    model = {"evidence_id": "structure:7", "spawn_id": 7, "model": "fixture.wmo",
             "bounds": [[-10, -10, 8], [10, 10, 30]]}
    patrol = [{"evidence_id": f"patrols:0:1:5:{index}", "x": x, "y": 0, "z": 10}
              for index, x in ((1, -120), (2, 120))]
    report = {
        "query": {"map_id": 0, "bounds": bounds, "phase_mask": 1, "spawn_mask": 1},
        "map": {"name": "Fixture land"}, "generated_at": "2026-10-01T12:00:00Z",
        "source_snapshot": {"stable": True}, "source_manifest": [{"id": "source-1", "path": "fixture.map"}],
        "terrain": {"cells": cells, "segments": [{"id": "terrain_segment_1", "classification": "steep_terrain",
                   "evidence": {"cell_ids": ["cell-1"], "sample_ids": ["p-1"]}}],
                    "barriers": {"boundary_edges": [{"cell_ids": ["cell-1", "cell-2"],
                    "shared_edge": {"axis": "x", "coordinate": 0, "min": -50, "max": 50},
                    "classifications": ["sampled_steep_boundary"], "sample_ids": ["p-1", "p-2"]}]}},
        "occupancy": {
            "cells": [{"cell_id": "cell-1", "bounds": first, "area_square_yards": 10000,
                       "counts": {"creatures": 1, "gameobjects": 0}, "sample_ids": ["p-1"],
                       "evidence_ids": ["creatures:0:1"],
                       "coverage": {"creatures": {"complete_recorded_query": True},
                                    "gameobjects": {"complete_recorded_query": False}}}],
            "layers": {"creatures": {"items": [creature]}, "patrols": {"items": patrol},
                       "structures": {"items": [model]}},
            "queries": [{"id": "content_query:0", "status": "available"}],
            "patrol_routes": [{"id": "patrol_route:0", "evidence_ids": [p["evidence_id"] for p in patrol],
                "segments": [{"first": patrol[0], "second": patrol[1],
                              "evidence_ids": [p["evidence_id"] for p in patrol]}]}],
            "quest_footprints": [{"id": "quest_footprint:1", "classification": "recorded_objective_population",
                "bounds": first, "evidence_ids": ["creatures:0:1"], "confidence": "recorded_relation"}],
            "hub_hints": [{"id": "hub_hint:0", "classification": "possible_gameplay_hub", "bounds": first,
                          "confidence": "possible", "evidence_ids": ["creatures:0:1", "structure:7"]}],
        },
        "footprints": {"candidates": [{"id": "footprint-1", "status": "provisional_sampled_footprint",
            "bounds": {"min_x": -10, "max_x": 10, "min_y": -10, "max_y": 10},
            "actor_envelope_bounds": {"min_x": -11, "max_x": 11, "min_y": -11, "max_y": 11},
            "center": {"x": 0, "y": 0, "z": 10}, "sampling": {"sample_ids": ["p-1", "p-2"]}}]},
    }
    evidence = {"samples": [{"id": "p-1", "x": -50, "y": 0, "terrain_z": 10, "source_ids": ["source-1"]},
                            {"id": "p-2", "x": 50, "y": 0, "terrain_z": None, "source_ids": ["source-1"]}],
                "sampling_cells": [{"id": c["id"], "bounds": c["bounds"], "sample_ids": c["sample_ids"]}
                                   for c in cells]}
    return report, evidence


class RegionVisualTests(unittest.TestCase):
    def render(self, report=None, evidence=None):
        if report is None:
            report, evidence = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "region.html"
            result = render_region(report, evidence, path)
            page = path.read_text(encoding="utf-8")
            self.assertEqual(result["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        parser = PayloadParser()
        parser.feed(page)
        payload = json.loads("".join(parser.values))
        svg = re.search(r"<svg\b.*?</svg>", page, re.DOTALL).group(0)
        ET.fromstring(svg)
        return result, payload, page

    def test_top_down_mapping_uses_equal_scale_with_explicit_coordinate_axes(self):
        bounds = {"min_x": -100, "max_x": 100, "min_y": -50, "max_y": 50}
        transform = coordinate_transform(bounds)
        self.assertEqual(transform["height"], 1920)
        self.assertEqual(project_point(100, 50, transform), (0, 0))
        self.assertEqual(project_point(-100, -50, transform), (960, 1920))
        self.assertEqual(project_point(0, 0, transform), (480, 960))
        self.assertEqual(transform["orientation"], "+X upward; +Y leftward")

    def test_invalid_bounds_fail_before_writing_diagnostic(self):
        for bounds in ({"min_x": 0, "max_x": 0, "min_y": 0, "max_y": 10},
                       {"min_x": 0, "max_x": math_nan(), "min_y": 0, "max_y": 10}):
            with self.assertRaises(ValueError):
                coordinate_transform(bounds)

    def test_all_requested_layers_and_every_feature_preserve_evidence(self):
        result, payload, page = self.render()
        self.assertEqual({row["id"] for row in result["layers"]}, {row[0] for row in LAYERS})
        self.assertEqual(len(result["layers"]), 14)
        self.assertEqual(page.count(' data-feature="visual-'), len(payload["features"]))
        self.assertEqual(len(payload["features"]), result["feature_count"])
        for feature in payload["features"].values():
            self.assertTrue(feature["evidence_ids"])
            self.assertIn(feature["record_id"], payload["records"])
            self.assertTrue(set(feature["evidence_ids"]) <= payload["records"].keys())
        segmentation = [f for f in payload["features"].values() if f["layer"] == "segmentation"]
        self.assertIn("terrain_segment_1", segmentation[0]["evidence_ids"])
        self.assertIn("structure:7", payload["records"])
        self.assertIn("patrol_route:0:segment:0", payload["records"])
        self.assertIn("sampling_cell", payload["records"]["cell-1"])

    def test_absent_runtime_is_explicitly_unknown_despite_mmap_support(self):
        result, payload, page = self.render()
        layer = next(row for row in result["layers"] if row["id"] == "runtime")
        self.assertEqual(result["runtime"]["status"], "unavailable")
        self.assertEqual(layer["feature_count"], 1)
        self.assertEqual(layer["unknown_features"], 1)
        runtime = [f for f in payload["features"].values() if f["layer"] == "runtime"]
        self.assertTrue(runtime[0]["unknown"])
        self.assertIn("untested positions remain unknown", runtime[0]["label"].lower())
        self.assertIn("Runtime evidence expires", page)

    def test_native_runtime_targets_and_dynamic_blocker_have_separate_states(self):
        report, evidence = fixture()
        report["runtime_validation"] = {"status": "available", "points": [
            {"id": "runtime-actor", "x": -40, "y": 0, "actor_reachable": True, "sample_id": "p-1"},
            {"id": "runtime-blocker", "x": 10, "y": 0, "blocked_by_dynamic_collision": True},
            {"id": "runtime-generic", "x": 50, "y": 0, "runtime_reachable": True},
            {"id": "runtime-failed", "x": 70, "y": 0, "actor_reachable": False},
        ], "paths": [{"id": "path-1", "runtime_reachable": True,
                       "path_points": [[-40, 0, 10], [0, 0, 10], [50, 0, 10]]}]}
        result, payload, page = self.render(report, evidence)
        labels = [f["label"] for f in payload["features"].values() if f["layer"] == "runtime"]
        for state in ("actor_reachable", "dynamic_blocked", "runtime_reachable", "tested_unreachable"):
            self.assertTrue(any(state in label for label in labels), state)
        self.assertEqual(result["runtime"]["rendered_query_records"], 5)
        self.assertIn('points="480.000,1344.000 480.000,960.000 480.000,480.000"', page)
        # Runtime certificates are markers/paths; the whole region remains an unknown background.
        self.assertEqual(next(row for row in result["layers"] if row["id"] == "runtime")["unknown_features"], 1)

    def test_hostile_names_and_script_terminators_are_inert(self):
        report, evidence = fixture()
        malicious = '</script><script>alert("bad")</script><img src=x onerror=alert(1)>'
        report["map"]["name"] = malicious
        report["occupancy"]["layers"]["structures"]["items"][0]["model"] = malicious
        evidence["samples"][0]["point_evidence"] = {"name": malicious}
        _, payload, page = self.render(report, evidence)
        self.assertNotIn(malicious, page)
        self.assertNotIn('<img src=x', page)
        self.assertIn("&lt;/script&gt;", page)
        self.assertEqual(payload["records"]["p-1"]["point_evidence"]["name"], malicious)
        self.assertIn("connect-src 'none'", page)
        self.assertNotIn("<script src=", page)

    def test_integrated_native_schema_retains_static_and_runtime_ids(self):
        report, evidence = fixture()
        native_id = "runtime:request-1:p-1"
        native_route = "runtime:request-1:route-footprint-1"
        native_point = {"id": "p-1", "evidence_id": native_id, "x": -50, "y": 0, "z": 10.5,
                        "runtime_floor_z": 10.01, "geometry_confirmed": True, "dynamic_blocked": False}
        native_path = {"id": "route-footprint-1", "evidence_id": native_route,
                       "from_sample_id": "p-1", "to_sample_id": "p-2", "runtime_reachable": True,
                       "actor_reachable": False, "dynamic_blocked": False,
                       "native_detour": {"points": [[-50, 0, 10], [50, 0, 10]]},
                       "actor_path": {"points": [[-50, 0, 10], [0, 0, 10]]}}
        candidate = {"candidate_id": "footprint-1", "bounds": report["footprints"]["candidates"][0]["bounds"],
                     "runtime_reachable": False, "actor_reachable": False, "dynamic_blocked": True,
                     "evidence_ids": [native_id, native_route]}
        report["runtime_validation"] = {"status": "available", "snapshot_only": True,
            "runtime_cached": False, "points": [native_point], "paths": [native_path], "candidates": [candidate],
            "cells": [{"cell_id": "cell-1", "bounds": report["terrain"]["cells"][0]["bounds"],
                       "sample_id": "p-1", "runtime_point": native_point, "evidence_ids": [native_id]}],
            "jobs": [{"request": {"request_id": "request-1"}, "response_sha256": "fixture-hash"}]}
        report["footprints"]["candidates"][0]["runtime_validation"] = candidate
        _, payload, page = self.render(report, evidence)
        self.assertEqual(payload["records"]["p-1"]["terrain_z"], 10)
        self.assertEqual(payload["records"][native_id]["runtime_floor_z"], 10.01)
        self.assertIn("runtime_job:request-1", payload["records"])
        runtime_features = [f for f in payload["features"].values() if f["layer"] == "runtime"]
        for feature in runtime_features:
            self.assertTrue(set(feature["evidence_ids"]) <= payload["records"].keys())
        point_feature = next(f for f in runtime_features if f["record_id"] == native_id)
        self.assertIn("p-1", point_feature["evidence_ids"])
        self.assertIn("runtime_job:request-1", point_feature["evidence_ids"])
        labels = [f["label"] for f in runtime_features]
        self.assertTrue(any("runtime_reachable; native Detour" in label for label in labels))
        self.assertTrue(any("tested_unreachable; actor PathGenerator" in label for label in labels))
        self.assertTrue(any("dynamic_blocked" in f["label"] for f in payload["features"].values()
                            if f["layer"] == "candidates"))
        self.assertIn('stroke="#e8a366"', page)

    def test_semantic_hypotheses_retain_confidence_and_trace_records(self):
        report, evidence = fixture()
        report["semantic_interpretations"] = {"features": [{"id": "semantic:fixture", "classification": "valley",
            "confidence": "possible", "bounds": report["query"]["bounds"],
            "evidence_ids": ["cell-1", "p-1"], "source_feature_id": "terrain_segment_1",
            "status": "geographic_hypothesis", "unknowns": ["Visible identity has not been compared in game."]}]}
        _, payload, page = self.render(report, evidence)
        self.assertIn("semantic:fixture", payload["records"])
        self.assertEqual(payload["records"]["semantic:fixture"]["confidence"], "possible")
        self.assertIn('data-record="semantic:fixture"', page)
        self.assertIn("Confidence: possible", page)
        self.assertIn("diagnostic extents remain inferred", page)

    def test_missing_raw_evidence_keeps_references_and_signals_unresolved_ids(self):
        report, _ = fixture()
        _, payload, page = self.render(report, {})
        self.assertNotIn("p-1", payload["records"])
        self.assertTrue(any("p-1" in f["evidence_ids"] for f in payload["features"].values()))
        self.assertIn("Referenced evidence is absent", page)
        self.assertIn("Evidence not embedded", page)

    def test_unstable_source_snapshot_is_shown_as_unverified(self):
        report, evidence = fixture()
        report["source_snapshot"] = {"stable": False, "changed_paths": ["fixture.map"]}
        result, payload, page = self.render(report, evidence)
        self.assertFalse(result["source_snapshot"]["stable"])
        self.assertIn("Source snapshot is unverified or changed", page)
        self.assertEqual(payload["records"]["region:source_snapshot"]["changed_paths"], ["fixture.map"])
        self.assertTrue(result["diagnostic_only"])

    def test_invalid_native_context_cannot_show_accepted_paths_or_blockers(self):
        report, evidence = fixture()
        point = {"id": "p-1", "evidence_id": "runtime:old:p-1", "x": -50, "y": 0, "z": 10.5,
                 "actor_reachable": True, "dynamic_blocked": True, "validation_usable": False}
        path = {"id": "old-path", "evidence_id": "runtime:old:path", "from_sample_id": "p-1",
                "to_sample_id": "p-2", "runtime_reachable": True, "actor_reachable": True,
                "dynamic_blocked": True, "validation_usable": False,
                "native_detour": {"points": [[-50, 0, 10], [50, 0, 10]]},
                "actor_path": {"points": [[-50, 0, 10], [50, 0, 10]]}}
        report["runtime_validation"] = {"status": "available", "points": [point], "paths": [path]}
        _, payload, page = self.render(report, evidence)
        features = [f for f in payload["features"].values() if f["layer"] == "runtime"]
        self.assertTrue(all(f["unknown"] for f in features))
        self.assertTrue(all("actor_reachable" not in f["label"] and "dynamic_blocked" not in f["label"]
                            for f in features))
        self.assertFalse(payload["records"]["runtime:old:p-1"]["validation_usable"])
        runtime_svg = re.search(r'<g id="layer-runtime".*?</g>', page, re.DOTALL).group(0)
        self.assertNotIn('stroke="#62d9ac"', runtime_svg)
        self.assertNotIn('fill="#ed6c75"', runtime_svg)

    def test_mixed_boot_context_masks_all_native_results_and_candidates(self):
        report, evidence = fixture()
        candidate = report["footprints"]["candidates"][0]
        candidate["runtime_validation"] = {"actor_reachable": True, "runtime_reachable": True,
                                           "dynamic_blocked": False}
        report["runtime_validation"] = {"status": "available", "context_consistent": False,
            "points": [{"id": "p-1", "x": -50, "y": 0, "actor_reachable": True}]}
        _, payload, _ = self.render(report, evidence)
        self.assertTrue(all(f["unknown"] for f in payload["features"].values()
                            if f["layer"] in ("runtime", "candidates")))

    def test_changed_source_never_displays_confirmed_derived_geometry_or_mmap(self):
        report, evidence = fixture()
        report["source_snapshot"]["stable"] = False
        _, payload, page = self.render(report, evidence)
        physical = {"elevation", "slope", "segmentation", "water", "mmap", "barriers", "structures", "candidates"}
        self.assertTrue(all(f["unknown"] for f in payload["features"].values() if f["layer"] in physical))
        mmap_svg = re.search(r'<g id="layer-mmap".*?</g>', page, re.DOTALL).group(0)
        self.assertNotIn('fill="#5bba98"', mmap_svg)
        self.assertIn("MMAP support unknown; source snapshot changed", mmap_svg)
        self.assertEqual(payload["records"]["cell-1"]["navigation_fraction"]["positive"], 1)

    def test_native_job_index_avoids_duplicate_arrays_but_keeps_complete_id_chain(self):
        report, evidence = fixture()
        point = {"id": "p-1", "evidence_id": "runtime:request-1:p-1", "x": -50, "y": 0, "z": 10.5,
                 "geometry_confirmed": True, "dynamic_blocked": True}
        job = {"status": "available", "request": {"request_id": "request-1", "boot_id": "boot-1",
               "points": [{"id": "p-1", "x": -50, "y": 0, "z": 10.5}], "paths": []},
               "reply": {"boot_id": "boot-1", "points": [point], "paths": []},
               "response_sha256": "fixture-hash", "response_path": "reply.response.json"}
        report["runtime_validation"] = {"status": "available", "jobs": [job], "points": [point],
            "cells": [{"cell_id": "cell-1", "bounds": report["terrain"]["cells"][0]["bounds"],
                       "sample_id": "p-1", "runtime_point": point, "evidence_ids": [point["evidence_id"]]}]}
        _, payload, _ = self.render(report, evidence)
        indexed = payload["records"]["runtime_job:request-1"]
        self.assertNotIn("reply", indexed)
        self.assertNotIn("points", indexed["reply_context"])
        self.assertNotIn("points", indexed["request_context"])
        self.assertEqual(indexed["response_sha256"], "fixture-hash")
        self.assertEqual(indexed["evidence_ids"], [point["evidence_id"]])
        self.assertEqual(payload["records"]["runtime:cells:cell-1"]["runtime_point"],
                         {"evidence_id": point["evidence_id"]})
        # The summary cell must not obscure a measured dynamic blocker with an unknown center marker.
        plotted = [f for f in payload["features"].values() if f["layer"] == "runtime"]
        self.assertEqual(len(plotted), 2)
        self.assertTrue(any("dynamic_blocked" in f["label"] for f in plotted))
        for feature in plotted:
            self.assertTrue(set(feature["evidence_ids"]) <= payload["records"].keys())

    def test_static_png_preserves_evidence_index_and_equal_coordinate_scale(self):
        from PIL import Image
        report, evidence = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "preview.png"
            result = render_static_preview(report, evidence, path)
            index_path = Path(result["evidence_index"]["path"])
            index = json.loads(index_path.read_text(encoding="utf-8"))
            self.assertEqual(result["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(result["evidence_index"]["sha256"], hashlib.sha256(index_path.read_bytes()).hexdigest())
            with Image.open(path) as image:
                self.assertEqual(image.format, "PNG")
                self.assertEqual(image.info["DiagnosticOnly"], "true")
                self.assertEqual(image.info["EvidenceIndexSHA256"], result["evidence_index"]["sha256"])
            self.assertEqual(len(result["panels"]), 3)
            self.assertEqual(index["transform"]["orientation"], "+X upward; +Y leftward")
            self.assertTrue(all(panel["rendered_map_pixels"] == [200, 400] for panel in result["panels"]))
            self.assertEqual(len(index["features"]), result["feature_count"])
            self.assertTrue(all(feature["evidence_ids"] and feature["record_id"]
                                for feature in index["features"].values()))
            self.assertTrue(any("p-1" in feature["evidence_ids"] for feature in index["features"].values()))


def math_nan():
    return float("nan")


if __name__ == "__main__":
    unittest.main()
