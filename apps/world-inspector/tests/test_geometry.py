"""Independent plane, winding, layer and binary-format checks for geometry."""

from pathlib import Path
import os
import struct
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from world_inspector.geometry import (  # noqa: E402
    Geometry, GeometryFormatError, GRID_SIZE, VMAP_MAGIC, VMAP_MID,
    _Liquid, _Spawn, _Terrain, _model, _vertical_intersections,
)


def bih(count, low=(-100, -100, -100), high=(100, 100, 100)):
    return (struct.pack("<6fI3II", *low, *high, 3, 3 << 30, count, 0, count) +
            struct.pack("<" + "I" * count, *range(count)))


def model(vertices, triangles, flags=8, group_id=23, liquid=None):
    vertices = np.asarray(vertices, dtype="<f4")
    triangles = np.asarray(triangles, dtype="<u4")
    group = struct.pack("<6fII", *vertices.min(axis=0), *vertices.max(axis=0), flags, group_id)
    group += b"VERT" + struct.pack("<II", 4 + vertices.nbytes, len(vertices)) + vertices.tobytes()
    group += b"TRIM" + struct.pack("<II", 4 + triangles.nbytes, len(triangles)) + triangles.tobytes()
    group += b"MBIH" + bih(len(triangles))
    group += b"LIQU" + struct.pack("<I", len(liquid or b"")) + (liquid or b"")
    return VMAP_MAGIC + b"WMOD" + struct.pack("<II", 8, 7) + b"GMOD" + struct.pack("<I", 1) + group + b"GBIH" + bih(1)


def spawn(name="test.wmo", spawn_id=4, flags=6, offset=(VMAP_MID, VMAP_MID, 0), rotation=(0, 0, 0),
          scale=1, bounds=None):
    name = name.encode()
    result = struct.pack("<IHI3f3ff", flags, 2, spawn_id, *offset, *rotation, scale)
    if flags & 4:
        bounds = bounds or ((VMAP_MID - 10, VMAP_MID - 10, -5), (VMAP_MID + 10, VMAP_MID + 10, 30))
        result += struct.pack("<6f", *bounds[0], *bounds[1])
    return result + struct.pack("<I", len(name)) + name


def terrain(encoding="float", holes=False, liquid=False):
    area = b"AREA" + struct.pack("<HH", 1, 42)
    if encoding == "flat":
        height = b"MHGT" + struct.pack("<Iff", 1, 12, 12)
    else:
        # h=10 + i + 2*j: a known plane across all four center triangles.
        v9 = 10 + np.arange(129)[:, None] + 2 * np.arange(129)[None, :]
        v8 = 10 + (np.arange(128)[:, None] + 0.5) + 2 * (np.arange(128)[None, :] + 0.5)
        if encoding == "uint8":
            # Half-grid centers require .5; use a plane with even coefficients.
            v9 = 2 * np.arange(129)[:, None] + np.zeros((129, 129))
            v8 = 2 * (np.arange(128)[:, None] + 0.5) + np.zeros((128, 128))
            flags, low, high, dtype = 4, 0, 510, "u1"
            v9, v8 = v9 / 2, v8 / 2
        elif encoding == "uint16":
            flags, low, high, dtype = 2, 0, 65535, "<u2"
            v9, v8 = v9 * 2, v8 * 2
        else:
            flags, low, high, dtype = 0, 0, 400, "<f4"
        height = b"MHGT" + struct.pack("<Iff", flags, low, high)
        height += v9.astype(dtype).tobytes() + v8.astype(dtype).tobytes()
    water = b""
    if liquid:
        water = b"MLIQ" + struct.pack("<BBH4Bf", 3, 1, 1, 0, 0, 129, 129, 100)
    hole_data = b""
    if holes:
        # First cell's hole at row0/column0. A second bit checks bit orientation.
        bits = np.zeros((16, 16), dtype="<u2")
        bits[0, 0] = 1 | (1 << (2 * 4 + 1))
        hole_data = bits.tobytes()
    chunks, offsets, cursor = [area, height, water, hole_data], [], 44
    for chunk in chunks:
        offsets.extend((cursor, len(chunk)) if chunk else (0, 0))
        cursor += len(chunk)
    return struct.pack("<4s10I", b"MAPS", 9, 12340, *offsets) + b"".join(chunks)


