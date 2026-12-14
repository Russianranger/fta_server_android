"""Exercise extracted production callbacks, DBC contracts and an isolated dual-spec SQL fixture."""
from pathlib import Path
import importlib.util
import json
import re
import subprocess
import sys

import prepare as data


def definition(source, signature):
    start = source.index(signature)
    opening = source.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


SUPPORT = r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <list>
#include <utility>
#include <vector>
using uint8 = std::uint8_t;
using uint32 = std::uint32_t;
using int32 = std::int32_t;
using SpellEffIndex = uint8;
constexpr uint32 SPELL_SCHOOL_MASK_NATURE=8, SPELL_AURA_PERIODIC_DAMAGE=3, SPELLFAMILY_SHAMAN=11;
constexpr uint32 BOT_SPEC_SHAMAN_ELEMENTAL=1, BOT_ROLE_DPS=1, EARTHQUAKE_1=883258, FIRE_NOVA_1=1535;
constexpr uint32 SPELL_ATTR4_ALLOW_CAST_WHILE_CASTING=0x80, TRIGGERED_IGNORE_GCD=1;
enum SpellCastResult {SPELL_CAST_OK, SPELL_FAILED_NO_VALID_TARGETS};
struct AuraEffect {};
struct WorldObject { virtual ~WorldObject() = default; };
struct Unit : WorldObject
{
    uint32 guid=1, flameShockCaster=0, phase=1, checkedSchool=0;
    int32 power=0;
    bool alive=true, hostile=true, controlled=false;
    float x=0;
    std::vector<std::pair<Unit*, uint32>> casts;
    std::vector<uint32> removed;
    uint32 GetGUID() const {return guid;}
    bool IsAlive() const {return alive;}
    bool IsValidAttackTarget(Unit* target) const {return target != this && target->hostile;}
    int32 SpellBaseDamageBonusDone(uint32 school) {checkedSchool=school;return power;}
    AuraEffect const* GetAuraEffect(uint32 type,uint32 family,uint32 a,uint32 b,uint32 c,uint32 owner) const
    {
        static AuraEffect aura;
        assert(type==3 && family==11 && a==0x10000000 && b==0 && c==0);
        return flameShockCaster==owner ? &aura : nullptr;
    }
    void CastSpell(Unit* target,uint32 spell,bool triggered) {assert(triggered);casts.emplace_back(target,spell);}
    void RemoveDynObject(uint32 spell) {removed.push_back(spell);}
};
std::list<Unit*> grid;
namespace Acore
{
struct AnyAoETargetUnitInObjectRangeCheck
{
    Unit* caster; float radius;
    AnyAoETargetUnitInObjectRangeCheck(Unit* a,Unit*,float r):caster(a),radius(r){}
    bool operator()(Unit* u) const
    {return u->alive && u->hostile && u->phase==caster->phase && std::abs(u->x-caster->x)<=radius;}
};
template<class Check> struct UnitListSearcher
{
    std::list<Unit*>& values; Check& check;
    UnitListSearcher(Unit*,std::list<Unit*>& v,Check& c):values(v),check(c){}
};
}
namespace Cell
{
template<class Check> void VisitObjects(Unit*,Acore::UnitListSearcher<Check>& searcher,float)
{for(Unit* u:grid)if(searcher.check(u))searcher.values.push_back(u);}
}
bool successfulRoll=false;
uint32 lastChance=0;
bool roll_chance_i(uint32 chance) {lastChance=chance;return successfulRoll;}
struct SpellInfo
{
    uint8 rank=1;
    uint32 attrs=0,StartRecoveryCategory=0,StartRecoveryTime=0;
    uint8 GetRank() const {return rank;}
    bool HasAttribute(uint32 a) const {return attrs&a;}
};
struct SpellManager
{
    uint32 GetSpellWithRank(uint32 first,uint8 rank) const {return first+rank-1;}
} manager;
SpellManager* sSpellMgr=&manager;
'''

TESTS = r'''
int main()
{
    Unit caster, source, neighbor, foreign, dead, otherPhase;
    caster.guid=10; source.guid=20; neighbor.guid=21; foreign.guid=22; dead.guid=23; otherPhase.guid=24;
    source.flameShockCaster=10; neighbor.flameShockCaster=10; foreign.flameShockCaster=99;
    dead.flameShockCaster=10;dead.alive=false;otherPhase.flameShockCaster=10;otherPhase.phase=2;
    grid={&source,&neighbor,&foreign,&dead,&otherPhase};
    Nova nova; nova.caster=&caster;
    assert(nova.CheckFlameShock()==SPELL_CAST_OK);
    nova.info.rank=9; nova.HandleDummy(0);
    assert(caster.casts.size()==2);
    assert(caster.casts[0]==std::make_pair(&source,979518u));
    assert(caster.casts[1]==std::make_pair(&neighbor,979518u));
    source.flameShockCaster=99;neighbor.flameShockCaster=99;
    assert(nova.CheckFlameShock()==SPELL_FAILED_NO_VALID_TARGETS);
    source.flameShockCaster=10; neighbor.flameShockCaster=10;
    std::array<Unit,7> victims;
    Burst burst;burst.source=&source;
    std::list<WorldObject*> selected{&source};
    for(auto& u:victims)selected.push_back(&u);
    burst.ExcludeSource(selected);
    assert(selected.size()==7 && std::find(selected.begin(),selected.end(),&source)==selected.end());
    selected.resize(6);assert(selected.size()==6);
    selected={&source};burst.ExcludeSource(selected);assert(selected.empty());
    selected={&neighbor,&source};burst.ExcludeSource(selected);assert(selected.front()==&neighbor);
    burst.source=nullptr;burst.ExcludeSource(selected);assert(selected.empty());
    Earthquake quake;quake.caster=&caster;quake.target=&source;
    for(int32 sp:{0,100,600,1200,2000,4000,-500})
    {
        caster.power=sp;bool recalc=true;int32 amount=130;
        quake.CalculateDamage(nullptr,amount,recalc);
        assert(std::abs(amount-(130+std::max(0,sp)*0.06))<1.01 && !recalc);
        assert(caster.checkedSchool==SPELL_SCHOOL_MASK_NATURE);
    }
    caster.casts.clear();successfulRoll=false;quake.KnockDown(nullptr);
    assert(caster.casts.empty() && lastChance==10);
    successfulRoll=true;quake.KnockDown(nullptr);
    assert(caster.casts.size()==1 && caster.casts[0].second==979503);
    assert(caster.casts[0].first==&source); // The damage victim is the knockdown victim.
    quake.target=&caster;quake.KnockDown(nullptr);assert(caster.casts.size()==1);
    quake.target=&source;source.hostile=false;quake.KnockDown(nullptr);assert(caster.casts.size()==1);
    source.hostile=true;
    source.alive=false;quake.KnockDown(nullptr);assert(caster.casts.size()==1);source.alive=true;
    quake.ReplaceArea();assert((caster.removed==std::vector<uint32>{883258,883259,883260,883261,883262}));
    Bot bot;bot.me=&caster;
    source.x=40; for(auto& u:victims){u.x=42;u.hostile=true;}
    grid={&source,&victims[0],&victims[1],&victims[2]};
    assert(!bot.TryCastEarthquake(&source,1,40));
    grid.push_back(&victims[3]);assert(bot.TryCastEarthquake(&source,1,40));
    victims[0].controlled=true;assert(!bot.TryCastEarthquake(&source,1,40));victims[0].controlled=false;
    bot.reserve=true;assert(!bot.TryCastEarthquake(&source,1,40));bot.reserve=false;
    bot.spec=2;assert(!bot.TryCastEarthquake(&source,1,40));bot.spec=1;
    assert(!bot.TryCastEarthquake(&source,1,41));
    bot.casts=0;bot.gcd=true;bot.casting=true;bot.CheckFireNova(1);
    assert(bot.casts==1); // Nova bypasses the ongoing cast and GCD, but still checks its own cooldown.
    bot.cooldown=true;bot.CheckFireNova(1);assert(bot.casts==1);bot.cooldown=false;
    victims[0].controlled=true;bot.CheckFireNova(1);assert(bot.casts==1);victims[0].controlled=false;
    grid={&source};bot.CheckFireNova(1);assert(bot.casts==1); // No empty burst.
    source.flameShockCaster=99;grid.push_back(&victims[0]);bot.CheckFireNova(1);assert(bot.casts==1);
    CastGuard guard; guard.casting=true;guard.GC_Timer=1000;guard.lastdiff=1;
    guard.info.attrs=SPELL_ATTR4_ALLOW_CAST_WHILE_CASTING;
    assert(guard.allowed(0));
    guard.info.attrs=0;assert(!guard.allowed(0));
    guard.casting=false;guard.info.StartRecoveryCategory=133;guard.info.StartRecoveryTime=1500;
    assert(!guard.allowed(0));assert(guard.allowed(TRIGGERED_IGNORE_GCD));
    std::cout<<"PASS: extracted Earthquake, Fire Nova, NPCBot pack selection and casting guards\n";
}
'''


def native_fixture():
    spell_path = data.REPO / 'src/server/scripts/Spells/spell_shaman.cpp'
    bot_path = data.REPO / 'src/server/game/AI/NpcBots/bot_shaman_ai.cpp'
    core_path = data.REPO / 'src/server/game/AI/NpcBots/bot_ai.cpp'
    spell, bot, core = (p.read_text(encoding='utf-8') for p in [spell_path, bot_path, core_path])
    enum = spell[spell.index('enum ShamanSpells'):spell.index('};',spell.index('enum ShamanSpells'))+2]
    code = SUPPORT + '\n' + enum + '\n' + definition(spell, 'static void CollectFireNovaSources(')
    code += '\n' + definition(spell, 'int32 CalculateEarthquakeSpellPowerBonus(')
    code += '\nstruct Nova { Unit* caster; SpellInfo info; Unit* GetCaster(){return caster;} '
    code += 'SpellInfo* GetSpellInfo(){return &info;}\n'
    code += definition(spell, 'SpellCastResult CheckFlameShock()') + '\n'
    start = spell.index('class spell_sha_fire_nova :')
    code += definition(spell[start:], 'void HandleDummy(') + '\n};\n'
    code += 'struct Burst { Unit* source;Unit* GetExplTargetUnit(){return source;}\n'
    code += definition(spell, 'void ExcludeSource(') + '\n};\n'
    code += 'struct Earthquake { Unit* caster;Unit* target;Unit* GetCaster(){return caster;} '
    code += 'Unit* GetTarget(){return target;}\n'
    for constant in ['KNOCKDOWN_CHANCE']:
        code += re.search(r'static constexpr [^;]+ ' + constant + r' = [^;]+;',spell)[0] + '\n'
    for signature in ['void CalculateDamage(', 'void KnockDown(', 'void ReplaceArea()']:
        code += definition(spell,signature) + '\n'
    code += '};\n'
    code += r'''
