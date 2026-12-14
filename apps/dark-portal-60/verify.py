"""Exercise migration isolation, retained save formats, assets and installed-data contracts."""
from pathlib import Path
import ast
import contextlib
import io
import re
import subprocess
from raid60 import common, ROOT, REPO, SQL
from physics_companions import companion_asset
package=common.module('vanguard_verify_package',Path(__file__).with_name('package.py'))


def statements():
    text=re.sub(r'(?m)^\s*--.*$', '', SQL.read_text())
    return [s.strip() for s in text.split(';') if s.strip() not in ('','START TRANSACTION','COMMIT')]


def function(source,signature):
    start=source.index(signature);opening=source.index('{',start);depth=1;end=opening+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end].replace(' override','')


def lint():
    diagnostics=[]
    for language,paths in [('sql',[SQL]),('cpp',[REPO/p for p in package.owned_sources() if p.suffix in ('.cpp','.h')])]:
        path=REPO/f'apps/codestyle/codestyle-{language}.py';tree=ast.parse(path.read_text())
        tree.body=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom,ast.FunctionDef)) or
            isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id.endswith('_regex') for t in n.targets)]
        scope={};exec(compile(tree,str(path),'exec'),scope)
        checks=('multiple_blank_lines_check','trailing_whitespace_check','sql_check','insert_delete_safety_check',
                'semicolon_check','backtick_check','non_innodb_engine_check') if language=='sql' else (
                'multiple_blank_lines_check','trailing_whitespace_check','get_counter_check','get_typeid_check',
                'npcflags_helpers_check','itemflag_helpers_check','itemtemplateflag_helpers_check',
                'qualifier_alignment_check','misc_codestyle_check')
        for file in paths:
            for check in checks:
                scope.update(error_handler=False,results={});output=io.StringIO()
                with file.open() as stream,contextlib.redirect_stdout(output):scope[check](stream,str(file))
                if scope['error_handler']:
                    message=output.getvalue()
                    if language=='cpp':
                        baseline=subprocess.check_output(['git','show',package.BASE+':'+file.relative_to(REPO).as_posix()],
                                                         cwd=REPO).decode('utf-8-sig')
                        scope.update(error_handler=False,results={});old_output=io.StringIO()
                        with contextlib.redirect_stdout(old_output):scope[check](io.StringIO(baseline),str(file))
                        from collections import Counter
                        clean=lambda text:Counter(re.sub(r'(?i)(line[: ]+)[0-9]+',r'\1N',text).splitlines())
                        assert not clean(message)-clean(old_output.getvalue()),message
                        diagnostics.append(dict(check=check,file=str(file),reason='Unchanged baseline diagnostic'))
                        continue
                    assert language=='sql' and check=='insert_delete_safety_check',message
                    assert 'Entries from creature_template should not be deleted!' in message,message
                    assert 'Entries from item_template should not be deleted!' in message,message
                    assert message.count('❌')==2,message
                    diagnostics.append(dict(check=check,message=message,
                        reason='Idempotent replace of new private 681xx/902xxx templates; SQL proves preservation.'))
    common.save(ROOT/'Verification/Lint.json',dict(unexpected_errors=0,reviewed_diagnostics=diagnostics))
    subprocess.run(['git','diff','--check'],cwd=REPO,check=True)


