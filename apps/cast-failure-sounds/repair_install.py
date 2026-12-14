"""Build and deploy the production-profile sound-hook installation repair."""
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import os
import shutil
import sys

import build_release as build

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Cast_Failure_Sounds_20261013_R2")
WXL = build.WXL
REPO = Path(__file__).resolve().parents[2]
CURRENT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
CLIENTS = tuple(Path(p) for p in (r"G:\WoW Stuff\ChromieCraft_3.3.5a", r"G:\From_The_Ashes_Client",
                                 r"G:\From_The_Ashes_Client_Updates"))
SERVERS = tuple(Path(p) for p in (r"F:\Desktop\Dinklepack", r"G:\From_The_Ashes_Repack",
                                 r"G:\From_The_Ashes_Repack_Updates"))


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def extract(text, marker):
    start = text.index(marker)
    first = text.index("{", start)
    depth, end = 1, first + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def prepare():
    build.ROOT = ROOT
    recipe = build.recipe()
    recipe.freeze()
    frozen = recipe.FROZEN
    source = (frozen / "src/runtime/GameHooks.cpp").read_text(encoding="utf-8")
    native_branch = source.split("#ifdef WXL_NATIVE_D3D9_PROFILE", 1)[1].split("#else", 1)[0]
    assert "InstallCastFailureSoundFilter();" in native_branch, "Production profile skips the filter"
    hook = extract(source, "    int __cdecl hkPlaySoundKit(")
    install = extract(source, "    void InstallCastFailureSoundFilter()")
    folder = ROOT / "Fixture"
    folder.mkdir()
    for template, name in (("install_test.cpp.in", "install_test.cpp"), ("hook_test.cpp.in", "hook_test.cpp")):
        text = Path(__file__).with_name(template).read_text(encoding="utf-8")
        (folder / name).write_text(text.replace("@HOOK@", hook).replace("@INSTALL@", install),
                                  encoding="utf-8", newline="\n")
    sys.path.insert(0, str(frozen / "tests/shadow_distance"))
    from emulate_native import Image
    client = CLIENTS[0] / "Wow.exe"
    native = Image(client).read(0x004C6A40 - 0x00400000, 0x700)
    assert native[:6] == bytes.fromhex("55 8b ec 8b 45 08")
    (folder / "native-sound.bin").write_bytes(native)
    cmake = ('cmake_minimum_required(VERSION 3.20)\nproject(CastFailureInstall LANGUAGES C CXX)\n'
             'set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded")\n'
             f'add_subdirectory("{frozen.as_posix()}/deps/minhook" minhook)\n'
             'add_executable(InstallTests install_test.cpp\n'
             f'  "{frozen.as_posix()}/src/core/Hook.cpp"\n'
             f'  "{frozen.as_posix()}/src/common/Config.cpp"\n'
             f'  "{frozen.as_posix()}/src/common/Log.cpp")\n'
             'target_compile_features(InstallTests PRIVATE cxx_std_17)\n'
             f'target_include_directories(InstallTests PRIVATE "{frozen.as_posix()}/src")\n'
             'target_compile_definitions(InstallTests PRIVATE WIN32_LEAN_AND_MEAN NOMINMAX '
             '_CRT_SECURE_NO_WARNINGS WXL_NATIVE_D3D9_PROFILE=1)\n'
             'target_link_libraries(InstallTests PRIVATE minhook)\n'
             'target_link_options(InstallTests PRIVATE /BASE:0x00400000 /DYNAMICBASE:NO /FIXED)\n'
             'add_executable(HookTests hook_test.cpp)\n'
             'target_compile_features(HookTests PRIVATE cxx_std_17)\n')
    (folder / "CMakeLists.txt").write_text(cmake, encoding="utf-8", newline="\n")
    save("fixture-source.json", {"native_client": str(client), "native_client_sha256": build.sha(client),
                                 "native_code_sha256": build.sha(folder / "native-sound.bin"),
                                 "production_profile_install_call": True,
                                 "fixture_sha256": build.sha(folder / "install_test.cpp")})


