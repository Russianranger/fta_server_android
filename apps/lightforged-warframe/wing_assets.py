"""Give airborne feathers fuller opacity without flattening their scrolling light pattern."""
from hashlib import sha256
from io import BytesIO
import struct

import numpy as np
from PIL import Image

SOURCE = "Spells/Custom/LightforgedWarframe/Textures/aaab7e140b5e.blp"
TARGET = "Spells/Custom/LightforgedWarframe/Textures/AirborneWingLight.blp"
FLOW_SOURCE = "Spells/Custom/LightforgedWarframe/Textures/daf60ecb8549.blp"
FLOW_TARGET = "Spells/Custom/LightforgedWarframe/Textures/AirborneWingFlow.blp"


def feather_alpha(alpha):
    """Fill the feather cores while retaining soft edges and exactly transparent gaps."""
    value = alpha.astype(float)
    fuller = np.rint(255.0 * (1.0 - (1.0 - value / 255.0) ** 4))
    return np.maximum(fuller, np.minimum(255, np.rint(value * 1.5))).astype(np.uint8)


def flow_texture(assets):
    """Keep every DXT5 colour block; let the first texture alone mask the feather shape."""
    original = (assets / FLOW_SOURCE).read_bytes()
    assert struct.unpack_from("<4sI4B", original) == (b"BLP2", 1, 2, 8, 7, 1)
    raw = bytearray(original)
    offsets, sizes = struct.unpack_from("<16I", raw, 20), struct.unpack_from("<16I", raw, 84)
    for offset, size in zip(offsets, sizes):
        if not offset:
            assert not size
            continue
        assert size % 16 == 0 and offset + size <= len(raw)
        for block in range(offset, offset + size, 16):
            # DXT5's alpha endpoints and indices occupy the first eight bytes of each block.
            raw[block:block + 8] = b"\xff\xff" + b"\0" * 6
    before, after = mips(original), mips(raw)
    assert len(before) == len(after)
    for a, b in zip(before, after):
        a, b = np.asarray(a), np.asarray(b)
        assert np.array_equal(a[:, :, :3], b[:, :, :3]), "The animated light pattern changed"
        assert np.all(b[:, :, 3] == 255)
    (assets / FLOW_TARGET).write_bytes(raw)
    assert (assets / FLOW_SOURCE).read_bytes() == original
    return FLOW_TARGET.replace("/", "\\"), dict(source_sha256=sha256(original).hexdigest(),
        sha256=sha256(raw).hexdigest(), rgb_blocks_exact=True, opacity=255, mip_count=len(after))


def isolate_wing_clock(data, append):
    """Retain Legion's UV motion on a private clock, without changing other loop users."""
    count, offset = struct.unpack_from("<II", data, 20)
    loops = list(struct.unpack_from("<" + str(count) + "I", data, offset))
    transforms, transform_offset = struct.unpack_from("<II", data, 96)
    assert transforms == 9 and loops[1] == 3333
    track_at = transform_offset + 60  # transform 1, translation of the wing's second texture
    interpolation, loop, nt, ot, nv, ov = struct.unpack_from("<Hh4I", data, track_at)
    assert (interpolation, loop, nt, nv) == (1, 1, 1, 1)
    nk, keys = struct.unpack_from("<II", data, ot)
    nval, values = struct.unpack_from("<II", data, ov)
    assert nk == nval == 2 and struct.unpack_from("<2I", data, keys) == (0, 3333)
    assert struct.unpack_from("<6f", data, values) == (0., 0., 0., -2., 0., 0.)
    # The existing native material adapter isolates early global UV clocks for equipment.
    # Scope the same data adaptation to this creature's wing layer; do not extend the DLL rule.
    private = len(loops)
    loops.append(loops[loop])
    struct.pack_into("<II", data, 20, len(loops), append(data, struct.pack("<" + str(len(loops)) + "I", *loops)))
    struct.pack_into("<h", data, track_at + 2, private)
    return dict(transform=1, old_global_sequence=loop, global_sequence=private,
                duration_ms=3333, uv_translation=[[0., 0., 0.], [-2., 0., 0.]],
                source_keys_and_interpolation_exact=True, other_global_sequences_exact=True)


