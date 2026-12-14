"""Deliver fuller airborne wings while proving that geometry and animation bytes are unchanged."""
from hashlib import sha256
from pathlib import Path
import argparse
import struct

import numpy as np

import alignment_release as delivery
from common import Archive, CLIENTS, SERVERS, digest, load, save
from native_model import geometry, track
from wing_assets import SOURCE, TARGET, FLOW_SOURCE, FLOW_TARGET, mips

APP = Path(__file__).resolve().parent
ASSETS = APP / "assets"
REPO = APP.parents[1]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Warframe_Wing_Opacity_20261012")
MODEL = delivery.MODEL


def sources():
    return [p.relative_to(REPO) for p in (
        APP / "wing_assets.py", APP / "refine_assets.py", APP / "opacity_release.py", APP / "README.txt",
        ASSETS / MODEL, ASSETS / TARGET, ASSETS / FLOW_TARGET)]


delivery.ROOT = ROOT
delivery.release.ROOT = ROOT
delivery.sources = sources


def validate():
    checker = delivery.release.module("opacity_asset_validation", "apps/lightforged-warframe/validate_assets.py")
    checker.ROOT = ROOT
    checker.main()
    before = load(ROOT / "Before_Assets.json")
    after = {p.relative_to(ASSETS).as_posix(): digest(p) for p in ASSETS.rglob("*") if p.is_file()}
    assert before.keys() <= after.keys(), "An existing asset was removed"
    changed = sorted(p for p in before if before[p] != after[p])
    added = sorted(after.keys() - before.keys())
    assert changed == sorted((MODEL.as_posix(), TARGET)) and added == [FLOW_TARGET]
    old = (ROOT / "Rollback/Assets" / MODEL).read_bytes()
    new = (ASSETS / MODEL).read_bytes()
    _, materials = struct.unpack_from("<II", new, 112)
    _, textures = struct.unpack_from("<II", new, 80)
    material, descriptor = materials + 6 * 4, textures + 5 * 16 + 8
    assert struct.unpack_from("<HH", old, material) == (0x14, 7)
    assert struct.unpack_from("<HH", new, material) == (0x15, 2)
    allowed = set(range(material, material + 4)) | set(range(descriptor, descriptor + 8))
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(old, new)))
    name = FLOW_TARGET.replace("/", "\\").encode() + b"\0"
    assert new[len(old):] == name
    assert struct.unpack_from("<II", new, descriptor) == (len(name), len(old))
    # The complete original prefix is unchanged outside one material and one texture descriptor.
    # This includes all vertices, normals, weights, UVs, bones, visibility and animation tracks.
    for i in range(4):
        skin = (ASSETS / MODEL).with_name(MODEL.stem + f"{i:02}.skin").read_bytes()
        _, _, _, _, batches = geometry(new, skin)
        _, lookup = struct.unpack_from("<II", new, 128)
        users = []
        for b in batches:
            indices = struct.unpack_from("<" + str(b[8]) + "H", new, lookup + b[9] * 2)
            if 5 in indices or b[6] == 6:
                assert (b[2], b[5], b[6], indices, b[12]) == (0x4014, 5, 6, (4, 5), 2)
                users.append(b)
        assert len(users) == 1
    original = mips((ASSETS / SOURCE).read_bytes())
    previous = mips((ROOT / "Rollback/Assets" / TARGET).read_bytes())
    current = mips((ASSETS / TARGET).read_bytes())
    assert len(original) == len(previous) == len(current) == 9
    for a, b, c in zip(original, previous, current):
        a, b, c = np.asarray(a), np.asarray(b), np.asarray(c)
        assert np.array_equal(b[:, :, :3], c[:, :, :3]), "Feather colours changed"
        assert np.array_equal(a[:, :, 3] == 0, c[:, :, 3] == 0), "Transparent gaps changed"
        assert np.all(c[:, :, 3] >= b[:, :, 3]), "A feather became fainter"
    alpha = np.asarray(current[0])[:, :, 3]
    assert np.any(alpha == 0) and np.any((alpha > 0) & (alpha < 255)), "Soft edges were lost"
    original_flow = (ASSETS / FLOW_SOURCE).read_bytes()
    new_flow = (ASSETS / FLOW_TARGET).read_bytes()
    assert len(new_flow) == len(original_flow) and new_flow[:148] == original_flow[:148]
    offsets = struct.unpack_from("<16I", original_flow, 20)
    sizes = struct.unpack_from("<16I", original_flow, 84)
    for offset, size in zip(offsets, sizes):
        for at in range(offset, offset + size, 16):
            assert new_flow[at + 8:at + 16] == original_flow[at + 8:at + 16], "A colour block changed"
    for a, b in zip(mips(original_flow), mips(new_flow)):
        a, b = np.asarray(a), np.asarray(b)
        assert np.array_equal(a[:, :, :3], b[:, :, :3]) and np.all(b[:, :, 3] == 255)
    _, transforms = struct.unpack_from("<II", new, 96)
    samples = []
    for elapsed in (0, 417, 833, 1666, 2500, 3333, 4166):
        uv = track(new, transforms + 60, "3f", elapsed)
        assert np.array_equal(uv, track(old, transforms + 60, "3f", elapsed))
        assert np.allclose(uv, track(new, transforms + 60, "3f", elapsed + 3333))
        samples.append(dict(time_ms=elapsed, uv_translation=uv.tolist()))
    assert samples[0]["uv_translation"] != samples[2]["uv_translation"]
    save(ROOT / "Asset_Scope.json", dict(before=before, after=after, changed=changed, added=added))
    save(ROOT / "Reports/Opacity.json", dict(passed=True, rendered=False, changed=changed, added=added,
        geometry_bones_uvs_visibility_and_animation_bytes_exact=True, all_four_skins_byte_exact=True,
        source_texture_files_unchanged=True, feather_rgb_and_transparent_gaps_exact=True,
        secondary_rgb_blocks_exact=True, feather_mips=9, flow_mips=9, native_blend=2,
        depth_testing_enabled=True, motion_samples=samples, uv_loop_ms=3333,
        other_assets_unchanged=len(before) - len(changed)))
    print("Opacity checked: fuller feathers, exact flowing colours, unchanged geometry and animation bytes")


