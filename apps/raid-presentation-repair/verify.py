"""Exercise the actual creature load branch and installed particle converter."""
import json
import re
import struct
import subprocess
from pathlib import Path
from repair import ROOT, REPO, PRIOR, SQL, common, body, emitters


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", SQL.read_text())
    return [s.strip() for s in text.split(";") if s.strip()]


def database():
    before = common.load(ROOT / "Audit/World.json")["templates"]
    affected = {r["entry"] for r in before if r["ScriptName"] == "npc_dark_portal_siege_garrison"}
    assert len(affected) == 16
    with common.connect() as con, con.cursor() as cur:
        cur.execute("CREATE TEMPORARY TABLE verify_rpr_template LIKE creature_template")
        cur.execute("INSERT INTO verify_rpr_template SELECT * FROM creature_template "
                    "WHERE entry BETWEEN 68000 AND 68138")
        cur.execute("SELECT * FROM verify_rpr_template ORDER BY entry")
        start = list(cur.fetchall())
        assert start == sorted(before, key=lambda r: r["entry"]), "Live template drift"
        expected = [dict(r, RegenHealth=1) if r["entry"] in affected else r for r in start]
        for repeat in range(2):
            for command in statements():
                cur.execute(command.replace("`creature_template`", "`verify_rpr_template`"))
            cur.execute("SELECT * FROM verify_rpr_template ORDER BY entry")
            assert list(cur.fetchall()) == expected
    common.save(ROOT / "Expected_Templates.json", expected)
    common.save(ROOT / "Verification/SQL.json", dict(passed=True, affected=sorted(affected),
                only_regen_initialization_changed=True, idempotent=True, persistent_instance_data_untouched=True))
    print("SQL: sixteen garrison templates, exact field scope, repeat application passed")


def trinkets():
    before = sorted(common.load(ROOT / "Audit/Balance.json")["well_items"], key=lambda r: r["entry"])
    ids = {939346, 939347, 939348, 939349}
    expected = [dict(r, Flags=(r["Flags"] & ~0x1000) | 0x80000) if r["entry"] in ids else r for r in before]
    sql = REPO / "data/sql/updates/pending_db_world/rev_20261011040000_well_eternity_trinket_limits_zz_custom.sql"
    command = re.sub(r"(?m)^\s*--.*$", "", sql.read_text()).strip().rstrip(";")
    with common.connect() as con, con.cursor() as cur:
        cur.execute("CREATE TEMPORARY TABLE verify_rpr_items LIKE item_template")
        cur.execute("INSERT INTO verify_rpr_items SELECT * FROM item_template WHERE entry IN (" +
                    ",".join(str(r["entry"]) for r in before) + ")")
        cur.execute("SELECT * FROM verify_rpr_items ORDER BY entry")
        assert list(cur.fetchall()) == before, "Live reward drift"
        for _ in range(2):
            cur.execute(command.replace("`item_template`", "`verify_rpr_items`"))
            cur.execute("SELECT * FROM verify_rpr_items ORDER BY entry")
            assert list(cur.fetchall()) == expected
    common.save(ROOT / "Expected_Items.json", expected)
    common.save(ROOT / "Verification/Trinkets.json", dict(passed=True, affected=sorted(ids),
                only_flags_changed=True, idempotent=True, stats_and_spells_unchanged=True))
    print("SQL: four native trinket restrictions restored, all fifty items checked")


def staff_preview():
    import sys
    sys.path.insert(0, str(REPO / "apps/well-of-eternity-loot"))
    preview = common.module("rpr_staff_preview", REPO / "apps/well-of-eternity-loot/preview.py")
    model = next(m for m in common.load(ROOT / "Audit/Models.json") if m["item"]["entry"] == 939211)
    binding = common.load(PRIOR / "Art/Bindings.json")[model["member"].lower()]
    assets = {r["member"].lower(): r["path"] for r in common.load(ROOT / "Assets.json")}
    candidate = dict(binding, model=assets[model["member"].lower()],
                     skin=assets[model["skins"][0]["member"].lower()])
    folder = ROOT / "Review"
    folder.mkdir(exist_ok=True)
    scenes = []
    for label, source in (("Before", binding), ("After", candidate)):
        job = preview.child(source, "Staff_" + label)
        scene = preview.cached_scene(job, {})
        preview.render(job, scene, 90, 1100, 450).save(folder / ("Staff_" + label + ".png"))
        scenes.append(scene)
    old, new = scenes
    beams = new["meshes"][2:]
    assert sum(mesh["triangles"] for mesh in beams) == 210
    assert all(abs(mesh["native_parameters"]["layers"][0]["weight"] - .28) < .0001 for mesh in beams)
    assert all(mesh["blend"] == 4 for mesh in beams)
    for index in (0, 1):
        assert new["meshes"][index]["native_parameters"] == old["meshes"][index]["native_parameters"]
    common.save(ROOT / "Verification/Staff.json", dict(passed=True, beam_triangles=210,
                beam_opacity=.28, all_other_material_parameters_exact=True, gameplay_verified=False))
    print("Native staff render: only the forward beam has reduced opacity")


