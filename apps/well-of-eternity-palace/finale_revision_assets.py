"""Replace the tall warning walls with low, tapered, animated native energy filaments."""
from pathlib import Path
import gzip
import json
import math
import struct
import sys

from finale_assets import CIRCLES, ROOT as PREVIOUS, array, replace_array, common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Finale_Revision_20261010")
sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualIntelligence")
sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
from native.inspector import inspect_model
from native_contract import model_contract


def append(data, value):
    while len(data) % 4:
        data.append(0)
    start = len(data)
    data.extend(value)
    return start


def track(data, fmt, values, times=(0,), global_sequence=-1):
    stamps = append(data, struct.pack("<" + "I" * len(times), *times))
    keys = append(data, b"".join(struct.pack("<" + fmt, *v) if isinstance(v, tuple)
                                 else struct.pack("<" + fmt, v) for v in values))
    stamp_array = append(data, struct.pack("<II", len(times), stamps))
    key_array = append(data, struct.pack("<II", len(values), keys))
    return struct.pack("<Hh4I", int(len(times) > 1), global_sequence, 1, stamp_array, 1, key_array)


def soften(raw, skin_raw, original, original_skin, metadata):
    data, skin = bytearray(raw), bytearray(skin_raw)
    assert data[:8] == b"MD20\x08\x01\x00\x00" and skin[:4] == b"SKIN"
    assert not metadata["particles"] and not metadata["ribbons"]
    vertices = array(data, 60, 48)
    source_vertices = array(original, 60, 48)
    # Restore the original flat layers exactly; retain the previously added projected ground quad.
    assert len(vertices) == len(source_vertices) + 4
    for index, vertex in enumerate(source_vertices):
        assert vertices[index][:8] == vertex[:8] and vertices[index][12:] == vertex[12:]
        vertices[index] = vertex
    indices, triangles, properties = (array(skin, offset, size) for offset, size in ((4, 2), (12, 2), (20, 4)))
    sections, batches = array(skin, 28, 48), array(skin, 36, 24)
    old_sections = array(original_skin, 28, 48)
    assert len(sections) == len(old_sections) + 1
    sections[:len(old_sections)] = old_sections
    assert metadata["skin"]["batches"][-1][0] == 4

    texture_lookup = [struct.unpack("<H", value)[0] for value in array(data, 128, 2)]
    edge = next(b for b in reversed(metadata["skin"]["batches"][:-1])
                if metadata["textures"][texture_lookup[b[9]]]["filename"].lower().endswith("edgeglow.blp"))
    # A fresh clamp-mode descriptor prevents seams at the translucent tapered tips.
    texture_index = len(array(data, 80, 16))
    texture = bytearray(array(data, 80, 16)[texture_lookup[edge[9]]])
    struct.pack_into("<I", texture, 4, 0)
    replace_array(data, 80, array(data, 80, 16) + [bytes(texture)])
    combo = len(array(data, 128, 2))
    replace_array(data, 128, array(data, 128, 2) + [struct.pack("<H", texture_index)])
    transform = len(array(data, 152, 2))
    replace_array(data, 152, array(data, 152, 2) + [struct.pack("<h", -1)])
    materials = array(data, 112, 4)
    material = len(materials)
    replace_array(data, 112, materials + [struct.pack("<HH", 23, 4)])
    weights = array(data, 88, 20)
    weight = len(weights)
    weights.append(track(data, "H", [round(.72 * 32767)]))
    replace_array(data, 88, weights)
    alpha_combo = len(array(data, 144, 2))
    replace_array(data, 144, array(data, 144, 2) + [struct.pack("<H", weight)])

    bones = array(data, 44, 88)
    bone_lookup = array(data, 120, 2)
    global_sequences = array(data, 20, 4)
    for group, (duration, direction) in enumerate(((5800, 1), (8300, -1))):
        sequence = len(global_sequences)
        global_sequences.append(struct.pack("<I", duration))
        bone_index = len(bones)
        bone_combo = len(bone_lookup)
        bone_lookup.append(struct.pack("<H", bone_index))
        # Native MD20 v264 compressed quaternion, looping continuously on a global clock.
        values = [tuple(round((v + 1) * 32767.5) for v in
                        (0, 0, math.sin(direction * math.tau * t / 16 / 2),
                         math.cos(direction * math.tau * t / 16 / 2))) for t in range(17)]
        empty = struct.pack("<Hh4I", 0, -1, 0, 0, 0, 0)
        rotation = track(data, "4H", values, [round(duration * t / 16) for t in range(17)], sequence)
        bones.append(struct.pack("<iIhHHH", -1, 0x200, 0, 0, 0, 0) + empty + rotation + empty +
                     struct.pack("<3f", 0, 0, 0))
        first_vertex, first_index, first_triangle = len(vertices), len(indices), len(triangles)
        # Two tapered sweeps per clock, flowing in opposite directions. Cross sections tilt in 3D
        # but remain below 0.4 yd. The soft round texture feathers BOTH the width and arc endpoints.
        for arc in range(2):
            start_index = len(indices)
            for step in range(65):
                t = step / 64
                angle = arc * math.pi + group * .9 + t * math.pi * 1.12
                radius = 4.82 - group * .14 + .07 * math.sin(t * math.tau * 1.5 + group)
                height = .16 + group * .06 + .07 * math.sin(t * math.tau + group * 2)
                width = (.18 - group * .035) * (math.sin(math.pi * t) ** .65)
                for side in (-1, 1):
                    r = radius + side * width * .70
                    x, y = r * math.cos(angle), r * math.sin(angle)
                    z = height + side * width * .55
                    uv = (t, (side + 1) / 2)
                    vertices.append(struct.pack("<3f4B4B3f4f", x, y, z, 255, 0, 0, 0,
                                                bone_index, 0, 0, 0, 0, 0, 1, *uv, *uv))
                    indices.append(struct.pack("<H", len(vertices) - 1))
                    properties.append(b"\0\0\0\0")
            for step in range(64):
                base = start_index + step * 2
                triangles.extend(struct.pack("<H", base + i) for i in (0, 1, 2, 2, 1, 3))
        section = len(sections)
        sections.append(struct.pack("<10H7f", 0, 0, first_index, len(vertices) - first_vertex,
                                    first_triangle, len(triangles) - first_triangle, 1, bone_combo, 1, bone_index,
                                    0, 0, .20, 0, 0, .20, math.sqrt(25.25)))
        batches.append(struct.pack("<BbH3h7H", 0, 0, 0, section, section, edge[5], material,
                                   0, 1, combo, 0, alpha_combo, transform))
    replace_array(data, 20, global_sequences)
    replace_array(data, 44, bones)
    replace_array(data, 120, bone_lookup)
    replace_array(data, 60, vertices)
    for offset, rows in ((4, indices), (12, triangles), (20, properties), (28, sections), (36, batches)):
        replace_array(skin, offset, rows)
    struct.pack_into("<7f", data, 160, -5, -5, 0, 5, 5, .5, math.sqrt(50.25))
    assert vertices[:len(source_vertices)] == source_vertices
    assert max(struct.unpack_from("<f", v, 8)[0] for v in vertices) < .4
    return bytes(data), bytes(skin)


