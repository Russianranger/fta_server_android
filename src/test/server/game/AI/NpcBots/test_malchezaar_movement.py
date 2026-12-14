"""Generate a standalone fixture from the actual encounter and NPCBot movement code.

Engine-dependent objects are small doubles; timing policy, hazard collection,
destination selection and full-path validation come directly from production.
The generated source/executable must stay outside the server checkout/build.
"""

import argparse
from pathlib import Path

def extract(source, marker):
    start = source.index(marker)
    opening = source.index('{', start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]

STUBS = r'''
#define _USE_MATH_DEFINES
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <list>
#include <limits>
#include <map>
#include <source_location>
#include <stdexcept>
#include <string>
#include <vector>
#include "bot_malchezaar.h"

using uint32 = std::uint32_t;
using uint8 = std::uint8_t;
using int64 = std::int64_t;
using Milliseconds = std::chrono::milliseconds;
constexpr float DEFAULT_COMBAT_REACH = 1.5f;
constexpr uint32 BOT_COMMAND_MASK_UNMOVING = 1;
constexpr uint32 BOT_COMMAND_INACTION = 2;
constexpr uint32 BOT_ROLE_HEAL = 1;
constexpr uint8 BOT_ATTACK_RANGE_EXACT = 1;
constexpr uint8 BOT_ATTACK_RANGE_LONG = 2;
constexpr int MOVE_RUN = 0;
constexpr int EFFECT_0 = 0;
constexpr int CURRENT_GENERIC_SPELL = 0;
constexpr int CURRENT_AUTOREPEAT_SPELL = 1;
constexpr int BOT_MOVE_POINT = 0;
constexpr uint32 UNIT_STATE_JUMPING = 0x00040000;
constexpr uint32 MOVEMENTFLAG_PITCH_UP = 0x00000040;
constexpr uint32 MOVEMENTFLAG_PITCH_DOWN = 0x00000080;
constexpr uint32 SPELL_SHADOW_NOVA = 30852;
constexpr uint32 EVENT_SHADOW_NOVA = 1;
using namespace std::chrono_literals;

namespace G3D
{
    struct Vector3
    {
        float x{}, y{}, z{};
        Vector3() = default;
        Vector3(float a, float b, float c) : x(a), y(b), z(c) { }
        Vector3 operator-(Vector3 const& other) const { return {x-other.x,y-other.y,z-other.z}; }
        float squaredLength() const { return x*x+y*y+z*z; }
    };
}

struct Position
{
    union { float x{}; float m_positionX; };
    union { float y{}; float m_positionY; };
    union { float z{}; float m_positionZ; };
    float o{};
    void Relocate(float a, float b, float c, float d = 0) { x=a; y=b; z=c; o=d; }
    void Relocate(Position const* p) { *this = *p; }
    void Relocate(Position const& p) { *this = p; }
    float GetPositionX() const { return x; }
    float GetPositionY() const { return y; }
    float GetPositionZ() const { return z; }
    float GetExactDist2d(Position const* p) const { return std::hypot(x-p->x,y-p->y); }
    float GetExactDist(Position const* p) const { return std::hypot(GetExactDist2d(p),z-p->z); }
    float GetExactDist(Position const& p) const { return GetExactDist(&p); }
    bool IsPositionValid() const { return std::isfinite(x) && std::isfinite(y) && std::isfinite(z); }
};
struct Creature;
struct bot_ai;
std::vector<Creature*> worldCreatures;
using AoeSpotsVec = std::vector<std::pair<Position, float>>;

struct BotMgr
{
    bool positioning = true;
    uint8 rangeMode = BOT_ATTACK_RANGE_LONG;
    uint8 attackRange = 35;
    AoeSpotsVec sharedSpots;
    bool GetBotAllowCombatPositioning() const { return positioning; }
    uint8 GetBotAttackRangeMode() const { return rangeMode; }
    uint8 GetBotExactAttackRange() const { return attackRange; }
    AoeSpotsVec const& GetAoeSpots() const { return sharedSpots; }
};
struct SpellEffect
{
    float radius{};
    float CalcRadius() const { return radius; }
};
struct Unit;
struct SpellInfo
{
    uint32 Id{};
    uint32 castMs{};
    SpellEffect effect;
    SpellEffect const& GetEffect(int) const { return effect; }
    uint32 CalcCastTime(Unit*) const { return castMs; }
};
struct SpellMgr
{
    SpellInfo nova{30852,2000,{30}};
    SpellInfo hellfire{30860,0,{20}};
    SpellInfo const* GetSpellInfo(uint32 id) const
    {
        return id==30852 ? &nova : id==30860 ? &hellfire : nullptr;
    }
};
SpellMgr spellMgr;
SpellMgr* sSpellMgr = &spellMgr;
struct Spell
{
    SpellInfo const* info{};
    int timer{};
    SpellInfo const* GetSpellInfo() const { return info; }
    int GetTimer() const { return timer; }
};
struct FakeAI
{
    uint32 impactMs{};
    uint32 GetData(uint32) const { return impactMs; }
};
struct MotionMaster
{
    Position destination;
    bool GetDestination(float& x,float& y,float& z) const
    {
        x=destination.x; y=destination.y; z=destination.z; return true;
    }
};
struct Map
{
    bool collision = false;
    bool CanReachPositionAndGetValidCoords(Unit const*,float,float,float,float&,float&,float&,
        bool,bool) const { return !collision; }
};
struct Unit : Position
{
    uint32 mapId = 532;
    bool alive = true;
    bool inWorld = true;
    bool inCombat = true;
    bool engaged = true;
    bool vehicle = false;
    bool root = false;
    bool enfeebled = false;
    bool bot = false;
    bool moving = false;
    bool falling = false;
    uint32 unitState{};
    uint32 movementFlags{};
    uint32 phase = 1;
    float speed = 7.0f;
    float reach = 1.5f;
    Unit* victim = nullptr;
    Spell* currentSpell = nullptr;
    MotionMaster motion;
    Map map;
    uint32 GetMapId() const { return mapId; }
    bool IsAlive() const { return alive; }
    bool IsInWorld() const { return inWorld; }
    bool IsInCombat() const { return inCombat; }
    bool IsEngaged() const { return engaged; }
    bool GetVehicle() const { return vehicle; }
    Unit const* GetVehicleBase() const { return this; }
    bool IsInMap(Unit const* other) const { return mapId == other->mapId; }
    bool InSamePhase(Unit const* other) const { return phase == other->phase; }
    Unit* GetVictim() const { return victim; }
    float GetSpeed(int) const { return speed; }
    float GetCombatReach() const { return reach; }
    bool HasAura(uint32) const { return enfeebled; }
    bool IsNPCBot() const { return bot; }
    bool isMoving() const { return moving; }
    bool HasUnitState(uint32 mask) const { return (unitState&mask)!=0; }
    bool IsFalling() const { return falling; }
    bool HasUnitMovementFlag(uint32 mask) const { return (movementFlags&mask)!=0; }
    Spell* GetCurrentSpell(int) const { return currentSpell; }
    Creature* ToCreature() const;
    Creature* FindNearestCreature(uint32 entry,float range,bool) const;
    Map* GetMap() { return &map; }
    MotionMaster* GetMotionMaster() { return &motion; }
    void InterruptSpell(int) { currentSpell=nullptr; }
    void InterruptNonMeleeSpells(bool) { currentSpell=nullptr; }
    void BotStopMovement() { moving=false; }
    float GetRelativeAngle(Unit const* other) const { return std::atan2(other->y-y,other->x-x)-o; }
    float GetAbsoluteAngle(Unit const* other) const { return std::atan2(other->y-y,other->x-x); }
    void UpdateAllowedPositionZ(float&,float&,float&) const { }
    Position GetFirstCollisionPosition(float distance,float angle) const
    {
        return {x+std::cos(angle+o)*distance,y+std::sin(angle+o)*distance,z,0};
    }
};
struct Player : Unit
{
    BotMgr mgr;
    BotMgr* GetBotMgr() { return &mgr; }
};
struct Creature : Unit
{
    uint32 entry{};
    bot_ai* ai{};
    FakeAI bossAi;
    uint32 GetEntry() const { return entry; }
    bot_ai* GetBotAI() const { return ai; }
    FakeAI* AI() { return &bossAi; }
};
Creature* Unit::ToCreature() const { return const_cast<Creature*>(static_cast<Creature const*>(this)); }
Creature* Unit::FindNearestCreature(uint32 entry,float range,bool) const
{
    for (Creature* creature : worldCreatures)
        if (creature->entry==entry && creature->alive && GetExactDist(creature)<=range && IsInMap(creature))
            return creature;
    return nullptr;
}

enum PathType
{
    PATHFIND_NORMAL=1, PATHFIND_NOPATH=2, PATHFIND_INCOMPLETE=4, PATHFIND_SHORTCUT=8,
    PATHFIND_NOT_USING_PATH=16, PATHFIND_FARFROMPOLY=32
};
PathType pathType = PATHFIND_NORMAL;
bool pathAvailable = true;
bool pathDetour = false;
std::size_t pathsCalculated = 0;
struct PathGenerator
{
    Unit* source;
    std::vector<G3D::Vector3> points;
    explicit PathGenerator(Unit* unit) : source(unit) { }
    bool CalculatePath(float x,float y,float z,bool)
    {
        ++pathsCalculated;
        points = {{source->x,source->y,source->z}};
        if (pathDetour)
        {
            points.emplace_back(source->x,40.0f,source->z);
            points.emplace_back(x,40.0f,z);
        }
        points.emplace_back(x,y,z);
        return pathAvailable;
    }
    std::vector<G3D::Vector3> const& GetPath() const { return points; }
    int GetPathType() const { return pathType; }
    G3D::Vector3 GetStartPosition() const { return {source->x,source->y,source->z}; }
};
namespace Acore
{
    struct AllCreaturesOfEntryInRange
    {
        Unit const* source;
        uint32 entry;
        float range;
        AllCreaturesOfEntryInRange(Unit const* unit,uint32 id,float r) : source(unit),entry(id),range(r) { }
    };
    template<class Check> struct CreatureListSearcher
    {
        std::list<Creature*>& result;
        Check const& check;
        CreatureListSearcher(Unit const*,std::list<Creature*>& list,Check const& value) : result(list),check(value) { }
    };
}
namespace Cell
{
    template<class Searcher> void VisitObjects(Unit const*,Searcher& searcher,float)
    {
        for (Creature* creature : worldCreatures)
            if (creature->entry==searcher.check.entry && searcher.check.source->IsInMap(creature) &&
                searcher.check.source->GetExactDist(creature)<=searcher.check.range)
                searcher.result.push_back(creature);
    }
}

struct bot_ai
{
    Creature* me;
    Player* owner;
    Player* master;
    bool free = false;
    bool ranged = false;
    bool healer = false;
    uint32 commands{};
    AoeSpotsVec _testSpots;
    bool _malchezaarEscapeActive = false;
    std::size_t movesIssued = 0;
    explicit bot_ai(Creature* bot,Player* player) : me(bot),owner(player),master(player)
    { me->ai=this; me->bot=true; }
    Player* GetBotOwner() const { return owner; }
    bool IAmFree() const { return free; }
    bool HasBotCommandState(uint32 mask) const { return (commands&mask)!=0; }
    static bool CCed(Creature const* bot,bool) { return bot->root; }
    AoeSpotsVec const& GetAoeSpots() const { return _testSpots; }
    bool IsRanged() const { return ranged; }
    bool HasRole(uint32) const { return healer; }
    float GetSpellAttackRange(bool) const { return 40.0f; }
    bool IsShootingWand(Unit*) const { return false; }
    bool IsCasting(Unit* unit) const { return unit->currentSpell!=nullptr; }
    void BotMovement(int,Position const* destination)
    { ++movesIssued; me->motion.destination=*destination; me->moving=true; }
    void RefreshAoeSpots(AoeSpotsVec const* sharedSpots);
    bool RunMalchezaarReaction();
    bool IsWithinAoERadius(Position const& pos) const;
    void CalculateMalchezaarPosition(Creature* prince,Position& pos,bool* emergency=nullptr) const;
};
struct EventMap
{
    Milliseconds remaining = Milliseconds::max();
    Milliseconds GetTimeUntilEvent(uint32) const { return remaining; }
    void ScheduleEvent(uint32,Milliseconds delay) { remaining=delay; }
};
struct BossAI
{
    Creature* me;
    EventMap events;
    uint32 castSpell{};
    virtual uint32 GetData(uint32) const { return 0; }
    virtual void ExecuteEvent(uint32) { }
    void DoCastAOE(uint32 spell) { castSpell=spell; }
};
'''