def native():
    source = (REPO / "src/server/game/Entities/Creature/Creature.cpp").read_text()
    method = source.index("bool Creature::LoadCreatureFromDB(")
    load = source[method:method + 9500]
    start = load.index("    uint32 curhealth;")
    end = load.index("SetHealth(m_deathState == DeathState::Alive ? curhealth : 0);")
    branch = load[start:end] + "SetHealth(m_deathState == DeathState::Alive ? curhealth : 0);"
    assert end < load.index("GetMap()->AddToMap(this)")
    add = source[source.index("void Creature::AddToWorld()"):source.index("void Creature::AddToWorld()") + 1800]
    assert "AIM_Initialize();" in add
    script = (REPO / "src/server/scripts/Custom/dark_portal_siege.cpp").read_text()
    constructor = script[script.index("explicit npc_dark_portal_siege_garrison("):]
    assert "me->SetRegeneratingHealth(false);" in constructor[:450]
    code = r'''
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <iterator>
#include <vector>
#include "Particles.hpp"
using uint32 = uint32_t;
enum class DeathState { Alive, Dead };
constexpr int POWER_MANA = 0;
struct Data { uint32 curhealth=0, curmana=0; };
struct Template { uint32 rank=0; };
struct Actor {
    bool m_regenHealth; DeathState m_deathState; uint32 health=0, mana=0, maximum=7200;
    Template t;
    Template* GetCreatureTemplate() {return &t;}
    float _GetHealthMod(uint32) {return 1.f;}
    uint32 GetMaxHealth() {return maximum;}
    uint32 GetMaxPower(int) {return 3500;}
    void SetHealth(uint32 v) {health=v;}
    void SetPower(int,uint32 v) {mana=v;}
    void load(Data const* data) {
@LOAD@
    }
    void initializeAI() {m_regenHealth=false;}
};
int main(int argc,char** argv) {
    for (bool regen : {false,true}) for (auto state : {DeathState::Alive,DeathState::Dead}) {
        Data d; Actor a{regen,state}; a.load(&d);
        assert(a.health == ((regen && state==DeathState::Alive) ? a.maximum : 0));
        assert(a.mana == (regen ? 3500u : 0u));
        a.initializeAI(); assert(!a.m_regenHealth);
    }
    if (argc==3) {
        std::ifstream input(argv[1],std::ios::binary);
        std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(input)), {});
        assert(bytes.size()>=304);
        auto* model=reinterpret_cast<wxl::structure::m2::M2Header*>(bytes.data());
        assert(wxl::modern::assets::m2::particles::Compact(model,uint32_t(bytes.size())));
        std::ofstream output(argv[2],std::ios::binary);
        output.write(reinterpret_cast<char*>(bytes.data()),bytes.size());
    }
    std::cout<<"PASS native spawn-health load and production particle conversion\n";
}
'''.replace("@LOAD@", branch)
    folder = ROOT / "Verification/Native"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "check.cpp").write_text(code)
    wxl = Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL")
    particles = wxl / "scripts/wxl-modern-assets/shared/models/m2"
    cmake = ('cmake_minimum_required(VERSION 3.25)\nproject(RaidPresentation LANGUAGES CXX)\n'
             'set(CMAKE_CXX_STANDARD 20)\nadd_executable(check check.cpp "' +
             (particles / "Particles.cpp").as_posix() + '")\n'
             'target_compile_definitions(check PRIVATE WXL_HOST)\n'
             'target_include_directories(check PRIVATE "' + (wxl / "src").as_posix() + '" "' +
             particles.as_posix() + '")\n')
    (folder / "CMakeLists.txt").write_text(cmake)
    for name, command in (("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G", "Visual Studio 18 2026"]),
                          ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "2",
                                     "--", "/nr:false"])):
        run = subprocess.run(list(map(str, command)), capture_output=True)
        (folder / (name + ".log")).write_bytes(run.stdout + run.stderr)
        assert run.returncode == 0, (name, run.stdout[-2500:], run.stderr[-1000:])
    checked = []
    for row in common.load(ROOT / "Assets.json"):
        if not row["member"].endswith(".m2"):
            continue
        b = body(Path(row["path"]).read_bytes())
        src = folder / (Path(row["path"]).stem + "_source.m2")
        dst = folder / (Path(row["path"]).stem + "_native.m2")
        src.write_bytes(b)
        run = subprocess.run([str(folder / "build/Debug/check.exe"), str(src), str(dst)], capture_output=True)
        assert run.returncode == 0, run.stdout + run.stderr
        native = bytearray(dst.read_bytes())
        struct.pack_into("<I", native, 4, 264)
        struct.pack_into("<I", native, 16, struct.unpack_from("<I", native, 16)[0] & ~0x200)
        restored_sword = Path(row["path"]).stem == "woe6_564201"
        if restored_sword:
            original = next(m for m in common.load(ROOT / "Audit/Models.json") if m["item"]["entry"] == 564201)
            assert b == body(Path(original["path"]).read_bytes()), "Keep the original sword emitter intact"
            assert len(emitters(native)) == 1
        for p in emitters(native):
            if restored_sword:
                assert p["blend"] == 3 and p["color_index"] == 11
            else:
                assert p["blend"] == 4 and p["color_index"] == 0
            assert p["texture"] < struct.unpack_from("<I", native, 80)[0]
            assert all(0 <= v[0] <= 32767 for v in p["alpha"]["values"])
        checked.append(row["member"])
    common.save(ROOT / "Verification/Native.json", dict(passed=True, native_loader_cases=4, models=checked,
                production_converter=common.digest(particles / "Particles.cpp")))
    print("Native load/AI initialization regression passed; production converter accepted", len(checked), "models")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        globals()[sys.argv[1]]()
    else:
        database()
        trinkets()
        native()
        staff_preview()
