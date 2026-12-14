import math
import unittest

from world_inspector.region_terrain import analyze_terrain, shared_edge


def fixture(rectangles, elevation, slope=None, liquid=None, nav=None):
    cells, observations = [], {}
    for index, (min_x, max_x, min_y, max_y) in enumerate(rectangles):
        points = [(min_x, min_y), (min_x, max_y), (max_x, min_y), (max_x, max_y),
                  ((min_x + max_x) / 2, (min_y + max_y) / 2)]
        ids = []
        for number, (x, y) in enumerate(points):
            sid = f"sample_{index}_{number}"
            ids.append(sid)
            water = liquid(x, y) if liquid else False
            observations[sid] = {"id": sid, "x": x, "y": y, "terrain_z": elevation(x, y),
                                 "z": elevation(x, y), "slope_degrees": slope(x, y) if slope else None,
                                 "terrain_hole": False, "nav_support": nav(x, y) if nav else True,
                                 "liquid_status": "unknown" if water is None else "above_water" if water else
                                 "no_liquid_found", "water_depth": 0.25 if water else None,
                                 "in_water": False, "underwater": False, "unknowns": []}
        cells.append({"id": f"cell_{index}", "bounds": {"min_x": min_x, "max_x": max_x,
                                                        "min_y": min_y, "max_y": max_y},
                      "sample_ids": ids, "corner_sample_ids": ids[:4], "center_sample_id": ids[4],
                      "area_yards2": (max_x - min_x) * (max_y - min_y), "depth": 0})
    bounds = {"min_x": min(r[0] for r in rectangles), "max_x": max(r[1] for r in rectangles),
              "min_y": min(r[2] for r in rectangles), "max_y": max(r[3] for r in rectangles)}
    return cells, observations, bounds


def grid(min_x, max_x, min_y, max_y, step=10):
    return [(x, x + step, y, y + step) for x in range(min_x, max_x, step)
            for y in range(min_y, max_y, step)]


