import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from world_authoring.cave_bundle import (
    _bound_measurements, _navigation_samples, _recipe_textures, _records, _same_cameras, _verified_render,
)
from world_authoring.library import local_root
from world_authoring.source_metrics import _REPOSITORY


class BundleVerificationTest(unittest.TestCase):
    def test_server_repository_cannot_receive_lab_outputs(self):
        target = _REPOSITORY / 'do-not-create-cave-lab'
        with self.assertRaisesRegex(ValueError, 'server repository'):
            local_root(target)
        self.assertFalse(target.exists())

    def test_modified_capture_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / 'captured.png'
            image.write_bytes(b'original measured image')
            result = {'status': 'rendered', 'captures': [{'name': 'entrance', 'path': str(image),
                      'sha256': hashlib.sha256(image.read_bytes()).hexdigest()}], 'missing': [], 'warnings': []}
            receipt = root / 'render-result.json'
            receipt.write_text(json.dumps(result))
            _verified_render(root, receipt)
            image.write_bytes(b'changed after inspection')
            with self.assertRaisesRegex(ValueError, 'checksum changed'):
                _verified_render(root, receipt)

    def test_capture_outside_lab_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'lab'
            root.mkdir()
            receipt = root / 'render-result.json'
            receipt.write_text(json.dumps({'status': 'rendered', 'captures': [{
                'name': 'entrance', 'path': str(root.parent / 'outside.png'), 'sha256': 'untrusted',
            }]}))
            with self.assertRaisesRegex(ValueError, 'escaped'):
                _verified_render(root, receipt)

    def test_derived_texture_change_invalidates_regeneratable_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image, texture = root / 'capture.png', root / 'derived.png'
            image.write_bytes(b'captured image')
            texture.write_bytes(b'inspected texture')
            result = {'status': 'rendered', 'captures': [{
                'name': 'focal', 'path': str(image), 'sha256': hashlib.sha256(image.read_bytes()).hexdigest()}],
                'verified_derived_sources': [{'local_path': str(texture),
                    'readback_sha256': hashlib.sha256(texture.read_bytes()).hexdigest()}]}
            receipt = root / 'render-result.json'
            receipt.write_text(json.dumps(result))
            _verified_render(root, receipt)
            texture.write_bytes(b'changed after rendering')
            with self.assertRaisesRegex(ValueError, 'derived render input'):
                _verified_render(root, receipt)

    def test_fixed_view_rejects_moved_eye_and_incomplete_final_set(self):
        def capture(name, x=0):
            return {'name': name, 'camera': {'position_server': [x, 0, 2],
                    'target_server': [0, 4, 2], 'lens_mm': 24}}

        baseline = {'captures': [capture('entrance'), capture('chamber')]}
        _same_cameras({'captures': [capture('entrance')]}, baseline)
        with self.assertRaisesRegex(ValueError, 'moved'):
            _same_cameras({'captures': [capture('entrance', 1)]}, baseline)
        with self.assertRaisesRegex(ValueError, 'complete'):
            _same_cameras({'captures': [capture('entrance')]}, baseline, complete=True)

    def test_stale_camera_measurements_and_semantics_are_rejected(self):
        geometry = {'id': 'geometry:current'}
        camera = {'name': 'entrance', 'position_server': [0, 0, 2], 'target_server': [0, 4, 2], 'lens_mm': 24}
        measured = {'geometry_report_id': geometry['id'], 'cameras': [camera]}
        baseline = {'captures': [{'name': camera['name'], 'camera': camera}]}
        interpretation = {'features': [{'id': geometry['id'] + ':chamber'}]}
        _bound_measurements(geometry, interpretation, measured, baseline)
        with self.assertRaisesRegex(ValueError, 'camera measurements'):
            _bound_measurements(geometry, interpretation, {**measured, 'geometry_report_id': 'old'}, baseline)
        with self.assertRaisesRegex(ValueError, 'interpretations'):
            _bound_measurements(geometry, {'features': [{'id': 'old:chamber'}]}, measured, baseline)

    def test_capture_and_source_evidence_have_targeted_lookup_identifiers(self):
        records = _records({'captures': [{'name': 'focal', 'path': 'focal.png', 'sha256': 'measured-image',
                            'camera': {'evidence_ids': ['floor:1']}}],
                            'sources': [{'evidence_id': 'asset:original', 'sha256': 'measured-source'}]})
        self.assertEqual({'capture:measured-image', 'asset:original'}, {record['id'] for record in records})

    def test_recipe_texture_alias_is_separate_from_immutable_original_evidence(self):
        sha = 'e' * 64
        recipe = {'id': 'recipe:one', 'texture': {'local_path': 'authored.png', 'sha256': sha}}
        records = _recipe_textures(recipe)
        self.assertEqual('texture:' + sha, records[0]['id'])
        self.assertEqual('recipe:one', records[0]['recipe_id'])
        self.assertNotIn('id', recipe['texture'])
        self.assertEqual(['recipe:one'], [record['id'] for record in _records(recipe)])

    def test_waypoint_cache_avoids_rederivation_and_rejects_corrupt_payload(self):
        design = {'protected_spaces': {'navigation': {'points_server': [[0, 0, 0]],
                  'evidence_ids': ['floor-sample:waypoint']}}}
        sample = {'id': 'floor-sample:waypoint', 'native_reachable': None, 'floor_height_yards': 0}
        geometry = {'id': 'cave:measured'}
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            with patch('world_authoring.cave_geometry.CaveGeometry') as factory:
                factory.return_value.floor_samples.return_value = [sample]
                self.assertEqual([sample], _navigation_samples(design, geometry, cache))
                factory.assert_called_once()
            with patch('world_authoring.cave_geometry.CaveGeometry', side_effect=AssertionError('mesh rederived')):
                self.assertEqual([sample], _navigation_samples(design, geometry, cache))
            next(cache.glob('*.json')).write_text('{"key":"corrupted","samples":[],"sha256":"corrupted"}')
            with patch('world_authoring.cave_geometry.CaveGeometry') as factory:
                factory.return_value.floor_samples.return_value = [sample]
                _navigation_samples(design, geometry, cache)
                factory.assert_called_once()


if __name__ == '__main__':
    unittest.main()