TESTS = r'''
std::size_t checks = 0;
void require(bool condition,std::source_location location=std::source_location::current())
{
    ++checks;
    if (!condition)
        throw std::runtime_error("check "+std::to_string(checks)+" line "+std::to_string(location.line()));
}
int main()
{
    try
    {
        using namespace MalchezaarBot;
        require(!NovaWarning(12000,30,7,false));
        require(NovaWarning(5000,30,7,false));
        require(!NovaWarning(9000,30,7,false));
        require(NovaWarning(9000,30,3.5f,false));
        require(NovaWarning(30000,30,0.7f,false));
        require(NovaWarning(30000,30,7,true));
        require(!NovaWarning(0,30,7,false));
        require(!NovaWarning(1000,30,0,false));
        require(!NovaWarning(1000,30,std::numeric_limits<float>::quiet_NaN(),false));
        require(CanTraverseHazard(-30,25,30,25,0,0,24));
        require(!CanTraverseHazard(-30,0,30,0,0,0,24));
        require(CanTraverseHazard(5,0,30,0,0,0,24));
        require(!CanTraverseHazard(5,0,-30,0,0,0,24));
        require(!CanTraverseHazard(30,0,20,0,0,0,24));
        require(CanTraverseHazard(0,0,30,0,0,0,24));
        require(CanTraverseHazard(30,0,30,0,0,0,24));
        // Tangents and translated/scaled circles exercise exact segment geometry without one-yard sampling gaps.
        for (uint32 i=1;i<=10000;++i)
        {
            float const radius=1.0f+float(i%37);
            float const centerX=float(i%97)-40.0f;
            float const centerY=float(i%53)-20.0f;
            require(CanTraverseHazard(centerX-radius*2,centerY+radius*1.1f,
                centerX+radius*2,centerY+radius*1.1f,centerX,centerY,radius));
            require(!CanTraverseHazard(centerX-radius*2,centerY,
                centerX+radius*2,centerY,centerX,centerY,radius));
        }

        Player owner;
        Creature bot;
        Creature prince;
        prince.entry=PrinceEntry;
        prince.reach=4.0f;
        bot.Relocate(5.5f,0,0);
        bot_ai ai(&bot,&owner);
        worldCreatures={&prince};
        require(CanPosition(&ai,&bot));
        ai.commands=BOT_COMMAND_MASK_UNMOVING;
        require(!CanPosition(&ai,&bot));
        ai.commands=BOT_COMMAND_INACTION;
        require(!CanPosition(&ai,&bot));
        ai.commands=0;
        owner.mgr.positioning=false;
        require(!CanPosition(&ai,&bot));
        owner.mgr.positioning=true;
        bot.root=true;
        require(!CanPosition(&ai,&bot));
        bot.root=false;
        bot.vehicle=true;
        require(!CanPosition(&ai,&bot));
        bot.vehicle=false;
        bot.unitState=UNIT_STATE_JUMPING;
        require(!CanPosition(&ai,&bot));
        bot.unitState=0;
        require(CanPosition(&ai,&bot));
        bot.falling=true;
        require(!CanPosition(&ai,&bot));
        bot.falling=false;
        require(CanPosition(&ai,&bot));
        for (uint32 flags : {MOVEMENTFLAG_PITCH_UP,MOVEMENTFLAG_PITCH_DOWN,
            MOVEMENTFLAG_PITCH_UP|MOVEMENTFLAG_PITCH_DOWN})
        {
            bot.movementFlags=flags;
            require(!CanPosition(&ai,&bot));
            bot.movementFlags=0;
            require(CanPosition(&ai,&bot));
        }
        owner.phase=2;
        require(!CanPosition(&ai,&bot));
        owner.phase=1;
        require(FindPrince(&bot)==&prince);
        prince.inCombat=false;
        require(FindPrince(&bot)==nullptr);
        prince.inCombat=true;
        prince.phase=2;
        require(FindPrince(&bot)==nullptr);
        prince.phase=1;
        prince.z=20;
        require(FindPrince(&bot)==nullptr);
        prince.z=0;

        prince.bossAi.impactMs=9000;
        require(!NeedsNovaClearance(&bot,&prince));
        bot.speed=3.5f;
        require(NeedsNovaClearance(&bot,&prince));
        prince.victim=&bot;
        require(!NeedsNovaClearance(&bot,&prince));
        prince.victim=nullptr;
        bot.speed=7;
        bot.enfeebled=true;
        require(NeedsNovaClearance(&bot,&prince));
        bot.enfeebled=false;

        prince.bossAi.impactMs=4000;
        ai._testSpots.clear();
        AddAvoidanceSpots(&bot,ai._testSpots);
        require(ai._testSpots.size()==1);
        bool emergency=false;
        Position destination;
        ai.CalculateMalchezaarPosition(&prince,destination,&emergency);
        require(emergency);
        require(destination.GetExactDist2d(&prince)>=NovaRadius(&bot));
        require(!ai.IsWithinAoERadius(destination));
        require(destination.GetExactDist2d(&bot)<35);

        bot.Relocate(destination.x,destination.y,destination.z);
        ai.CalculateMalchezaarPosition(&prince,destination,&emergency);
        require(!emergency);
        require(destination.GetExactDist2d(&prince)>=NovaRadius(&bot));
        bot.moving=true;
        bot.motion.destination=destination;
        Position repeated;
        ai.CalculateMalchezaarPosition(&prince,repeated,&emergency);
        require(repeated.GetExactDist(&destination)<0.01f);
        bot.moving=false;

        bot.Relocate(5.5f,0,0);
        for (PathType invalid : {PATHFIND_NOPATH,PATHFIND_INCOMPLETE,PATHFIND_SHORTCUT,
            PATHFIND_NOT_USING_PATH,PATHFIND_FARFROMPOLY})
        {
            pathType=invalid;
            auto const before=pathsCalculated;
            ai.CalculateMalchezaarPosition(&prince,destination,&emergency);
            require(emergency && destination.GetExactDist(&bot)<0.01f);
            require(pathsCalculated-before<=MaxPathQueries);
        }
        pathType=PATHFIND_NORMAL;
        pathAvailable=false;
        ai.CalculateMalchezaarPosition(&prince,destination,&emergency);
        require(emergency && destination.GetExactDist(&bot)<0.01f);
        pathAvailable=true;
        bot.map.collision=true;
        ai.CalculateMalchezaarPosition(&prince,destination,&emergency);
        require(emergency && destination.GetExactDist(&bot)<0.01f);
        bot.map.collision=false;

        Creature infernal;
        infernal.entry=InfernalEntry;
        infernal.Relocate(30,0,0);
        worldCreatures.push_back(&infernal);
        ai._testSpots.clear();
        AddAvoidanceSpots(&bot,ai._testSpots);
        require(ai._testSpots.size()==2);
        ai.CalculateMalchezaarPosition(&prince,destination,&emergency);
        require(!ai.IsWithinAoERadius(destination));
        require(CanTraverseHazard(bot.x,bot.y,destination.x,destination.y,
            infernal.x,infernal.y,24.5f));
        infernal.z=10;
        ai._testSpots.clear();
        AddAvoidanceSpots(&bot,ai._testSpots);
        require(ai._testSpots.size()==1);
        infernal.z=0;
        infernal.phase=2;
        ai._testSpots.clear();
        AddAvoidanceSpots(&bot,ai._testSpots);
        require(ai._testSpots.size()==1);
        infernal.phase=1;
        infernal.alive=false;
        ai._testSpots.clear();
        AddAvoidanceSpots(&bot,ai._testSpots);
        require(ai._testSpots.size()==1);
        infernal.alive=true;

        // A normal melee route must not cut across an infernal even when both endpoints are safe.
        prince.bossAi.impactMs=30000;
        bot.Relocate(60,0,0);
        ai._testSpots.clear();
        AddAvoidanceSpots(&bot,ai._testSpots);
        require(ai._testSpots.size()==1);
        ai.CalculateMalchezaarPosition(&prince,destination,&emergency);
        require(!ai.IsWithinAoERadius(destination));
        require(CanTraverseHazard(bot.x,bot.y,destination.x,destination.y,
            infernal.x,infernal.y,24.5f));
        // A navigation path whose intermediate nodes enter a hazard is rejected, too.
        bot.Relocate(60,40,0);
        infernal.Relocate(30,40,0);
        ai._testSpots.clear();
        AddAvoidanceSpots(&bot,ai._testSpots);
        pathDetour=true;
        ai.CalculateMalchezaarPosition(&prince,destination,&emergency);
        require(destination.GetExactDist(&bot)<0.01f);
        pathDetour=false;

        boss_malchezaar boss;
        boss.me=&prince;
        boss.events.remaining=35500ms;
        require(boss.GetData(NovaImpactData)==37500);
        require(boss.GetData(123)==0);
        Spell cast{&spellMgr.nova,750};
        prince.currentSpell=&cast;
        require(boss.GetData(NovaImpactData)==750);
        prince.currentSpell=nullptr;
        boss.events.remaining=-100ms;
        require(boss.GetData(NovaImpactData)==2000);
        boss.events.remaining=Milliseconds::max();
        require(boss.GetData(NovaImpactData)==0);
        prince.engaged=false;
        require(boss.GetData(NovaImpactData)==0);
        prince.engaged=true;
        boss.ExecuteEvent(EVENT_SHADOW_NOVA);
        require(boss.castSpell==ShadowNova && boss.events.remaining==30000ms);

        // Exercise the actual GlobalUpdate branch: ordinary zero-hazard ticks do no navigation work.
        worldCreatures={&prince};
        bot.Relocate(5.5f,0,0);
        bot.moving=false;
        prince.bossAi.impactMs=30000;
        ai._malchezaarEscapeActive=true;
        auto const before=pathsCalculated;
        auto const movesBefore=ai.movesIssued;
        require(ai.RunMalchezaarReaction());
        require(pathsCalculated==before && ai.movesIssued==movesBefore);
        require(!ai._malchezaarEscapeActive);
        prince.bossAi.impactMs=4000;
        bot.victim=&prince;
        require(!ai.RunMalchezaarReaction());
        require(ai._malchezaarEscapeActive && ai.movesIssued==movesBefore+1);
        require(bot.victim==&prince && ai.commands==0);
        require(bot.motion.destination.GetExactDist2d(&prince)>=NovaRadius(&bot));
        require(pathsCalculated-before<=MaxPathQueries);
        std::cout << "PASS " << checks << " checks from production Malchezaar movement/timing code\n";
        return 0;
    }
    catch (std::exception const& exception)
    {
        std::cerr << "FAIL " << exception.what() << '\n';
        return 1;
    }
}
'''

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    bots = (args.repo / 'src/server/game/AI/NpcBots/bot_ai.cpp').read_text(encoding='utf-8')
    boss = (args.repo / 'src/server/scripts/EasternKingdoms/Karazhan/boss_prince_malchezaar.cpp').read_text(encoding='utf-8')
    namespace = extract(bots, 'namespace MalchezaarBot\n')
    geometry = extract(bots, 'bool bot_ai::IsWithinAoERadius(')
    positioning = extract(bots, 'void bot_ai::CalculateMalchezaarPosition(')
    reaction = extract(bots, '        if (allowMalchezaarPosition)\n')
    encounter = '\n'.join(extract(boss, marker) for marker in
                          ('    uint32 GetData(', '    void ExecuteEvent('))
    source = STUBS.replace('#include <cstdint>', '#include <cstdint>\n#include <chrono>')
    source += '\n' + namespace + '\n' + geometry + '\n' + positioning
    source += '\nvoid bot_ai::RefreshAoeSpots(AoeSpotsVec const* sharedSpots)\n{\n'
    source += '    _testSpots=*sharedSpots;\n    MalchezaarBot::AddAvoidanceSpots(me,_testSpots);\n}\n'
    source += '\nbool bot_ai::RunMalchezaarReaction()\n{\n'
    source += '    bool const allowMalchezaarPosition=me->IsInCombat() && MalchezaarBot::CanPosition(this,me);\n'
    source += '    Unit* mover=me;\n' + reaction + '\n    return true;\n}\n'
    source += '\nstruct boss_malchezaar : BossAI\n{\n' + encounter + '\n};\n' + TESTS
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(source, encoding='utf-8', newline='\n')
    print(f'Generated production-code fixture: {args.output}')

if __name__ == '__main__':
    main()
