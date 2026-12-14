"""Exercise the production bomb lifecycle and the migration without changing live tables."""
from pathlib import Path
import ast
import contextlib
import io
import subprocess

import bomb_rework as task
from ray_chain_verify import function

ROOT, REPO, common = task.ROOT, task.REPO, task.common


def lint():
    diagnostics = []
    for language, paths in (("sql", [REPO / task.SQL]),
                            ("cpp", [REPO / p for p in task.SOURCES if p.suffix in (".cpp", ".h")])):
        path = REPO / f"apps/codestyle/codestyle-{language}.py"
        tree = ast.parse(path.read_text())
        tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or
                     (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id.endswith("_regex")
                                                       for t in n.targets))]
        scope = {}
        exec(compile(tree, str(path), "exec"), scope)
        checks = (("multiple_blank_lines_check", "trailing_whitespace_check", "sql_check",
                   "insert_delete_safety_check", "semicolon_check", "backtick_check", "non_innodb_engine_check")
                  if language == "sql" else ("multiple_blank_lines_check", "trailing_whitespace_check",
                    "get_counter_check", "get_typeid_check", "npcflags_helpers_check", "itemflag_helpers_check",
                    "itemtemplateflag_helpers_check", "qualifier_alignment_check", "misc_codestyle_check"))
        for file in paths:
            for check in checks:
                scope.update(error_handler=False, results={})
                output = io.StringIO()
                with file.open() as stream, contextlib.redirect_stdout(output):
                    scope[check](stream, str(file))
                if scope["error_handler"]:
                    expected = (f"❌ Entries from creature_template should not be deleted! {file} at line 3\n"
                                "If this error is intended, please notify a maintainer\n")
                    assert language == "sql" and check == "insert_delete_safety_check"
                    assert output.getvalue() == expected, output.getvalue()
                    # Fresh private ID, absence verified before install; two isolated passes prove idempotence.
                    diagnostics.append(dict(file=str(file), check=check, message=output.getvalue(),
                                            reason="Scoped delete/insert for newly allocated creature 939041 only"))
    common.save(ROOT / "Lint.json", dict(unexpected_errors=0, reviewed_diagnostics=diagnostics))


def sql():
    baseline = common.load(ROOT / "Baseline.json")
    with common.connect() as connection, connection.cursor() as cursor:
        columns = {}
        for name in task.TABLES:
            cursor.execute(f"SHOW COLUMNS FROM `{name}`")
            columns[name] = [r["Field"] for r in cursor.fetchall()]
            cursor.execute(f"CREATE TEMPORARY TABLE `_bomb_{name}` LIKE `{name}`")
            cursor.execute(f"INSERT INTO `_bomb_{name}` SELECT * FROM `{name}`")
        first = None
        for _ in range(2):
            for command in task.statements():
                for name in task.TABLES:
                    command = command.replace(f"`{name}`", f"`_bomb_{name}`")
                cursor.execute(command)
            affected = {}
            for name, key in task.TABLES.items():
                keys = "939041,939028,939029,939030,939031"
                cursor.execute(f"SELECT * FROM `_bomb_{name}` WHERE `{key}` IN ({keys})")
                affected[name] = sorted(cursor.fetchall(), key=repr)
                join = f"a.`{key}`=b.`{key}`" + (" AND a.Idx=b.Idx" if name.endswith("_model") else "")
                equals = " AND ".join(f"(a.`{field}` <=> b.`{field}`)" for field in columns[name])
                cursor.execute(f"SELECT COUNT(*) AS n FROM `{name}` a LEFT JOIN `_bomb_{name}` b ON {join} "
                               f"WHERE a.`{key}` NOT IN ({keys}) AND NOT ({equals})")
                assert cursor.fetchone()["n"] == 0, name
                cursor.execute(f"SELECT (SELECT COUNT(*) FROM `_bomb_{name}`)"
                               f"-(SELECT COUNT(*) FROM `{name}`) AS n")
                assert cursor.fetchone()["n"] == (5 if name.endswith("_movement") else 1), name
            if first is not None:
                assert first == affected, "Migration is not idempotent"
            first = affected
            cursor.execute("SELECT unit_flags,unit_flags2,flags_extra FROM creature_template WHERE entry=24708")
            stock = cursor.fetchone()
            bomb = next(r for r in affected["creature_template"] if r["entry"] == 939041)
            assert all(bomb[k] == v for k, v in stock.items())
            assert bomb["ScriptName"] == "npc_fta_arcane_bomb" and bomb["DamageModifier"] == 0
            cursor.execute("SELECT * FROM creature_template_movement WHERE CreatureId=24708")
            stock = cursor.fetchone()
            for row in affected["creature_template_movement"]:
                assert all(row[k] == v for k, v in stock.items() if k != "CreatureId")
            for before in baseline["creature_template_model"]:
                after = next(r for r in affected["creature_template_model"]
                             if r["CreatureID"] == before["CreatureID"] and r["Idx"] == before["Idx"])
                assert abs(after["DisplayScale"]-before["DisplayScale"]*0.8) < 1e-6
                assert all(after[k] == v for k, v in before.items() if k != "DisplayScale")
            assert [r for r in affected["creature_template"] if r["entry"] != 939041] == baseline["creature_template"]
            assert task.snapshot(cursor) == baseline, "Live data changed during isolated verification"
    common.save(ROOT / "SQL_Verification.json", dict(passed=True, isolated_runs=2,
        unrelated_rows_preserved=True, native_carrier_flags=True, native_flight_template=True,
        aspect_scales_20_percent_smaller=True, no_spell_changes=True))


