"""Scoped Legion artifact palette, emitter-alpha and PHYS authoring; no live file writes."""
import struct

PALETTE_IDS = (1847, 1848, 1849, 1850, 1871, 1872, 1873, 1874)
SHIELD = {155625: 1850, 155626: 1849, 155627: 1848, 155628: 1847,
          157900: 1847, 157901: 1848, 157902: 1849, 157903: 1850}
AXE = {155754: 1872, 155755: 1873, 155756: 1871, 155757: 1874,
       158089: 1871, 158090: 1872, 158091: 1873, 158092: 1874}
MODELS = {'shield': 'shield_wxl_legionbreaker_fx.mdx', 'axe': 'axe_wxl_dragonslayer_fx.mdx'}


def chunks(raw, reverse=False):
    result, at = [], 0
    while at < len(raw):
        if at + 8 > len(raw):
            raise ValueError('Truncated chunk header')
        tag, size = struct.unpack_from('<4sI', raw, at)
        if at + 8 + size > len(raw):
            raise ValueError('Truncated chunk body')
        result.append((tag[::-1] if reverse else tag, at + 8, size))
        at += 8 + size
    return result


def reduce_emitters(raw, factor=.5):
    """Retain the retail MD21 image; append private alpha leaves for each emitter."""
    if not 0 < factor < 1:
        raise ValueError('Expected a reduced positive opacity')
    parts = chunks(raw)
    if not parts or parts[0][0] != b'MD21':
        raise ValueError('Expected a chunked Legion model')
    _, start, size = parts[0]
    original = raw[start:start + size]
    body = bytearray(original)
    if body[:4] != b'MD20' or len(body) < 0x130:
        raise ValueError('Invalid MD21 model header')
    count, offset = struct.unpack_from('<2I', body, 0x128)
    if not count or offset < 0x130 or offset + count * 0x1EC > len(body):
        raise ValueError('Invalid Legion emitter span')
    allowed, edits = set(), []
    for index in range(count):
        emitter = offset + index * 0x1EC
        at = emitter + 0x114
        blend = original[emitter + 0x28]
        if blend == 7:
            # The particle enum differs from the material enum. Paired native emitters use 4
            # (SRC_ALPHA, ONE), preserving the fade; WXL's generic 7->3 path alpha-tests it.
            body[emitter + 0x28] = 4
            allowed.add(emitter + 0x28)
        nt, ot, nv, ov = struct.unpack_from('<4I', original, at)
        if not nv or ot + nt * 2 > size or ov + nv * 2 > size:
            raise ValueError('Invalid emitter alpha keys')
        values = struct.unpack_from('<' + 'H' * nv, original, ov)
        if any(value > 32767 for value in values):
            raise ValueError('Unexpected non-normalized alpha')
        if len(body) & 1:
            body.append(0)
        private = len(body)
        after = tuple(round(value * factor) for value in values)
        body.extend(struct.pack('<' + 'H' * nv, *after))
        struct.pack_into('<I', body, at + 12, private)
        allowed.update(range(at + 12, at + 16))
        edits.append(dict(emitter=index, before=values, after=after, private_offset=private,
                          blend_before=blend, blend_after=body[emitter + 0x28]))
    changed = {i for i in range(size) if original[i] != body[i]}
    assert changed <= allowed
    output = b'MD21' + struct.pack('<I', len(body)) + body + raw[start + size:]
    assert chunks(output)[1:] == [(tag, at + len(body) - size, n) for tag, at, n in parts[1:]]
    return bytes(output), dict(factor=factor, emitters=count, edits=edits,
        original_body_changed_bytes=len(changed), only_alpha_pointers_and_blend7_to4_changed=True,
        geometry_bones_uv_timestamps_colors_textures_other_chunks_preserved=True)


