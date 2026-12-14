import tempfile
import unittest
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from world_inspector.cli import inventory, main, request
from world_inspector.evidence_store import EvidenceStore


class FakeInspector:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.calls = []
        self.navigation = SimpleNamespace(path=lambda *args, **kwargs: {
            "method": "offline_same_tile_internal_polygon_corridor", "status": "available",
            "connected": True, "corridor": [{"polygon_index": 1}],
            "start": {"walkable": True}, "end": {"walkable": True}, "native_path_verified": False})

    def inspect(self, *args, **options):
        self.calls.append((args, options))
        return {"mode": "inspection", "generated_at": "2026-10-01T00:00:00Z", "read_only": True,
                "query": {"map_id": 0, "x": 1, "y": 2, "reference_z": 10}, "map": {"name": "Fixture"},
                "geometry": {"terrain_height": 10, "terrain_slope_degrees": 2,
                             "source_status": {"MAP": "loaded", "VMAP": "loaded"}, "collision_surfaces": []},
                "placement": {"selected_surface": {"z": 10}, "static_geometry_complete": True},
                "liquid": {"status": "no_liquid_found"}, "navigation": {
                    "walkable": True, "status": "available", "surfaces": [{"height": 10}]},
                "content": {"creatures": {"status": "available", "items": [{"guid": 7, "name": "Fixture NPC"}],
                                            "returned": 1, "truncated": False}},
                "description": "Fixture floor at 10 yards; local MMAP support present.",
                "unknowns": ["Native reachability remains unknown."]}


