"""Regression checks for the shipped Shaman targeting, tooltip and cooldown failures."""
from pathlib import Path
import importlib.util
import json
import re
import subprocess
import sys
import corrections as task
from build_corrections import CMAKE


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def native(name, code):
    out = task.ROOT / 'Verification' / name
    out.mkdir(parents=True, exist_ok=True)
    (out / 'fixture.cpp').write_text(code, encoding='utf-8', newline='\n')
    (out / 'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.25)\n'
        'project(ShamanRegression LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\n'
        'add_executable(fixture fixture.cpp)\n', encoding='utf-8')
    logs = []
    for command in ([CMAKE, '-S', str(out), '-B', str(out / 'build'), '-G', 'Visual Studio 18 2026'],
                    [CMAKE, '--build', str(out / 'build'), '--config', 'Debug', '--parallel', '1'],
                    [str(out / 'build/Debug/fixture.exe')]):
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
        logs.append(result.stdout + result.stderr)
        (out / 'Test.log').write_text('\n'.join(logs), encoding='utf-8')
        assert result.returncode == 0, name + ': ' + logs[-1][-5000:]
    return dict(passed=True, result=logs[-1].strip(), fixture_sha256=task.data.sha(code.encode()))


COOLDOWN_SUPPORT = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <ctime>
#include <iostream>
#include <map>
#include <set>
using uint8=uint8_t;using uint16=uint16_t;using uint32=uint32_t;using int32=int32_t;
constexpr uint32 SPELL_ATTR4_ALLOW_CAST_WHILE_CASTING=128, SPELL_ATTR6_NO_CATEGORY_COOLDOWN_MODS=256;
constexpr uint32 SPELL_ATTR0_CU_FORCE_SEND_CATEGORY_COOLDOWNS=512,TRIGGERED_IGNORE_EFFECTS=1;
constexpr uint32 SPELLMOD_COOLDOWN=11,SPELL_AURA_MOD_COOLDOWN=0,RANGED_ATTACK=0,DAY=86400,IN_MILLISECONDS=1000;
constexpr uint32 SPELL_COOLDOWN_FLAG_NONE=0,CAST_FLAG_UNKNOWN_9=512,CAST_FLAG_PENDING=32;
constexpr time_t infinityCooldownDelay=30*DAY;
struct SpellCastTimesEntry { int32 CastTime=0; };
struct SpellInfo {
 uint32 Id=1535,RecoveryTime=0,CategoryRecoveryTime=15000,category=35,SpellFamilyName=11,attrs=128;
 uint32 SpellVisual[2]={};float Speed=0;SpellCastTimesEntry* CastTimeEntry=nullptr;
 bool HasAttribute(uint32 mask)const{return attrs&mask;}bool IsChanneled()const{return false;}
 bool IsAutoRepeatRangedSpell()const{return false;}bool IsCooldownStartedOnEvent()const{return false;}
 uint32 GetCategory()const{return category;}
 SpellInfo const* GetFirstRankSpell()const{return this;}
};
struct Trigger {SpellInfo* spellInfo=nullptr;operator bool()const{return spellInfo!=nullptr;}};
struct Spell {
 SpellInfo* m_spellInfo;Trigger m_triggeredByAuraSpell;uint32 m_cast_count=0;
 bool triggered=true,ignoreCooldown=false,ignoreEffects=false;
 bool HasTriggeredCastFlag(uint32)const{return ignoreEffects;}bool IsTriggered()const{return triggered;}
 bool IsIgnoringCooldowns()const{return ignoreCooldown;}bool IsNeedSendToClient(bool go)const;
 uint32 CastFlags()const;
};
struct ItemSpell {uint32 SpellId=0,SpellCategory=0;int32 SpellCooldown=0,SpellCategoryCooldown=0;};
struct ItemTemplate {ItemSpell Spells[1];};constexpr uint8 MAX_ITEM_SPELLS=1;
struct ObjectManager {ItemTemplate const* GetItemTemplate(uint32)const{return nullptr;}} objects;
auto* sObjectMgr=&objects;
struct SpellChargeDefinition {uint32 SpellId=0,RecoveryTime=0,Category=0;uint8 MaxCharges=0;};
struct SpellManager {
 std::map<uint32,SpellInfo> spells;
 SpellChargeDefinition const* GetSpellChargeDefinition(uint32)const{return nullptr;}
 SpellInfo const* GetSpellInfo(uint32 id)const{return &spells.at(id);}
 uint32 GetNextSpellInChain(uint32)const{return 0;}
} manager;
auto* sSpellMgr=&manager;
using SpellCategorySet=std::set<std::pair<uint32,uint32>>;
using SpellCategoryStore=std::map<uint32,SpellCategorySet>;
SpellCategoryStore sSpellsByCategoryStore;
using PacketCooldowns=std::map<uint32,time_t>;
struct WorldPacket {uint32 flags=99;PacketCooldowns values;};
struct ChargeState {explicit ChargeState(uint8){}void Consume(uint32,uint32){}};
struct Player {
 int32 reduction=0;PacketCooldowns stored,sent;uint32 packets=0,flags=99;
 std::map<uint32,ChargeState> m_spellCharges;std::set<uint32> m_spellChargeStatePending,m_spellChargeCooldownPending;
 bool HasAura(uint32)const{return false;}bool HasSpell(uint32)const{return true;}
 uint32 GetAttackTime(uint32)const{return 2000;}uint32 GetSpellChargeTime()const{return 0;}
 int32 GetTotalAuraModifier(uint32)const{return 0;}
 void ApplySpellMod(uint32,uint32,int32& value,Spell*){value-=reduction;}
 void _AddSpellCooldown(uint32 id,uint16,uint32,time_t value,bool=true,bool=false){stored[id]=value;}
 void BuildCooldownPacket(WorldPacket& p,uint32 f,uint32 id,time_t value){p.flags=f;p.values[id]=value;}
 void BuildCooldownPacket(WorldPacket& p,uint32 f,PacketCooldowns const& values){p.flags=f;p.values=values;}
 void SendDirectMessage(WorldPacket* p){flags=p->flags;sent.insert(p->values.begin(),p->values.end());++packets;}
 void AddSpellAndCategoryCooldowns(SpellInfo const*,uint32,Spell*,bool=false);
};
'''


def cooldown_fixture(definition):
    core = (task.data.REPO / 'src/server/game/Spells/Spell.cpp').read_text(encoding='utf-8')
    player = (task.data.REPO / 'src/server/game/Entities/Player/Player.cpp').read_text(encoding='utf-8')
    code = COOLDOWN_SUPPORT + definition(core, 'bool Spell::IsNeedSendToClient(')
    start = core.index('    uint32 castFlags = CAST_FLAG_UNKNOWN_9;', core.index('void Spell::SendSpellGo()'))
    end = core.index('    if (m_spellInfo->HasAttribute(SPELL_ATTR0_USES_RANGED_SLOT)', start)
    code += '\nuint32 Spell::CastFlags()const{\n' + core[start:end] + '\nreturn castFlags;}\n'
    code += definition(player, 'void Player::AddSpellAndCategoryCooldowns(')
    code += r'''
