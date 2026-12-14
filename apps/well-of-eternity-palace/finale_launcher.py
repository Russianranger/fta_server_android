"""Build both Windows launcher variants and stage only the reviewed projection-enforcement hunks."""
from difflib import SequenceMatcher, unified_diff
from pathlib import Path
import subprocess
from finale_assets import ROOT, common

SOURCE = Path(r"F:\Desktop\Dinklepack\Source\DinkleLauncher")
FILES = ("CMakeLists.txt", "src/main.cpp", "src/main_linux.cpp", "src/DinklepackLauncher.rc")
FOLDER = ROOT / "Launcher"


def source_hashes():
    paths = [SOURCE / "CMakeLists.txt"]
    for folder in ("src", "assets"):
        paths.extend(p for p in (SOURCE / folder).rglob("*") if p.is_file())
    return {str(p): common.digest(p) for p in sorted(paths)}


def run(label, args):
    with (FOLDER / (label + ".log")).open("wb") as log:
        result = subprocess.run(list(map(str, args)), stdout=log, stderr=subprocess.STDOUT)
    assert result.returncode == 0, f"Inspect {FOLDER / (label + '.log')}"


def build():
    inputs = source_hashes()
    patch = ""
    for name in FILES:
        before = (FOLDER / "Before" / name).read_text(encoding="utf-8")
        after = (SOURCE / name).read_text(encoding="utf-8")
        patch += "".join(unified_diff(before.splitlines(True), after.splitlines(True),
                                    fromfile="a/" + name, tofile="b/" + name))
    assert patch and 'projectedTextures' in patch
    Path(__file__).with_name("launcher_projected.patch").write_text(patch, encoding="utf-8", newline="\n")
    test = FOLDER / "Tests"
    test.mkdir(exist_ok=True)
    template = Path(__file__).with_name("launcher_projection_test.cpp.in").read_text()
    (test / "projection.cpp").write_text(template.replace("@SOURCE@", SOURCE.as_posix()), encoding="utf-8")
    (test / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.20)\n'
        'project(ProjectionTests LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 17)\n'
        'foreach(variant repack client)\n'
        '  add_executable(${variant} projection.cpp)\n'
        '  target_compile_definitions(${variant} PRIVATE UNICODE _UNICODE WIN32_LEAN_AND_MEAN NOMINMAX)\n'
        '  target_link_libraries(${variant} PRIVATE comctl32 shell32 msimg32 ole32)\n'
        'endforeach()\ntarget_compile_definitions(client PRIVATE DINKLE_CLIENT_ONLY)\n', encoding="utf-8")
    run("test-configure", ["cmake", "-S", test, "-B", test / "build", "-G", "Visual Studio 18 2026"])
    run("test-build", ["cmake", "--build", test / "build", "--config", "Debug", "--parallel", "2",
                       "--", "/nr:false"])
    for variant in ("client", "repack"):
        import uuid
        run("test-" + variant, [test / "build/Debug" / (variant + ".exe"),
                                test / ("Fixture_" + variant + "_" + uuid.uuid4().hex)])
    products = {}
    for variant, option, filename in (("repack", "OFF", "DinklepackLauncher.exe"),
                                     ("client", "ON", "FromTheAshesClientLauncher.exe")):
        build_dir = FOLDER / ("build-" + variant)
        run(variant + "-configure", ["cmake", "-S", SOURCE, "-B", build_dir, "-G", "Visual Studio 18 2026",
                                      "-DDINKLE_CLIENT_ONLY=" + option])
        run(variant + "-build", ["cmake", "--build", build_dir, "--config", "Release", "--parallel", "2",
                                  "--", "/nr:false"])
        product = build_dir / "Release" / filename
        products[variant] = dict(path=str(product), sha256=common.digest(product))
    assert inputs == source_hashes(), "Launcher source changed during build"
    common.save(FOLDER / "Build.json", dict(passed=True, inputs=inputs, products=products,
                                           windows_tests=True, linux_source_only=True))
    print("Both Windows launcher variants built and production config tests passed", flush=True)


def stage():
    receipt = common.load(FOLDER / "Build.json")
    assert receipt["passed"] and receipt["inputs"] == source_hashes()
    plan = []
    for kind, roots in (("repack", common.SERVERS), ("client", common.CLIENTS)):
        product = receipt["products"][kind]
        for label, root in roots.items():
            target = root / Path(product["path"]).name
            plan.append(dict(path=product["path"], target=str(target), sha256=product["sha256"],
                             before_sha256=common.digest(target) if target.exists() else None))
            if kind != "repack":
                continue
            for name in FILES:
                target = root / "Source/DinkleLauncher" / name
                current = target.read_bytes() if target.exists() else None
                result = (SOURCE / name).read_bytes()
                if current is not None:
                    old = (FOLDER / "Before" / name).read_text(encoding="utf-8").splitlines(True)
                    final = result.decode("utf-8").replace("\r\n", "\n").splitlines(True)
                    text = current.decode("utf-8").replace("\r\n", "\n")
                    for group in SequenceMatcher(a=old, b=final, autojunk=False).get_grouped_opcodes(3):
                        before = "".join(old[group[0][1]:group[-1][2]])
                        after = "".join(final[group[0][3]:group[-1][4]])
                        if text.count(before) == 1:
                            text = text.replace(before, after, 1)
                        else:
                            assert text.count(after) == 1, (target, "Unreviewed launcher mirror drift")
                    result = text.replace("\n", "\r\n" if b"\r\n" in current else "\n").encode("utf-8")
                candidate = FOLDER / "Staged" / label / name
                common.publisher.install_bytes(candidate, result)
                plan.append(dict(path=str(candidate), target=str(target), sha256=common.sha(result),
                                 before_sha256=common.sha(current) if current is not None else None))
    common.save(FOLDER / "Plan.json", plan)
    for kind, product in receipt["products"].items():
        common.copy(product["path"], ROOT / "Share" / ("Server" if kind == "repack" else "Client") /
                    Path(product["path"]).name)
    for name in FILES:
        common.copy(SOURCE / name, ROOT / "Share/Source/DinkleLauncher" / name)


def preflight():
    receipt = common.load(FOLDER / "Build.json")
    assert receipt["passed"] and receipt["inputs"] == source_hashes()
    common.publisher.closed(("DinklepackLauncher", "FromTheAshesClientLauncher", "WoW", "WarcraftXLHost"))
    for row in common.load(FOLDER / "Plan.json"):
        target = Path(row["target"])
        assert common.digest(row["path"]) == row["sha256"]
        assert (common.digest(target) if target.exists() else None) in (row["before_sha256"], row["sha256"])


def publish():
    preflight()
    rows = [common.copy(r["path"], r["target"]) for r in common.load(FOLDER / "Plan.json")]
    common.save(FOLDER / "Published.json", rows)
    return rows


if __name__ == "__main__":
    build()
    stage()
