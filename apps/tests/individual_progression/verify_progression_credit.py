"""Run extracted production progression code and optionally check its real core headers."""

from pathlib import Path
import argparse
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET


def block(source, marker):
    """Find a C++ body while ignoring braces in comments and quoted literals."""
    start = source.index(marker)
    masked = re.sub(
        r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
        lambda match: re.sub(r"[^\n]", " ", match.group()),
        source,
        flags=re.DOTALL,
    )
    opening = masked.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (masked[end] == "{") - (masked[end] == "}")
        end += 1
    return source[start:end]


def generate(repo, output):
    module = repo / "modules/mod-individual-progression/src"
    header = (module / "IndividualProgression.h").read_text(encoding="utf-8")
    manager = (module / "IndividualProgression.cpp").read_text(encoding="utf-8")
    player = (module / "IndividualProgressionPlayer.cpp").read_text(encoding="utf-8")
    control = (module / "IndividualProgressionPlayerControl.cpp").read_text(encoding="utf-8")
    spells = (module / "spellScripts/spellScripts.cpp").read_text(encoding="utf-8")
    enums = "\n".join(block(header, "enum " + name) + ";" for name in (
        "ProgressionBossIDs", "ProgressionQuestIDs", "ProgressionAchievements", "ProgressionState"
    ))
    globals_code = "\n".join(block(manager, marker) + ";" for marker in (
        "std::unordered_map<uint32, ProgressionState> const ProgressionBossMap",
        "struct ProgressionBossAchievement",
        "std::array<ProgressionBossAchievement, 25> const ProgressionBossAchievements",
    ))
    helpers = "\n".join(block(manager, marker) for marker in (
        "bool RewardProgressionQuest(", "uint32 GetCompletedAchievementDate("
    ))
    methods = "\n".join(block(manager, marker) for marker in (
        "bool IndividualProgression::IsValidProgressionState(",
        "uint8 IndividualProgression::GetPlayerProgressionFromQuests(",
        "uint8 IndividualProgression::GetAccountProgression(",
        "uint8 IndividualProgression::GetStoredMaxProgression(",
        "void IndividualProgression::SaveMaxProgression(",
        "uint8 IndividualProgression::GetPendingProgression(",
        "void IndividualProgression::SavePendingProgression(",
        "void IndividualProgression::ClearPendingProgression(",
        "void IndividualProgression::PreserveProgressionAchievements(",
        "void IndividualProgression::RestoreProgressionAchievements(",
        "bool IndividualProgression::SetProgressionState(",
        "void IndividualProgression::UpdateProgressionState(",
        "void IndividualProgression::ForceUpdateProgressionState(",
        "void IndividualProgression::LoadCustomProgressionEntries(",
        "bool IndividualProgression::hasCustomProgressionValue(",
        "void IndividualProgression::checkIPProgression(",
        "bool IndividualProgression::checkCustomKillProgression(",
        "void IndividualProgression::checkKillProgression(",
        "void IndividualProgression::RewardKillProgression(",
        "void IndividualProgression::UpdateProgressionAchievements(",
    ))
    controls = "\n".join(block(control, marker) for marker in (
        "std::string SanitizeForAddon(",
        "char const* GetProgressionName(",
        "uint8 GetProgressionCap(",
        "uint8 GetMaxSelectableProgression(",
        "bool HasCurrencyCost(",
        "bool ValidatePlayerProgressionChange(",
        "bool TryChangeProgression(",
        "void SendAddonState(",
        "void IndividualProgression::NotifyProgressionChanged(",
    ))
    core_player = (repo / "src/server/game/Entities/Player/Player.cpp").read_text(encoding="utf-8")
    core_object = (repo / "src/server/game/Entities/Object/Object.cpp").read_text(encoding="utf-8")
    eligibility = "\n".join([
        block(core_object, "bool WorldObject::HasAllowedLooter("),
        block(core_player, "bool Player::IsAtGroupRewardDistance("),
        block(core_player, "bool Player::IsAtLootRewardDistance("),
    ])
    template = Path(__file__).with_name("progression_credit.cpp.in").read_text(encoding="utf-8")
    replacements = {
        "@@ENUMS@@": enums,
        "@@GLOBALS@@": globals_code,
        "@@HELPERS@@": helpers,
        "@@METHODS@@": methods,
        "@@CONTROLS@@": controls,
        "@@ELIGIBILITY@@": eligibility,
        "@@QUEST_HOOK@@": block(player, "void OnPlayerQuestReward("),
        "@@DEATH_HOOK@@": block(player, "void OnUnitDeath("),
        "@@SCROLL@@": block(spells, "class spell_individual_progression_scroll") + ";",
    }
    for marker, code in replacements.items():
        template = template.replace(marker, code)
    if "@@" in template:
        raise RuntimeError("Unexpanded fixture marker")
    output.mkdir(parents=True, exist_ok=True)
    generated = output / "progression_credit.cpp"
    generated.write_text(template, encoding="utf-8", newline="\n")
    return generated


