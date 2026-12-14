"""Tune private emitter tracks, preserving all surface textures and native UVs."""
import struct
from repair import ROOT, REPO, PRIOR, common, body, array, emitters
from pathlib import Path

TUNING = {
    901101: (.45, .8, (55, 190, 15)),
    901107: (.45, .9, (240, 95, 20)),
    902143: (.45, .9, (240, 95, 20)),
    939202: (.4, .75, None),
    939343: (.45, .85, (240, 85, 15)),
    939344: (.6, 1., (240, 95, 20)),
    939345: (.75, 1., None),
}


class Edit:
    def __init__(self, source):
        self.source = source
        self.data = bytearray(source)
        self.changes = {}

    def patch(self, offset, data, why):
        if offset in self.changes:
            assert self.data[offset:offset + len(data)] == data, "Shared track changed twice inconsistently"
            return
        assert offset + len(data) <= len(self.source)
        self.changes[offset] = dict(offset=offset, before=self.source[offset:offset + len(data)].hex(),
                                    after=data.hex(), purpose=why)
        self.data[offset:offset + len(data)] = data

    def append(self, data):
        self.data += b"\0" * (-len(self.data) % 4)
        offset = len(self.data)
        self.data += data
        return offset

    def verify(self):
        restored = bytearray(self.data[:len(self.source)])
        for patch in self.changes.values():
            at = patch["offset"]
            after, before = bytes.fromhex(patch["after"]), bytes.fromhex(patch["before"])
            assert self.data[at:at + len(after)] == after
            restored[at:at + len(before)] = before
        assert restored == self.source


def add(plan, member, raw, before=None):
    path = ROOT / "Payload/assets" / member.replace("\\", "/")
    common.publisher.install_bytes(path, raw)
    plan.append(dict(member=member, path=str(path), before_sha256=common.sha(before) if before else None,
                     sha256=common.sha(raw)))


def felwake(model, edit, plan):
    """Keep the original emitter and omit only the camera-facing haze draw at the guard."""
    assert len(model["particles"]) == 1
    assert edit.data == edit.source
    assert len(model["skins"]) == 1
    source = Path(model["skins"][0]["path"]).read_bytes()
    skin = Edit(source)
    _, sections = array(source, 28, "10H7f")
    _, batches = array(source, 36, "BB11H")
    _, indices = array(source, 4, "H")
    _, vertices = array(edit.source, 60, "3f4B4B3f4f")
    # Four vertices on the guard's billboard bone, not either blade-effect layer.
    assert len(sections) == 4 and sections[1][2:6] == (1450, 4, 3168, 6)
    haze = [vertices[indices[i][0]] for i in range(1450, 1454)]
    assert all(abs(v[0] - .395833) < .00001 and v[3] == 255 and v[7] == 0 for v in haze)
    assert len(batches) == 4 and batches[2][3:5] == (1, 1)
    kept = [batch for batch in batches if batch[3] != 1]
    assert len(kept) == 3 and {batch[3] for batch in kept} == {0, 2, 3}
    offset = skin.append(b"".join(struct.pack("<BB11H", *batch) for batch in kept))
    skin.patch(36, struct.pack("<II", len(kept), offset), "Hide only the guard haze billboard draw")
    skin.verify()
    assert array(skin.data, 36, "BB11H")[1] == kept
    add(plan, model["skins"][0]["member"], bytes(skin.data), source)
    return dict(removed_guard_haze_only=True, original_emitter_restored_exact=True,
                blade_green_glow_geometry_and_textures_exact=True, skin_changes=list(skin.changes.values()))


def staff(model, edit, plan):
    """Separate the tip's beam and crystal glow from both ends' circular runes."""
    b = edit.source
    assert len(model["skins"]) == 1
    raw = Path(model["skins"][0]["path"]).read_bytes()
    skin = Edit(raw)
    sub_offset, subs = array(raw, 28, "10H7f")
    batch_offset, batches = array(raw, 36, "BB11H")
    assert len(subs) == 2 and len(batches) == 2 and subs[0][4:6] == (0, 918)
    assert batches[1][3] == 0 and batches[1][6] == 2
    _, index = array(raw, 4, "H")
    _, triangles = array(raw, 12, "H")
    vertex_offset, vertices = array(b, 60, "3f4B4B3f4f")
    beam_vertices = {index[t[0]][0] for t in triangles[:444] + triangles[732:918]}
    assert all(.74 < vertices[v][0] < 1.90 for v in beam_vertices)
    # Split an existing contiguous draw range; no indices, positions or UVs are changed.
    remainder = list(subs[0])
    remainder[4], remainder[5] = 444, 288
    new_subs = [remainder, list(subs[1])]
    for first, count in ((0, 444), (732, 186)):
        beam = list(subs[0])
        beam[4], beam[5] = first, count
        new_subs.append(beam)
    offset = skin.append(b"".join(struct.pack("<10H7f", *s) for s in new_subs))
    skin.patch(28, struct.pack("<II", 4, offset), "Split the tip glow from the circular runes")
    _, tracks = array(b, 88, "5I")
    _, lookup = array(b, 144, "h")
    assert len(tracks) == 1 and lookup == [(0,)]
    time = edit.append(struct.pack("<I", 0))
    key = edit.append(struct.pack("<h", round(32767 * .28)))
    time_array = edit.append(struct.pack("<II", 1, time))
    key_array = edit.append(struct.pack("<II", 1, key))
    track = struct.pack("<Hh4I", 0, -1, 1, time_array, 1, key_array)
    offset = edit.append(struct.pack("<5I", *tracks[0]) + track)
    edit.patch(88, struct.pack("<II", 2, offset), "Append a constant 28% opacity track for the beam")
    # Keep the original weight at index zero. The body's second layer previously had
    # no weight entry, so reserve an explicit unweighted (-1) entry before our new track.
    offset = edit.append(struct.pack("<3h", 0, -1, 1))
    edit.patch(144, struct.pack("<II", 3, offset), "Only the beam batch uses the new opacity")
    _, materials = array(b, 112, "HH")
    assert len(materials) == 3 and materials[2][1] == 4
    new_batches = list(batches)
    for section in (2, 3):
        new_batch = list(batches[1])
        new_batch[3], new_batch[4], new_batch[11] = section, section, 2
        new_batches.append(new_batch)
    offset = skin.append(b"".join(struct.pack("<BB11H", *r) for r in new_batches))
    skin.patch(36, struct.pack("<II", 4, offset), "Separate draws for the softened tip glow")
    skin.verify()
    add(plan, model["skins"][0]["member"], bytes(skin.data), raw)
    return dict(beam_triangles=210, beam_opacity=.28, other_triangles=1208,
                triangle_vertex_uv_bone_arrays_exact=True, skin_changes=list(skin.changes.values()))


