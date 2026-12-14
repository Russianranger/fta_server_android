import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from world_authoring.cave_store import canonical
from world_authoring.dungeon_render import verify_render_plan
from world_authoring.render_blender import AUTHORING_ROOT


class DungeonRenderProvenanceTests(unittest.TestCase):
    def setUp(self):
        base = AUTHORING_ROOT / 'dungeon-lab/verification'
        base.mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix='render-binding-', dir=base)
        self.addCleanup(self.temporary.cleanup)
        self.plan = {'id': 'foundry', 'name': 'Foundry', 'geometry_id': 'geometry-original',
                     'objects': [{'position': [1, 2, 3]}], 'cameras': [{'position': [4, 5, 6]}],
                     'lights': [], 'materials': []}
        self.path = Path(self.temporary.name) / 'design.json'

    def receipt(self, *, legacy=False):
        design = {'id': self.plan['id'], 'name': self.plan['name'], 'geometry_id': self.plan['geometry_id'],
                  'placements': self.plan['objects'], 'cameras': self.plan['cameras'],
                  'render_lights': self.plan['lights'], 'materials': self.plan['materials']}
        if not legacy:
            design['plan_sha256'] = hashlib.sha256(canonical(self.plan).encode('utf-8')).hexdigest()
        self.path.write_text(json.dumps(design), encoding='utf-8')
        return {'design_path': str(self.path), 'design_sha256': hashlib.sha256(self.path.read_bytes()).hexdigest()}

    def test_same_count_changed_pose_or_camera_cannot_inherit_export_label(self):
        receipt = self.receipt()
        for field in ('objects', 'cameras'):
            changed = copy.deepcopy(self.plan)
            changed[field][0]['position'][0] += 1
            with self.assertRaisesRegex(ValueError, 'exact exported design plan'):
                verify_render_plan(changed, receipt)
        self.assertEqual(verify_render_plan(self.plan, receipt)['geometry_id'], 'geometry-original')

    def test_changed_saved_design_rejected_before_asset_preparation(self):
        receipt = self.receipt()
        self.path.write_text('{}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'export receipt'):
            verify_render_plan(self.plan, receipt)

    def test_legacy_design_checks_geometry_despite_unchanged_label(self):
        receipt = self.receipt(legacy=True)
        with patch('world_authoring.dungeon_render.build_dungeon_mesh', return_value={'id': 'geometry-changed'}):
            with self.assertRaisesRegex(ValueError, 'legacy render plan geometry'):
                verify_render_plan(self.plan, receipt)


if __name__ == '__main__':
    unittest.main()
