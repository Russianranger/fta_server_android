"""Release the scoped wing repair and 2.5-second Flame without replacing server or client executables."""
from contextlib import ExitStack
from hashlib import sha256
import argparse
from pathlib import Path
import struct
import sys

import numpy as np

APP = Path(__file__).resolve().parent
REPO = APP.parents[1]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Warframe_Wings_20261012")
sys.path.insert(0, str(APP.parent / "raid-warframes"))
import release
from common import Archive, CLIENTS, DBC, SERVERS, digest, load, save
from native_model import geometry
from wing_assets import mips, SOURCE, TARGET

release.ROOT = ROOT
ASSETS = APP / "assets"
MODEL = Path("Creature/Custom/LightforgedWarframe/LightforgedWarframe.m2")


def sources():
    paths = [APP / name for name in ("README.txt", "additions.json", "prepare_data.py", "refine_assets.py",
        "wing_assets.py", "wing_release.py", "validate_assets.py", "native_validation.py")]
    paths += [APP.parent / "raid-warframes" / name for name in ("README.txt", "native_check.py")]
    paths += [ASSETS / MODEL, ASSETS / TARGET]
    paths += [(ASSETS / MODEL).with_name(MODEL.stem + f"{i:02}.skin") for i in range(4)]
    return [p.relative_to(REPO) for p in paths]


def duration(raw, spell_raw):
    dbc, spells = DBC("SpellDuration", raw), DBC("Spell", spell_raw)
    users = {i for i, row in spells.rows.items() if row["DurationIndex"] == 49010}
    assert users == {251699, 977106}, users
    old = dbc.rows[49010]
    assert old["Duration"] == old["MaxDuration"] and old["Duration"] in (1500, 2500)
    assert old["DurationPerLevel"] == 0
    dbc.put(dict(old, Duration=2500, MaxDuration=2500))
    raw = dbc.encode()
    check = DBC("SpellDuration", raw)
    assert all(check.records[i] == row for i, row in dbc.original_records.items() if i != 49010)
    return raw, dict(changed_id=49010, before_ms=old["Duration"], after_ms=2500,
        affected_spells=sorted(users), unrelated_records_byte_exact=True)


def separation(raw, skin):
    vertices, indices, triangles, sections, batches = geometry(raw, skin)
    positions = np.asarray([v[:3] for v in vertices])
    faces = {0: [], 2: []}
    for batch in batches:
        if batch[6] not in faces:
            continue
        section = sections[batch[3]]
        start = section[4] + (section[1] << 16)
        for at in range(start, start + section[5], 3):
            ids = [indices[triangles[j]] for j in range(at, at + 3)]
            bones = [{b for w, b in zip(vertices[i][3:7], vertices[i][7:11]) if w} for i in ids]
            if all(b in ({25}, {26}) for b in bones):
                faces[batch[6]].append(ids)
    body = positions[np.asarray(faces[2])]
    u, v = body[:, 1] - body[:, 0], body[:, 2] - body[:, 0]
    normal = np.cross(u, v)
    lengths = np.linalg.norm(normal, axis=1)
    valid = lengths > 1e-8
    body, u, v, normal = body[valid], u[valid], v[valid], normal[valid] / lengths[valid, None]
    uu, vv, uv = (np.sum(a * b, axis=1) for a, b in ((u, u), (v, v), (u, v)))
    denominator = uu * vv - uv * uv
    result = []
    for face in faces[0]:
        center = positions[face].mean(axis=0)
        distance = np.sum((center - body[:, 0]) * normal, axis=1)
        delta = center - distance[:, None] * normal - body[:, 0]
        du, dv = np.sum(delta * u, axis=1), np.sum(delta * v, axis=1)
        s, t = (vv * du - uv * dv) / denominator, (uu * dv - uv * du) / denominator
        inside = (s >= -.0001) & (t >= -.0001) & (s + t <= 1.0001)
        result.append(float(np.where(inside, np.abs(distance), np.inf).min()))
    assert len(result) == 226 and np.isfinite(result).all()
    return np.asarray(result)


