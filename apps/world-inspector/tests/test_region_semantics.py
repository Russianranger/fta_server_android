"""Geographic hypotheses require independent evidence and preserve uncertainty."""

from copy import deepcopy
import unittest

from world_inspector.region_semantics import GAMEPLAY_METADATA, interpret_region


BOUNDS = {"min_x": 0, "max_x": 200, "min_y": 0, "max_y": 200}
STRIP = {"min_x": 0, "max_x": 100, "min_y": 0, "max_y": 20}


def report():
    return {"query": {"bounds": BOUNDS}, "source_snapshot": {"stable": True},
            "terrain": {"features": [], "cells": [], "segments": []},
            "occupancy": {}, "footprints": {"candidates": []}}


def landform(kind="possible_valley", **measurements):
    return {"id": "form:1", "classification": kind, "bounds": STRIP, "confidence": "possible",
            "evidence": {"cell_ids": ["cell:1", "cell:2"], "sample_ids": ["sample:1", "sample:2"]},
            "measurements": {"elongation": 5, "surrounding_elevation_delta_yards":
                             {"positive_y": 10, "negative_y": 12, "positive_x": None, "negative_x": None},
                             **measurements},
            "unknowns": ["Measured bounded terrain; unsampled outlets unresolved."]}


def road_fixture():
    data = report()
    data["terrain"]["segments"] = [{"id": "segment:1", "classification": "relatively_flat_terrain",
                                     "bounds": STRIP, "evidence": {"cell_ids": ["cell:1", "cell:2"]}}]
    data["terrain"]["cells"] = [
        {"id": f"cell:{index + 1}", "bounds": dict(STRIP, min_x=index * 50, max_x=(index + 1) * 50),
         "sample_ids": [f"sample:{index + 1}"], "slope_max_degrees": 4, "roughness_rms_yards": 0.2,
         "terrain_known_fraction": 1, "representative_elevation": 10,
         "navigation_fraction": {"positive": 1, "unknown": 0}, "water_fraction": {"positive": 0}}
        for index in range(2)]
    data["occupancy"]["patrol_routes"] = [
        {"id": "route:1", "evidence_ids": ["waypoint:1", "waypoint:2"], "segments": [
            {"first": {"x": 0, "y": 10, "z": 10}, "second": {"x": 100, "y": 10, "z": 10},
             "evidence_ids": ["waypoint:1", "waypoint:2"], "intersects_region_xy": True}],
         "intersects_region_xy": True}]
    return data


def service_fixture():
    data = report()
    creatures = [
        {"evidence_id": "npc:1", "x": 0, "y": 0, "z": 10, "roles": ["vendor", "questgiver"],
         "quests_started": [1], "inside_region": True},
        {"evidence_id": "npc:2", "x": 10, "y": 0, "z": 10, "roles": ["innkeeper", "questgiver"],
         "quests_ended": [2], "inside_region": True},
        {"evidence_id": "npc:3", "x": 20, "y": 0, "z": 10, "roles": ["trainer"], "inside_region": True},
    ]
    structures = [{"evidence_id": f"structure:{index}", "spawn_id": index, "is_m2": False,
                   "bounds": [[index * 10 - 5, -10, 0], [index * 10 + 5, 10, 30]]} for index in range(3)]
    data["occupancy"] = {"creatures": creatures, "layers": {"structures": {"items": structures}},
                         "hub_hints": [{"id": "hub:1", "bounds": dict(STRIP, max_x=20, max_y=0),
                                        "functions": ["vendor", "innkeeper", "trainer", "quest_endpoint"],
                                        "evidence_ids": [row["evidence_id"] for row in creatures + structures]}]}
    return data


def wilderness_fixture():
    data = report()
    data["terrain"]["statistics"] = {"terrain_unknown_area_estimate_yards2": 0,
                                      "evidence": {"sample_ids": ["sample:1", "sample:2"]}}
    data["raw_evidence"] = {"samples": [{"id": f"sample:{index}", "geometry_complete": True}
                                          for index in (1, 2)]}
    data["occupancy"] = {
        "coverage": {kind: {"complete_recorded_query": True, "evidence_ids": ["query:1"]}
                     for kind in ("creatures", "gameobjects", "patrols", "quest_hubs")},
        "counts": {kind: {"recorded_inside_region": 0} for kind in ("creatures", "gameobjects")},
        "metadata_availability": {name: True for name in GAMEPLAY_METADATA},
    }
    return data


