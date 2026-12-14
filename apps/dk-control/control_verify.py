"""Data, real SQL, native binary boundary and production callback regression checks."""
from pathlib import Path
import json
import math
import re
import struct
import subprocess
import sys
import control_data as task
from verify_database import connect
from control_build import CLIENT_SOURCE, module

CMAKE=Path(r"C:\Program Files\CMake\bin\cmake.exe")
CPP=CLIENT_SOURCE/"scripts/wxl-character-animation-lab/src/CharacterAnimationLab.cpp"


def statements():
    return [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "",task.MIGRATION.read_text()).split(";") if s.strip()]


def data():
    plan=task.load(task.ROOT/"Plan.json");rows=task.load(task.ROOT/"Owned_Rows.json")
    spells={r["ID"]:r for r in rows["Spell"]}
    assert [(spells[i]["RecoveryTime"],spells[i]["RangeIndex"] ) for i in (task.GRASP,task.HOOK)]==[(45000,4),(30000,35)]
    assert spells[task.GRASP]["ImplicitTargetA[0]"]==25
    assert spells[task.HOOK]["Effect[0]"]==96 and spells[task.HOOK]["ImplicitTargetA[0]"]==6
    assert spells[task.STUN]["DurationIndex"]==36 and spells[task.STUN]["Mechanic"]==12
    assert spells[task.STUN]["EffectAura[0]"]==12 and spells[task.STUN]["EffectMechanic[0]"]==12
    assert not spells[task.HOOK]["Mechanic"]
    assert spells[task.PULL]["ImplicitTargetB[0]"]==87
    assert all(spells[task.PULL][f"Effect[{i}]"]==0 for i in (1,2))
    wraith=spells[task.WRAITH]
    assert wraith["RecoveryTime"]==45000 and "charges" not in wraith["Description_Lang[0]"]
    before=task.load(task.ROOT/"Revision_Baseline.json")["Spell"][str(task.WRAITH)]
    assert {k for k in wraith if before[k]!=wraith[k]}=={"RecoveryTime","Description_Lang[0]","AuraDescription_Lang[0]"}
    kits={r["ID"]:r for r in rows["SpellVisualKit"]}
    assert kits[task.WRAITH+1]["AnimID"]==193
    assert kits[task.WRAITH+2]["SoundID"]==task.WRAITH and kits[task.WRAITH+2]["AnimID"]==-1
    assert all(kits[task.WRAITH+2][k]==0 for k in ("HeadEffect","ChestEffect","BaseEffect","WorldEffect"))
    assert rows["SoundEntries"][0]["Volumefloat"]==0.25
    for row in plan["tables"]:
        raw=Path(row["path"]).read_bytes();assert task.sha(raw)==row["sha256"]
        table=task.DBC(row["table"],raw)
        assert all(table.rows[r["ID"]]==r for r in rows[row["table"]])
    asset=plan["assets"][0];sound=Path(asset["path"]).read_bytes()
    assert task.sha(sound)==asset["sha256"]==task.sha(task.SOUND_SOURCE.read_bytes())
    vorbis=sound.index(b"\x01vorbis");channels=sound[vorbis+11];rate=struct.unpack_from("<I",sound,vorbis+12)[0]
    page=sound.rfind(b"OggS");samples=struct.unpack_from("<Q",sound,page+6)[0]
    assert rate in (22050,44100,48000) and channels in (1,2)
    return dict(passed=True,dbc_candidates=len(plan["tables"]),sound_seconds=samples/rate,sample_rate=rate,
                sound_channels=channels,supplied_audio_exact=True,ordinary_single_wraith_cooldown_ms=45000)