def sql():
    owned=common.load(ROOT/'Owned_SQL_Rows.json');report={};first=None
    assert 'spell_dbc' not in owned
    with common.connect() as conn,conn.cursor() as cur:
        schema={};keys={}
        for name,rows in owned.items():
            cur.execute(f'SHOW COLUMNS FROM `{name}`');schema[name]=[r['Field'] for r in cur.fetchall()]
            cur.execute(f'SHOW KEYS FROM `{name}` WHERE Key_name="PRIMARY"')
            keys[name]=[r['Column_name'] for r in sorted(cur.fetchall(),key=lambda r:r['Seq_in_index'])]
            assert keys[name],name
            cur.execute(f'SHOW CREATE TABLE `{name}`');create=cur.fetchone()['Create Table']
            create=create.replace(f'CREATE TABLE `{name}`',f'CREATE TEMPORARY TABLE `_dp60_{name}`',1)
            create=re.sub(r'(?m)^\s*FULLTEXT KEY[^\n]*\n','',create)
            create=re.sub(r',\n\)',r'\n)',create)
            cur.execute(create)
            cur.execute(f'INSERT INTO `_dp60_{name}` SELECT * FROM `{name}`')
        for attempt in range(2):
            for command in statements():
                for name in owned:command=command.replace(f'`{name}`',f'`_dp60_{name}`')
                cur.execute(command)
            actual={}
            for name,rows in owned.items():
                where=package.predicate(name,rows)
                cur.execute(f'SELECT * FROM `_dp60_{name}` WHERE {where}')
                actual[name]=sorted(cur.fetchall(),key=repr)
                assert len(actual[name])==len(rows),(name,'Row count')
                for expected in rows:
                    match=next(r for r in actual[name] if all(r[k]==expected[k] for k in keys[name]))
                    for key,value in expected.items():
                        assert match[key]==value or (isinstance(value,float) and abs(float(match[key])-value)<1e-3),(
                            name,key,value,match[key])
                join=' AND '.join(f'a.`{k}`=b.`{k}`' for k in keys[name])
                equals=' AND '.join(f'(a.`{k}` <=> b.`{k}`)' for k in schema[name])
                outer=re.sub(r'`([^`]+)`',r'a.`\1`',where)
                cur.execute(f'SELECT COUNT(*) AS n FROM `{name}` a LEFT JOIN `_dp60_{name}` b ON {join} '
                            f'WHERE NOT ({outer}) AND NOT ({equals})')
                assert cur.fetchone()['n']==0,(name,'Unrelated data changed')
                cur.execute(f'SELECT COUNT(*) AS n FROM `{name}` WHERE NOT ({where})');unrelated=cur.fetchone()['n']
                cur.execute(f'SELECT COUNT(*) AS n FROM `_dp60_{name}` WHERE NOT ({where})')
                assert cur.fetchone()['n']==unrelated,(name,'Unrelated row count changed')
                report[name]=dict(new_rows=len(rows),unrelated_rows_unchanged=unrelated)
            if first is not None:assert first==actual,'Not idempotent'
            first=actual
        cur.execute('SELECT ID FROM spell_dbc WHERE ID BETWEEN 902300 AND 902314 OR ID=902401')
        assert not cur.fetchall(),'Private DBC definitions must not be shadowed'
    common.save(ROOT/'Verification/SQL.json',dict(passed=True,isolated_runs=2,tables=report))
    print('Two isolated migration passes; all unrelated live rows preserved',flush=True)


def contracts():
    owned=common.load(ROOT/'Owned_SQL_Rows.json');dbc=common.load(ROOT/'Final_DBC_Rows.json')
    items=[r for r in owned['item_template'] if r['entry']!=902401]
    assert len(items)==49 and all(r['Quality']==3 and r['ItemLevel']==95 and r['RequiredLevel']==60 and
        r['bonding']==1 and r['DisenchantID']==50 and r['RequiredDisenchantSkill']==225 for r in items)
    assert all(not r['RandomProperty'] and not r['RandomSuffix'] and not r['itemset'] and
               all(not r[f'spellid_{i}'] for i in range(1,6)) for r in items)
    assert all(not r[f'socketColor_{i}'] for r in items for i in range(1,4))
    for family in range(4):
        parts=[r for r in items if 902100+family*8<=r['entry']<902108+family*8]
        assert len(parts)==8 and {5 if r['InventoryType']==20 else r['InventoryType'] for r in parts}=={
            1,3,5,9,10,6,7,8}
    assert {r['Item'] for r in owned['creature_loot_template']}=={r['entry'] for r in items}
    for boss in (68101,68102,68103):
        assert {r['GroupId'] for r in owned['creature_loot_template'] if r['Entry']==boss}=={1,2}
    assert {r['entry'] for r in owned['creature_template']}==set(range(68100,68139))-{68128}
    assert len(owned['creature'])==15 and all(r['map']==902 for r in owned['creature'])
    assert len(dbc['Achievement'])==5 and len(dbc['Achievement_Criteria'])==9
    assert {r['criteria_id'] for r in owned['achievement_criteria_data']}=={r['ID'] for r in dbc['Achievement_Criteria']}
    assert all(r['type']==0 and not r['value1'] and not r['value2'] and not r['ScriptName']
               for r in owned['achievement_criteria_data'])
    assert [r['Mask_ID'] for r in dbc['CharTitles']]==[188,189]
    spells={r['ID']:r for r in dbc['Spell']}
    assert spells[902303]['EffectTriggerSpell[1]']==902314
    assert spells[902314]['EffectBasePoints[0]']+1==125
    assert spells[902401]['EffectBasePoints[0]']+1==3000
    assert spells[902401]['EffectBasePoints[1]']+1==3
    for plan in common.load(ROOT/'DBC_Plan.json'):
        assert common.digest(plan['path'])==plan['sha256']
        table=common.DBC(plan['table'],Path(plan['path']).read_bytes())
        assert all(table.rows[r['ID']]==r for r in dbc[plan['table']])
    art=common.load(ROOT/'Art/Proof.json')
    assert len(art['textures'])==78 and len(art['models'])==143
    for row in art['textures']:
        assert common.digest(row['path'])==row['sha256'] and row['all_mip_alpha_exact']
        limit=1024 if any(r['ID'] in range(902140,902149) and f"DPV_{r['ID']}." in row['member']
                         for r in dbc['ItemDisplayInfo']) else 512
        assert max(row['size'])<=limit
    assert all(r['vertex_uv_skin_bytes_unchanged'] and r['all_other_model_bytes_unchanged'] for r in art['models'])
    for row in art['models']:
        companion_asset(row, ROOT / 'Payload/assets')
    for row in common.load(ROOT/'Terrain_Manifest.json'):assert common.digest(row['path'])==row['sha256']
    common.save(ROOT/'Verification/Contracts.json',dict(passed=True,rewards=49,complete_armor_sets=4,
        alpha_exact_textures=78,geometry_preserved_models=143,dbc_destinations=72,achievements=5,titles=2))