def prepare():
    assert not (ROOT / "Plan.json").exists()
    assert load(ROOT / "Reports/Opacity.json")["passed"]
    scope = load(ROOT / "Asset_Scope.json")
    plan = dict(archives=[], protected=[], installed=False, client_assets_only=True)
    for key, client in CLIENTS.items():
        path = client / "Data/patch-ZB.mpq"
        entries = []
        with Archive(path) as archive, delivery.release.effective.Effective(client) as effective:
            for member in scope["changed"] + scope["added"]:
                name = member.replace("/", "\\")
                previous = archive.read(name) if archive.has(name) else None
                expected = scope["before"].get(member)
                assert (sha256(previous).hexdigest() if previous is not None else None) == expected
                if previous is not None:
                    assert effective.read(name)[0] == previous, "An archive shadows the updated asset"
                else:
                    assert not any(a.has(name) for _, a in effective.archives), "New texture path collision"
                staged, backup = ROOT / "Staged" / key / member, ROOT / "Rollback/Archives" / key / member
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes((ASSETS / member).read_bytes())
                if previous is not None:
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    backup.write_bytes(previous)
                entries.append(dict(member=name, path=str(staged), backup=str(backup),
                    before=expected, after=digest(staged)))
        plan["archives"].append(dict(key=key, target=str(path), entries=entries,
            stamp=[path.stat().st_size, path.stat().st_mtime_ns]))
        for relative in ("Wow.exe", "WarcraftXL.dll", "WTF/Config.wtf"):
            path = client / relative
            if path.is_file():
                plan["protected"].append(dict(path=str(path), sha256=digest(path)))
    plan["source_hashes"] = {p.as_posix(): digest(REPO / p) for p in sources()}
    save(ROOT / "Plan.json", plan)
    print("Prepared two replacements and one new wing texture for each of the three clients")


def verify():
    plan = load(ROOT / "Plan.json")
    assert plan["installed"]
    assets = load(ROOT / "Asset_Scope.json")["after"]
    for client in CLIENTS.values():
        with delivery.release.effective.Effective(client) as effective:
            for member, value in assets.items():
                assert sha256(effective.read(member.replace("/", "\\"))[0]).hexdigest() == value
    for server in SERVERS.values():
        for path in sources():
            assert digest(server / "Source/AzerothCore" / path) == digest(REPO / path)
    runtime_settings = []
    for row in plan["protected"]:
        current = digest(row["path"])
        if current != row["sha256"] and Path(row["path"]).name.lower() == "config.wtf":
            runtime_settings.append(dict(path=row["path"], before=row["sha256"], current=current))
        else:
            assert current == row["sha256"], row["path"]
    save(ROOT / "Reports/Installed_Verification.json", dict(passed=True, clients=3,
        assets_per_client=len(assets), source_mirrors=3, rendered=False,
        runtime_settings_changed_after_install=runtime_settings))
    print(f"All {len(assets)} assets match in three clients; all three source mirrors verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "prepare", "install", "source-sync", "verify"))
    actions = dict(validate=validate, prepare=prepare, install=delivery.install,
        **{"source-sync": delivery.source_sync}, verify=verify)
    actions[parser.parse_args().action]()
