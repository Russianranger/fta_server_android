"""Native projected circle ground pass plus a raised, independently rendered animated perimeter."""
from pathlib import Path
import math
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Finale_20261010")
SWIRL = r"World\SpellTelegraphs\Textures\SwirlCore.blp"
CIRCLES = (972800, 972801, 972802, 972803, 972804, 972805, 972806,
           972811, 972815, 972827, 972830, 972833, 972836, 972839)


def array(data, offset, stride):
    count, start = struct.unpack_from("<II", data, offset)
    assert start + count * stride <= len(data)
    return [bytes(data[start + i * stride:start + (i + 1) * stride]) for i in range(count)]


def replace_array(data, offset, rows):
    while len(data) % 4:
        data.append(0)
    start = len(data)
    data.extend(b"".join(rows))
    struct.pack_into("<II", data, offset, len(rows), start)


def project(raw, skin_raw, model):
    from sequence_contract import repair
    data, skin = bytearray(raw), bytearray(skin_raw)
    assert data[:8] == b"MD20\x08\x01\x00\x00" and skin[:4] == b"SKIN"
    assert not model["particles"] and not model["ribbons"]
    vertices = array(data, 60, 48)
    indices = array(skin, 4, 2)
    triangles = array(skin, 12, 2)
    properties = array(skin, 20, 4)
    sections = array(skin, 28, 48)
    batches = array(skin, 36, 24)
    texture_lookup = [struct.unpack("<H", row)[0] for row in array(data, 128, 2)]
    edge_batches = [b for b in model["skin"]["batches"]
                    if model["textures"][texture_lookup[b[9]]]["filename"].lower().endswith("edgeglow.blp")]
    # Arcane art also uses EdgeGlow for inner glyphs. Choose the outer ring, never the first filename hit.
    edge_batch = next(b for b in reversed(edge_batches)
                      if abs(model["skin"]["submeshes"][b[3]][16] - 5.0) < 0.001)
    section_index = edge_batch[3]
    section = list(struct.unpack("<10H7f", sections[section_index]))
    assert section[2] + section[3] <= len(indices)
    changed = set()
    # Turn the original annulus into a low, wavy wall. Its UV scroll/color/alpha tracks stay untouched.
    # Native non-projected material renders the perimeter even with projectedTextures=0.
    for index in range(section[2], section[2] + section[3]):
        vertex_index = struct.unpack("<H", indices[index])[0]
        vertex = bytearray(vertices[vertex_index])
        x, y, z = struct.unpack_from("<3f", vertex)
        radius = math.hypot(x, y)
        angle = math.atan2(y, x)
        assert 4.0 <= radius <= 5.00001
        height = 0.20 + max(0.0, min(1.0, (5.0 - radius) / 0.05)) * 0.75
        height += 0.12 * (1.0 + math.sin(3.0 * angle))
        struct.pack_into("<f", vertex, 8, height)
        vertices[vertex_index] = bytes(vertex)
        changed.add(vertex_index)
    for i in (12, 15):
        section[i] = 0.55
    section[16] = math.hypot(5.0, 1.3)
    sections[section_index] = struct.pack("<10H7f", *section)
    # Use the installed circular alpha texture as a planar projected pass. No wrapping or animated
    # UV transform: native 12340 projection replaces texture matrices and needs affine primary UVs.
    # Native Frost Trap (13810, frosttrap_aura.m2) and SummonPet_Cast_Impact_Base both use this
    # single-sampler projected batch flag/shader pair. The trap's frozen-target mesh is separate.
    texture_index = len(array(data, 80, 16))
    encoded = SWIRL.encode("ascii") + b"\0"
    name_offset = len(data)
    data.extend(encoded)
    replace_array(data, 80, array(data, 80, 16) + [struct.pack("<4I", 0, 0, len(encoded), name_offset)])
    combo_index = len(array(data, 128, 2))
    replace_array(data, 128, array(data, 128, 2) + [struct.pack("<H", texture_index)])
    transform_index = len(array(data, 152, 2))
    replace_array(data, 152, array(data, 152, 2) + [struct.pack("<h", -1)])
    first_vertex, first_index, first_triangle = len(vertices), len(indices), len(triangles)
    # The swirl's alpha stays inside this square; the original 5-yard wall is the exact damage boundary.
    half = 5.0
    for x, y, u, v in ((-half, -half, 0, 0), (half, -half, 1, 0),
                       (-half, half, 0, 1), (half, half, 1, 1)):
        vertices.append(struct.pack("<3f4B4B3f4f", x, y, 0.06, 255, 0, 0, 0,
                                    0, 0, 0, 0, 0, 0, 1, u, v, u, v))
        indices.append(struct.pack("<H", first_vertex + len(indices) - first_index))
        properties.append(b"\0\0\0\0")
    triangles += [struct.pack("<H", first_index + v) for v in (0, 1, 2, 2, 1, 3)]
    new_section = len(sections)
    sections.append(struct.pack("<10H7f", 0, 0, first_index, 4, first_triangle, 6, 1, 0, 1, 0,
                                0, 0, 0.06, 0, 0, 0.06, math.sqrt(50.0)))
    batches.append(struct.pack("<BbH3h7H", 4, 0, 0, new_section, new_section, edge_batch[5],
                               edge_batch[6], 0, 1, combo_index, 0, edge_batch[11], transform_index))
    # Keep the raised rim visible from either side. All other existing materials are preserved.
    materials = array(data, 112, 4)
    flags, blend = struct.unpack("<HH", materials[edge_batch[6]])
    materials[edge_batch[6]] = struct.pack("<HH", flags | 4, blend)
    replace_array(data, 112, materials)
    replace_array(data, 60, vertices)
    for offset, rows in ((4, indices), (12, triangles), (20, properties), (28, sections), (36, batches)):
        replace_array(skin, offset, rows)
    struct.pack_into("<7f", data, 160, -5.0, -5.0, 0.0, 5.0, 5.0, 1.3, math.sqrt(51.69))
    original_vertices = array(raw, 60, 48)
    for i, before in enumerate(original_vertices):
        after = vertices[i]
        assert after[:8] == before[:8] and after[12:] == before[12:]
        assert i in changed or after == before
    assert b"".join(triangles[:len(array(skin_raw, 12, 2))]) == b"".join(array(skin_raw, 12, 2))
    # The old one-slot lookup cannot terminate a missing-animation search. Keep all sequence tracks;
    # rebuild only their native hash index using the same contract as the production converter.
    return repair(bytes(data)), bytes(skin)