def xy(ix, iy, fx, fy):
    return ((32 - (ix + fx) / 128) * GRID_SIZE, (32 - (iy + fy) / 128) * GRID_SIZE)


class TerrainTests(unittest.TestCase):
    def test_four_triangles_match_analytical_plane_and_normal(self):
        t = _Terrain(terrain(), "plane.map")
        expected_normal = np.array((128 / GRID_SIZE, 256 / GRID_SIZE, 1))
        expected_normal /= np.linalg.norm(expected_normal)
        for fx, fy in ((0.7, 0.1), (0.1, 0.7), (0.9, 0.7), (0.7, 0.9)):
            x, y = xy(20, 30, fx, fy)
            area, height, hole, normal, _ = t.sample(x, y)
            self.assertEqual(area, 42)
            self.assertFalse(hole)
            self.assertAlmostEqual(height, 10 + 20 + fx + 2 * (30 + fy), delta=0.001)
            np.testing.assert_allclose(normal, expected_normal, atol=1e-7)

    def test_quantized_and_flat_encodings(self):
        x, y = xy(20, 30, 0.75, 0.25)
        self.assertEqual(_Terrain(terrain("flat"), "flat").sample(x, y)[1], 12)
        height = _Terrain(terrain("uint16"), "u16").sample(x, y)[1]
        self.assertAlmostEqual(height, 2 * (10 + 20.75 + 2 * 30.25), delta=0.01)
        # uint8 truncates half values in this fixture; the queried first triangle
        # gives a calculable interpolation of its three integer sample values.
        height = _Terrain(terrain("uint8"), "u8").sample(x, y)[1]
        self.assertAlmostEqual(height, 41.0, delta=0.01)

    def test_holes_do_not_create_ground_and_bit_orientation(self):
        t = _Terrain(terrain(holes=True), "holes")
        for ix, iy in ((0, 0), (4, 2)):
            sample = t.sample(*xy(ix, iy, 0.2, 0.2))
            self.assertTrue(sample[2])
            self.assertIsNone(sample[1])
        self.assertFalse(t.sample(*xy(2, 4, 0.2, 0.2))[2])

    def test_liquid_far_vertex_129_is_valid(self):
        t = _Terrain(terrain(liquid=True), "water")
        self.assertEqual(t.sample(*xy(127, 127, 0.1, 0.1))[4]["height"], 100)

    def test_wrong_version_and_truncation_rejected(self):
        data = bytearray(terrain())
        struct.pack_into("<I", data, 4, 8)
        with self.assertRaises(GeometryFormatError):
            _Terrain(bytes(data), "old")
        with self.assertRaises(GeometryFormatError):
            _Terrain(terrain()[:-4], "short")


