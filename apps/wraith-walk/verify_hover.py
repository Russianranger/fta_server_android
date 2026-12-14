"""Compile the actual WarcraftXL hover and shoulder callbacks against native-call adapters."""
from pathlib import Path
import importlib.util
import subprocess
import prepare as task

SOURCE = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL\scripts\wxl-character-animation-lab\src\CharacterAnimationLab.cpp")


def main():
    spec = importlib.util.spec_from_file_location("wraith_hover_verify", Path(__file__).with_name("verify.py"))
    verify = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verify)
    signatures = ("bool IsHoverRequest(", "bool ApplyHoverSequence(", "bool HasRightArmKeyBone(",
                  "void ApplyWraithShoulderPose(", "void OnUnitSetAnimationComplete(")
    source = SOURCE.read_text()
    functions = "\n".join(verify.extract(source, signature) for signature in signatures)
    functions = functions.replace("__try", "try").replace("__except (EXCEPTION_EXECUTE_HANDLER)", "catch (...)")
    fixture = Path(__file__).with_name("hover_fixture.cpp.in").read_text().replace("@FUNCTIONS@", functions)
    out = task.ROOT / "Verification/Hover"
    out.mkdir(parents=True, exist_ok=True)
    (out / "fixture.cpp").write_text(fixture, encoding="utf-8")
    (out / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.25)\n"
        "project(WraithHoverFixture LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\n"
        "add_executable(fixture fixture.cpp)\n", encoding="utf-8")
    for name, command in (("configure", [verify.CMAKE, "-S", out, "-B", out / "build", "-G", "Visual Studio 18 2026"]),
                         ("build", [verify.CMAKE, "--build", out / "build", "--config", "Debug", "--parallel", "1"]),
                         ("run", [out / "build/Debug/fixture.exe"])):
        result = subprocess.run(list(map(str, command)), capture_output=True, text=True)
        (out / (name + ".log")).write_text(result.stdout + result.stderr, encoding="utf-8")
        assert result.returncode == 0, (name, result.stdout[-2000:], result.stderr[-2000:])
    assert source.count("if (ApplyHoverSequence(args))") == 1
    return dict(passed=True, source_sha256=task.sha(SOURCE.read_bytes()), extracted_callbacks=list(signatures),
                result=result.stdout.strip(), native_gameplay_verified=False)