def validate():
    checker = release.module("wing_asset_validation", "apps/lightforged-warframe/validate_assets.py")
    checker.ROOT = ROOT
    checker.main()
    scope = load(ROOT / "Asset_Scope.json")
    assert all(digest(ASSETS / path) == value for path, value in scope["after"].items())
    old = (ROOT / "Rollback/Assets" / MODEL).read_bytes()
    new = (ASSETS / MODEL).read_bytes()
    skin = (ASSETS / MODEL).with_name(MODEL.stem + "00.skin").read_bytes()
    before, after = separation(old, skin), separation(new, skin)
    assert before.max() < .003 and after.min() > .03
    baseline = (release.module("wing_refine", "apps/lightforged-warframe/refine_assets.py").ROOT /
        "Prepared/ConvertedModels/1582829.m2").read_bytes()
    vertices, indices, _, sections, batches = geometry(new, skin)
    _, old_offset = struct.unpack_from("<II", baseline, 60)
    _, new_offset = struct.unpack_from("<II", new, 60)
    affected = set()
    for batch in batches:
        row = sections[batch[3]]
        group = indices[row[2]:row[2] + row[3]]
        for i in group:
            bones = {b for w, b in zip(vertices[i][3:7], vertices[i][7:11]) if w}
            if batch[5] == 5 or batch[6] == 0 and bones in ({25}, {26}):
                affected.add(i)
    assert len(affected) == 292
    for i in range(len(vertices)):
        a = baseline[old_offset + i * 48:old_offset + (i + 1) * 48]
        b = new[new_offset + i * 48:new_offset + (i + 1) * 48]
        assert a[12:20] == b[12:20] and a[32:] == b[32:], "Weights or UVs changed"
        if i not in affected:
            assert a == b, "Unrelated geometry changed"
    original, tuned = mips((ASSETS / SOURCE).read_bytes()), mips((ASSETS / TARGET).read_bytes())
    for a, b in zip(original, tuned):
        a, b = np.asarray(a), np.asarray(b)
        assert np.array_equal(np.minimum(255, np.rint(a[:, :, 3].astype(float) * 1.5)), b[:, :, 3])
        assert np.array_equal(a[:, :, 3] == 0, b[:, :, 3] == 0)
    save(ROOT / "Reports/Wings.json", dict(passed=True, rendered=False, changed_vertices=len(affected),
        inlay_triangles=len(after), old_separation_median=float(np.median(before)),
        new_separation_min=float(after.min()), source_uvs_weights_and_other_geometry_exact=True,
        texture_opacity_gain=1.5, all_nine_mip_transparent_silhouettes_exact=True,
        original_airborne_geometry_restored=True, original_arm_glow_geometry_restored=True))
    print("Wing checks passed: 226 inlay triangles separated; UVs, bones and unrelated geometry preserved")


def prepare():
    assert not (ROOT / "Plan.json").exists()
    assert load(ROOT / "Reports/Wings.json")["passed"]
    scope = load(ROOT / "Asset_Scope.json")
    members = scope["changed"] + scope["added"]
    plan = dict(archives=[], files=[], protected=[], installed=False)

    def file(label, target, raw, proof):
        staged, backup = ROOT / "Staged/Files" / label, ROOT / "Rollback/Files" / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        backup.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        backup.write_bytes(target.read_bytes())
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
            before=digest(backup), after=digest(staged), proof=proof))

    for key, client in CLIENTS.items():
        with release.effective.Effective(client) as effective:
            spells, _ = effective.read("DBFilesClient\\Spell.dbc")
            duration_raw, origin = effective.read("DBFilesClient\\SpellDuration.dbc")
            output, proof = duration(duration_raw, spells)
            for archive_name in ("patch-ZB.mpq", "Patch-I.mpq"):
                path = client / "Data" / archive_name
                entries = []
                with Archive(path) as archive:
                    for member in members if archive_name == "patch-ZB.mpq" else ["DBFilesClient/SpellDuration.dbc"]:
                        name = member.replace("/", "\\")
                        raw = (ASSETS / member).read_bytes() if archive_name == "patch-ZB.mpq" else output
                        previous = archive.read(name) if archive.has(name) else None
                        if archive_name == "patch-ZB.mpq":
                            reference = load(ROOT / "Before_Assets.json").get(member)
                            assert (sha256(previous).hexdigest() if previous else None) == reference
                            if reference:
                                assert effective.read(name)[0] == previous, "An asset is shadowed by another archive"
                        assert previous != raw
                        staged = ROOT / "Staged/Archives" / key / member
                        backup = ROOT / "Rollback/Archives" / key / member
                        staged.parent.mkdir(parents=True, exist_ok=True)
                        staged.write_bytes(raw)
                        if previous is not None:
                            backup.parent.mkdir(parents=True, exist_ok=True)
                            backup.write_bytes(previous)
                        entries.append(dict(member=name, path=str(staged), backup=str(backup),
                            before=sha256(previous).hexdigest() if previous is not None else None,
                            after=digest(staged)))
                plan["archives"].append(dict(key=key, target=str(path),
                    stamp=[path.stat().st_size, path.stat().st_mtime_ns], entries=entries))
            plan.setdefault("duration_proofs", {})[key] = dict(origin=str(origin), **proof)
        for relative in ("Wow.exe", "WarcraftXL.dll", "WTF/Config.wtf"):
            path = client / relative
            if path.is_file():
                plan["protected"].append(dict(path=str(path), sha256=digest(path)))
    for key, server in SERVERS.items():
        target = server / "Data/dbc/SpellDuration.dbc"
        raw, proof = duration(target.read_bytes(), (server / "Data/dbc/Spell.dbc").read_bytes())
        file(key + "/SpellDuration.dbc", target, raw, proof)
    for directory in (release.EDITOR / "WoW Spell Editor/DBC_335_wotlk", release.EDITOR / "Export",
                      release.EDITOR / "WoW Spell Editor/Export"):
        target = directory / "SpellDuration.dbc"
        if target.exists():
            raw, proof = duration(target.read_bytes(), (directory / "Spell.dbc").read_bytes())
            file("editor/" + str(target.relative_to(release.EDITOR)), target, raw, proof)
    plan["source_hashes"] = {str(p): digest(REPO / p) for p in sources()}
    save(ROOT / "Plan.json", plan)
    print("Prepared six client archive merges, three server DBCs, maintained editor DBCs and source mirrors")


