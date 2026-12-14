"""Compile production rate methods and the production altbot award block, not a rewritten policy."""
from pathlib import Path
import json
import re
import subprocess
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Altbot_Owner_XP_20261018').resolve()
CMAKE = Path(r'C:\Program Files\CMake\bin\cmake.exe')


def method(text, signature):
    start = text.index('{', text.index(signature))
    depth = 1
    at = start + 1
    while depth:
        depth += (text[at] == '{') - (text[at] == '}')
        at += 1
    return text[start:at]


def main():
    dynamic = (REPO / 'modules/mod-dynamic-xp/src/dynamicxp.cpp').read_text()
    individual = (REPO / 'modules/mod-individual-xp/src/individual_xp.cpp').read_text()
    core = (REPO / 'src/server/game/AI/NpcBots/botdatamgr.cpp').read_text()
    hook = (REPO / 'src/server/game/Scripting/ScriptDefines/PlayerScript.cpp').read_text()
    reward = method(core, 'void BotDataMgr::RewardAltBotXP(')
    assert 'snapshot.xpRate' not in reward and 'Dynamic.XP.Rate' not in reward
    assert reward.count('OnPlayerApplyXPRate(owner, xp)') == 1 and 'OnPlayerGiveXP' not in reward
    assert 'OnPlayerApplyXPRate(player, amount)' in method(hook, 'void ScriptMgr::OnPlayerApplyXPRate(')
    assert 'PLAYERHOOK_ON_APPLY_XP_RATE' in dynamic.split('void OnPlayerLogin')[0]
    assert 'RewardAltBotXP(bot, owner, resolvedXP, nullptr, 1.0f)' in core
    kill = (REPO / 'src/server/game/Entities/Player/KillRewarder.cpp').read_text()
    assert 'RewardAltBotXP(bot, owner, xp, _victim, _groupRate)' in kill
    award = reward[reward.index('sScriptMgr->OnPlayerApplyXPRate(owner, xp);'):reward.index('    if (!xp)')]
    source = r'''
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <string>
#include <unordered_map>
using uint32 = uint32_t;
struct PlayerXpRate { float XPRate = 1; };
struct Data
{
    PlayerXpRate pref;
    bool present = true;
    template<class T> T* Get(char const*) { return present ? &pref : nullptr; }
};
struct Player
{
    uint32 level = 55;
    bool slow = false;
    Data CustomData;
    uint32 GetLevel() const { return level; }
};
namespace LevelingChallenges { enum class Id { SlowSteady }; }
struct Challenge
{
    bool IsActive(Player* player, LevelingChallenges::Id) { return player->slow; }
} challenge;
auto* sLevelingChallengeMgr = &challenge;
struct { bool Enabled = true; } individualXp;
bool dynamicXpEnabled = true;
std::array<float, 8> dynamicXpRates{1, 2, 3, 4, 5, 6, 7, 8};
struct Config
{
    std::unordered_map<std::string, float> values;
    template<class T> T GetOption(std::string const& key, T fallback)
    {
        auto it = values.find(key);
        return it == values.end() ? fallback : static_cast<T>(it->second);
    }
} config;
auto* sConfigMgr = &config;
namespace Acore
{
    std::string StringFormat(char const*, uint32 first, uint32 last)
    {
        return "Dynamic.XP.Rate." + std::to_string(first) + "-" + std::to_string(last);
    }
}
'''
    source += 'float GetDynamicXpRate(Player const* player) ' + method(dynamic, 'float GetDynamicXpRate(')
    source += '\nvoid LoadDynamic() ' + method(dynamic, 'void OnBeforeConfigLoad(')
    for name, text in [('Dynamic', dynamic), ('Individual', individual)]:
        source += '\nnamespace ' + name + ' {\n'
        if name == 'Individual':
            source += 'float GetRate(Player* player) ' + method(text, 'static float GetRate(')
        source += '\nvoid ApplyRate(Player* player, uint32& amount) ' + method(text, 'static void ApplyRate(')
        source += '\nvoid Normal(Player* player, uint32& amount) ' + method(text, 'void OnPlayerGiveXP(')
        source += '\nvoid Pure(Player* player, uint32& amount) ' + method(text, 'void OnPlayerApplyXPRate(')
        source += '\n}\n'
    source += r'''
struct ScriptMgr
{
    bool reversed = false;
    uint32 rateQueries = 0;
    uint32 rewardEvents = 0;
    void OnPlayerGiveXP(Player*, uint32&, void*, uint32) { ++rewardEvents; }
    void OnPlayerApplyXPRate(Player* player, uint32& amount)
    {
        ++rateQueries;
        if (reversed) { Individual::Pure(player, amount); Dynamic::Pure(player, amount); }
        else { Dynamic::Pure(player, amount); Individual::Pure(player, amount); }
    }
} scripts;
auto* sScriptMgr = &scripts;
uint32 Award(Player* owner, uint32 xp)
{
'''
    source += award + '\nreturn xp;\n}\n'
    source += r'''
unsigned checks = 0;
void Check(bool result, char const* message)
{
    ++checks;
    if (!result) { std::fprintf(stderr, "FAIL: %s\n", message); std::exit(1); }
}
uint32 Normal(Player* player, uint32 amount)
{
    if (scripts.reversed) { Individual::Normal(player, amount); Dynamic::Normal(player, amount); }
    else { Dynamic::Normal(player, amount); Individual::Normal(player, amount); }
    return amount;
}
int main()
{
    Player owner;
    LoadDynamic();
    for (bool reverse : {false, true})
    for (uint32 level : {1U, 9U, 10U, 19U, 20U, 29U, 30U, 39U, 40U, 49U, 50U, 59U, 60U, 69U, 70U, 79U, 80U})
    for (float personal : {0.1f, 0.5f, 1.0f, 2.0f, 4.0f})
    for (uint32 base : {1U, 5U, 100U, 1000U})
    {
        scripts.reversed = reverse;
        owner.level = level;
        owner.CustomData.pref.XPRate = personal;
        uint32 const normal = Normal(&owner, base);
        uint32 const expected = uint32(std::round(double(normal) * 1.3));
        uint32 const before = scripts.rateQueries;
        Check(Award(&owner, base) == expected, "same module rounding, then one 30% bonus");
        Check(scripts.rateQueries == before + 1 && scripts.rewardEvents == 0, "rates once, no reward side effects");
    }
    owner.level = 55;
    owner.CustomData.pref.XPRate = 1;
    Check(Award(&owner, 100) == 780, "controller's level-55 bracket, not the alt's bracket");
    owner.CustomData.pref.XPRate = 2;
    Check(Award(&owner, 100) == 1560, "live controller preference changes without resummon");
    Check(Award(&owner, 200) == 3120, "incoming doubled world rate is preserved once");
    config.values["Dynamic.XP.Rate.50-59"] = 3;
    LoadDynamic();
    Check(Award(&owner, 100) == 780, "dynamic config reload changes both paths");
    config.values["Dynamic.XP.Rate"] = 0;
    LoadDynamic();
    Check(Award(&owner, 100) == 260, "disabled dynamic module contributes no multiplier");
    individualXp.Enabled = false;
    Check(Award(&owner, 100) == 130, "bonus remains with both rate modules disabled");
    individualXp.Enabled = true;
    owner.slow = true;
    Check(Award(&owner, 100) == 130 && owner.CustomData.pref.XPRate == 2,
        "effective Oath normalization preserves preference");
    owner.slow = false;
    owner.CustomData.present = false;
    Check(Award(&owner, 100) == 130, "missing preference keeps the ordinary default path");
    Check(Award(&owner, 0) == 0, "zero XP is not fabricated");
    Check(Award(&owner, std::numeric_limits<uint32>::max()) == std::numeric_limits<uint32>::max(),
        "bonus saturates safely");
    std::printf("PASS: %u production rate and award checks\n", checks);
}
'''
    folder = ROOT / 'RateFixture'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'Rates.cpp').write_text(source, encoding='utf-8', newline='\n')
    (folder / 'CMakeLists.txt').write_text(
        'cmake_minimum_required(VERSION 3.20)\nproject(AltBotRates LANGUAGES CXX)\n'
        'set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded")\nadd_executable(altbot-rates Rates.cpp)\n'
        'target_compile_features(altbot-rates PRIVATE cxx_std_20)\n'
        'target_compile_options(altbot-rates PRIVATE /W4 /WX /permissive-)\n', encoding='utf-8', newline='\n')
    commands = [[str(CMAKE), '-S', str(folder), '-B', str(ROOT / 'RateBuild'), '-G', 'Visual Studio 18 2026',
        '-A', 'x64', '-DCMAKE_GENERATOR_INSTANCE=C:/Program Files/Microsoft Visual Studio/18/Community'],
        [str(CMAKE), '--build', str(ROOT / 'RateBuild'), '--config', 'Release']]
    for index, command in enumerate(commands):
        with (ROOT / f'RateFixture_{index}.log').open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    output = subprocess.check_output([str(ROOT / 'RateBuild/Release/altbot-rates.exe')], text=True)
    count = int(re.search(r'PASS: (\d+) production', output)[1])
    (ROOT / 'RateFixture.json').write_text(json.dumps(dict(passed=True, checks=count,
        actual_production_bodies=True, hook_wiring_checked=True, reward_side_effects_replayed=False), indent=2) + '\n')
    print(output, end='')


if __name__ == '__main__':
    main()
