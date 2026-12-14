"""Regional content aggregation preserves coverage, XY limits and uncertainty."""

from types import SimpleNamespace
import unittest

from world_inspector.region_occupancy import CONTENT_KINDS, analyze_occupancy, collect_region_content


BOUNDS = {"min_x": -100, "max_x": 100, "min_y": -100, "max_y": 100}
CELL = {"id": "cell:0", "bounds": BOUNDS}


def report(**items):
    result = {"status": "available", "source": "fixture static world content",
              "query": {"map_id": 0, "x": 0, "y": 0, "radius_yards": 160},
              "metadata_availability": {name: True for name in (
                  "quests", "quest_objectives", "waypoints", "spawn_groups", "events", "pools", "smart_scripts")}}
    for kind in CONTENT_KINDS:
        values = items.get(kind, [])
        result[kind] = {"items": values, "status": "available", "truncated": False, "returned": len(values)}
    return result


def spawn(guid, x=0, y=0, z=10, **extra):
    return {"guid": guid, "entry": 42, "map_id": 0, "x": x, "y": y, "z": z, **extra}


def waypoint(point, x, y=0, owner_guid=55, path_id=77):
    return {"point": point, "x": x, "y": y, "z": 10, "owner_guid": owner_guid, "path_id": path_id}


def structure(spawn_id, x, y=0, size=10):
    return {"spawn_id": spawn_id, "model": "unidentified.vmo", "position": [x, y, 10], "is_m2": False,
            "bounds": [[x - size, y - size, 0], [x + size, y + size, 20]]}


def analyze(reports, cells=None, structures=None, anchors=None):
    return analyze_occupancy(BOUNDS, [CELL] if cells is None else cells,
                             [{"id": "sample:0", "x": 0, "y": 0, "z": 10}],
                             reports, structures or [], anchors)