def mips(raw):
    magic, kind, encoding, alpha, _, _, width, height = struct.unpack_from("<4sI4BII", raw)
    assert (magic, kind, alpha) == (b"BLP2", 1, 8) and encoding in (1, 2)
    offsets, sizes = struct.unpack_from("<16I", raw, 20), struct.unpack_from("<16I", raw, 84)
    result = []
    for level, (offset, size) in enumerate(zip(offsets, sizes)):
        if not offset:
            assert not any(offsets[level:]) and not any(sizes[level:])
            break
        assert size and offset + size <= len(raw)
        size_xy = (max(1, width >> level), max(1, height >> level))
        if encoding == 1:
            count = size_xy[0] * size_xy[1]
            assert size == count * 2
            palette = np.frombuffer(raw, np.uint8, 1024, 148).reshape(256, 4)
            pixels = palette[np.frombuffer(raw, np.uint8, count, offset)][:, [2, 1, 0, 3]].copy()
            pixels[:, 3] = np.frombuffer(raw, np.uint8, count, offset + count)
            result.append(Image.fromarray(pixels.reshape(size_xy[1], size_xy[0], 4), "RGBA"))
            continue
        header = bytearray(raw)
        struct.pack_into("<II", header, 12, max(1, width >> level), max(1, height >> level))
        struct.pack_into("<16I", header, 20, offset, *([0] * 15))
        struct.pack_into("<16I", header, 84, size, *([0] * 15))
        result.append(Image.open(BytesIO(header)).convert("RGBA"))
    assert result and result[-1].size == (1, 1)
    return result


def encode(levels):
    palette_image = levels[0].convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    palette = palette_image.getpalette()
    palette += [0] * (768 - len(palette))
    palette_image.putpalette(palette)
    raw = bytearray(148)
    struct.pack_into("<4sI4BII", raw, 0, b"BLP2", 1, 1, 8, 8, 1, *levels[0].size)
    raw.extend(b"".join(bytes((palette[i + 2], palette[i + 1], palette[i], 255)) for i in range(0, 768, 3)))
    for level, image in enumerate(levels):
        block = image.convert("RGB").quantize(palette=palette_image, dither=Image.Dither.NONE).tobytes()
        block += image.getchannel("A").tobytes()
        struct.pack_into("<I", raw, 20 + level * 4, len(raw))
        struct.pack_into("<I", raw, 84 + level * 4, len(block))
        raw.extend(block)
    return bytes(raw)


def airborne_texture(assets):
    original = (assets / SOURCE).read_bytes()
    before, after = mips(original), []
    for image in before:
        pixels = np.asarray(image).copy()
        alpha = pixels[:, :, 3:4].astype(float)
        # Limit amplification of DXT colour noise in the faintest fringe. Zero-alpha pixels stay invisible.
        colour = np.rint(pixels[:, :, :3].astype(float) * 255.0 / np.maximum(alpha, 32.0))
        pixels[:, :, :3] = np.where(alpha > 0, np.minimum(colour, 255), 0).astype(np.uint8)
        pixels[:, :, 3] = feather_alpha(pixels[:, :, 3])
        after.append(Image.fromarray(pixels, "RGBA"))
    raw = encode(after)
    decoded = mips(raw)
    assert len(decoded) == len(before)
    assert all(np.array_equal(np.asarray(a)[:, :, 3], np.asarray(b)[:, :, 3])
               for a, b in zip(after, decoded)), "An encoded mip's alpha changed"
    assert all(np.array_equal(np.asarray(a)[:, :, 3] == 0, np.asarray(b)[:, :, 3] == 0)
               for a, b in zip(before, decoded)), "The transparent silhouette changed"
    old, new = np.asarray(before[0], dtype=float), np.asarray(decoded[0], dtype=float)
    gain = float((new[:, :, :3] * new[:, :, 3:4]).sum() / (old[:, :, :3] * old[:, :, 3:4]).sum())
    assert gain > 1.5
    target = assets / TARGET
    target.write_bytes(raw)
    assert (assets / SOURCE).read_bytes() == original
    return TARGET.replace("/", "\\"), dict(source_sha256=sha256(original).hexdigest(),
        sha256=sha256(raw).hexdigest(), texture_opacity_curve="max(min(1,1.5*alpha),1-(1-alpha)^4)",
        transparent_silhouette_exact=True, mip_count=len(decoded), primary_rgb_alpha_gain=gain)
