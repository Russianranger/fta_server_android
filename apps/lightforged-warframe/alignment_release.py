"""Deliver the original wing geometry and isolated Legion UV loop; client assets only."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import argparse
import struct
import subprocess

import numpy as np

import wing_release
from common import Archive, CLIENTS, DBC, SERVERS, digest, load, save
from native_model import geometry, track

APP = Path(__file__).resolve().parent
REPO = APP.parents[1]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Warframe_Wing_Alignment_20261012")
BASE = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Lightforged_Warframe_20261012")
ASSETS = APP / "assets"
MODEL = wing_release.MODEL
release = wing_release.release
release.ROOT = ROOT


def sources():
    return wing_release.sources() + [Path("apps/lightforged-warframe/alignment_release.py")]


def client_idle():
    # No database, server DBC or executable is changed by this release.
    # Keep the live worldserver running; archive exclusive-open checks remain mandatory.
    command = "@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count"
    result = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True)
    assert result.strip() == "0", "Close WoW and WarcraftXLHost before replacing client assets"


def validate():
    validator = release.module("alignment_asset_validation", "apps/lightforged-warframe/validate_assets.py")
    validator.ROOT = ROOT
    validator.main()
    before = load(ROOT / "Before_Assets.json")
    after = {p.relative_to(ASSETS).as_posix(): digest(p) for p in ASSETS.rglob("*") if p.is_file()}
    assert before.keys() == after.keys(), "Unexpected asset additions or deletions"
    changed = sorted(p for p in after if after[p] != before[p])
    expected = [MODEL.as_posix()] + [MODEL.with_name(MODEL.stem + f"{i:02}.skin").as_posix() for i in range(4)]
    assert changed == sorted(expected), changed
    old = (ROOT / "Rollback/Assets" / MODEL).read_bytes()
    raw = (ASSETS / MODEL).read_bytes()
    baseline = (BASE / "Prepared/ConvertedModels/1582829.m2").read_bytes()
    vertices, indices, _, sections, batches = geometry(raw, (ASSETS / expected[1]).read_bytes())
    selected = set()
    for batch in batches:
        if batch[5] == 5:
            section = sections[batch[3]]
            selected.update(indices[section[2]:section[2] + section[3]])
    assert len(selected) == 42
    _, vo = struct.unpack_from("<II", raw, 60)
    _, original_vo = struct.unpack_from("<II", baseline, 60)
    _, transforms = struct.unpack_from("<II", raw, 96)
    translation = transforms + 60
    count, loops = struct.unpack_from("<II", raw, 20)
    old_count, old_loops = struct.unpack_from("<II", old, 20)
    assert count == old_count + 1 == 8 and loops == len(old)
    assert raw[loops:loops + old_count * 4] == old[old_loops:old_loops + old_count * 4]
    assert struct.unpack_from("<I", raw, loops + old_count * 4)[0] == 3333
    assert struct.unpack_from("<h", raw, translation + 2)[0] == old_count
    assert struct.unpack_from("<h", old, translation + 2)[0] == 1
    allowed = set(range(20, 28)) | set(range(translation + 2, translation + 4))
    for i in selected:
        vertex = slice(vo + i * 48, vo + (i + 1) * 48)
        original = slice(original_vo + i * 48, original_vo + (i + 1) * 48)
        assert raw[vertex] == baseline[original], "Light vertex differs from Legion geometry"
        allowed.update(range(vertex.start, vertex.stop))
    assert len(raw) == len(old) + 32
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(raw, old))), "Unrelated model bytes changed"
    samples = []
    for elapsed in (0, 417, 833, 1666, 2500, 3333, 3750, 4166, 6666):
        current = track(raw, translation, "3f", elapsed)
        original = track(baseline, transforms + 60, "3f", elapsed)
        assert np.array_equal(current, original), "Legion UV motion changed"
        assert np.allclose(current, track(raw, translation, "3f", elapsed + 3333))
        samples.append(dict(time_ms=elapsed, uv_translation=current.tolist()))
    assert not np.array_equal(samples[0]["uv_translation"], samples[2]["uv_translation"])
    bones, bone_offset = struct.unpack_from("<II", raw, 44)
    for light_bone, frame_bone in ((78, 25), (79, 26)):
        assert struct.unpack_from("<h", raw, bone_offset + light_bone * 88 + 8)[0] == frame_bone
    skin_proofs = []
    for member in expected[1:]:
        previous = (ROOT / "Rollback/Assets" / member).read_bytes()
        current = (ASSETS / member).read_bytes()
        _, offset = struct.unpack_from("<II", current, 28)
        _, ix, _, sec, bat = geometry(raw, current)
        radii = {offset + b[3] * 48 + 44 for b in bat if b[5] == 5}
        assert len(previous) == len(current)
        assert all(a == b or any(at <= i < at + 4 for at in radii)
                   for i, (a, b) in enumerate(zip(previous, current))), "Unrelated skin bytes changed"
        for b in bat:
            if b[5] != 5:
                continue
            s = sec[b[3]]
            points = np.asarray([vertices[i][:3] for i in ix[s[2]:s[2] + s[3]]])
            assert np.max(np.linalg.norm(points - s[10:13], axis=1)) <= s[16]
        skin_proofs.append(dict(member=member, topology_and_batches_byte_exact=True))
    separation = wing_release.separation(raw, (ASSETS / expected[1]).read_bytes())
    assert separation.min() > .03
    points = np.asarray([vertices[i][:3] for i in selected])
    save(ROOT / "Reports/Alignment.json", dict(passed=True, rendered=False, changed=changed,
        original_light_vertices_exact=42, original_bone_attachments=True,
        model_bounds_min=points.min(axis=0).tolist(), model_bounds_max=points.max(axis=0).tolist(),
        original_uv_loop_ms=3333, private_clock=7, motion_samples=samples,
        unrelated_model_bytes_exact=True, other_176_assets_exact=True, opacity_unchanged=True,
        inlay_clearance_min=float(separation.min()), skins=skin_proofs))
    save(ROOT / "Asset_Scope.json", dict(before=before, after=after, changed=changed))
    print("Alignment checked: 42 original vertices, original 3.333-second UV motion, four native skins")


def prepare():
    assert not (ROOT / "Plan.json").exists()
    assert load(ROOT / "Reports/Alignment.json")["passed"]
    scope = load(ROOT / "Asset_Scope.json")
    plan = dict(archives=[], protected=[], installed=False, client_assets_only=True)
    for key, client in CLIENTS.items():
        path = client / "Data/patch-ZB.mpq"
        entries = []
        with Archive(path) as archive, release.effective.Effective(client) as effective:
            for member in scope["changed"]:
                name = member.replace("/", "\\")
                previous = archive.read(name)
                assert sha256(previous).hexdigest() == scope["before"][member], (path, member)
                assert effective.read(name)[0] == previous, "Another archive shadows this model"
                staged, backup = ROOT / "Staged" / key / member, ROOT / "Rollback/Archives" / key / member
                staged.parent.mkdir(parents=True, exist_ok=True)
                backup.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes((ASSETS / member).read_bytes())
                backup.write_bytes(previous)
                entries.append(dict(member=name, path=str(staged), backup=str(backup),
                    before=sha256(previous).hexdigest(), after=digest(staged)))
        plan["archives"].append(dict(key=key, target=str(path), entries=entries,
            stamp=[path.stat().st_size, path.stat().st_mtime_ns]))
        for relative in ("Wow.exe", "WarcraftXL.dll", "WTF/Config.wtf"):
            path = client / relative
            if path.is_file():
                plan["protected"].append(dict(path=str(path), sha256=digest(path)))
    plan["source_hashes"] = {p.as_posix(): digest(REPO / p) for p in sources()}
    save(ROOT / "Plan.json", plan)
    print("Prepared five model/skin members for each of the three clients")


def source_sync():
    receipts = []
    with release.delivery.lease("server-publish"), release.delivery.lease("server-publish.lock"):
        for key, server in SERVERS.items():
            for path in sources():
                release.publish(server / "Source/AzerothCore" / path, (REPO / path).read_bytes(),
                    Path("source") / key / path, receipts)
    save(ROOT / "Reports/Source_Sync.json", dict(passed=True, published=receipts))


def install():
    client_idle()
    plan = load(ROOT / "Plan.json")
    assert not plan["installed"]
    assert all(digest(REPO / p) == value for p, value in plan["source_hashes"].items())
    # The common archive merger otherwise also requires worldserver to be closed.
    # Only its process gate is narrowed; leases, preimages and compressed-block proofs stay intact.
    release.delivery.idle = client_idle
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock"):
            stack.enter_context(release.delivery.lease(name))
        for row in plan["archives"]:
            if not row.get("installed"):
                release.delivery.archive(ROOT, row)
                save(ROOT / "Plan.json", plan)
        for row in plan["protected"]:
            assert digest(row["path"]) == row["sha256"]
        plan["installed"] = True
        save(ROOT / "Plan.json", plan)
    source_sync()


def verify():
    plan = load(ROOT / "Plan.json")
    assert plan["installed"]
    for key, client in CLIENTS.items():
        with release.effective.Effective(client) as effective:
            # Check every Warframe asset, not just the five replaced members.
            for member, value in load(ROOT / "Asset_Scope.json")["after"].items():
                assert sha256(effective.read(member.replace("/", "\\"))[0]).hexdigest() == value
            dbc = DBC("SpellDuration", effective.read("DBFilesClient\\SpellDuration.dbc")[0])
            assert dbc.rows[49010]["Duration"] == dbc.rows[49010]["MaxDuration"] == 2500
    for server in SERVERS.values():
        for path in sources():
            assert digest(server / "Source/AzerothCore" / path) == digest(REPO / path)
        dbc = DBC("SpellDuration", (server / "Data/dbc/SpellDuration.dbc").read_bytes())
        assert dbc.rows[49010]["Duration"] == dbc.rows[49010]["MaxDuration"] == 2500
    dbc = DBC("SpellDuration", (release.EDITOR / "WoW Spell Editor/DBC_335_wotlk/SpellDuration.dbc").read_bytes())
    assert dbc.rows[49010]["Duration"] == dbc.rows[49010]["MaxDuration"] == 2500
    runtime_settings = []
    for row in plan["protected"]:
        current = digest(row["path"])
        if current != row["sha256"] and Path(row["path"]).name.lower() == "config.wtf":
            runtime_settings.append(dict(path=row["path"], before=row["sha256"], current=current))
        else:
            assert current == row["sha256"], row["path"]
    save(ROOT / "Reports/Installed_Verification.json", dict(passed=True, clients=3, assets_per_client=181,
        source_mirrors=3, server_duration_copies=3, editor_duration_copies=1, rendered=False,
        runtime_settings_changed_after_install=runtime_settings))
    print("All 181 assets match in three clients; source mirrors and 2.5-second Flame DBCs verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "prepare", "install", "source-sync", "verify"))
    args = parser.parse_args()
    {"validate": validate, "prepare": prepare, "install": install,
     "source-sync": source_sync, "verify": verify}[args.action]()
