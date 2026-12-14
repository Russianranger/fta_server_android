"""Saved runtime refreshes cannot retain superseded access claims or explanations."""

from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest

from world_inspector.runtime import PROTOCOL


_SPEC = importlib.util.spec_from_file_location(
    'validate_saved_runtime', Path(__file__).resolve().parents[1] / 'validate_saved_runtime.py')
helper = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(helper)


def fixture():
    bounds = {'min_x': 0, 'max_x': 100, 'min_y': 0, 'max_y': 100}
    samples = [{'id': f'sample:{index}', 'x': 10 + index, 'y': 10, 'z': 10} for index in range(3)]
    candidate = {
        'id': 'footprint:1', 'status': 'provisional_sampled_footprint', 'bounds': bounds,
        'center': {'x': 10, 'y': 10, 'z': 10}, 'usable_dimensions_yards': {'width': 20, 'height': 20},
        'maximum_slope_degrees': 5, 'roughness': {'maximum_plane_residual_yards': 0.1},
        'sampling': {'complete': True, 'observed_sample_count': 3,
                     'sample_ids': [sample['id'] for sample in samples]},
        'navigation': {'matching_ground_support_samples': 3},
        'assessment': {'geometrically_plausible': True, 'mmap_supported': True},
        'unknowns': ['Continuous clearance unresolved.'], 'rejection_reasons': [],
    }
    report = {
        'query': {'map_id': 0, 'bounds': bounds, 'phase_mask': 1, 'spawn_mask': 1,
                  'footprint_options': {'actor_height_yards': 2, 'actor_radius_yards': 0.5}},
        'map': {'name': 'Fixture'}, 'geography': [{'name': 'Fixture land'}],
        'source_snapshot': {'stable': True}, 'sampling': {'total_unique_samples': 3, 'pending_refinements': 0},
        'terrain': {'features': [], 'cells': [], 'segments': [], 'unknowns': ['Static terrain limitation.'],
                    'statistics': {'elevation_min': 10, 'elevation_max': 10, 'elevation_mean': 10},
                    'navigation_coverage': {'positive_fraction': 1, 'unknown_fraction': 0},
                    'water': {'positive_fraction': 0, 'unknown_fraction': 0},
                    'barriers': {'connected_features': []}},
        'occupancy': {'access_anchors': [], 'unknowns': [], 'structural_clusters': [], 'landmarks': [],
                      'patrol_routes': [], 'quest_footprints': [], 'hub_hints': [], 'populations': [],
                      'counts': {kind: {'complete_recorded_query': True, 'recorded_inside_region': 0}
                                 for kind in ('creatures', 'gameobjects')}},
        'footprints': {'candidates': [candidate], 'rejected_candidates': [], 'unknowns': []},
        'unknowns': ['Static terrain limitation.', 'Full-zone expansion remains unverified.'],
    }
    evidence = {'samples': samples, 'sampling_cells': [
        {'id': 'cell:1', 'bounds': bounds, 'center_sample_id': samples[0]['id']}]}
    return report, evidence


class NativeClient:
    maximum_age = 30

    def __init__(self, blocked=False, actor_reachable=True):
        self.blocked, self.actor_reachable = blocked, actor_reachable

    def clock(self):
        return 1000.2

    def readiness(self):
        return {'status': 'available', 'heartbeat': {'boot_id': 'boot:1'}}

    def query(self, payload):
        request = {**deepcopy(payload), 'protocol': PROTOCOL, 'boot_id': 'boot:1',
                   'request_id': 'fresh-job', 'created_at_epoch': 1000.0}
        reply = {**request, 'read_only': True, 'completed_at_epoch': 1000.1,
                 'points': [{**row, 'geometry_confirmed': True, 'dynamic_blocked': self.blocked,
                             'static_headroom_blocked': False} for row in payload['points']],
                 'paths': [{**row, 'native_detour_reachable': True,
                            'runtime_reachable': not self.blocked, 'actor_reachable': self.actor_reachable,
                            'dynamic_blocked': self.blocked} for row in payload['paths']]}
        return {'status': 'available', 'request': request, 'reply': reply}


class SavedRuntimeTest(unittest.TestCase):
    def initial_report(self):
        report, evidence = fixture()
        actor = {'kind': 'creature', 'guid': 42}
        helper.refresh_runtime_analysis(report, evidence, NativeClient(), actor)
        self.assertEqual('moderate', report['semantic_interpretations']['features'][0]['confidence'])
        self.assertIn('Native route: yes; actor and footprint: yes', report['description'])
        return report, evidence, actor

    def test_offline_refresh_replaces_previous_access_semantics_and_description(self):
        report, evidence, actor = self.initial_report()
        static = deepcopy(report['terrain'])
        helper.refresh_runtime_analysis(report, evidence, None, actor)
        feature = report['semantic_interpretations']['features'][0]
        self.assertEqual('possible', feature['confidence'])
        self.assertIsNone(feature['access_status']['runtime_reachable'])
        self.assertIsNone(feature['access_status']['actor_reachable'])
        self.assertIn('Native route: unknown; actor and footprint: unknown', report['description'])
        self.assertFalse(report['runtime_verification']['native_paths_verified'])
        self.assertEqual(static, report['terrain'])

    def test_blocked_refresh_removes_encounter_hint_and_updates_description(self):
        report, evidence, actor = self.initial_report()
        helper.refresh_runtime_analysis(report, evidence, NativeClient(blocked=True), actor)
        self.assertEqual([], report['semantic_interpretations']['features'])
        self.assertIn('Native route: no; actor and footprint: no; dynamic blocker: yes', report['description'])
        self.assertFalse(report['runtime_verification']['in_game_compared'])
        self.assertFalse(report['runtime_verification']['full_zone_exploration_enabled'])

    def test_actor_negative_refresh_downgrades_semantic_despite_clear_native_route(self):
        report, evidence, actor = self.initial_report()
        helper.refresh_runtime_analysis(report, evidence, NativeClient(actor_reachable=False), actor)
        feature = report['semantic_interpretations']['features'][0]
        self.assertEqual('possible', feature['confidence'])
        self.assertIs(feature['access_status']['actor_reachable'], False)
        self.assertIn('Native route: yes; actor and footprint: no', report['description'])

    def test_runtime_unknowns_are_replaced_but_shared_static_unknowns_survive(self):
        report, evidence, actor = self.initial_report()
        report['runtime_validation']['unknowns'] += ['Old unloaded grid.', 'Static terrain limitation.']
        report['unknowns'] += ['Old unloaded grid.']
        helper.refresh_runtime_analysis(report, evidence, None, actor)
        self.assertNotIn('Old unloaded grid.', report['unknowns'])
        self.assertIn('Static terrain limitation.', report['unknowns'])
        self.assertIn('Full-zone expansion remains unverified.', report['unknowns'])
        offline_unknowns = set(report['runtime_validation']['unknowns'])
        helper.refresh_runtime_analysis(report, evidence, NativeClient(), actor)
        obsolete = offline_unknowns - set(report['runtime_validation']['unknowns'])
        self.assertTrue(obsolete)
        self.assertFalse(obsolete.intersection(report['unknowns']))
        self.assertEqual('moderate', report['semantic_interpretations']['features'][0]['confidence'])


if __name__ == '__main__':
    unittest.main()
