"""Site-specific native geometry and navigation checks for the prison opening."""
import json
from pathlib import Path
import struct
import sys

import numpy as np

from prepare import (BASE, CITY_ID, DATA, GROUP_ID, SPAWN_ID, Geometry, Navigation, cap_faces, chunks,
    digest, edit_group, parse_tile, save, sha, _model)


def intersections(vertices, triangles, start, end):
    tri = vertices[triangles]
    direction = end - start
    edge1, edge2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    p = np.cross(np.broadcast_to(direction, edge2.shape), edge2)
    determinant = np.einsum('ij,ij->i', edge1, p)
    valid = np.abs(determinant) > 1e-9
    inv = np.zeros_like(determinant)
    inv[valid] = 1 / determinant[valid]
    s = start - tri[:, 0]
    u = inv * np.einsum('ij,ij->i', s, p)
    q = np.cross(s, edge1)
    v = inv * (q @ direction)
    distance = inv * np.einsum('ij,ij->i', edge2, q)
    return np.flatnonzero(valid & (u >= -1e-7) & (v >= -1e-7)
        & (u + v <= 1 + 1e-7) & (distance > 1e-6) & (distance < 1 - 1e-6))


def verify(root):
    changes = json.loads((root / 'Reports/Client_Changes.json').read_text())
    client_checks = []
    for label, data in changes.items():
        for entry in data['groups']:
            before_label = 'client' if label == 'client_updates' else label
            before = (root / 'Inputs/Client' / before_label / entry['member']).read_bytes()
            after = (root / 'Payload/Client' / label / entry['member']).read_bytes()
            assert sha(before) == entry['before'] and sha(after) == entry['after']
            reproduced, removed = edit_group(before, entry['doodad'])
            assert reproduced == after and removed == entry['removed_collision_faces']
            client_checks.append(dict(profile=label, **entry))

    _, total, _ = Geometry._tree((DATA / 'vmaps/000.vmtree').read_bytes(), '000.vmtree')
    records = parse_tile((root / 'Inputs/Server/vmaps/000_30_48.vmtile').read_bytes(), 'entrance', total)
    door = next(s for s, _, _ in records if s.spawn_id == SPAWN_ID)
    city = next(s for s, _, _ in records if s.spawn_id == CITY_ID)
    _, original = _model((root / 'Inputs/Server/vmaps/Stormwind.wmo.vmo').read_bytes(), 'original city')
    _, candidate = _model((root / 'Payload/Server/vmaps/Stormwind.wmo.vmo').read_bytes(), 'candidate city')
    _, gate_groups = _model((DATA / 'vmaps' / (door.name + '.vmo')).read_bytes(), 'original gate')
    gate_vertices = np.concatenate([g.vertices for g in gate_groups])
    low, high = gate_vertices.min(0), gate_vertices.max(0)
    axis = int(np.argmin(high - low))
    normal = door.to_world(np.eye(3)[axis]) - door.to_world(np.zeros(3))
    normal /= np.linalg.norm(normal)
    lateral = np.array((-normal[1], normal[0], 0))
    center = door.to_world((low + high) / 2)
    city_center = city.to_local(center)
    nearby = [g for g in original if np.all(city_center >= g.bounds[0] - 20)
        and np.all(city_center <= g.bounds[1] + 20)]
    nearby_ids = {g.group_id for g in nearby}
    new_nearby = [g for g in candidate if g.group_id in nearby_ids]
    checks = []
    for offset in (-2., -1., 0., 1., 2.):
        for height in (.4, 1., 1.8, 2.5):
            local = (low + high) / 2
            local[2] = low[2] + height / door.scale
            center = door.to_world(local) + lateral * offset
            start, end = center - normal * 2, center + normal * 2
            blocked = sum(len(intersections(city.to_world(g.vertices), g.triangles, start, end))
                for g in nearby)
            gate_hits = sum(len(intersections(door.to_world(g.vertices), g.triangles, start, end))
                for g in gate_groups)
            clear = sum(len(intersections(city.to_world(g.vertices), g.triangles, start, end))
                for g in new_nearby)
            assert blocked > 0 and gate_hits > 0 and clear == 0, (offset, height, blocked, gate_hits, clear)
            checks.append(dict(lateral_offset=offset, height=height, start=start.tolist(), end=end.tolist(),
                original_city_hits=blocked, original_gate_hits=gate_hits, candidate_hits=clear))
    original_group = next(g for g in original if g.group_id == GROUP_ID)
    new_group = next(g for g in candidate if g.group_id == GROUP_ID)
    assert len(cap_faces(original_group.vertices, original_group.triangles)) == 14
    assert not len(cap_faces(new_group.vertices, new_group.triangles))
    for path in (root / 'Payload/Server/vmaps').glob('*.vmtile'):
        raw = path.read_bytes()
        before = (root / 'Inputs/Server/vmaps' / path.name).read_bytes()
        old = parse_tile(before, path.name, total)
        new = parse_tile(raw, path.name, total)
        assert [data for s, _, data in old if s.spawn_id != SPAWN_ID] == [data for _, _, data in new]
        assert all(s.spawn_id != SPAWN_ID for s, _, _ in new)
    # Reference the paved doorstep rather than the ray's chest-height Z.
    local = (low + high) / 2
    local[2] = low[2]
    center = door.to_world(local)
    start, end = center - normal * 3, center + normal * 3
    start[2] = end[2] = 85.85
    before_nav = Navigation(DATA).path(0, start, end)
    after_nav = Navigation(root / 'NavigationData').path(0, start, end)
    save(root / 'Reports/Passage_Proof.json', dict(checks=checks, client_checks=client_checks,
        original_navigation=before_nav, candidate_navigation=after_nav,
        position=door.to_world(np.zeros(3)).tolist(), normal=normal.tolist(),
        rendered_client_verified=False, live_player_passage_verified=False))
    assert after_nav['connected'] is True, after_nav['reason']
    save(root / 'Reports/Validation.json', dict(passed=True, client_profiles=len(client_checks),
        native_clearance_rays=len(checks), gate_static_placement_removed_from_all_owned_tiles=True,
        offline_navigation_connected=True, rendered_client_and_live_passage_verified=False))
    print('PASS:', len(checks), 'native clearance rays; both client variants and update payload verified.', flush=True)
    print('PASS: the regenerated navigation tile connects both sides of the entrance.', flush=True)


if __name__ == '__main__':
    verify(Path(sys.argv[1]).resolve())