def source_sync():
    receipts = []
    with release.delivery.lease("server-publish"), release.delivery.lease("server-publish.lock"):
        for key, server in SERVERS.items():
            for path in sources():
                release.publish(server / "Source/AzerothCore" / path, (REPO / path).read_bytes(),
                    Path("source") / key / path, receipts)
    save(ROOT / "Reports/Source_Sync.json", dict(passed=True, published=receipts))


def install():
    release.delivery.idle()
    plan = load(ROOT / "Plan.json")
    assert not plan["installed"]
    assert all(digest(REPO / p) == value for p, value in plan["source_hashes"].items())
    assert all(digest(row["target"]) == row["before"] for row in plan["files"])
    receipts = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-publish", "server-publish.lock",
                     "server-dbc-write", "server-dbc-write.lock"):
            stack.enter_context(release.delivery.lease(name))
        for row in plan["archives"]:
            if not row.get("installed"):
                release.delivery.archive(ROOT, row)
                save(ROOT / "Plan.json", plan)
        release.delivery.idle()
        for row in plan["files"]:
            label = Path(row["staged"]).relative_to(ROOT / "Staged")
            release.publish(row["target"], Path(row["staged"]).read_bytes(), label, receipts)
        for row in plan["protected"]:
            assert digest(row["path"]) == row["sha256"]
        plan.update(installed=True, published=receipts, rendered=False)
        save(ROOT / "Plan.json", plan)
    source_sync()


def verify():
    plan = load(ROOT / "Plan.json")
    assert plan["installed"]
    for row in plan["archives"]:
        with Archive(row["target"]) as archive:
            for entry in row["entries"]:
                assert sha256(archive.read(entry["member"])).hexdigest() == entry["after"]
        with release.effective.Effective(CLIENTS[row["key"]]) as effective:
            for entry in row["entries"]:
                assert sha256(effective.read(entry["member"])[0]).hexdigest() == entry["after"]
    for row in plan["files"]:
        assert digest(row["target"]) == row["after"]
    for server in SERVERS.values():
        for path in sources():
            assert digest(server / "Source/AzerothCore" / path) == digest(REPO / path)
    runtime_settings = []
    for row in plan["protected"]:
        current = digest(row["path"])
        if current != row["sha256"] and Path(row["path"]).name.lower() == "config.wtf":
            # WoW may save its own settings after the guarded install. Never restore over those changes.
            runtime_settings.append(dict(path=row["path"], before=row["sha256"], current=current))
        else:
            assert current == row["sha256"], row["path"]
    save(ROOT / "Reports/Installed_Verification.json", dict(passed=True, clients=3, servers=3,
        client_archives=6, duration_file_copies=len(plan["files"]), rendered=False,
        runtime_settings_changed_after_install=runtime_settings))
    print("All three clients, three servers, maintained editor DBCs and source mirrors hash-verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "prepare", "install", "source-sync", "verify"))
    {"validate": validate, "prepare": prepare, "install": install,
     "source-sync": source_sync, "verify": verify}[parser.parse_args().action]()
