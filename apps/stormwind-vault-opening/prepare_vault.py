"""Open the confirmed central island gate and restore the earlier, wrong entrance."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import shutil
import struct
import subprocess
import sys

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'apps/stormwind-prison-opening'))
import prepare as shared
from common import Archive, CLIENTS, SERVERS, digest, load, save

BASE = shared.BASE
GROUP_ID = 25477
OLD_GROUP_ID = 25476
DATA = SERVERS['dinklepack'] / 'Data'
BIN = shared.BIN
chunks, encode, sha = shared.chunks, shared.encode, shared.sha


def selected_faces(vertices, faces, materials):
    tri = vertices[faces]
    low, high = tri.min(1), tri.max(1)
    bars = ((materials[:, 1] == 14) & (low[:, 0] > -266) & (high[:, 0] < -254)
        & (low[:, 1] > 86) & (high[:, 1] < 88) & (low[:, 2] > -6) & (high[:, 2] < 6))
    wall = ((materials[:, 1] == 255) & (low[:, 0] > -265.1) & (high[:, 0] < -254.2)
        & (low[:, 1] > 86.79) & (high[:, 1] < 87.34)
        & (low[:, 2] > -5.33) & (high[:, 2] < 5.1))
    assert np.count_nonzero(bars) == 138, 'Expected six vertical bars and two crossbars'
    assert np.count_nonzero(wall) == 12, 'Expected the closed collision box around this gate'
    return np.flatnonzero(bars | wall), np.flatnonzero(bars), np.flatnonzero(wall)


def edit_group(raw):
    outer = chunks(raw)
    header = outer['MOGP'][:68]
    assert struct.unpack_from('<I', header, 56)[0] == GROUP_ID
    parts = chunks(outer['MOGP'], 68)
    vertices = np.frombuffer(parts['MOVT'], dtype='<f4').reshape(-1, 3)
    faces = np.frombuffer(parts['MOVI'], dtype='<u2').reshape(-1, 3)
    materials = np.frombuffer(parts['MOPY'], dtype='u1').reshape(-1, 2)
    removed, bars, wall = selected_faces(vertices, faces, materials)
    keep = np.ones(len(faces), dtype=bool)
    keep[removed] = False
    prefix = np.r_[0, np.cumsum(~keep)]
    after = dict(parts)
    after['MOVI'], after['MOPY'] = faces[keep].tobytes(), materials[keep].tobytes()
    batches = bytearray(parts['MOBA'])
    batch_proof = []
    for offset in range(0, len(batches), 24):
        start, count = struct.unpack_from('<IH', batches, offset + 12)
        assert start % 3 == count % 3 == 0
        first, last = start // 3, (start + count) // 3
        cut = int(prefix[last] - prefix[first])
        new_start, new_count = start - 3 * int(prefix[first]), count - 3 * cut
        assert new_count > 0, 'A removed whole batch would require changing the group batch counts'
        struct.pack_into('<IH', batches, offset + 12, new_start, new_count)
        expected = faces[first:last][keep[first:last]].tobytes()
        assert expected == after['MOVI'][new_start * 2:(new_start + new_count) * 2]
        batch_proof.append(dict(batch=offset // 24, removed_render_faces=cut))
    assert sum(b['removed_render_faces'] for b in batch_proof) == 138
    after['MOBA'] = bytes(batches)
    refs = np.frombuffer(parts['MOBR'], dtype='<u2')
    assert int(refs.max()) < len(faces)
    kept = keep[refs]
    ref_prefix = np.r_[0, np.cumsum(~kept)]
    after['MOBR'] = (refs[kept] - prefix[refs[kept]]).astype('<u2').tobytes()
    nodes = bytearray(parts['MOBN'])
    for offset in range(0, len(nodes), 16):
        count, start = struct.unpack_from('<HI', nodes, offset + 6)
        assert start + count <= len(refs)
        cut = int(ref_prefix[start + count] - ref_prefix[start])
        struct.pack_into('<HI', nodes, offset + 6, count - cut, start - int(ref_prefix[start]))
    after['MOBN'] = bytes(nodes)
    output = dict(outer)
    output['MOGP'] = header + encode(after)
    candidate = encode(output)
    checked = chunks(chunks(candidate)['MOGP'], 68)
    changed = {'MOVI', 'MOPY', 'MOBA', 'MOBR', 'MOBN'}
    assert list(checked) == list(parts)
    assert all(checked[k] == value for k, value in parts.items() if k not in changed)
    assert chunks(candidate)['MOGP'][:68] == header
    return candidate, vertices[faces[removed]], dict(removed_faces=removed.tolist(),
        visible_gate_faces=bars.tolist(), collision_box_faces=wall.tolist(), batches=batch_proof,
        non_gate_render_triangles_exact=True, vertices_normals_uv_colors_liquids_doodads_exact=True)


def client_assets(root, previous):
    old_plan = load(previous / 'Reports/Installed.json')
    result, triangle_keys = {}, None
    for label in ('chromie', 'client'):
        with ExitStack() as stack:
            archives = [(p, stack.enter_context(Archive(p))) for p in sorted(
                (CLIENTS[label] / 'Data').glob('*.mpq'), key=shared.priority, reverse=True)]

            def read(member):
                for path, archive in archives:
                    if archive.has(member):
                        return path, archive.read(member)
                raise FileNotFoundError(member)

            root_source, root_raw = read(BASE + '.wmo')
            parts = chunks(root_raw)
            targets = []
            for i in range(len(parts['MOGI']) // 32):
                member = BASE + f'_{i:03}.wmo'
                source, raw = read(member)
                if struct.unpack_from('<I', chunks(raw)['MOGP'], 56)[0] != GROUP_ID:
                    continue
                candidate, triangles, proof = edit_group(raw)
                keys = {tuple(sorted(map(tuple, triangle))) for triangle in triangles}
                if triangle_keys is None:
                    triangle_keys = keys
                else:
                    assert keys == triangle_keys
                for folder, data in (('Inputs', raw), ('Payload', candidate)):
                    path = root / folder / 'Client' / label / member
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                targets.append(dict(member=member, source=str(source), before=sha(raw), after=sha(candidate),
                    group_id=GROUP_ID, **proof))
            assert len(targets) == 1
            prior = next(a for a in old_plan['archives'] if a['key'] == label)
            assert len(prior['entries']) == 1 and prior['entries'][0]['before'] is None
            old = prior['entries'][0]
            with Archive(Path(prior['target'])) as archive:
                assert sha(archive.read(old['member'])) == old['after'], 'Earlier wrong override drift'
            result[label] = dict(root_source=str(root_source), root_sha256=sha(root_raw), groups=targets,
                remove_wrong_override=dict(member=old['member'], before=old['after'], after=None))
    result['client_updates'] = dict(result['client'], matching_base='client')
    prior = next(a for a in old_plan['archives'] if a['key'] == 'client_updates')
    assert prior['entries'][0]['member'] == result['client']['remove_wrong_override']['member']
    with Archive(Path(prior['target'])) as archive:
        assert sha(archive.read(prior['entries'][0]['member'])) == prior['entries'][0]['after']
    for group in result['client']['groups']:
        target = root / 'Payload/Client/client_updates' / group['member']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / 'Payload/Client/client' / group['member'], target)
    save(root / 'Reports/Client_Changes.json', result)
    return triangle_keys


def server_assets(root, previous, selected_keys):
    old = load(previous / 'Reports/Collision_Changes.json')
    path = DATA / 'vmaps/Stormwind.wmo.vmo'
    current = path.read_bytes()
    assert sha(current) == old['after'], 'Preserve any newer server city edits'
    original = (previous / 'Inputs/Server/vmaps/Stormwind.wmo.vmo').read_bytes()
    assert sha(original) == old['before']
    root_id, groups = shared._model(original, 'original city before the wrong edit')
    group = next(g for g in groups if g.group_id == GROUP_ID)
    removed = [i for i, tri in enumerate(group.vertices[group.triangles])
        if tuple(sorted(map(tuple, tri))) in selected_keys]
    assert len(removed) == 150
    keep = np.ones(len(group.triangles), dtype=bool)
    keep[removed] = False
    vertices, faces = group.vertices.astype('<f4'), group.triangles[keep].astype('<u2')
    assert int(faces.max()) < len(vertices) < 65536
    bounds = np.concatenate(group.bounds).astype('<f4').tobytes()
    raw_group = (struct.pack('<II', group.mogp_flags, GROUP_ID) + bounds + struct.pack('<I', 0)
        + b'GRP ' + struct.pack('<II', 4, 0)
        + b'INDX' + struct.pack('<II', 4 + faces.nbytes, faces.size) + faces.tobytes()
        + b'VERT' + struct.pack('<II', 4 + vertices.nbytes, len(vertices)) + vertices.tobytes())
    name = b'StormwindVaultOpening.wmo'
    stage, output = root / 'Assembler/Input', root / 'Assembler/Output'
    stage.mkdir(parents=True, exist_ok=True)
    (stage / name.decode()).write_bytes(b'VMAP048\0' + struct.pack('<III', len(vertices), 1, root_id) + raw_group)
    spawn = struct.pack('<IHI7f', 4, 0, 1, 0, 0, 0, 0, 0, 0, 1) + bounds + struct.pack('<I', len(name)) + name
    (stage / 'dir_bin').write_bytes(struct.pack('<III', 0, 0, 0) + spawn)
    (stage / 'temp_gameobject_models').write_bytes(b'VMAP048\0')
    with (root / 'Reports/Assembler.log').open('w', encoding='utf-8') as log:
        p = subprocess.run([str(BIN / 'vmap4_assembler.exe'), str(stage), str(output)],
            stdout=log, stderr=subprocess.STDOUT)
    assert p.returncode == 0
    rebuilt = (output / (name.decode() + '.vmo')).read_bytes()
    _, built = shared._model(rebuilt, 'rebuilt group')
    assert np.array_equal(built[0].vertices, vertices)
    assert np.array_equal(built[0].triangles, group.triangles[keep])
    _, spans, tail = shared.model_spans(original)
    _, new_spans, _ = shared.model_spans(rebuilt)
    a, b = next(s for s in spans if s['gid'] == GROUP_ID), new_spans[0]
    candidate = original[:a['trim']] + rebuilt[b['trim']:b['liquid']] + original[a['liquid']:]
    _, checked = shared._model(candidate, 'corrected city')
    _, checked_spans, checked_tail = shared.model_spans(candidate)
    assert len(checked) == len(groups) == 284 and candidate[checked_tail:] == original[tail:]
    for before, after in zip(spans, checked_spans):
        assert before['gid'] == after['gid']
        if before['gid'] != GROUP_ID:
            assert original[before['start']:before['end']] == candidate[after['start']:after['end']]
        else:
            assert original[before['liquid']:before['end']] == candidate[after['liquid']:after['end']]
    for folder, raw in (('Inputs', current), ('Baseline', original), ('Payload', candidate)):
        target = root / folder / 'Server/vmaps' / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    tile_proof = []
    for entry in old['tiles']:
        name = entry['name']
        current = (DATA / 'vmaps' / name).read_bytes()
        original = (previous / 'Inputs/Server/vmaps' / name).read_bytes()
        assert sha(current) == entry['after'] and sha(original) == entry['before']
        for folder, raw in (('Inputs', current), ('Baseline', original), ('Payload', original)):
            (root / folder / 'Server/vmaps' / name).write_bytes(raw)
        tile_proof.append(dict(name=name, before=sha(current), after=sha(original),
            original_static_gate_11892_restored=True))
    target = root / 'Baseline/Server/mmaps/0004830.mmtile'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(previous / 'Inputs/Server/mmaps/0004830.mmtile', target)
    save(root / 'Reports/Collision_Changes.json', dict(model=path.name, before=old['after'], after=sha(candidate),
        baseline_before_wrong_edit=old['before'], removed_faces=removed, group_id=GROUP_ID,
        other_283_original_group_bytes_exact=True, wrong_group_25476_restored=True,
        liquids_and_global_bih_exact=True, tiles=tile_proof))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('previous', type=Path)
    parser.add_argument('--navigation-only', action='store_true')
    args = parser.parse_args()
    root, previous = args.root.resolve(), args.previous.resolve()
    if args.navigation_only:
        assert (root / 'Reports/Collision_Changes.json').exists()
        shared.navigation(root)
        return
    assert not (root / 'Reports/Collision_Changes.json').exists()
    (root / 'Reports').mkdir(parents=True, exist_ok=True)
    keys = client_assets(root, previous)
    server_assets(root, previous, keys)
    save(root / 'Reports/Correction_Context.json', dict(previous=str(previous),
        confirmed_character='Lina', confirmed_position=[-8677.61, 639.282, 96.428],
        user_confirmed_same_entrance=True, previous_wrong_position=[-8639.38, 935.41, 85.77]))
    print('Prepared the pictured bars and collision removal; earlier entrance restored in all candidates.', flush=True)
    shared.navigation(root)


if __name__ == '__main__':
    main()