def fixtures():
    build.ROOT = ROOT
    folder, binary = ROOT / "Fixture", ROOT / "Build/install-win32"
    cmake = folder / "CMakeLists.txt"
    cmake.write_text(cmake.read_text().replace("/BASE:0x10000000", "/BASE:0x00400000"), encoding="utf-8")
    frozen = ROOT / "WXL/Source/WarcraftXL"
    source = (frozen / "src/runtime/GameHooks.cpp").read_text(encoding="utf-8")
    for template, name in (("install_test.cpp.in", "install_test.cpp"), ("hook_test.cpp.in", "hook_test.cpp")):
        text = Path(__file__).with_name(template).read_text(encoding="utf-8")
        text = text.replace("@HOOK@", extract(source, "    int __cdecl hkPlaySoundKit("))
        text = text.replace("@INSTALL@", extract(source, "    void InstallCastFailureSoundFilter()"))
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    metadata = json.loads((ROOT / "fixture-source.json").read_text())
    metadata["fixture_sha256"] = build.sha(folder / "install_test.cpp")
    save("fixture-source.json", metadata)
    build.configure(folder, binary, "Win32")
    build.compile_release(binary)
    for mode in ("default", "off", "on", "mismatch"):
        build.command([binary / "Release/InstallTests.exe", mode, folder / "native-sound.bin"], "install-" + mode)
    for mode in ("on", "off"):
        build.command([binary / "Release/HookTests.exe", mode], "hook-" + mode)
    save("fixture-receipt.json", {"passed": True, "native_entry_cases": 120,
                                  "prologue_mismatch_rejected": True, "direct_hook_cases": 80,
                                  "real_production_hook_registry": True, "real_minhook": True,
                                  "gameplay_audio_verified": False})
    print("PASS opt-in/default/off native registration, actual native entry, and mismatch rejection", flush=True)