def prepare():
    records = []
    previous_plan = common.load(PREVIOUS / "Circle_Assets.json")
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            for identity in CIRCLES:
                models = common.DBC("CreatureModelData", effective.read(r"DBFilesClient\CreatureModelData.dbc")[0])
                member = models.rows[identity]["ModelName"].replace(".mdx", ".m2")
                name = Path(member.replace("\\", "/")).name
                skin_member = member[:-3] + "00.skin"
                raw, skin_raw = effective.read(member)[0], effective.read(skin_member)[0]
                before = ROOT / "Assets/Before" / label / name
                common.publisher.install_bytes(before, raw)
                common.publisher.install_bytes(before.with_name(before.stem + "00.skin"), skin_raw)
                original = PREVIOUS / "Assets/Before" / label / name
                original_skin = original.with_name(original.stem + "00.skin")
                expected = next(r for r in previous_plan if r["label"] == label and r["member"] == member)
                assert common.digest(original) == expected["before_sha256"]
                assert common.sha(raw) == expected["sha256"], "Installed circle drift needs review"
                meta = inspect_model(before)
                result, result_skin = soften(raw, skin_raw, original.read_bytes(), original_skin.read_bytes(), meta)
                after = ROOT / "Assets/After" / label / name
                after_skin = after.with_name(after.stem + "00.skin")
                common.publisher.install_bytes(after, result)
                common.publisher.install_bytes(after_skin, result_skin)
                check = model_contract(dict(path=str(after), skin=str(after_skin)), authored=False)
                assert check["passed"], check
                common.save(after.with_suffix(".contract.json"), check)
                for target_member, old, path in ((member, raw, after), (skin_member, skin_raw, after_skin)):
                    records.append(dict(label=label, member=target_member, path=str(path),
                                        target=str(root / "Data/patch-ZB.mpq"), before_sha256=common.sha(old),
                                        sha256=common.digest(path)))
    common.save(ROOT / "Circle_Assets.json", records)
    print("42 native circle pairs: original ground layers restored, four low moving filaments added", flush=True)