class RegionTerrainTests(unittest.TestCase):
    def test_affine_plane_has_measured_slope_and_zero_roughness(self):
        result = analyze_terrain(*fixture([(0, 10, 0, 10)], lambda x, y: 2 * x + 3 * y + 5))
        cell = result["cells"][0]
        self.assertAlmostEqual(cell["plane_gradient"][0], 2)
        self.assertAlmostEqual(cell["plane_gradient"][1], 3)
        self.assertAlmostEqual(cell["slope_max_degrees"], math.degrees(math.atan(math.sqrt(13))))
        self.assertAlmostEqual(cell["roughness_rms_yards"], 0)
        self.assertAlmostEqual(cell["downhill_unit_xy"][0], -2 / math.sqrt(13))
        self.assertEqual(result["statistics"]["elevation_min"], 5)
        self.assertEqual(result["statistics"]["elevation_max"], 55)

    def test_local_curvature_is_roughness_not_between_cell_elevation_variation(self):
        result = analyze_terrain(*fixture([(0, 10, 0, 10)], lambda x, y: (x - 5) ** 2 + (y - 5) ** 2))
        self.assertAlmostEqual(result["cells"][0]["roughness_rms_yards"], 20)
        self.assertAlmostEqual(result["statistics"]["between_cell_elevation_stddev_yards"], 0)
        self.assertEqual(result["cells"][0]["terrain_class"], "rough_terrain")

    def test_average_and_coverage_weight_unequal_adaptive_leaf_areas(self):
        data = fixture([(0, 10, 0, 10), (10, 40, 0, 10)],
                       lambda x, y: 10 if x < 10 else 30)
        # Distinct constant levels in this fixture represent a step at the
        # shared side; set observations by leaf so the area calculation is exact.
        cells, observations, _ = data
        for cell in cells:
            height = 10 if cell["id"] == "cell_0" else 30
            for sid in cell["sample_ids"]:
                observations[sid]["terrain_z"] = height
        result = analyze_terrain(*data)
        self.assertEqual(result["statistics"]["area_yards2"], 400)
        self.assertEqual(result["statistics"]["elevation_mean"], 25)
        self.assertEqual(result["statistics"]["terrain_known_area_estimate_yards2"], 400)

    def test_selected_cave_floor_does_not_change_map_terrain_statistics(self):
        cells, observations, bounds = fixture([(0, 10, 0, 10)], lambda x, y: 40)
        for sample in observations.values():
            sample["z"] = 3
        result = analyze_terrain(cells, observations, bounds)
        self.assertEqual(result["statistics"]["elevation_mean"], 40)
        for sample in observations.values():
            sample["terrain_z"] = None
        result = analyze_terrain(cells, observations, bounds)
        self.assertIsNone(result["statistics"]["elevation_mean"])
        self.assertEqual(result["statistics"]["terrain_unknown_area_estimate_yards2"], 100)

    def test_missing_samples_stay_unknown_in_area_estimates(self):
        cells, observations, bounds = fixture([(0, 10, 0, 10)], lambda x, y: 12)
        observations.pop(cells[0]["center_sample_id"])
        result = analyze_terrain(cells, observations, bounds)
        self.assertEqual(result["statistics"]["terrain_known_area_estimate_yards2"], 80)
        self.assertEqual(result["navigation_coverage"]["unknown_area_estimate_yards2"], 20)
        self.assertEqual(result["water"]["unknown_area_estimate_yards2"], 20)

    def test_side_adjacency_accepts_split_adaptive_leaves_and_rejects_diagonals(self):
        a = {"bounds": {"min_x": 0, "max_x": 20, "min_y": 0, "max_y": 20}}
        b = {"bounds": {"min_x": 20, "max_x": 30, "min_y": 0, "max_y": 10}}
        diagonal = {"bounds": {"min_x": 20, "max_x": 30, "min_y": 20, "max_y": 30}}
        self.assertEqual(shared_edge(a, b), {"axis": "x", "coordinate": 20, "min": 0, "max": 10})
        self.assertIsNone(shared_edge(a, diagonal))
        result = analyze_terrain(*fixture([(0, 10, 0, 10), (10, 20, 10, 20)], lambda x, y: 0))
        self.assertEqual(len(result["segments"]), 2)
        self.assertEqual(len(result["navigation_coverage"]["sampled_components"]), 2)

    def test_two_flat_levels_stay_separate_across_a_measured_cliff(self):
        def height(x, y):
            return 0 if x <= 20 else 20 if x >= 30 else (x - 20) * 2

        def slope(x, y):
            return math.degrees(math.atan(2)) if 20 < x < 30 else 0

        result = analyze_terrain(*fixture(grid(0, 50, 0, 20), height, slope))
        flats = [s for s in result["segments"] if s["classification"] == "relatively_flat_terrain"]
        self.assertEqual(len(flats), 2)
        self.assertEqual(sorted(s["elevation_mean"] for s in flats), [0, 20])
        cliffs = result["barriers"]["connected_features"]
        self.assertEqual(len(cliffs), 1)
        self.assertEqual(cliffs[0]["classification"], "likely_cliff_band")
        self.assertEqual(len(cliffs[0]["evidence"]["cell_ids"]), 2)
        self.assertGreater(len(cliffs[0]["evidence"]["sample_ids"]), 0)

    def test_one_steep_sample_cell_is_not_a_continuous_cliff(self):
        result = analyze_terrain(*fixture([(0, 10, 0, 10)], lambda x, y: x * 3,
                                          lambda x, y: math.degrees(math.atan(3))))
        self.assertEqual(result["cells"][0]["terrain_class"], "steep_terrain")
        self.assertEqual(result["barriers"]["connected_features"], [])
        self.assertFalse(any(f["classification"] == "possible_valley" for f in result["features"]))

    def test_valley_requires_elongated_connected_low_terrain_and_opposing_high_sides(self):
        def height(x, y):
            return max(0, abs(y) - 10) * 2

        result = analyze_terrain(*fixture(grid(0, 80, -30, 30), height,
                                          lambda x, y: 0 if abs(y) <= 10 else math.degrees(math.atan(2))))
        valleys = [f for f in result["features"] if f["classification"] == "possible_valley"]
        self.assertEqual(len(valleys), 1)
        self.assertEqual(valleys[0]["confidence"], "possible")
        self.assertEqual(valleys[0]["measurements"]["elongation"], 4)
        self.assertGreaterEqual(valleys[0]["measurements"]["surrounding_elevation_delta_yards"]["positive_y"], 3)
        self.assertGreaterEqual(valleys[0]["measurements"]["surrounding_elevation_delta_yards"]["negative_y"], 3)
        self.assertTrue(valleys[0]["unknowns"])

    def test_flat_strip_without_surrounding_relief_is_not_a_road_or_valley(self):
        result = analyze_terrain(*fixture(grid(0, 100, 0, 10), lambda x, y: 2))
        self.assertEqual(result["features"], [])

    def test_shallow_water_coverage_is_not_actor_submersion_and_is_area_weighted(self):
        cells, observations, bounds = fixture([(0, 10, 0, 10), (10, 40, 0, 10)], lambda x, y: 0)
        for cell in cells:
            for sid in cell["sample_ids"]:
                sample = observations[sid]
                if cell["id"] == "cell_1":
                    sample.update(liquid_status="above_water", water_depth=0.25, in_water=False)
        result = analyze_terrain(cells, observations, bounds)
        self.assertEqual(result["water"]["positive_area_estimate_yards2"], 300)
        self.assertEqual(result["water"]["positive_fraction"], 0.75)
        self.assertEqual(result["water"]["depth_max_yards"], 0.25)
        self.assertTrue(result["barriers"]["boundary_edges"])
        self.assertEqual(result["water"]["waterbody_type"], "unknown")

    def test_unknown_liquid_geometry_is_not_inferred_dry(self):
        result = analyze_terrain(*fixture([(0, 10, 0, 10)], lambda x, y: 0, liquid=lambda x, y: None))
        self.assertEqual(result["water"]["unknown_fraction"], 1)
        self.assertEqual(result["water"]["negative_fraction"], 0)

    def test_navigation_patches_do_not_claim_paths_and_known_absence_splits_patches(self):
        cells, observations, bounds = fixture(grid(0, 30, 0, 10), lambda x, y: 0)
        for sid in cells[1]["sample_ids"]:
            observations[sid]["nav_support"] = False
        result = analyze_terrain(cells, observations, bounds)
        nav = result["navigation_coverage"]
        self.assertEqual(len(nav["sampled_components"]), 2)
        self.assertAlmostEqual(nav["positive_fraction"], 2 / 3)
        self.assertEqual(nav["reachability"], "unknown")
        self.assertFalse(nav["native_paths_tested"])
        self.assertTrue(all(p["classification"] == "sampled_support_patch" and
                            not p["native_reachability_verified"] for p in nav["sampled_components"]))


if __name__ == "__main__":
    unittest.main()
