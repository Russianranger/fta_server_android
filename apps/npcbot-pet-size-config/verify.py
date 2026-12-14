"""Compile production scaling methods with host stubs and compare defaults with previous behavior."""
import json
import math
from pathlib import Path
import re
import subprocess
import maintain as task

REPO, ROOT, BASE = task.REPO, task.ROOT / "Checks", task.BASE
NPCBOTS = Path("src/server/game/AI/NpcBots")


def method(text, signature):
    start = text.index(signature)
    brace = text.index("{", start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def previous_overrides(relative):
    text = subprocess.check_output(["git", "show", f"{BASE}:{relative.as_posix()}"], cwd=REPO, text=True)
    text = text[text.index("//fix scale"):]
    text = text[:text.index("botPet = myPet;")]
    cases, values = [], {}
    for line in text.splitlines():
        match = re.search(r"case (BOT_PET_\w+):", line)
        if match:
            cases.append(match[1])
        match = re.search(r"myPet->SetObjectScale\(([0-9.]+)f\)", line)
        if match:
            values.update({case: float(match[1]) for case in cases})
        if "break;" in line:
            cases = []
    return values


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    config = (REPO / NPCBOTS / "botconfig.cpp").read_text()
    common = (REPO / NPCBOTS / "botcommon.h").read_text()
    common = common[common.index("enum BotPetTypes"):common.index("enum BotPetOriginalEntries")]
    entries = {name: int(value) for name, value in re.findall(r"(BOT_PET_\w+)\s*=\s*(\d+)", common)}
    rows = re.findall(r'\{ (BOT_PET_\w+), "(NpcBot\.Pet\.Scale\.\w+)", ([0-9.]+)f \}', config)
    with task.connect() as connection, connection.cursor() as cursor:
        models = task.pet_models(cursor)
    old = previous_overrides(NPCBOTS / "bot_hunter_ai.cpp")
    old.update(previous_overrides(NPCBOTS / "bot_warlock_ai.cpp"))
    expected = []
    for name, option, value in rows:
        entry = entries[name]
        scales = [r["scale"] for r in models if r["entry"] == entry]
        assert scales, name
        assert all(math.isclose(float(value), old.get(name, scale), abs_tol=0.000002) for scale in scales), name
        expected.append((entry, option, float(value)))
    actual_types = {name for name in entries if not name.startswith("BOT_PET_REUSE") and name != "BOT_PET_INVALID"}
    assert {r[0] for r in rows} == actual_types
    assert len({r[1] for r in rows}) == len(rows) == 52
    fragment = dict(re.findall(r"^(NpcBot\.Pet\.Scale\.\w+) = ([0-9.]+)$", task.defaults(), re.M))
    assert fragment == {option: value for _, option, value in rows}
    (ROOT / "Defaults_Baseline.json").write_text(json.dumps(expected, indent=2) + "\n")

    catalog = config[config.index("struct BotPetScaleConfig"):config.index("static void LoadBotPetScaleConfig")]
    enum = "enum BotPetTypes {\n" + ",\n".join(f"{name} = {value}" for name, value in entries.items()) + "\n};\n"
    source = r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <string>
#include <unordered_map>
using uint32 = std::uint32_t;
using int32 = std::int32_t;
struct ConfigStub
{
    std::unordered_map<std::string, float> values;
    unsigned reads = 0;
    template<class T> T GetOption(char const* name, T fallback)
    {
        ++reads;
        auto found = values.find(name);
        return found == values.end() ? fallback : T(found->second);
    }
} configStub;
auto sConfigMgr = &configStub;
unsigned warnings = 0;
#define BOT_LOG_ERROR(...) (++warnings)
struct BotCfg
{
    static float GetPetScale(uint32 entry, float fallback);
    static uint32 GetPetScaleConfigRevision();
};
'''
    source += enum + catalog + method(config, "static void LoadBotPetScaleConfig()") + "\n"
    source += method(config, "float BotCfg::GetPetScale(") + "\n"
    source += method(config, "uint32 BotCfg::GetPetScaleConfigRevision()") + "\n"
    source += r'''
enum AuraTypes { SPELL_AURA_MOD_SCALE, SPELL_AURA_MOD_SCALE_2 };
float CalculatePct(float value, int32 pct) { return value * float(pct) / 100.0f; }
struct Unit
{
    virtual ~Unit() = default;
    float objectScale = 0.0f;
    int32 aura1 = 0, aura2 = 0;
    unsigned recalculations = 0;
    virtual float GetNativeObjectScale() const = 0;
    int32 GetTotalAuraModifier(AuraTypes type) const { return type == SPELL_AURA_MOD_SCALE ? aura1 : aura2; }
    bool IsPlayer() const { return false; }
    void SetObjectScale(float value) { objectScale = value; ++recalculations; }
    void RecalculateObjectScale();
};
struct Model { float DisplayScale = 1.0f; };
struct ObjectMgr { static Model const* ChooseDisplayId(Model const* model) { return model; } };
struct Creature : Unit
{
    Model model;
    uint32 entry = BOT_PET_SILITHID;
    bool bot = true;
    Model const* GetCreatureTemplate() const { return &model; }
    uint32 GetEntry() const { return entry; }
    bool IsNPCBotPet() const { return bot; }
    float GetNativeObjectScale() const override;
};
struct bot_pet_ai
{
    Creature* me;
    uint32 _petScaleConfigRevision = 0;
    void UpdatePetScale();
};
bool near(float a, float b) { return std::abs(a - b) < 0.000002f; }
'''
    source += method((REPO / "src/server/game/Entities/Unit/Unit.cpp").read_text(),
                     "void Unit::RecalculateObjectScale()") + "\n"
    source += method((REPO / "src/server/game/Entities/Creature/Creature.cpp").read_text(),
                     "float Creature::GetNativeObjectScale() const") + "\n"
    source += method((REPO / NPCBOTS / "bpet_ai.cpp").read_text(), "void bot_pet_ai::UpdatePetScale()") + "\n"
    source += "int main()\n{\n    LoadBotPetScaleConfig();\n"
    for entry, _, value in expected:
        source += f"    assert(near(BotCfg::GetPetScale({entry}, 9.0f), {value}f));\n"
    source += r'''
    Creature pet;
    bot_pet_ai ai{ &pet };
    ai.UpdatePetScale();
    assert(near(pet.objectScale, 0.75f));
    unsigned reads = configStub.reads;
    unsigned recalcs = pet.recalculations;
    for (int tick = 0; tick < 10000; ++tick)
        ai.UpdatePetScale();
    assert(configStub.reads == reads && pet.recalculations == recalcs);
    configStub.values["NpcBot.Pet.Scale.Silithid"] = 0.4f;
    configStub.values["NpcBot.Pet.Scale.Infernal"] = 2.2f;
    LoadBotPetScaleConfig();
    pet.aura1 = 20;
    pet.aura2 = -5;
    ai.UpdatePetScale();
    assert(near(pet.objectScale, 0.55f));
    assert(near(BotCfg::GetPetScale(BOT_PET_INFERNAL, 1.5f), 2.2f));
    pet.aura1 = pet.aura2 = 0;
    pet.RecalculateObjectScale();
    assert(near(pet.objectScale, 0.4f));
    Creature normal;
    normal.bot = false;
    normal.model.DisplayScale = 1.7f;
    assert(near(normal.GetNativeObjectScale(), 1.7f));
    pet.entry = 999999;
    pet.model.DisplayScale = 0.88f;
    assert(near(pet.GetNativeObjectScale(), 0.88f));
    pet.entry = BOT_PET_SILITHID;
    for (float value : { -1.0f, 0.0f, 0.009f, 10.01f,
                        std::numeric_limits<float>::infinity(), std::numeric_limits<float>::quiet_NaN() })
    {
        configStub.values["NpcBot.Pet.Scale.Silithid"] = value;
        LoadBotPetScaleConfig();
        ai.UpdatePetScale();
        assert(near(pet.objectScale, 0.75f));
    }
    assert(warnings == 6);
    for (float value : { 0.01f, 10.0f })
    {
        configStub.values["NpcBot.Pet.Scale.Silithid"] = value;
        LoadBotPetScaleConfig();
        ai.UpdatePetScale();
        assert(near(pet.objectScale, value));
    }
    configStub.values.clear();
    LoadBotPetScaleConfig();
    ai.UpdatePetScale();
    assert(near(pet.objectScale, 0.75f));
    assert(near(BotCfg::GetPetScale(BOT_PET_WASP, 1.0f), 0.75f));
    std::cout << "All 52 defaults, reloads, aura expiry, invalid input and pet-only scope passed.\n";
}
'''
    cpp = ROOT / "Regression.cpp"
    cpp.write_text(source, encoding="utf-8")
    vcvars = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat")
    assert vcvars.exists()
    command = ROOT / "Regression.cmd"
    command.write_text(f'@echo off\ncall "{vcvars}" >nul\nif errorlevel 1 exit /b 1\n'
                       f'cl /nologo /EHsc /std:c++20 /W4 /WX /Fe:"{ROOT / "Regression.exe"}" '
                       f'/Fo:"{ROOT / "Regression.obj"}" "{cpp}"\nif errorlevel 1 exit /b 1\n'
                       f'"{ROOT / "Regression.exe"}"\n', encoding="utf-8")
    result = subprocess.run(["cmd.exe", "/d", "/c", str(command)], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (ROOT / "Regression.log").write_text(result.stdout, encoding="utf-8")
    print(result.stdout)
    assert result.returncode == 0, "See Checks/Regression.log"
    task.save(ROOT / "Regression.json", dict(passed=True, defaults_match_previous_source_and_live_models=True,
              pet_types=len(rows), actual_production_methods=True, reload=True, invalid_values=True,
              aura_expiry=True, non_bot_scope=True, no_config_reads_per_tick=True, gameplay_verified=False))


if __name__ == "__main__":
    main()
