"""Check converted geometry, native icons, texture references and original audio containers."""
import json
from pathlib import Path
import struct
import sys

APP = Path(__file__).resolve().parent
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Lightforged_Warframe_20261012")
sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
from native_model import geometry, skinned_positions
sys.path.insert(0, str(APP.parents[1] / "apps/icon-validation"))
from icon_contract import inspect
from PIL import Image
import numpy as np


def main():
    assets = APP / "assets"
    report = dict(models=[], textures=0, audio=0, icons=[], rendered=False, listening=False)
    for path in sorted(assets.rglob("*.m2")):
        raw = path.read_bytes()
        assert raw[:4] == b"MD20" and struct.unpack_from("<I", raw, 4)[0] in (264, 264 | 0x40000000)
        count, offset = struct.unpack_from("<II", raw, 80)
        for index in range(count):
            kind, _, length, at = struct.unpack_from("<4I", raw, offset + index * 16)
            if kind == 0:
                member = raw[at:at + length].split(b"\0")[0].decode().replace("\\", "/")
                assert (assets / member).is_file(), member
        count = struct.unpack_from("<I", raw, 68)[0]
        model = dict(path=str(path.relative_to(assets)), profiles=count, particles=
            struct.unpack_from("<I", raw, 296)[0], vertices=struct.unpack_from("<I", raw, 60)[0])
        particle_count, particles = struct.unpack_from("<II", raw, 296)
        texture_count = struct.unpack_from("<I", raw, 80)[0]
        for index in range(particle_count):
            at = particles + index * 476
            assert at + 476 <= len(raw)
            assert struct.unpack_from("<H", raw, at + 22)[0] < texture_count
            assert not struct.unpack_from("<I", raw, at + 4)[0] & 0x10000000
            assert raw[at + 40] <= 6
            for field, fmt in ((0x104, "3f"), (0x114, "h"), (0x124, "2f")):
                keys, start = struct.unpack_from("<II", raw, at + field + 8)
                stride = struct.calcsize("<" + fmt)
                assert start + keys * stride <= len(raw)
                values = [struct.unpack_from("<" + fmt, raw, start + j * stride) for j in range(keys)]
                assert all(np.isfinite(value).all() for value in values)
        for profile in range(count):
            skin = path.with_name(path.stem + f"{profile:02}.skin").read_bytes()
            assert skin[:4] == b"SKIN"
            vertices, indices, triangles, sections, batches = geometry(raw, skin)
            assert not indices or max(indices) < len(vertices)
            assert not triangles or max(triangles) < len(indices)
            assert all(np.isfinite(vertex).all() for vertex in vertices)
            assert all(sum(vertex[3:7]) in (0, 255) for vertex in vertices)
            if path.stem == "LightforgedWarframe":
                for section_index in {batch[3] for batch in batches if batch[5] == 5 or batch[6] == 0}:
                    section = sections[section_index]
                    points = np.asarray([vertices[i][:3] for i in indices[section[2]:section[2] + section[3]]])
                    assert np.max(np.linalg.norm(points - section[10:13], axis=1)) <= section[16]
        if path.stem == "LightforgedWarframe":
            count, offset = struct.unpack_from("<II", raw, 28)
            sequences = [(i, *struct.unpack_from("<HHI", raw, offset + i * 64)) for i in range(count)]
            model["animations"] = [dict(index=i, id=aid, variation=variation, duration=duration)
                for i, aid, variation, duration in sequences]
            model["sampled_animations"] = []
            for aid in (0, 4, 5, 37, 39, 41, 42, 94, 124):
                sequence = next((i for i, a, _, _ in sequences if a == aid), None)
                if sequence is not None:
                    positions = skinned_positions(raw, skin, 300, sequence, 300)
                    assert np.isfinite(positions).all()
                    assert np.max(np.abs(positions)) < 100
                    model["sampled_animations"].append(aid)
        report["models"].append(model)
    for path in sorted(assets.rglob("*.blp")):
        with Image.open(path) as texture:
            texture.load()
            assert max(texture.size) <= 2048
        report["textures"] += 1
        if "Icons" in path.parts:
            proof, _ = inspect(path.read_bytes())
            report["icons"].append(dict(path=str(path.relative_to(assets)), proof=proof))
    for path in sorted(assets.rglob("*.ogg")):
        raw = path.read_bytes()
        assert raw[:4] == b"OggS"
        first = raw.find(b"\x01vorbis")
        assert first >= 0 and raw[first + 11] in (1, 2)
        assert struct.unpack_from("<I", raw, first + 12)[0] > 0
        last = raw.rfind(b"OggS")
        assert raw[last + 5] & 4 and struct.unpack_from("<Q", raw, last + 6)[0] > 0
        report["audio"] += 1
    report["passed"] = True
    target = ROOT / "Reports/Asset_Validation.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(dict(passed=True, models=len(report["models"]), textures=report["textures"],
                         sounds=report["audio"], icons=len(report["icons"]))))


if __name__ == "__main__":
    main()
