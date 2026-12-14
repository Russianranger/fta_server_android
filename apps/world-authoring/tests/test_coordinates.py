import math
import unittest

from world_authoring.coordinates import (
    CHUNK_SIZE, MAP_MIDPOINT, coordinate_manifest, mcnk_vertex_to_server,
    model_local_to_server_matrix, noggit_to_server, server_to_noggit,
    tile_for_server, tile_server_bounds, transform_model_point,
)


class CoordinateTests(unittest.TestCase):
    def test_round_trip(self):
        for point in [(0, 0, 0), (-6916.23, -2539.84, 309.26), (1234.56, -8765.43, -61)]:
            actual = noggit_to_server(*server_to_noggit(*point))
            for expected, value in zip(point, actual):
                self.assertAlmostEqual(expected, value, places=9)

    def test_observed_noggit_badlands_matches_server(self):
        self.assertEqual(tile_for_server(-6916.23, -2539.84), (36, 44))
        point = server_to_noggit(-6916.23, -2539.84, 309.26)
        self.assertAlmostEqual(point[0], 19606.50, delta=0.02)
        self.assertAlmostEqual(point[2], 23982.90, delta=0.02)
        self.assertEqual(point[1], 309.26)

    def test_tile_center_round_trip(self):
        for tile in [(0, 0), (32, 32), (36, 44), (63, 63)]:
            bounds = tile_server_bounds(*tile)
            center = ((bounds["min_x"] + bounds["max_x"]) / 2,
                      (bounds["min_y"] + bounds["max_y"]) / 2)
            self.assertEqual(tile_for_server(*center), tile)

    def test_zero_position_has_grid_origin(self):
        self.assertEqual(tile_for_server(0, 0), (32, 32))
        self.assertEqual(server_to_noggit(0, 0, 3), (MAP_MIDPOINT, 3, MAP_MIDPOINT))

    def test_mcnk_header_has_distinct_order(self):
        result = mcnk_vertex_to_server((100, 200, 300), 8, 8, 25)
        self.assertEqual(result, (100 - CHUNK_SIZE, 200 - CHUNK_SIZE, 325))

    def test_reject_nonfinite_and_boolean(self):
        for value in [math.nan, math.inf, True, "0"]:
            with self.assertRaises(ValueError):
                server_to_noggit(value, 0, 0)
        for pair in [(True, 32), (-1, 32), (64, 0), (1.1, 4)]:
            with self.assertRaises(ValueError):
                tile_server_bounds(*pair)
        with self.assertRaises(ValueError):
            tile_for_server(-MAP_MIDPOINT - 1, 0)

    def test_manifest_preserves_source_hashes(self):
        manifest = coordinate_manifest()
        self.assertEqual(manifest["noggit"]["vertical_axis"], "y")
        self.assertTrue(all(len(p["sha256"]) == 64 for p in manifest["verified_from"]))
        manifest["verified_from"][0]["fact"] = "corrupted"
        self.assertNotEqual(coordinate_manifest()["verified_from"][0]["fact"], "corrupted")

    def test_original_model_zero_rotation(self):
        placement = {"kind": "M2", "position": {"server": [10, 20, 30]},
                     "rotation": {"adt_euler_degrees": [0, 0, 0]}, "scale": 2}
        matrix = model_local_to_server_matrix(placement)
        self.assertEqual(transform_model_point(matrix, (1, 2, 3)), (8, 16, 36))

    def test_original_model_yaw_rotation(self):
        placement = {"kind": "WMO", "position": {"server": [10, 20, 30]},
                     "rotation": {"adt_euler_degrees": [0, 90, 0]}, "scale": 1}
        actual = transform_model_point(model_local_to_server_matrix(placement), (1, 0, 0))
        for expected, value in zip((10, 19, 30), actual):
            self.assertAlmostEqual(expected, value)

    def test_unknown_model_scale_rejected(self):
        placement = {"kind": "M2", "position": {"server": [0, 0, 0]},
                     "rotation": {"adt_euler_degrees": [0, 0, 0]}, "scale": None}
        with self.assertRaises(ValueError):
            model_local_to_server_matrix(placement)


if __name__ == "__main__":
    unittest.main()
