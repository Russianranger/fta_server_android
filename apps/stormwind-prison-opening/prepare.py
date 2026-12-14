"""Remove the canal prison gate from each installed native Stormwind variant."""
from contextlib import ExitStack
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / 'apps/world-discoveries'), str(REPO / 'apps/world-inspector')]
from common import Archive, CLIENTS, SERVERS, digest, save
from world_inspector.geometry import Geometry, _Reader, _bih, _model, _spawn, VMAP_MAGIC
from world_inspector.navigation import Navigation, _read_tile

BASE = r'World\wmo\Azeroth\Buildings\Stormwind\Stormwind'
GROUP_ID = 25476
SPAWN_ID = 11892
CITY_ID = 8428
DATA = SERVERS['dinklepack'] / 'Data'
BIN = Path(r'C:\AzerothCore\Burning_Legacy_Bins\bin\Release')
TILE = '0004830.mmtile'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def chunks(raw, offset=0):
    result = {}
    while offset < len(raw):
        tag = raw[offset:offset + 4][::-1].decode('ascii')
        size, = struct.unpack_from('<I', raw, offset + 4)
        assert offset + 8 + size <= len(raw) and tag not in result
        result[tag] = raw[offset + 8:offset + 8 + size]
        offset += 8 + size
    assert offset == len(raw)
    return result


def encode(parts):
    return b''.join(tag[::-1].encode('ascii') + struct.pack('<I', len(raw)) + raw
                    for tag, raw in parts.items())


def priority(path):
    base = {'common.mpq': 0, 'common-2.mpq': 1, 'expansion.mpq': 2, 'lichking.mpq': 3,
            'patch.mpq': 4, 'patch-2.mpq': 5, 'patch-3.mpq': 6}
    return base.get(path.name.lower(), 7), path.name.lower()


def parse_tile(raw, name, total):
    reader = _Reader(raw, name)
    reader.expect(VMAP_MAGIC)
    count, = reader.unpack('<I')
    rows = []
    for _ in range(count):
        start = reader.offset
        spawn = _spawn(reader, name)
        index, = reader.unpack('<I')
        assert index < total
        rows.append((spawn, index, raw[start:reader.offset]))
    reader.finish()
    return rows


def cap_faces(vertices, faces):
    tri = vertices[faces]
    return np.flatnonzero((np.max(abs(tri[:, :, 0] + 474.1197814941406), axis=1) < .00001)
        & (np.min(tri[:, :, 1], axis=1) > -134) & (np.max(tri[:, :, 1], axis=1) < -122)
        & (np.min(tri[:, :, 2], axis=1) > -16.3) & (np.max(tri[:, :, 2], axis=1) < -10))


