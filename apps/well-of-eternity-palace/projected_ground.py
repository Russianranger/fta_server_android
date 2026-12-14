"""Project every circle layer, including the moving perimeter, using native posed UV bases."""
from pathlib import Path
import io
import math
import struct
import sys

import numpy as np
from PIL import Image

from finale_assets import CIRCLES, ROOT as ORIGINAL, array, replace_array, common
from finale_revision_assets import ROOT as PREVIOUS, track
from native.inspector import inspect_model
from native.preview import posed_geometry
from native_contract import model_contract, texture_contract

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Ground_Projection_20261010")
TEXTURES = "World\\SpellTelegraphs\\Textures\\Projected\\"
SIZE = 512
EXTENT = 5.04  # Two transparent texels outside the five-yard artwork prevent clamped edge streaks.


def decode_blp(raw):
    # Pillow's palette BLP reader substitutes palette alpha and ignores the independent A8 plane.
    # Read that native plane explicitly; DXT donors use Pillow's correct DXT decoder.
    header = struct.unpack_from("<4sI4BII", raw)
    if header[:4] != (b"BLP2", 1, 1, 8):
        return Image.open(io.BytesIO(raw)).convert("RGBA")
    width, height = header[-2:]
    offset, count = struct.unpack_from("<I", raw, 20)[0], width * height
    palette = np.frombuffer(raw, np.uint8, 1024, 148).reshape(256, 4)
    indices = np.frombuffer(raw, np.uint8, count, offset)
    pixels = palette[indices][:, [2, 1, 0, 3]].copy()
    pixels[:, 3] = np.frombuffer(raw, np.uint8, count, offset + count)
    return Image.fromarray(pixels.reshape(height, width, 4), "RGBA")


