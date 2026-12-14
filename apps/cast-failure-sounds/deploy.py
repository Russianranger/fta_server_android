"""Publish the checked sound option, preserving client preferences and renderer files."""
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys

from build_release import LAUNCHER, ROOT, WXL, module, save, sha

CLIENTS = tuple(Path(p) for p in (r"G:\WoW Stuff\ChromieCraft_3.3.5a", r"G:\From_The_Ashes_Client",
                                 r"G:\From_The_Ashes_Client_Updates"))
SERVERS = tuple(Path(p) for p in (r"F:\Desktop\Dinklepack", r"G:\From_The_Ashes_Repack",
                                 r"G:\From_The_Ashes_Repack_Updates"))
CURRENT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
REPO = Path(__file__).resolve().parents[2]


def closed():
    script = ("@(Get-Process Wow,WarcraftXLHost,DinklepackLauncher,FromTheAshesClientLauncher "
              "-ErrorAction SilentlyContinue | Select-Object -ExpandProperty ProcessName) "
              "-join ','")
    running = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", script], text=True).strip()
    assert not running, "Close these processes before publishing: " + running


def plan():
    core = json.loads((ROOT / "WXL/build-receipt.json").read_text())
    launchers = json.loads((ROOT / "launcher-build-receipt.json").read_text())
    assert core["passed"] and launchers["passed"]
    assert sha(CURRENT) == sha(ROOT / "Release_Before_Build.json"), "Concurrent runtime release"
    manifest = json.loads((ROOT / "launcher-source-manifest.json").read_text())
    for row in manifest["files"]:
        assert sha(LAUNCHER / row["path"]) == row["sha256"], "Canonical launcher drift"
    source = Path(core["frozen_source"]) / "src/runtime/GameHooks.cpp"
    assert sha(source) == sha(WXL / "src/runtime/GameHooks.cpp")
    targets = []

    def add(target, payload, kind):
        raw = payload.read_bytes() if isinstance(payload, Path) else payload
        staged = ROOT / "Staged" / str(len(targets)) / target.name
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        targets.append({"target": str(target), "staged": str(staged), "kind": kind,
                        "before": sha(target) if target.exists() else None, "after": sha(staged)})

    protected = {}
    for client in CLIENTS:
        for relative in ("Wow.exe", "d3d9.dll", "Utils/WarcraftXLHost.exe",
                         "Utils/WarcraftXL/backends/dxvk/d3d9.dll", "Utils/WarcraftXL/visuals/WarcraftXLVisuals.dll",
                         "Utils/WarcraftXL/profiles/dxvk/wotlk-dxvk.conf", "WTF/Config.wtf"):
            path = client / relative
            if path.exists():
                protected[str(path)] = sha(path)
        add(client / "WarcraftXL.dll", Path(core["path"]), "core")
        add(client / "FromTheAshesClientLauncher.exe", Path(launchers["binaries"]["client"]["path"]), "launcher")
        config = client / "WarcraftXL.cfg"
        raw = config.read_bytes()
        if not any(line.split(b"=", 1)[0].strip().upper() == b"WXL_MUTE_CAST_FAILURE_SOUNDS"
                   for line in raw.splitlines() if b"=" in line and not line.lstrip().startswith((b"#", b";"))):
            newline = b"\r\n" if b"\r\n" in raw else b"\n"
            if raw and not raw.endswith(b"\n"):
                raw += newline
            raw += b"WXL_MUTE_CAST_FAILURE_SOUNDS=0" + newline
        add(config, raw, "config")
    for server in SERVERS:
        add(server / "DinklepackLauncher.exe", Path(launchers["binaries"]["repack"]["path"]), "launcher")
        for relative in ("CMakeLists.txt", "src/main.cpp", "src/DinklepackLauncher.rc", "README.md",
                         "tests/LauncherVisualOptionsTests.cpp"):
            target = server / "Source/DinkleLauncher" / relative
            if target.resolve() != (LAUNCHER / relative).resolve():
                add(target, LAUNCHER / relative, "source")
        if server != SERVERS[0]:
            add(server / "Source/WarcraftXL/src/runtime/GameHooks.cpp", source, "source")
        for path in sorted(Path(__file__).parent.iterdir()):
            if path.is_file() and path.suffix in (".py", ".md", ".patch", ".in"):
                add(server / "Source/AzerothCore/apps/cast-failure-sounds" / path.name, path, "source")
    save("deployment-plan.json", {"files": targets, "protected": protected,
                                  "core_commit": core["source_commit_after"]})
    print("Staged", len(targets), "targets outside deployment folders", flush=True)


def verify(plan):
    for row in plan["files"]:
        assert sha(row["target"]) == row["after"], row["target"]
    for path, expected in plan["protected"].items():
        assert sha(path) == expected, "Protected runtime changed: " + path


