"""Pack authored RGB into native BC3 BLP2 while retaining source alpha and effect-mask blocks."""
from hashlib import sha256
from io import BytesIO
import struct

import numpy as np
from PIL import Image


def expanded_block(block, quadrant_x, quadrant_y):
    alpha = int.from_bytes(block[2:8], "little")
    color = int.from_bytes(block[12:16], "little")
    expanded_alpha = expanded_color = 0
    for y in range(4):
        for x in range(4):
            source = ((quadrant_y * 4 + y) // 2) * 4 + (quadrant_x * 4 + x) // 2
            target = y * 4 + x
            expanded_alpha |= ((alpha >> (source * 3)) & 7) << (target * 3)
            expanded_color |= ((color >> (source * 2)) & 3) << (target * 2)
    return block[:2] + expanded_alpha.to_bytes(6, "little") + block[8:12] + expanded_color.to_bytes(4, "little")


def protected(bx, by, width):
    # Preserve the native fire strip and orb, with their existing padding. Do not strengthen effects.
    scale = 512 / width
    x0, y0 = bx * 4 * scale, by * 4 * scale
    x1, y1 = x0 + 4 * scale, y0 + 4 * scale
    return x1 > 448 or (x1 > 368 and x0 < 448 and y1 > 440 and y0 < 512)


def pack(original, artwork):
    assert original[:4] == b"BLP2" and original[8:11] == bytes([2, 8, 7])
    assert struct.unpack_from("<II", original, 12) == (512, 512)
    offsets = struct.unpack_from("<16I", original, 20)
    source = Image.open(BytesIO(original)).convert("RGBA")
    authored = Image.open(artwork).convert("RGBA")
    assert authored.width == authored.height and authored.width >= 1024
    authored = authored.resize((1024, 1024), Image.Resampling.LANCZOS)
    # The generated alpha is not a game material contract. Native BC3 alpha blocks are copied below.
    authored.putalpha(255)
    levels, copied_effect_blocks = [], 0
    for level in range(11):
        size = max(1, 1024 >> level)
        image = authored if level == 0 else authored.resize((size, size), Image.Resampling.LANCZOS)
        buffer = BytesIO()
        image.save(buffer, format="DDS", pixel_format="DXT5")
        dds = buffer.getvalue()
        assert dds[:4] == b"DDS " and dds[84:88] == b"DXT5"
        encoded = bytearray(dds[128:])
        blocks = max(1, (size + 3) // 4)
        old_level = max(0, level - 1)
        old_blocks = max(1, (max(1, 512 >> old_level) + 3) // 4)
        assert len(encoded) == blocks * blocks * 16
        for by in range(blocks):
            for bx in range(blocks):
                old_bx, old_by = (bx // 2, by // 2) if level == 0 else (bx, by)
                start = offsets[old_level] + (old_by * old_blocks + old_bx) * 16
                prior = original[start:start + 16]
                if level == 0:
                    prior = expanded_block(prior, bx % 2, by % 2)
                at = (by * blocks + bx) * 16
                encoded[at:at + 8] = prior[:8]
                if protected(bx, by, size):
                    encoded[at + 8:at + 16] = prior[8:16]
                    copied_effect_blocks += 1
        levels.append(bytes(encoded))
    header = bytearray(original[:148])
    struct.pack_into("<II", header, 12, 1024, 1024)
    locations, lengths, cursor = [], [], 148
    for data in levels:
        locations.append(cursor)
        lengths.append(len(data))
        cursor += len(data)
    struct.pack_into("<16I", header, 20, *(locations + [0] * 5))
    struct.pack_into("<16I", header, 84, *(lengths + [0] * 5))
    output = bytes(header) + b"".join(levels)
    decoded = Image.open(BytesIO(output)).convert("RGBA")
    original_alpha = np.asarray(source)[:, :, 3].repeat(2, axis=0).repeat(2, axis=1)
    assert np.array_equal(np.asarray(decoded)[:, :, 3], original_alpha)
    native = np.asarray(source).repeat(2, axis=0).repeat(2, axis=1)
    assert np.array_equal(np.asarray(decoded)[:, 896:], native[:, 896:])
    assert np.array_equal(np.asarray(decoded)[880:, 736:896], native[880:, 736:896])
    return output, dict(authored_rgb=True, native_alpha_exact_at_2x=True, glow_mask_pixels_exact_at_2x=True,
                        alpha_all_mips_native=True, protected_effect_blocks=copied_effect_blocks,
                        artwork_sha256=sha256(artwork.read_bytes()).hexdigest(), dimensions=[1024, 1024])