def tune_axe(raw):
    """Firm attachment, rigid linear joints and critically damped angular motion for this axe."""
    output = bytearray(raw)
    allowed, edits = set(), []

    def write(at, value, label):
        before = struct.unpack_from('<f', raw, at)[0]
        struct.pack_into('<f', output, at, value)
        allowed.update(range(at, at + 4))
        edits.append(dict(field=label, offset=at, before=before, after=value))

    tags = {tag: (at, n) for tag, at, n in chunks(raw, reverse=True)}
    for tag, stride in ((b'BDY4', 48), (b'WLJ2', 112), (b'SHP2', 32)):
        at, size = tags[tag]
        if not size or size % stride:
            raise ValueError('Unexpected axe physics layout')
        for index in range(size // stride):
            record = at + index * stride
            if tag == b'BDY4':
                kind = struct.unpack_from('<H', raw, record)[0]
                if kind == 0:
                    write(record + 40, 1., f'body{index}.attachment_carry')
                elif kind == 1:
                    write(record + 32, 2., f'body{index}.linear_damping')
                    write(record + 36, 3., f'body{index}.angular_damping')
            elif tag == b'WLJ2':
                write(record + 100, 0., f'joint{index}.rigid_linear_constraint')
                write(record + 104, 1., f'joint{index}.critical_angular_damping')
                write(record + 108, 1., f'joint{index}.linear_damping')
            else:
                write(record + 12, 0., f'shape{index}.collision_restitution')
    assert {i for i in range(len(raw)) if raw[i] != output[i]} <= allowed
    return bytes(output), dict(edits=edits, geometry_mass_frames_gravity_angular_frequency_preserved=True)


def append_palettes(table, retail):
    added = []
    for identity in PALETTE_IDS:
        source = retail[identity]
        row = dict(ID=identity)
        for native, original in (('Start', 'Start'), ('Mid', 'MID'), ('End', 'End')):
            for i in range(3):
                row[f'{native}[{i}]'] = int(source[f'{original}_{i + 1}'])
        if identity in table.rows:
            if table.rows[identity] != row:
                raise ValueError('Preserve conflicting existing particle palette ' + str(identity))
        else:
            table.put(row)
            added.append(identity)
    table.verify_preserved()
    return added


def patch_displays(table):
    """Only model-name and palette fields change; all other record words stay byte-exact."""
    positions, at = {}, 0
    for name, _, fmt in table.fields:
        positions[name] = (at, fmt)
        at += struct.calcsize('<' + fmt)
    changed = []
    for family, mapping in (('shield', SHIELD), ('axe', AXE)):
        for identity, palette in mapping.items():
            row = table.rows[identity]
            alias = MODELS[family]
            if row['ModelName[0]'] == alias and row['ParticleColorID'] == palette:
                continue
            expected = ('shield_1h_artifactmagnar_d_06.mdx' if family == 'shield'
                        else 'axe_1h_artifactvigfus_d_06.mdx')
            if row['ModelName[0]'].lower() not in (expected, alias):
                raise ValueError('Preserve unexpected display owner ' + str(identity))
            raw = bytearray(table.records[identity])
            string = alias.encode() + b'\0'
            offset = table.strings.find(string)
            if offset < 0:
                offset = len(table.strings)
                table.strings.extend(string)
            for field, value in (('ModelName[0]', offset), ('ParticleColorID', palette)):
                position, fmt = positions[field]
                struct.pack_into('<' + fmt, raw, position, value)
            allowed = {i for field in ('ModelName[0]', 'ParticleColorID')
                       for i in range(positions[field][0], positions[field][0] + 4)}
            assert {i for i, (a, b) in enumerate(zip(table.records[identity], raw)) if a != b} <= allowed
            table.records[identity] = bytes(raw)
            table.rows[identity] = dict(row, **{'ModelName[0]': alias, 'ParticleColorID': palette})
            changed.append(identity)
    assert all(table.records[i] == raw for i, raw in table.original_records.items() if i not in SHIELD and i not in AXE)
    return changed
