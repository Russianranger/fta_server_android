"""Binary fixtures exercise navigation support, ambiguity and fail-closed reads."""

from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from world_inspector.navigation import Navigation


def tile_bytes(polygons, flags=None, neighbors=None, detail_centers=None, version=20, link_size=16):
    """Construct a minimal serialized tile using the actual 64-bit Detour layout.

    Each input is a triangle in world XYZ. Optional centers force a detail mesh
    with extra vertices whose elevation differs from the coarse polygon.
    """
    vertices = [point for polygon in polygons for point in polygon]
    pc, vc = len(polygons), len(vertices)
    flags = flags or [1] * pc
    neighbors = neighbors or [(0, 0, 0)] * pc
    detail_centers = detail_centers or [None] * pc
    detail_vertices, details, triangles = [], [], []
    poly_data = bytearray()
    for index in range(pc):
        vertex_ids = [index * 3 + j for j in range(3)] + [0] * 3
        neis = list(neighbors[index]) + [0] * 3
        poly_data.extend(struct.pack("<I12HHBB", 0xFFFFFFFF, *vertex_ids, *neis, flags[index], 3, 0))
        vb, tb = len(detail_vertices), len(triangles)
        center = detail_centers[index]
        if center is None:
            triangles.append((0, 1, 2, 0))
        else:
            detail_vertices.append(center)
            triangles.extend(((0, 1, 3, 0), (1, 2, 3, 0), (2, 0, 3, 0)))
        details.append((vb, tb, 0 if center is None else 1, 1 if center is None else 3))
    header = struct.pack("<15i10f", 0x444E4156, 7, 0, 0, 0, 0,
                         pc, vc, 1, pc, len(detail_vertices), len(triangles), 0, 0, pc,
                         2, 0.3, 1, -100, -100, -100, 100, 100, 100, 1)
    def coordinate(point):
        return struct.pack("<3f", point[1], point[2], point[0])
    payload = header + b"".join(coordinate(point) for point in vertices) + bytes(poly_data)
    payload += bytes(link_size)
    payload += b"".join(struct.pack("<IIBB2x", *detail) for detail in details)
    payload += b"".join(coordinate(point) for point in detail_vertices)
    payload += b"".join(struct.pack("<4B", *triangle) for triangle in triangles)
    wrapper = struct.pack("<4I", 0x4D4D4150, 7, version, len(payload)) + b"\x01" + bytes(39)
    return wrapper + payload


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "mmaps").mkdir()
        self.nav = Navigation(self.root)
        self.path = self.root / "mmaps" / "0003232.mmtile"

    def put(self, polygons, **options):
        self.path.write_bytes(tile_bytes(polygons, **options))

    def test_detail_surface_uses_xyz_transform_and_interpolation(self):
        self.put([((-10, -10, 0), (-20, -10, 10), (-10, -20, 20))])
        report = self.nav.inspect(0, -12, -12, 6, radius=0)
        self.assertTrue(report["walkable"])
        self.assertAlmostEqual(report["selected"]["height"], 6)
        self.assertEqual(report["sources"][0]["polygon_reference_bits"], 64)
        self.assertEqual(len(report["sources"][0]["sha256"]), 64)

    def test_detail_vertex_height_is_used_instead_of_coarse_triangle(self):
        self.put([((-10, -10, 0), (-40, -10, 0), (-10, -40, 0))],
                 detail_centers=[(-20, -20, 12)])
        report = self.nav.inspect(0, -20, -20, 12, radius=0)
        self.assertTrue(report["walkable"])
        self.assertAlmostEqual(report["selected"]["height"], 12)

    def test_stacked_surfaces_remain_ambiguous_without_z(self):
        self.put([((-10, -10, z), (-20, -10, z), (-10, -20, z)) for z in (-8, 15)])
        report = self.nav.inspect(0, -12, -12, radius=0)
        self.assertIsNone(report["walkable"])
        self.assertIsNone(report["selected"])
        self.assertEqual(report["reason"], "multiple_ground_levels_require_reference_z")
        self.assertEqual([round(s["height"]) for s in report["surfaces"]], [-8, 15])
        self.assertAlmostEqual(self.nav.inspect(0, -12, -12, -8, radius=0)["selected"]["height"], -8)
        self.assertAlmostEqual(self.nav.inspect(0, -12, -12, 15, radius=0)["selected"]["height"], 15)

    def test_no_horizontal_center_snapping(self):
        self.put([((-10, -10, 0), (-20, -10, 0), (-10, -20, 0))])
        report = self.nav.inspect(0, -21, -21, 0, radius=2)
        self.assertEqual(report["status"], "available")
        self.assertFalse(report["walkable"])
        self.assertEqual(report["surfaces"], [])

    def test_liquid_navigation_is_preserved_without_ground_claim(self):
        self.put([((-10, -10, 0), (-20, -10, 0), (-10, -20, 0))], flags=[8])
        report = self.nav.inspect(0, -12, -12, 0, radius=0)
        self.assertFalse(report["walkable"])
        self.assertEqual(report["surfaces"][0]["flags"], 8)

    def test_wrong_reference_level_does_not_select_surface(self):
        self.put([((-10, -10, 0), (-20, -10, 0), (-10, -20, 0))])
        report = self.nav.inspect(0, -12, -12, 30, radius=0)
        self.assertFalse(report["walkable"])
        self.assertEqual(len(report["surfaces"]), 1)

    def test_equidistant_reference_does_not_choose_between_stacked_floors(self):
        self.put([((-10, -10, z), (-20, -10, z), (-10, -20, z)) for z in (-1, 1)])
        report = self.nav.inspect(0, -12, -12, 0, radius=0)
        self.assertIsNone(report["selected"])
        self.assertIsNone(report["walkable"])
        self.assertIn("equally_close", report["reason"])

    def test_missing_and_incompatible_data_are_unknown(self):
        self.assertIsNone(self.nav.inspect(0, -12, -12, 0, radius=0)["walkable"])
        for options in ({"version": 19}, {"link_size": 12}):
            self.put([((-10, -10, 0), (-20, -10, 0), (-10, -20, 0))], **options)
            report = self.nav.inspect(0, -12, -12, 0, radius=0)
            self.assertEqual(report["status"], "unknown")
            self.assertIsNone(report["walkable"])

    def test_truncated_and_bad_detail_index_are_unknown(self):
        self.put([((-10, -10, 0), (-20, -10, 0), (-10, -20, 0))])
        data = self.path.read_bytes()
        self.path.write_bytes(data[:-1])
        self.assertEqual(self.nav.inspect(0, -12, -12, 0, radius=0)["status"], "unknown")
        self.path.write_bytes(data[:-4] + bytes((0, 1, 200, 0)))
        self.assertEqual(self.nav.inspect(0, -12, -12, 0, radius=0)["status"], "unknown")

    def test_internal_polygon_corridor_is_distinct_from_native_path(self):
        self.put([((-10, -10, 0), (-20, -10, 0), (-10, -20, 0)),
                  ((-20, -20, 0), (-10, -20, 0), (-20, -10, 0))],
                 neighbors=[(0, 2, 0), (0, 1, 0)])
        report = self.nav.path(0, (-12, -12, 0), (-18, -18, 0))
        self.assertTrue(report["connected"])
        self.assertFalse(report["native_path_verified"])
        self.assertEqual([p["polygon_index"] for p in report["corridor"]], [0, 1])

    def test_failed_corridor_does_not_claim_global_unreachability(self):
        self.put([((-10, -10, 0), (-20, -10, 0), (-10, -20, 0)),
                  ((-20, -20, 0), (-10, -20, 0), (-20, -10, 0))])
        report = self.nav.path(0, (-12, -12, 0), (-18, -18, 0))
        self.assertIsNone(report["connected"])
        self.assertEqual(report["status"], "unknown")

    def test_invalid_neighbor_cannot_jump_to_unrelated_geometry(self):
        self.put([((-10, -10, 0), (-20, -10, 0), (-10, -20, 0)),
                  ((-40, -40, 0), (-50, -40, 0), (-40, -50, 0))],
                 neighbors=[(0, 2, 0), (0, 1, 0)])
        report = self.nav.path(0, (-12, -12, 0), (-42, -42, 0))
        self.assertIsNone(report["connected"])

    def test_seam_missing_tiles_prevent_negative_navigation_claim(self):
        self.put([((-10, -10, 0), (-20, -10, 0), (-10, -20, 0))])
        report = self.nav.inspect(0, -1, -12, 0, radius=2)
        self.assertEqual(report["status"], "unknown")
        self.assertIsNone(report["walkable"])

    def test_invalid_inputs(self):
        for arguments in ((-1, -12, -12), (0, float("nan"), -12), (0, -12, float("inf"))):
            with self.assertRaises(ValueError):
                self.nav.inspect(*arguments)


if __name__ == "__main__":
    unittest.main()
