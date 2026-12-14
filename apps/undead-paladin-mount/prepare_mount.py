"""Prepare native mount assets and append-only DBC records from the supplied archive."""
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

from PIL import Image
import numpy as np

REPO = Path(__file__).resolve().parents[2]
APP = Path(__file__).parent
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Undead_Paladin_Mount_20261011")
TOOLS = Path(r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
sys.path.insert(0, str(TOOLS))
from native_io import DBC
from native_model import geometry, skinned_positions
from pack_texture import pack

PREFIX = "Creature/Custom/UndeadPaladinMount/"
VARIANTS = (
    ("undeadpaladinmount_sencilla", "ForsakenWarhorse", 49000, 999120),
    ("undeadpaladinmount", "ForsakenCharger", 49001, 999121),
)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    assert path.read_bytes() == raw


def texture_check(raw):
    assert raw[:4] == b"BLP2" and raw[8] == 2
    width, height = struct.unpack_from("<II", raw, 12)
    assert 0 < width <= 1024 and 0 < height <= 1024
    assert width & (width - 1) == height & (height - 1) == 0
    assert raw[10] in (0, 1, 7)
    stride = 8 if raw[10] == 0 else 16
    offsets = struct.unpack_from("<16I", raw, 20)
    sizes = struct.unpack_from("<16I", raw, 84)
    for level, (offset, size) in enumerate(zip(offsets, sizes)):
        if not offset:
            assert size == 0
            continue
        w, h = max(1, width >> level), max(1, height >> level)
        assert size == max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * stride
        assert 148 <= offset and offset + size <= len(raw)
    assert sum(bool(value) for value in offsets) == 1 + int(math.log2(max(width, height)))
    return dict(width=width, height=height, alpha_depth=raw[9], alpha_encoding=raw[10], mipmaps=True)


def model_check(raw, skin):
    assert raw[:8] == b"MD20\x08\x01\0\0" and skin[:4] == b"SKIN"
    assert struct.unpack_from("<I", raw, 68)[0] == 1
    vertices, indices, triangles, sections, batches = geometry(raw, skin)
    assert vertices and indices and triangles and len(triangles) % 3 == 0
    assert max(indices) < len(vertices) and max(triangles) < len(indices)
    assert all(math.isfinite(value) for vertex in vertices for value in vertex[:3] + vertex[11:])
    bone_count = struct.unpack_from("<I", raw, 44)[0]
    assert all(sum(vertex[3:7]) == 255 and all(bone < bone_count for bone in vertex[7:11])
               for vertex in vertices)
    material_count = struct.unpack_from("<I", raw, 112)[0]
    assert all(batch[3] < len(sections) and batch[6] < material_count for batch in batches)
    assert all(section[4] + section[5] <= len(triangles) for section in sections)
    animation_count, animation_offset = struct.unpack_from("<II", raw, 28)
    animations = [struct.unpack_from("<HHI", raw, animation_offset + index * 64)
                  for index in range(animation_count)]
    for animation in (0, 4, 5, 94):
        sequence = next(i for i, row in enumerate(animations) if row[:2] == (animation, 0))
        positions = skinned_positions(raw, skin, 300, sequence, min(300, animations[sequence][2] - 1))
        assert np.isfinite(positions).all() and np.abs(positions).max() < 20
    count, offset = struct.unpack_from("<II", raw, 256)
    events = []
    for index in range(count):
        at = offset + index * 36
        name = raw[at:at + 4].decode("ascii")
        entries, descriptors = struct.unpack_from("<II", raw, at + 28)
        for animation in range(entries):
            n, o = struct.unpack_from("<II", raw, descriptors + animation * 8)
            assert o + n * 4 <= len(raw)
            if n:
                times = struct.unpack_from("<" + "I" * n, raw, o)
                assert max(times) <= animations[animation][2]
        events.append(name)
    assert {"$FL0", "$FL1", "$FR0", "$FR1", "$FSD", "$FD1"} <= set(events)
    attachments, at = struct.unpack_from("<II", raw, 240)
    saddle = next(struct.unpack_from("<3f", raw, at + index * 40 + 8)
                  for index in range(attachments) if struct.unpack_from("<I", raw, at + index * 40)[0] == 0)
    assert 1.5 < saddle[2] < 2.5
    return dict(vertices=len(vertices), triangles=len(triangles) // 3, animations=animation_count,
                skin_valid=True, animated_geometry_valid=True, sound_events=events, saddle_height=saddle[2])


def main():
    inspection = json.loads((ROOT / "Inspection.json").read_text(encoding="utf-8"))
    donor = next(row for row in inspection["referenced_mounts"] if row["creature"]["CreatureID"] == 28302)
    assert donor["model"]["SoundID"] == 2656 and donor["sound"]["SoundFootstepID"] == 10
    additions = {"CreatureModelData": [], "CreatureDisplayInfo": []}
    report = []
    with ZipFile(r"G:\WoW Stuff\UndeadPaladinMount.zip") as archive:
        for source, name, model_id, display_id in VARIANTS:
            original = archive.read("UndeadPaladinMount/" + source + ".m2")
            skin = archive.read("UndeadPaladinMount/" + source + "00.skin")
            proof = model_check(original, skin)
            raw = bytearray(original)
            texture_count, texture_offset = struct.unpack_from("<II", raw, 80)
            assert texture_count == 2
            textures = []
            allowed = set()
            for index in range(texture_count):
                at = texture_offset + index * 16
                kind, flags, length, offset = struct.unpack_from("<4I", raw, at)
                assert kind == 0
                old = original[offset:offset + length].rstrip(b"\0").decode("utf-8")
                suffix = "Body" if index == 0 else "Glow"
                member = PREFIX + name + "_" + suffix + ".blp"
                texture = archive.read("UndeadPaladinMount/" + old.rsplit("\\", 1)[1])
                authored_proof = {}
                if suffix == "Body":
                    texture, authored_proof = pack(texture, APP / "Artwork" / (name + "_Body.png"))
                texture_proof = dict(**texture_check(texture), **authored_proof)
                put(APP / "assets" / member, texture)
                png = ROOT / "Previews/Textures" / (name + "_" + suffix + ".png")
                png.parent.mkdir(parents=True, exist_ok=True)
                Image.open(APP / "assets" / member).convert("RGBA").save(png)
                encoded = member.replace("/", "\\").encode("utf-8") + b"\0"
                struct.pack_into("<II", raw, at + 8, len(encoded), len(raw))
                raw.extend(encoded)
                allowed.update(range(at + 8, at + 16))
                textures.append(dict(member=member, sha256=sha256(texture).hexdigest(), **texture_proof))
            assert all(raw[index] == value for index, value in enumerate(original) if index not in allowed)
            put(APP / "assets" / (PREFIX + name + ".m2"), bytes(raw))
            put(APP / "assets" / (PREFIX + name + "00.skin"), skin)
            model = dict(donor["model"], ID=model_id, ModelName=(PREFIX + name + ".mdx").replace("/", "\\"),
                         MountHeight=proof["saddle_height"])
            bounds = struct.unpack_from("<6f", original, 160)
            for field, value in zip(("GeoBoxMinX", "GeoBoxMinY", "GeoBoxMinZ",
                                     "GeoBoxMaxX", "GeoBoxMaxY", "GeoBoxMaxZ"), bounds):
                model[field] = value
            display = dict(donor["display"], ID=display_id, ModelID=model_id, SoundID=0,
                           CreatureModelScale=1.0, **{"TextureVariation[0]": "", "TextureVariation[1]": "",
                                                     "TextureVariation[2]": ""})
            additions["CreatureModelData"].append(model)
            additions["CreatureDisplayInfo"].append(display)
            report.append(dict(name=name, display_id=display_id, model_id=model_id, sound_data=2656,
                               member=PREFIX + name + ".m2", textures=textures, **proof))
    for name, rows in additions.items():
        table = DBC(name, (ROOT / "Before/DBCs/chromie" / (name + ".dbc")).read_bytes())
        for row in rows:
            assert row["ID"] not in table.rows
            table.put(row)
        table.verify_preserved()
        put(ROOT / "Prepared/DBCs" / (name + ".dbc"), table.encode())
    save(APP / "additions.json", additions)
    save(ROOT / "Assets.json", dict(models=report, original_geometry_uv_alpha_preserved=True,
                                    existing_animation_sound_events_preserved=True, passed=True,
                                    client_visual_and_listening_verified=False))
    print(json.dumps(dict(native_models=2, assets=8, dbc_tables=2, passed=True)))


if __name__ == "__main__":
    main()
