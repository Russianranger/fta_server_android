import json
from pathlib import Path
import tempfile
import unittest

from world_inspector.cli import request
from world_inspector.region import RegionInspector, adaptive_cells, normalize_query


class FakePoint:
    def __init__(self, directory):
        self.data_dir = Path(directory)
        self.dbc = object()
        self.content = None
        self.calls = []

    def inspect(self, map_id, x, y, z=None, radius=100, **options):
        self.calls.append((x, y, options))
        return {"query": {"map_id": map_id, "x": x, "y": y, "reference_z": z},
                "map": {"id": map_id, "name": "Fixture world"},
                "geometry": {"terrain_height": 10, "terrain_hole": False, "terrain_slope_degrees": 0,
                             "terrain_normal": [0, 0, 1], "collision_surfaces": [], "nearby_structures": [],
                             "source_status": {"MAP": "loaded", "VMAP": "loaded"}, "provenance": []},
                "placement": {"selected_surface": {"z": 10, "source": "map_terrain", "slope_degrees": 0},
                              "static_geometry_complete": True},
                "liquid": {"status": "no_liquid_found", "in_water": False, "underwater": False},
                "navigation": {"walkable": True, "selected": {"source": "fixture"},
                               "sources": [{"path": "fixture", "walkable_height": 2,
                                            "walkable_radius": 0.5, "walkable_climb": 1}]},
                "location": {"area": {"id": 1, "name": "Fixture land"},
                             "zone": {"id": 1, "name": "Fixture land"}, "indoors": False},
                "dbc_sources": [], "nearby_flight_nodes": [], "nearby_safe_locations": [],
                "nearby_area_triggers": []}


class RegionTests(unittest.TestCase):
    def query(self, **options):
        return normalize_query(map_id=0, center_x=-6600, center_y=-3300, width=400, height=400, **options)

    def test_explicit_meter_dimensions_leave_coordinates_in_yards(self):
        result = self.query(units="meters", footprint=(18.288, 18.288), actor_height=1.8288)
        self.assertAlmostEqual(result["bounds"]["max_x"] - result["bounds"]["min_x"], 400 / 0.9144)
        self.assertAlmostEqual(result["footprint_options"]["footprint_width_yards"], 20)
        self.assertAlmostEqual(sum(result["bounds"][key] for key in ("min_x", "max_x")) / 2, -6600)

    def test_bounds_and_center_are_exclusive(self):
        with self.assertRaises(ValueError):
            self.query(min_x=1, max_x=2, min_y=1, max_y=2)

    def test_invalid_scopes_masks_budgets(self):
        for options in ({"max_samples": 0}, {"max_samples": True}, {"phase_mask": 0},
                        {"detail": "zone"}, {"actor_height": 30}, {"footprint": [0, 20]}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.query(**options)
        with self.assertRaises(ValueError):
            normalize_query(map_id=0, min_x=0, max_x=1001, min_y=0, max_y=100)

    def test_adaptive_cells_cover_entire_rectangle_without_overlap(self):
        bounds = {"min_x": 0, "max_x": 100, "min_y": 0, "max_y": 100}
        observations = {}
        def observe(x, y):
            key = str((x, y))
            observations[key] = {"id": key, "terrain_z": x if x < 50 else 50,
                                 "slope_degrees": 30 if x < 50 else 0, "terrain_hole": False,
                                 "nav_support": True, "liquid_status": "no_liquid_found", "indoors": False,
                                 "surface_source": "map_terrain", "collision_layers": [], "structure_ids": [], "z": 10}
            return observations[key]
        cells, sampling = adaptive_cells(bounds, observe, observations, [], "standard", 100)
        self.assertAlmostEqual(sum(cell["area_yards2"] for cell in cells), 10000)
        self.assertLessEqual(len(observations), 100)
        self.assertTrue(any(cell["depth"] > 0 for cell in cells))
        for first in cells:
            for second in cells:
                if first["id"] >= second["id"]:
                    continue
                a, b = first["bounds"], second["bounds"]
                self.assertFalse(a["min_x"] < b["max_x"] and b["min_x"] < a["max_x"] and
                                 a["min_y"] < b["max_y"] and b["min_y"] < a["max_y"])
        self.assertEqual(sampling["method"], "priority quadtree, shared corners and centers")

    def test_no_database_still_produces_region_and_complete_footprints(self):
        with tempfile.TemporaryDirectory() as directory:
            point = FakePoint(directory)
            # No real source files: remove synthetic navigation provenance from registry.
            original = point.inspect
            def inspect(*args, **kwargs):
                result = original(*args, **kwargs)
                source = Path(directory) / "fixture.mmtile"
                source.write_bytes(b"fixture")
                import hashlib
                result["navigation"]["sources"][0].update(
                    path=str(source), sha256=hashlib.sha256(b"fixture").hexdigest())
                result["navigation"]["selected"]["source"] = str(source)
                return result
            point.inspect = inspect
            result = RegionInspector(point).inspect(map_id=0, center_x=0, center_y=0, width=100, height=100,
                                                    max_samples=350, candidate_limit=2, include_evidence=True)
            self.assertEqual(len(result["footprints"]["candidates"]), 2)
            self.assertTrue(result["read_only"])
            self.assertLessEqual(result["sampling"]["total_unique_samples"], 350)
            self.assertIsNone(result["occupancy"]["counts"]["creatures"]["exact_recorded_count"])
            self.assertTrue(all(options["include_content"] is False for _, _, options in point.calls))
            ids = {row["id"] for row in result["raw_evidence"]["samples"]}
            for candidate in result["footprints"]["candidates"]:
                self.assertTrue(candidate["sampling"]["complete"])
                self.assertTrue(set(candidate["sampling"]["sample_ids"]) <= ids)
            json.dumps(result, allow_nan=False)

    def test_jsonl_rejects_mutations_and_unknown_region_arguments(self):
        for payload in ({"op": "spawn"}, {"op": "region", "map_id": 0, "apply": True}):
            with self.assertRaises(ValueError):
                request(None, payload)

    def test_evidence_cannot_write_into_data_dir(self):
        from world_inspector.region import save_evidence
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                save_evidence({}, {}, Path(directory) / "reports", directory)

    def test_mid_survey_versions_do_not_overwrite_earlier_provenance(self):
        import hashlib
        with tempfile.TemporaryDirectory() as directory:
            point = FakePoint(directory)
            original = point.inspect
            source = Path(directory) / "changing.mmtile"
            def inspect(*arguments, **options):
                result = original(*arguments, **options)
                data = b"old" if len(point.calls) == 1 else b"new"
                source.write_bytes(data)
                result["navigation"]["sources"][0].update(path=str(source), sha256=hashlib.sha256(data).hexdigest())
                result["navigation"]["selected"]["source"] = str(source)
                return result
            point.inspect = inspect
            result = RegionInspector(point).inspect(map_id=0, center_x=0, center_y=0, width=100, height=100,
                                                    max_samples=350, candidate_limit=1)
            self.assertFalse(result["source_snapshot"]["stable"])
            self.assertEqual(len(result["source_manifest"]), 2)
            self.assertIn("Source files changed", result["description"])
            self.assertNotIn("passed the requested", result["description"])
            self.assertTrue(all(row["status"] == "unverified_source_snapshot"
                                for row in result["footprints"]["candidates"]))


if __name__ == "__main__":
    unittest.main()
