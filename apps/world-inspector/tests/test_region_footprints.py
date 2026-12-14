import unittest

from world_inspector.region_footprints import find_footprints


def floor(x, y, **changes):
    result = {"id": f"s:{x:g}:{y:g}", "x": x, "y": y, "z": 10, "terrain_z": 10,
              "slope_degrees": 0, "surface_slope_degrees": 0, "normal": [0, 0, 1],
              "liquid_status": "no_liquid_found", "in_water": False, "underwater": False,
              "water_height": None, "nav_support": True, "terrain_hole": False,
              "nav_agent_settings": {"walkable_height": 2, "walkable_radius": 0.5, "walkable_climb": 1},
              "collision_layers": [], "surface_source": "map_terrain", "structure_ids": [],
              "geometry_complete": True, "unknowns": []}
    result.update(changes)
    return result


class FootprintTests(unittest.TestCase):
    bounds = {"min_x": -50, "max_x": 50, "min_y": -50, "max_y": 50}

    def inspect(self, callback=floor, centers=((0, 0),), options=None, structures=(), occupancy=None):
        settings = {"footprint_width_yards": 20, "footprint_height_yards": 20,
                    "candidate_limit": 5, "max_candidates_tested": 24}
        settings.update(options or {})
        observed, requests = {}, []

        def observe(x, y):
            requests.append((x, y))
            observation = callback(x, y)
            if observation:
                observed[observation["id"]] = observation
            return observation

        cells = [{"center": {"x": x, "y": y}} for x, y in centers]
        initial = [floor(x, y) for x, y in centers]
        result = find_footprints(self.bounds, cells, initial, observe, occupancy or {}, structures, settings)
        result["requests"] = requests
        return result

    @staticmethod
    def codes(result):
        return {reason["code"] for candidate in result["rejected_candidates"]
                for reason in candidate["rejection_reasons"]}

    def test_flat_footprint_preserves_boundary_radius_and_provisional_limits(self):
        result = self.inspect()
        candidate = result["candidates"][0]
        self.assertEqual(candidate["status"], "provisional_sampled_footprint")
        self.assertEqual(candidate["bounds"], {"min_x": -10, "max_x": 10, "min_y": -10, "max_y": 10})
        self.assertEqual(candidate["actor_envelope_bounds"]["min_x"], -10.5)
        self.assertIn((-10, -10), result["requests"])
        self.assertIn((10, 10), result["requests"])
        self.assertIn((10.5, 10.5), result["requests"])
        self.assertEqual(candidate["sampling"]["observed_sample_count"], 49)
        self.assertTrue(candidate["sampling"]["complete"])
        self.assertFalse(candidate["sampling"]["continuous_coverage"])
        self.assertFalse(candidate["safe_to_apply_automatically"])
        self.assertEqual(candidate["navigation"]["reachability"], "unknown")
        self.assertIsNone(candidate["ranking"]["score"])

    def test_a_flat_center_does_not_hide_steep_surroundings(self):
        result = self.inspect(lambda x, y: floor(x, y, surface_slope_degrees=0 if x == y == 0 else 30))
        self.assertFalse(result["candidates"])
        self.assertIn("steep", self.codes(result))
        self.assertEqual(len(result["requests"]), 1)

    def test_water_on_a_footprint_corner_rejects_whole_site(self):
        result = self.inspect(lambda x, y: floor(x, y, water_height=10.5 if x == y == 10 else None))
        self.assertIn("water", self.codes(result))
        self.assertFalse(result["candidates"])

    def test_water_state_unknown_is_not_dry_ground(self):
        result = self.inspect(lambda x, y: floor(x, y, liquid_status="unknown", in_water=None, underwater=None))
        self.assertIn("liquid_unknown", self.codes(result))
        self.assertFalse(result["candidates"])

    def test_cliff_between_locally_flat_samples_is_rejected(self):
        result = self.inspect(lambda x, y: floor(x, y, z=10 if x < 0 else 20))
        self.assertIn("surface_discontinuity", self.codes(result))
        self.assertFalse(result["candidates"])

    def test_rough_but_locally_horizontal_samples_are_rejected(self):
        result = self.inspect(lambda x, y: floor(x, y, z=13 if x == y == 0 else 10),
                              options={"max_slope_degrees": 89, "max_roughness_yards": 0.5})
        self.assertIn("roughness", self.codes(result))

    def test_sloping_plane_is_not_mistaken_for_roughness(self):
        result = self.inspect(lambda x, y: floor(x, y, z=10 + x * 0.1, surface_slope_degrees=5.710593))
        candidate = result["candidates"][0]
        self.assertAlmostEqual(candidate["roughness"]["maximum_plane_residual_yards"], 0)
        self.assertAlmostEqual(candidate["roughness"]["plane_slope_degrees"], 5.710593, places=5)

    def test_bridge_layer_drop_to_ground_is_not_contiguous_space(self):
        result = self.inspect(lambda x, y: floor(x, y, z=20 if x <= 0 else 10,
                                                surface_source="VMAP" if x <= 0 else "map_terrain"))
        self.assertIn("surface_discontinuity", self.codes(result))

    def test_continuous_upper_bridge_uses_floor_slope_not_terrain_below(self):
        layer = {"z": 20, "usable_floor": True, "upward_facing": True, "spawn_id": 7}
        model = {"spawn_id": 7, "is_m2": False, "model": "bridge", "bounds": [[-20, -20, 18], [20, 20, 22]]}
        result = self.inspect(lambda x, y: floor(x, y, z=20, terrain_z=2, slope_degrees=40,
                                                surface_slope_degrees=0, collision_layers=[layer],
                                                surface_source="VMAP", structure_ids=[7]), structures=[model])
        self.assertEqual(len(result["candidates"]), 1)
        self.assertEqual(result["candidates"][0]["maximum_slope_degrees"], 0)

    def test_stacked_layer_without_selected_surface_is_rejected(self):
        result = self.inspect(lambda x, y: floor(x, y, z=None, collision_layers=[{"z": 10}, {"z": 20}]))
        self.assertIn("surface_unresolved", self.codes(result))

    def test_overhead_face_actor_height_is_checked(self):
        layer = {"z": 11.5, "upward_facing": False, "usable_floor": False}
        result = self.inspect(lambda x, y: floor(x, y, collision_layers=[layer]))
        self.assertIn("insufficient_headroom", self.codes(result))
        smaller = self.inspect(lambda x, y: floor(x, y, collision_layers=[layer]),
                               options={"actor_height_yards": 1})
        self.assertEqual(smaller["candidates"][0]["headroom"]["minimum_observed_yards"], 1.5)

    def test_upward_face_above_actor_also_blocks_headroom(self):
        result = self.inspect(lambda x, y: floor(x, y, collision_layers=[{"z": 11, "upward_facing": True}]))
        self.assertIn("insufficient_headroom", self.codes(result))

    def test_actor_radius_samples_space_outside_requested_footprint(self):
        result = self.inspect(lambda x, y: floor(x, y, surface_slope_degrees=30 if x > 10 else 0))
        self.assertIn("steep", self.codes(result))
        point_actor = self.inspect(lambda x, y: floor(x, y, surface_slope_degrees=30 if x > 10 else 0),
                                  options={"actor_radius_yards": 0})
        self.assertEqual(len(point_actor["candidates"]), 1)

    def test_terrain_hole_requires_matching_floor(self):
        result = self.inspect(lambda x, y: floor(x, y, terrain_hole=True))
        self.assertIn("terrain_hole_without_collision_floor", self.codes(result))
        layer = {"z": 10, "usable_floor": True, "upward_facing": True, "is_m2": False}
        with_floor = self.inspect(lambda x, y: floor(x, y, terrain_hole=True, collision_layers=[layer]))
        self.assertEqual(len(with_floor["candidates"]), 1)

    def test_missing_collision_and_local_navigation_rejects_candidate(self):
        result = self.inspect(lambda x, y: floor(x, y, geometry_complete=False, nav_support=None))
        self.assertTrue({"geometry_incomplete", "navigation_unknown"} <= self.codes(result))

    def test_intended_actor_must_fit_the_extracted_navigation_profile(self):
        taller = self.inspect(options={"actor_height_yards": 2.5})
        wider = self.inspect(options={"actor_radius_yards": 0.75})
        for result in (taller, wider):
            self.assertFalse(result["candidates"])
            self.assertIn("navigation_actor_profile_exceeded", self.codes(result))
        missing = self.inspect(lambda x, y: floor(x, y, nav_agent_settings=None))
        self.assertIn("navigation_actor_profile_unknown", self.codes(missing))

    def test_m2_collision_floor_does_not_resolve_a_terrain_hole(self):
        layer = {"z": 10, "usable_floor": True, "upward_facing": True, "is_m2": True}
        result = self.inspect(lambda x, y: floor(x, y, terrain_hole=True, collision_layers=[layer]))
        self.assertIn("terrain_hole_without_collision_floor", self.codes(result))

    def test_m2_bounds_intersect_actor_volume_even_when_rays_miss(self):
        model = {"spawn_id": 8, "is_m2": True, "model": "rock", "bounds": [[1, 1, 10], [2, 2, 12]]}
        result = self.inspect(structures=[model])
        self.assertIn("obstacle_bounds", self.codes(result))
        above = {**model, "bounds": [[1, 1, 13], [2, 2, 14]]}
        self.assertEqual(len(self.inspect(structures=[above])["candidates"]), 1)

    def test_overlap_selection_is_spatially_distinct(self):
        result = self.inspect(centers=((0, 0), (2, 2), (30, 30), (-30, -30)))
        self.assertEqual(len(result["candidates"]), 3)
        self.assertEqual(result["coverage"]["candidates_tested"], 3)

    def test_requested_candidate_limit_preserves_observation_budget(self):
        result = self.inspect(centers=((0, 0), (30, 30), (-30, -30), (-30, 30)),
                              options={"candidate_limit": 2})
        self.assertEqual(len(result["candidates"]), 2)
        self.assertEqual(result["coverage"]["candidates_tested"], 2)
        self.assertTrue(result["coverage"]["search_stopped_after_requested_candidates"])
        self.assertGreater(result["coverage"]["remaining_center_count"], 0)
        self.assertEqual(len(result["requests"]), 98)

    def test_footprint_and_actor_envelope_must_fit_region(self):
        result = self.inspect(centers=((40, 0),))
        self.assertFalse(result["candidates"])
        self.assertFalse(result["requests"])
        point_actor = self.inspect(centers=((40, 0),), options={"actor_radius_yards": 0})
        self.assertEqual(len(point_actor["candidates"]), 1)

    def test_occupancy_ranking_exposes_quest_patrol_and_access_hints(self):
        occupancy = {"creatures": [{"guid": 1, "x": 0, "y": 0, "quest_objectives": [4]}],
                     "patrol_points": [{"x": 0, "y": 0, "path_id": 9}],
                     "access_anchors": [{"kind": "flight_node", "x": 40, "y": 40}]}
        result = self.inspect(centers=((0, 0), (30, 30)), occupancy=occupancy)
        self.assertEqual(result["candidates"][0]["center"]["x"], 30)
        occupied = result["candidates"][1]
        terms = {row["name"]: row["value"] for row in occupied["ranking"]["terms"]}
        self.assertEqual(terms["recorded_quest_hint_overlap"], 1)
        self.assertEqual(terms["recorded_patrol_point_overlap"], 1)
        self.assertEqual(occupied["nearby_content"]["quest_hints"][0]["quest_objectives"], [4])
        self.assertTrue(occupied["nearby_content"]["access_anchors"]["items"])

    def test_access_anchor_position_vector_and_patrol_crossing_are_retained(self):
        occupancy = {"access_anchors": [{"kind": "flight_node", "position": [15, 0, 10]}],
                     "patrol_routes": [{"id": "route:1", "path_id": 5, "owner_guid": 6,
                                        "segments": [{"first": {"x": -20, "y": 0, "z": 10},
                                                      "second": {"x": 20, "y": 0, "z": 10},
                                                      "evidence_ids": ["point:1", "point:2"]}]}]}
        result = self.inspect(occupancy=occupancy)
        candidate = result["candidates"][0]
        self.assertEqual(candidate["nearby_content"]["access_anchors"]["items"][0][
            "distance_to_footprint_yards"], 5)
        hints = candidate["nearby_content"]["patrol_corridor_hints"]
        self.assertEqual(hints[0]["evidence_ids"], ["point:1", "point:2"])
        self.assertEqual(hints[0]["actual_movement_path"], "unknown")
        self.assertEqual(candidate["nearby_content"]["patrol_points"]["inside_count"], 0)
        terms = {row["name"]: row["value"] for row in candidate["ranking"]["terms"]}
        self.assertEqual(terms["recorded_waypoint_xy_corridors_crossing"], 1)

    def test_budget_exhaustion_returns_rejected_partial_evidence(self):
        count = 0

        def limited(x, y):
            nonlocal count
            count += 1
            if count > 3:
                raise RuntimeError("budget")
            return floor(x, y)

        result = self.inspect(limited)
        self.assertFalse(result["candidates"])
        self.assertTrue(result["coverage"]["sample_budget_exhausted"])
        self.assertIn("observation_unavailable", self.codes(result))
        self.assertFalse(result["rejected_candidates"][0]["sampling"]["complete"])

    def test_bad_options_rejected(self):
        for option in ({"footprint_width_yards": 0}, {"actor_radius_yards": -1},
                       {"footprint_spacing_yards": float("nan")}, {"candidate_limit": 1.2},
                       {"max_slope_degrees": 90}):
            with self.assertRaises(ValueError):
                self.inspect(options=option)


if __name__ == "__main__":
    unittest.main()
