"""Exercise production ray geometry/tick code and SQL against isolated tables."""
from pathlib import Path
import ast
import re
import subprocess
from palace_audit import REPO, ROOT, common
from palace_prepare import RELATIVE, CHANGES


def sql_statements():
    text = re.sub(r"(?m)^\s*--.*$", "", (REPO / RELATIVE).read_text())
    return [s.strip() for s in text.split(";") if s.strip() not in ("", "START TRANSACTION", "COMMIT")]


def sql():
    plan = common.load(ROOT / "Plan.json")
    names = ("mod_dress_npc_outfit", "creature_template_model", "spell_dbc", "spell_script_names", "spell_cone",
             "creature_model_info")
    with common.connect() as conn, conn.cursor() as cur:
        before = {}
        for name in names:
            cur.execute(f"CREATE TEMPORARY TABLE `_palace_{name}` LIKE `{name}`")
            cur.execute(f"INSERT INTO `_palace_{name}` SELECT * FROM `{name}`")
            cur.execute(f"SELECT * FROM `{name}`")
            before[name] = sorted(cur.fetchall(), key=repr)
        for _ in range(2):
            for statement in sql_statements():
                for name in names:
                    statement = statement.replace(f"`{name}`", f"`_palace_{name}`")
                cur.execute(statement)
            after = {}
            for name in names:
                cur.execute(f"SELECT * FROM `_palace_{name}`")
                after[name] = sorted(cur.fetchall(), key=repr)
            entries = {r["entry"] for r in plan["outfits"]}
            assert [r for r in after[names[0]] if r["entry"] in entries] == sorted(plan["outfits"], key=repr)
            for name, key, ids in ((names[0], "entry", entries), (names[1], "CreatureID", entries),
                                  (names[2], "ID", set(CHANGES)), (names[3], "spell_id", {939127}),
                                  (names[4], "ID", {939127}), (names[5], "DisplayID", {939140})):
                assert [r for r in before[name] if r[key] not in ids] == [r for r in after[name] if r[key] not in ids]
            for name in names:
                cur.execute(f"SELECT * FROM `{name}`")
                assert before[name] == sorted(cur.fetchall(), key=repr), "A real table changed during the fixture"
            by_id = {r["ID"]: r for r in after["spell_dbc"]}
            assert by_id[939125]["EffectAura_1"] == 4 and by_id[939125]["EffectTriggerSpell_1"] == 0
            assert by_id[939127]["ImplicitTargetA_2"] == 6 and by_id[939127]["EffectBasePoints_2"] == 2199
        common.save(ROOT / "SQL_Verification.json", dict(passed=True, isolated_runs=2,
            original_counts={k:len(v) for k,v in before.items()}, only_existing_spell_overrides_updated=True))


