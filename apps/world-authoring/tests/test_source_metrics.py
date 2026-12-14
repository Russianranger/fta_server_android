import hashlib
import json
import math
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from world_authoring.coordinates import CHUNK_SIZE, UNIT_SIZE, server_to_noggit
from world_authoring.source_metrics import (
    ClientAssetReader, _decode_alpha, _nearest_distances, analyze_adt,
    analyze_adt_cached, analyze_adt_file, wdt_alpha_mode,
)


def chunk(name, data):
    return name[::-1].encode("ascii") + struct.pack("<I", len(data)) + data


def terrain_chunk(*, slope=0, holes=0, textures=1, alpha=None, compressed=False, invalid_height=False):
    payload = bytearray(128)
    struct.pack_into("<4I", payload, 0, 0x8000, 0, 0, textures)
    struct.pack_into("<I", payload, 52, 123)
    struct.pack_into("<H", payload, 60, holes)
    struct.pack_into("<3f", payload, 104, 0, 0, 10)
    heights = []
    for row in range(9):
        heights.extend([-row * UNIT_SIZE * slope] * 9)
        if row < 8:
            heights.extend([-(row + 0.5) * UNIT_SIZE * slope] * 8)
    if invalid_height:
        heights[0] = math.nan
    struct.pack_into("<I", payload, 20, len(payload) + 8)
    payload += chunk("MCVT", struct.pack("<145f", *heights))
    struct.pack_into("<I", payload, 28, len(payload) + 8)
    layers = struct.pack("<4I", 0, 0, 0, 0)
    for index in range(1, textures):
        length = len(alpha) // (textures - 1) if alpha else 0
        layers += struct.pack("<4I", index, 0x100 | (0x200 if compressed else 0), (index - 1) * length, 17)
    payload += chunk("MCLY", layers)
    if alpha is not None:
        struct.pack_into("<I", payload, 36, len(payload) + 8)
        payload += chunk("MCAL", alpha)
    return chunk("MCNK", payload)


def fixture(*, placement=False, missing_placements=False, extra=b"", **kwargs):
    data = chunk("MVER", struct.pack("<I", 18))
    data += chunk("MTEX", b"a.blp\0b.blp\0c.blp\0")
    data += chunk("MMDX", b"tree.mdx\0") + chunk("MMID", struct.pack("<I", 0))
    data += chunk("MWMO", b"house.wmo\0") + chunk("MWID", struct.pack("<I", 0))
    if not missing_placements:
        m2 = b""
        wmo = b""
        if placement:
            for uid, pos in [(5, (-5, -5, 12)), (6, (-8, -9, 15))]:
                m2 += struct.pack("<2I6f2H", 0, uid, *server_to_noggit(*pos), 0, 45, 0, 2048, 0)
            wmo = struct.pack("<2I12f4H", 0, 7, *server_to_noggit(-20, -20, 13), 0, 0, 0,
                              17080, 10, 17080, 17100, 15, 17100, 0, 1, 2, 0)
        data += chunk("MDDF", m2) + chunk("MODF", wmo)
    return data + terrain_chunk(**kwargs) + extra


