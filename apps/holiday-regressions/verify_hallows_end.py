"""Exercise extracted Horseman access, summon inheritance and NPCBot bucket decisions."""
import argparse
from pathlib import Path
import subprocess

REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "src/server/scripts/Events/hallows_end.cpp"


def definition(text, signature):
    start = text.index(signature)
    end = text.index("{", start) + 1
    depth = 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


SUPPORT = r'''
#include <algorithm>
#include <cmath>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <list>
#include <map>
#include <set>
#include <vector>
#include "DataMap.h"
using uint8 = std::uint8_t;
using uint16 = std::uint16_t;
using uint32 = std::uint32_t;
using SpellEffIndex = int;
using namespace std::chrono_literals;
static unsigned checks = 0;
void expect(bool pass, char const* label)
{
    ++checks;
    if (!pass) { std::cerr << "FAIL: " << label << '\n'; std::exit(1); }
}
struct ObjectGuid
{
    int value = 0;
    explicit operator bool() const { return value != 0; }
    bool operator<(ObjectGuid const& other) const { return value < other.value; }
    bool operator==(ObjectGuid const& other) const = default;
    int GetCounter() const { return value; }
};
using GuidSet = std::set<ObjectGuid>;
struct Position { float x = 0, y = 0, z = 0; };
using WorldLocation = Position;
struct Player;
struct Creature;
struct WorldObject : Position
{
    virtual ~WorldObject() = default;
    virtual Creature* ToCreature() { return nullptr; }
    virtual Creature const* ToCreature() const { return nullptr; }
    virtual Player* ToPlayer() { return nullptr; }
    int map = 1, phase = 1;
    bool visible = true, los = true;
    float GetDistance(Position const& other) const
    {
        return std::sqrt((x-other.x)*(x-other.x) + (y-other.y)*(y-other.y) + (z-other.z)*(z-other.z));
    }
    float GetDistance(WorldObject const* other) const { return GetDistance(*other); }
    bool IsWithinDistInMap(WorldObject const* other, float range) const
    {
        return map == other->map && GetDistance(other) <= range;
    }
    bool InSamePhase(WorldObject const* other) const { return phase == other->phase; }
    bool IsWithinLOSInMap(WorldObject const*) const { return los; }
    float GetPositionX() const { return x; }
    float GetPositionY() const { return y; }
    float GetPositionZ() const { return z; }
};
enum
{
    SPELL_CAST_OK, SPELL_CAST_FAILED,
    UNIT_STATE_CASTING = 1, UNIT_STATE_STUNNED = 2, UNIT_STATE_CONFUSED = 4,
    UNIT_STATE_FLEEING = 8, UNIT_STATE_IN_FLIGHT = 16,
    BOT_COMMAND_FULLSTOP = 1, BOT_COMMAND_INACTION = 2, BOT_COMMAND_ISSUED_ORDER = 4,
    BOT_COMMAND_MASK_NOCAST_ANY = 8,
    HOLIDAY_HALLOWS_END = 324,
    SPELL_THROW_WATER_BUCKET = 42340, SPELL_CREATE_BUCKET = 42349,
    SPELL_WATER_SPLASH = 42348, SPELL_FIRE_AURA_BASE = 42074,
    NPC_FIRE_TRIGGER = 23686,
    NPC_HEADLESS_HORSEMAN_MOUNTED = 23682, NPC_HORSEMAN_HEAD = 23775,
    NPC_PUMPKIN = 23694, NPC_PUMPKIN_FIEND = 23545,
    DATA_HORSEMAN_EVENT = 6, NOT_STARTED = 0, IN_PROGRESS = 1, DONE = 2,
    TEMPSUMMON_MANUAL_DESPAWN = 1, SPELL_SUMMONING_RHYME_TARGET = 42878,
    TALK_DEATH = 4, EVENT_HH_PLAYER_TALK = 1,
    TYPE_MOGRAINE_AND_WHITE_EVENT = 1, TYPE_ASHBRINGER_EVENT = 2
};
static bool holiday = true;
bool IsHolidayActive(int) { return holiday; }
static uint32 clockMs = 100;
uint32 getMSTime() { return clockMs; }
uint32 GetMSTimeDiffToNow(uint32 start) { return clockMs - start; }
struct Cast { uint32 spell; float x; bool triggered; };
struct Unit : WorldObject
{
    bool alive = true, douseOnSplash = false;
    int castResult = SPELL_CAST_OK;
    std::vector<Cast> casts;
    bool IsAlive() const { return alive; }
    ObjectGuid GetGUID() const { return {99}; }
    int CastSpell(Unit* target, uint32 id, bool triggered);
    int CastSpell(float x, float, float, uint32 id, bool triggered)
    {
        casts.push_back({id, x, triggered});
        return castResult;
    }
};
struct bot_ai
{
    uint32 gcd = 0, command = 0;
    uint32 GetGlobalCooldown() const { return gcd; }
    bool HasBotCommandState(uint32 flags) const { return command & flags; }
};
struct InstanceScript;
struct Creature : Unit
{
    uint32 entry = NPC_FIRE_TRIGGER, state = 0;
    uint8 bracket = 0;
    uint16 loot = 0;
    ObjectGuid guid;
    Player* owner = nullptr;
    bot_ai ai;
    DataMap CustomData;
    InstanceScript* instance = nullptr;
    bool active = true, bot = false, inWorld = true, combat = false, mounted = false;
    bool vehicle = false, charmed = false;
    Creature* ToCreature() override { return this; }
    Creature const* ToCreature() const override { return this; }
    uint32 GetEntry() const { return entry; }
    bool HasAura(uint32) const { return active; }
    bool IsNPCBot() const { return bot; }
    bool IsInWorld() const { return inWorld; }
    bool IsInCombat() const { return combat; }
    bool IsMounted() const { return mounted; }
    bool GetVehicle() const { return vehicle; }
    bool GetCharmerGUID() const { return charmed; }
    Player* GetBotOwner() const { return owner; }
    bot_ai* GetBotAI() { return &ai; }
    ObjectGuid GetGUID() const { return guid; }
    bool HasUnitState(uint32 flags) const { return state & flags; }
    void SetLootMode(uint16 value) { loot = value; }
    void DespawnOrUnsummon(std::chrono::milliseconds) {}
    void* FindMap() { return this; }
    InstanceScript* GetInstanceScript() { return instance; }
    void GetCreaturesWithEntryInRange(std::list<Creature*>& out, float range, uint32 desired);
};
int Unit::CastSpell(Unit* target, uint32 id, bool triggered)
{
    casts.push_back({id, target->x, triggered});
    if (douseOnSplash && id == SPELL_WATER_SPLASH)
        target->ToCreature()->active = false;
    return castResult;
}
static std::vector<Creature*> worldFires;
void Creature::GetCreaturesWithEntryInRange(std::list<Creature*>& out, float range, uint32 desired)
{
    for (Creature* fire : worldFires)
        if (fire->entry == desired && IsWithinDistInMap(fire, range))
            out.push_back(fire);
}
struct BotMgr
{
    std::map<ObjectGuid, Creature*> bots;
    auto const* GetBotMap() const { return &bots; }
};
struct Group
{
    bool lfg = false;
    ObjectGuid guid{7};
    bool isLFGGroup() const { return lfg; }
    ObjectGuid GetGUID() const { return guid; }
};
struct Player : Unit
{
    BotMgr bots;
    Group* group = nullptr;
    Player* ToPlayer() override { return this; }
    BotMgr* GetBotMgr() { return &bots; }
    Group* GetGroup() const { return group; }
};
struct LfgMgr
{
    uint32 dungeon = 285;
    std::vector<ObjectGuid> completed;
    uint32 GetDungeon(ObjectGuid) { return dungeon; }
    void FinishDungeon(ObjectGuid group, uint32, void*) { completed.push_back(group); }
} lfgMgr;
LfgMgr* sLFGMgr = &lfgMgr;
struct GroupMgr
{
    std::map<int, Group*> groups;
    Group* GetGroupByGUID(int guid) { return groups[guid]; }
} groupMgr;
GroupMgr* sGroupMgr = &groupMgr;
namespace lfg { constexpr uint32 LFG_DUNGEON_HEADLESS_HORSEMAN = 285; }
struct InstanceScript
{
    uint32 state = NOT_STARTED;
    uint32 GetData(uint32) const { return state; }
    void SetData(uint32, uint32 value) { state = value; }
};
struct GameObject : WorldObject
{
    InstanceScript instance;
    Creature body;
    bool hasInstance = true, existing = false, failSummon = false;
    int summons = 0;
    InstanceScript* GetInstanceScript() { return hasInstance ? &instance : nullptr; }
    Creature* FindNearestCreature(uint32, float) { return existing ? &body : nullptr; }
    Creature* SummonCreature(uint32, float, float, float, float, uint32, uint32)
    {
        ++summons;
        return failSummon ? nullptr : &body;
    }
};
namespace HolidayEncounter
{
    static uint8 selected = 60;
    uint8 SelectBracket(Player*, WorldObject const*) { return selected; }
    uint16 LootMode(uint8 bracket) { return bracket == 60 ? 4 : bracket == 70 ? 2 : 1; }
    void Apply(Creature* creature, uint8 bracket) { creature->bracket = bracket; }
    uint8 GetBracket(Creature const* creature) { return creature->bracket; }
}
struct SpellScript
{
    Unit* caster = nullptr;
    Unit* hit = nullptr;
    WorldLocation destination;
    virtual bool Load() { return true; }
    virtual void Register() {}
    Unit* GetCaster() const { return caster; }
    Unit* GetHitUnit() const { return hit; }
    Player* GetHitPlayer() const { return hit ? hit->ToPlayer() : nullptr; }
    WorldLocation const* GetExplTargetDest() const { return &destination; }
    struct Hook { void operator+=(int) {} } OnEffectHitTarget, OnObjectAreaTargetSelect;
};
#define PrepareSpellScript(Name) public:
#define SpellObjectAreaTargetSelectFn(...) 0
#define SpellEffectFn(...) 0
struct SummonList { void Summon(Creature*) {} void DespawnAll() {} };
struct SpellInfo { uint32 Id = SPELL_SUMMONING_RHYME_TARGET; };
struct EventMap { void ScheduleEvent(uint32, std::chrono::milliseconds) {} };
'''