def prepare():
    plan, proof, displays = [], [], []
    for model in common.load(ROOT / "Audit/Models.json"):
        identity = model["item"]["entry"]
        original = Path(model["path"]).read_bytes()
        b = body(original)
        edit = Edit(b)
        details = {}
        member = model["member"]
        if identity == 564201:
            details = felwake(model, edit, plan)
        elif identity == 939211:
            details = staff(model, edit, plan)
        else:
            alpha_factor, scale_factor, color = TUNING[identity]
            for particle in model["particles"]:
                at = particle["offset"]
                # Source multi-texture uses 0x10000000; the installed converter only checks 0x10000.
                # Store a plain primary atlas index to avoid falling back to the weapon's diffuse texture.
                edit.patch(at + 22, struct.pack("<H", particle["texture"]), "Use the actual particle atlas")
                edit.patch(at + 4, struct.pack("<I", particle["flags"] & ~0x10000000),
                           "Remove modern packed-multitexture interpretation")
                edit.patch(at + 40, b"\x04", "Native additive-alpha blend honors the texture and age fade")
                edit.patch(at + 42, b"\0\0", "Use the embedded color ramp instead of an unavailable later palette")
                for key, fmt, factor in (("alpha", "h", alpha_factor), ("scale", "2f", scale_factor)):
                    track = particle[key]
                    values = [v * factor for vec in track["values"] for v in vec]
                    values = [round(v) for v in values] if key == "alpha" else values
                    edit.patch(track["offset"], struct.pack("<" + fmt * len(track["values"]), *values),
                               "Reduce particle " + key)
                colors = particle["color"]
                values = []
                for rgb in colors["values"]:
                    if color:
                        brightness = max(rgb) / 255
                        values += [v * brightness for v in color]
                    else:
                        values += [v * .75 for v in rgb]
                edit.patch(colors["offset"], struct.pack("<" + "3f" * len(colors["values"]), *values),
                           "Match the weapon color and soften luminous particles")
            if identity == 901101:
                member = r"Item\ObjectComponents\Weapon\rpr_901101.m2"
                for n, skin in enumerate(model["skins"]):
                    add(plan, member[:-3] + f"{n:02d}.skin", Path(skin["path"]).read_bytes())
            display = dict(model["display"], ParticleColorID=0)
            if identity == 901101:
                display["ModelName[0]"] = "rpr_901101.mdx"
            if display != model["display"]:
                displays.append(dict(before=model["display"], after=display))
            details = dict(alpha_factor=alpha_factor, scale_factor=scale_factor, embedded_palette=color,
                           native_additive_alpha=True, diffuse_fallback_fixed=identity == 939202)
        edit.verify()
        # Exact surface geometry and every original texture binding; none of the BLP alpha planes are edited.
        nv, ov = struct.unpack_from("<II", b, 60)
        assert edit.data[ov:ov + nv * 48] == b[ov:ov + nv * 48]
        suffix = original[8 + len(b):] if original[:4] == b"MD21" else b""
        result = bytes(edit.data)
        if original[:4] == b"MD21":
            result = struct.pack("<4sI", b"MD21", len(edit.data)) + result + suffix
        add(plan, member, result, original if member == model["member"] else None)
        proof.append(dict(item=identity, name=model["item"]["name"], member=member, source=model["member"],
                          before_sha256=common.sha(original), sha256=common.sha(result),
                          edits=list(edit.changes.values()), native_vertices_uv_exact=True,
                          all_blp_alpha_exact=True, **details))
    common.save(ROOT / "Assets.json", plan)
    common.save(ROOT / "Effect_Proof.json", proof)
    common.save(ROOT / "Display_Changes.json", displays)
    print("Prepared", len(plan), "model/skin members;", len(displays), "private display corrections")


if __name__ == "__main__":
    prepare()