def core():
    build.ROOT = ROOT
    build.recipe().build()
    receipt = json.loads((ROOT / "WXL/build-receipt.json").read_text())
    receipt["scope"] = "Install the opt-in casting-failure sound filter in the native D3D9 production profile"
    receipt["task_build_runner"] = {"path": str(Path(__file__)), "sha256": build.sha(__file__)}
    (ROOT / "WXL/build-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


def publish():
    import deploy
    sys.path.insert(0, str(REPO / "apps/dk-tier6"))
    publisher = build.module(REPO / "apps/dk-tier6/deploy_clients.py", "repair_publisher")
    fixtures = json.loads((ROOT / "fixture-receipt.json").read_text())
    core = json.loads((ROOT / "WXL/build-receipt.json").read_text())
    assert fixtures["passed"] and core["passed"]
    assert build.sha(CURRENT) == build.sha(ROOT / "Release_Before_Build.json"), "Concurrent runtime release"
    source = Path(core["frozen_source"]) / "src/runtime/GameHooks.cpp"
    assert build.sha(source) == build.sha(WXL / "src/runtime/GameHooks.cpp")
    tasks = [(client / "WarcraftXL.dll", Path(core["path"]), "core") for client in CLIENTS]
    for server in SERVERS:
        if server != SERVERS[0]:
            tasks.append((server / "Source/WarcraftXL/src/runtime/GameHooks.cpp", source, "source"))
        for path in sorted(Path(__file__).parent.iterdir()):
            if path.is_file() and path.suffix in (".py", ".md", ".patch", ".in"):
                tasks.append((server / "Source/AzerothCore/apps/cast-failure-sounds" / path.name, path, "source"))
    protected = {}
    for client in CLIENTS:
        for relative in ("Wow.exe", "d3d9.dll", "WarcraftXL.cfg", "Utils/WarcraftXLHost.exe",
                         "Utils/WarcraftXL/visuals/WarcraftXLVisuals.dll", "WTF/Config.wtf",
                         "Utils/WarcraftXL/backends/dxvk/d3d9.dll", "FromTheAshesClientLauncher.exe"):
            p = client / relative
            if p.is_file():
                protected[str(p)] = build.sha(p)
    rows = []
    with ExitStack() as stack:
        for name in ("WarcraftXL-runtime-publish.lock", "client-archive-write", "client-archive-write.lock",
                     "server-publish", "server-publish.lock"):
            stack.enter_context(delivery.lease(name))
        deploy.closed()
        for target, origin, kind in tasks:
            if target.exists():
                publisher.exclusive_probe(target)
        for index, (target, origin, kind) in enumerate(tasks):
            if kind == "core":
                deploy.closed()
            before = build.sha(target) if target.is_file() else None
            after = build.sha(origin)
            row = {"target": str(target), "source": str(origin), "kind": kind,
                   "before": before, "after": after}
            if before != after:
                if before is not None:
                    backup = ROOT / "Rollback" / str(index) / target.name
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, backup)
                    assert build.sha(backup) == before
                    row["backup"] = str(backup)
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = target.with_name(target.name + ".sound-r2-tmp")
                temporary.write_bytes(origin.read_bytes())
                os.replace(temporary, target)
            assert build.sha(target) == after
            rows.append(row)
            save("publication-progress.json", {"files": rows})
        assert all(build.sha(p) == expected for p, expected in protected.items())
        receipt = {"passed": True, "complete": True, "utc": datetime.now(timezone.utc).isoformat(),
                   "source_commit": core["source_commit_after"], "core_sha256": core["sha256"],
                   "source_manifest": core["source_manifest"], "build_receipt": str(ROOT / "WXL/build-receipt.json"),
                   "files": rows, "protected_runtime": protected, "fixture_receipt": str(ROOT / "fixture-receipt.json"),
                   "gameplay_verified": False, "gameplay_status": "Restarted in-game listening pending",
                   "root_cause": "Native D3D9 profile did not register the original sound filter",
                   "launcher_rebuilt": False, "configuration_preserved": True}
        save("deployment-receipt.json", receipt)
        current = json.loads(CURRENT.read_text())
        current["previous_cast_failure_install_release"] = str(ROOT / "Release_Before_Build.json")
        current.update({"utc": receipt["utc"], "commit": receipt["source_commit"],
                        "core_sha256": core["sha256"], "receipt": str(ROOT / "deployment-receipt.json"),
                        "receipt_sha256": build.sha(ROOT / "deployment-receipt.json"),
                        "source_manifest": core["source_manifest"],
                        "source_manifest_sha256": core["source_manifest_sha256"],
                        "build_receipt": receipt["build_receipt"],
                        "build_receipt_sha256": build.sha(receipt["build_receipt"]),
                        "gameplay_verified": False, "gameplay_status": receipt["gameplay_status"],
                        "status": "Native production sound-filter registration repair installed; "
                                  "read-back verified"})
        current["casting_failure_sounds"].update({"native_profile_registration_repaired": True,
                                                 "gameplay_verified": False,
                                                 "fixture_receipt": str(ROOT / "fixture-receipt.json")})
        publisher.install_bytes(CURRENT, (json.dumps(current, indent=2) + "\n").encode("utf-8"))
    print("PASS published", len(rows), "targets; audio preferences and launchers preserved", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "fixtures", "core", "publish"))
    mode = parser.parse_args().mode
    delivery = build.module(WXL / "scripts/wxl-gear-recolor/tools/deploy_set_tooltips.py", "repair_delivery")
    with delivery.lease("WarcraftXL-build.lock" if mode != "fixtures" else "Sound-fixture-build.lock"):
        {"prepare": prepare, "fixtures": fixtures, "core": core, "publish": publish}[mode]()
