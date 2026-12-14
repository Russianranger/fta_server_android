"""Deliver the all-projected circles and graphics-policy overlay without replacing whole archives."""
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

from projected_ground import ROOT, ORIGINAL, common

REPO = Path(__file__).resolve().parents[2]
SOURCE_FILES = (
    "projected_ground.py", "projected_preview.py", "projected_preview.html", "projected_delivery.py",
    "required_visual_settings.lua", "test_visual_settings.py", "Ground_Projection.md",
)
POLICY_MEMBERS = tuple("Interface\\" + kind + "\\VideoOptionsPanels.lua" for kind in ("FrameXML", "GlueXML"))
MARKER = b"-- FTA_REQUIRED_VISUAL_SETTINGS_V1"


def locale_source(client, member):
    with common.Effective(client) as effective:
        raw, source = effective.read(member)
        if raw is not None:
            return raw, source
    # These clients use enUS. Prefer numbered locale patches before their unnumbered predecessors.
    folder = client / "Data/enUS"
    if not folder.exists():
        return None, None
    paths = list(folder.glob("*.MPQ"))

    def rank(path):
        name = path.stem.lower()
        if name.startswith("patch-enus-"):
            part = name[len("patch-enus-"):]
            return 3, int(part) if part.isdigit() else 1000, part
        return (2, 0, name) if name == "patch-enus" else (1, 0, name)

    for path in sorted(paths, key=rank, reverse=True):
        with common.publisher.Archive(path) as archive:
            if archive.has(member):
                return archive.read(member), str(path)
    return None, None


def launcher_check():
    baseline = common.load(ORIGINAL / "Launcher/Build.json")
    results = []
    for kind, roots in (("client", common.CLIENTS), ("repack", common.SERVERS)):
        product = baseline["products"][kind]
        filename = Path(product["path"]).name
        for label, root in roots.items():
            path = root / filename
            assert common.digest(path) == product["sha256"], (path, "Review newer launcher before release")
            results.append(dict(label=label, path=str(path), sha256=common.digest(path), version="1.8.31"))
        common.copy(product["path"], ROOT / "Share" / ("Client" if kind == "client" else "Server") / filename)
    source = Path(r"F:\Desktop\Dinklepack\Source\DinkleLauncher")
    for name in ("src/main.cpp", "src/main_linux.cpp"):
        text = (source / name).read_text(encoding="utf-8")
        assert 'UpsertWowConfigSetting(contents, "specular", "0");' in text
        assert 'UpsertWowConfigSetting(contents, "projectedTextures", "1");' in text
    common.save(ROOT / "Launcher_Verification.json", dict(launchers=results, startup_policy_verified=True,
                                                           rebuilt=False))
    return results


def policy_baseline():
    for context in ("FrameXML", "GlueXML"):
        for name in ("VideoOptionsPanels.lua", "OptionsPanelTemplates.lua"):
            member = "Interface\\" + context + "\\" + name
            raw, source = locale_source(common.CLIENTS["chromiecraft"], member)
            assert raw is not None and MARKER not in raw, "Use retained pre-policy files for a deployed client"
            path = ROOT / "Policy_Before" / member
            if path.exists():
                assert path.read_bytes() == raw, "Preserve and review a changed native UI baseline"
            common.publisher.install_bytes(path, raw)
    print("Read the effective native login and in-game panel code for policy fixtures", flush=True)


