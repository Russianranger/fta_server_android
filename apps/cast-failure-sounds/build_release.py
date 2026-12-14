"""Freeze and build the authorized audio option without automatic deployment."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys

from prepare import LAUNCHER, ROOT, WXL

CMAKE = Path(r"C:\Program Files\CMake\bin\cmake.exe")
RECIPE = Path(r"G:\WoW Stuff\Tools-master\HallowEndCostumeAuthoring\20261006_Review1\Research"
              r"\Revision18_Ingame_Hat_Fits_and_Crash\Audit\build_preview_guard.py")
RECIPE_SHA = "48a9629f5bd746bef6df44ae919240779e9e35eac3067cce6b35f64e33dc06a6"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def command(args, name):
    print(name, flush=True)
    with (ROOT / (name + ".log")).open("w", encoding="utf-8") as log:
        result = subprocess.run(list(map(str, args)), stdout=log, stderr=subprocess.STDOUT)
    assert result.returncode == 0, name + " failed; inspect log"


def recipe():
    assert sha(RECIPE) == RECIPE_SHA, "Release recipe changed"
    result = module(RECIPE, "audio_native_release")
    result.OUT = ROOT / "WXL"
    result.FROZEN = result.OUT / "Source/WarcraftXL"
    result.BUILD = result.OUT / "Build/core-win32"
    result.OWNED_COMPILED = {"src/runtime/GameHooks.cpp"}
    return result


def freeze():
    subprocess.run([sys.executable, Path(__file__).with_name("prepare.py")], check=True)
    (ROOT / "Release_Before_Build.json").write_bytes(
        Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json").read_bytes())
    recipe().freeze()
    destination = ROOT / "Launcher/Source/DinkleLauncher"
    assert not destination.exists()
    paths = [LAUNCHER / name for name in ("CMakeLists.txt", "README.md", "build-linux.sh")]
    for directory in ("src", "assets", "tests"):
        paths.extend(p for p in (LAUNCHER / directory).rglob("*") if p.is_file())
    rows = []
    for path in sorted(paths):
        relative = path.relative_to(LAUNCHER)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        assert sha(path) == sha(target)
        rows.append({"path": relative.as_posix(), "sha256": sha(target)})
    save("launcher-source-manifest.json", {"files": rows, "source": str(LAUNCHER),
                                           "snapshot": str(destination)})


def build_core():
    recipe().build()
    path = ROOT / "WXL/build-receipt.json"
    receipt = json.loads(path.read_text())
    receipt["scope"] = "Opt-in suppression of the five native casting failure fizzle SoundEntries"
    receipt["task_build_runner"] = {"path": str(Path(__file__)), "sha256": sha(__file__)}
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


def configure(source, build, platform, *flags):
    command([CMAKE, "-S", source, "-B", build, "-G", "Visual Studio 18 2026", "-A", platform,
             "-DCMAKE_GENERATOR_INSTANCE=C:/Program Files/Microsoft Visual Studio/18/Community", *flags],
            build.name + "-configure")


def compile_release(build, *targets):
    args = [CMAKE, "--build", build, "--config", "Release", "--parallel", "2"]
    if targets:
        args += ["--target", *targets]
    command(args, build.name + "-build")


def build_launchers():
    manifest = json.loads((ROOT / "launcher-source-manifest.json").read_text())
    source = Path(manifest["snapshot"])
    for row in manifest["files"]:
        assert sha(source / row["path"]) == row["sha256"]
    fixture = ROOT / "HookFixture"
    fixture.mkdir()
    shutil.copy2(ROOT / "hook_test.cpp", fixture / "hook_test.cpp")
    (fixture / "CMakeLists.txt").write_text(
        'cmake_minimum_required(VERSION 3.20)\nproject(CastFailureSoundTests LANGUAGES CXX)\n'
        'set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded")\n'
        'add_executable(SoundHookTests hook_test.cpp)\n'
        'target_compile_features(SoundHookTests PRIVATE cxx_std_17)\n', encoding="utf-8")
    hook_build = ROOT / "Build/hook-win32"
    configure(fixture, hook_build, "Win32")
    compile_release(hook_build)
    for setting in ("on", "off"):
        command([hook_build / "Release/SoundHookTests.exe", setting], "hook-" + setting)
    test_build = ROOT / "Build/launcher-ui-tests"
    configure(source / "tests", test_build, "x64")
    compile_release(test_build)
    command([CMAKE.parent / "ctest.exe", "--test-dir", test_build, "-C", "Release", "--output-on-failure"],
            "launcher-ui-tests")
    binaries = {}
    for variant in ("client", "repack"):
        build = ROOT / "Build" / ("launcher-" + variant)
        configure(source, build, "x64", "-DDINKLE_CLIENT_ONLY=" + ("ON" if variant == "client" else "OFF"))
        compile_release(build)
        binary = build / "Release" / ("FromTheAshesClientLauncher.exe" if variant == "client"
                                       else "DinklepackLauncher.exe")
        binaries[variant] = {"path": str(binary), "sha256": sha(binary)}
    for row in manifest["files"]:
        assert sha(source / row["path"]) == row["sha256"]
        assert sha(LAUNCHER / row["path"]) == row["sha256"], "Canonical launcher drift"
    save("launcher-build-receipt.json", {"passed": True, "version": "1.8.33", "binaries": binaries,
                                         "ui_suites": 2, "hook_cases": 80, "gameplay_verified": False})
    print("PASS both launcher UI suites, both hook modes, both launcher builds", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "core", "launchers"))
    mode = parser.parse_args().mode
    delivery = module(WXL / "scripts/wxl-gear-recolor/tools/deploy_set_tooltips.py", "audio_delivery")
    with delivery.lease("WarcraftXL-build.lock" if mode != "launchers" else "Launcher-build.lock"):
        {"freeze": freeze, "core": build_core, "launchers": build_launchers}[mode]()
