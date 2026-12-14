import unittest

from world_inspector.inspector import WorldInspector, collision_coverage_complete, select_surface, validate_location


class SurfaceSelectionTests(unittest.TestCase):
    def setUp(self):
        self.ground = {"z": 10.0, "source": "map_terrain", "usable_floor": True}
        self.bridge = {"z": 20.0, "source": "vmap_collision", "usable_floor": True}
        self.ceiling = {"z": 30.0, "source": "vmap_collision", "usable_floor": False}

    def test_xy_does_not_choose_bridge_or_underlying_ground(self):
        selected, reason = select_surface([self.ground, self.bridge, self.ceiling])
        self.assertIsNone(selected)
        self.assertIn("multiple", reason)

    def test_reference_z_keeps_cave_layer_below_mountain(self):
        selected, _ = select_surface([self.ground, self.bridge], reference_z=12)
        self.assertEqual(selected, self.ground)

    def test_reference_z_keeps_bridge_layer(self):
        selected, _ = select_surface([self.ground, self.bridge, self.ceiling], reference_z=21)
        self.assertEqual(selected, self.bridge)

    def test_no_surface_below_reference_is_unknown(self):
        self.assertIsNone(select_surface([self.ground], reference_z=5)[0])

    def test_explicit_highest_excludes_ceiling(self):
        self.assertEqual(select_surface([self.ground, self.bridge, self.ceiling], policy="highest")[0], self.bridge)

    def test_almost_identical_map_and_vmap_layer_is_one_surface(self):
        collision = dict(self.bridge, z=10.01, source="VMAP")
        self.assertEqual(select_surface([self.ground, collision])[0], collision)

    def test_reject_nonfinite_and_out_of_world_coordinates(self):
        for value in (float("nan"), float("inf"), 18000):
            with self.assertRaises(ValueError):
                validate_location(0, value, 0)


class LiquidLayerTests(unittest.TestCase):
    def setUp(self):
        class DbcStub:
            def liquid_context(self, map_id, area, liquid):
                return dict(liquid, override_area=area)

        self.inspector = WorldInspector.__new__(WorldInspector)
        self.inspector.dbc = DbcStub()
        self.geometry = {"terrain_height": 200, "terrain_liquid": {"height": 250, "source": "MAP"},
                         "source_status": {"MAP": "loaded", "VMAP": "loaded"}, "errors": []}
        self.context = {"area": "WMO area", "terrain_area": "terrain area"}
        self.cave = {"z": 100, "source": "VMAP"}

    def test_water_above_mountain_does_not_submerge_cave(self):
        result = self.inspector._liquid(0, self.context, self.geometry, self.cave, 101, 2)
        self.assertFalse(result["underwater"])
        self.assertEqual(result["status"], "no_liquid_found")

    def test_map_water_below_terrain_is_ineligible(self):
        self.geometry["terrain_liquid"]["height"] = 199
        result = self.inspector._liquid(0, self.context, self.geometry, {"z": 200}, 201, 2)
        self.assertEqual(result["status"], "no_liquid_found")

    def test_qualifying_map_water_takes_precedence_using_terrain_area(self):
        self.geometry["terrain_height"] = 100
        self.geometry["terrain_liquid"]["height"] = 110
        surface = dict(self.cave, wmo_context_valid=True, liquid={"height": 120, "source": "VMAP"})
        result = self.inspector._liquid(0, self.context, self.geometry, surface, 101, 2)
        self.assertEqual(result["height"], 110)
        self.assertEqual(result["override_area"], "terrain area")

    def test_interior_blocks_map_water(self):
        self.geometry["terrain_height"] = 100
        surface = dict(self.cave, wmo_context_valid=True, mogp_flags=0x2000,
                       liquid={"height": 105, "source": "VMAP"})
        result = self.inspector._liquid(0, self.context, self.geometry, surface, 101, 2)
        self.assertEqual(result["height"], 105)
        self.assertEqual(result["override_area"], "WMO area")

    def test_missing_vmap_tile_cannot_certify_absence(self):
        self.geometry["source_status"]["VMAP_tiles_without_file"] = ["000_30_30.vmtile"]
        self.assertFalse(collision_coverage_complete(self.geometry))
        result = self.inspector._liquid(0, self.context, self.geometry, self.cave, 101, 2)
        self.assertIsNone(result["underwater"])
        self.assertEqual(result["status"], "unknown")

    def test_unresolved_wmo_water_remains_a_candidate(self):
        surface = dict(self.cave, is_m2=False, wmo_context_valid=False,
                       liquid={"height": 105, "source": "VMAP"})
        result = self.inspector._liquid(0, self.context, self.geometry, surface, 101, 2)
        self.assertIsNone(result["underwater"])
        self.assertEqual(result["candidate_liquids"][0]["height"], 105)

    def test_missing_collision_cannot_certify_submersion_from_map_water(self):
        self.geometry["source_status"]["VMAP"] = "missing"
        result = self.inspector._liquid(0, self.context, self.geometry, {"z": 200}, 201, 2)
        self.assertIsNone(result["underwater"])
        self.assertEqual(result["candidate_liquids"][0]["height"], 250)

    def test_map_water_equal_to_terrain_can_support_water_walk(self):
        self.geometry["terrain_height"] = self.geometry["terrain_liquid"]["height"] = 100
        result = self.inspector._liquid(0, self.context, self.geometry, {"z": 100, "source": "map_terrain"}, 100, 2)
        self.assertEqual(result["status"], "water_walk")


if __name__ == "__main__":
    unittest.main()