class OccupancyTest(unittest.TestCase):
    def test_available_zero_origins_is_not_unused_or_empty(self):
        result = analyze([report()])
        self.assertEqual(0, result["counts"]["creatures"]["exact_recorded_count"])
        self.assertEqual("no_recorded_spawn_origins", result["cells"][0]["classification"])
        self.assertTrue(any("never prove unused" in text for text in result["unknowns"]))
        self.assertIn("no gameplay absence", result["cells"][0]["interpretation"])

    def test_missing_database_does_not_become_zero_exact_count(self):
        result = analyze([{"status": "unknown"}])
        self.assertIsNone(result["counts"]["creatures"]["exact_recorded_count"])
        self.assertEqual("unknown_recorded_origin_density", result["cells"][0]["classification"])
        self.assertEqual("unknown", result["coverage"]["creatures"]["status"])
        self.assertFalse(result["metadata_availability"]["quest_objectives"])

    def test_truncated_positive_and_zero_are_lower_bounds(self):
        data = report(creatures=[spawn(1)])
        data["creatures"]["truncated"] = True
        data["gameobjects"]["truncated"] = True
        result = analyze([data])
        self.assertIsNone(result["counts"]["creatures"]["exact_recorded_count"])
        self.assertIsNone(result["counts"]["gameobjects"]["exact_recorded_count"])
        self.assertEqual(1, result["counts"]["creatures"]["lower_bound"])
        self.assertTrue(result["coverage"]["gameobjects"]["any_truncated_query"])
        self.assertEqual("recorded_lower_bound", result["cells"][0]["confidence"])

    def test_rectangle_filter_and_mosaic_dedup_preserve_outside_endpoints(self):
        data = report(creatures=[spawn(1), spawn(2, 120, quests_started=[90]), spawn(3, 90, 90)])
        result = analyze([data, data])
        self.assertEqual(2, result["counts"]["creatures"]["recorded_inside_region"])
        self.assertEqual(3, len(result["creatures"]))
        self.assertEqual(2, len(result["creatures"][0]["source_query_ids"]))
        outside = next(anchor for anchor in result["access_anchors"] if anchor.get("position", [None])[0] == 120)
        self.assertEqual(20, outside["distance_to_region_xy_yards"])
        self.assertFalse(outside["inside_region"])

    def test_vertical_layers_remain_separate_recorded_spawns(self):
        result = analyze([report(creatures=[spawn(1, z=10), spawn(2, z=-80)])])
        self.assertEqual(2, result["cells"][0]["counts"]["creatures"])
        self.assertIn("all height layers", result["density_basis"])

    def test_merging_relation_hints_does_not_mutate_authoritative_reports(self):
        first = report(creatures=[spawn(1, quest_objectives=[90], script_hints=[{"rows": 1}])])
        second = report(creatures=[spawn(1, quest_objectives=[91], script_hints=[{"rows": 2}])])
        result = analyze([first, second])
        self.assertEqual([90, 91], result["creatures"][0]["quest_objectives"])
        self.assertEqual([90], first["creatures"]["items"][0]["quest_objectives"])
        self.assertEqual([91], second["creatures"]["items"][0]["quest_objectives"])
        result["creatures"][0]["script_hints"][0]["rows"] = 999
        self.assertEqual(1, first["creatures"]["items"][0]["script_hints"][0]["rows"])

    def test_circle_not_covering_corners_does_not_prove_rectangle_count(self):
        data = report()
        data["query"]["radius_yards"] = 100
        result = analyze([data])
        self.assertIsNone(result["counts"]["creatures"]["exact_recorded_count"])
        self.assertEqual("unknown", result["cells"][0]["coverage"]["creatures"]["status"])

    def test_shared_cell_boundary_assigns_each_origin_once(self):
        cells = [{"id": "left", "bounds": dict(BOUNDS, max_x=0)},
                 {"id": "right", "bounds": dict(BOUNDS, min_x=0)}]
        result = analyze([report(creatures=[spawn(1)])], cells=cells)
        self.assertEqual(1, sum(cell["counts"]["creatures"] for cell in result["cells"]))
        self.assertEqual(1, result["cells"][1]["counts"]["creatures"])

    def test_patrol_owner_outside_region_and_crossing_segment_preserved(self):
        data = report(creatures=[spawn(55, 130)], patrols=[waypoint(1, -120), waypoint(2, 120)])
        result = analyze([data, data])
        self.assertEqual(0, result["counts"]["creatures"]["recorded_inside_region"])
        self.assertEqual(0, result["counts"]["patrols"]["recorded_inside_region"])
        self.assertEqual(2, len(result["patrol_points"]))
        route = result["patrol_routes"][0]
        self.assertTrue(route["intersects_region_xy"])
        self.assertTrue(route["segments"][0]["intersects_region_xy"])
        self.assertEqual([route["id"]], result["cells"][0]["patrol_route_ids"])
        self.assertIn("not actual movement paths", route["uncertainties"][1])

    def test_missing_patrol_point_must_not_invent_crossing_segment(self):
        result = analyze([report(patrols=[waypoint(1, -120), waypoint(3, 120)])])
        self.assertFalse(result["patrol_routes"][0]["intersects_region_xy"])
        self.assertEqual([], result["patrol_routes"][0]["segments"])

    def test_objective_relations_use_target_population_not_questgiver(self):
        result = analyze([report(creatures=[spawn(1, quests_started=[70]),
                                           spawn(2, 80, quest_objectives=[90]),
                                           spawn(3, 85, quest_objectives=[90])],
                                 gameobjects=[spawn(4, -50, quest_objectives=[91])])])
        self.assertEqual({90, 91}, {footprint["quest_id"] for footprint in result["quest_footprints"]})
        target = next(footprint for footprint in result["quest_footprints"] if footprint["quest_id"] == 90)
        self.assertEqual(2, target["recorded_origins"])
        self.assertEqual(80, target["bounds"]["min_x"])
        self.assertEqual([], result["hub_hints"])

    def test_hub_requires_multiple_npcs_and_distinct_functions(self):
        only_questgivers = [spawn(i, i * 5, roles=["questgiver"], quests_started=[90]) for i in range(1, 4)]
        self.assertEqual([], analyze([report(creatures=only_questgivers)])["hub_hints"])
        only_questgivers[1]["roles"] = ["vendor"]
        result = analyze([report(creatures=only_questgivers)], structures=[structure(1, 0)])
        self.assertEqual(1, len(result["hub_hints"]))
        self.assertEqual("possible_gameplay_hub", result["hub_hints"][0]["classification"])
        self.assertEqual("moderate", result["hub_hints"][0]["confidence"])

    def test_distant_vertical_service_layers_are_not_one_hub(self):
        result = analyze([report(creatures=[spawn(1, roles=["questgiver"]), spawn(2, z=100, roles=["vendor"]),
                                           spawn(3, z=200, roles=["trainer"])])])
        self.assertEqual([], result["hub_hints"])

    def test_model_bounds_intersect_and_cluster_without_architectural_claim(self):
        result = analyze([report()], structures=[structure(1, 120, size=30), structure(2, 60),
                                                 structure(3, 25), structure(3, 25), structure(4, -250)])
        self.assertEqual(4, len(result["layers"]["structures"]["items"]))
        self.assertEqual(1, len(result["structural_clusters"]))
        cluster = result["structural_clusters"][0]
        self.assertEqual(3, cluster["model_count"])
        self.assertEqual("structural_cluster", cluster["classification"])
        self.assertEqual(3, result["cells"][0]["collision_model_count"])
        self.assertEqual(1, len(result["landmarks"]))

    def test_script_event_pool_metadata_is_preserved_with_uncertainty(self):
        data = report(creatures=[spawn(1, events=[2], pools=[3], spawn_groups=[4], script_hints=["SmartAI"],
                                       possibly_truncated_metadata=["quest_objectives"])])
        data["metadata_availability"]["smart_scripts"] = False
        result = analyze([data])
        self.assertEqual([2], result["script_event_pool_hints"][0]["events"])
        self.assertEqual(["quest_objectives"], result["possibly_truncated_metadata"])
        self.assertTrue(any("smart_scripts metadata" in text for text in result["unknowns"]))
        self.assertTrue(any("do not establish current activity" in text for text in result["unknowns"]))

    def test_dbc_anchors_outside_region_and_trigger_raw_geometry(self):
        anchors = {"flight_nodes": [{"id": 1, "map_id": 0, "position": [120, 0, 10], "source": "TaxiNodes.dbc"}],
                   "trigger_volumes": [{"id": 2, "map_id": 0, "position": [0, 0, 10], "radius": 15}],
                   "safe_locations": [{"id": 3, "map_id": 0, "position": [0, 50, 10]}]}
        result = analyze([report(graveyards=[{"id": 3, "map_id": 0, "x": 20, "y": 0, "z": 10}])],
                         anchors=anchors)
        self.assertEqual(4, len(result["access_anchors"]))
        trigger = next(anchor for anchor in result["access_anchors"] if anchor["kind"] == "trigger_volume")
        self.assertEqual(15, trigger["raw_evidence"]["radius"])

    def test_collect_fresh_content_bounded_and_filter_passthrough(self):
        calls = []
        def inspect(*args, **kwargs):
            calls.append((args, kwargs))
            return report()
        inspector = SimpleNamespace(content=SimpleNamespace(inspect=inspect))
        bounds = {"min_x": 0, "max_x": 4000, "min_y": 0, "max_y": 4000}
        first = collect_region_content(inspector, 0, bounds, 3, 5, limit=123)
        second = collect_region_content(inspector, 0, bounds, 3, 5, limit=123)
        self.assertLessEqual(len(first), 16)
        self.assertEqual(len(first) + len(second), len(calls))
        for args, kwargs in calls:
            self.assertEqual(0, args[0])
            self.assertLessEqual(kwargs["radius"], 2000)
            self.assertEqual((3, 5, 123), (kwargs["phase_mask"], kwargs["spawn_mask"], kwargs["limit"]))

    def test_disabled_database_collection_explicit_unknown(self):
        reports = collect_region_content(SimpleNamespace(content=None), 0, BOUNDS, 1, 1)
        result = analyze(reports)
        self.assertIsNone(result["counts"]["creatures"]["exact_recorded_count"])
        self.assertEqual("unknown", reports[0]["status"])


if __name__ == "__main__":
    unittest.main()