class CollisionTests(unittest.TestCase):
    def test_layers_ceiling_and_independent_ray_intersections(self):
        vertices = np.array(((-2, -2, 1), (2, -2, 1), (0, 2, 1),
                             (-2, -2, 7), (0, 2, 7), (2, -2, 7),
                             (-2, -2, 9), (2, -2, 9), (0, 2, 9)), dtype=float)
        hits = _vertical_intersections(vertices, np.array(((0, 1, 2), (3, 4, 5), (6, 7, 8))), 0, 0)
        self.assertEqual([h[0] for h in hits], [1, 7, 9])
        self.assertEqual([h[1][2] > 0 for h in hits], [True, False, True])
        self.assertFalse(_vertical_intersections(vertices, np.array(((0, 1, 2),)), 20, 20))
        m2_hit = _vertical_intersections(vertices, np.array(((3, 4, 5),)), 0, 0, is_m2=True)
        self.assertGreater(m2_hit[0][1][2], 0)

    def test_euler_scale_mirror_against_known_points(self):
        s = _Spawn(6, 0, 1, np.array((VMAP_MID, VMAP_MID, 3)), np.array((0, 90, 0)), 2,
                   None, "x.wmo", "fixture")
        actual = s.to_world(np.array(((1, 0, 0), (0, 1, 0), (0, 0, 1))))
        np.testing.assert_allclose(actual, ((0, -2, 3), (2, 0, 3), (0, 0, 5)), atol=1e-10)
        for point in ((1, 2, 3), (-4, 5, 7)):
            np.testing.assert_allclose(s.to_local(s.to_world(point)), point, atol=1e-10)

    def test_wmo_liquid_interpolation_and_disabled_tile(self):
        heights = np.array(((3, 7), (5, 9)))
        liquid = _Liquid(1, 1, np.zeros(3), 1, heights, np.array(((0,),), dtype=np.uint8))
        step = 533.333 / 128
        self.assertAlmostEqual(liquid.at((0.75 * step, 0.25 * step, 0)), 6.5, places=5)
        self.assertIsNone(liquid.at((-1, 0, 0)))
        liquid.flags[0, 0] = 15
        self.assertIsNone(liquid.at((0, 0, 0)))

    def test_vmo_rejects_invalid_indices_and_trailing_bytes(self):
        vertices = ((0, 0, 0), (1, 0, 0), (0, 1, 0))
        with self.assertRaises(GeometryFormatError):
            _model(model(vertices, ((0, 1, 3),)), "bad.vmo")
        with self.assertRaises(GeometryFormatError):
            _model(model(vertices, ((0, 1, 2),)) + b"oops", "trailing.vmo")

    def test_global_wmo_multiple_layers_and_reference_context(self):
        vertices = ((-2, -2, 1), (2, -2, 1), (0, 2, 1),
                    (-2, -2, 7), (0, 2, 7), (2, -2, 7),
                    (-2, -2, 9), (2, -2, 9), (0, 2, 9))
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            (data / "vmaps").mkdir()
            (data / "vmaps/007.vmtree").write_bytes(VMAP_MAGIC + b"\0NODE" + bih(2) + b"GOBJ" +
                                                    spawn(spawn_id=4) + spawn("other.wmo", spawn_id=5,
                                                    offset=(VMAP_MID + 30, VMAP_MID, 0)))
            content = model(vertices, ((0, 1, 2), (3, 4, 5), (6, 7, 8)))
            (data / "vmaps/test.wmo.vmo").write_bytes(content)
            (data / "vmaps/other.wmo.vmo").write_bytes(content)
            g = Geometry(data)
            report = g.inspect(7, 0, 0, radius=5)
            self.assertFalse(report["errors"])
            self.assertEqual(report["source_status"]["MAP"], "missing")
            self.assertEqual([s["z"] for s in report["collision_surfaces"]], [1, 7, 9])
            self.assertEqual([s["usable_floor"] for s in report["collision_surfaces"]], [True, False, True])
            context = g.wmo_context(report["collision_surfaces"][0], 0, 0, 2)
            self.assertTrue(context["instance_contains_reference"])
            self.assertTrue(context["group_contains_reference"])
            self.assertFalse(g.wmo_context(report["collision_surfaces"][0], 0, 0, 31)["instance_contains_reference"])

    def test_swapped_tile_filename_neighbor_loading_and_deduplication(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            (data / "vmaps").mkdir()
            (data / "vmaps/002.vmtree").write_bytes(VMAP_MAGIC + b"\1NODE" + bih(1) + b"GOBJ")
            sx, sy = -GRID_SIZE * 2.5, GRID_SIZE * 1.5
            pos = (VMAP_MID - sx, VMAP_MID - sy, 0)
            record = spawn(offset=pos, bounds=((pos[0] - 10, pos[1] - 10, -1),
                                               (pos[0] + 10, pos[1] + 10, 10))) + struct.pack("<I", 0)
            gx, gy = 34, 30
            for tx, ty in ((gx, gy), (gx - 1, gy)):
                (data / f"vmaps/002_{ty:02}_{tx:02}.vmtile").write_bytes(VMAP_MAGIC + struct.pack("<I", 1) + record)
            (data / "vmaps/test.wmo.vmo").write_bytes(model(((-2, -2, 1), (2, -2, 1), (0, 2, 1)), ((0, 1, 2),)))
            report = Geometry(data).inspect(2, sx, sy, radius=0)
            self.assertFalse(report["errors"])
            self.assertEqual(len(report["collision_surfaces"]), 1)
            self.assertEqual(len(report["nearby_structures"]), 1)
            self.assertIn("002_30_33.vmtile", report["source_status"]["VMAP_tiles_loaded"])


@unittest.skipUnless(os.environ.get("WORLD_INSPECTOR_DATA"), "set WORLD_INSPECTOR_DATA for installed-data checks")
class InstalledGeometryTests(unittest.TestCase):
    """Cross-check actual collision against independent stored creature spawn Z.

    Coordinates are from read-only acore_world SELECTs on 2026-10-01. Spawn Z
    commonly includes a small placement offset and is not runtime collision proof.
    """

    def test_outdoor_building_cave_water_elevated_city_and_instance(self):
        g = Geometry(os.environ["WORLD_INSPECTOR_DATA"])
        # label, map, x, y, independent stored Z, collision-bearing model
        fixtures = (
            ("Badlands Ridge Huntress guid6900", 0, -6734.86, -3108.33, 267.53, None),
            ("Goldshire Innkeeper Farley guid80346", 0, -9462.66, 16.1915, 57.0459, "Goldshireinn.wmo"),
            ("Fargodeep lower Kobold guid80630", 0, -9822.41, 82.0952, 3.03206, "Md_Goldmine_Varianta.wmo"),
            ("Dalaran Adorean Lew guid112639", 571, 5804.7, 633.228, 647.63, "Nd_Dalaran.wmo"),
            ("Deadmines miner guid79127", 36, -50.2651, -401.198, 55.6811, "Az_Deadmines_B.wmo"),
        )
        for label, map_id, x, y, stored_z, expected_model in fixtures:
            with self.subTest(location=label):
                report = g.inspect(map_id, x, y, radius=0)
                self.assertEqual(report["errors"], [])
                if expected_model is None:
                    self.assertAlmostEqual(report["terrain_height"], stored_z, delta=0.15)
                else:
                    floors = [s for s in report["collision_surfaces"] if
                              s["model"] == expected_model and s["usable_floor"]]
                    self.assertTrue(floors)
                    self.assertLess(min(abs(s["z"] - stored_z) for s in floors), 0.15)
                    self.assertTrue(any(not s["upward_facing"] for s in report["collision_surfaces"]))
                if "Fargodeep" in label:
                    self.assertGreater(report["terrain_height"], stored_z + 30)
                if "Goldshire" in label:
                    self.assertTrue(report["terrain_hole"])
        water = g.inspect(0, -9917.74, -847.071, radius=0)
        self.assertEqual(water["errors"], [])
        self.assertGreater(water["terrain_liquid"]["height"], 19.9035)
        self.assertEqual(water["terrain_liquid"]["entry_id"], 5)

    def test_installed_global_wmo_root_and_embedded_doodads(self):
        report = Geometry(os.environ["WORLD_INSPECTOR_DATA"]).inspect(34, 94.5810546875, 0.7451171875, radius=10)
        self.assertEqual(report["errors"], [])
        self.assertFalse(report["source_status"]["VMAP_tiled"])
        self.assertIsNone(report["terrain_height"])
        self.assertTrue(any(s["model"] == "Stormwindjail.wmo" for s in report["collision_surfaces"]))
        self.assertTrue(any(s["is_m2"] for s in report["nearby_structures"]))


if __name__ == "__main__":
    unittest.main()
