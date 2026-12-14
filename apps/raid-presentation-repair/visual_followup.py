"""Publish the single raid toggle, restored sword emitter/removed haze and stronger shield particles."""
from datetime import datetime, timezone
from pathlib import Path
import struct
import subprocess
import sys

import effects
from repair import ROOT as PREVIOUS, PRIOR, REPO, common, body, array, emitters

ROOT = PREVIOUS.with_name("Raid_Presentation_Followup_20261011")
BASE = "bcbba5a419c4eb0e6ccf21f17da881ece01c9016"
ADDON = Path("apps/well-of-eternity-loot/addon/AtlasLoot/custom_raid_loot.lua")
ADDON_TARGET = Path("Interface/AddOns/AtlasLoot/custom_raid_loot.lua")
SOURCES = [Path("apps/raid-presentation-repair") / name for name in
           ("effects.py", "verify.py", "visual_followup.py", "README.md")]
SOURCES += [Path("apps/well-of-eternity-loot") / name for name in
            ("atlasloot.py", "raid_selector.lua", "README.md", "addon/AtlasLoot/custom_raid_loot.lua")]


def prepare():
    models = [m for m in common.load(PREVIOUS / "Audit/Models.json") if m["item"]["entry"] in (564201, 939345)]
    assert len(models) == 2
    common.save(ROOT / "Audit/Models.json", models)
    effects.ROOT = ROOT
    effects.prepare()
    assert not common.load(ROOT / "Display_Changes.json"), "This correction changes no DBC records"
    assets = {r["member"]: r for r in common.load(ROOT / "Assets.json")}
    old = {r["member"]: r for r in common.load(PREVIOUS / "Assets.json")}
    assert len(assets) == 3
    for m in models:
        result = Path(assets[m["member"]]["path"]).read_bytes()
        if m["item"]["entry"] == 564201:
            assert result == Path(m["path"]).read_bytes(), "Restore every original M2 byte, including the emitter"
            skin = Path(assets[m["skins"][0]["member"]]["path"]).read_bytes()
            original_skin = Path(m["skins"][0]["path"]).read_bytes()
            original_batches = array(original_skin, 36, "BB11H")[1]
            assert array(skin, 36, "BB11H")[1] == [b for b in original_batches if b[3] != 1]
            for offset in (4, 12, 20, 28):
                assert skin[offset:offset + 8] == original_skin[offset:offset + 8]
            assert skin[44:len(original_skin)] == original_skin[44:]
        else:
            before = body(Path(old[m["member"]]["path"]).read_bytes())
            after = body(result)
            allowed = set()
            for p in m["particles"]:
                for index, value in enumerate(p["alpha"]["values"]):
                    offset = p["alpha"]["offset"] + 2 * index
                    assert struct.unpack_from("<h", before, offset)[0] == round(value[0] * .38)
                    assert struct.unpack_from("<h", after, offset)[0] == round(value[0] * .75)
                    allowed.update((offset, offset + 1))
            assert len(before) == len(after)
            assert {i for i, (a, b) in enumerate(zip(before, after)) if a != b} <= allowed
    common.copy(PRIOR / "Verification/AtlasLoot.json", ROOT / "Verification/AtlasLoot.json")
    native_check(models, assets)
    preview_sword(models, assets)
    common.save(ROOT / "Verification/Scope.json", dict(passed=True, assets=3, models=2,
        original_sword_m2_exact=True, only_guard_haze_draw_removed=True, shield_alpha_only=True,
        shield_previous_factor=.38, shield_factor=.75, all_blp_alpha_uv_geometry_exact=True,
        dbc_database_server_unchanged=True, gameplay_verified=False))
    print("Prepared three members: original sword M2, haze-free SKIN and stronger shield particles", flush=True)


