"""Validate the pictured gate, preserved architecture and restoration of the wrong gate."""
import argparse
from pathlib import Path

import numpy as np

import prepare_vault as asset
from verify import intersections


def verify(root):
    changes = asset.load(root / 'Reports/Client_Changes.json')
    for label, profile in changes.items():
        source_label = 'client' if label == 'client_updates' else label
        for row in profile['groups']:
            old = (root / 'Inputs/Client' / source_label / row['member']).read_bytes()
            new = (root / 'Payload/Client' / label / row['member']).read_bytes()
            expected, triangles, proof = asset.edit_group(old)
            assert expected == new and asset.sha(new) == row['after']
            assert len(proof['visible_gate_faces']) == 138 and len(proof['collision_box_faces']) == 12
            assert proof['non_gate_render_triangles_exact']
    _, total, _ = asset.shared.Geometry._tree((asset.DATA / 'vmaps/000.vmtree').read_bytes(), 'tree')
    tile = (root / 'Payload/Server/vmaps/000_30_48.vmtile').read_bytes()
    rows = asset.shared.parse_tile(tile, 'restored static placements', total)
    city = next(s for s, _, _ in rows if s.spawn_id == 8428)
    gate = next(s for s, _, _ in rows if s.spawn_id == 11892)
    _, old_groups = asset.shared._model(
        (root / 'Baseline/Server/vmaps/Stormwind.wmo.vmo').read_bytes(), 'original city')
    _, new_groups = asset.shared._model(
        (root / 'Payload/Server/vmaps/Stormwind.wmo.vmo').read_bytes(), 'corrected city')
    # The confirmed entrance lies in the exterior group and has an interior behind it.
    old_nearby = [g for g in old_groups if g.group_id in (25477, 2754)]
    new_nearby = [g for g in new_groups if g.group_id in (25477, 2754)]
    checks = []
    for x in (-262.7, -261.2, -259.7, -258.2, -256.7):
        for height in (.4, 1., 1.8, 2.5):
            a = city.to_world(np.array([x, 86., -5.012 + height]))
            b = city.to_world(np.array([x, 88., -5.012 + height]))
            before = sum(len(intersections(city.to_world(g.vertices), g.triangles, a, b)) for g in old_nearby)
            after = sum(len(intersections(city.to_world(g.vertices), g.triangles, a, b)) for g in new_nearby)
            assert before > 0 and after == 0, (x, height, before, after)
            checks.append(dict(local_x=x, height=height, start=a.tolist(), end=b.tolist(),
                original_hits=before, candidate_hits=after))
    # Confirm that the earlier wrong entrance's city collision really is restored.
    _, model = asset.shared._model((asset.DATA / 'vmaps' / (gate.name + '.vmo')).read_bytes(), 'wrong gate')
    vertices = np.concatenate([g.vertices for g in model])
    low, high = vertices.min(0), vertices.max(0)
    normal = gate.to_world(np.eye(3)[int(np.argmin(high - low))]) - gate.to_world(np.zeros(3))
    normal /= np.linalg.norm(normal)
    local = (low + high) / 2
    local[2] = low[2] + 1 / gate.scale
    center = gate.to_world(local)
    wrong_a, wrong_b = center - 2 * normal, center + 2 * normal
    restored = next(g for g in new_groups if g.group_id == 25476)
    assert len(intersections(city.to_world(restored.vertices), restored.triangles, wrong_a, wrong_b)) > 0
    start = city.to_world(np.array([-259.7, 83.5, -5.012]))
    end = city.to_world(np.array([-259.7, 90.5, -5.012]))
    before_nav = asset.shared.Navigation(asset.DATA).path(0, start, end)
    after_nav = asset.shared.Navigation(root / 'NavigationData').path(0, start, end)
    asset.save(root / 'Reports/Passage_Proof.json', dict(checks=checks, start=start.tolist(), end=end.tolist(),
        earlier_wrong_entrance_test=dict(start=wrong_a.tolist(), end=wrong_b.tolist(), restored_blocked=True),
        original_navigation=before_nav, candidate_navigation=after_nav,
        confirmed_player_position=[-8677.61, 639.282, 96.428], user_confirmed_correct_entrance=True,
        actual_wmo_render_reviewed=True, rendered_game_client_verified=False))
    assert after_nav['connected'] is True, after_nav['reason']
    asset.save(root / 'Reports/Validation.json', dict(passed=True, native_clearance_rays=len(checks),
        correct_entrance_confirmed_by_user=True, rendered_candidate_reviewed=True,
        visible_gate_faces_removed=138, gate_collision_box_faces_removed=12,
        offline_navigation_connected=True, earlier_wrong_gate_collision_restored=True,
        rendered_game_client_and_live_player_passage_verified=False))
    print('PASS: twenty probes through the pictured gate, native render, corridor and earlier gate restoration.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    verify(args.root.resolve())
