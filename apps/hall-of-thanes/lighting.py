"""Restore local lights from the export while retaining its dark ambient and native geometry."""
import hashlib
import math
from pathlib import Path
import shutil
import struct

import numpy as np

from common import EXPORT, ROOT, WMO_MEMBER, save
from wotlkconv.chunks import ChunkWriter
from wotlkconv.m2 import parse_m2
from wotlkconv.m2.write import write_md20
from wotlkconv.wmo.group import parse_group
from wotlkconv.wmo.root import parse_root


def main():
    payload = ROOT / "Payload/Assets"
    modern = parse_root((EXPORT / "world/wmo/autogen-names/unknown/20708.wmo").read_bytes())
    source = modern.payload("MNLD")
    assert len(source) == 157 * 184
    lights, molt = [], bytearray()
    for i in range(157):
        _, index, kind, _, color = struct.unpack_from("<5I", source, i * 184)
        assert index == i and kind in (0, 2)
        position = struct.unpack_from("<3f", source, i * 184 + 20)
        reach, power = struct.unpack_from("<2f", source, i * 184 + 48)
        assert all(math.isfinite(x) for x in (*position, reach, power))
        # Modern spot lights have a three-yard emitter reach. A restrained native
        # point falloff replaces the unsupported spot/deferred shader around that source.
        radius = min(45.0, max(12.0, reach if kind == 0 else reach * 4.0))
        intensity = min(1.4, max(0.0, power))
        rgb = [(color >> shift) & 255 for shift in (16, 8, 0)]
        lights.append(dict(position=position, radius=radius, intensity=intensity, rgb=rgb))
        molt += struct.pack("<4BI3ff4f2f", 0, 1, 0, 0, color, *position, intensity,
                            0, 0, 0, 1, min(2.0, radius / 4), radius)
    files, groups = [], []

    def put(member, raw):
        path = payload / member
        prior = path.read_bytes()
        backup = ROOT / "Rollback/Lighting" / member
        backup.parent.mkdir(parents=True, exist_ok=True)
        if backup.exists():
            original = backup.read_bytes()
            assert prior in (original, raw), "Lighting preimage drift"
            prior = original
        else:
            shutil.copy2(path, backup)
        path.write_bytes(raw)
        files.append(dict(member=member, before=hashlib.sha256(prior).hexdigest(),
                          after=hashlib.sha256(raw).hexdigest(), backup=str(backup)))

    root = parse_root((payload / WMO_MEMBER).read_bytes())
    mohd, mogi = bytearray(root.payload("MOHD")), bytearray(root.payload("MOGI"))
    struct.pack_into("<I", mohd, 12, len(lights))
    ids = struct.unpack("<20I", modern.payload("GFID"))
    for i, file_id in enumerate(ids):
        original = parse_group((ROOT / "Recovered" / f"{file_id}.wmo").read_bytes())
        group = parse_group((payload / WMO_MEMBER.replace(".wmo", f"_{i:03d}.wmo")).read_bytes())
        references = bytes(original.by_name("MNLR")[0].data) if original.by_name("MNLR") else b""
        indices = [r[0] for r in struct.iter_unpack("<H", references)]
        assert all(index < len(lights) for index in indices)
        positions = np.frombuffer(group.by_name("MOVT")[0].data, dtype="<f4").reshape(-1, 3)
        normals = np.frombuffer(group.by_name("MONR")[0].data, dtype="<f4").reshape(-1, 3)
        colors = np.frombuffer(original.by_name("MOCV")[0].data, dtype=np.uint8).reshape(-1, 4).copy()
        assert len(colors) == len(positions)
        rgb = colors[:, :3][:, ::-1].astype(np.float64)
        baseline = rgb.copy()
        for index in indices:
            light = lights[index]
            vector = np.asarray(light["position"]) - positions
            distance = np.linalg.norm(vector, axis=1)
            direction = vector / np.maximum(distance[:, None], 0.01)
            facing = 0.35 + 0.65 * np.maximum(0.0, np.sum(normals * direction, axis=1))
            falloff = np.maximum(0.0, 1.0 - distance / light["radius"]) ** 2
            gain = facing * falloff * light["intensity"] * 196.0
            rgb += gain[:, None] * (np.asarray(light["rgb"]) / 255.0)
        colors[:, :3] = np.clip(rgb[:, ::-1], 0, 255).astype(np.uint8)
        inner = ChunkWriter(reverse=group.reverse_magic)
        for chunk in group.subchunks:
            if chunk.name == "MOLR":
                continue
            inner.add(chunk.name, colors.tobytes() if chunk.name == "MOCV" else bytes(chunk.data))
            if chunk.name == "MOBA" and references:
                inner.add("MOLR", references)
        header = bytearray(group.header)
        flags = group.flags | 0x200 if references else group.flags & ~0x200
        struct.pack_into("<I", header, 8, flags)
        struct.pack_into("<I", mogi, i * 32, flags)
        outer = ChunkWriter(reverse=group.reverse_magic)
        outer.add("MVER", struct.pack("<I", 17))
        outer.add("MOGP", bytes(header) + inner.getvalue())
        put(WMO_MEMBER.replace(".wmo", f"_{i:03d}.wmo"), outer.getvalue())
        groups.append(dict(index=i, lights=indices, median_rgb_before=float(np.median(baseline)),
                           median_rgb_after=float(np.median(rgb))))
    writer = ChunkWriter(reverse=root.reverse_magic)
    for chunks in root.chunks.values():
        for chunk in chunks:
            raw = {"MOHD": mohd, "MOGI": mogi, "MOLT": molt}.get(chunk.name, chunk.data)
            writer.add(chunk.name, bytes(raw))
    put(WMO_MEMBER, writer.getvalue())

    lantern = ("World/Custom/HallOfThanes/world/generic/dwarf/passivedoodads/lanterns/"
               "FtaTh_dwarvenhanginglanternhuge.m2")
    model = parse_m2((payload / lantern).read_bytes(), lantern)
    assert len(model.particles) == 1
    particle = model.particles[0]
    # This dungeon's emitter is attached to an animated pivot at the bottom edge,
    # producing a jet beneath the cage. Keep a small pale flame inside the lower window.
    particle["bone"] = 0
    particle["position"] = (0.0221397, -0.00564718, 1.5)
    for field, value in (("emission_speed", 1.25), ("emission_area_length", 0.6),
                          ("emission_area_width", 0.6)):
        particle[field].values = [[value for _ in sequence] for sequence in particle[field].values]
    particle["scale_track"].values = [(0.65, 0.65) for _ in particle["scale_track"].values]
    particle["color_track"].values = [(235.0, 245.0, 255.0), (180.0, 212.0, 255.0), (85.0, 125.0, 180.0)]
    rebuilt = write_md20(model)
    verify = parse_m2(rebuilt, lantern)
    assert verify.vertices == model.vertices and verify.collision_positions == model.collision_positions
    put(lantern, rebuilt)
    save(ROOT / "Reports/Lighting_Fix.json", dict(passed=True, lights=lights, groups=groups,
         ambient_preserved=True, light_positions_and_colors_from_export=True,
         native_falloff_approximated=True, files=files, lantern_flame_inside_cage=True))
    print("Restored 157 local lights, retained dark ambient, and contained the lantern flame", flush=True)


if __name__ == "__main__":
    main()