def prepare():
    sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualIntelligence")
    from native.inspector import inspect_model
    from native_contract import model_contract
    records = []
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            displays = common.DBC("CreatureDisplayInfo", effective.read(r"DBFilesClient\CreatureDisplayInfo.dbc")[0])
            models = common.DBC("CreatureModelData", effective.read(r"DBFilesClient\CreatureModelData.dbc")[0])
            for identity in CIRCLES:
                member = models.rows[displays.rows[identity]["ModelID"]]["ModelName"].replace(".mdx", ".m2")
                raw, source = effective.read(member)
                skin_member = member[:-3] + "00.skin"
                raw_skin = effective.read(skin_member)[0]
                before = ROOT / "Assets/Before" / label / Path(member.replace("\\", "/")).name
                common.publisher.install_bytes(before, raw)
                common.publisher.install_bytes(before.with_name(before.stem + "00.skin"), raw_skin)
                model = inspect_model(before)
                result, result_skin = project(raw, raw_skin, model)
                after = ROOT / "Assets/After" / label / before.name
                after_skin = after.with_name(after.stem + "00.skin")
                common.publisher.install_bytes(after, result)
                common.publisher.install_bytes(after_skin, result_skin)
                check = inspect_model(after)
                contract = model_contract(dict(path=str(after), skin=str(after_skin)), authored=False)
                assert contract["passed"], contract
                assert check["geometry"]["vertices"] == model["geometry"]["vertices"] + 4
                assert check["skin"]["batches"][-1][0] & 4
                assert all(not (b[0] & 4) for b in check["skin"]["batches"][:-1])
                for name, old, path in ((member, raw, after), (skin_member, raw_skin, after_skin)):
                    records.append(dict(label=label, member=name, path=str(path),
                                        target=str(root / "Data/patch-ZB.mpq"),
                                        before_sha256=common.sha(old), sha256=common.digest(path)))
                common.save(after.with_suffix(".contract.json"), contract)
    common.save(ROOT / "Circle_Assets.json", records)
    print("Prepared 14 projected/3D circle pairs for all three clients; original textures and alpha unchanged")


if __name__ == "__main__":
    prepare()