struct Bot
{
    Unit* me;uint32 spec=1;bool reserve=false,cooldown=false,gcd=false,casting=false;uint32 casts=0;
    uint32 GetSpec() const{return spec;}
    bool ShouldReserveManaForHealing() const{return reserve;}
    bool IsSpellReady(uint32,uint32,bool checkGcd=true) const{return !cooldown&&!(checkGcd&&gcd);}
    float CalcSpellMaxRange(uint32) const{return 40;}
    uint32 GetSpell(uint32 first) const{return first;}
    bool CCed(Unit* u) const{return u->controlled;}
    bool doCast(Unit*,uint32){++casts;return true;}
    bool HasRole(uint32) const{return true;}
    uint32 Rand() const{return 0;}
    bool TargetHasMyFlameShock(Unit* u) const{return u->flameShockCaster==me->guid;}
    void GetNearbyTargetsList(std::list<Unit*>& values,float,uint32) const{values=grid;}
    void CollectShamanAreaTargets(Unit* source,float radius,std::list<Unit*>& values) const
    {
        for(Unit* u:grid)if(u!=source && u!=me && u->alive && u->hostile && std::abs(u->x-source->x)<=radius)
            values.push_back(u);
    }
'''
    for signature in ['bool TryCastEarthquake(', 'bool HasFireNovaSplash(', 'void CheckFireNova(']:
        code += definition(bot,signature) + '\n'
    code += '};\nstruct CastGuard {bool casting=false;uint32 GC_Timer=0,lastdiff=0;SpellInfo info;'
    code += 'SpellInfo* m_botSpellInfo=&info;bool IsCasting(){return casting;}bool allowed(uint32 flags){\n'
    start = core.index('    if (IsCasting() && !m_botSpellInfo->HasAttribute(SPELL_ATTR4_ALLOW_CAST_WHILE_CASTING))')
    end = core.index('    if (!(flags & TRIGGERED_IGNORE_SPELL_AND_CATEGORY_CD)',start)
    code += core[start:end] + 'return true;} };\n' + TESTS
    out = data.PACKAGE / 'Verification/Native'
    out.mkdir(parents=True, exist_ok=True)
    (out/'fixture.cpp').write_text(code,encoding='utf-8',newline='\n')
    (out/'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.25)\nproject(ShamanAreaFixture LANGUAGES CXX)\n'
        'set(CMAKE_CXX_STANDARD 20)\nadd_executable(shaman-area fixture.cpp)\n',encoding='utf-8')
    cmake = r'C:\Program Files\Microsoft Visual Studio\18\Insiders\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'
    logs=[]
    for command in [[cmake,'-S',str(out),'-B',str(out/'build'),'-G','Visual Studio 18 2026'],
                    [cmake,'--build',str(out/'build'),'--config','Debug','--parallel','1'],
                    [str(out/'build/Debug/shaman-area.exe')]]:
        r=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',errors='replace')
        logs.append(r.stdout+r.stderr)
        (out/'test.log').write_text('\n'.join(logs),encoding='utf-8')
        if r.returncode:
            print(logs[-1]);r.check_returncode()
    return {'passed':True,'result':logs[-1].strip(),'sources':{str(p):data.sha(p.read_bytes())
            for p in [spell_path,bot_path,core_path]}}


def dbc_contract(manifest):
    row=next(r for r in manifest['rows'] if r['side']=='server' and r['table']=='Spell')
    s=data.DBC('Spell',Path(row['path']).read_bytes())
    for i,level,damage in zip(data.EARTHQUAKES,data.LEVELS,data.DAMAGE):
        r=s.rows[i]
        assert r['SpellLevel']==level and r['EffectBasePoints[0]']+1==damage
        assert (r['Effect[0]'],r['EffectAura[0]'],r['EffectAuraPeriod[0]'])==(27,3,1000)
        assert (r['CastingTimeIndex'],r['DurationIndex'],r['RecoveryTime'],r['EffectRadiusIndex[0]'])==(5,1,10000,14)
        assert r['SpellVisualID[0]']==983258 and r['Field227']==0 and r['SchoolMask']==1
    for parent,helper in zip(data.NOVAS,data.BURSTS):
        p,h=s.rows[parent],s.rows[helper]
        assert p['RecoveryTime']==15000 and p['CategoryRecoveryTime']==0
        assert p['StartRecoveryTime']==0 and p['StartRecoveryCategory']==0 and p['AttributesExD']&0x80
        assert (h['ImplicitTargetA[0]'],h['ImplicitTargetB[0]'],h['MaxTargets'],h['EffectRadiusIndex[0]'])==(53,16,6,13)
        assert p['SpellClassMask[0]'] & 0x8000000
    glyph=s.rows[55450]
    assert glyph['EffectBasePoints[0]']+1==-3000 and glyph['EffectSpellClassMaskA[0]']&0x8000000
    core=(data.REPO/'src/server/game/Spells/Spell.cpp').read_text(encoding='utf-8')
    area=definition(core,'void Spell::SelectImplicitAreaTargets(')
    assert area.index('CallScriptObjectAreaTargetSelectHandlers')<area.index('RandomResize')
    assert 'TRIGGERED_IGNORE_CAST_IN_PROGRESS | TRIGGERED_CAST_DIRECTLY' in core
    checks=[]
    for r in manifest['rows']:
        d=data.DBC(r['table'],Path(r['path']).read_bytes())
        assert data.sha(Path(r['path']).read_bytes())==r['sha256']
        if r['table']=='Talent':
            assert (d.rows[2053]['TierID'],d.rows[2053]['ColumnIndex'],d.rows[2053]['SpellRank[0]'])==(10,1,883258)
        checks.append({'root':r['root'],'table':r['table'],'preservation':r['proof']['unrelated_records_byte_exact']})
    return {'passed':True,'copies':checks,'fire_nova_cooldowns_ms':{'base':15000,'glyph':12000,'talent':11000,'both':8000}}


def reset_fixture():
    sql=data.CHAR_SQL.read_text(encoding='utf-8')
    for old in ['character_talent','character_spell','characters']:
        sql=sql.replace('`'+old+'`','`codex_shaman_'+old+'`')
    fixture='''CREATE TEMPORARY TABLE `codex_shaman_characters` (`guid` INT, `class` INT, `at_login` INT,
        `talentGroupsCount` INT, `activeTalentGroup` INT, `extraBonusTalentCount` INT);
CREATE TEMPORARY TABLE `codex_shaman_character_talent` (`guid` INT, `spell` INT, `specMask` INT);
CREATE TEMPORARY TABLE `codex_shaman_character_spell` (`guid` INT, `spell` INT, `specMask` INT);
INSERT INTO `codex_shaman_characters` VALUES (1,7,64,2,1,4),(2,7,0,1,0,0),(3,1,32,2,0,8);
INSERT INTO `codex_shaman_character_talent` VALUES (1,51490,1),(1,16039,2),(2,16166,1),(3,51490,1);
INSERT INTO `codex_shaman_character_spell` VALUES (1,51490,1),(1,674,2),(1,883262,2),(1,403,3),(1,55448,3),
    (2,16166,1),(2,324,1),(3,51490,1);
'''
    assertions='''SELECT 'talents_shaman', COUNT(*) FROM `codex_shaman_character_talent` WHERE `guid` IN (1,2);
SELECT 'talents_other', COUNT(*) FROM `codex_shaman_character_talent` WHERE `guid`=3;
SELECT 'spells_shaman_preserved', COUNT(*) FROM `codex_shaman_character_spell` WHERE `guid` IN (1,2);
SELECT 'spells_other', COUNT(*) FROM `codex_shaman_character_spell` WHERE `guid`=3;
SELECT 'metadata', COUNT(*) FROM `codex_shaman_characters` WHERE (`guid`=1 AND `at_login`=68 AND
    `talentGroupsCount`=2 AND `activeTalentGroup`=1 AND `extraBonusTalentCount`=4) OR
    (`guid`=2 AND `at_login`=4) OR (`guid`=3 AND `at_login`=32 AND `extraBonusTalentCount`=8);
'''
    output=data.query(fixture+sql+sql+assertions,xml=False)
    actual={line.split('\t')[0]:int(line.split('\t')[1]) for line in output.splitlines()
            if '\t' in line and line.split('\t')[1].isdigit()}
    expected={'talents_shaman':0,'talents_other':1,'spells_shaman_preserved':3,'spells_other':1,'metadata':3}
    assert actual==expected,(actual,expected)
    return {'passed':True,'isolated_temporary_tables':True,'idempotent':True,'counts':actual}


def balance():
    rows=[]
    for level,base,sp in zip(data.LEVELS,data.DAMAGE,(200,400,800,1200,2000)):
        tick=base+sp*data.COEFFICIENT
        rows.append({'level':level,'spell_power':sp,'per_tick_before_armor':tick,
            'ten_seconds_one_target_before_armor':tick*10,'five_targets_before_armor':tick*50,
            'five_targets_with_30_percent_armor_reduction':tick*50*.7})
    return {'assumptions':'Ten ticks, stationary enemies. Armor and gear change the crossover; bots require five targets.',
            'rows':rows}


if __name__=='__main__':
    manifest=json.loads((data.PACKAGE/'Prepared.json').read_text(encoding='utf-8'))
    result={'dbc':dbc_contract(manifest),'talent_reset':reset_fixture(),'native':native_fixture(),
            'balance':balance(),'in_game_verified':False}
    data.save(data.PACKAGE/'Verification/Receipt.json',result)
    print(json.dumps(result))