def candidate_fixture():
    data = report()
    data["footprints"]["candidates"] = [
        {"id": "footprint:1", "status": "provisional_sampled_footprint", "bounds": STRIP,
         "sampling": {"complete": True, "observed_sample_count": 49, "sample_ids": ["sample:1", "sample:2"]},
         "navigation": {"matching_ground_support_samples": 49}, "maximum_slope_degrees": 5,
         "usable_dimensions_yards": {"width": 20, "height": 20}, "roughness": {"rms_yards": 0.2},
         "rejection_reasons": [], "unknowns": ["Continuous clearance unresolved."]}]
    return data


def labels(data):
    return {row["classification"] for row in interpret_region(data)["features"]}


class SemanticsTest(unittest.TestCase):
    def test_no_evidence_does_not_force_semantic_labels(self):
        result = interpret_region({})
        self.assertEqual([], result["features"])
        self.assertFalse(result["full_zone_exploration_enabled"])
        self.assertFalse(result["safe_to_apply_automatically"])

    def test_landforms_retain_measured_evidence_without_native_confidence_upgrade(self):
        data = report()
        data["terrain"]["features"] = [landform()]
        data["runtime_validation"] = {"native_paths_verified": True}
        result = interpret_region(data)["features"][0]
        self.assertEqual("valley", result["classification"])
        self.assertEqual("possible", result["confidence"])
        self.assertIn("form:1", result["evidence_ids"])
        self.assertIn("sample:1", result["evidence_ids"])
        self.assertEqual(5, result["measurements"]["elongation"])

    def test_basin_does_not_certify_enclosure_or_outlet(self):
        data = report()
        data["terrain"]["features"] = [landform("possible_basin")]
        feature = interpret_region(data)["features"][0]
        self.assertEqual("enclosed_basin", feature["classification"])
        self.assertFalse(feature["enclosure_verified"])
        self.assertTrue(any("outlet" in unknown for unknown in feature["unknowns"]))

    def test_empty_measurements_cannot_form_landform(self):
        data = report()
        data["terrain"]["features"] = [dict(landform(), measurements={})]
        self.assertEqual(set(), labels(data))

    def test_three_service_npcs_multiple_structures_and_quests_form_hints(self):
        data = service_fixture()
        self.assertEqual({"settlement", "quest_hub"}, labels(data))
        quest = next(row for row in interpret_region(data)["features"] if row["classification"] == "quest_hub")
        self.assertEqual([1, 2], quest["measurements"]["quest_ids"])
        self.assertIn("structure:2", quest["evidence_ids"])
        self.assertIn("recorded_quest_relations", quest["supporting_domains"])

    def test_small_multi_service_cluster_without_civic_role_is_possible_camp(self):
        data = service_fixture()
        data["occupancy"]["creatures"][1]["roles"] = ["questgiver", "vendor"]
        self.assertEqual({"camp", "quest_hub"}, labels(data))

    def test_single_questgiver_cannot_establish_settlement_or_hub(self):
        data = service_fixture()
        data["occupancy"]["creatures"] = data["occupancy"]["creatures"][:1]
        self.assertEqual(set(), labels(data))

    def test_aggregated_role_count_does_not_override_actual_npc_roles(self):
        data = service_fixture()
        for npc in data["occupancy"]["creatures"]:
            npc["roles"] = ["questgiver"]
            npc.pop("quests_started", None)
            npc.pop("quests_ended", None)
        self.assertEqual(set(), labels(data))

    def test_different_npc_height_layers_do_not_form_one_hub(self):
        data = service_fixture()
        data["occupancy"]["creatures"][2]["z"] = 50
        self.assertEqual(set(), labels(data))

    def test_structures_above_or_below_npcs_are_not_habitation_evidence(self):
        data = service_fixture()
        for row in data["occupancy"]["layers"]["structures"]["items"]:
            row["bounds"][0][2], row["bounds"][1][2] = -100, -50
        self.assertEqual(set(), labels(data))

    def test_one_collision_model_cannot_establish_camp(self):
        data = service_fixture()
        data["occupancy"]["layers"]["structures"]["items"] = (
            data["occupancy"]["layers"]["structures"]["items"][:1])
        self.assertEqual(set(), labels(data))

    def test_repeated_structure_records_do_not_create_multistructure_site(self):
        data = service_fixture()
        rows = data["occupancy"]["layers"]["structures"]["items"]
        rows[:] = [deepcopy(rows[0]) for _ in range(4)]
        self.assertEqual(set(), labels(data))

    def test_road_requires_smooth_mmap_strip_and_independent_patrol_evidence(self):
        data = road_fixture()
        self.assertEqual({"likely_road"}, labels(data))
        feature = interpret_region(data)["features"][0]
        self.assertIn("waypoint:1", feature["evidence_ids"])
        self.assertEqual("possible", feature["confidence"])
        self.assertTrue(any("texture" in unknown for unknown in feature["unknowns"]))
        data["occupancy"]["patrol_routes"] = []
        self.assertEqual(set(), labels(data))

    def test_road_needs_known_navigation_not_spatial_patch_adjacency_alone(self):
        data = road_fixture()
        data["terrain"]["cells"][0]["navigation_fraction"] = {"positive": 0.9, "unknown": 0.11}
        self.assertEqual(set(), labels(data))

    def test_cave_waypoints_cannot_identify_surface_road(self):
        data = road_fixture()
        leg = data["occupancy"]["patrol_routes"][0]["segments"][0]
        leg["first"]["z"] = leg["second"]["z"] = -50
        self.assertEqual(set(), labels(data))

    def test_water_or_steep_strip_is_not_road(self):
        for field, value in (("water_fraction", {"positive": 0.2}), ("slope_max_degrees", 20)):
            data = road_fixture()
            data["terrain"]["cells"][0][field] = value
            self.assertEqual(set(), labels(data))

    def test_road_plus_measured_high_flanks_supports_possible_pass(self):
        data = road_fixture()
        data["terrain"]["features"] = [landform()]
        self.assertEqual({"valley", "likely_road", "pass"}, labels(data))
        feature = next(row for row in interpret_region(data)["features"] if row["classification"] == "pass")
        self.assertEqual(12, feature["measurements"]["flanking_relief_yards"]["negative_y"])
        self.assertTrue(any("end-to-end" in unknown for unknown in feature["unknowns"]))

    def test_sparse_rows_without_independent_physical_and_structural_evidence_are_not_wilderness(self):
        data = wilderness_fixture()
        self.assertEqual({"lightly_used_wilderness"}, labels(data))
        feature = interpret_region(data)["features"][0]
        self.assertEqual("recorded_static_evidence_only", feature["usage_scope"])
        self.assertTrue(any("current" in unknown for unknown in feature["unknowns"]))
        data.pop("raw_evidence")
        self.assertEqual(set(), labels(data))

    def test_corner_touching_valley_and_corridor_do_not_identify_pass(self):
        data = road_fixture()
        data["terrain"]["features"] = [dict(landform(), bounds=dict(STRIP, min_y=20, max_y=40))]
        self.assertEqual({"valley", "likely_road"}, labels(data))

    def test_missing_metadata_category_is_not_complete_wilderness_evidence(self):
        data = wilderness_fixture()
        data["occupancy"]["metadata_availability"].pop("spawn_groups")
        self.assertEqual(set(), labels(data))

    def test_incomplete_content_or_script_metadata_cannot_be_lightly_used_wilderness(self):
        data = wilderness_fixture()
        data["occupancy"]["coverage"]["gameobjects"]["complete_recorded_query"] = False
        self.assertEqual(set(), labels(data))
        data = wilderness_fixture()
        data["occupancy"]["metadata_availability"]["smart_scripts"] = False
        self.assertEqual(set(), labels(data))

    def test_quest_objective_or_patrol_excludes_lightly_used_wilderness(self):
        data = wilderness_fixture()
        data["occupancy"]["creatures"] = [{"quest_objectives": [90]}]
        self.assertEqual(set(), labels(data))
        data = wilderness_fixture()
        data["occupancy"]["patrol_routes"] = [{"intersects_region_xy": True}]
        self.assertEqual(set(), labels(data))

    def test_physical_candidate_has_unknown_access_until_native_measurements_exist(self):
        data = candidate_fixture()
        feature = interpret_region(data)["features"][0]
        self.assertEqual("candidate_encounter_space", feature["classification"])
        self.assertTrue(feature["measurements"]["local_mmap_supported"])
        self.assertEqual({"runtime_reachable": None, "actor_reachable": None, "dynamic_blocked": None},
                         feature["access_status"])
        self.assertEqual("possible", feature["confidence"])

    def test_actor_reachable_candidate_retains_runtime_context_and_evidence(self):
        data = candidate_fixture()
        data["runtime_validation"] = {"candidates": [
            {"candidate_id": "footprint:1", "runtime_reachable": True, "actor_reachable": True,
             "dynamic_blocked": False, "evidence_ids": ["runtime:path:1", "runtime:collision:1"],
             "context": {"actor_guid": "abc", "phase_mask": 1}}]}
        feature = interpret_region(data)["features"][0]
        self.assertEqual("moderate", feature["confidence"])
        self.assertEqual("abc", feature["runtime_context"]["actor_guid"])
        self.assertIn("runtime:path:1", feature["evidence_ids"])
        self.assertTrue(any("every part" in unknown for unknown in feature["unknowns"]))

    def test_dynamic_blocker_defers_candidate_encounter_space(self):
        data = candidate_fixture()
        data["runtime_validation"] = {"candidates": [{"candidate_id": "footprint:1", "dynamic_blocked": True}]}
        result = interpret_region(data)
        self.assertEqual([], result["features"])
        self.assertTrue(any("dynamic collision" in unknown for unknown in result["unknowns"]))

    def test_negative_path_is_not_removed_from_geometric_candidate_evidence(self):
        data = candidate_fixture()
        data["runtime_validation"] = {"candidates": [{"candidate_id": "footprint:1", "actor_reachable": False}]}
        feature = interpret_region(data)["features"][0]
        self.assertFalse(feature["access_status"]["actor_reachable"])
        self.assertEqual("possible", feature["confidence"])
        self.assertTrue(any("cannot currently reach" in unknown for unknown in feature["unknowns"]))

    def test_conflicting_path_results_are_not_combined_into_confirmed_access(self):
        data = candidate_fixture()
        data["runtime_validation"] = {"candidates": [
            {"candidate_id": "footprint:1", "runtime_reachable": False, "actor_reachable": True}]}
        self.assertEqual([], interpret_region(data)["features"])

    def test_rejected_or_incomplete_footprint_is_not_candidate_encounter_space(self):
        data = candidate_fixture()
        data["footprints"]["candidates"][0]["sampling"]["complete"] = False
        self.assertEqual(set(), labels(data))

    def test_source_changes_downgrade_existing_semantic_hypotheses(self):
        data = candidate_fixture()
        data["source_snapshot"]["stable"] = False
        feature = interpret_region(data)["features"][0]
        self.assertEqual("unknown", feature["confidence"])
        self.assertTrue(any("Source bytes changed" in unknown for unknown in feature["unknowns"]))

    def test_deterministic_ids_and_all_features_have_evidence_and_bounds(self):
        data = service_fixture()
        first, second = interpret_region(data), interpret_region(data)
        self.assertEqual(first, second)
        for feature in first["features"]:
            self.assertTrue(feature["id"].startswith("semantic:"))
            self.assertTrue(feature["evidence_ids"])
            self.assertTrue(feature["bounds"])
            self.assertTrue(feature["unknowns"])
            self.assertFalse(feature["safe_to_apply_automatically"])

    def test_semantic_analysis_never_mutates_underlying_reports(self):
        data = service_fixture()
        original = deepcopy(data)
        result = interpret_region(data)
        result["features"][0]["bounds"]["min_x"] = 999
        self.assertEqual(original, data)


if __name__ == "__main__":
    unittest.main()
