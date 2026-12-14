import json
import math
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from world_authoring.cave_geometry import (
    CaveGeometry, collision_face, interpret_cave, parse_cave, read_cave, write_cave_diagnostics,
)


def chunk(name, data):
    return name[::-1].encode("ascii") + struct.pack("<I", len(data)) + data


def group_bytes(vertices=None, faces=None, materials=None, *, flags=0x2001, portal_start=0, portal_count=0):
    vertices = vertices or [(-10, -10, 0), (10, -10, 0), (10, 10, 0), (-10, 10, 0)]
    faces = [(0, 1, 2), (0, 2, 3)] if faces is None else faces
    materials = [(0x20, 0)] * len(faces) if materials is None else materials
    header = bytearray(68)
    struct.pack_into("<3I", header, 0, 0, 0, flags)
    struct.pack_into("<2H", header, 36, portal_start, portal_count)
    payload = bytes(header) + chunk("MOVT", b"".join(struct.pack("<3f", *v) for v in vertices))
    payload += chunk("MOVI", b"".join(struct.pack("<3H", *f) for f in faces))
    payload += chunk("MOPY", b"".join(struct.pack("<2B", *m) for m in materials))
    payload += chunk("MONR", b"".join(struct.pack("<3f", 0, 0, 1) for _ in vertices))
    return chunk("MVER", struct.pack("<I", 17)) + chunk("MOGP", payload)


def root_bytes(group_count=1, *, portals=False):
    header = bytearray(64)
    struct.pack_into("<3I", header, 0, 1, group_count, 1 if portals else 0)
    data = chunk("MVER", struct.pack("<I", 17)) + chunk("MOHD", header) + chunk("MOGN", b"room\0")
    if portals:
        points = [(0, -2, 0), (0, 2, 0), (0, 2, 4), (0, -2, 4)]
        data += chunk("MOPV", b"".join(struct.pack("<3f", *p) for p in points))
        data += chunk("MOPT", struct.pack("<2H4f", 0, 4, 1, 0, 0, 0))
        data += chunk("MOPR", struct.pack("<2HhH", 0, 1, 1, 0) + struct.pack("<2HhH", 0, 0, -1, 0))
    return data


def room(*, ceiling=5, wall=False, wall_material=0, wall_flags=0x20):
    vertices = [(-10, -10, 0), (10, -10, 0), (10, 10, 0), (-10, 10, 0),
                (-10, -10, ceiling), (10, -10, ceiling), (10, 10, ceiling), (-10, 10, ceiling)]
    faces = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6)]
    materials = [(0x20, 0)] * 4
    if wall:
        vertices.extend([(0, -10, 0), (0, 10, 0), (0, 10, ceiling), (0, -10, ceiling)])
        faces.extend([(8, 9, 10), (8, 10, 11)])
        materials.extend([(wall_flags, wall_material)] * 2)
    return parse_cave(root_bytes(), {0: group_bytes(vertices, faces, materials)})