def sql():
    tables=("spell_dbc","spell_script_names","playercreateinfo_spell_custom","spell_charge_cooldowns")
    with connect() as connection,connection.cursor() as cursor:
        for name in tables:
            cursor.execute(f"CREATE TEMPORARY TABLE `_dkctrl_{name}` LIKE `{name}`")
            cursor.execute(f"INSERT INTO `_dkctrl_{name}` SELECT * FROM `{name}`")
        before={}
        for name in tables:
            cursor.execute(f"SELECT * FROM `_dkctrl_{name}`");before[name]=cursor.fetchall()
        previous=None
        for _ in range(2):
            for statement in statements():
                for name in tables:statement=statement.replace('`'+name+'`','`_dkctrl_'+name+'`')
                if statement not in ("START TRANSACTION","COMMIT"):cursor.execute(statement)
            after={}
            for name in tables:
                cursor.execute(f"SELECT * FROM `_dkctrl_{name}`");after[name]=sorted(cursor.fetchall(),key=repr)
            if previous is not None:assert previous==after
            previous=after
        owned={task.GRASP,task.PULL,task.TENDRIL,task.HOOK,task.STUN,task.WRAITH}
        for name in tables:
            key={"spell_dbc":"ID","spell_script_names":"spell_id","playercreateinfo_spell_custom":"Spell","spell_charge_cooldowns":"spell"}[name]
            assert [r for r in sorted(before[name],key=repr) if r[key] not in owned]==[r for r in after[name] if r[key] not in owned]
        assert not any(r['spell']==task.WRAITH for r in after['spell_charge_cooldowns'])
        for spell in (task.GRASP,task.HOOK):
            assert [(r['racemask'],r['classmask']) for r in after['playercreateinfo_spell_custom'] if r['Spell']==spell]==[(0,32)]
        cursor.execute("SHOW COLUMNS FROM spell_dbc");columns=[r['Field'] for r in cursor.fetchall()]
        plan=task.load(task.ROOT/'Plan.json');row=next(r for r in plan['tables'] if r['table']=='Spell')
        table=task.DBC('Spell',Path(row['path']).read_bytes())
        for expected in task.load(task.ROOT/'Owned_Rows.json')['Spell']:
            actual=next(r for r in after['spell_dbc'] if r['ID']==expected['ID'])
            for col,field in zip(columns,table.fields):
                value=expected[field[0]]
                assert math.isclose(float(actual[col]),value,rel_tol=1e-6,abs_tol=1e-6) if isinstance(value,(int,float)) else actual[col]==value
        connection.rollback()
    return dict(passed=True,actual_migration_runs=2,all_unrelated_rows_preserved=True,live_modified=False)


def extract(source,signature):
    start=source.index(signature);brace=source.index('{',start);end=brace+1;depth=1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end].replace(' override','')


def compile_fixture(name,fixture):
    out=task.ROOT/'Verification'/name;out.mkdir(parents=True,exist_ok=True)
    (out/'fixture.cpp').write_text(fixture,encoding='utf-8')
    (out/'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.25)\nproject(ControlFixture LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\nadd_executable(fixture fixture.cpp)\n')
    for stage,cmd in (("configure",[CMAKE,'-S',out,'-B',out/'build','-G','Visual Studio 18 2026']),
        ('build',[CMAKE,'--build',out/'build','--config','Debug','--parallel','1']),('run',[out/'build/Debug/fixture.exe'])):
        result=subprocess.run(list(map(str,cmd)),capture_output=True,text=True)
        (out/(stage+'.log')).write_text(result.stdout+result.stderr,encoding='utf-8')
        assert result.returncode==0,(name,stage,result.stdout[-1500:],result.stderr[-1500:])
    return result.stdout.strip()


