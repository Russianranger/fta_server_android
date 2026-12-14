"""Exercise selected upstream IP fixes using extracted production code and fake engine collaborators."""

from pathlib import Path
import argparse
import json
import subprocess

from verify_progression_credit import block, msvc


def generate(repo, output):
    module = repo / "modules/mod-individual-progression/src"
    header = (module / "IndividualProgression.h").read_text(encoding="utf-8")
    manager = (module / "IndividualProgression.cpp").read_text(encoding="utf-8")
    player = (module / "IndividualProgressionPlayer.cpp").read_text(encoding="utf-8")
    core_player = (repo / "src/server/game/Entities/Player/Player.cpp").read_text(encoding="utf-8")
    core_quest = (repo / "src/server/game/Entities/Player/PlayerQuest.cpp").read_text(encoding="utf-8")
    quest_def = (repo / "src/server/game/Quests/QuestDef.cpp").read_text(encoding="utf-8")
    tables = "\n".join(block(header, marker) + ";" for marker in (
        "struct IppPvPTitleData", "struct IppPvPAchievementData", "enum IppRanks",
        "enum PvPAchievements", "enum IppTitles",
        "IppPvPTitleData const TitleData", "IppPvPAchievementData const AchievementData",
    ))
    methods = "\n".join(block(manager, marker) for marker in (
        "bool RewardProgressionQuest(",
        "uint32 IndividualProgression::GetVanillaPvpKillRequirement(",
        "int8 IndividualProgression::GetEarnedVanillaPvpRank(",
        "int8 IndividualProgression::GetRecordedVanillaPvpRank(",
        "void IndividualProgression::CleanUpVanillaPvpTitles(",
        "void IndividualProgression::AwardEarnedVanillaPvpTitles(",
    ))
    teleport = block(player, "bool OnPlayerBeforeTeleport(")
    guard = teleport[teleport.index("{") + 1:teleport.index("        if (!sIndividualProgression->enabled")]
    template = Path(__file__).with_name("upstream_fixes.cpp.in").read_text(encoding="utf-8")
    replacements = {
        "@@TABLES@@": tables,
        "@@METHODS@@": methods,
        "@@TITLE@@": block(core_player, "void Player::SetTitle("),
        "@@KILL_CREDIT@@": block(core_quest, "void Player::KilledMonsterCredit("),
        "@@QUEST_RAID@@": block(quest_def, "bool Quest::IsRaidQuest(") + "\n"
            + block(quest_def, "bool Quest::IsAllowedInRaid("),
        "@@TELEPORT_GUARD@@": guard,
    }
    for marker, value in replacements.items():
        template = template.replace(marker, value)
    if "@@" in template:
        raise RuntimeError("Unexpanded fixture marker")
    output.mkdir(parents=True, exist_ok=True)
    generated = output / "upstream_fixes.cpp"
    generated.write_text(template, encoding="utf-8", newline="\n")
    return generated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--generate-only", action="store_true")
    args = parser.parse_args()
    repo, output = args.repo.resolve(), args.output_dir.resolve()
    if output == repo or repo in output.parents:
        parser.error("Use an external output directory")
    generated = generate(repo, output)
    if args.generate_only:
        print("Generated extracted production fixture; no compiler was invoked.")
        return
    executable = output / "upstream_fixes.exe"
    msvc(output, "upstream_tests", [
        "/nologo", "/std:c++20", "/EHsc", "/utf-8", "/W4", "/WX",
        '"' + str(generated) + '"', '/Fe:"' + str(executable) + '"',
    ])
    result = subprocess.run([str(executable)], capture_output=True, text=True)
    (output / "results.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    print(result.stdout + result.stderr, end="")
    if result.returncode:
        raise RuntimeError("Selected IP regression check failed")
    (output / "verification.json").write_text(json.dumps({
        "native_checks": "passed", "worldserver_build": False, "gameplay_test": False,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