def vs_command():
    override = os.environ.get("VSDEVCMD")
    if override:
        return Path(override)
    install = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    where = install / "Microsoft Visual Studio/Installer/vswhere.exe"
    if where.is_file():
        result = subprocess.check_output([
            str(where), "-latest", "-prerelease", "-products", "*",
            "-find", r"Common7\Tools\VsDevCmd.bat",
        ], text=True).strip()
        if result:
            return Path(result.splitlines()[0])
    raise RuntimeError("Set VSDEVCMD to the installed Visual Studio developer command file")


def msvc(output, name, options):
    response = output / (name + ".rsp")
    response.write_text("\n".join(options) + "\n", encoding="utf-8", newline="\n")
    batch = output / (name + ".cmd")
    batch.write_text(
        '@echo off\ncall "' + str(vs_command()) + '" -arch=x64 -host_arch=x64 >nul\n'
        'if errorlevel 1 exit /b 1\ncl @"' + str(response) + '"\nexit /b %errorlevel%\n',
        encoding="utf-8", newline="\n",
    )
    result = subprocess.run(
        ["cmd.exe", "/d", "/c", str(batch)], cwd=output, capture_output=True, text=True
    )
    (output / (name + ".log")).write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result


def real_header_checks(repo, output, build_dir):
    namespaces = {"m": "http://schemas.microsoft.com/developer/msbuild/2003"}
    projects = (
        ("modules/modules.vcxproj", "module_headers", (
            "modules/mod-individual-progression/src/IndividualProgression.cpp",
            "modules/mod-individual-progression/src/IndividualProgressionPlayer.cpp",
            "modules/mod-individual-progression/src/IndividualProgressionPlayerControl.cpp",
            "modules/mod-individual-progression/src/spellScripts/spellScripts.cpp",
        )),
        ("src/server/database/database.vcxproj", "database_headers", (
            "src/server/database/Database/Implementation/CharacterDatabase.cpp",
        )),
    )
    for project_path, name, sources in projects:
        project = ET.parse(build_dir / project_path)
        compile_options = next(
            group.find("m:ClCompile", namespaces)
            for group in project.findall("m:ItemDefinitionGroup", namespaces)
            if "Release|x64" in group.attrib.get("Condition", "")
        )
        includes = compile_options.findtext("m:AdditionalIncludeDirectories", namespaces=namespaces) or ""
        defines = compile_options.findtext("m:PreprocessorDefinitions", namespaces=namespaces) or ""
        additional = compile_options.findtext("m:AdditionalOptions", namespaces=namespaces) or ""
        options = ["/nologo", "/Zs", "/std:c++20", "/EHsc", "/MD", "/utf-8", "/W4", "/permissive-"]
        options.extend('/I"' + path + '"' for path in includes.split(";") if path and "%(" not in path)
        options.extend('/I"' + path + '"' for path in re.findall(r'/external:I\s+"([^"]+)"', additional))
        options.extend("/D" + value for value in defines.split(";")
            if value and "%(" not in value and '"' not in value)
        options.extend('"' + str(repo / relative) + '"' for relative in sources)
        msvc(output, name, options)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--header-build-dir", type=Path)
    args = parser.parse_args()
    repo, output = args.repo.resolve(), args.output_dir.resolve()
    if output == repo or repo in output.parents:
        parser.error("Use an external output directory")
    generated = generate(repo, output)
    if os.name == "nt":
        executable = output / "progression_credit.exe"
        msvc(output, "native_tests", [
            "/nologo", "/std:c++20", "/EHsc", "/utf-8", "/W4", "/WX",
            '"' + str(generated) + '"', '/Fe:"' + str(executable) + '"',
        ])
    else:
        executable = output / "progression_credit"
        compiler = os.environ.get("CXX") or shutil.which("c++")
        if not compiler:
            raise RuntimeError("C++20 compiler not found")
        subprocess.run([
            compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror", str(generated), "-o", str(executable)
        ], check=True)
    result = subprocess.run([str(executable)], capture_output=True, text=True)
    (output / "native_results.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    print(result.stdout + result.stderr, end="")
    if result.returncode:
        raise RuntimeError("Production progression regression check failed")
    if args.header_build_dir:
        real_header_checks(repo, output, args.header_build_dir.resolve())
        print("Actual core-header syntax checks passed; no worldserver build was configured or run.")
    (output / "verification.json").write_text(json.dumps({
        "native_tests": "passed", "actual_core_headers": bool(args.header_build_dir),
        "worldserver_build": False, "gameplay_test": False,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
