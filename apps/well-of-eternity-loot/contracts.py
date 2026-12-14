"""Verify distinct raid appearances, native banner data and independent ten-player tuning."""

from pathlib import Path
import ast
import struct
import subprocess
import sys
from woe_loot import ROOT, REPO, common
from catalog import WEAPONS


def appearance_overlap():
    design25 = common.load(REPO / "apps/dark-portal-raid/loot_design.json")
    tree = ast.parse((REPO / "apps/dark-portal-60/author.py").read_text())
    weapons60 = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "WEAPONS" for t in n.targets))
    # Retain the historical donors too: replacing an existing reward does not make its old look unique.
    ids25 = {r["appearance"] for r in design25 if r.get("appearance")}
    ids60 = {r[0] for r in weapons60}
    ids25.add(113897)
    ids60.add(113897)
    ids = ids25 | ids60
    with common.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT entry,name,class,subclass,InventoryType,displayid FROM item_template WHERE entry IN (" +
                    ",".join(map(str, sorted(ids))) + ")")
        donors = {r["entry"]: r for r in cur.fetchall()
                  if r["class"] == 2 or r["InventoryType"] in (14, 23)}
    with common.Effective(common.CLIENTS["chromiecraft"]) as reader:
        displays = common.DBC("ItemDisplayInfo", reader.read(r"DBFilesClient\ItemDisplayInfo.dbc")[0])

        def model(display, folder):
            name = display["ModelName[0]"]
            assert name
            member = "Item\\ObjectComponents\\" + folder + "\\" + str(Path(name).with_suffix(".m2"))
            raw, _ = reader.read(member)
            assert raw, member
            data = raw[8:8 + struct.unpack_from("<I", raw, 4)[0]] if raw[:4] == b"MD21" else raw
            count, offset = struct.unpack_from("<II", data, 60)
            geometry = data[offset:offset + count * 48]
            skin, _ = reader.read(member[:-3] + "00.skin")
            assert skin
            # Vertex positions, UVs, skin indices, triangles and submeshes identify native geometry
            # even where a renamed item or copied M2 conceals a duplicate appearance.
            return dict(member=member, geometry_sha256=common.sha(geometry + skin))

        dp = []
        for identity, row in donors.items():
            dp.append(dict(donor=identity, name=row["name"], raids=[raid for raid, group in
                           (("25-player", ids25), ("10-player", ids60)) if identity in group],
                           **model(displays.rows[row["displayid"]], "Shield" if row["subclass"] == 6 and
                                   row["class"] == 4 else "Weapon")))
        woe = []
        selected = {r[0] for r in WEAPONS}
        for item in common.load(ROOT / "Art/Plan.json")["weapons"]:
            if item["id"] not in selected:
                continue
            row = dict(item=item["id"], donor=item["donor"], **model(item["display"], item["folder"]))
            duplicates = [d for d in dp if d["geometry_sha256"] == row["geometry_sha256"] or
                          d["member"].lower() == row["member"].lower()]
            assert not duplicates, (row, duplicates)
            woe.append(row)
    assert len(woe) == 14
    common.save(ROOT / "Verification/Distinct_Weapons.json", dict(passed=True, well=woe, dark_portal=dp,
                compared_historical_and_current_donors=True))
    print("All 14 Well weapon appearances differ from both current and historical Dark Portal choices")


def data():
    repair = common.module("dp_contract_repair", Path(__file__).with_name("dark_portal.py"))
    raw = (REPO / repair.CONFIG).read_bytes()
    new = repair.config_text(raw)
    (REPO / repair.CONFIG).write_bytes(new)
    for root in common.SERVERS.values():
        raw = (root / "configs/worldserver.conf").read_bytes()
        updated = repair.config_text(raw)
        assert repair.config_text(updated) == updated
        before = [line for line in raw.decode("utf-8-sig").splitlines()
                  if line.startswith("Rate.Creature.Map.BattleForTheDarkPortal.")]
        assert before and all(line in updated.decode().splitlines() for line in before)
    owned = common.load(ROOT / "DarkPortal/DBC.json")
    spell = owned["Spell"][0]
    extra = {r["item"]["entry"]: r for r in common.load(ROOT / "Extra_Items.json")}
    assert extra[564201]["appearance"] == 813913
    blade = next(r for r in common.load(ROOT / "Owned_DBC_Rows.json")["ItemDisplayInfo"] if r["ID"] == 564201)
    assert blade["ParticleColorID"] == 1283
    native_blade = next(r for r in common.load(ROOT / "Art/Plan.json")["weapons"] if r["id"] == 564201)
    assert native_blade["texture"]["member"].lower().endswith("sword_2h_draenorraid_d_01green.blp")
    assert spell["Effect[0]"] == 3 and spell["ImplicitTargetA[0]"] == 25
    assert not spell["Effect[1]"] and not spell["Effect[2]"]
    assert spell["InterruptFlags"] & 1 and spell["SpellVisualID[0]"] == 6139
    assert not spell["ChannelInterruptFlags"]
    casts = common.DBC("SpellCastTimes", (common.SERVERS["dinklepack"] / "Data/dbc/SpellCastTimes.dbc").read_bytes())
    assert casts.rows[spell["CastingTimeIndex"]]["Base"] == 3000
    sys.path.insert(0, str(REPO / "apps/dark-portal-60"))
    native = common.module("dp_repair_save_tests", REPO / "apps/dark-portal-60/verify.py")
    native.ROOT = ROOT / "DarkPortal"
    native.native()
    common.save(ROOT / "Verification/DarkPortal_Data.json", dict(passed=True, independent_mcr_profiles=True,
                unchanged_25_player_rates=True, native_save_tests=True, work_animation_cast_ms=3000))


