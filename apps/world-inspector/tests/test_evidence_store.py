"""Persistent compact archives and exact-input/source-aware derived cache reuse."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from world_inspector import evidence_store, region_cache
from world_inspector.evidence_store import EvidenceStore, concise_summary


BOUNDS = {"min_x": 0, "max_x": 100, "min_y": 0, "max_y": 100}


class EvidenceStoreTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.data = self.root / "Data"
        for name in ("maps", "vmaps", "mmaps", "dbc"):
            (self.data / name).mkdir(parents=True)
        self.source = self.data / "maps" / "0003030.map"
        self.source.write_bytes(b"terrain v1")
        self.code_patch = patch.object(region_cache, "_implementation_fingerprint", return_value="implementation1")
        self.code_mock = self.code_patch.start()
        self.addCleanup(self.code_patch.stop)
        self.store = EvidenceStore(self.data, self.root / "evidence")
        self.query = {"map_id": 0, "bounds": BOUNDS, "phase_mask": 1, "spawn_mask": 1,
                      "footprint_options": {"actor_height_yards": 2}, "detail": "standard"}
        self.cells = [{"id": "cell-1", "bounds": BOUNDS, "sample_ids": ["sample-1"],
                       "center_sample_id": "sample-1", "depth": 0}]
        self.sources = [{"id": "source-1", "path": str(self.source),
                         "sha256": hashlib.sha256(self.source.read_bytes()).hexdigest()}]
        self.observations = {"sample-1": {"id": "sample-1", "x": 50, "y": 50, "z": 10, "terrain_z": 10,
                                          "point_evidence": {}, "nav_agent_settings": {},
                                          "source_ids": ["source-1"]}}
        self.terrain = {"cells": [{"id": "cell-1", "bounds": BOUNDS, "sample_ids": ["sample-1"],
                                   "elevation_mean": 10}], "features": [], "segments": [],
                        "statistics": {"elevation_min": 10, "elevation_max": 10, "elevation_range_yards": 0}}
        self.report = {"mode": "region", "generated_at": "2026-10-01T00:00:00Z", "query": self.query,
                       "map": {"name": "Fixture"}, "terrain": self.terrain,
                       "source_manifest": self.sources, "source_snapshot": {"stable": True},
                       "sampling": {"total_unique_samples": 1, "survey_sample_count": 1},
                       "occupancy": {"counts": {"creatures": {"recorded_inside_region": 2,
                                                              "complete_recorded_query": True, "lower_bound": 2}},
                                     "creatures": [{"evidence_id": "creature:1", "guid": 1, "x": 50, "y": 50}],
                                     "queries": [{"id": "content_query:0", "provenance": {"read_only": True}}]},
                       "footprints": {"candidates": [{"id": "footprint-1", "center": {"x": 50, "y": 50},
                                                       "bounds": BOUNDS, "status": "provisional_sampled_footprint",
                                                       "assessment": {"mmap_supported": True}}]},
                       "semantic_interpretations": {"features": [
                           {"id": "semantic:1", "classification": "valley", "confidence": "possible",
                            "bounds": BOUNDS, "evidence_ids": ["sample-1", "cell-1"]}]},
                       "runtime_validation": {"status": "available", "context_consistent": True, "points": [
                           {"id": "sample-1", "evidence_id": "runtime:job:sample-1", "geometry_confirmed": True}]},
                       "unknowns": [f"Unknown {index}" for index in range(20)]}
        self.evidence = {"samples": list(self.observations.values()), "sampling_cells": self.cells,
                         "raw_content_queries": [{"creatures": {"items": [{"guid": 1}]}}]}

    def save(self):
        return self.store.save(self.report, self.evidence)

    def cache_terrain(self):
        result = self.store.save_terrain(self.query, self.cells, self.observations, self.terrain, self.sources)
        self.assertEqual("saved", result["status"])
        return result

    def test_summary_is_bounded_semantic_and_has_explicit_historical_limits(self):
        summary = concise_summary(self.report)
        self.assertEqual(BOUNDS, summary["bounds"])
        self.assertEqual(["footprint-1"], summary["candidate_ids"])
        self.assertEqual("semantic:1", summary["semantic_features"][0]["id"])
        self.assertEqual(12, len(summary["unknowns"]))
        self.assertEqual(8, summary["unknowns_omitted"])
        self.assertEqual("available", summary["runtime"]["status_at_capture"])
        self.assertTrue(summary["runtime"]["fresh_runtime_validation_required"])
        self.assertTrue(summary["gameplay_provenance"]["fresh_database_queries_required"])
        self.assertNotIn("samples", summary)

    def test_point_summary_has_floor_liquid_mmap_counts_and_source_status(self):
        point = {"query": {"map_id": 0, "x": 50, "y": 50, "reference_z": 10}, "mode": "inspection",
                 "geometry": {"terrain_height": 9, "terrain_slope_degrees": 4, "collision_surfaces": [{"z": 10}],
                              "source_status": {"MAP": "loaded", "VMAP": "unknown"}},
                 "placement": {"selected_surface": {"z": 10}, "static_geometry_complete": False},
                 "liquid": {"status": "no_liquid_found"}, "navigation": {"walkable": True, "surfaces": [1, 2]},
                 "content": {"creatures": {"items": [{"guid": 1}], "returned": 1, "truncated": False}}}
        summary = concise_summary(point)
        self.assertEqual("point", summary["mode"])
        self.assertEqual(10, summary["selected_floor"]["z"])
        self.assertEqual("unknown", summary["source_presence"]["VMAP"])
        self.assertTrue(summary["mmap"]["local_support"])
        self.assertEqual(2, summary["mmap"]["surface_count"])
        self.assertEqual(1, summary["content"]["creatures"]["returned"])
        self.assertEqual("unknown", summary["runtime_reachability"])

    def test_path_summary_never_upgrades_offline_corridor_to_native_access(self):
        path = {"method": "offline_same_tile_internal_polygon_corridor", "connected": True,
                "corridor": [1, 2], "start": {"walkable": True}, "end": {"walkable": True}}
        summary = concise_summary(path)
        self.assertEqual("path", summary["mode"])
        self.assertTrue(summary["offline_corridor_connected"])
        self.assertFalse(summary["native_path_verified"])
        self.assertEqual("unknown", summary["runtime_reachability"])

    def test_store_round_trip_is_idempotent_and_data_sources_are_untouched(self):
        before = self.source.read_bytes()
        first, second = self.save(), self.save()
        self.assertEqual(first["report_id"], second["report_id"])
        self.assertEqual(first["region_id"], second["region_id"])
        self.assertEqual(1, len(self.store.list_summaries()["summaries"]))
        self.assertEqual(before, self.source.read_bytes())
        self.assertEqual([], list((self.root / "evidence").rglob("*.tmp")))
        self.assertEqual(first["summary"], self.store.summary(first["report_id"])["summary"])

    def test_reopened_store_can_find_summary_and_single_evidence_record(self):
        saved = self.save()
        reopened = EvidenceStore(self.data, self.root / "evidence")
        row = reopened.drilldown(saved["report_id"], "semantic:1")
        self.assertEqual("available", row["status"])
        self.assertEqual("valley", row["variants"][0]["record"]["classification"])
        self.assertNotIn("samples", row)
        self.assertTrue(row["historical_snapshot"])

    def test_shared_cell_id_preserves_sampling_and_modeled_terrain_variants(self):
        saved = self.save()
        row = self.store.drilldown(saved["report_id"], "cell-1")
        self.assertEqual(2, len(row["variants"]))
        self.assertTrue(any("elevation_mean" in variant["record"] for variant in row["variants"]))
        self.assertTrue(any("depth" in variant["record"] for variant in row["variants"]))

    def test_content_source_and_runtime_evidence_ids_are_directly_retrievable(self):
        saved = self.save()
        for identifier in ("creature:1", "content_query:0", "source-1", "runtime:job:sample-1", "sample-1"):
            with self.subTest(identifier=identifier):
                self.assertEqual("available", self.store.drilldown(saved["report_id"], identifier)["status"])

    def test_capture_changes_create_new_report_but_keep_same_region_identity(self):
        old = self.save()
        self.report["generated_at"] = "2026-10-01T01:00:00Z"
        self.report["occupancy"]["counts"]["creatures"]["recorded_inside_region"] = 3
        new = self.save()
        self.assertNotEqual(old["report_id"], new["report_id"])
        self.assertEqual(old["region_id"], new["region_id"])
        rows = self.store.list_summaries(region_id=old["region_id"])["summaries"]
        self.assertEqual(2, len(rows))
        self.assertEqual(new["report_id"], rows[0]["report_id"])

    def test_historical_runtime_success_never_claims_current_after_source_changes(self):
        saved = self.save()
        self.source.write_bytes(b"terrain v2")
        summary = self.store.summary(saved["report_id"])
        self.assertTrue(summary["historical_snapshot"])
        self.assertTrue(summary["fresh_runtime_validation_required"])
        self.assertTrue(summary["fresh_database_queries_required"])

    def test_unknown_and_traversal_ids_are_bounded_and_cannot_read_arbitrary_files(self):
        saved = self.save()
        self.assertEqual("unknown", self.store.drilldown(saved["report_id"], "missing")["status"])
        self.assertEqual("unknown", self.store.summary("report-" + "0" * 64)["status"])
        for identifier in ("../secrets", "report-../secrets", "", None):
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                self.store.summary(identifier)
        self.assertEqual([], self.store.list_summaries(region_id="' OR 1=1 --")["summaries"])

    def test_store_directory_cannot_be_under_data_dir(self):
        for path in (self.data, self.data / "evidence", self.data / "maps" / ".." / "evidence"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                EvidenceStore(self.data, path)

    def test_summary_and_drilldown_limits_are_validated(self):
        saved = self.save()
        for limit in (0, 101, True):
            with self.assertRaises(ValueError):
                self.store.list_summaries(limit)
        for identifier in ("", "x" * 1025, None):
            with self.assertRaises(ValueError):
                self.store.drilldown(saved["report_id"], identifier)

    def test_corrupt_indexed_evidence_is_unknown_without_dumping_other_records(self):
        saved = self.save()
        path = self.store._path(saved["report_id"], "records.jsonl")
        path.write_bytes(b"changed")
        row = self.store.drilldown(saved["report_id"], "sample-1")
        self.assertEqual("unknown", row["status"])
        self.assertIn("corrupt", row["reason"])

    def test_invalid_sqlite_record_offsets_are_rejected_before_file_read(self):
        saved = self.save()
        db = sqlite3.connect(self.store.index_path)
        try:
            db.execute("UPDATE records SET byte_offset=-1 WHERE report_id=?", (saved["report_id"],))
            db.commit()
        finally:
            db.close()
        self.assertEqual("unknown", self.store.drilldown(saved["report_id"], "sample-1")["status"])

    def test_archive_size_limit_and_atomic_failure_preserve_existing_index(self):
        saved = self.save()
        before = Path(saved["snapshot_path"]).read_bytes()
        with patch.object(evidence_store, "MAX_SNAPSHOT_BYTES", 10), self.assertRaises(ValueError):
            self.save()
        with patch.object(evidence_store.os, "replace", side_effect=PermissionError("locked")):
            with self.assertRaises(PermissionError):
                self.save()
        self.assertEqual(before, Path(saved["snapshot_path"]).read_bytes())
        self.assertEqual(1, len(self.store.list_summaries()["summaries"]))
        self.assertEqual([], list((self.root / "evidence").rglob("*.tmp")))

    def test_save_point_has_stable_section_ids_and_does_not_mutate_original(self):
        point = {"mode": "inspection", "query": {"map_id": 0, "x": 1, "y": 2},
                 "placement": {"selected_surface": {"z": 3}}, "liquid": {"status": "no_liquid_found"}}
        before = deepcopy(point)
        first, second = self.store.save_point(point), self.store.save_point(point)
        self.assertEqual(first["report_id"], second["report_id"])
        self.assertTrue(first["section_ids"])
        self.assertEqual("point", first["summary"]["mode"])
        self.assertEqual(before, point)
        self.assertEqual("available", self.store.drilldown(first["report_id"], first["section_ids"][0])["status"])

    def test_point_content_and_source_provenance_receive_direct_lookup_ids(self):
        point = {"mode": "inspection", "query": {"map_id": 0, "x": 1, "y": 2},
                 "content": {"creatures": {"items": [{"guid": 42, "name": "Fixture actor"}]}},
                 "geometry": {"provenance": self.sources}}
        saved = self.store.save_point(point)
        self.assertEqual(["content:creatures:0:42"], saved["content_ids"])
        row = self.store.drilldown(saved["report_id"], saved["content_ids"][0])
        self.assertEqual("Fixture actor", row["variants"][0]["record"]["measurement"]["name"])
        self.assertEqual(1, len(saved["source_ids"]))
        self.assertEqual("available", self.store.drilldown(saved["report_id"], saved["source_ids"][0])["status"])

    def test_summary_file_corruption_is_explicit_and_list_skips_it(self):
        saved = self.save()
        self.store._path(saved["report_id"], "summary.json").write_text("[]", encoding="utf-8")
        self.assertEqual("unknown", self.store.summary(saved["report_id"])["status"])
        rows = self.store.list_summaries()
        self.assertEqual([], rows["summaries"])
        self.assertEqual(1, rows["corrupt_or_missing_summaries"])

    def test_anchor_evidence_alias_is_retrievable(self):
        self.report["occupancy"]["access_anchors"] = [
            {"id": "access_anchor:flight:1", "position": [5, 5, 10], "evidence_ids": ["anchor:flight:1"]}]
        saved = self.save()
        self.assertEqual("available", self.store.drilldown(saved["report_id"], "anchor:flight:1")["status"])

    def test_save_does_not_mutate_or_duplicate_raw_evidence_in_report_archive(self):
        self.report["raw_evidence"] = self.evidence
        before = deepcopy(self.report)
        saved = self.save()
        snapshot = json.loads(Path(saved["snapshot_path"]).read_text(encoding="utf-8"))
        self.assertNotIn("raw_evidence", snapshot["report"])
        self.assertEqual(self.evidence, snapshot["evidence"])
        self.assertEqual(before, self.report)

    def test_terrain_cache_round_trip_binds_exact_cells_and_query(self):
        self.cache_terrain()
        result = self.store.load_terrain(self.query, self.cells)
        self.assertEqual(self.terrain, result)
        self.assertEqual("hit", self.store.cache_metadata["status"])
        for changed in (dict(self.query, phase_mask=2), dict(self.query, detail="fine"),
                        dict(self.query, footprint_options={"actor_height_yards": 3})):
            self.assertIsNone(self.store.load_terrain(changed, self.cells))
        self.assertIsNone(self.store.load_terrain(self.query, [dict(self.cells[0], depth=1)]))

    def test_changed_source_bytes_even_with_same_timestamp_invalidate_derivation(self):
        self.cache_terrain()
        original = self.source.stat()
        self.source.write_bytes(b"terrain v2")
        os.utime(self.source, ns=(original.st_atime_ns, original.st_mtime_ns))
        self.assertIsNone(self.store.load_terrain(self.query, self.cells))
        self.assertEqual("miss", self.store.cache_metadata["status"])

    def test_new_missing_tile_or_deleted_source_invalidates_derivation(self):
        self.cache_terrain()
        (self.data / "vmaps" / "new.vmtile").write_bytes(b"new")
        self.assertIsNone(self.store.load_terrain(self.query, self.cells))
        self.source.unlink()
        self.assertIsNone(self.store.load_terrain(self.query, self.cells))

    def test_mid_analysis_inventory_change_refuses_cache_save(self):
        (self.data / "mmaps" / "new.mmtile").write_bytes(b"new")
        result = self.store.save_terrain(self.query, self.cells, self.observations, self.terrain, self.sources)
        self.assertEqual("not_saved_sources_changed", result["status"])

    def test_new_implementation_fingerprint_does_not_reuse_derived_model(self):
        self.cache_terrain()
        self.code_mock.return_value = "implementation2"
        self.assertIsNone(self.store.load_terrain(self.query, self.cells))
        self.assertIn("implementation changed", self.store.cache_metadata["reason"])

    def test_implementation_change_during_analysis_cannot_stamp_old_value_as_new_code(self):
        self.code_mock.return_value = "implementation2"
        result = self.store.save_terrain(self.query, self.cells, self.observations, self.terrain, self.sources)
        self.assertEqual("not_saved_implementation_changed", result["status"])
        self.assertFalse((self.store.directory / "derived").exists())

    def test_new_store_after_code_change_has_separate_derivation_identity(self):
        original = self.cache_terrain()["key"]
        self.code_mock.return_value = "implementation2"
        newer = EvidenceStore(self.data, self.root / "evidence")
        self.assertIsNone(newer.load_terrain(self.query, self.cells))
        result = newer.save_terrain(self.query, self.cells, self.observations, self.terrain, self.sources)
        self.assertEqual("saved", result["status"])
        self.assertNotEqual(original, result["key"])

    def test_runtime_and_gameplay_evidence_cannot_enter_terrain_cache(self):
        for field in ("runtime_validation", "runtime_reachable", "actor_reachable", "creatures", "occupancy"):
            value = dict(self.terrain, **{field: []})
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.store.save_terrain(self.query, self.cells, self.observations, value, self.sources)
        with self.assertRaises(ValueError):
            self.store.load_derivation("runtime", self.query, {})

    def test_occupancy_derivation_requires_exact_fresh_content_inputs(self):
        inputs = {"content_reports": [{"status": "available", "creatures": {"items": [{"guid": 1}]}}],
                  "cells": self.cells, "anchors": []}
        value = {"counts": {"creatures": 1}, "creatures": [{"guid": 1}]}
        result = self.store.save_derivation("occupancy", self.query, inputs, value, self.sources, self.observations)
        self.assertEqual("saved", result["status"])
        self.assertEqual(value, self.store.load_derivation("occupancy", self.query, inputs))
        self.assertTrue(self.store.cache_metadata["gameplay_requires_fresh_inputs"])
        changed = deepcopy(inputs)
        changed["content_reports"][0]["creatures"]["items"].append({"guid": 2})
        self.assertIsNone(self.store.load_derivation("occupancy", self.query, changed))
        with self.assertRaises(ValueError):
            self.store.load_derivation("occupancy", self.query, {"cells": self.cells})

    def test_corrupt_derived_json_or_payload_checksum_is_a_cache_miss(self):
        self.cache_terrain()
        cache, path = self.store._derivation("terrain", self.query, {"cells": self.cells})
        path.write_text("[]", encoding="utf-8")
        self.assertIsNone(self.store.load_terrain(self.query, self.cells))
        self.cache_terrain()
        document = json.loads(path.read_text(encoding="utf-8"))
        document["value"]["statistics"]["elevation_min"] = -99
        path.write_text(json.dumps(document), encoding="utf-8")
        self.assertIsNone(self.store.load_terrain(self.query, self.cells))

    def test_derived_output_never_mutates_supplied_measurements(self):
        before = deepcopy((self.cells, self.observations, self.terrain))
        self.cache_terrain()
        loaded = self.store.load_terrain(self.query, self.cells)
        loaded["statistics"]["elevation_min"] = 999
        self.assertEqual(before, (self.cells, self.observations, self.terrain))


if __name__ == "__main__":
    unittest.main()