def install():
    delivery = module(WXL / "scripts/wxl-gear-recolor/tools/deploy_set_tooltips.py", "audio_delivery")
    sys.path.insert(0, str(REPO / "apps/dk-tier6"))
    publisher = module(REPO / "apps/dk-tier6/deploy_clients.py", "audio_publisher")
    data = json.loads((ROOT / "deployment-plan.json").read_text())
    rows = []
    with ExitStack() as stack:
        for name in ("WarcraftXL-runtime-publish.lock", "client-archive-write", "client-archive-write.lock",
                     "server-publish", "server-publish.lock"):
            stack.enter_context(delivery.lease(name))
        closed()
        assert sha(CURRENT) == sha(ROOT / "Release_Before_Build.json"), "Concurrent runtime release"
        for row in data["files"]:
            target = Path(row["target"])
            before = sha(target) if target.exists() else None
            assert before == row["before"], "Target changed since staging: " + str(target)
            if target.exists():
                publisher.exclusive_probe(target)
        for index, row in enumerate(data["files"]):
            if row["kind"] in ("core", "launcher", "config"):
                closed()
            target, staged = Path(row["target"]), Path(row["staged"])
            assert sha(staged) == row["after"]
            before = target.read_bytes() if target.exists() else None
            if row["before"] != row["after"]:
                if before is not None:
                    backup = ROOT / "Rollback" / str(index) / target.name
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    backup.write_bytes(before)
                    assert sha(backup) == row["before"]
                    row["backup"] = str(backup)
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = target.with_name(target.name + ".cast-sound-tmp")
                temporary.write_bytes(staged.read_bytes())
                os.replace(temporary, target)
            assert sha(target) == row["after"]
            rows.append(row)
            save("publication-progress.json", {"files": rows})
        verify(data)
        receipt = {"passed": True, "complete": True, "utc": datetime.now(timezone.utc).isoformat(),
                   "files": rows, "protected_runtime": data["protected"],
                   "source_commit": data["core_commit"], "source_manifest": str(ROOT / "WXL/source-manifest.json"),
                   "build_receipt": str(ROOT / "WXL/build-receipt.json"),
                   "launcher_build_receipt": str(ROOT / "launcher-build-receipt.json"),
                   "core_sha256": sha(CLIENTS[0] / "WarcraftXL.dll"), "launcher_version": "1.8.33",
                   "rollback_root": str(ROOT / "Rollback"), "all_copies_readback_verified": True,
                   "gameplay_verified": False, "server_restart_required": False,
                   "gameplay_gate": "Restart WoW and compare rapid failed/cooldown casts with mute on/off; "
                                    "ordinary cast audio, menu clicks, error text and speech should be unchanged."}
        save("deployment-receipt.json", receipt)
        current = json.loads(CURRENT.read_text(encoding="utf-8-sig"))
        current["previous_cast_failure_sound_release"] = {
            "receipt": str(ROOT / "Release_Before_Build.json"), "sha256": sha(ROOT / "Release_Before_Build.json")}
        current.update({"utc": receipt["utc"], "commit": data["core_commit"],
                        "core_sha256": receipt["core_sha256"], "receipt": str(ROOT / "deployment-receipt.json"),
                        "receipt_sha256": sha(ROOT / "deployment-receipt.json"),
                        "source_manifest": receipt["source_manifest"],
                        "source_manifest_sha256": sha(receipt["source_manifest"]),
                        "build_receipt": receipt["build_receipt"],
                        "build_receipt_sha256": sha(receipt["build_receipt"]),
                        "status": "Casting failure sound option installed; all files read back verified",
                        "gameplay_verified": False, "gameplay_status": receipt["gameplay_gate"]})
        current["casting_failure_sounds"] = {"config": "WXL_MUTE_CAST_FAILURE_SOUNDS", "default": False,
                                              "sound_entries": list(range(1424, 1429)),
                                              "gameplay_verified": False}
        current["launchers"] = {"version": "1.8.33", "updated_utc": receipt["utc"],
                                 "source": str(LAUNCHER), "build_receipt": receipt["launcher_build_receipt"],
                                 "deployment_receipt": str(ROOT / "deployment-receipt.json"),
                                 "prior_record": current.get("launchers")}
        publisher.install_bytes(CURRENT, (json.dumps(current, indent=2) + "\n").encode("utf-8"))
    print("PASS deployed and read-back verified", len(rows), "files; renderer/host preserved", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "install", "verify"))
    mode = parser.parse_args().mode
    if mode == "verify":
        verify(json.loads((ROOT / "deployment-plan.json").read_text()))
        print("PASS installed file hashes and protected runtime")
    else:
        {"plan": plan, "install": install}[mode]()
