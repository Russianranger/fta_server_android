"""Check the native channel lifetime, all-effect filters, damage bytes and override retirement."""
from pathlib import Path
import re
import subprocess
from ray_chain import REPO, ROOT, SQL, SOURCES, IDS, BOSS, common
import palace_verify


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def sql():
    statements = [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", (REPO / SQL).read_text()).split(";") if s.strip()]
    tables = ("spell_dbc", "spell_script_names")
    with common.connect() as connection, connection.cursor() as cursor:
        before = {}
        for name in tables:
            cursor.execute(f"CREATE TEMPORARY TABLE `_ray_test_{name}` LIKE `{name}`")
            cursor.execute(f"INSERT INTO `_ray_test_{name}` SELECT * FROM `{name}`")
            cursor.execute(f"SELECT * FROM `{name}`")
            before[name] = sorted(cursor.fetchall(), key=repr)
        expected = {
            "spell_dbc": [r for r in before["spell_dbc"] if r["ID"] not in IDS],
            "spell_script_names": sorted([r for r in before["spell_script_names"] if not
                (r["spell_id"] == 920090 and r["ScriptName"] in
                 ("spell_cthun_dark_glare", "spell_fta_azshara_glacial_ray"))] + [
                    dict(spell_id=920090, ScriptName="spell_cthun_dark_glare"),
                    dict(spell_id=920090, ScriptName="spell_fta_azshara_glacial_ray")], key=repr)
        }
        for _ in range(2):
            for statement in statements:
                for name in tables:
                    statement = statement.replace(f"`{name}`", f"`_ray_test_{name}`")
                cursor.execute(statement)
            for name in tables:
                cursor.execute(f"SELECT * FROM `_ray_test_{name}`")
                assert sorted(cursor.fetchall(), key=repr) == expected[name], name
                cursor.execute(f"SELECT * FROM `{name}`")
                assert sorted(cursor.fetchall(), key=repr) == before[name], "Real database changed during fixture"
    print("SQL: two isolated idempotent runs; only Glacial Ray overrides and its two bindings touched", flush=True)


def data():
    plan = common.load(ROOT / "Plan.json")
    for row in plan["tables"]:
        if row["kind"] == "server":
            original = Path(row["target"]).read_bytes()
        else:
            with common.Effective(common.CLIENTS[row["label"]]) as effective:
                original = effective.read(row["member"])[0]
        result = Path(row["path"]).read_bytes()
        assert common.sha(original) == row["before_sha256"]
        assert common.sha(result) == row["sha256"]
        assert len(original) == len(result)
        assert {i for i, (a, b) in enumerate(zip(original, result)) if a != b} <= set(row["allowed_byte_offsets"])
        if row["name"] == "SpellVisual":
            visual = common.DBC("SpellVisual", result)
            assert visual.rows[950002]["ImpactKit"] == 214 and visual.rows[950002]["StateKit"] == 0
            assert visual.records[950003] == common.DBC("SpellVisual", original).records[950003]
            continue
        spells = common.DBC("Spell", result)
        parent, child = spells.rows[920089], spells.rows[920090]
        assert parent["EffectAura[0]"] == 23 and parent["EffectAuraPeriod[0]"] == 400
        assert parent["EffectTriggerSpell[0]"] == 920090 and parent["DurationIndex"] == 32
        assert parent["SpellVisualID[0]"] == 950003 and child["SpellVisualID[0]"] == 950002
        assert child["EffectBasePoints[1]"] == 649 and child["EffectDieSides[1]"] == 1
        assert child["EffectAura[0]"] == 33 and child["EffectBasePoints[0]"] == -6
        assert child["ImplicitTargetA[0]"] == child["ImplicitTargetA[1]"] == 24
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            durations = common.DBC("SpellDuration", effective.read("DBFilesClient\\SpellDuration.dbc")[0])
            assert list(durations.rows[32].values())[1] == 6000
    # Confirm the actual core path skips cast time but retains a channeled spell's native cast lifecycle.
    core = (REPO / "src/server/game/Spells/Spell.cpp").read_text()
    assert "m_casttime = HasTriggeredCastFlag(TRIGGERED_CAST_DIRECTLY) ? 0 :" in core
    assert "HasTriggeredCastFlag(TRIGGERED_CAST_DIRECTLY) && (!m_spellInfo->IsChanneled() ||" in core
    assert "GetObjectSize()" in function(core, "bool WorldObjectSpellConeTargetCheck::operator()")
    print("DBC: six destinations; only 920090 damage and 950002 impact fields differ; parent beam retained", flush=True)


def native():
    boss = (REPO / BOSS).read_text()
    cthun = (REPO / "src/server/scripts/Kalimdor/TempleOfAhnQiraj/boss_cthun.cpp").read_text()
    cthun = cthun[cthun.index("class spell_cthun_dark_glare :"):cthun.index("class spell_cthun_digestive_acid :")]
    core = (REPO / "src/server/game/Spells/SpellScript.cpp").read_text()
    unit = (REPO / "src/server/game/Entities/Unit/Unit.cpp").read_text()
    attack = function(unit, "bool Unit::_IsValidAttackTarget(")
    start = attack.index("// not checked in AC for some reason")
    end = attack.index("//end npcbot", start)
    immunity = attack[attack.index("{", start):end]
    assert "EFFECT_ALL, TARGET_UNIT_CONE_ENEMY_24" in cthun
    custom = boss[boss.index("class spell_fta_azshara_glacial_ray :"):boss.index("struct npc_fta_enchanted_magus :")]
    assert "EFFECT_ALL, TARGET_UNIT_CONE_ENEMY_24" in custom
    assert "owner->GetEntry() == NPC_AZSHARA" in custom and "owner->GetMapId() == MAP_ID" in custom
    assert "TickRay()" not in boss and "CastSpell(target, SPELL_AZSHARA_GLACIAL_RAY_IMPACT" not in boss
    assert "RayWarningMs + _rayDurationMs + RayCleanupGraceMs * 2" in boss
    fixture = r'''
#include "AzsharaRayGeometry.h"
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <iostream>
#include <list>
#include <memory>
#include <vector>
using namespace FTAWell;
using uint8 = unsigned char;
using uint32 = unsigned;
using Milliseconds = std::chrono::milliseconds;
constexpr int EFFECT_ALL = 255, EFFECT_FIRST_FOUND = 254, MAX_SPELL_EFFECTS = 3;
constexpr int SPELL_AZSHARA_GLACIAL_RAY = 920089, SPELL_AZSHARA_GLACIAL_RAY_MARK = 939126;
constexpr int SPELL_CAST_OK = 0, TEMPSUMMON_TIMED_DESPAWN = 1, UNIT_FIELD_COMBATREACH = 1;
constexpr int EVENT_FIRE_GLACIAL_RAY = 1, EVENT_END_GLACIAL_RAY = 2;
constexpr uint32 RayCarrierDisplay = 11686, RayCleanupGraceMs = 500;
constexpr float RayLength = AzsharaRay::Length;
struct SpellInfo { std::array<int, 3> targets{24,24,24}; };
struct Hook {
    uint8 effIndex = EFFECT_ALL;
    bool CheckEffect(SpellInfo const* info, uint8 i) { return info->targets[i] == 24; }
    EFFECT_MASK
};
struct ObjectGuid {
    int value = 0;
    ObjectGuid() = default;
    ObjectGuid(int v): value(v) { }
    explicit operator bool() const { return value != 0; }
    bool operator==(ObjectGuid const&) const = default;
    void Clear() { value = 0; }
};
struct Position {
    float x=0, y=0, z=0, orientation=0;
    Position() = default;
    Position(float a,float b,float c=0):x(a),y(b),z(c) { }
    float GetPositionX() const { return x; }
    float GetPositionY() const { return y; }
    float GetPositionZ() const { return z; }
    float GetOrientation() const { return orientation; }
    void SetOrientation(float value) { orientation=value; }
};
constexpr int UNIT_FLAG_PLAYER_CONTROLLED=1, WORLD_TRIGGER=12999;
constexpr int TYPEMASK_GAMEOBJECT=1, TYPEMASK_DYNAMICOBJECT=2;
struct WorldObject : Position {
    using Position::Position;
    bool isType(int) const { return false; }
};
struct Unit : WorldObject {
    using WorldObject::WorldObject;
    bool playerControlled=true, bot=false, immunePC=false, immuneNPC=false;
    bool HasUnitFlag(int) const { return playerControlled; }
    bool IsNPCBotOrPet() const { return bot; }
    bool IsImmuneToPC() const { return immunePC; }
    bool IsImmuneToNPC() const { return immuneNPC; }
    int GetEntry() const { return 972800; }
    bool CanAttack(Unit const* target) const {
        WorldObject const* obj=nullptr;
        CORE_IMMUNITY_GATES
        return true;
    }
    bool HasInLine(WorldObject const* target,float width) const {
        float dx=target->x-x,dy=target->y-y;
        return dx*std::cos(orientation)+dy*std::sin(orientation)>=0 &&
            std::abs(-dx*std::sin(orientation)+dy*std::cos(orientation))<width;
    }
};
struct Creature : Unit {
    using Unit::Unit;
    Creature() { playerControlled=false; immunePC=immuneNPC=true; }
    bool engaged=true, inWorld=true, castFails=false, removed=false;
    int failSummon=-1, failCast=-1, guid=1, lifetime=0, duration=0, casts=0, faction=35;
    float scale=1, reach=1;
    std::vector<std::unique_ptr<Creature>> children;
    bool IsEngaged() const { return engaged; }
    bool IsInWorld() const { return inWorld; }
    bool FindMap() const { return inWorld; }
    int GetFaction() const { return faction; }
    uint8 GetLevel() const { return 73; }
    void SetFaction(int value) { faction=value; }
    void SetLevel(uint8) { }
    void SetImmuneToAll(bool apply,bool keepCombat) { assert(keepCombat); immunePC=immuneNPC=apply; }
    ObjectGuid GetGUID() const { return guid; }
    void SetDisplayId(uint32 id,float s) { assert(id==11686 && s==1); }
    void SetObjectScale(float s) { scale=s; }
    void SetFloatValue(int field,float value) { assert(field==UNIT_FIELD_COMBATREACH); reach=value; }
    void SetFacingTo(float value) { orientation=value; }
    Creature* SummonCreature(int,Position p,int,uint32 life) {
        int index=int(children.size());
        if (index==failSummon) return nullptr;
        auto next=std::make_unique<Creature>(); static_cast<Position&>(*next)=p;
        next->lifetime=life; next->guid=100+index; next->castFails=index==failCast;
        Creature* result=next.get(); children.push_back(std::move(next)); return result;
    }
    int CastSpell(Creature* target,int spell,bool triggered) {
        assert(target==this && spell==920089 && triggered); ++casts;
        if(castFails) return 1;
        duration=6000; assert(lifetime>duration); return 0;
    }
};
using TempSummon=Creature;
namespace EncounterTelegraph {
constexpr int HELPER_ENTRY=972800;
void DespawnTelegraph(Creature& owner,ObjectGuid guid) {
    for(auto& child:owner.children) if(child->GetGUID()==guid) child->removed=true;
}
}
void RemoveLocalAura(Creature&,ObjectGuid,int,ObjectGuid) { }
std::vector<Unit*> participants;
std::vector<Unit*> PalaceTargets(Creature const&,float,bool,float) { return participants; }
struct Events {
    bool ended=false;
    void ScheduleEvent(int id,Milliseconds ms) { assert(id==EVENT_END_GLACIAL_RAY && ms.count()==6500); ended=true; }
    void CancelEvent(int) { }
};
struct Boss {
    Creature queen; Creature* me=&queen; Events events;
    bool _ray=true,_finished=false,_rayCasting=false;
    uint32 _rayDurationMs=6000;
    ObjectGuid _rayTarget;
    std::array<Position,5> _rayOrigins;
    std::array<ObjectGuid,5> _rayBeams;
    std::array<ObjectGuid,20> _rayWarnings;
    Boss(float heading=0) {
        queen.faction=14;
        for(unsigned i=0;i<5;++i) _rayOrigins[i].SetOrientation(heading+AzsharaRay::DirectionOffset(i,0.33f));
    }
    FILTER
    FIRE
    END
};
struct Cthun {
    Creature* caster;
    Creature* GetCaster() { return caster; }
    CTHUN_FILTER
};
int main() {
    Creature cosmetic;
    Unit player,bot; bot.playerControlled=false; bot.bot=true;
    assert(!cosmetic.CanAttack(&player) && !cosmetic.CanAttack(&bot));
    Hook hook; SpellInfo spell; assert(hook.GetAffectedEffectsMask(&spell)==7);
    spell.targets[2]=0; assert(hook.GetAffectedEffectsMask(&spell)==3);
    spell.targets={0,24,24}; assert(hook.GetAffectedEffectsMask(&spell)==6);
    static_assert(AzsharaRay::Count==5 && AzsharaRay::Width==5);
    static_assert(AzsharaRay::WarningSegments*AzsharaRay::WarningSegmentLength==AzsharaRay::Length);
    static_assert(AzsharaRay::WarningSegmentLength/20.f*4.f==AzsharaRay::Width);
    unsigned checks=0;
    for(int angle=0;angle<360;++angle) {
        Boss boss(angle*3.14159265359f/180.f); boss.FireRay();
        assert(boss.queen.children.size()==5 && boss.events.ended);
        for(auto& child:boss.queen.children) {
            assert(child->faction==14 && child->reach==2.5f && child->scale==1 && child->casts==1);
            assert(child->duration==6000 && child->lifetime==7000);
            assert(child->CanAttack(&player) && child->CanAttack(&bot));
        }
        std::vector<Unit> units;
        for(unsigned lane=0;lane<5;++lane) {
            float heading=boss._rayOrigins[lane].GetOrientation();
            for(float distance:{0.25f,1.f,25.f,60.f,99.f})
                for(float side:{-2.51f,-2.49f,0.f,2.49f,2.51f})
                    units.emplace_back(distance*std::cos(heading)-side*std::sin(heading),
                        distance*std::sin(heading)+side*std::cos(heading));
        }
        units.emplace_back(-20.f,0,20.f); // Wrong floor/outside lanes.
        participants.clear();
        for(unsigned i=0;i<units.size();++i) {
            units[i].playerControlled=i%2==0; units[i].bot=i%2!=0;
            participants.push_back(&units[i]);
        }
        Unit outsider(0,0); // Unregistered bystander is rejected even at the shared ray origin.
        for(unsigned slot=0;slot<3;++slot) {
            std::vector<unsigned> hits(units.size());
            for(unsigned lane=0;lane<5;++lane) {
                Creature* caster=boss.queen.children[lane].get();
                std::list<WorldObject*> targets;
                for(auto& unit:units) {
                    // The engine's CONE_LINE preselection uses caster reach plus target size.
                    if(caster->CanAttack(&unit) && caster->HasInLine(&unit,caster->reach+0.5f))
                        targets.push_back(&unit);
                }
                targets.push_back(&outsider);
                Cthun{caster}.FilterTargets(targets);
                boss.FilterRayTargets(boss._rayBeams[lane],targets);
                assert(std::find(targets.begin(),targets.end(),&outsider)==targets.end());
                for(unsigned i=0;i<units.size();++i)
                    if(std::find(targets.begin(),targets.end(),&units[i])!=targets.end()) ++hits[i];
            }
            for(unsigned i=0;i<units.size();++i) {
                bool inside=false;
                for(auto const& origin:boss._rayOrigins)
                    inside |= AzsharaRay::Contains(units[i].x,units[i].y,units[i].z,origin.GetOrientation());
                assert(hits[i]==unsigned(inside)); ++checks;
            }
        }
        boss.EndRay(); assert(!boss._ray && !boss._rayCasting);
        for(auto& child:boss.queen.children) assert(child->removed);
        std::list<WorldObject*> targets{&units[0]}; boss.FilterRayTargets(100,targets); assert(targets.empty());
    }
    for(int failure=0;failure<5;++failure) {
        Boss failed; failed.queen.failCast=failure; failed.FireRay();
        assert(!failed._rayCasting && !failed.events.ended);
        for(auto& child:failed.queen.children) assert(child->removed);
        Boss missing; missing.queen.failSummon=failure; missing.FireRay();
        assert(!missing._rayCasting && !missing.events.ended);
        for(auto& child:missing.queen.children) assert(child->removed);
    }
    Boss stopped; stopped.FireRay(); stopped.queen.engaged=false;
    Unit target(20,0); participants={&target}; std::list<WorldObject*> list{&target};
    stopped.FilterRayTargets(stopped._rayBeams[0],list); assert(list.empty());
    std::cout<<"PASS "<<checks<<" effect/lane cases, overlap deduplication, native channel lifetime, failure cleanup\n";
}
'''
    mask = function(core, "uint8 _SpellScript::EffectHook::GetAffectedEffectsMask")
    fixture = fixture.replace("EFFECT_MASK", mask.replace("_SpellScript::EffectHook::", ""))
    for marker, signature in (("FILTER", "void FilterRayTargets("), ("FIRE", "void FireRay()"), ("END", "void EndRay()")):
        fixture = fixture.replace("    " + marker + "\n", "    " + function(boss, signature) + "\n")
    fixture = fixture.replace("CTHUN_FILTER", function(cthun, "void FilterTargets("))
    fixture = fixture.replace("CORE_IMMUNITY_GATES", immunity)
    folder = ROOT / "Verification/Native"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ray.cpp").write_text(fixture)
    include = (REPO / BOSS.parent).as_posix()
    (folder / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.25)\n'
        'project(RayChain LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\nadd_executable(ray ray.cpp)\n'
        f'target_include_directories(ray PRIVATE "{include}")\n')
    for label, command in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1"]),
        ("run", [folder / "build/Debug/ray.exe"]),
    ):
        result = subprocess.run(list(map(str, command)), capture_output=True)
        (folder / f"{label}.log").write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.stdout[-4000:], result.stderr[-1000:])
    print(result.stdout.decode().strip(), flush=True)


def main():
    palace_verify.ROOT = ROOT
    palace_verify.lint(sql_paths=[REPO / SQL], cpp_paths=[REPO / p for p in SOURCES if p.suffix in (".cpp", ".h")])
    sql()
    data()
    native()
    common.save(ROOT / "Verification.json", dict(passed=True, all_effects=True, sql_isolated_idempotent_runs=2,
        native_cast_lifecycle=True, unrelated_dbc_bytes_preserved=True, in_game_verified=False,
        source_hashes={str(p): common.digest(REPO / p) for p in SOURCES}))


if __name__ == "__main__":
    main()