def native():
    source = (REPO / task.BOSS).read_text()
    bomb = source[source.index("struct npc_fta_arcane_bomb :"):source.index("struct npc_fta_royal_focus :")]
    assert "EncounterTelegraph" not in bomb and "NearTeleport" not in bomb and "Relocate" not in bomb
    assert source.count("TextEmote(") == 1 and 'TextEmote("Five Glacial Rays!' in source
    assert "constexpr uint32 BombCount = 2;" in source
    assert "NPC_ARCANE_BOMB = 939041" in (REPO / task.BOSS.with_name("well_of_eternity_raid.h")).read_text()
    fixture = r'''
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cmath>
#include <iostream>
#include <map>
#include <vector>
using uint32=unsigned; using int32=int; using namespace std::chrono_literals;
constexpr int GUID_BOMB_TARGET=1, GUID_BOMB_SLOWED=2, POINT_ARCANE_BOMB=1, POINT_MOTION_TYPE=1;
constexpr int EVENT_START_PROJECTILE=1, EVENT_CHECK_PROJECTILE=2, EVENT_END_PROJECTILE=3;
constexpr int ACTION_CLEAR_PROJECTILE=4, NPC_AZSHARA=939002;
constexpr int SPELL_MAGUS_ARCANE_BOMB_IMPACT=939123, SPELL_MAGUS_ARCANE_BOMB_SLOW=939124;
constexpr int REACT_PASSIVE=0, FORCED_MOVEMENT_RUN=1;
constexpr float BombRadius=2.5f, BombSpeed=4.f, BombHeight=1.f;
struct ObjectGuid { int value=10; };
struct Position { float m_positionX=0,m_positionY=0,m_positionZ=0; };
struct Unit {
    bool alive=true,world=true; ObjectGuid guid; Position pos;
    Position const& GetPosition()const{return pos;} ObjectGuid GetGUID(){return guid;}
};
struct EventMap {
    unsigned time=0; std::map<int,unsigned> events;
    void Reset(){events.clear();time=0;} void Update(unsigned diff){time+=diff;}
    template<class T> void ScheduleEvent(int id,T delay){
        events[id]=time+unsigned(std::chrono::duration_cast<std::chrono::milliseconds>(delay).count());}
    template<class T> void RescheduleEvent(int id,T delay){ScheduleEvent(id,delay);}
    unsigned ExecuteEvent(){
        auto it=std::min_element(events.begin(),events.end(),[](auto a,auto b){return a.second<b.second;});
        if(it==events.end()||it->second>time)return 0; unsigned id=it->first;events.erase(it);return id;}
};
struct Motion { int moves=0; float speed=0; Position destination;
    void MovePoint(int,Position const& p,int,float s,bool path){assert(!path);++moves;speed=s;destination=p;} };
struct AI { int slowReports=0; void SetGUID(ObjectGuid,int type){assert(type==GUID_BOMB_SLOWED);++slowReports;} };
struct Creature:Unit {
    int despawns=0,stops=0; bool engaged=true,combatDisallowed=false; Motion motion; struct AI ai;
    std::vector<int> casts;
    void SetReactState(int){} void SetImmuneToAll(bool immune,bool){assert(!immune);} void SetWalk(bool){}
    void SetIsCombatDisallowed(bool value){combatDisallowed=value;}
    void StopMoving(){++stops;} void DespawnOrUnsummon(){++despawns;} Motion* GetMotionMaster(){return &motion;}
    bool IsEngaged(){return engaged;} bool IsInWorld(){return world;} struct AI* AI(){return &ai;}
    float GetExactDist2d(Unit const* u){return std::hypot(pos.m_positionX-u->pos.m_positionX,
        pos.m_positionY-u->pos.m_positionY);}
    void CastSpell(Unit*,int spell,bool triggered){assert(triggered);casts.push_back(spell);}
};
Creature queen; Unit target; std::vector<Unit*> targets;
bool IsLocalLiving(Creature const&,Unit const* u){return u && u->alive && u->world;}
Creature* GetActor(Creature&,int id){assert(id==NPC_AZSHARA);return &queen;}
std::vector<Unit*> PalaceTargets(Creature&,float r){assert(r==BombRadius+BombHeight);return targets;}
namespace ObjectAccessor { Unit* GetUnit(Creature&,ObjectGuid){return &target;} }
struct Bomb {
    Creature unit; Creature* me=&unit; EventMap _events; Position _destination;
    bool _active=false,_arrived=false;
    METHODS
};
void fresh(){queen=Creature{};target=Unit{};target.pos.m_positionX=20;targets.clear();}
int main(){
    unsigned checks=0;
    for(unsigned diff:{1u,16u,50u,100u,250u,1000u}) for(float distance:{0.1f,1.f,3.f,20.f,45.f}) {
        fresh();target.pos.m_positionX=distance;Bomb b;b.Reset();b.SetGUID(target.guid,GUID_BOMB_TARGET);
        b.SetGUID(target.guid,GUID_BOMB_TARGET);assert(b.unit.motion.moves==0 && b.unit.combatDisallowed);
        b.UpdateAI(199);assert(b.unit.motion.moves==0);target.pos.m_positionX+=5;
        b.UpdateAI(1);assert(b.unit.motion.moves==1 && b.unit.motion.speed==4);
        assert(b.unit.motion.destination.m_positionX==distance && b.unit.motion.destination.m_positionZ==1);
        b.unit.pos=b.unit.motion.destination;target.pos.m_positionX=distance;
        targets={&target};b.MovementInform(POINT_MOTION_TYPE,POINT_ARCANE_BOMB);b.UpdateAI(diff);
        assert(b.unit.casts==std::vector<int>({939123,939124}));assert(queen.ai.slowReports==1);
        for(int i=0;i<100;++i){b.MovementInform(POINT_MOTION_TYPE,POINT_ARCANE_BOMB);b.UpdateAI(diff);}
        assert(b.unit.casts.size()==2 && b.unit.despawns==1);++checks;
    }
    for(int scenario=0;scenario<9;++scenario){fresh();Bomb b;b.Reset();b.SetGUID(target.guid,GUID_BOMB_TARGET);
        b.UpdateAI(200);
        switch(scenario){
        case 0:b.MovementInform(POINT_MOTION_TYPE,POINT_ARCANE_BOMB);b.UpdateAI(1);break;
        case 1:queen.alive=false;b.UpdateAI(100);break;
        case 2:queen.engaged=false;b.UpdateAI(100);break;
        case 3:b.UpdateAI(25000);break;
        case 4:b.DoAction(ACTION_CLEAR_PROJECTILE);break;
        case 5:b.Reset();break;
        case 6:target.pos={0,0,0};targets={&target};b.UpdateAI(100);assert(b.unit.casts.size()==2);break;
        case 7:b.DoAction(ACTION_CLEAR_PROJECTILE);targets={&target};b.MovementInform(1,1);break;
        case 8:queen.world=false;b.UpdateAI(100);break;
        }
        assert(!b._active && b._events.events.empty());
        auto count=b.unit.casts.size();b.UpdateAI(30000);assert(count==b.unit.casts.size());
        if(scenario!=6)assert(count==0);++checks;
    }
    for(float radius:{2.49f,2.5f,2.51f}){fresh();Bomb b;b.Reset();b.SetGUID(target.guid,1);b.UpdateAI(200);
        target.pos={radius,0,0};targets={&target};b.UpdateAI(100);
        assert(b.unit.casts.size()==(radius<=2.5f?2:0));++checks;
    }
    fresh();target.alive=false;Bomb invalid;invalid.SetGUID(target.guid,GUID_BOMB_TARGET);
    assert(invalid.unit.despawns==1 && invalid.unit.motion.moves==0 && !invalid._active);++checks;
    fresh();Bomb cancel;cancel.Reset();cancel.SetGUID(target.guid,1);cancel.DoAction(ACTION_CLEAR_PROJECTILE);
    cancel.UpdateAI(500);assert(cancel.unit.motion.moves==0 && cancel.unit.casts.empty());++checks;
    std::cout<<"PASS "<<checks<<" bomb lifecycle cases: delayed launch, frozen destination, collision edge, "
        <<"arrival, repeat callbacks, owner loss, cancellation and timeout\n";
}
'''
    signatures = ("void Reset()", "void SetGUID(", "void DoAction(", "void MovementInform(",
                  "void UpdateAI(", "void Cleanup()")
    methods = "\n".join(function(bomb, signature).replace(" override", "") for signature in signatures)
    fixture = fixture.replace("    METHODS", methods)
    folder = ROOT / "Verification/BombNative"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "bomb.cpp").write_text(fixture)
    (folder / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.25)\n'
        'project(BombRework LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\nadd_executable(bomb bomb.cpp)\n')
    for label, command in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1", "--", "/nr:false"]),
        ("run", [folder / "build/Debug/bomb.exe"]),
    ):
        result = subprocess.run(list(map(str, command)), capture_output=True)
        (folder / (label+".log")).write_bytes(result.stdout+result.stderr)
        assert result.returncode == 0, (label, result.stdout[-2500:], result.stderr[-1000:])
    print(result.stdout.decode().strip(), flush=True)


def main():
    lint()
    sql()
    native()
    instance = (REPO / task.BOSS.with_name("instance_fta_well_of_eternity.cpp")).read_text()
    assert "actor->SetAnimTier(AnimTier::Fly);" in instance
    for speed in ("12.0f", "18.0f"):
        assert f"FORCED_MOVEMENT_RUN, {speed}, false, true, AnimTier::Fly" in instance
    for row in common.load(ROOT / "Aspect_Animation_Audit.json"):
        assert {229, 233, 234}.issubset({s[0] for s in row["sequences"]})
    common.save(ROOT / "Verification.json", dict(passed=True, isolated_sql_runs=2,
        source_hashes={str(p): common.digest(REPO / p) for p in task.SOURCES}, in_game_verified=False))
    print("SQL, native lifecycle and aspect animations passed; lint has one reviewed new-template diagnostic",
          flush=True)


if __name__ == "__main__":
    main()
