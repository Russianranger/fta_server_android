"""Compose a constant translation outside existing root animation, preserving child animation."""
import struct
import numpy as np


def translate(original, delta):
    assert original[:4] == b'MD20' and struct.unpack_from('<I', original, 4)[0] == 264
    data = bytearray(original)
    delta = np.asarray(delta, dtype=float)
    sequence_count, sequence_offset = struct.unpack_from('<II', data, 28)
    count, offset = struct.unpack_from('<II', data, 44)
    assert 0 < sequence_count < 1000 and 0 < count < 256
    allowed = set()
    roots = []
    for i in range(count):
        at = offset + i * 88
        if struct.unpack_from('<h', data, at + 8)[0] >= 0:
            continue
        interp, glob, nt, ot, nk, ok = struct.unpack_from('<Hh4I', data, at + 16)
        assert interp in (0,1), 'Spline tangents need a dedicated path'
        assert nt == nk and nt in (0, 1, sequence_count)
        tracks = []
        for j in range(nt):
            tc, to = struct.unpack_from('<II', data, ot + j * 8)
            kc, ko = struct.unpack_from('<II', data, ok + j * 8)
            assert tc == kc and to + tc * 4 <= len(original) and ko + kc * 12 <= len(original)
            stamps = original[to:to + tc * 4]
            values = np.frombuffer(original, '<f4', kc * 3, ko).reshape(-1, 3).copy()
            if not tc:
                stamps = struct.pack('<I', 0)
                values = np.zeros((1, 3))
            tracks.append((stamps, values + delta))
        # Nonglobal tracks select a descriptor by animation sequence. A converter
        # can leave only sequence zero populated; later sequences then use the
        # identity translation. Add the fit offset to those identity fallbacks,
        # rather than allowing the fit to disappear when the animation changes.
        if glob == -1 and 0 < nt < sequence_count:
            tracks.extend((struct.pack('<I', 0), delta.reshape(1, 3))
                          for _ in range(sequence_count - nt))
        if not nt:
            glob = -1
            interp = 0
            tracks = [(struct.pack('<I', 0), delta.reshape(1, 3)) for _ in range(sequence_count)]
        descriptors = len(data)
        data.extend(b'\0' * (16 * len(tracks)))
        keys = descriptors + 8 * len(tracks)
        for j, (stamps, values) in enumerate(tracks):
            stamp_offset = len(data)
            data.extend(stamps)
            value_offset = len(data)
            data.extend(values.astype('<f4').tobytes())
            struct.pack_into('<II', data, descriptors + j * 8, len(values), stamp_offset)
            struct.pack_into('<II', data, keys + j * 8, len(values), value_offset)
        struct.pack_into('<Hh4I', data, at + 16, interp, glob, len(tracks), descriptors, len(tracks), keys)
        struct.pack_into('<I', data, at + 4, struct.unpack_from('<I', data, at + 4)[0] | 0x200)
        allowed.update(range(at + 4, at + 8))
        allowed.update(range(at + 16, at + 36))
        roots.append(dict(bone=i, translation=delta.tolist(), rotation_and_scale_preserved=True))
    assert roots
    for box in [160] + [sequence_offset + i * 64 + 32 for i in range(sequence_count)]:
        low = np.array(struct.unpack_from('<3f', original, box))
        high = np.array(struct.unpack_from('<3f', original, box + 12))
        radius = struct.unpack_from('<f', original, box + 24)[0] + float(np.linalg.norm(delta))
        struct.pack_into('<7f', data, box, *np.minimum(low, low + delta), *np.maximum(high, high + delta), radius)
        allowed.update(range(box, box + 28))
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(original, data)))
    return bytes(data), roots