def edit_group(raw, doodad):
    outer = chunks(raw)
    group = outer['MOGP']
    assert struct.unpack_from('<I', group, 56)[0] == GROUP_ID
    parts = chunks(group, 68)
    vertices = np.frombuffer(parts['MOVT'], dtype='<f4').reshape(-1, 3)
    faces = np.frombuffer(parts['MOVI'], dtype='<u2').reshape(-1, 3)
    materials = np.frombuffer(parts['MOPY'], dtype='u1').reshape(-1, 2)
    removed = cap_faces(vertices, faces)
    assert len(removed) in (0, 14)
    assert all(tuple(materials[i]) == (72, 255) for i in removed)
    refs = list(struct.unpack('<' + str(len(parts['MODR']) // 2) + 'H', parts['MODR']))
    assert refs.count(doodad) == 1
    after = dict(parts)
    after['MODR'] = struct.pack('<' + str(len(refs) - 1) + 'H', *[r for r in refs if r != doodad])
    changed = {'MODR'}
    if len(removed):
        keep = np.ones(len(faces), dtype=bool)
        keep[removed] = False
        prefix = np.r_[0, np.cumsum(~keep)]
        after['MOVI'], after['MOPY'] = faces[keep].tobytes(), materials[keep].tobytes()
        batches = bytearray(parts['MOBA'])
        for offset in range(0, len(batches), 24):
            start, count = struct.unpack_from('<IH', batches, offset + 12)
            assert start % 3 == count % 3 == 0
            assert not any(start // 3 <= i < (start + count) // 3 for i in removed)
            new_start = start - 3 * int(prefix[start // 3])
            struct.pack_into('<I', batches, offset + 12, new_start)
            assert parts['MOVI'][start * 2:(start + count) * 2] == (
                after['MOVI'][new_start * 2:(new_start + count) * 2])
        after['MOBA'] = bytes(batches)
        bsp = np.frombuffer(parts['MOBR'], dtype='<u2')
        assert int(bsp.max()) < len(faces)
        kept = keep[bsp]
        ref_prefix = np.r_[0, np.cumsum(~kept)]
        after['MOBR'] = (bsp[kept] - prefix[bsp[kept]]).astype('<u2').tobytes()
        nodes = bytearray(parts['MOBN'])
        for offset in range(0, len(nodes), 16):
            count, start = struct.unpack_from('<HI', nodes, offset + 6)
            assert start + count <= len(bsp)
            cut = int(ref_prefix[start + count] - ref_prefix[start])
            struct.pack_into('<HI', nodes, offset + 6, count - cut, start - int(ref_prefix[start]))
        after['MOBN'] = bytes(nodes)
        changed.update(('MOVI', 'MOPY', 'MOBA', 'MOBR', 'MOBN'))
    output = dict(outer)
    output['MOGP'] = group[:68] + encode(after)
    result = encode(output)
    decoded = chunks(chunks(result)['MOGP'], 68)
    assert list(decoded) == list(parts)
    assert all(decoded[k] == v for k, v in parts.items() if k not in changed)
    assert len(decoded['MODR']) == len(parts['MODR']) - 2
    assert doodad not in struct.unpack('<' + str(len(decoded['MODR']) // 2) + 'H', decoded['MODR'])
    assert not len(cap_faces(vertices, np.frombuffer(decoded['MOVI'], dtype='<u2').reshape(-1, 3)))
    return result, removed.tolist()


def clients(root):
    report = {}
    for label in ('chromie', 'client'):
        with ExitStack() as stack:
            archives = [(p, stack.enter_context(Archive(p))) for p in sorted(
                (CLIENTS[label] / 'Data').glob('*.mpq'), key=priority, reverse=True)]

            def read(member):
                for path, archive in archives:
                    if archive.has(member):
                        return path, archive.read(member)
                raise FileNotFoundError(member)

            root_path, root_raw = read(BASE + '.wmo')
            parts = chunks(root_raw)
            matches = []
            for index in range(len(parts['MODD']) // 40):
                record = parts['MODD'][index * 40:(index + 1) * 40]
                name_offset = struct.unpack_from('<I', record)[0] & 0xFFFFFF
                name = parts['MODN'][name_offset:].split(b'\0')[0].decode('ascii')
                if name.lower().endswith(r'\genericwroughtgate01.mdx'):
                    assert np.allclose(struct.unpack_from('<3f', record, 4),
                        (-475.30706787109375, -128.0696563720703, -16.187707901000977), atol=1e-6, rtol=0)
                    matches.append(index)
            assert len(matches) == 1
            doodad = matches[0]
            edited = []
            for index in range(len(parts['MOGI']) // 32):
                member = BASE + f'_{index:03}.wmo'
                source, raw = read(member)
                group = chunks(raw)['MOGP']
                nested = chunks(group, 68)
                references = struct.unpack('<' + str(len(nested.get('MODR', b'')) // 2) + 'H',
                    nested.get('MODR', b''))
                if doodad not in references:
                    continue
                output, removed = edit_group(raw, doodad)
                for folder, data in (('Inputs', raw), ('Payload', output)):
                    path = root / folder / 'Client' / label / member
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                edited.append(dict(member=member, source=str(source), before=sha(raw), after=sha(output),
                    doodad=doodad, removed_collision_faces=removed, render_batches_exact=True,
                    vertices_normals_uv_colors_exact=True, native_chunk_order_exact=True))
            assert len(edited) == 1
            report[label] = dict(root_source=str(root_path), root_sha256=sha(root_raw), groups=edited)
    # This update overlays the matching full From the Ashes client; it has no base city WMO.
    report['client_updates'] = dict(report['client'], matching_base='client')
    for group in report['client']['groups']:
        source = root / 'Payload/Client/client' / group['member']
        target = root / 'Payload/Client/client_updates' / group['member']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    save(root / 'Reports/Client_Changes.json', report)


def model_spans(raw):
    r = _Reader(raw, 'native city model')
    r.expect(VMAP_MAGIC + b'WMOD')
    size, root_id = r.unpack('<II')
    assert size == 8
    r.expect(b'GMOD')
    count, = r.unpack('<I')
    spans = []
    for _ in range(count):
        start = r.offset
        r.take(24)
        _, gid = r.unpack('<II')
        r.expect(b'VERT')
        size, nv = r.unpack('<II')
        assert size == 4 + nv * 12
        r.take(nv * 12)
        trim = liquid = r.offset
        if nv:
            r.expect(b'TRIM')
            size, nt = r.unpack('<II')
            assert size == 4 + nt * 12
            r.take(nt * 12)
            r.expect(b'MBIH')
            assert _bih(r) == nt
            liquid = r.offset
            r.expect(b'LIQU')
            size, = r.unpack('<I')
            r.take(size)
        spans.append(dict(gid=gid, start=start, trim=trim, liquid=liquid, end=r.offset))
    tail = r.offset
    r.expect(b'GBIH')
    assert _bih(r) == count
    r.finish()
    return root_id, spans, tail


def collision(root):
    source = DATA / 'vmaps/Stormwind.wmo.vmo'
    raw = source.read_bytes()
    root_id, groups = _model(raw, source.name)
    selected = next(g for g in groups if g.group_id == GROUP_ID)
    removed = cap_faces(selected.vertices, selected.triangles)
    assert len(removed) == 14
    keep = np.ones(len(selected.triangles), dtype=bool)
    keep[removed] = False
    vertices = selected.vertices.astype('<f4')
    faces = selected.triangles[keep].astype('<u2')
    assert int(faces.max()) < len(vertices) < 65536
    bounds = np.concatenate(selected.bounds).astype('<f4').tobytes()
    native_group = (struct.pack('<II', selected.mogp_flags, GROUP_ID) + bounds + struct.pack('<I', 0)
        + b'GRP ' + struct.pack('<II', 4, 0)
        + b'INDX' + struct.pack('<II', 4 + faces.nbytes, faces.size) + faces.tobytes()
        + b'VERT' + struct.pack('<II', 4 + vertices.nbytes, len(vertices)) + vertices.tobytes())
    name = b'StormwindPrisonOpening.wmo'
    stage, output = root / 'Assembler/Input', root / 'Assembler/Output'
    stage.mkdir(parents=True, exist_ok=True)
    (stage / name.decode()).write_bytes(
        b'VMAP048\0' + struct.pack('<III', len(vertices), 1, root_id) + native_group)
    spawn = struct.pack('<IHI7f', 4, 0, 1, 0, 0, 0, 0, 0, 0, 1) + bounds + struct.pack('<I', len(name)) + name
    (stage / 'dir_bin').write_bytes(struct.pack('<III', 0, 0, 0) + spawn)
    (stage / 'temp_gameobject_models').write_bytes(b'VMAP048\0')
    with (root / 'Reports/Assembler.log').open('w', encoding='utf-8') as log:
        result = subprocess.run([str(BIN / 'vmap4_assembler.exe'), str(stage), str(output)],
            stdout=log, stderr=subprocess.STDOUT)
    assert result.returncode == 0
    rebuilt = (output / (name.decode() + '.vmo')).read_bytes()
    _, built_groups = _model(rebuilt, 'rebuilt collision')
    assert len(built_groups) == 1
    assert np.array_equal(built_groups[0].vertices, selected.vertices)
    assert np.array_equal(built_groups[0].triangles, selected.triangles[keep])
    _, spans, tail = model_spans(raw)
    _, new_spans, _ = model_spans(rebuilt)
    old = next(s for s in spans if s['gid'] == GROUP_ID)
    new = new_spans[0]
    # Preserve original bounds, vertices and liquid bytes, replacing only triangles and their native BIH.
    candidate = raw[:old['trim']] + rebuilt[new['trim']:new['liquid']] + raw[old['liquid']:]
    _, checked = _model(candidate, 'candidate Stormwind')
    _, checked_spans, checked_tail = model_spans(candidate)
    assert len(checked) == len(groups) == 284
    assert candidate[checked_tail:] == raw[tail:]
    for prior, after in zip(spans, checked_spans):
        assert prior['gid'] == after['gid']
        if prior['gid'] != GROUP_ID:
            assert raw[prior['start']:prior['end']] == candidate[after['start']:after['end']]
        else:
            assert raw[prior['liquid']:prior['end']] == candidate[after['liquid']:after['end']]
    native = root / 'Inputs/Server/vmaps'
    target = root / 'Payload/Server/vmaps'
    native.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    (native / source.name).write_bytes(raw)
    (target / source.name).write_bytes(candidate)
    tree_path = DATA / 'vmaps/000.vmtree'
    _, total, _ = Geometry._tree(tree_path.read_bytes(), tree_path.name)
    tiles = []
    needle = struct.pack('<I', SPAWN_ID)
    for path in sorted((DATA / 'vmaps').glob('000_*.vmtile')):
        original = path.read_bytes()
        if needle not in original:
            continue
        rows = parse_tile(original, path.name, total)
        matched = [s for s, _, _ in rows if s.spawn_id == SPAWN_ID]
        if not matched:
            continue
        assert len(matched) == 1 and matched[0].name.lower() == 'genericwroughtgate01.m2'
        assert abs(matched[0].scale - 2.2093749046325684) < 1e-7
        kept = [data for s, _, data in rows if s.spawn_id != SPAWN_ID]
        result = original[:8] + struct.pack('<I', len(kept)) + b''.join(kept)
        assert [data for _, _, data in parse_tile(result, path.name, total)] == kept
        (native / path.name).write_bytes(original)
        (target / path.name).write_bytes(result)
        tiles.append(dict(name=path.name, before=sha(original), after=sha(result),
            removed_static_spawn=SPAWN_ID, unrelated_records_exact=True))
    assert tiles
    save(root / 'Reports/Collision_Changes.json', dict(model=source.name, before=sha(raw), after=sha(candidate),
        removed_faces=removed.tolist(), modified_group=GROUP_ID, other_283_groups_exact=True,
        group_liquid_and_global_bih_exact=True, native_assembler_exit_code=0, tiles=tiles))


def navigation(root):
    stage = root / 'NavigationData'
    for folder in ('maps', 'vmaps', 'mmaps'):
        (stage / folder).mkdir(parents=True, exist_ok=True)
    for pattern, folder in (('000*.map', 'maps'), ('000_*.vmtile', 'vmaps')):
        for source in (DATA / folder).glob(pattern):
            shutil.copy2(source, stage / folder / source.name)
    shutil.copy2(DATA / 'vmaps/000.vmtree', stage / 'vmaps/000.vmtree')
    # Resolve model dependencies from the effective staged placements, including restored doodads.
    for source in (root / 'Payload/Server/vmaps').glob('*.vmtile'):
        shutil.copy2(source, stage / 'vmaps' / source.name)
    _, total, _ = Geometry._tree((DATA / 'vmaps/000.vmtree').read_bytes(), '000.vmtree')
    models = set()
    for y in range(29, 32):
        for x in range(47, 50):
            source = stage / 'vmaps' / f'000_{y:02}_{x:02}.vmtile'
            if source.exists():
                models.update(s.name + '.vmo' for s, _, _ in parse_tile(source.read_bytes(), source.name, total))
    for name in sorted(models):
        shutil.copy2(DATA / 'vmaps' / name, stage / 'vmaps' / name)
    for source in (root / 'Payload/Server/vmaps').iterdir():
        shutil.copy2(source, stage / 'vmaps' / source.name)
    native_parameters = (DATA / 'mmaps/000.mmap').read_bytes()
    original = (DATA / 'mmaps' / TILE).read_bytes()
    assert struct.unpack_from('<III', original) == (0x4D4D4150, 7, 20)
    # The installed city tile predates the current 1.0 simplification default. Reuse its recorded
    # value (1.5), rather than increasing mesh density until the native 16-bit vertex limit fails.
    native_simplification, = struct.unpack_from('<f', original, 52)
    config = (BIN / 'mmaps-config.yaml').read_text(encoding='utf-8')
    import re
    config, count = re.subn(r'(?m)^  dataDir:.*$', '  dataDir: "' + stage.as_posix() + '/"', config)
    assert count == 1
    config, count = re.subn(r'(?m)^    maxSimplificationError:.*$',
        '    maxSimplificationError: ' + str(native_simplification), config)
    assert count == 1
    config_path = root / 'mmaps-staged.yaml'
    config_path.write_text(config, encoding='utf-8', newline='\n')
    old = root / 'Inputs/Server/mmaps'
    old.mkdir(parents=True, exist_ok=True)
    (old / TILE).write_bytes(original)
    args = [str(BIN / 'mmaps_generator.exe'), '0', '--tile', '30,48', '--threads', '1', '--force',
        '--silent', '--config', str(config_path)]
    print('Generating one prison entrance navigation tile with', len(models), 'native model inputs.', flush=True)
    with (root / 'Reports/Navigation_Generator.log').open('w', encoding='utf-8') as log:
        result = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, cwd=root)
    assert result.returncode == 0
    assert (stage / 'mmaps/000.mmap').read_bytes() == native_parameters
    candidate = (stage / 'mmaps' / TILE).read_bytes()
    before, after = _read_tile(old / TILE, (48, 30)), _read_tile(stage / 'mmaps' / TILE, (48, 30))
    assert before.detour_grid == after.detour_grid
    assert original[:12] == candidate[:12] and original[16:56] == candidate[16:56]
    for key in ('walkable_height', 'walkable_radius', 'walkable_climb', 'uses_liquids'):
        assert before.source[key] == after.source[key]
    target = root / 'Payload/Server/mmaps' / TILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(candidate)
    save(root / 'Reports/Navigation_Changes.json', dict(tile=TILE, command=args, exit_code=0,
        before=sha(original), after=sha(candidate), agent_and_continent_parameters_exact=True,
        native_max_simplification_error=native_simplification,
        before_polygons=len(before.polygons), after_polygons=len(after.polygons)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--navigation-only', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    if args.navigation_only:
        assert (root / 'Reports/Collision_Changes.json').exists()
        navigation(root)
        return
    assert not (root / 'Reports/Collision_Changes.json').exists(), 'Use a fresh artifact root'
    (root / 'Reports').mkdir(parents=True, exist_ok=True)
    clients(root)
    print('Prepared native client variants without replacing their roots or other groups.', flush=True)
    collision(root)
    print('Prepared the invisible wall removal and all static gate-placement tiles.', flush=True)
    navigation(root)


if __name__ == '__main__':
    main()