def lint(sql_paths=None, cpp_paths=None):
    logs = ROOT / "Verification"
    logs.mkdir(exist_ok=True)
    for language, paths in (
        ("sql", sql_paths or [REPO / RELATIVE]),
        ("cpp", cpp_paths or [REPO / "src/server/scripts/Custom/WellOfEternity/boss_fta_azshara.cpp",
                 REPO / "src/server/scripts/Custom/WellOfEternity/AzsharaRayGeometry.h",
                 REPO / "modules/mod-dress-npc/src/DressNPCMgr.cpp"]),
    ):
        source = REPO / f"apps/codestyle/codestyle-{language}.py"
        tree = ast.parse(source.read_text())
        tree.body = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or
                     (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id.endswith("_regex")
                                                         for t in node.targets))]
        scope = {}
        exec(compile(tree, str(source), "exec"), scope)
        scope.update(error_handler=False, results={})
        checks = (("multiple_blank_lines_check", "trailing_whitespace_check", "sql_check",
                   "insert_delete_safety_check", "semicolon_check", "backtick_check", "non_innodb_engine_check")
                  if language == "sql" else ("multiple_blank_lines_check", "trailing_whitespace_check",
                    "get_counter_check", "get_typeid_check", "npcflags_helpers_check", "itemflag_helpers_check",
                    "itemtemplateflag_helpers_check", "qualifier_alignment_check", "misc_codestyle_check"))
        for path in paths:
            lines = path.read_text().splitlines()
            if language == "cpp":
                patch = subprocess.check_output(["git", "diff", "HEAD", "--", str(path)], cwd=REPO, text=True)
                lines = [line[1:] for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++")]
            assert all(len(line) <= 120 for line in lines), path
            for check in checks:
                with path.open() as stream:
                    scope[check](stream, str(path))
        assert not scope["error_handler"]


def native():
    folder = ROOT / "Verification/Native"
    folder.mkdir(parents=True, exist_ok=True)
    source = (REPO / "src/server/scripts/Custom/WellOfEternity/boss_fta_azshara.cpp").read_text()
    tick = source[source.index("    void TickRay()") : source.index("    void EndRay()")]
    refresh = source[source.index("    void RefreshOutfit()") : source.index("    void LaunchBomb()")]
    fixture = r'''
#include "AzsharaRayGeometry.h"
#include <cassert>
#include <vector>
#include <chrono>
#include <iostream>
#include <set>
using namespace std::chrono_literals;
using namespace FTAWell;
constexpr float RayLength = AzsharaRay::Length;
constexpr int EVENT_TICK_GLACIAL_RAY = 1, SPELL_AZSHARA_GLACIAL_RAY_IMPACT = 939127;
struct Unit { float x, y, z; int hits = 0; };
struct Caster { bool engaged = true; bool IsEngaged() { return engaged; }
    void CastSpell(Unit* target, int id, bool triggered) { assert(id == 939127 && triggered); ++target->hits; } };
std::vector<Unit*> targets;
std::vector<Unit*> PalaceTargets(Caster&, float, bool, float) { return targets; }
struct Events { int scheduled = 0; void ScheduleEvent(int id, std::chrono::seconds delay) {
    assert(id == EVENT_TICK_GLACIAL_RAY && delay == 1s); ++scheduled; } };
struct Boss {
    Caster caster; Caster* me = &caster; Events events;
    bool _rayCasting = true, _finished = false; unsigned _rayTicks = 0; int ended = 0;
    bool IsInRay(Unit const& target) {
        for (unsigned i = 0; i < AzsharaRay::Count; ++i)
            if (AzsharaRay::Contains(target.x,target.y,target.z,AzsharaRay::DirectionOffset(i,0.33f))) return true;
        return false;
    }
    void EndRay() { _rayCasting = false; ++ended; }
TICK_BODY
};
using uint32 = unsigned;
struct Magus;
struct Player {
    bool inWorld = true, samePhase = true, visible = true; int replies = 0;
    bool IsInWorld() { return inWorld; }
    bool InSamePhase(Magus*) { return samePhase; }
    bool HaveAtClient(Magus*) { return visible; }
    Player* GetSession() { return this; }
};
struct Reference { Player* player; Player* GetSource() const { return player; } };
struct Map { std::vector<Reference> players; auto const& GetPlayers() { return players; } };
struct Magus { Map map; Map* GetMap() { return &map; } int GetEntry() { return 939021; }
    int GetGUID() { return 123; } };
struct ScriptMgr {
    bool OnBeforeMirrorImageDataRequest(Player* session, Magus* unit, int guid) {
        assert(unit && guid == 123); ++session->replies; return true;
    }
} scriptMgr;
ScriptMgr* sScriptMgr = &scriptMgr;
#define LOG_INFO(...) ((void)0)
struct MagusAI { Magus magus; Magus* me = &magus;
REFRESH_BODY
};
int main() {
    int cases = 0;
    static_assert(AzsharaRay::Count == 5 && AzsharaRay::Width == 5.f);
    static_assert(AzsharaRay::WarningSegments * AzsharaRay::WarningSegmentLength == AzsharaRay::Length);
    static_assert(4.f * AzsharaRay::WarningSegmentLength / 20.f == AzsharaRay::Width);
    std::set<float> offsets;
    for (unsigned i = 0; i < AzsharaRay::Count; ++i) offsets.insert(AzsharaRay::DirectionOffset(i,0.33f));
    assert(offsets.size() == 5);
    for (int angle = 0; angle < 360; ++angle) {
        float heading = angle * 3.14159265359f / 180.f;
        for (float forward : {1.f, 25.f, 50.f, 99.f})
            for (float side : {-2.51f, -2.49f, 0.f, 2.49f, 2.51f}) {
                float x = forward * std::cos(heading) - side * std::sin(heading);
                float y = forward * std::sin(heading) + side * std::cos(heading);
                assert(AzsharaRay::Contains(x,y,0.f,heading) == (std::abs(side) < 2.5f)); ++cases;
            }
    }
    assert(!AzsharaRay::Contains(-0.1f,0.f,0.f,0.f));
    assert(!AzsharaRay::Contains(100.1f,0.f,0.f,0.f));
    assert(AzsharaRay::Contains(50.f,0.f,6.f,0.f)); // Six-yard palace terrace height change.
    assert(!AzsharaRay::Contains(50.f,0.f,8.1f,0.f));
    assert(!AzsharaRay::Contains(NAN,0.f,0.f,0.f));
    Unit overlap{1.f,0.f,0.f}, outside{60.f,-8.f,0.f}, bot{50.f,0.f,0.f};
    targets = {&overlap,&outside,&bot}; Boss boss;
    for (int i=0;i<4;++i) boss.TickRay();
    assert(overlap.hits==4 && bot.hits==4 && outside.hits==0 && boss.ended==1 && boss.events.scheduled==3);
    boss.TickRay(); assert(overlap.hits==4); // No fifth tick or lingering damage.
    Boss reset; reset._rayCasting=false; reset.TickRay(); assert(reset.events.scheduled==0);
    Boss dead; dead._finished=true; dead.TickRay(); assert(dead.events.scheduled==0);
    Boss disengaged; disengaged.caster.engaged=false; disengaged.TickRay(); assert(disengaged.events.scheduled==0);
    for (unsigned i=0;i<AzsharaRay::Count;++i) {
        float a=AzsharaRay::DirectionOffset(i,0.33f);
        Unit in{60.f*std::cos(a),60.f*std::sin(a),0.f};
        Unit out{in.x-2.51f*std::sin(a),in.y+2.51f*std::cos(a),0.f};
        targets={&in,&out}; Boss lane; lane.TickRay(); assert(in.hits==1 && out.hits==0); ++cases;
    }
    Player visible, notCreated, otherPhase, removed;
    notCreated.visible=false; otherPhase.samePhase=false; removed.inWorld=false;
    MagusAI ai;
    ai.magus.map.players={{&visible},{&notCreated},{&otherPhase},{&removed},{nullptr}};
    ai.RefreshOutfit();
    assert(visible.replies==1 && notCreated.replies==0 && otherPhase.replies==0 && removed.replies==0);
    std::cout << "PASS " << cases+11 << " native geometry/lifecycle cases, four production damage ticks,"
        " and production outfit delivery visibility gates\n";
}
'''.replace("TICK_BODY", tick).replace("REFRESH_BODY", refresh)
    (folder / "ray.cpp").write_text(fixture)
    include = (REPO / "src/server/scripts/Custom/WellOfEternity").as_posix()
    (folder / "CMakeLists.txt").write_text('cmake_minimum_required(VERSION 3.25)\n'
        'project(PalaceRay LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\nadd_executable(ray ray.cpp)\n'
        f'target_include_directories(ray PRIVATE "{include}")\n')
    for label, command in (
        ("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1"]),
        ("run", [folder / "build/Debug/ray.exe"]),
    ):
        result = subprocess.run(list(map(str, command)), capture_output=True)
        (folder / f"{label}.log").write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.stdout[-3000:],result.stderr[-1000:])
    print(result.stdout.decode().strip(), flush=True)


if __name__ == "__main__":
    sql()
    lint()
    native()
    common.save(ROOT / "Verification/Results.json", dict(passed=True, sql_idempotent=True,
        native_damage_ticks=True, boundary_cases=7216, in_game_tested=False))