CASES = r'''
    Player player, otherPlayer;
    Creature fire, second, training, cold, bot, secondBot;
    fire.guid = {1}; fire.x = 10;
    second.guid = {2}; second.x = 15;
    training.guid = {3}; training.entry = 23537; training.x = 11;
    cold.guid = {4}; cold.active = false; cold.x = 12;
    bot.guid = {5}; bot.bot = true; bot.owner = &player;
    secondBot.guid = {6}; secondBot.bot = true; secondBot.owner = &player;
    player.bots.bots = {{{5}, &bot}, {{6}, &secondBot}};
    worldFires = {&fire, &second, &training, &cold};
    spell_hallows_end_bucket_lands spell;
    spell.caster = &player; spell.hit = &fire; spell.destination.x = 10;
    std::list<WorldObject*> targets = {&player, &training, &second, &fire, &cold};
    spell.FilterBotTargets(targets);
    expect(targets.size() == 5 && targets.front() == &player, "player bucket catches retain native selection");
    spell.caster = &bot;
    spell.FilterBotTargets(targets);
    expect(targets.size() == 1 && targets.front() == &fire,
        "bot water prefers impact fire, excluding catches and training");
    targets = {&player, &training, &cold};
    spell.FilterBotTargets(targets);
    expect(targets.empty(), "no bot splash or training credit when all village fires are out");

    spell.caster = &player; spell.Load(); spell.HandleDummy(0);
    expect(player.casts.size() == 1 && player.casts[0].spell == SPELL_WATER_SPLASH,
        "player still splashes original fire");
    expect(bot.casts.size() == 1 && secondBot.casts.size() == 1, "each owned idle bot assists once");
    expect(bot.casts[0].x != secondBot.casts[0].x, "available fires are distributed among bots");
    expect(bot.casts[0].spell == SPELL_THROW_WATER_BUCKET && !bot.casts[0].triggered,
        "bot uses native physical missile with normal cast restrictions");
    spell.HandleDummy(0);
    expect(bot.casts.size() == 1 && player.casts.size() == 1, "multiple impact targets cannot redispatch assistance");
    spell.Load(); spell.HandleDummy(0);
    expect(bot.casts.size() == 1, "rapid player throws respect per-bot cooldown");
    clockMs += 3000;
    spell.Load(); spell.HandleDummy(0);
    expect(bot.casts.size() == 2, "subsequent deliberate throw assists after cooldown");

    player.bots.bots = {{{5}, &bot}};
    bot.casts.clear(); bot.CustomData.Erase("HallowsEnd.WaterBucket");
    player.douseOnSplash = true;
    spell.Load(); spell.HandleDummy(0);
    expect(!fire.active && bot.casts.size() == 1 && bot.casts.back().x == second.x,
        "a successfully extinguished impact fire still prompts assistance to remaining fires");
    player.douseOnSplash = false; fire.active = true;
    spell.hit = &training; bot.casts.clear(); bot.CustomData.Erase("HallowsEnd.WaterBucket");
    spell.Load(); spell.HandleDummy(0);
    expect(bot.casts.empty(), "training throws never recruit bots");
    spell.hit = &otherPlayer; spell.Load(); spell.HandleDummy(0);
    expect(player.casts.back().spell == SPELL_CREATE_BUCKET && bot.casts.empty(),
        "player catches still create one bucket without recruitment");
    spell.hit = &fire; spell.caster = &secondBot; spell.Load(); spell.HandleDummy(0);
    expect(bot.casts.empty(), "bot water impact cannot recursively recruit bots");
    spell.caster = &player;

    auto rejected = [&](char const* label)
    {
        bot.casts.clear(); bot.CustomData.Erase("HallowsEnd.WaterBucket");
        spell.Load(); spell.HandleDummy(0);
        expect(bot.casts.empty(), label);
    };
    bot.owner = &otherPlayer; rejected("another owner's bot is not recruited"); bot.owner = &player;
    bot.alive = false; rejected("dead bot does not throw"); bot.alive = true;
    bot.inWorld = false; rejected("unloaded bot does not throw"); bot.inWorld = true;
    bot.map = 2; rejected("another map's bot does not throw"); bot.map = 1;
    bot.phase = 2; rejected("another phase's bot does not throw"); bot.phase = 1;
    bot.x = -31; rejected("distant bot does not throw"); bot.x = 0;
    bot.x = -25; rejected("bot cannot throw beyond native bucket range"); bot.x = 0;
    bot.los = false; rejected("bot respects line of sight"); bot.los = true;
    bot.combat = true; rejected("combat is not interrupted for water"); bot.combat = false;
    bot.mounted = true; rejected("mounted bot does not throw"); bot.mounted = false;
    bot.vehicle = true; rejected("vehicle bot does not throw"); bot.vehicle = false;
    bot.charmed = true; rejected("charmed bot does not throw"); bot.charmed = false;
    for (uint32 state : {UNIT_STATE_CASTING, UNIT_STATE_STUNNED, UNIT_STATE_CONFUSED,
        UNIT_STATE_FLEEING, UNIT_STATE_IN_FLIGHT})
    {
        bot.state = state; rejected("busy or controlled bot does not throw");
    }
    bot.state = 0;
    bot.ai.gcd = 1; rejected("bot global cooldown is respected"); bot.ai.gcd = 0;
    for (uint32 command : {BOT_COMMAND_FULLSTOP, BOT_COMMAND_INACTION,
        BOT_COMMAND_ISSUED_ORDER, BOT_COMMAND_MASK_NOCAST_ANY})
    {
        bot.ai.command = command; rejected("owner command is respected");
    }
    bot.ai.command = 0;
    holiday = false; rejected("water assistance only runs during holiday"); holiday = true;
    bot.castResult = SPELL_CAST_FAILED;
    spell.Load(); spell.HandleDummy(0);
    bot.castResult = SPELL_CAST_OK;
    spell.Load(); spell.HandleDummy(0);
    expect(bot.casts.size() == 2, "failed normal cast does not consume assistance cooldown");

    Group group;
    player.group = &group;
    for (uint8 bracket : {60, 70, 80})
    {
        HolidayEncounter::selected = bracket;
        GameObject source;
        SummonHolidayHorseman(&player, &source);
        expect(source.summons == 1 && source.body.bracket == bracket &&
            source.body.loot == HolidayEncounter::LootMode(bracket),
            "direct summon locks chosen stats and loot bracket");
        expect(source.instance.state == IN_PROGRESS && source.body.casts.size() == 1,
            "successful summon enters encounter and starts rhyme");
        SummonHolidayHorseman(&player, &source);
        expect(source.summons == 1, "second access route cannot duplicate active summon");
    }
    HolidayEncounter::selected = 70; group.lfg = true;
    GameObject queued;
    SummonHolidayHorseman(&player, &queued);
    expect(queued.body.bracket == 80 && queued.body.loot == 1, "native holiday queue retains level 80 contract");
    lfgMgr.dungeon = 999;
    GameObject otherQueue;
    SummonHolidayHorseman(&player, &otherQueue);
    expect(otherQueue.body.bracket == 70, "other LFG dungeons do not override bracket");
    lfgMgr.dungeon = 285; group.lfg = false;
    auto denied = [&](GameObject& source, char const* label)
    {
        SummonHolidayHorseman(&player, &source); expect(source.summons == 0, label);
    };
    GameObject source;
    player.alive = false; denied(source, "dead player cannot summon"); player.alive = true;
    holiday = false; denied(source, "out of season summon rejected server side"); holiday = true;
    HolidayEncounter::selected = 0; denied(source, "underlevel starter rejected server side");
    HolidayEncounter::selected = 60;
    source.hasInstance = false; denied(source, "summon requires instance"); source.hasInstance = true;
    source.instance.state = DONE;
    denied(source, "completed instance cannot resummon");
    source.instance.state = NOT_STARTED;
    source.existing = true; denied(source, "existing body prevents duplicate summon"); source.existing = false;
    source.failSummon = true; SummonHolidayHorseman(&player, &source);
    expect(source.instance.state == NOT_STARTED, "failed summon does not strand instance in progress");

    Creature body, head, pumpkin, fiend, trigger;
    body.bracket = 60; head.entry = NPC_HORSEMAN_HEAD; pumpkin.entry = NPC_PUMPKIN;
    fiend.entry = NPC_PUMPKIN_FIEND; trigger.entry = 1;
    BodySummonFixture bodyAI{&body};
    bodyAI.JustSummoned(&head); bodyAI.JustSummoned(&pumpkin); bodyAI.JustSummoned(&trigger);
    HolidayEncounter::selected = 80;
    expect(head.bracket == 60 && pumpkin.bracket == 60 && trigger.bracket == 0,
        "heads and pumpkins inherit fight bracket without resampling players or scaling visual triggers");
    PumpkinSummonFixture pumpkinAI{&pumpkin}; pumpkinAI.JustSummoned(&fiend);
    expect(fiend.bracket == 60, "grandchild pumpkin fiend inherits original fight bracket");

    InstanceScript horsemanInstance;
    body.instance = &horsemanInstance;
    body.bracket = 80;
    HorsemanLifecycleFixture lifecycle{&body};
    group.lfg = true; player.group = &group;
    groupMgr.groups[group.guid.value] = &group;
    SpellInfo rhyme;
    lifecycle.SpellHitTarget(&player, &rhyme);
    Group unrelated; unrelated.lfg = true; unrelated.guid = {8};
    player.group = &unrelated;
    lifecycle.JustDied(nullptr);
    expect(lfgMgr.completed.size() == 1 && lfgMgr.completed.front() == group.guid,
        "only captured starting LFG group receives completion, independent of later player grouping");
    expect(horsemanInstance.state == DONE, "Horseman death marks its instance event complete");
    body.bracket = 70; lifecycle.JustDied(nullptr);
    expect(lfgMgr.completed.size() == 1, "lower bracket cannot grant level 80 LFG rewards");
    body.bracket = 80; lfgMgr.dungeon = 999; lifecycle.JustDied(nullptr);
    expect(lfgMgr.completed.size() == 1, "captured group must still belong to Horseman queue");
    lfgMgr.dungeon = 285; groupMgr.groups.clear(); lifecycle.JustDied(nullptr);
    expect(lfgMgr.completed.size() == 1, "disbanded group cannot redirect reward to another group");
    HorsemanLifecycleFixture directVisit{&body}; directVisit.JustDied(nullptr);
    expect(lfgMgr.completed.size() == 1, "direct visit does not award LFG completion");

    ScarletStateFixture scarlet;
    scarlet._encounter = DONE;
    expect(scarlet.GetData(DATA_HORSEMAN_EVENT) == NOT_STARTED,
        "completed Cathedral does not block Horseman start");
    scarlet.SetHorseman(IN_PROGRESS);
    expect(scarlet.GetData(DATA_HORSEMAN_EVENT) == IN_PROGRESS &&
        scarlet.GetData(TYPE_MOGRAINE_AND_WHITE_EVENT) == DONE,
        "Horseman state update preserves Cathedral completion");
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cmake", default="cmake")
    args = parser.parse_args()
    text = SOURCE.read_text(encoding="utf-8")
    code = SUPPORT + definition(text, "class spell_hallows_end_bucket_lands") + ";\n"
    for signature in ("bool IsHorsemanLfgGroup(", "void SummonHolidayHorseman("):
        code += definition(text, signature) + "\n"
    for source_class, fixture in (("boss_headless_horseman", "BodySummonFixture"),
                                  ("boss_headless_horseman_pumpkin", "PumpkinSummonFixture")):
        part = definition(text, f"struct {source_class} :")
        method = definition(part, "void JustSummoned(").replace(" override", "")
        code += f"struct {fixture} {{ Creature* me; SummonList summons; {method} }};\n"
    body = definition(text, "struct boss_headless_horseman :")
    code += ("struct HorsemanLifecycleFixture { Creature* me; SummonList summons; "
             "ObjectGuid playerGUID, lfgGroupGUID; EventMap events; void Talk(uint32) {}\n")
    for signature in ("void SpellHitTarget(", "void JustDied("):
        code += definition(body, signature).replace(" override", "") + "\n"
    code += "};\n"
    scarlet = (REPO / "src/server/scripts/EasternKingdoms/ScarletMonastery/instance_scarlet_monastery.cpp").read_text()
    getter = definition(scarlet, "uint32 GetData(").replace(" override", "")
    setter = definition(scarlet, "void SetData(")
    branch = setter.split("case DATA_HORSEMAN_EVENT:", 1)[1].split("break;", 1)[0]
    code += ("struct ScarletStateFixture { uint32 _encounter = 0, _ashencounter = 0, _horsemanEncounter = 0;\n"
             + getter + "\nvoid SetHorseman(uint32 data) {" + branch + "} };\n")
    # The two scripts intentionally share the same instance data protocol.
    hh_key = definition(text, "enum hhMisc")
    instance_key = definition(scarlet, "enum DataTypes")
    import re
    for part in (hh_key, instance_key):
        assert re.search(r"DATA_HORSEMAN_EVENT\s*=\s*6\b", part)
    code += '\nint main()\n{\n' + CASES + '\nstd::cout << "PASS: " << checks << " Horseman/water checks\\n";\n}\n'
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output / "hallows_end.cpp").write_text(code, encoding="utf-8", newline="\n")
    include = (REPO / "src/common/Utilities").as_posix()
    (output / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.25)\nproject(HallowsEndChecks LANGUAGES CXX)\n"
        "set(CMAKE_CXX_STANDARD 20)\nadd_executable(hallows-end-checks hallows_end.cpp)\n"
        f'target_include_directories(hallows-end-checks PRIVATE "{include}")\n', encoding="utf-8")
    for command in (
        [args.cmake, "-S", str(output), "-B", str(output / "build"), "-G", "Visual Studio 18 2026"],
        [args.cmake, "--build", str(output / "build"), "--config", "Release", "--parallel", "2"],
        [str(output / "build/Release/hallows-end-checks.exe")],
    ):
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