class SourceMetricTests(unittest.TestCase):
    def test_flat_terrain_actual_mesh_and_gaps(self):
        report = analyze_adt(fixture(), include_geometry=True)
        self.assertEqual(report["status"], "measured")
        self.assertEqual(report["terrain"]["elevation_yards"]["min"], 10)
        self.assertEqual(report["terrain"]["slope_degrees"]["max"], 0)
        mesh = report["chunks"][0]["mesh"]
        self.assertEqual(len(mesh["vertices"]), 145)
        self.assertEqual(len(mesh["triangles"]), 256)
        self.assertEqual(mesh["vertices"][0], [0, 0, 10])
        self.assertTrue(any("1 unique MCNK chunks of 256" in text for text in report["unknowns"]))

    def test_plane_slope_and_holes(self):
        report = analyze_adt(fixture(slope=1, holes=1), include_geometry=True)
        self.assertAlmostEqual(report["terrain"]["slope_degrees"]["mean"], 45, places=5)
        self.assertEqual(len(report["chunks"][0]["mesh"]["triangles"]), 240)
        self.assertAlmostEqual(report["terrain"]["hole_area_yards2"], (2 * UNIT_SIZE) ** 2)

    def test_single_texture_exact_coverage_without_wdt(self):
        report = analyze_adt(fixture(), include_geometry=True)
        layer = report["chunks"][0]["textures"]["layers"][0]
        self.assertEqual(layer["asset_path"], "a.blp")
        self.assertEqual(layer["coverage_fraction"], 1)
        self.assertEqual(report["chunks"][0]["textures"]["weights"][0], [1] * 4096)

    def test_missing_wdt_mode_never_guessed_from_byte_size(self):
        report = analyze_adt(fixture(textures=2, alpha=bytes([128]) * 4096))
        self.assertEqual(report["chunks"][0]["textures"]["status"], "unknown")
        self.assertEqual(report["textures"]["coverage"], [])

    def test_big_alpha_and_small_alpha(self):
        for big, alpha, amount in [(True, bytes([128]) * 4096, 128 / 255),
                                   (False, bytes([0x88]) * 2048, 136 / 255)]:
            report = analyze_adt(fixture(textures=2, alpha=alpha), big_alpha=big, include_geometry=True)
            textures = report["chunks"][0]["textures"]
            self.assertEqual(textures["status"], "measured")
            self.assertAlmostEqual(textures["layers"][1]["coverage_fraction"], amount)
            self.assertAlmostEqual(sum(layer["coverage_fraction"] for layer in textures["layers"]), 1)

    def test_old_three_layer_blending_is_sequential(self):
        report = analyze_adt(fixture(textures=3, alpha=bytes([0x88]) * 4096), big_alpha=False)
        layers = report["chunks"][0]["textures"]["layers"]
        amount = 136 / 255
        self.assertAlmostEqual(layers[0]["coverage_fraction"], (1 - amount) ** 2)
        self.assertAlmostEqual(layers[1]["coverage_fraction"], amount * (1 - amount))
        self.assertAlmostEqual(layers[2]["coverage_fraction"], amount)

    def test_big_alpha_overflow_is_unknown(self):
        report = analyze_adt(fixture(textures=3, alpha=bytes([255]) * 8192), big_alpha=True)
        self.assertEqual(report["chunks"][0]["textures"]["status"], "unknown")

    def test_compressed_alpha_and_malformed_runs(self):
        encoded = bytes([0xFF, 90]) * 32 + bytes([0xA0, 90])
        decoded = _decode_alpha(encoded, True, True, False)
        self.assertEqual(decoded, bytes([90]) * 4096)
        report = analyze_adt(fixture(textures=2, alpha=encoded, compressed=True), big_alpha=True)
        self.assertEqual(report["chunks"][0]["textures"]["status"], "measured")
        for invalid in [b"", b"\x80\x01", b"\xff", b"\xff\x90" * 33]:
            with self.assertRaises(ValueError):
                _decode_alpha(invalid, True, True, False)

    def test_bad_height_withholds_terrain(self):
        report = analyze_adt(fixture(invalid_height=True), include_geometry=True)
        self.assertIsNone(report["terrain"]["elevation_yards"]["min"])
        self.assertNotIn("mesh", report["chunks"][0])
        self.assertTrue(any("non-finite heights" in text for text in report["unknowns"]))

    def test_placements_preserve_rotation_scale_and_source_offsets(self):
        report = analyze_adt(fixture(placement=True))
        self.assertEqual(report["placement_summary"]["M2_count"], 2)
        self.assertEqual(report["placement_summary"]["WMO_count"], 1)
        m2 = report["placements"][0]
        self.assertEqual(m2["asset_path"], "tree.mdx")
        self.assertEqual(m2["rotation"]["adt_euler_degrees"], [0, 45, 0])
        self.assertEqual(m2["scale"], 2)
        self.assertAlmostEqual(m2["position"]["server"][0], -5, places=2)
        self.assertTrue(m2["id"].startswith(report["source"]["id"]))
        self.assertEqual(report["placements"][-1]["scale"], 1)
        self.assertEqual(report["placements"][-1]["doodad_set"], 1)

    def test_bounds_clip_measures_and_placement_origin_selection(self):
        bounds = {"min_x": -10, "max_x": -1, "min_y": -10, "max_y": -1}
        report = analyze_adt(fixture(placement=True), bounds=bounds)
        self.assertEqual(report["placement_summary"]["M2_count"], 2)
        self.assertEqual(report["placement_summary"]["WMO_count"], 0)
        self.assertEqual(report["terrain"]["requested_area_yards2"], 81)
        self.assertEqual(report["terrain"]["observed_chunk_area_yards2"], 81)

    def test_missing_placement_chunks_are_unknown_not_empty(self):
        report = analyze_adt(fixture(missing_placements=True))
        self.assertIsNone(report["placement_summary"]["M2_count"])
        self.assertIsNone(report["placement_summary"]["density_per_10000_yards2"])

    def test_root_truncation_retains_only_verified_prior_evidence(self):
        report = analyze_adt(fixture(extra=b"abc"))
        self.assertEqual(report["terrain"]["observed_chunk_count"], 1)
        self.assertTrue(any("truncated chunk header" in text for text in report["unknowns"]))

    def test_stable_ids_change_with_source_bytes(self):
        one = analyze_adt(fixture())
        two = analyze_adt(fixture())
        three = analyze_adt(fixture(slope=1))
        self.assertEqual(one["report_id"], two["report_id"])
        self.assertEqual(one["chunks"][0]["id"], two["chunks"][0]["id"])
        self.assertNotEqual(one["source"]["id"], three["source"]["id"])

    def test_wdt_mode_is_actual_flag(self):
        for flag in (0, 4, 0x84):
            data = chunk("MVER", struct.pack("<I", 18)) + chunk("MPHD", struct.pack("<8I", flag, 0, 0, 0, 0, 0, 0, 0))
            self.assertEqual(wdt_alpha_mode(data), bool(flag & 4))
        self.assertIsNone(wdt_alpha_mode(b"bad"))

    def test_exact_nearest_neighbors(self):
        points = [(0, 0), (3, 4), (10, 4), (3, 4)]
        expected = [min(math.dist(point, other) for j, other in enumerate(points) if j != i)
                    for i, point in enumerate(points)]
        self.assertEqual(_nearest_distances(points), expected)
        self.assertEqual(_nearest_distances([(1, 1)]), [])

    def test_cache_reuse_and_changed_source_parameters(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "cache"
            first = analyze_adt_cached(fixture(), cache_dir=cache)
            with patch("world_authoring.source_metrics.analyze_adt", side_effect=AssertionError("must reuse")):
                self.assertEqual(analyze_adt_cached(fixture(), cache_dir=cache), first)
            changed = analyze_adt_cached(fixture(slope=1), cache_dir=cache)
            self.assertNotEqual(changed["source"]["id"], first["source"]["id"])
            geometry = analyze_adt_cached(fixture(), include_geometry=True, cache_dir=cache)
            self.assertIn("mesh", geometry["chunks"][0])

    def test_corrupt_cache_is_remeasured(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "cache"
            first = analyze_adt_cached(fixture(), cache_dir=cache)
            target, = cache.glob("*.json")
            saved = json.loads(target.read_text())
            saved["value"]["terrain"]["elevation_yards"]["min"] = 999
            target.write_text(json.dumps(saved))
            self.assertEqual(analyze_adt_cached(fixture(), cache_dir=cache), first)

    def test_changed_imported_implementation_never_caches(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "cache"
            with patch("world_authoring.source_metrics._IMPLEMENTATION_HASH", "changed"):
                analyze_adt_cached(fixture(), cache_dir=cache)
            self.assertFalse(cache.exists())

    def test_cache_protected_source_root(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "client" / "a.adt"
            source.parent.mkdir()
            source.write_bytes(fixture())
            before = hashlib.sha256(source.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                analyze_adt_file(source, cache_dir=source.parent / "cache")
            report = analyze_adt_file(source, cache_dir=Path(directory) / "tool-cache")
            self.assertEqual(report["source"]["sha256"], before)
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), before)

    def test_invalid_format_and_query(self):
        for data in [b"", chunk("MVER", struct.pack("<I", 19))]:
            with self.assertRaises(ValueError):
                analyze_adt(data)
        with self.assertRaises(ValueError):
            analyze_adt(fixture(), big_alpha=1)
        with self.assertRaises(ValueError):
            analyze_adt(fixture(), bounds={"min_x": 0, "max_x": 0, "min_y": 0, "max_y": 1})

    def test_installed_module_does_not_protect_entire_tools_parent(self):
        import world_authoring.source_metrics as metrics
        with tempfile.TemporaryDirectory() as directory:
            installed = Path(directory) / "tools" / "authoring" / "world_authoring"
            installed.mkdir(parents=True)
            for name in ["source_metrics.py", "coordinates.py"]:
                installed.joinpath(name).write_bytes(Path(metrics.__file__).with_name(name).read_bytes())
            installed.joinpath("__init__.py").write_text("")
            script = ("import sys;from world_authoring.source_metrics import _safe_cache;"
                      "print(_safe_cache(sys.argv[1]))")
            result = subprocess.run([sys.executable, "-c", script, str(installed.parent / "cache")],
                                    cwd=installed.parent, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
