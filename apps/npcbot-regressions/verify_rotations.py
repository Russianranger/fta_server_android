"""Compile extracted NPCBot rotation decisions and exercise their failure boundaries."""
from pathlib import Path
import argparse
import importlib
import subprocess

from verify import definition, REPO


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cmake", default="cmake")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    common = r'''
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>
#include "SpellChargeState.h"
using uint8 = std::uint8_t;
using uint32 = std::uint32_t;
using uint64 = std::uint64_t;
using int32 = std::int32_t;
using int64 = std::int64_t;
static unsigned checks = 0;
void expect(bool condition, char const* message)
{
    ++checks;
    if (!condition)
    {
        std::cerr << "FAIL: " << message << '\n';
        std::exit(1);
    }
}
'''
    support, bodies, cases = [], [], []
    for name in ["shared_rotation_cases", "hybrid_rotation_cases", "caster_rotation_cases", "melee_rotation_cases"]:
        module = importlib.import_module(name)
        declarations, implementations, tests = module.build_cases(definition)
        support.append(declarations)
        bodies.append(implementations)
        cases.append(tests)
    source = common + "\n".join(declaration + implementation for declaration, implementation in zip(support, bodies))
    source += "\nint main()\n{\n" + "\n".join(cases)
    source += '\nstd::cout << "PASS: " << checks << " extracted rotation checks\\n";\n}\n'
    (output / "rotations.cpp").write_text(source, encoding="utf-8", newline="\n")
    includes = (REPO / "src/server/game/Entities/Player").as_posix()
    (output / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.25)\nproject(NpcBotRotations LANGUAGES CXX)\n"
        "set(CMAKE_CXX_STANDARD 20)\nadd_executable(npcbot-rotations rotations.cpp)\n"
        f'target_include_directories(npcbot-rotations PRIVATE "{includes}")\n', encoding="utf-8")
    for command in [
        [args.cmake, "-S", str(output), "-B", str(output / "build"), "-G", "Visual Studio 18 2026"],
        [args.cmake, "--build", str(output / "build"), "--config", "Release", "--parallel", "2"],
        [str(output / "build/Release/npcbot-rotations.exe")],
    ]:
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