def native_check(models, assets):
    folder = ROOT / "Verification/Native"
    folder.mkdir(parents=True, exist_ok=True)
    executable = PREVIOUS / "Verification/Native/build/Debug/check.exe"
    converter = common.WXL / "scripts/wxl-modern-assets/shared/models/m2/Particles.cpp"
    assert common.digest(converter) == common.load(PREVIOUS / "Verification/Native.json")["production_converter"]
    results = []
    for m in models:
        source = folder / (str(m["item"]["entry"]) + "_source.m2")
        target = folder / (str(m["item"]["entry"]) + "_native.m2")
        source.write_bytes(body(Path(assets[m["member"]]["path"]).read_bytes()))
        run = subprocess.run([str(executable), str(source), str(target)], capture_output=True)
        assert run.returncode == 0, run.stdout + run.stderr
        native = bytearray(target.read_bytes())
        struct.pack_into("<I", native, 4, 264)
        struct.pack_into("<I", native, 16, struct.unpack_from("<I", native, 16)[0] & ~0x200)
        particles = emitters(native)
        assert len(particles) == len(m["particles"])
        for p in particles:
            assert 0 <= p["blend"] <= 6 and p["texture"] < struct.unpack_from("<I", native, 80)[0]
            assert all(0 <= v[0] <= 32767 for v in p["alpha"]["values"])
        results.append(dict(item=m["item"]["entry"], particles=len(particles), native_sha256=common.sha(native)))
    common.save(ROOT / "Verification/Native.json", dict(passed=True, models=results,
        existing_fixture_sha256=common.digest(executable), production_converter=common.digest(converter)))


def preview_sword(models, assets):
    sys.path.insert(0, str(REPO / "apps/well-of-eternity-loot"))
    preview = common.module("rpr_followup_preview", REPO / "apps/well-of-eternity-loot/preview.py")
    model = next(m for m in models if m["item"]["entry"] == 564201)
    binding = common.load(PRIOR / "Art/Bindings.json")[model["member"].lower()]
    folder = ROOT / "Review"
    folder.mkdir(exist_ok=True)
    scenes = []
    for label, skin, sections in (("Before", model["skins"][0]["path"], [0, 1, 2, 3]),
                                  ("After", assets[model["skins"][0]["member"]]["path"], [0, 2, 3])):
        job = preview.child(dict(binding, model=assets[model["member"]]["path"], skin=skin), "Felwake_" + label)
        job["visible_sections"] = sections
        job["preview_time_ms"] = 1500
        scene = preview.cached_scene(job, {})
        preview.render(job, scene, 45, 1000, 600).save(folder / ("Felwake_" + label + ".png"))
        scenes.append({mesh["section"]: mesh for mesh in scene["meshes"]})
    assert set(scenes[0]) - set(scenes[1]) == {1}
    assert scenes[0][1]["triangles"] == 2
    assert all(scenes[0][i] == scenes[1][i] for i in (0, 2, 3))
    common.save(ROOT / "Verification/Preview.json", dict(passed=True, removed_section=1, removed_triangles=2,
        remaining_meshes_and_materials_exact=True, particles_not_simulated=True))


def preimage(raw):
    if raw is not None:
        path = ROOT / "Before" / common.sha(raw)
        common.publisher.install_bytes(path, raw)


def stage():
    for name in ("AtlasLoot", "Scope", "Native", "Preview"):
        assert common.load(ROOT / f"Verification/{name}.json")["passed"]
    assets = common.load(ROOT / "Assets.json")
    old = {r["member"]: r["sha256"] for r in common.load(PREVIOUS / "Assets.json")}
    plan = []
    with common.lease("client-archive-write"):
        for label, client in common.CLIENTS.items():
            with common.Effective(client) as reader:
                for row in assets:
                    raw, source = reader.read(row["member"])
                    digest = common.sha(raw)
                    assert digest in (old.get(row["member"], row["before_sha256"]), row["sha256"]), row["member"]
                    preimage(raw)
                    plan.append(dict(row, label=label, before_sha256=digest, effective_source=source,
                                     target=str(client / "Data/patch-ZB.mpq")))
    files = []

    def add(relative, target):
        source = REPO / relative
        raw = target.read_bytes() if target.exists() else None
        check = subprocess.run(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO, capture_output=True)
        expected = check.stdout if check.returncode == 0 else None
        assert raw in (expected, source.read_bytes()), "Concurrent changes at " + str(target)
        preimage(raw)
        files.append(dict(path=str(source), target=str(target), sha256=common.digest(source),
                          before_sha256=common.sha(raw) if raw is not None else None))

    for client in common.CLIENTS.values():
        add(ADDON, client / ADDON_TARGET)
    for server in common.SERVERS.values():
        for relative in SOURCES:
            add(relative, server / "Source/AzerothCore" / relative)
    common.save(ROOT / "Asset_Plan.json", plan)
    common.save(ROOT / "Files_Plan.json", files)
    print("Staged three client archives, three addon copies and three source mirrors", flush=True)


