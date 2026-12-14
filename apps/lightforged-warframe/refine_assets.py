"""Adapt Legion particle layers and tune only the Warframe's light geometry and arm glow."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import sys
import time

import numpy as np
from PIL import Image

APP = Path(__file__).resolve().parent
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Lightforged_Warframe_20261012")
ASSETS = APP / "assets"
sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
from native_model import geometry
from wing_assets import airborne_texture, flow_texture, isolate_wing_clock

MULTITEXTURE = 0x10000000
MODERN_LAYERS = 0x70000000


def write(path, raw):
    temporary = path.with_name(path.name + ".prepare-tmp")
    for attempt in range(6):
        try:
            temporary.write_bytes(raw)
            os.replace(temporary, path)
            return
        except OSError as error:
            if error.errno not in (13, 22) or attempt == 5:
                raise
            time.sleep(.2)


def append(data, raw):
    data.extend(b"\0" * (-len(data) % 4))
    offset = len(data)
    data.extend(raw)
    return offset


def decode(raw):
    header = struct.unpack_from("<4sI4BII", raw)
    if header[:4] != (b"BLP2", 1, 1, 8):
        return Image.open(BytesIO(raw)).convert("RGBA")
    width, height = header[-2:]
    offset, count = struct.unpack_from("<I", raw, 20)[0], width * height
    palette = np.frombuffer(raw, np.uint8, 1024, 148).reshape(256, 4)
    pixels = palette[np.frombuffer(raw, np.uint8, count, offset)][:, [2, 1, 0, 3]].copy()
    pixels[:, 3] = np.frombuffer(raw, np.uint8, count, offset + count)
    return Image.fromarray(pixels.reshape(height, width, 4), "RGBA")


def encode(image):
    """Keep the primary alpha exact, including every mip's independent A8 plane."""
    palette_image = image.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    palette = palette_image.getpalette()
    palette += [0] * (768 - len(palette))
    palette_image.putpalette(palette)
    data = bytearray(148)
    struct.pack_into("<4sI4BII", data, 0, b"BLP2", 1, 1, 8, 8, 1, *image.size)
    data.extend(b"".join(bytes((palette[i + 2], palette[i + 1], palette[i], 255)) for i in range(0, 768, 3)))
    current = image
    for level in range(16):
        indices = current.convert("RGB").quantize(palette=palette_image, dither=Image.Dither.NONE)
        block = indices.tobytes() + current.getchannel("A").tobytes()
        struct.pack_into("<I", data, 20 + level * 4, len(data))
        struct.pack_into("<I", data, 84 + level * 4, len(block))
        data.extend(block)
        if current.size == (1, 1):
            break
        size = (max(1, current.width // 2), max(1, current.height // 2))
        current = current.convert("RGBa").resize(size, Image.Resampling.BOX).convert("RGBA")
    assert np.array_equal(np.asarray(decode(data))[:, :, 3], np.asarray(image)[:, :, 3])
    return bytes(data)


def textures(raw):
    count, offset = struct.unpack_from("<II", raw, 80)
    result = []
    for index in range(count):
        kind, flags, length, start = struct.unpack_from("<4I", raw, offset + index * 16)
        assert not kind
        result.append((flags, raw[start:start + length].split(b"\0")[0].decode()))
    return result


def fake_track(data, at, fmt, transform):
    count, offset = struct.unpack_from("<II", data, at + 8)
    stride = struct.calcsize("<" + fmt)
    assert offset + count * stride <= len(data)
    values = [transform(struct.unpack_from("<" + fmt, data, offset + i * stride)) for i in range(count)]
    cloned = append(data, b"".join(struct.pack("<" + fmt, *value) for value in values))
    struct.pack_into("<II", data, at + 8, count, cloned)


def animation_track(data, at, fmt, transform, alive_only=False):
    count, offset = struct.unpack_from("<II", data, at + 12)
    stride = struct.calcsize("<" + fmt)
    sequence_count, sequences = struct.unpack_from("<II", data, 28)
    descriptors = []
    for index in range(count):
        n, start = struct.unpack_from("<II", data, offset + index * 8)
        internal = index < sequence_count and struct.unpack_from("<I", data, sequences + index * 64 + 12)[0] & 0x20
        if alive_only and index < sequence_count:
            animation = struct.unpack_from("<H", data, sequences + index * 64)[0]
            internal = internal and animation not in (1, 7)
        if n and internal:
            assert start + n * stride <= len(data)
            values = [transform(struct.unpack_from("<" + fmt, data, start + i * stride)) for i in range(n)]
            start = append(data, b"".join(struct.pack("<" + fmt, *value) for value in values))
        descriptors.append(struct.pack("<II", n, start))
    cloned = append(data, b"".join(descriptors))
    struct.pack_into("<II", data, at + 12, count, cloned)


def layer_texture(primary, secondary, rows, columns):
    """Bake colour modulation into each primary atlas cell; keep the primary silhouette and alpha."""
    pixels = np.asarray(primary).copy()
    width, height = primary.width // columns, primary.height // rows
    assert width * columns == primary.width and height * rows == primary.height
    colour = np.mean([np.asarray(image.resize((width, height), Image.Resampling.BILINEAR))[:, :, :3]
                      for image in secondary], axis=0)
    for y in range(rows):
        for x in range(columns):
            cell = pixels[y * height:(y + 1) * height, x * width:(x + 1) * width]
            cell[:, :, :3] = np.rint(cell[:, :, :3].astype(float) * colour / 255.0).astype(np.uint8)
    return Image.fromarray(pixels, "RGBA")


def wings(data, path, model):
    selected, inlays, other = set(), set(), set()
    skins = []
    for profile in range(struct.unpack_from("<I", data, 68)[0]):
        skin = bytearray((ROOT / "Prepared/RawSkins" / (str(model["skins"][profile]["fdid"]) + ".skin")).read_bytes())
        vertices, indices, _, sections, batches = geometry(data, skin)
        wing_sections = {batch[3] for batch in batches if batch[5] == 5}
        inlay_sections = {batch[3] for batch in batches if batch[6] == 0}
        skins.append((skin, indices, sections, wing_sections | inlay_sections))
        for index, section in enumerate(sections):
            group = set(indices[section[2]:section[2] + section[3]])
            if index in wing_sections:
                selected.update(group)
            elif index in inlay_sections:
                # Material 0 is the opaque gold inlay. Only bones 25/26 belong to the wing frames.
                # Material 9, previously mistaken for this layer, is the chest and left-arm glow.
                for vertex in group:
                    bones = {b for w, b in zip(vertices[vertex][3:7], vertices[vertex][7:11]) if w}
                    (inlays if bones in ({25}, {26}) else other).add(vertex)
            else:
                other.update(group)
    assert selected and not selected.intersection(other), "Light geometry shares armour vertices"
    assert inlays and not inlays.intersection(other | selected), "Wing inlays share other vertices"
    _, vertex_offset = struct.unpack_from("<II", data, 60)
    _, bone_offset = struct.unpack_from("<II", data, 44)
    for index in selected:
        vertex = vertices[index]
        active = [bone for weight, bone in zip(vertex[3:7], vertex[7:11]) if weight]
        assert len(active) == 1 and active[0] in (78, 79)
        # Shorten the outward span around the solid wing's attachment, keeping its height and animation.
        # Scaling around the light bone at the tip would move the inner feathers away from the armour.
        parent = struct.unpack_from("<h", data, bone_offset + active[0] * 88 + 8)[0]
        assert parent in (25, 26)
        root_y = struct.unpack_from("<f", data, bone_offset + parent * 88 + 80)[0]
        position = list(vertex[:3])
        position[1] = root_y + .8 * (position[1] - root_y)
        normal = np.asarray(vertex[11:14], dtype=float)
        normal[1] /= .8
        normal /= np.linalg.norm(normal)
        at = vertex_offset + index * 48
        struct.pack_into("<3f", data, at, *position)
        struct.pack_into("<3f", data, at + 20, *normal)
    for index in inlays:
        at = vertex_offset + index * 48
        position = np.asarray(vertices[index][:3], dtype=float)
        normal = np.asarray(vertices[index][11:14], dtype=float)
        # All 226 inlay triangles overlap the wing armour, usually by less than 0.0004 units.
        # Give the opaque overlay physical clearance; preserve depth testing and normal shadows.
        struct.pack_into("<3f", data, at, *(position + normal * .035))
    for profile, (skin, indices, sections, wing_sections) in enumerate(skins):
        section_offset = struct.unpack_from("<II", skin, 28)[1]
        for index in wing_sections:
            section = sections[index]
            points = np.asarray([struct.unpack_from("<3f", data, vertex_offset + vertex * 48)
                                 for vertex in indices[section[2]:section[2] + section[3]]])
            radius = max(section[16], float(np.linalg.norm(points - section[10:13], axis=1).max()) + .001)
            struct.pack_into("<f", skin, section_offset + index * 48 + 44, radius)
        write(path.with_name(path.stem + f"{profile:02d}.skin"), skin)
        model["skins"][profile]["sha256"] = sha256(skin).hexdigest()
    # Retain the straight-alpha feather colours, with fuller cores and soft transparent edges.
    member, proof = airborne_texture(ASSETS)
    texture_count, texture_offset = struct.unpack_from("<II", data, 80)
    assert texture_count > 4
    name = member.encode() + b"\0"
    struct.pack_into("<II", data, texture_offset + 4 * 16 + 8, len(name), append(data, name))
    _, colours = struct.unpack_from("<II", data, 72)
    # Strengthen the original flight/leap ribbons without enabling them on the ground
    # or changing their fade-in, fade-out and death visibility.
    animation_track(data, colours + 5 * 40 + 20, "h",
                    lambda value: (min(32767, round(value[0] * 1.8)),), alive_only=True)
    for colour in (6, 7, 12):
        animation_track(data, colours + colour * 40 + 20, "h", lambda value: (round(value[0] * .65),))
    motion = isolate_wing_clock(data, append)
    # Keep the secondary RGB pattern and UV scroll. Its low alpha otherwise masks the feathers twice.
    flow, flow_proof = flow_texture(ASSETS)
    name = flow.encode() + b"\0"
    struct.pack_into("<II", data, texture_offset + 5 * 16 + 8, len(name), append(data, name))
    _, materials = struct.unpack_from("<II", data, 112)
    assert struct.unpack_from("<HH", data, materials + 6 * 4) == (0x14, 7)
    # Use native alpha blending for solid cores; retain the adapter's unlit/two-sided/no-depth-write flags.
    # Depth testing stays enabled. The wing-only material does not affect armour or other light layers.
    struct.pack_into("<HH", data, materials + 6 * 4, 0x15, 2)
    model["wing_light"] = dict(texture=member, thickness_from_original=1.0, inlay_clearance=.035,
        wing_span_scale=.8, original_light_height_exact=True, motion=motion, flow_texture=flow, flow=flow_proof,
        material_flags=0x15, native_blend=2, **proof)
    return sorted(selected | inlays)


def main():
    manifest = json.loads((ROOT / "Assets.json").read_text())
    report = dict(models=[], primary_alpha_preserved=True, original_textures_preserved=True,
                  independent_secondary_uv_animation=False, rendered=False)
    for model in manifest["models"]:
        path = ASSETS / model["member"].replace("\\", "/")
        current_hash = sha256(path.read_bytes()).hexdigest()
        source = (ROOT / "Prepared/RawModels" / (str(model["source"]) + ".m2")).read_bytes()
        baseline = (ROOT / "Prepared/ConvertedModels" / (str(model["source"]) + ".m2")).read_bytes()
        data = bytearray(baseline)
        names, extra = textures(source), []
        count, offset = struct.unpack_from("<II", source, 296)
        native_count, native_offset = struct.unpack_from("<II", data, 296)
        assert count == native_count
        converted = []
        for index in range(count):
            old, at = offset + index * 492, native_offset + index * 476
            flags = struct.unpack_from("<I", source, old + 4)[0]
            texture = struct.unpack_from("<H", source, old + 22)[0]
            if flags & MULTITEXTURE:
                layers = [(texture >> shift) & 31 for shift in (0, 5, 10)]
                assert all(layer < len(names) for layer in layers)
                rows, columns = struct.unpack_from("<HH", source, old + 48)
                primary = decode((ASSETS / names[layers[0]][1].replace("\\", "/")).read_bytes())
                secondary = [decode((ASSETS / names[layer][1].replace("\\", "/")).read_bytes())
                             for layer in layers[1:]]
                image = layer_texture(primary, secondary, max(1, rows), max(1, columns))
                member = ("Spells\\Custom\\LightforgedWarframe\\Textures\\Particle_" +
                          str(model["source"]) + "_" + str(index) + ".blp")
                output = ASSETS / member.replace("\\", "/")
                encoded = encode(image)
                output.parent.mkdir(parents=True, exist_ok=True)
                write(output, encoded)
                name = member.encode() + b"\0"
                name_at = append(data, name)
                extra.append(struct.pack("<4I", 0, names[layers[0]][0], len(name), name_at))
                texture = len(names) + len(extra) - 1
                current_flags = struct.unpack_from("<I", data, at + 4)[0]
                struct.pack_into("<I", data, at + 4, current_flags & ~MODERN_LAYERS)
                # Legion's two multi-texture scale bytes occupy native particleType/headOrTail.
                data[at + 44:at + 46] = b"\0\0"
                converted.append(dict(emitter=index, source_layers=layers, texture=member,
                                      sha256=sha256(encoded).hexdigest(), primary_alpha_exact=True))
            assert texture < len(names) + len(extra)
            struct.pack_into("<H", data, at + 22, texture)
            if model["source"] == 1582829 and index in (8, 9, 10):
                fake_track(data, at + 0x114, "h", lambda value: (round(value[0] * .65),))
            if model["source"] == 1582829 and index in (6, 7):
                fake_track(data, at + 0x124, "2f", lambda value: tuple(component * 1.2 for component in value))
        if extra:
            n, original = struct.unpack_from("<II", data, 80)
            replacement = bytes(data[original:original + n * 16]) + b"".join(extra)
            struct.pack_into("<II", data, 80, n + len(extra), append(data, replacement))
        changed_vertices = wings(data, path, model) if model["source"] == 1582829 else []
        n, start = struct.unpack_from("<II", data, 60)
        original_start = struct.unpack_from("<II", baseline, 60)[1]
        for index in range(n):
            before = baseline[original_start + index * 48:original_start + (index + 1) * 48]
            after = data[start + index * 48:start + (index + 1) * 48]
            assert before[12:20] == after[12:20] and before[32:] == after[32:], "Weights or UVs changed"
            if index not in changed_vertices:
                assert before == after, "Unrelated geometry changed"
        assert current_hash in (model["sha256"], sha256(baseline).hexdigest(), sha256(data).hexdigest()), str(path)
        write(path, data)
        model["sha256"] = sha256(data).hexdigest()
        report["models"].append(dict(member=model["member"], baseline_sha256=sha256(baseline).hexdigest(),
            sha256=model["sha256"], layers=converted, changed_wing_vertices=changed_vertices,
            armour_geometry_exact=model["source"] != 1582829, original_uvs_and_weights_exact=True))
    manifest.update(original_rgb_alpha_and_geometry_preserved=False,
                    original_texture_files_preserved=True, original_uvs_and_skin_topology_preserved=True,
                    scoped_light_geometry_and_particle_adaptation=True, scoped_wing_inlay_clearance=True)
    for path, value in ((ROOT / "Assets.json", manifest), (ROOT / "Reports/Refined_Assets.json", report)):
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(dict(refined=True, models=len(report["models"]),
                         particle_layers=sum(len(row["layers"]) for row in report["models"]))))


if __name__ == "__main__":
    main()
