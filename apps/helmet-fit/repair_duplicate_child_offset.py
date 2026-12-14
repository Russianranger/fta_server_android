"""Remove a verified, duplicated race translation from selected child bones.

This repair is opt-in and hash-bound by the invoking recipe. Every selected
translation and its root ancestor must contain the same constant offset. Native
timestamps, interpolation, global sequence, pivots, rotations, weights, geometry
and materials are preserved. Nonconstant animation is deliberately rejected.
"""
import struct

import numpy as np

from apply_root_affine import compose_track, digest


def constant_translation(raw, at, expected):
    interpolation, global_id, nt, ot, nk, ok = struct.unpack_from('<Hh4I', raw, at)
    assert interpolation in (0, 1) and nt == nk and nt > 0
    assert ot + nt * 8 <= len(raw) and ok + nk * 8 <= len(raw)
    keys = 0
    for i in range(nt):
        tc, to = struct.unpack_from('<II', raw, ot + i * 8)
        kc, ko = struct.unpack_from('<II', raw, ok + i * 8)
        assert tc == kc and kc > 0 and to + tc * 4 <= len(raw) and ko + kc * 12 <= len(raw)
        values = np.frombuffer(raw, '<f4', kc * 3, ko).reshape(-1, 3)
        assert np.array_equal(values, np.broadcast_to(expected, values.shape)), 'Nonconstant or different offset'
        keys += kc
    return dict(interpolation=interpolation, global_sequence=global_id, keys=keys)


def apply(raw, bone_indices, expected_offset):
    assert raw[:4] == b'MD20' and struct.unpack_from('<I', raw, 4)[0] == 264
    expected = np.asarray(expected_offset, dtype='<f4')
    assert expected.shape == (3,) and np.isfinite(expected).all() and expected.any()
    count, offset = struct.unpack_from('<II', raw, 44)
    sequences, sequence_at = struct.unpack_from('<II', raw, 28)
    assert 0 < count < 256 and 0 < sequences < 1000 and offset + count * 88 <= len(raw)
    assert bone_indices and len(set(bone_indices)) == len(bone_indices)
    data, allowed, repairs = bytearray(raw), set(), []
    for index in bone_indices:
        assert isinstance(index, int) and 0 <= index < count
        at = offset + index * 88
        parent = struct.unpack_from('<h', raw, at + 8)[0]
        assert 0 <= parent < count, 'Repair requires a child bone'
        ancestor, chain = parent, {index}
        while True:
            assert 0 <= ancestor < count and ancestor not in chain
            chain.add(ancestor)
            next_parent = struct.unpack_from('<h', raw, offset + ancestor * 88 + 8)[0]
            if next_parent < 0:
                break
            ancestor = next_parent
        assert not (chain - {index}).intersection(bone_indices), 'Nested duplicate repairs need separate proof'
        constant_translation(raw, offset + ancestor * 88 + 16, expected)
        proof = constant_translation(raw, at + 16, expected)
        tracks = struct.unpack_from('<I', raw, at + 20)[0]
        assert proof['global_sequence'] >= 0 or tracks == sequences, 'Partial sequence repair needs separate proof'
        compose_track(raw, data, at + 16, sequences, 1., -expected.astype(float), [0., 0., 0.])
        allowed.update(range(at + 16, at + 36))
        repairs.append(dict(bone=index, parent=parent, root=ancestor, **proof))
    # Conservatively include both the previous and repaired animated envelope.
    delta = -expected.astype(float)
    for box in [160] + [sequence_at + i * 64 + 32 for i in range(sequences)]:
        low = np.asarray(struct.unpack_from('<3f', raw, box))
        high = np.asarray(struct.unpack_from('<3f', raw, box + 12))
        radius = struct.unpack_from('<f', raw, box + 24)[0]
        struct.pack_into('<7f', data, box, *np.minimum(low, low + delta),
                         *np.maximum(high, high + delta), radius + float(np.linalg.norm(delta)))
        allowed.update(range(box, box + 28))
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(raw, data)))
    return bytes(data), dict(repaired_children=repairs, removed_offset=expected.tolist(),
                             geometry_and_other_tracks_exact=True, repaired_source_sha256=digest(data))