class CliTests(unittest.TestCase):
    def test_inventory_counts_swapped_vmap_names_and_extended_map_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for child in ("maps", "vmaps", "mmaps"):
                (root / child).mkdir()
            for child, name in (("vmaps", "000_30_48.vmtile"), ("vmaps", "000.vmtree"),
                                ("vmaps", "1000_30_48.vmtile"), ("maps", "0004830.map"),
                                ("mmaps", "0004830.mmtile")):
                (root / child / name).touch()
            inspector = SimpleNamespace(data_dir=root, dbc=SimpleNamespace(maps={}, errors=[]))
            rows = {row["id"]: row for row in inventory(inspector)["maps"]}
            self.assertEqual(rows[0]["available_files"]["vmaps"], 1)
            self.assertEqual(rows[0]["available_files"]["maps"], 1)
            self.assertEqual(rows[1000]["available_files"]["vmaps"], 1)

    def test_mutation_operations_and_unknown_arguments_are_rejected(self):
        for payload in ({"op": "place", "entry": 1}, {"op": "inspect", "map_id": 0, "x": 1, "y": 2,
                                                       "sql": "UPDATE creature SET id=1"}):
            with self.assertRaises(ValueError):
                request(None, payload)

    def test_point_default_summary_persists_and_explicit_drilldown_is_targeted(self):
        with tempfile.TemporaryDirectory() as directory:
            data, store = Path(directory) / "data", Path(directory) / "store"
            inspector = FakeInspector(data)
            summary = request(inspector, {"op": "inspect", "map_id": 0, "x": 1, "y": 2}, str(store))
            self.assertEqual("summary", summary["output_detail"])
            self.assertEqual(10, summary["selected_floor"]["z"])
            self.assertNotIn("geometry", summary)
            self.assertTrue((store / "index.sqlite3").is_file())
            identifier = next(value for value in summary["section_ids"] if value.startswith("section:placement:"))
            record = request(inspector, {"op": "evidence", "report_id": summary["report_id"],
                                         "evidence_id": identifier}, str(store))
            self.assertEqual("available", record["status"])
            self.assertEqual(10, record["variants"][0]["record"]["measurement"]["selected_surface"]["z"])
            self.assertNotIn("geometry", record)
            self.assertTrue(record["historical_snapshot"])
            self.assertTrue(record["fresh_runtime_validation_required"])

    def test_explicit_full_point_output_preserves_authoritative_report_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            inspector = FakeInspector(Path(directory) / "data")
            full = request(inspector, {"op": "inspect", "map_id": 0, "x": 1, "y": 2,
                                       "output_detail": "full"}, str(Path(directory) / "store"))
            self.assertEqual(10, full["geometry"]["terrain_height"])
            self.assertIn("persistence", full)
            self.assertEqual("Fixture NPC", full["content"]["creatures"]["items"][0]["name"])

    def test_invalid_mutations_point_arguments_and_output_detail_do_not_touch_disk(self):
        payloads = ({"op": "spawn"}, {"op": "inspect", "map_id": 0, "x": 1},
                    {"op": "inspect", "map_id": 0, "x": 1, "y": 2, "sql": "UPDATE creature SET id=1"},
                    {"op": "inspect", "map_id": 0, "x": 1, "y": 2, "output_detail": "raw-everything"})
        for payload in payloads:
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as directory:
                inspector = FakeInspector(Path(directory) / "data")
                store = Path(directory) / "store"
                with self.assertRaises(ValueError):
                    request(inspector, payload, str(store))
                self.assertFalse(store.exists())
                self.assertEqual([], inspector.calls)

    def test_invalid_archive_schema_and_limit_do_not_create_store(self):
        for payload in ({"op": "evidence"}, {"op": "saved", "limit": 0}, {"op": "saved", "limit": True}):
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as directory:
                inspector = FakeInspector(Path(directory) / "data")
                store = Path(directory) / "store"
                with self.assertRaises(ValueError):
                    request(inspector, payload, str(store))
                self.assertFalse(store.exists())

    def test_path_archive_retains_exact_query_coordinates_and_map(self):
        with tempfile.TemporaryDirectory() as directory:
            inspector = FakeInspector(Path(directory) / "data")
            payload = {"op": "path", "map_id": 0, "start": [1, 2, 10], "end": [10, 20, 12], "max_tiles": 4}
            result = request(inspector, payload, str(Path(directory) / "store"))
            self.assertEqual("path", result["mode"])
            self.assertEqual({name: payload[name] for name in ("map_id", "start", "end", "max_tiles")},
                             {name: result["query"][name] for name in ("map_id", "start", "end", "max_tiles")})
            self.assertEqual("yards", result["query"]["coordinate_units"])
            self.assertFalse(result["native_path_verified"])
            self.assertEqual("unknown", result["runtime_reachability"])

    def test_cli_text_point_persists_and_prints_followup_report_identifier(self):
        with tempfile.TemporaryDirectory() as directory:
            data, store = Path(directory) / "data", Path(directory) / "store"
            inspector = FakeInspector(data)
            output = io.StringIO()
            with patch("world_inspector.cli.WorldInspector", return_value=inspector), redirect_stdout(output):
                result = main(["--data-dir", str(data), "--store-dir", str(store), "inspect",
                               "--map", "0", "--x", "1", "--y", "2", "--format", "text"])
            self.assertEqual(0, result)
            summaries = EvidenceStore(data, store).list_summaries()["summaries"]
            self.assertEqual(1, len(summaries))
            self.assertIn(summaries[0]["report_id"], output.getvalue())
            self.assertIn("Fixture floor", output.getvalue())

    def test_jsonl_global_store_and_output_detail_are_respected(self):
        with tempfile.TemporaryDirectory() as directory:
            data, store = Path(directory) / "data", Path(directory) / "store"
            inspector = FakeInspector(data)
            lines = [json.dumps({"op": "inspect", "map_id": 0, "x": 1, "y": 2}), json.dumps({"op": "saved"})]
            output = io.StringIO()
            with patch("world_inspector.cli.WorldInspector", return_value=inspector), redirect_stdout(output), \
                    patch("sys.stdin", io.StringIO("\n".join(lines) + "\n")):
                result = main(["--data-dir", str(data), "--store-dir", str(store), "--output-detail", "full", "jsonl"])
            self.assertEqual(0, result)
            rows = [json.loads(line) for line in output.getvalue().splitlines()]
            self.assertTrue(rows[0]["ok"])
            self.assertIn("geometry", rows[0]["result"])
            self.assertEqual(1, len(rows[1]["result"]["summaries"]))


if __name__ == "__main__":
    unittest.main()