int main(){
 SpellInfo info;Spell cast{&info};
 // This previously returned false for a visual-free Fire Nova cast alongside another spell.
 assert(cast.IsNeedSendToClient(true));assert(!(cast.CastFlags()&CAST_FLAG_PENDING));
 cast.ignoreCooldown=true;assert(!cast.IsNeedSendToClient(true));assert(cast.CastFlags()&CAST_FLAG_PENDING);
 cast.ignoreCooldown=false;cast.ignoreEffects=true;assert(!cast.IsNeedSendToClient(true));cast.ignoreEffects=false;
 cast.triggered=false;info.attrs=0;assert(cast.IsNeedSendToClient(true));
 cast.triggered=true;assert(!cast.IsNeedSendToClient(true));info.attrs=128;
 for(uint32 id:{1535u,8498u,8499u,11314u,11315u,25546u,25547u,61649u,61657u}){
  info.Id=id;manager.spells[id]=info;sSpellsByCategoryStore[35].insert({0,id});
 }
 for(int32 reduction:{0,2000,3000,4000,5000,7000}){
  Player player;player.reduction=reduction;
  player.AddSpellAndCategoryCooldowns(&info,0,&cast);
  assert(player.packets==1&&player.flags==SPELL_COOLDOWN_FLAG_NONE);
  assert(player.sent.at(info.Id)==15000-reduction);
  for(auto const& [id,spell]:manager.spells)assert(player.stored.at(id)==15000-reduction);
 }
 std::cout<<"PASS: normal cast completion, triggered-child silence, explicit modified cooldown packets and all-rank recovery\n";
}
'''
    return native('Cooldown', code)


def addon_fixture():
    sys.path.insert(0, r'G:\WoW Stuff\Tools-master\Codex Research\Runtime Dependencies\Python312')
    from lupa.lua51 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(r'''
now=1;requests={};SPELL_RECAST_TIME_SEC='%.3g sec cooldown'
function GetTime()return now end
function UnitName()return 'Lina' end
function GetSpellInfo(id)
 if id==89088 then return 'Elemental Blast','' end
 if id>=883258 and id<=883262 then return 'Earthquake','Rank '..(id-883257) end
 return 'Fire Nova','Rank '..id
end
function SendAddonMessage(prefix,id,channel,player)table.insert(requests,id)end
function CreateFrame()
 events={scripts={}};function events:RegisterEvent()end
 function events:SetScript(key,fn)self.scripts[key]=fn end;return events