def defender_pose():
    extract = common.module("dp_pose_extract", Path(__file__).with_name("verify.py")).function
    source = (REPO / "src/server/scripts/Custom/dark_portal_siege.cpp").read_text()
    methods = "\n".join(extract(source, method) for method in ("void ReadyForBattle()", "void RestoreLivingPose()"))
    fixture = r'''
#include <cassert>
#include <iostream>
constexpr int SPELL_AURA_FEIGN_DEATH=1, UNIT_FLAG2_FEIGN_DEATH=1, UNIT_DYNFLAG_DEAD=32;
constexpr int UNIT_STAND_STATE_STAND=0, UNIT_STAND_STATE_DEAD=7, SHEATH_STATE_MELEE=1;
struct Actor {
    bool alive=true, walk=true, aura=false; unsigned flags=0, flags2=2048; int stand=0, emote=42, sheath=0;
    bool IsAlive()const{return alive;} void RemoveAurasByType(int){aura=false;}
    void RemoveUnitFlag2(unsigned f){flags2&=~f;} void RemoveDynamicFlag(unsigned f){flags&=~f;}
    bool HasUnitFlag2(unsigned f)const{return (flags2&f)!=0;}
    bool HasDynamicFlag(unsigned f)const{return (flags&f)!=0;}
    int GetStandState()const{return stand;} void SetStandState(int s){stand=s;}
    void ClearEmoteState(){emote=0;} void SetSheath(int s){sheath=s;} void SetWalk(bool w){walk=w;}
};
struct AI {Actor* me; struct {int cancelled=0;void CancelAll(){++cancelled;}} scheduler;
@METHODS@
};
int main(){int count=0;
    for(bool alive:{false,true})for(unsigned mask=0;mask<8;++mask){
        Actor a;a.alive=alive;a.flags=4|((mask&1)?32:0);a.flags2=2048|((mask&2)?1:0);
        a.stand=(mask&4)?7:0;a.aura=(mask&2)!=0;Actor before=a;AI ai{&a};ai.RestoreLivingPose();
        assert(a.alive==before.alive);
        if(alive&&mask){assert(a.flags==4&&a.flags2==2048&&a.stand==0&&!a.walk&&!a.aura);
            assert(ai.scheduler.cancelled==1&&a.emote==0&&a.sheath==1);}
        else{assert(a.flags==before.flags&&a.flags2==before.flags2&&a.stand==before.stand);
            assert(a.walk==before.walk&&ai.scheduler.cancelled==0);}
        ++count;
    }
    Actor living;AI active{&living};active.ReadyForBattle();assert(!living.walk);
    Actor corpse;corpse.alive=false;corpse.stand=7;AI dead{&corpse};dead.ReadyForBattle();
    assert(corpse.stand==7&&dead.scheduler.cancelled==0);
    std::cout<<"PASS "<<count+2<<" living/dead state and running cases\n";
}
'''.replace("@METHODS@", methods)
    folder = ROOT / "Verification/PoseNative"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "pose.cpp").write_text(fixture)
    (folder / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.25)\nproject(DefenderPose LANGUAGES CXX)\n"
                                         "set(CMAKE_CXX_STANDARD 20)\nadd_executable(pose pose.cpp)\n")
    for name, command in (("configure", ["cmake", "-S", folder, "-B", folder / "build", "-G",
                                        "Visual Studio 18 2026"]),
                          ("build", ["cmake", "--build", folder / "build", "--config", "Debug", "--parallel", "1",
                                     "--", "/nr:false"]), ("run", [folder / "build/Debug/pose.exe"])):
        result = subprocess.run(list(map(str, command)), capture_output=True)
        (folder / (name + ".log")).write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (name, result.stdout[-3000:], result.stderr[-1000:])
    common.save(ROOT / "Verification/Defender_Pose.json", dict(passed=True, output=result.stdout.decode().strip()))
    print(result.stdout.decode().strip())


if __name__ == "__main__":
    appearance_overlap()
    data()
    defender_pose()