class CaveGeometryTests(unittest.TestCase):
    def test_collision_flags_match_native_predicate(self):
        self.assertTrue(collision_face(0x20, 0))
        self.assertFalse(collision_face(0x24, 0))
        self.assertTrue(collision_face(0x24 | 8, 0))
        self.assertTrue(collision_face(0, 255))
        self.assertFalse(collision_face(0, 1))

    def test_raw_geometry_and_coordinate_transform(self):
        report = room()
        group = report["groups"][0]
        self.assertEqual(group["vertices_local"][0], [-10, -10, 0])
        self.assertEqual(group["vertices_server"][0], [10, 10, 0])
        self.assertEqual(group["triangles"][0]["normal_server"], [0, 0, 1])
        self.assertEqual(group["triangles"][2]["category"], "ceiling")
        self.assertEqual(report["summary"]["floor_triangles"], 2)
        self.assertIsNone(report["summary"]["native_reachable"])

    def test_floor_island_and_bounds(self):
        report = room()
        self.assertEqual(len(report["floor_islands"]), 1)
        island = report["floor_islands"][0]
        self.assertEqual(island["projected_area_yards2"], 400)
        self.assertEqual(island["bounds_server"]["dimensions_yards"], [20, 20, 0])
        self.assertEqual(len(report["floor_boundary_edges"]), 4)

    def test_floor_and_ceiling_query(self):
        query = CaveGeometry(room())
        sample = query.floor_at(0, 0, 0)
        self.assertEqual(sample["floor_height_yards"], 0)
        self.assertEqual(sample["ceiling_clearance_yards"], 5)
        self.assertTrue(sample["geometry_headroom_ok"])
        self.assertIsNone(sample["native_reachable"])

    def test_low_ceiling_blocks_physical_footprint(self):
        report = room(ceiling=1.5)
        query = CaveGeometry(report)
        self.assertFalse(query.floor_at(0, 0)["geometry_headroom_ok"])
        self.assertFalse(query.validate_footprint([0, 0, 0], 1, height_yards=2)["geometry_plausible"])

    def test_clear_footprint_and_edge_support(self):
        query = CaveGeometry(room())
        clear = query.validate_footprint([0, 0, 0], 2)
        self.assertTrue(clear["geometry_plausible"])
        self.assertIsNone(clear["actor_reachable"])
        self.assertIsNone(clear["native_reachable"])
        self.assertFalse(query.validate_footprint([9.5, 0, 0], 1)["geometry_plausible"])

    def test_collision_only_face_blocks_but_does_not_occlude_visual_ray(self):
        query = CaveGeometry(room(wall=True, wall_material=255, wall_flags=0))
        result = query.validate_footprint([0.25, 0, 0], 1)
        self.assertFalse(result["geometry_plausible"])
        self.assertTrue(any("collision surfaces" in text for text in result["reasons"]))
        self.assertFalse(query.segment_visibility([-3, 0, 2], [3, 0, 2], collision_only=True)["geometry_line_clear"])
        self.assertTrue(query.segment_visibility([-3, 0, 2], [3, 0, 2])["geometry_line_clear"])

    def test_visual_detail_face_occludes_without_collision(self):
        query = CaveGeometry(room(wall=True, wall_material=0, wall_flags=0x24))
        self.assertTrue(query.validate_footprint([0, 0, 0], 1)["geometry_plausible"])
        ray = query.segment_visibility([-3, 0, 2], [3, 0, 2])
        self.assertFalse(ray["geometry_line_clear"])
        self.assertIsNotNone(ray["hit_triangle_id"])
        self.assertIsNone(ray["native_line_of_sight"])

    def test_wall_distance_is_measured(self):
        query = CaveGeometry(room(wall=True))
        self.assertEqual(query.floor_at(3, 0)["wall_distance_xy_yards"], 3)

    def test_stacked_floor_selection_uses_height_hint(self):
        vertices = [(-10, -10, 0), (10, -10, 0), (10, 10, 0), (-10, 10, 0),
                    (-10, -10, 8), (10, -10, 8), (10, 10, 8), (-10, 10, 8)]
        report = parse_cave(root_bytes(), {0: group_bytes(vertices, [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)])})
        query = CaveGeometry(report)
        self.assertEqual(len(query.floor_samples(0, 0)), 2)
        self.assertEqual(query.floor_at(0, 0, 0)["floor_height_yards"], 0)
        self.assertEqual(query.floor_at(0, 0, 8)["floor_height_yards"], 8)
        self.assertEqual(len(report["floor_islands"]), 2)

    def test_partial_source_never_claims_clear(self):
        report = parse_cave(root_bytes(2), {0: group_bytes()})
        self.assertEqual(report["status"], "partial")
        query = CaveGeometry(report)
        self.assertIsNone(query.floor_at(0, 0)["geometry_headroom_ok"])
        self.assertIsNone(query.validate_footprint([0, 0, 0], 1)["geometry_plausible"])
        self.assertIsNone(query.validate_footprint([20, 20, 0], 1)["geometry_plausible"])
        self.assertIsNone(query.segment_visibility([0, 0, 1], [1, 1, 1])["geometry_line_clear"])

    def test_partial_source_retains_known_blocker(self):
        full = room(ceiling=1)
        full["geometry_complete"] = False
        self.assertFalse(CaveGeometry(full).validate_footprint([0, 0, 0], 1)["geometry_plausible"])

    def test_portal_relation_is_visibility_evidence(self):
        report = parse_cave(root_bytes(2, portals=True), {
            0: group_bytes(flags=0x9, portal_start=0, portal_count=1),
            1: group_bytes(flags=0x2001, portal_start=1, portal_count=1)})
        self.assertEqual(report["portals"][0]["group_indices"], [0, 1])
        self.assertEqual(report["portals"][0]["role"], "visibility_portal")
        self.assertEqual(len(report["entrance_candidates"]), 1)
        self.assertEqual(report["entrance_candidates"][0]["confidence"], "possible")

    def test_identical_group_payloads_have_separate_ids(self):
        data = group_bytes()
        report = parse_cave(root_bytes(2), {0: data, 1: data})
        self.assertNotEqual(report["groups"][0]["id"], report["groups"][1]["id"])

    def test_degenerate_and_steep_faces_not_floor(self):
        report = parse_cave(root_bytes(), {0: group_bytes([(0, 0, 0), (1, 0, 5), (0, 1, 0)],
                                                         [(0, 1, 2), (0, 0, 0)])})
        self.assertEqual(report["summary"]["floor_triangles"], 0)
        self.assertEqual(report["groups"][0]["triangles"][1]["category"], "degenerate")

    def test_invalid_mesh_is_partial_and_explicit(self):
        report = parse_cave(root_bytes(), {0: group_bytes(faces=[(0, 1, 99)])})
        self.assertFalse(report["geometry_complete"])
        self.assertTrue(any("outside vertex" in text for text in report["unknowns"]))

    def test_interpretation_has_evidence_and_confidence(self):
        result = interpret_cave(room())
        self.assertTrue(result["features"])
        for feature in result["features"]:
            self.assertTrue(feature["id"])
            self.assertTrue(feature["confidence"])
            self.assertTrue(feature["evidence_ids"])
            self.assertTrue(feature["supporting_measurements"])
            self.assertTrue(feature["unknowns"])

    def test_diagnostic_svg_keeps_triangle_ids(self):
        report = room()
        with tempfile.TemporaryDirectory() as directory:
            target = write_cave_diagnostics(report, directory)
            text = Path(target).read_text()
            self.assertIn(report["groups"][0]["triangles"][0]["id"], text)
            self.assertIn("native reachability unknown", text)

    def test_dimensions_reject_nonfinite_and_boolean(self):
        query = CaveGeometry(room())
        for point, radius in [([0, 0, math.nan], 1), ([0, 0, 0], True), ([0, 0, 0], 0)]:
            with self.assertRaises(ValueError):
                query.validate_footprint(point, radius)

    def test_exact_persistent_cache_reuse_and_changed_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = FakeReader(directory)
            output = Path(directory) / "tool-cache"
            first = read_cave(reader, "cave.wmo", output_dir=output)
            with patch("world_authoring.cave_geometry.parse_cave", side_effect=AssertionError("must reuse")):
                self.assertEqual(read_cave(reader, "cave.wmo", output_dir=output), first)
            reader.data["cave_000.wmo"] = group_bytes(flags=0x2009)
            changed = read_cave(reader, "cave.wmo", output_dir=output)
            self.assertNotEqual(changed["id"], first["id"])
            placement = {"kind": "WMO", "position": {"server": [5, 6, 7]},
                         "rotation": {"adt_euler_degrees": [0, 0, 0]}, "scale": 1}
            positioned = read_cave(reader, "cave.wmo", output_dir=output, placement=placement)
            self.assertNotEqual(positioned["id"], changed["id"])

    def test_corrupt_persistent_cache_is_rebuilt(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = FakeReader(directory)
            output = Path(directory) / "tool-cache"
            first = read_cave(reader, "cave.wmo", output_dir=output)
            target, = (output / "analysis-cache").glob("*.json")
            envelope = json.loads(target.read_text())
            envelope["report"]["groups"][0]["vertices_server"][0] = [999, 999, 999]
            target.write_text(json.dumps(envelope))
            again = read_cave(reader, "cave.wmo", output_dir=output)
            self.assertEqual(again, first)

    def test_implementation_change_rejects_cache_read_and_write(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = FakeReader(directory)
            output = Path(directory) / "tool-cache"
            with patch("world_authoring.cave_geometry._IMPLEMENTATION_HASH", "changed"):
                with self.assertRaisesRegex(ValueError, "changed after import"):
                    read_cave(reader, "cave.wmo", output_dir=output)
            self.assertFalse(output.exists())

    def test_change_during_measurement_does_not_persist(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = FakeReader(directory)
            output = Path(directory) / "tool-cache"
            with patch("world_authoring.cave_geometry._implementation_current", side_effect=[True, True, False]):
                with self.assertRaisesRegex(ValueError, "during analysis"):
                    read_cave(reader, "cave.wmo", output_dir=output)
            self.assertFalse(output.exists())

    def test_output_is_refused_inside_client_source(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = FakeReader(directory)
            with self.assertRaises(ValueError):
                read_cave(reader, "cave.wmo", output_dir=reader.client_data_dir / "cache")


class FakeReader:
    def __init__(self, directory):
        self.client_data_dir = Path(directory) / "client"
        self.client_data_dir.mkdir()
        self.data = {"cave.wmo": root_bytes(), "cave_000.wmo": group_bytes()}

    def read(self, member):
        if member not in self.data:
            raise FileNotFoundError(member)
        return self.data[member], {"member_path": member, "archive_path": "stock.MPQ", "archive_mtime_ns": 5}


if __name__ == "__main__":
    unittest.main()
