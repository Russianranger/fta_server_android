"""Repair selection bounds on three private, unanimated World Discovery props."""
import argparse
import math
from pathlib import Path
import struct

import support as s

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\World_Discovery_Clickability_20261014")
TARGETS = {996106: "WD20X_fallen_tree_log", 996107: "WD20X_old_tree_stump", 996110: "WD20X_abandoned_nest"}


def array(raw, at, stride):
    count, offset = struct.unpack_from("<2I", raw, at)
    assert count and offset >= 304 and offset + count * stride <= len(raw), (at, count, offset)
    return count, offset


def positions(raw, at, stride):
    count, offset = array(raw, at, stride)
    result = [struct.unpack_from("<3f", raw, offset + i * stride) for i in range(count)]
    assert all(math.isfinite(v) for point in result for v in point)
    return result


def bounds(points):
    low = [min(p[i] for p in points) for i in range(3)]
    high = [max(p[i] for p in points) for i in range(3)]
    center = [(a + b) / 2 for a, b in zip(low, high)]
    # Native picking measures this radius from the box center, not the model origin.
    radius = max(math.dist(point, center) for point in points) * 1.000001
    assert radius > 0
    return struct.unpack("<7f", struct.pack("<7f", *low, *high, radius))


def encloses(value, points):
    assert all(math.isfinite(v) for v in value) and value[6] > 0
    center = [(value[i] + value[i + 3]) / 2 for i in range(3)]
    assert all(value[i] <= point[i] <= value[i + 3] for point in points for i in range(3))
    assert all(math.dist(point, center) <= value[6] for point in points)


def repair(raw):
    assert raw[:8] == b"MD20\x08\x01\x00\x00", "Only the three native v264 copies are supported"
    assert struct.unpack_from("<I", raw, 16)[0] == 0, "Unexpected animated/billboard flags"
    n_bones, bones = array(raw, 44, 88)
    assert n_bones == 1
    assert struct.unpack_from("<iIh", raw, bones) == (-1, 0, -1)
    for offset in (16, 36, 56):
        assert struct.unpack_from("<Hh4I", raw, bones + offset) == (0, -1, 0, 0, 0, 0), \
            "Do not use rest-pose bounds on an animated model"
    n_sequences, sequences = array(raw, 28, 64)
    assert n_sequences == 1 and struct.unpack_from("<2H", raw, sequences) == (0, 0)
    visible, collision = positions(raw, 60, 48), positions(raw, 224, 12)
    indices, start = array(raw, 216, 2)
    assert indices % 3 == 0
    assert max(struct.unpack_from(f"<{indices}H", raw, start)) < len(collision)
    render = bounds(visible + collision)
    physical = bounds(collision)
    ranges = [(160, 188, render), (188, 216, physical), (sequences + 32, sequences + 60, render)]
    output = bytearray(raw)
    for first, last, value in ranges:
        struct.pack_into("<7f", output, first, *value)
    allowed = {i for first, last, _ in ranges for i in range(first, last)}
    changed = [i for i, (before, after) in enumerate(zip(raw, output)) if before != after]
    assert len(output) == len(raw) and set(changed) <= allowed
    encloses(render, visible + collision)
    encloses(physical, collision)
    return bytes(output), dict(changed_bytes=changed, permitted_ranges=[r[:2] for r in ranges],
        before_render=struct.unpack_from("<7f", raw, 160),
        before_collision=struct.unpack_from("<7f", raw, 188),
        before_sequence=struct.unpack_from("<7f", raw, sequences + 32),
        render_and_sequence=render, collision=physical, geometry_and_all_non_bounds_bytes_exact=True)