def rgba_blp(image):
    """Native BLP2 palette with independent, exact A8 and a complete premultiplied mip chain."""
    palette_image = image.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    palette = palette_image.getpalette()
    palette += [0] * (768 - len(palette))
    palette_image.putpalette(palette)
    raw = bytearray(148)
    struct.pack_into("<4sI4BII", raw, 0, b"BLP2", 1, 1, 8, 8, 1, *image.size)
    raw.extend(b"".join(bytes((palette[i + 2], palette[i + 1], palette[i], 255)) for i in range(0, 768, 3)))
    current = image
    for level in range(16):
        indices = current.convert("RGB").quantize(palette=palette_image, dither=Image.Dither.NONE)
        block = indices.tobytes() + current.getchannel("A").tobytes()
        struct.pack_into("<I", raw, 20 + level * 4, len(raw))
        struct.pack_into("<I", raw, 84 + level * 4, len(block))
        raw.extend(block)
        if current.size == (1, 1):
            break
        size = (max(1, current.width // 2), max(1, current.height // 2))
        current = current.convert("RGBa").resize(size, Image.Resampling.BOX).convert("RGBA")
    decoded = np.asarray(decode_blp(raw))
    assert np.array_equal(decoded[:, :, 3], np.asarray(image)[:, :, 3])
    return bytes(raw)


def sample_texture(pixels, uv, wrap):
    height, width = pixels.shape[:2]
    xy = uv * (width, height) - .5
    lower = np.floor(xy).astype(np.int32)
    fraction = xy - lower
    result = np.zeros((*uv.shape[:-1], 4), np.float64)
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        x, y = lower[..., 0] + dx, lower[..., 1] + dy
        x = x % width if wrap & 1 else np.clip(x, 0, width - 1)
        y = y % height if wrap & 2 else np.clip(y, 0, height - 1)
        weight = (fraction[..., 0] if dx else 1 - fraction[..., 0])
        weight = weight * (fraction[..., 1] if dy else 1 - fraction[..., 1])
        result += pixels[y, x] * weight[..., None]
    return result


def bake_layer(mesh, pixels, wrap):
    """Rasterize original native UV triangles into an affine, alpha-clipped ground texture."""
    # Supersampling retains thin glyphs and the original five-yard edge without hard quad seams.
    resolution = SIZE * 2
    result = np.zeros((resolution, resolution, 4), np.float64)
    positions, uv = np.asarray(mesh["positions"]), np.asarray(mesh["uv"])
    for triangle in mesh["triangles"]:
        points = (positions[list(triangle), :2] + EXTENT) * (resolution / (EXTENT * 2))
        lower = np.maximum(0, np.floor(points.min(axis=0)).astype(int))
        upper = np.minimum(resolution - 1, np.ceil(points.max(axis=0)).astype(int))
        if np.any(upper < lower):
            continue
        a, b, c = points
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-10:
            continue
        xx, yy = np.meshgrid(np.arange(lower[0], upper[0] + 1) + .5,
                             np.arange(lower[1], upper[1] + 1) + .5)
        p = np.stack((xx, yy), axis=-1)
        wb = ((p[..., 0] - a[0]) * (c[1] - a[1]) - (p[..., 1] - a[1]) * (c[0] - a[0])) / area
        wc = ((b[0] - a[0]) * (p[..., 1] - a[1]) - (b[1] - a[1]) * (p[..., 0] - a[0])) / area
        wa = 1 - wb - wc
        inside = (wa >= -1e-9) & (wb >= -1e-9) & (wc >= -1e-9)
        coordinates = wa[..., None] * uv[triangle[0]] + wb[..., None] * uv[triangle[1]]
        coordinates += wc[..., None] * uv[triangle[2]]
        sample = sample_texture(pixels, coordinates, wrap)
        sample[..., :3] *= sample[..., 3:4]
        sample *= inside[..., None]
        part = result[lower[1]:upper[1] + 1, lower[0]:upper[0] + 1]
        # Adjacent coplanar triangles share their edge samples. Maximum avoids a doubled bright seam.
        np.maximum(part, sample, out=part)
    result = result.reshape(SIZE, 2, SIZE, 2, 4).mean(axis=(1, 3))
    result[..., :3] /= np.maximum(result[..., 3:4], 1e-12)
    return Image.fromarray(np.uint8(np.clip(result * 255 + .5, 0, 255)), "RGBA")


def add_rotation(data, bones, lookup, duration, direction):
    clocks = array(data, 20, 4)
    durations = [struct.unpack("<I", row)[0] for row in clocks]
    if duration not in durations:
        clocks.append(struct.pack("<I", duration))
        replace_array(data, 20, clocks)
        durations.append(duration)
    values = [tuple(round((v + 1) * 32767.5) for v in
                    (0, 0, math.sin(direction * math.pi * step / 32),
                     math.cos(direction * math.pi * step / 32))) for step in range(33)]
    empty = struct.pack("<Hh4I", 0, -1, 0, 0, 0, 0)
    rotation = track(data, "4H", values, [round(duration * step / 32) for step in range(33)],
                     durations.index(duration))
    index, combo = len(bones), len(lookup)
    bones.append(struct.pack("<iIhHHH", -1, 0x200, 0, 0, 0, 0) + empty + rotation + empty +
                 struct.pack("<3f", 0, 0, 0))
    lookup.append(struct.pack("<H", index))
    return index, combo


def author(installed, installed_skin, installed_meta, original, original_skin, original_meta, dependencies):
    data, skin = bytearray(installed), bytearray(installed_skin)
    source_meshes = posed_geometry(original_meta, original, original_skin, 0, 0, {})
    original_batches = original_meta["skin"]["batches"]
    old_vertices, old_batches = array(data, 60, 48), array(skin, 36, 24)
    bones, bone_lookup = array(data, 44, 88), array(data, 120, 2)
    assert len(bones) == 3 and len(old_batches) == len(original_batches) + 3
    vertices, indices, triangles, properties, sections, batches, textures = ([] for _ in range(7))
    output_textures, layers = {}, []
    clocks = {}

    def texture_descriptor(member):
        encoded = member.encode("ascii") + b"\0"
        offset = len(data)
        data.extend(encoded)
        textures.append(struct.pack("<4I", 0, 0, len(encoded), offset))
        return len(textures) - 1

    def project(batch, mesh, source_texture, bone, bone_combo, role, animation):
        i = len(batches)
        pixels = np.asarray(Image.open(io.BytesIO(dependencies[source_texture["filename"]])).convert("RGBA")) / 255
        baked = bake_layer(mesh, pixels, source_texture["flags"])
        raw = rgba_blp(baked)
        member = TEXTURES + "Ground_" + common.sha(raw)[:20] + ".blp"
        output_textures[member] = raw
        texture_combo = texture_descriptor(member)
        first = len(vertices)
        height = .02
        for x, y, u, v in ((-1, -1, 0, 0), (1, -1, 1, 0), (-1, 1, 0, 1), (1, 1, 1, 1)):
            x, y = x * EXTENT, y * EXTENT
            vertices.append(struct.pack("<3f4B4B3f4f", x, y, height, 255, 0, 0, 0,
                                        bone, 0, 0, 0, 0, 0, 1, u, v, u, v))
            indices.append(struct.pack("<H", len(vertices) - 1))
            properties.append(b"\0\0\0\0")
        start = len(triangles)
        triangles.extend(struct.pack("<H", first + t) for t in (0, 1, 2, 2, 1, 3))
        sections.append(struct.pack("<10H7f", 0, 0, first, 4, start, 6, 1, bone_combo, 1, bone,
                                    0, 0, height, 0, 0, height, EXTENT * math.sqrt(2)))
        batches.append(struct.pack("<BbH3h7H", 4, 0, 0, i, i, batch[5], batch[6],
                                   0, 1, texture_combo, 0, batch[11], 0))
        layers.append(dict(index=i, projected=True, role=role, source=source_texture["filename"], texture=member,
                           animation=animation, original_color_index=batch[5], original_alpha_combo=batch[11]))

    for i, (batch, mesh) in enumerate(zip(original_batches, source_meshes)):
        source_texture = original_meta["textures"][original_meta["lookups"]["texture_lookup"][batch[9]]]
        source_name = Path(source_texture["filename"].replace("\\", "/")).name
        bone, bone_combo = 0, 0
        if source_name == "SwirlCore.blp":
            assert "_Danger" in original_meta["name"]
            # Native 0x8292A0 derives projected UVs from POSED positions. Rotating the quad therefore
            # rotates the projected swirl too, without the texture matrices overwritten at 0x820A52.
            # A negative geometry turn matches the old positive UV turn, now correctly centered.
            bone, bone_combo = add_rotation(data, bones, bone_lookup, 4200, -1)
            clocks[i] = dict(period_ms=4200, direction=-1)
        elif source_name == "EnergyFlow.blp":
            # The source annulus repeats U 24 times; +1 UV scroll per 2400ms equals -1/24 turn.
            bone, bone_combo = add_rotation(data, bones, bone_lookup, 57600, -1)
            clocks[i] = dict(period_ms=57600, direction=-1)
        project(batch, mesh, source_texture, bone, bone_combo, "ground", clocks.get(i))

    # Discard the extra projected SwirlCore pass on ALL models. Only actual danger artwork has a swirl.
    # Flatten the two soft filaments into projected alpha textures; retain their native independent clocks.
    old_meshes = posed_geometry(installed_meta, installed, installed_skin, 0, 0, {})
    for group, mesh in enumerate(old_meshes[-2:]):
        batch = installed_meta["skin"]["batches"][-2 + group]
        source_texture = installed_meta["textures"][installed_meta["lookups"]["texture_lookup"][batch[9]]]
        mesh["positions"] = [list(struct.unpack_from("<3f", v)) for v in old_vertices]
        section = struct.unpack("<10H7f", array(skin, 28, 48)[batch[3]])
        project(batch, mesh, source_texture, group + 1, section[7], "rim",
                dict(period_ms=(5800, 8300)[group], direction=(1, -1)[group]))
    for offset, rows in ((44, bones), (60, vertices), (80, textures), (120, bone_lookup),
                         (128, [struct.pack("<H", i) for i in range(len(textures))]),
                         (152, [struct.pack("<h", -1)])):
        replace_array(data, offset, rows)
    for offset, rows in ((4, indices), (12, triangles), (20, properties), (28, sections), (36, batches)):
        replace_array(skin, offset, rows)
    struct.pack_into("<7f", data, 160, -EXTENT, -EXTENT, -.01, EXTENT, EXTENT, .05,
                     math.sqrt(2 * EXTENT * EXTENT + .0025))
    assert array(data, 44, 88)[:3] == array(installed, 44, 88)
    return bytes(data), bytes(skin), output_textures, layers


def prepare():
    ROOT.mkdir(parents=True, exist_ok=True)
    previous = common.load(PREVIOUS / "Circle_Assets.json")
    old_plan = common.load(ORIGINAL / "Circle_Assets.json")
    assets, definitions, protected, authored = [], [], [], {}
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            records = [r for r in previous if r["label"] == label and r["member"].lower().endswith(".m2")]
            textures_for_client = {}
            for record in records:
                member = record["member"]
                name = Path(member.replace("\\", "/")).name
                skin_member = member[:-3] + "00.skin"
                raw, skin = effective.read(member)[0], effective.read(skin_member)[0]
                assert common.sha(raw) == record["sha256"], (label, member, "Installed model changed")
                expected_skin = next(r for r in previous if r["label"] == label and r["member"] == skin_member)
                assert common.sha(skin) == expected_skin["sha256"]
                before = ROOT / "Assets/Before" / label / name
                common.publisher.install_bytes(before, raw)
                common.publisher.install_bytes(before.with_name(before.stem + "00.skin"), skin)
                original = ORIGINAL / "Assets/Before" / label / name
                original_skin = original.with_name(original.stem + "00.skin")
                for source, key in ((original, member), (original_skin, skin_member)):
                    old = next(r for r in old_plan if r["label"] == label and r["member"] == key)
                    assert common.digest(source) == old["before_sha256"]
                meta, installed_meta = inspect_model(original), inspect_model(before)
                dependencies = {t["filename"]: effective.read(t["filename"])[0]
                                for t in meta["textures"] + installed_meta["textures"]}
                for key, value in dependencies.items():
                    target = ROOT / "Dependencies" / key
                    if target.exists():
                        assert target.read_bytes() == value
                    common.publisher.install_bytes(target, value)
                key = (common.sha(raw), common.sha(skin), common.digest(original), common.digest(original_skin),
                       tuple(sorted((k, common.sha(v)) for k, v in dependencies.items())))
                if key not in authored:
                    authored[key] = author(raw, skin, installed_meta, original.read_bytes(),
                                           original_skin.read_bytes(), meta, dependencies)
                result, result_skin, texture_files, layers = authored[key]
                after = ROOT / "Assets/After" / label / name
                after_skin = after.with_name(after.stem + "00.skin")
                for key, old, path, new in ((member, raw, after, result), (skin_member, skin, after_skin, result_skin)):
                    common.publisher.install_bytes(path, new)
                    assets.append(dict(label=label, member=key, path=str(path), before_sha256=common.sha(old),
                                       sha256=common.sha(new), target=str(root / "Data/patch-ZB.mpq")))
                contract = model_contract(dict(path=str(after), skin=str(after_skin)))
                assert contract["passed"], contract
                common.save(after.with_suffix(".contract.json"), contract)
                if label == "chromiecraft":
                    definitions.append(dict(name=after.stem, member=member, path=str(after), layers=layers))
                for key, value in texture_files.items():
                    if key in textures_for_client:
                        assert textures_for_client[key] == value
                    textures_for_client[key] = value
            for member, raw in textures_for_client.items():
                path = ROOT / "Textures" / member
                common.publisher.install_bytes(path, raw)
                old = effective.read(member)[0]
                assert old is None or old == raw, (member, "Private texture collision")
                texture_contract(path, authored=True)
                assets.append(dict(label=label, member=member, path=str(path),
                                   before_sha256=common.sha(old) if old else None,
                                   sha256=common.sha(raw), target=str(root / "Data/patch-ZB.mpq")))
            # Model authoring does not touch DBC rows, server code or database data.
            for member in (r"DBFilesClient\CreatureModelData.dbc", r"DBFilesClient\CreatureDisplayInfo.dbc",
                           r"DBFilesClient\Spell.dbc"):
                protected.append(dict(label=label, member=member, sha256=common.sha(effective.read(member)[0])))
        print(label + ": prepared 14 projected circles and " + str(len(textures_for_client)) + " baked UV textures",
              flush=True)
    common.save(ROOT / "Plan.json", dict(assets=assets, models=definitions, protected=protected,
                                         gameplay_verified=False, projection_only=True))


def verify():
    plan = common.load(ROOT / "Plan.json")
    checks = []
    for model in plan["models"]:
        path = Path(model["path"])
        raw, skin = path.read_bytes(), path.with_name(path.stem + "00.skin").read_bytes()
        meta = inspect_model(path)
        batches = meta["skin"]["batches"]
        assert all(b[0] == 4 for b in batches)
        assert not meta["particles"] and not meta["ribbons"]
        assert all(x == -1 for x in meta["lookups"]["texture_transform_lookup"])
        before = ROOT / "Assets/Before/chromiecraft" / path.name
        before_meta = inspect_model(before)
        before_raw, before_skin = before.read_bytes(), before.with_name(before.stem + "00.skin").read_bytes()
        poses = []
        for time in (0, 525, 1400, 2800, 4199, 4201, 9600):
            meshes = posed_geometry(meta, raw, skin, time, 0, {})
            old = posed_geometry(before_meta, before_raw, before_skin, time, 0, {})
            for a, b in zip(meshes[-2:], old[-2:]):
                for key in ("color", "alpha", "blend", "flags"):
                    assert a[key] == b[key]
            matrices = []
            for mesh in meshes:
                used = sorted({i for t in mesh["triangles"] for i in t})
                assert len(used) == 4
                p = np.array([mesh["positions"][i][:2] + [1] for i in used[:3]])
                uv = np.array([mesh["uv"][i] for i in used[:3]])
                basis = np.linalg.solve(p, uv)
                fourth = np.array(mesh["positions"][used[3]][:2] + [1])
                assert np.allclose(fourth @ basis, mesh["uv"][used[3]], atol=1e-6)
                assert np.allclose(np.array([0, 0, 1]) @ basis, [.5, .5], atol=1e-5)
                matrices.append(basis.tolist())
            poses.append(matrices)
        swirl = [r["index"] for r in model["layers"] if r.get("source", "").endswith("SwirlCore.blp")]
        assert len(swirl) == int(model["name"].endswith("_Danger"))
        for index in swirl + [len(batches) - 2, len(batches) - 1]:
            assert not np.allclose(poses[0][index], poses[1][index])
            assert not np.allclose(poses[1][index], poses[2][index])
        checks.append(dict(model=model["name"], all_layers_projected=True, unprojected_passes=0,
                           rim_tracks_preserved=True, centered_animated_projection=bool(swirl),
                           no_buff_swirl=not swirl))
    assert len(checks) == 14
    for label in common.CLIENTS:
        rows = [r for r in plan["assets"] if r["label"] == label]
        assert len(rows) >= 28
        for row in rows:
            assert common.digest(row["path"]) == row["sha256"]
            if row["member"].endswith(".blp"):
                alpha = np.asarray(decode_blp(Path(row["path"]).read_bytes()))[:, :, 3]
                assert not np.any(alpha[[0, -1], :]) and not np.any(alpha[:, [0, -1]])
        assert {r["member"]: r["sha256"] for r in rows} == {
            r["member"]: r["sha256"] for r in plan["assets"] if r["label"] == "chromiecraft"}
    common.save(ROOT / "Verification.json", dict(models=checks, native_contracts=True, texture_contracts=True,
                                                 native_projection_basis="Wow.exe 12340, 0x8292A0",
                                                 gameplay_verified=False))
    print("Verified all 14: every layer projected, rotating UV basis, no buff swirl, moving perimeter", flush=True)


if __name__ == "__main__":
    {"prepare": prepare, "verify": verify}[sys.argv[1]]()