def native():
    source=(REPO/'src/server/scripts/Custom/dark_portal_siege.cpp').read_text()
    header=(REPO/'src/server/scripts/Custom/DarkPortalSiege.h').read_text()
    signatures=('bool IsVanguard()', 'uint64 GarrisonMask()', 'uint32 StairMask()', 'uint32 ArmySize()',
                'uint32 LivingDefenders()', 'void ReadSaveDataMore(')
    methods='\n'.join(function(source,s) for s in signatures)
    helpers='\n'.join(function(header,s) for s in ('constexpr bool IsSiegeMap(',
                       'constexpr uint32 BaseEntry(', 'constexpr uint32 EntryForMap('))
    fixture=r'''
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <chrono>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
using uint32=unsigned;using uint64=unsigned long long;using namespace std::chrono_literals;
constexpr uint32 MapId=901,VanguardMapId=902,VanguardEntryOffset=100,EncounterCount=3,NoStage=3;
constexpr uint32 DATA_WRATH_LORD=0,DATA_PIT_COMMANDER=2,DONE=3,SupplyCharges=4,MedicalSupplyUses=5;
constexpr uint64 CombatGarrisonMask=(1ULL<<18)-1;
constexpr int EVENT_SUPPLY_READY=1,EVENT_RESTORE_GARRISON=2;
struct ObjectGuid {uint64 raw=0;ObjectGuid()=default;explicit ObjectGuid(uint64 n):raw(n){}};
struct Map {uint32 id=901;uint32 GetId()const{return id;}};
struct Events {std::map<int,int> values;template<class T>void RescheduleEvent(int n,T t){
    values[n]=int(std::chrono::duration_cast<std::chrono::milliseconds>(t).count());}};
HELPERS
struct Raid {
    Map map;Map* instance=&map;Events _events;
    uint32 _championsUsedMask=0,_defenderDeadMask=0,_bossLootMask=0,_supplyCharges=4,_medicalSupplyUses=0;
    uint64 _garrisonDeadMask=0,_medicalSupplyReadyAt=0;ObjectGuid _medicalSupplyOwner;
    bool _assistanceUsed=false,_restartAvailable=false,_medicalSuppliesIssued=false,_supplyCoolingDown=false;
    bool _defenderLost=false;
    std::array<uint32,6> _defenderHealth{};std::array<uint32,3> states{};
    uint32 GetBossState(uint32 i)const{return states[i];}
    uint32 CurrentStage()const{for(uint32 i=0;i<3;++i)if(states[i]!=DONE)return i;return NoStage;}
    METHODS
    void read(std::string s){std::istringstream in(s);ReadSaveDataMore(in);}
};
int main(){int checks=0;
    for(uint32 map:{901u,902u}){
        for(uint32 entry=67999;entry<=68140;++entry){
            uint32 translated=EntryForMap(map,entry);
            if(entry>=68000&&entry<=68038)assert(BaseEntry(translated)==entry);
            else assert(translated==entry);++checks;}
        Raid fresh;fresh.map.id=map;assert(fresh.ArmySize()==(map==901?24u:18u));
        fresh.read("");assert(fresh.LivingDefenders()==fresh.ArmySize());++checks;
        for(std::string version:{"V4","V5","V6","V7"}){
            Raid r;r.map.id=map;
            r.read(version+" 1 18446744073709551615 255 11 22 33 44 55 66 1 1 2 0 1 3 4567 987654321 1");
            assert(r._assistanceUsed&&r._championsUsedMask==1&&r._restartAvailable);
            assert(r.LivingDefenders()==0&&r._garrisonDeadMask==r.GarrisonMask()&&r._defenderDeadMask==r.StairMask());
            assert(r._defenderHealth[5]==66);
            if(version!="V4")assert(r._bossLootMask==1&&r._supplyCharges==2&&r._supplyCoolingDown);
            if(version=="V6"||version=="V7")assert(r._medicalSupplyUses==3&&r._medicalSupplyOwner.raw==4567&&
                r._medicalSupplyReadyAt==987654321&&r._medicalSuppliesIssued);++checks;
            assert(r._defenderLost);
        }
        for(std::string version:{"V2","V3"}){
            Raid r;r.map.id=map;r.states[0]=DONE;
            r.read(version+" 1 0 0 0 10 20 30 40 50 60 70 80");
            assert(r._assistanceUsed&&r._championsUsedMask==3&&r._bossLootMask==1);++checks;
        }
        Raid completed;completed.map.id=map;completed.states.fill(DONE);
        completed.read("V6 0 0 0 1 2 3 4 5 6 0 1 99 0 1 99 42 123");
        assert(completed._bossLootMask==7&&completed._supplyCharges==4&&completed._medicalSupplyUses==5);
        assert(completed._assistanceUsed&&completed._events.values.at(EVENT_RESTORE_GARRISON)==1);++checks;
        Raid dead;dead.map.id=map;dead.read("V6 0 0 255 1 2 3 4 5 6 0 0 4 0 0 0 0 0");
        assert(dead.LivingDefenders()==(map==901?18u:12u)&&!dead._restartAvailable);++checks;
        Raid restored;restored.map.id=map;
        restored.read("V7 0 0 0 1 2 3 4 5 6 0 0 4 0 0 0 0 0 1");
        assert(restored.LivingDefenders()==restored.ArmySize()&&restored._defenderLost);++checks;
        Raid clean;clean.map.id=map;
        clean.read("V7 0 0 0 1 2 3 4 5 6 0 0 4 0 0 0 0 0 0");
        assert(!clean._defenderLost);++checks;
    }
    assert(IsSiegeMap(901)&&IsSiegeMap(902)&&!IsSiegeMap(939));++checks;
    std::cout<<"PASS "<<checks<<" map translation and production save compatibility cases\n";
}
'''.replace('HELPERS',helpers).replace('    METHODS',methods)
    folder=ROOT/'Verification/SaveNative';folder.mkdir(parents=True,exist_ok=True)
    (folder/'saves.cpp').write_text(fixture)
    (folder/'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.25)\nproject(DarkPortalSave LANGUAGES CXX)\n'
        'set(CMAKE_CXX_STANDARD 20)\nadd_executable(saves saves.cpp)\n')
    for label,args in [('configure',['cmake','-S',folder,'-B',folder/'build','-G','Visual Studio 18 2026']),
                       ('build',['cmake','--build',folder/'build','--config','Debug','--parallel','1','--','/nr:false']),
                       ('run',[folder/'build/Debug/saves.exe'])]:
        result=subprocess.run(list(map(str,args)),capture_output=True)
        (folder/(label+'.log')).write_bytes(result.stdout+result.stderr)
        assert result.returncode==0,(label,result.stdout[-2500:],result.stderr[-1000:])
    print(result.stdout.decode().strip(),flush=True)


def main():
    lint();sql();contracts();native()
    common.save(ROOT/'Verification.json',dict(passed=True,source_hashes={str(p):common.digest(REPO/p)
        for p in package.owned_sources()},in_game_verified=False))
    print('Static, isolated database, asset and native save checks passed',flush=True)


if __name__=='__main__':main()
