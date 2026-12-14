"""Verify native projectile lifecycle, isolated SQL, art dependency closure and data preservation."""
from pathlib import Path
import re
import struct
import subprocess

import palace_stability as task
from palace_verify import lint
from ray_chain_verify import function

REPO, ROOT, common = task.REPO, task.ROOT, task.common


def statements():
    return [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", (REPO / task.SQL).read_text()).split(";") if s.strip()]


def sql():
    names = {"creature_template": ("entry", {939021, 939022, 939023, 939027, 939036}),
             "creature_template_model": ("CreatureID", {939036}),
             "creature_model_info": ("DisplayID", {task.MODEL_ID}),
             "spell_dbc": ("ID", set(task.DAMAGE))}
    with common.connect() as conn, conn.cursor() as cur:
        columns = {}
        for name in names:
            cur.execute(f"SHOW COLUMNS FROM `{name}`")
            columns[name] = [r["Field"] for r in cur.fetchall()]
            cur.execute(f"CREATE TEMPORARY TABLE `_stability_{name}` LIKE `{name}`")
            cur.execute(f"INSERT INTO `_stability_{name}` SELECT * FROM `{name}`")
        # MySQL cannot reopen one TEMPORARY table as both source and destination in INSERT SELECT.
        cur.execute("CREATE TEMPORARY TABLE `_stability_model_source` LIKE `creature_model_info`")
        cur.execute("INSERT INTO `_stability_model_source` SELECT * FROM `creature_model_info`")
        first = None
        for _ in range(2):
            for command in statements():
                if command.startswith("INSERT"):
                    command = command.replace("FROM `creature_model_info`", "FROM `_stability_model_source`")
                for name in names:
                    command = command.replace(f"`{name}`", f"`_stability_{name}`")
                cur.execute(command)
            affected = {}
            for name, (key, owned) in names.items():
                ids = ",".join(map(str, owned))
                equals = " AND ".join(f"(a.`{c}` <=> b.`{c}`)" for c in columns[name])
                join = f"a.`{key}`=b.`{key}`" + (" AND a.`Idx`=b.`Idx`" if name == "creature_template_model" else "")
                cur.execute(f"SELECT COUNT(*) AS n FROM `{name}` a LEFT JOIN `_stability_{name}` b "
                            f"ON {join} WHERE a.`{key}` NOT IN ({ids}) AND NOT ({equals})")
                assert cur.fetchone()["n"] == 0, name
                cur.execute(f"SELECT * FROM `_stability_{name}` WHERE `{key}` IN ({ids})")
                affected[name] = sorted(cur.fetchall(), key=repr)
                cur.execute(f"SELECT (SELECT COUNT(*) FROM `_stability_{name}`)-(SELECT COUNT(*) FROM `{name}`) AS n")
                assert cur.fetchone()["n"] == (1 if name == "creature_model_info" else 0)
            if first is not None:
                assert first == affected
            first = affected
            for row in affected["creature_template"]:
                if row["entry"] in (939021, 939022, 939023):
                    assert abs(row["HealthModifier"]-87.108) < 1e-5 and row["DamageModifier"] == 6
                else:
                    assert row["type_flags"] & 0x40100000 == 0x40100000
            assert affected["creature_template_model"][0]["CreatureDisplayID"] == task.MODEL_ID
            assert affected["creature_model_info"][0]["DisplayID"] == task.MODEL_ID
            for row in affected["spell_dbc"]:
                assert row["EffectBasePoints_1"]+1 == task.DAMAGE[row["ID"]]
            cur.execute("SELECT COUNT(*) AS n FROM `_stability_spell_dbc` WHERE ID IN (939144,939145)")
            assert cur.fetchone()["n"] == 0
        baseline = common.load(ROOT / "Data_Baseline.json")
        for name, (key, _) in names.items():
            ids = ",".join(str(r[key]) for r in baseline[name])
            cur.execute(f"SELECT * FROM `{name}` WHERE `{key}` IN ({ids})")
            assert sorted(cur.fetchall(), key=repr) == sorted(baseline[name], key=repr), "Live table drift"
    common.save(ROOT / "SQL_Verification.json", dict(passed=True, isolated_runs=2,
        unrelated_rows_preserved=True, no_new_spell_overrides=True, live_tables_unchanged=True))
    print("SQL: two isolated passes; stats, name flags, existing overrides and unrelated rows verified", flush=True)


def data():
    plan = common.load(ROOT / "Plan.json")
    by_client = {}
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            for row in plan["tables"]:
                if row["kind"] == "client" and row["label"] == label:
                    by_client[str(row["path"])+label] = effective.read(row["member"])[0]
    for row in plan["tables"]:
        original = (Path(row["target"]).read_bytes() if row["kind"] == "server"
                    else by_client[str(row["path"])+row["label"]])
        assert common.sha(original) == row["before_sha256"]
        before = common.DBC(row["name"], original)
        final = Path(row["path"]).read_bytes()
        after = common.DBC(row["name"], final)
        assert common.sha(final) == row["sha256"]
        assert all(after.records[i] == record for i, record in before.records.items() if i not in row["owned_ids"])
        assert after.strings.startswith(before.strings)
        if row["name"] == "Spell":
            for identity, damage in task.DAMAGE.items():
                assert after.rows[identity]["EffectBasePoints[0]"]+1 == damage
            for identity in (939144, 939145):
                assert after.rows[identity]["EffectBasePoints[0]"] == 4499
                assert after.rows[identity]["EffectTriggerSpell[0]"] == 0
            for identity in (820089, 920089, 920090, 939125, 939127, 26662):
                assert after.records[identity] == before.records[identity]
        elif row["name"] == "SpellVisual":
            for identity in (950002, 950003, 939103):
                assert after.records[identity] == before.records[identity]
    assets = {a["member"].lower(): a for a in plan["assets"]}
    for row in assets.values():
        raw = Path(row["path"]).read_bytes()
        assert common.sha(raw) == row["sha256"]
        if row["member"].lower().endswith(".m2"):
            for texture in task.textures(raw):
                if texture["type"] == 0:
                    assert texture["filename"] and texture["filename"].lower() in assets
            assert row["geometry_particles_animation_alpha_exact"]
        elif row["member"].lower().endswith(".blp"):
            assert task.blp_proof(raw) == row["alpha_mips"]
    print("Data: 36 scoped DBCs; Glacial Ray and other records preserved; complete asset closure", flush=True)


def native():
    source = (REPO / task.BOSS).read_text()
    magus = source[source.index("struct npc_fta_enchanted_magus :"):
                   source.index("struct npc_fta_servant_hand :")]
    assert "CastCustomSpell" not in magus and "_enraged" not in magus
    assert "SPELL_MAGUS_FIRE_SPLASH" in magus and "SPELL_MAGUS_FROST_SPLASH" in magus
    bomb = source[source.index("struct npc_fta_arcane_bomb :"):source.index("struct npc_fta_royal_focus :")]
    assert "NearTeleport" not in bomb and "Relocate" not in bomb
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
constexpr int EVENT_CHECK_PROJECTILE=1, EVENT_END_PROJECTILE=2, ACTION_CLEAR_PROJECTILE=3;
constexpr int NPC_AZSHARA=939002, SPELL_MAGUS_ARCANE_BOMB_IMPACT=939123, SPELL_MAGUS_ARCANE_BOMB_SLOW=939124;
constexpr int REACT_PASSIVE=0, UNIT_FLAG_NON_ATTACKABLE=2, UNIT_FLAG_NOT_SELECTABLE=33554432;
constexpr int FORCED_MOVEMENT_RUN=1; constexpr float BombRadius=2.5f, BombSpeed=4.0f, BombMaximumSpeed=8.0f;
struct ObjectGuid { int value=0; void Clear(){value=0;} explicit operator bool()const{return value!=0;} };
struct Position { float x=0; };
struct Unit {
    bool alive=true,world=true; ObjectGuid guid{10}; Position pos;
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
struct Motion { int moves=0; float speed=0; void MovePoint(int,Position const&,int,float s,bool){++moves;speed=s;} };
struct AI { int slowReports=0; void SetGUID(ObjectGuid,int type){assert(type==GUID_BOMB_SLOWED);++slowReports;} };
struct Creature:Unit {
    int despawns=0; bool engaged=true; Motion motion; struct AI ai; std::vector<int> casts;
    void SetReactState(int){} void SetImmuneToAll(bool,bool){} void SetUnitFlag(int){} void SetWalk(bool){}
    void DespawnOrUnsummon(){++despawns;} Motion* GetMotionMaster(){return &motion;}
    bool IsEngaged(){return engaged;} bool IsInWorld(){return world;} bool FindMap(){return world;}
    float GetExactDist(Position const* other){return std::abs(pos.x-other->x);} struct AI* AI(){return &ai;}
    void CastSpell(Unit*,int spell,bool triggered){assert(triggered);casts.push_back(spell);}
};
Creature queen, warning; Unit target; int warningSpawns=0, warningRemovals=0; bool spawnWarning=true;
std::vector<Unit*> targets;
bool IsLocalLiving(Creature const&,Unit const* u){return u && u->alive && u->world;}
Creature* GetActor(Creature&,int id){assert(id==NPC_AZSHARA);return &queen;}
std::vector<Unit*> PalaceTargets(Creature&,float r){assert(r==BombRadius);return targets;}
namespace ObjectAccessor {
Unit* GetUnit(Creature&,ObjectGuid){return &target;}
Creature* GetCreature(Creature&,ObjectGuid guid){return guid?&warning:nullptr;}
}
namespace EncounterTelegraph {
enum class Geometry{Circle}; enum class Purpose{Danger}; enum class Theme{Arcane};
ObjectGuid SpawnTelegraph(Creature&,Position const&,Geometry,Purpose,Theme,float,unsigned){
    ++warningSpawns;return {spawnWarning?5:0};}
void DespawnTelegraph(Creature&,ObjectGuid guid){if(guid)++warningRemovals;}
}
struct Bomb {
    Creature unit; Creature* me=&unit; EventMap _events; ObjectGuid _warning; Position _destination;
    bool _active=false,_arrived=false;
    METHODS
};
void fresh(){queen=Creature{};warning=Creature{};target=Unit{};target.pos.x=20;
    targets.clear();warningSpawns=warningRemovals=0;spawnWarning=true;}
int main(){
    unsigned checks=0;
    for(unsigned diff:{1u,16u,50u,100u,250u,1000u}) for(float distance:{0.1f,1.f,3.f,20.f,45.f}) {
        fresh();target.pos.x=distance;Bomb b;b.Reset();b.SetGUID(target.guid,GUID_BOMB_TARGET);
        b.SetGUID(target.guid,GUID_BOMB_TARGET);assert(warningSpawns==1 && b.unit.motion.moves==1);
        assert(b.unit.motion.speed>=4 && b.unit.motion.speed<=8);
        assert(warning.motion.moves==1 && warning.motion.speed==b.unit.motion.speed);
        targets={&target};b.MovementInform(POINT_MOTION_TYPE,POINT_ARCANE_BOMB);b.UpdateAI(diff);
        assert(b.unit.casts==std::vector<int>({939123,939124}));assert(queen.ai.slowReports==1);
        for(int i=0;i<100;++i){b.MovementInform(POINT_MOTION_TYPE,POINT_ARCANE_BOMB);b.UpdateAI(diff);}
        assert(b.unit.casts.size()==2 && warningRemovals==1 && b.unit.despawns==1);++checks;
    }
    for(int scenario=0;scenario<8;++scenario){fresh();Bomb b;b.Reset();b.SetGUID(target.guid,GUID_BOMB_TARGET);
        switch(scenario){
        case 0:b.MovementInform(POINT_MOTION_TYPE,POINT_ARCANE_BOMB);b.UpdateAI(1);break;
        case 1:queen.alive=false;b.UpdateAI(100);break;
        case 2:queen.engaged=false;b.UpdateAI(100);break;
        case 3:b.UpdateAI(25000);break;
        case 4:b.DoAction(ACTION_CLEAR_PROJECTILE);break;
        case 5:b.Reset();break;
        case 6:targets={&target};b.UpdateAI(100);assert(b.unit.casts.size()==2);break;
        case 7:b.DoAction(ACTION_CLEAR_PROJECTILE);targets={&target};b.MovementInform(1,1);break;
        }
        assert(warningRemovals==1 && !b._active && b._events.events.empty());
        auto count=b.unit.casts.size();b.UpdateAI(30000);assert(count==b.unit.casts.size());
        if(scenario!=6)assert(count==0);++checks;
    }
    fresh();target.alive=false;Bomb invalid;invalid.SetGUID(target.guid,GUID_BOMB_TARGET);
    assert(invalid.unit.despawns==1 && warningSpawns==0 && !invalid._active);++checks;
    fresh();spawnWarning=false;Bomb missing;missing.SetGUID(target.guid,GUID_BOMB_TARGET);
    targets={&target};missing.UpdateAI(100);assert(missing.unit.casts.size()==2 && warningRemovals==0);++checks;
    std::cout<<"PASS "<<checks
        <<" projectile lifecycle cases, duplicate starts, arrival, collision, timeout and cleanup\n";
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
        'project(PalaceBomb LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\nadd_executable(bomb bomb.cpp)\n')
    for label, command in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1", "--", "/nr:false"]),
        ("run", [folder / "build/Debug/bomb.exe"]),
    ):
        result = subprocess.run(list(map(str, command)), capture_output=True)
        (folder / (label+".log")).write_bytes(result.stdout+result.stderr)
        assert result.returncode == 0, (label, result.stdout[-2000:], result.stderr[-1000:])
    print(result.stdout.decode().strip(), flush=True)


def main():
    import palace_verify
    palace_verify.ROOT = ROOT
    lint(sql_paths=[REPO / task.SQL], cpp_paths=[REPO / p for p in task.SOURCES if p.suffix in (".cpp", ".h")])
    sql()
    data()
    native()
    # Reuse the production Glacial Ray fixture: no ray code or data is part of this change.
    import ray_chain_verify
    ray_chain_verify.ROOT = ROOT
    ray_chain_verify.native()
    common.save(ROOT / "Verification.json", dict(passed=True, isolated_sql_runs=2,
        spell_damage_in_data=True, native_bomb_lifecycle=True, ray_regression=True,
        unchanged_asset_alpha=True, unrelated_dbc_records_preserved=True, in_game_verified=False,
        source_hashes={str(p): common.digest(REPO / p) for p in task.SOURCES}))


if __name__ == "__main__":
    main()