def previews():
    from native.preview import decode_dependencies, posed_geometry
    jobs = []
    folder = ROOT / "Preview"
    texture_root = folder / "DependencyAssets"
    names = ("Telegraph_Fel_Circle_Danger", "Telegraph_Arcane_Circle_Danger")
    with common.Effective(common.CLIENTS["chromiecraft"]) as effective:
        for name in names:
            for version in ("Before", "After"):
                model = ROOT / "Assets" / version / "chromiecraft" / (name + ".m2")
                skin = model.with_name(name + "00.skin")
                meta = inspect_model(model)
                for texture in meta["textures"]:
                    member = texture["filename"]
                    common.publisher.install_bytes(texture_root / member, effective.read(member)[0])
                textures, missing, provenance = decode_dependencies(meta, texture_root, folder / "Decoded")
                assert not missing, missing
                frames = []
                for time in (0, 1200, 2600):
                    meshes = posed_geometry(meta, model.read_bytes(), skin.read_bytes(), time, 0, textures)
                    frames.append(dict(time_ms=time, meshes=meshes, particles=[]))
                output = folder / (name + "_" + version)
                output.mkdir(parents=True, exist_ok=True)
                scene = dict(output=str(output), center=[0, 0, .1], span=7,
                             mode="Native mesh/alpha animation; offline preview, not in-game terrain projection",
                             source_model_id=meta["id"], camera_directions=[[.8, -1, .65], [0, -1, .12], [0, 0, 1]],
                             frames=frames, model=dict(name=name + "_" + version))
                path = output / "scene.json.gz"
                path.write_bytes(gzip.compress(json.dumps(scene).encode(), mtime=0))
                jobs.append(str(path))
    common.save(folder / "jobs.json", jobs)
    print("Native geometry, alpha and animation preview jobs prepared", flush=True)


def verify_animation():
    from native.preview import posed_geometry
    checks = []
    for path in (ROOT / "Assets/After/chromiecraft").glob("*.m2"):
        meta = inspect_model(path)
        raw, skin = path.read_bytes(), path.with_name(path.stem + "00.skin").read_bytes()
        poses = []
        for time in (0, 700, 1800, 5700, 6000, 12000):
            meshes = posed_geometry(meta, raw, skin, time, 0, {})
            points = []
            for mesh in meshes[-2:]:
                # The preview stores the full vertex array per pass; measure only its referenced triangles.
                used = {i for triangle in mesh["triangles"] for i in triangle}
                points += [mesh["positions"][i] for i in sorted(used)]
            assert all(0 <= p[2] < .4 and p[0] * p[0] + p[1] * p[1] <= 25.01 for p in points)
            poses.append(points)
        assert poses[0] != poses[1] != poses[2]
        assert not meta["particles"] and not meta["ribbons"]
        checks.append(dict(model=path.name, moving_past_loop=True, height_below_0_4=True, inside_5yd=True))
    assert len(checks) == 14
    common.save(ROOT / "Animation_Checks.json", checks)


if __name__ == "__main__":
    {"prepare": prepare, "previews": previews, "verify": verify_animation}[sys.argv[1]]()