def client():
    source=CPP.read_text()
    signatures=('bool IsLocalWraithChannel(', 'int __fastcall CheckAttackAfterWraith(',
                'bool IsHoverRequest(', 'bool ApplyHoverSequence(')
    functions='\n'.join(extract(source,s) for s in signatures).replace('__try','try').replace('__except (EXCEPTION_EXECUTE_HANDLER)','catch (...)')
    fixture=Path(__file__).with_name('client_fixture.cpp.in').read_text().replace('@FUNCTIONS@',functions)
    result=compile_fixture('Client',fixture)
    assert 'ApplyWraithShoulderPose' not in source and 'kShoulderedWeaponAnimationId' not in source
    sys.path.insert(0,r'G:\WoW Stuff\Tools-master\SpellVisualAuthoring\vendor')
    import pefile
    raw=(task.CLIENTS['chromiecraft']/'Wow.exe').read_bytes();pe=pefile.PE(data=raw)
    for array,address in (('attackBytes',0x72BDB0),('cancelBytes',0x809A80)):
        block=re.search(array+r'\[\] = \{(.*?)\};',source,re.S)[1]
        expected=bytes(int(v,16) for v in re.findall(r'0x([0-9A-F]{2})',block))
        offset=pe.get_offset_from_rva(address-0x400000)
        assert raw[offset:offset+len(expected)]==expected,(array,raw[offset:offset+len(expected)].hex())
    return dict(passed=True,result=result,source_sha256=task.sha(CPP.read_bytes()),
                client_sha256=task.sha(raw),native_signatures_verified=True,gameplay_verified=False)


def server():
    script=task.REPO/'src/server/scripts/Custom/dk_control.cpp'
    header=task.REPO/'src/server/scripts/Spells/DeathGripTarget.h'
    source=script.read_text()
    fixture=Path(__file__).with_name('server_fixture.cpp.in').read_text()
    fixture=fixture.replace('@BOSS@',extract(header.read_text(),'inline bool IsBossImmune('))
    fixture=fixture.replace('@FUNCTIONS@','\n'.join(extract(source,s) for s in ('SpellCastResult CheckControlCaster(', 'bool CanGrasp(')))
    fixture=fixture.replace('@GRASP@','\n'.join(extract(source,s) for s in ('SpellCastResult CheckCast()', 'void Pull(')))
    hook=source[source.index('class spell_dk_gravehook'):]
    fixture=fixture.replace('@HOOK@','\n'.join(extract(hook,s) for s in ('SpellCastResult CheckCast()', 'void StunOnHit(')))
    result=compile_fixture('Server',fixture)
    spell_h=task.REPO/'src/server/game/Spells/Spell.h'
    spell_cpp=task.REPO/'src/server/game/Spells/Spell.cpp'
    effect=task.REPO/'src/server/game/Spells/SpellEffects.cpp'
    path=task.REPO/'src/server/game/Movement/MovementGenerators/PathGenerator.cpp'
    fixture=Path(__file__).with_name('charge_fixture.cpp.in').read_text()
    fixture=fixture.replace('@SETTINGS@','\n'.join(extract(spell_h.read_text(),s) for s in
        ('void SetChargeStopDistance(', 'float GetChargeStopDistance(')))
    fixture=fixture.replace('@CHARGE@',extract(effect.read_text(),'void Spell::EffectCharge('))
    fixture=fixture.replace('@SHORTEN@',extract(path.read_text(),'void PathGenerator::ShortenPathUntilDist('))
    charge=compile_fixture('Charge',fixture)
    core=spell_cpp.read_text()
    assert 'float objSize = GetChargeStopDistance(target);' in core
    assert 'G3D::Vector3(destX, destY, destZ), objSize);' in core
    return dict(passed=True,result=result,charge_result=charge,source_sha256=task.sha(script.read_bytes()),
        header_sha256=task.sha(header.read_bytes()),core_sha256={str(p):task.sha(p.read_bytes()) for p in
        (spell_h,spell_cpp,effect,path)},gameplay_verified=False)


if __name__=='__main__':
    mode=sys.argv[1]
    result=dict(data=data(),sql=sql()) if mode=='data' else client() if mode=='client' else server()
    task.save(task.ROOT/'Verification'/(mode+'.json'),result);print(json.dumps(result))