def prepare():
    sources = {r["entry"]: r for r in s.load(s.ROOT / "Reports/Assets.json")["models"]}
    plan = dict(assets=[], clients=[], installed=False, rendered_client_tested=False)
    for entry, key in TARGETS.items():
        member = s.PREFIX.replace("/", "\\") + key + ".m2"
        baseline = Path(sources[entry]["model"]).read_bytes()
        assert s.sha(baseline) == sources[entry]["sha256"]
        result, proof = repair(baseline)
        assert repair(result)[0] == result, "Bounds repair must be idempotent"
        path = ROOT / "Payload/Client" / s.PREFIX / (key + ".m2")
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            assert path.read_bytes() == result, "Preserve the reviewed payload"
        else:
            path.write_bytes(result)
        original = ROOT / "Original" / (key + ".m2")
        original.parent.mkdir(parents=True, exist_ok=True)
        if original.exists():
            assert original.read_bytes() == baseline
        else:
            original.write_bytes(baseline)
        plan["assets"].append(dict(entry=entry, member=member, path=str(path), original=str(original),
            before_sha256=s.sha(baseline), sha256=s.sha(result), proof=proof))
    with s.lease("client-archive-write"):
        for label, client in s.CLIENTS.items():
            protected = []
            with s.Effective(client) as effective:
                for row in plan["assets"]:
                    raw, archive = effective.read(row["member"])
                    assert s.sha(raw) == row["before_sha256"], (label, row["member"], "Rebase changed model")
                    assert Path(archive).name.casefold() == "patch-zb.mpq"
                    source = sources[row["entry"]]
                    for path in source["skins"] + source["textures"]:
                        member = str(Path(path).relative_to(s.ROOT / "Payload/Client")).replace("/", "\\")
                        raw, archive = effective.read(member)
                        assert s.sha(raw) == s.digest(path)
                        protected.append(dict(member=member, sha256=s.sha(raw), archive=archive))
                raw, archive = effective.read(r"DBFilesClient\GameObjectDisplayInfo.dbc")
                protected.append(dict(member=r"DBFilesClient\GameObjectDisplayInfo.dbc",
                                      sha256=s.sha(raw), archive=archive))
            plan["clients"].append(dict(label=label, archive=str(client / "Data/patch-ZB.mpq"), protected=protected))
    path = ROOT / "Plan.json"
    assert not path.exists(), "Preserve the reviewed plan"
    s.save(path, plan)
    print("Prepared three model-bound repairs for all three clients; mesh, skins, textures and IDs preserved.")


def verify(plan):
    for row in plan["clients"]:
        with s.Effective(s.CLIENTS[row["label"]]) as effective:
            for asset in plan["assets"]:
                raw, archive = effective.read(asset["member"])
                assert s.sha(raw) == asset["sha256"] and Path(archive).name.casefold() == "patch-zb.mpq"
            for protected in row["protected"]:
                raw, archive = effective.read(protected["member"])
                assert s.sha(raw) == protected["sha256"] and archive == protected["archive"]


def install():
    plan = s.load(ROOT / "Plan.json")
    proof = s.load(ROOT / "Native_Selection_Check.json")
    assert proof["all_passed"] and not plan["installed"]
    assert proof["assets"] == [{k: asset[k] for k in ("entry", "before_sha256", "sha256")}
                               for asset in plan["assets"]], "Selection proof must match the payload"
    with s.lease("client-archive-write"):
        s.publisher.closed(("WoW", "WarcraftXLHost"))
        s.publisher.ROOT = ROOT
        s.publisher.save = lambda relative, value: s.save(ROOT / relative, value)
        for row in plan["clients"]:
            row["receipt"] = s.publisher.publish_archive(row["label"], Path(row["archive"]), plan["assets"])
            s.save(ROOT / "Install_Progress.json", plan)
        verify(plan)
        plan["installed"] = True
        s.save(ROOT / "Installed.json", plan)
    print("Installed and read back all three repairs in all three clients; protected dependencies preserved.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "install", "verify"))
    action = parser.parse_args().action
    if action == "verify":
        verify(s.load(ROOT / "Installed.json"))
    else:
        {"prepare": prepare, "install": install}[action]()