end
GameTooltip={id=89088,shown=true}
function GameTooltip:IsShown()return self.shown end
function GameTooltip:GetName()return 'GameTooltip' end
function GameTooltip:GetSpell()return GetSpellInfo(self.id),self.id end
function GameTooltip:NumLines()return 3 end
function GameTooltip:Show()end
function GameTooltip:HookScript(key,fn)self.hook=fn end
function line(text)return{GetText=function(self)return self.text end,SetText=function(self,t)self.text=t end,text=text}end
GameTooltipTextLeft2=line('Instant');GameTooltipTextRight2=line('15 sec cooldown')
GameTooltipTextLeft3=line('Blasts an enemy with elemental energy.')
function reply(value,sender)events.scripts.OnEvent(events,'CHAT_MSG_ADDON','WXLSP1',value,'WHISPER',sender or 'Lina')end
''')
    lua.execute(task.ADDON.read_text(encoding='utf-8'))
    lua.execute(r'''
GameTooltip.hook(GameTooltip);assert(requests[1]=='89088')
reply('89088|100|120|2');assert(GameTooltipTextLeft3.text:find('100 to 120'))
GameTooltip.id=883258;GameTooltipTextLeft3.text='You cause the earth at the target location to tremble.'
now=2;GameTooltip.hook(GameTooltip);reply('883258|66|66|1')
assert(GameTooltipTextLeft3.text:find('66 Physical damage'))
GameTooltip.id=883262;GameTooltipTextLeft3.text='You cause the earth at the target location to tremble.'
now=3;GameTooltip.hook(GameTooltip);reply('883258|66|66|1')
assert(not GameTooltipTextLeft3.text:find('66'))
reply('883262|250|250|1');assert(GameTooltipTextLeft3.text:find('250 Physical damage'))
reply('883262|999|999|1','Stranger');assert(not GameTooltipTextLeft3.text:find('999'))
GameTooltip.id=61657;GameTooltipTextLeft3.text='Erupts a burst. Does not trigger the global cooldown.'
for _,duration in ipairs({15000,12000,11000,8000})do
 reply('61657|0|0|1|'..duration)
 assert(GameTooltipTextRight2.text==string.format('%.3g sec cooldown',duration/1000))
 assert(GameTooltipTextLeft3.text:find('Erupts'))
end
GameTooltipTextRight2.text='';reply('61657|0|0|1|8000');assert(GameTooltipTextLeft3.text:find('Erupts'))
GameTooltip.id=999;GameTooltipTextLeft3.text='Unrelated spell';reply('883262|300|300|1')
assert(GameTooltipTextLeft3.text=='Unrelated spell')
''')
    return dict(passed=True, lua='5.1', addon_sha256=task.data.sha(task.ADDON.read_bytes()))


def main():
    plan = json.loads((task.ROOT / 'Prepared.json').read_text())
    for row in plan['rows']:
        assert task.data.sha(Path(row['path']).read_bytes()) == row['sha256']
        s = task.data.DBC('Spell', Path(row['path']).read_bytes())
        knock = s.rows[task.data.KNOCKDOWN]
        assert [knock[f'Effect[{i}]'] for i in range(3)] == [6, 0, 0]
        assert knock['ImplicitTargetA[0]'] == 6 and knock['ImplicitTargetB[0]'] == 0
        assert knock['Targets'] == 2 and knock['EffectAura[0]'] == 12 and knock['Mechanic'] == 12
        for i in task.data.EARTHQUAKES:
            q = s.rows[i]
            assert q['SpellIconID'] == 25365 and q['Effect[0]'] == 27 and q['EffectAura[0]'] == 3
            assert q['ImplicitTargetA[0]'] == 28 and q['EffectRadiusIndex[0]'] == 14
        for i in task.data.NOVAS:
            q = s.rows[i]
            assert q['Category'] == 35 and q['RecoveryTime'] == 0 and q['CategoryRecoveryTime'] == 15000
            assert q['AttributesExD'] & 128 and q['StartRecoveryCategory'] == q['StartRecoveryTime'] == 0
    sys.modules['prepare'] = task.data
    area = module('area_regressions', Path(__file__).with_name('verify.py'))
    area.data.PACKAGE = task.ROOT
    results = {'dbc': dict(passed=True, copies=len(plan['rows'])), 'area': area.native_fixture()}
    eb = module('eb_regressions', task.data.REPO / 'apps/shaman-spells/verify_spell_damage.py')
    fixture, snapshot, hashes = eb.make_fixture(s)
    results['elemental_blast'] = native('ElementalBlast', fixture)
    # NPCBot talent damage is added after OnHit. Its additional coefficient must receive the same reduction.
    bot = (task.data.REPO / task.SOURCE[1]).read_text(encoding='utf-8')
    assert '* 0.20625f *' in bot and abs(0.20625 - 0.275 * 0.75) < 1e-8
    results['cooldown'] = cooldown_fixture(area.definition)
    results['addon'] = addon_fixture()
    results['source_hashes'] = {p: task.data.sha((task.data.REPO / p).read_bytes()) for p in task.SOURCE}
    task.data.save(task.ROOT / 'Verification/Receipt.json', results)
    print(json.dumps(results))


if __name__ == '__main__':
    main()