def package():
    plan = common.load(ROOT / "Plan.json")
    assert len(common.load(ROOT / "Verification.json")["models"]) == 14
    assert all(r["passed"] for r in common.load(ROOT / "Settings_Tests.json")["contexts"])
    policy = Path(__file__).with_name("required_visual_settings.lua").read_bytes()
    policies, sources = [], []
    for label, client in common.CLIENTS.items():
        for member in POLICY_MEMBERS:
            before, source = locale_source(client, member)
            if before is None:
                assert label == "ashes_updates", "Full client is missing the native video panel"
                before, source = locale_source(common.CLIENTS["chromiecraft"], member)
            assert before is not None and MARKER not in before, "Rebase an already-patched policy explicitly"
            canonical = ROOT / "Policy_Before" / member
            assert before == canonical.read_bytes(), "Preserve and review native-panel drift before patching"
            after = before.rstrip(b"\r\n") + b"\n\n" + policy
            path = ROOT / "Policy/After" / label / member
            common.publisher.install_bytes(path, after)
            target = client / "Data/Patch-I.mpq"
            with common.publisher.Archive(target) as archive:
                own_before = archive.read(member) if archive.has(member) else None
            policies.append(dict(label=label, member=member, path=str(path), sha256=common.sha(after),
                                 before_sha256=common.sha(own_before) if own_before is not None else None,
                                 source=source, effective_before_sha256=common.sha(before), target=str(target)))
    for label, server in common.SERVERS.items():
        for name in SOURCE_FILES:
            source = Path(__file__).with_name(name)
            target = server / "Source/AzerothCore/apps/well-of-eternity-palace" / name
            before = common.digest(target) if target.exists() else None
            sources.append(dict(label=label, path=str(source), target=str(target), before_sha256=before,
                                sha256=common.digest(source)))
    share = ROOT / "Share"
    for row in plan["assets"] + policies:
        if row["label"] == "chromiecraft":
            group = "Patch-I" if row in policies else "patch-ZB"
            common.copy(row["path"], share / "Client_Loose" / group / row["member"])
    for name in SOURCE_FILES:
        common.copy(Path(__file__).with_name(name), share / "Source/AzerothCore/apps/well-of-eternity-palace" / name)
    for name in ("All_Circles_Animated.html", "All_Circles_After.gif"):
        common.copy(ROOT / "Preview" / name, share / "Preview" / name)
    launchers = launcher_check()
    common.save(ROOT / "Delivery_Plan.json", dict(policies=policies, sources=sources, launchers=launchers))
    readme = """Projected telegraph circles and required visual settings

Client_Loose/patch-ZB: merge these members into Data/patch-ZB.mpq.
Client_Loose/Patch-I: merge these members into Data/Patch-I.mpq.
The folder names identify the destination MPQ, not a new directory to put inside that MPQ.
Keep unrelated archive content. Close WoW and WarcraftXLHost before changing archives.
Client/ and Server/ contain the verified 1.8.31 launchers that already enforce projectedTextures=1/specular=0.
The two built-in video-panel overlays enforce the same policy at login and in game, including presets/defaults.
No optional addon is required. Source/ contains the matching authoring and policy files.

Preview/All_Circles_Animated.html is self-contained and shows all 14 animated final circles.
Preview/All_Circles_After.gif is a six-second moving overview. These are offline asset previews.
Every circle layer is projected, including the animated perimeter. Danger swirls rotate; buff/soak
circles retain their original markings without a danger swirl. Actual artwork radius remains five yards.

No DBC, SQL, spell damage, server binary or WarcraftXL runtime replacement is included.
Restart WoW after installation. Terrain projection and graphics-panel behavior still need a client check.
"""
    (share / "README.txt").write_text(readme, encoding="utf-8", newline="\n")
    print("Packaged 14 circles, 30 textures, two built-in settings overlays, and moving previews", flush=True)


def publish():
    plan = common.load(ROOT / "Plan.json")
    delivery = common.load(ROOT / "Delivery_Plan.json")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    for name in SOURCE_FILES:
        relative = "apps/well-of-eternity-palace/" + name
        committed = subprocess.check_output(["git", "show", "HEAD:" + relative], cwd=REPO)
        assert committed == Path(__file__).with_name(name).read_bytes(), "Commit reviewed source before publishing"
    for row in delivery["sources"]:
        target = Path(row["target"])
        assert common.digest(row["path"]) == row["sha256"]
        assert (common.digest(target) if target.exists() else None) in (row["before_sha256"], row["sha256"])
    common.publisher.ROOT = ROOT
    common.publisher.save = lambda name, value: common.save(ROOT / name, value)
    receipts = []
    with common.lease("client-archive-write"):
        common.publisher.closed(("WoW", "WarcraftXLHost"))
        for label, client in common.CLIENTS.items():
            assets = [r for r in plan["assets"] if r["label"] == label]
            policies = [r for r in delivery["policies"] if r["label"] == label]
            protected = [r for r in plan["protected"] if r["label"] == label]
            with common.Effective(client) as effective:
                for row in protected:
                    assert common.sha(effective.read(row["member"])[0]) == row["sha256"]
                for row in assets:
                    current = effective.read(row["member"])[0]
                    assert (common.sha(current) if current is not None else None) in (
                        row["before_sha256"], row["sha256"]), (label, row["member"], "Asset drift")
            for row in policies:
                current, source = locale_source(client, row["member"])
                if current is not None:
                    assert common.sha(current) in (row["effective_before_sha256"], row["sha256"])
            receipts.append(common.publisher.publish_archive(label + "_circles", client / "Data/patch-ZB.mpq", assets))
            receipts.append(common.publisher.publish_archive(label + "_settings",
                                                              client / "Data/Patch-I.mpq", policies))
            with common.Effective(client) as effective:
                for row in assets + policies + protected:
                    assert common.sha(effective.read(row["member"])[0]) == row["sha256"]
        source_results = [common.copy(r["path"], r["target"]) for r in delivery["sources"]]
    receipt = dict(commit=commit, archives=receipts, sources=source_results, launchers=delivery["launchers"],
                   protected_dbcs=plan["protected"], gameplay_verified=False,
                   utc=datetime.now(timezone.utc).isoformat())
    common.save(ROOT / "Deployment.json", receipt)
    common.save(ROOT / "Share/Deployment.json", receipt)
    print("Delivered to all three clients and all three source mirrors; DBCs and unrelated MPQ blocks preserved",
          flush=True)


if __name__ == "__main__":
    {"policy": policy_baseline, "package": package, "publish": publish}[sys.argv[1]]()
