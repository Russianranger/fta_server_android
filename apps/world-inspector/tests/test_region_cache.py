import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from world_inspector import region_cache
from world_inspector.region_cache import RegionCache


class RegionCacheTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.data = self.root / "Data"
        for name in ("maps", "vmaps", "mmaps", "dbc"):
            (self.data / name).mkdir(parents=True)
        self.source = self.data / "maps" / "0003030.map"
        self.source.write_bytes(b"original terrain")
        self.cache_dir = self.root / "derived"
        self.query = {"map_id": 0, "bounds": {"min_x": 0, "max_x": 20, "min_y": 0, "max_y": 20},
                      "phase_mask": 1, "spawn_mask": 1, "surface_policy": "auto", "detail": "area"}
        self.payload = {"observations": {"sample_1": {"id": "sample_1", "x": 5, "y": 5, "terrain_z": 42,
                                                      "nav_support": True, "point_evidence": {},
                                                      "nav_agent_settings": {}, "source_ids": ["source_1"]}},
                        "structures": [{"spawn_id": 7, "model": "tower.vmo"}], "sources": self.provenance()}
        self.real_code_fingerprint = region_cache._implementation_fingerprint
        # Other agents may be finishing package files while these tests run;
        # pin implementation identity except in its dedicated regression test.
        self.code_patch = patch.object(region_cache, "_implementation_fingerprint", return_value="implementation_a")
        self.code_mock = self.code_patch.start()
        self.addCleanup(self.code_patch.stop)

    def provenance(self):
        return [{"id": "source_1", "path": str(self.source),
                 "sha256": hashlib.sha256(self.source.read_bytes()).hexdigest()}]

    def saved(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        self.assertEqual(cache.save(self.payload, self.provenance())["status"], "saved")
        return cache

    def test_round_trip_verifies_sources_and_does_not_modify_data(self):
        before = self.source.stat()
        cache = self.saved()
        loaded = RegionCache(self.data, self.cache_dir, self.query)
        self.assertEqual(loaded.load(), self.payload)
        self.assertEqual(loaded.metadata["status"], "hit")
        self.assertEqual(loaded.metadata["sources_verified"], 1)
        self.assertFalse(loaded.metadata["database_cached"])
        after = self.source.stat()
        self.assertEqual((before.st_size, before.st_mtime_ns), (after.st_size, after.st_mtime_ns))
        self.assertEqual(self.source.read_bytes(), b"original terrain")
        self.assertEqual(list(self.cache_dir.glob("*.tmp")), [])
        self.assertTrue(cache.path.is_file())

    def test_content_hash_detects_edit_with_preserved_size_and_mtime(self):
        self.saved()
        stat = self.source.stat()
        self.source.write_bytes(b"modified terrain")
        os.utime(self.source, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        cache = RegionCache(self.data, self.cache_dir, self.query)
        self.assertIsNone(cache.load())
        self.assertEqual(cache.metadata["status"], "miss")
        self.assertIn("fingerprint changed", cache.metadata["reason"])

    def test_new_previously_missing_tile_invalidates_cache(self):
        self.saved()
        (self.data / "vmaps" / "000_30_31.vmtile").write_bytes(b"new collision tile")
        cache = RegionCache(self.data, self.cache_dir, self.query)
        self.assertIsNone(cache.load())
        self.assertIn("inventory changed", cache.metadata["reason"])

    def test_deleted_tile_invalidates_cache(self):
        self.saved()
        self.source.unlink()
        cache = RegionCache(self.data, self.cache_dir, self.query)
        self.assertIsNone(cache.load())
        self.assertIn("inventory changed", cache.metadata["reason"])

    def test_added_subdirectory_is_in_source_inventory(self):
        self.saved()
        nested = self.data / "mmaps" / "new_tiles"
        nested.mkdir()
        (nested / "0003030.mmtile").write_bytes(b"new mesh")
        cache = RegionCache(self.data, self.cache_dir, self.query)
        self.assertIsNone(cache.load())

    def test_phase_spawn_reference_and_detail_options_have_distinct_identity(self):
        saved = self.saved()
        for name, value in (("phase_mask", 2), ("spawn_mask", 2), ("reference_z", 50), ("detail", "local")):
            with self.subTest(name=name):
                query = dict(self.query, **{name: value})
                cache = RegionCache(self.data, self.cache_dir, query)
                self.assertNotEqual(cache.key, saved.key)
                self.assertIsNone(cache.load())

    def test_query_dictionary_is_frozen_and_order_does_not_affect_identity(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        original_key = cache.key
        reverse = dict(reversed(list(self.query.items())))
        self.assertEqual(RegionCache(self.data, self.cache_dir, reverse).key, original_key)
        self.query["phase_mask"] = 99
        self.assertEqual(cache.query["phase_mask"], 1)
        self.assertEqual(cache.key, original_key)

    def test_corrupt_json_or_wrong_document_identity_returns_a_miss(self):
        cache = self.saved()
        cache.path.write_text("{incomplete", encoding="utf-8")
        self.assertIsNone(cache.load())
        self.assertIn("corrupt", cache.metadata["reason"])
        self.assertEqual(cache.save(self.payload, self.provenance())["status"], "saved")
        document = json.loads(cache.path.read_text(encoding="utf-8"))
        document["query"]["phase_mask"] = 100
        cache.path.write_text(json.dumps(document), encoding="utf-8")
        self.assertIsNone(cache.load())
        self.assertIn("identity", cache.metadata["reason"])

    def test_cache_cannot_be_inside_data_dir_even_after_path_normalization(self):
        for path in (self.data, self.data / "cache", self.data / "maps" / ".." / "cache"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                RegionCache(self.data, path, self.query)
        RegionCache(self.data, self.root / "Data_cache", self.query)

    def test_mid_survey_source_change_is_not_saved(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        sources = self.provenance()
        stat = self.source.stat()
        self.source.write_bytes(b"modified terrain")
        os.utime(self.source, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        self.assertEqual(cache.save(self.payload, sources)["status"], "not_saved_sources_changed")
        self.assertFalse(cache.path.exists())

    def test_mid_survey_missing_tile_addition_is_not_saved(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        (self.data / "maps" / "0003031.map").write_bytes(b"new terrain")
        self.assertEqual(cache.save(self.payload, self.provenance())["status"], "not_saved_sources_changed")

    def test_implementation_change_invalidates_load_and_save(self):
        cache = self.saved()
        self.code_mock.return_value = "implementation_b"
        self.assertIsNone(cache.load())
        self.assertIn("implementation changed", cache.metadata["reason"])
        self.assertEqual(cache.save(self.payload, self.provenance())["status"], "not_saved_sources_changed")
        newer = RegionCache(self.data, self.cache_dir, self.query)
        self.assertNotEqual(newer.key, cache.key)

    def test_nested_database_content_is_rejected(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        for payload in ({"content": {"creatures": []}},
                        {"observations": {"sample_1": {"content": {"creatures": []}}}}):
            with self.subTest(payload=payload):
                self.assertEqual(cache.save(payload, self.provenance())["status"], "not_saved")
        self.assertFalse(cache.path.exists())

    def test_size_limit_rejects_large_documents_on_save_and_load(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        with patch.object(region_cache, "MAX_CACHE_BYTES", 20):
            self.assertEqual(cache.save(self.payload, self.provenance())["status"], "not_saved")
        cache = self.saved()
        with cache.path.open("wb") as stream:
            stream.truncate(region_cache.MAX_CACHE_BYTES + 1)
        self.assertIsNone(cache.load())
        self.assertIn("limit", cache.metadata["reason"])

    def test_relative_source_path_is_resolved_under_data_dir(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        sources = self.provenance()
        sources[0]["path"] = "maps/0003030.map"
        self.assertEqual(cache.save(self.payload, sources)["status"], "saved")
        self.assertEqual(cache.load(), self.payload)

    def test_source_provenance_round_trips_for_region_report_traceability(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        sources = self.provenance()
        payload = dict(self.payload, sources=[dict(sources[0], id="source_1")])
        self.assertEqual(cache.save(payload, sources)["status"], "saved")
        self.assertEqual(cache.load(), payload)

    def test_failed_atomic_replace_preserves_previous_cache_and_cleans_temp_file(self):
        cache = self.saved()
        before = cache.path.read_bytes()
        with patch.object(region_cache.os, "replace", side_effect=PermissionError("locked")):
            self.assertEqual(cache.save(self.payload, self.provenance())["status"], "not_saved")
        self.assertEqual(cache.path.read_bytes(), before)
        self.assertEqual(list(self.cache_dir.glob("*.tmp")), [])

    def test_unsupplied_survey_hash_is_disclosed(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        saved = cache.save(self.payload, [{"path": str(self.source)}])
        self.assertEqual(saved["status"], "saved")
        self.assertTrue(saved["warnings"])
        self.assertEqual(cache.load(), self.payload)
        self.assertTrue(cache.metadata["warnings"])

    def test_payload_corruption_with_valid_json_is_detected(self):
        cache = self.saved()
        document = json.loads(cache.path.read_text(encoding="utf-8"))
        document["payload"]["observations"]["sample_1"]["terrain_z"] = 99
        cache.path.write_text(json.dumps(document), encoding="utf-8")
        self.assertIsNone(cache.load())
        self.assertIn("checksum", cache.metadata["reason"])

    def test_real_code_fingerprint_uses_bytes_not_timestamps(self):
        package = self.root / "package"
        package.mkdir()
        source = package / "region.py"
        source.write_bytes(b"version = 1\n")
        with patch.object(region_cache, "__file__", str(package / "region_cache.py")):
            before = self.real_code_fingerprint()
            stat = source.stat()
            source.write_bytes(b"version = 2\n")
            os.utime(source, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            self.assertNotEqual(before, self.real_code_fingerprint())

    def test_source_path_outside_static_directories_is_never_hashed(self):
        cache = self.saved()
        outside = self.root / "unrelated.txt"
        outside.write_bytes(b"unrelated")
        self.assertEqual(cache.save(self.payload, [{"path": str(outside)}])["status"], "not_saved")
        document = json.loads(cache.path.read_text(encoding="utf-8"))
        document["sources"][0]["path"] = str(outside)
        cache.path.write_text(json.dumps(document), encoding="utf-8")
        self.assertIsNone(cache.load())
        self.assertIn("inside DataDir", cache.metadata["error"])

    def test_malformed_observation_or_source_manifest_is_a_cache_miss(self):
        cache = self.saved()
        original = cache.path.read_bytes()
        for change in ("row", "source_id", "source_shape"):
            with self.subTest(change=change):
                document = json.loads(original)
                if change == "row":
                    document["payload"]["observations"]["sample_1"] = "invalid row"
                elif change == "source_id":
                    document["payload"]["observations"]["sample_1"]["source_ids"] = ["unresolved"]
                else:
                    document["sources"][0]["size"] = "invalid"
                cache.path.write_text(json.dumps(document), encoding="utf-8")
                self.assertIsNone(cache.load())
                self.assertEqual(cache.metadata["status"], "miss")

    def test_save_metadata_preserves_original_load_outcome(self):
        cache = RegionCache(self.data, self.cache_dir, self.query)
        self.assertIsNone(cache.load())
        metadata = cache.save(self.payload, self.provenance())
        self.assertEqual(metadata["load_status"], "miss")
        self.assertEqual(metadata["load_reason"], "no matching static cache")
        self.assertEqual(cache.load(), self.payload)
        self.assertEqual(cache.save(self.payload, self.provenance())["load_status"], "hit")


if __name__ == "__main__":
    unittest.main()