def reviewed():
    for name in ("AtlasLoot", "Scope", "Native", "Preview"):
        assert common.load(ROOT / f"Verification/{name}.json")["passed"]
    for name in ("Assets", "Asset_Plan", "Files_Plan"):
        for row in common.load(ROOT / (name + ".json")):
            assert common.digest(row["path"]) == row["sha256"], "Restage changed source"


def files():
    reviewed()
    result = []
    with common.lease("client-addon-write"), common.lease("server-publish"):
        for row in common.load(ROOT / "Files_Plan.json"):
            target = Path(row["target"])
            digest = common.digest(target) if target.exists() else None
            assert digest in (row["before_sha256"], row["sha256"]), target
            common.publisher.install_bytes(target, Path(row["path"]).read_bytes())
            assert common.digest(target) == row["sha256"]
            result.append(dict(path=str(target), sha256=row["sha256"]))
    common.save(ROOT / "Published_Files.json", result)
    print("Single-checkbox addon and source mirrors installed; no server restart required", flush=True)


def clients():
    reviewed()
    publisher = common.publisher
    publisher.ROOT = ROOT
    publisher.save = lambda name, value: common.save(ROOT / name, value)
    receipts = []
    with common.lease("client-archive-write"):
        publisher.closed(("WoW", "WarcraftXLHost"))
        for label, client in common.CLIENTS.items():
            plan = [r for r in common.load(ROOT / "Asset_Plan.json") if r["label"] == label]
            with common.Effective(client) as reader:
                assert all(common.sha(reader.read(r["member"])[0]) in (r["before_sha256"], r["sha256"]) for r in plan)
            receipts.append(publisher.publish_archive(label, client / "Data/patch-ZB.mpq", plan))
            with common.Effective(client) as reader:
                assert all(common.sha(reader.read(r["member"])[0]) == r["sha256"] for r in plan)
    common.save(ROOT / "Published_Clients.json", receipts)


def share():
    reviewed()
    target = PREVIOUS / "Share"
    # Refresh the existing complete release; retain historical deployment receipts outside it.
    for row in common.load(ROOT / "Assets.json"):
        common.copy(row["path"], target / "Client/MPQ_Source/patch-ZB" / row["member"].replace("\\", "/"))
    common.copy(REPO / ADDON, target / "Client" / ADDON_TARGET)
    for relative in SOURCES:
        common.copy(REPO / relative, target / "Source/AzerothCore" / relative)
    common.copy(Path(__file__).with_name("README.md"), target / "README.md")
    replacement = {r["item"]: r for r in common.load(ROOT / "Effect_Proof.json")}
    proof = [replacement.get(r["item"], r) for r in common.load(PREVIOUS / "Effect_Proof.json")]
    common.save(target / "Effect_Proof.json", proof)
    for source in (ROOT / "Verification").glob("*.json"):
        common.copy(source, target / "Verification/Visual_Followup" / source.name)
    common.copy(ROOT / "Verification/AtlasLoot.json", target / "Verification/AtlasLoot.json")
    manifest = [dict(path=str(p.relative_to(target)), size=p.stat().st_size, sha256=common.digest(p))
                for p in target.rglob("*") if p.is_file()]
    common.save(ROOT / "Share_Manifest.json", manifest)
    common.save(PREVIOUS / "Share_Manifest.json", manifest)
    print("Complete loose release refreshed:", target, flush=True)


def installed():
    reviewed()
    for row in common.load(ROOT / "Published_Files.json"):
        assert common.digest(row["path"]) == row["sha256"]
    for client in common.CLIENTS.values():
        with common.Effective(client) as reader:
            for row in common.load(ROOT / "Assets.json"):
                assert common.sha(reader.read(row["member"])[0]) == row["sha256"]
    for row in common.load(ROOT / "Share_Manifest.json"):
        assert common.digest(PREVIOUS / "Share" / row["path"]) == row["sha256"]
    common.save(ROOT / "Final_Verification.json", dict(passed=True, client_roots=3, source_roots=3,
        source_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
        utc=datetime.now(timezone.utc).isoformat(), no_server_restart=True, gameplay_verified=False))
    print("All three clients, source mirrors and the complete loose release match", flush=True)


if __name__ == "__main__":
    {"prepare": prepare, "stage": stage, "files": files, "clients": clients,
     "share": share, "verify": installed}[sys.argv[1]]()
