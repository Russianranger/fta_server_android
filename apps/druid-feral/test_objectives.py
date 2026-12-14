"""Compile unchanged raid objective methods against player/vehicle and event API doubles."""
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from feral_common import ROOT, REPO

SOURCE = REPO / 'src/server/scripts/Custom/dark_portal_siege.cpp'
source = SOURCE.read_text()


def method(owner, signature):
    start = source.index(signature, source.index(owner))
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


methods = {'PLAYER_BODY': method('namespace', 'Unit const* GetSiegePlayerBody('),
           'ACTIVE_PLAYER': method('namespace', 'bool IsActiveSiegePlayer('),
           'COMMAND_BOSS': method('class instance_dark_portal_siege', 'Creature* CommandBoss('),
           'REMOVE_BANNER': method('class instance_dark_portal_siege', 'void RemoveCommandBanner('),
           'DESTROY_BANNER': method('class instance_dark_portal_siege', 'void DestroyCommandBanner('),
           'BANNER_RESET': method('class npc_dark_portal_command_banner', 'void Reset('),
           'BANNER_GOSSIP': method('class npc_dark_portal_command_banner', 'bool OnGossipHello('),
           'BANNER_CHECK': method('class spell_dark_portal_tear_down_banner', 'SpellCastResult CheckCast(')}
for token, signature in {'START': 'void StartPlayerObjective(', 'IN_CIRCLE': 'bool IsPlayerInObjective(',
                         'CHECK': 'void CheckPlayerObjective(', 'FEEDBACK': 'void ShowPlayerObjectiveFeedback(',
                         'FINISH': 'void FinishPlayerObjective(', 'REWARD': 'void RewardObjective(',
                         'CLEAR': 'void ClearMechanics('}.items():
    methods[token] = method('struct boss_dark_portal_siege', signature)
code = r'''
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <functional>
#include <iostream>
#include <map>
#include <vector>
using uint32=std::uint32_t;using uint8=std::uint8_t;using namespace std::chrono_literals;
struct ObjectGuid {
 uint32 id=0;ObjectGuid(uint32 v=0):id(v) {} void Clear(){id=0;}
 bool IsEmpty() const{return !id;} explicit operator bool() const{return id!=0;}
 bool operator<(ObjectGuid const& other) const{return id<other.id;}
 bool operator==(ObjectGuid const& other) const{return id==other.id;}
};
enum {NPC_WRATH_LORD=68001,NPC_INFERNUS=68002,NPC_PIT_COMMANDER=68003,NPC_FEL_COMMAND_BANNER=68038,
 MapId=901,DATA_WRATH_LORD=0,IN_PROGRESS=1,DATA_COMMAND_BANNER=10,DATA_DESTROY_COMMAND_BANNER=11,
 ACTION_DISRUPT_COMMAND_ORDERS=20,ACTION_REINFORCEMENTS=21,REACT_PASSIVE=0,LANG_UNIVERSAL=0,
 SPELL_INFERNUS_HEAT=900203,EVENT_COMMAND_EXPIRE=30,EVENT_PLAYER_OBJECTIVE=31,EVENT_OBJECTIVE_CHECK=32,
 EVENT_OBJECTIVE_FEEDBACK=33,EVENT_OBJECTIVE_COMPLETE=34,EVENT_OBJECTIVE_EXPIRE=35,EVENT_EXPOSURE_END=36,
 EVENT_REINFORCEMENTS=37,MendingActivationVisual=435,ObjectiveCompletionVisual=2730};
constexpr float INTERACTION_DISTANCE=5.0f;
enum SpellCastResult {SPELL_CAST_OK,SPELL_FAILED_BAD_TARGETS,SPELL_FAILED_OUT_OF_RANGE,SPELL_FAILED_LINE_OF_SIGHT};
enum {NPC_WARFRAME_60=999132,NPC_WARFRAME_70=999133,SPELL_TEAR_DOWN_COMMAND_BANNER=901402,
 TRIGGERED_NONE=0,TRIGGERED_IGNORE_CASTER_MOUNTED_OR_ON_VEHICLE=1};
uint32 BaseEntry(uint32 entry){return entry>=68100&&entry<=68138?entry-100:entry;}
bool IsSiegeMap(uint32 id){return id==901||id==902;}
struct Position { float x=0,y=0,z=0;float GetPositionZ() const{return z;} };
struct Unit;struct Player;struct Creature;struct World;
struct Vehicle {Unit* passenger=nullptr;Unit const* GetPassenger(int) const{return passenger;}};
struct PlayerRef { Player* player;Player* GetSource() const{return player;} };
struct World {
 std::vector<PlayerRef> players;std::map<ObjectGuid,Creature*> creatures;
 auto const& GetPlayers() const{return players;} Creature* GetCreature(ObjectGuid guid) const {
  auto i=creatures.find(guid);return i==creatures.end()?nullptr:i->second;
 }
};
struct AI { std::vector<int> actions;void DoAction(int action){actions.push_back(action);} };
struct Aura { unsigned stacks=1;void SetStackAmount(uint8 value){stacks=value;} };
struct InstanceScript {
 std::function<ObjectGuid()> current;std::function<void(uint32,ObjectGuid)> resolve;std::vector<int> actions;
 bool progress=true;bool IsEncounterInProgress() const{return progress;}
 ObjectGuid GetGuidData(uint32){return current?current():ObjectGuid();}
 void SetGuidData(uint32 key,ObjectGuid value){if(resolve)resolve(key,value);}
 void DoAction(int action){actions.push_back(action);}
};
struct Unit:Position {
 ObjectGuid guid;World* world=nullptr;uint32 entry=0,phase=1,mapId=901;
 Unit* body=nullptr;Vehicle* vehicle=nullptr;
 Unit const* GetVehicleBase() const{return body;}Vehicle const* GetVehicle() const{return vehicle;}
 virtual Player* ToPlayer(){return nullptr;}virtual Creature* ToCreature(){return nullptr;}
 virtual ~Unit()=default;
 bool alive=true,inWorld=true,inside=true,gm=false,redemption=false,teleport=false,flight=false,los=true;
 InstanceScript* instance=nullptr;std::vector<uint32> visuals;AI ai;Aura aura;
 uint32 GetEntry() const{return entry;}uint32 GetMapId() const{return mapId;}
 World* FindMap() const{return world;}World* GetMap() const{return world;}
 bool IsAlive() const{return alive;}bool IsInWorld() const{return inWorld;}
 bool IsGameMaster() const{return gm;}bool HasSpiritOfRedemptionAura() const{return redemption;}
 bool IsBeingTeleported() const{return teleport;}bool IsInFlight() const{return flight;}
 bool InSamePhase(Unit const* other) const{return phase==other->phase;}
 float GetExactDist2d(Position const* point) const{return std::hypot(x-point->x,y-point->y);}
 bool IsWithinDistInMap(Unit const* other,float range) const {
  return world==other->world && std::hypot(GetExactDist2d(other),z-other->z)<=range;
 }
 bool IsWithinLOSInMap(Unit const*) const{return los;}
 ObjectGuid GetGUID() const{return guid;}InstanceScript* GetInstanceScript() const{return instance;}
 void SendPlaySpellVisual(uint32 kit){visuals.push_back(kit);}
 void Yell(char const*,uint32) {}void TextEmote(char const*,void*,bool) {}
 AI* AIObject(){return &ai;}Aura* GetAura(uint32){return &aura;}
};
struct Player:Unit {
 unsigned closedMenus=0;std::vector<uint32> castFlags;
 Player* ToPlayer() override{return this;}
 void CastSpell(Creature*,uint32 spell,uint32 flags){if(spell==SPELL_TEAR_DOWN_COMMAND_BANNER)castFlags.push_back(flags);}
};
struct Creature:Unit {
 Creature* ToCreature() override{return this;}
 unsigned despawns=0;bool immuneNPC=false,immunePC=false,movement=true;uint32 react=1;
 struct AI* AI(){return AIObject();}void DespawnOrUnsummon(){++despawns;}
 void SetReactState(uint32 state){react=state;}void SetImmuneToNPC(bool state){immuneNPC=state;}
 void SetImmuneToPC(bool state){immunePC=state;}
 void SetCombatMovement(bool value){movement=value;}
};
bool IsInsideBattlefield(Unit const& player){return player.inside;}
PLAYER_BODY
ACTIVE_PLAYER
namespace ObjectAccessor {
 std::map<ObjectGuid,Player*> players;
 Player* FindPlayer(ObjectGuid guid){auto i=players.find(guid);return i==players.end()?nullptr:i->second;}
}
struct Events {
 struct Event {long long due,order;};std::map<uint32,Event> pending;long long now=0,order=0;
 template<class T>void ScheduleEvent(uint32 id,T delay){pending[id]={now+std::chrono::duration_cast<std::chrono::milliseconds>(delay).count(),++order};}
 template<class T>void RescheduleEvent(uint32 id,T delay){ScheduleEvent(id,delay);}
 void CancelEvent(uint32 id){pending.erase(id);}void Reset(){pending.clear();}
 bool HasTimeUntilEvent(uint32 id) const{return pending.contains(id);}
 auto GetTimeUntilEvent(uint32 id) const{return std::chrono::milliseconds(pending.at(id).due-now);}
 bool Has(uint32 id) const{return pending.contains(id);}long long Remaining(uint32 id) const{return pending.at(id).due-now;}
};
struct Controller {
 World* instance;ObjectGuid _boss,_commandBanner;Events _events;bool _defenseFailed=false;uint32 state=IN_PROGRESS;
 std::vector<ObjectGuid> _commandDefenders;uint32 GetBossState(uint32) const{return state;}
 COMMAND_BOSS
 REMOVE_BANNER
 DESTROY_BANNER
};
struct ScriptedAI {
 Creature* me;bool movement=true;explicit ScriptedAI(Creature* creature):me(creature){}
 virtual void Reset() {}void SetCombatMovement(bool value){movement=value;}
 virtual ~ScriptedAI()=default;
};
struct BannerAI:ScriptedAI {using ScriptedAI::ScriptedAI;BANNER_RESET};
void CloseGossipMenuFor(Player* player){++player->closedMenus;}
struct GossipBase {virtual bool OnGossipHello(Player*,Creature*){return false;}virtual ~GossipBase()=default;};
struct BannerGossip:GossipBase {BANNER_GOSSIP};
struct BannerSpell {
 Player* caster;Creature* target;Unit* GetCaster(){return caster;}Unit* GetExplTargetUnit(){return target;}
 BANNER_CHECK
};
namespace EncounterTelegraph {
 enum class Geometry {Circle};enum class Purpose {Soak};enum class Theme {Frost,Void};
 bool available=true;unsigned spawned=0,removed=0;
 ObjectGuid SpawnTelegraph(Creature&,Position const&,Geometry,Purpose,Theme,float,uint32) {
  ++spawned;return available?ObjectGuid(100):ObjectGuid();
 }
 void DespawnTelegraph(Creature&,ObjectGuid){++removed;}
 struct Collection {void Clear(Creature&) {}};
}
bool positionAvailable=true;
bool FindObjectivePosition(Creature&,Position& position){position={};return positionAvailable;}
struct Scheduler {void CancelAll(){}};
struct Boss {
 Creature* me;Events events;Scheduler scheduler;EncounterTelegraph::Collection _warnings;
 bool active=true,_objectiveActive=false,_exposed=false;Position _objectivePosition;
 ObjectGuid _objectiveWarning,_objectivePlayer;uint32 _pressure=2,_heat=10;
 bool MechanicsActive() const{return active && me->alive;}
 START
 IN_CIRCLE
 CHECK
 FEEDBACK
 FINISH
 REWARD
 CLEAR
 void Advance(long long delta) {
  auto end=events.now+delta;
  while(!events.pending.empty()) {
   auto item=std::min_element(events.pending.begin(),events.pending.end(),[](auto const& a,auto const& b) {
    return a.second.due<b.second.due || (a.second.due==b.second.due && a.second.order<b.second.order);
   });
   if(item->second.due>end)break;
   uint32 id=item->first;events.now=item->second.due;events.pending.erase(item);
   switch(id) {
    case EVENT_OBJECTIVE_CHECK:CheckPlayerObjective();break;
    case EVENT_OBJECTIVE_FEEDBACK:ShowPlayerObjectiveFeedback();break;
    case EVENT_OBJECTIVE_COMPLETE:
     if(Player* player=ObjectAccessor::FindPlayer(_objectivePlayer))
      if(IsPlayerInObjective(player))FinishPlayerObjective(true);
     break;
    case EVENT_OBJECTIVE_EXPIRE:FinishPlayerObjective(false);break;
   }
  }
  events.now=end;
 }
};
int main() {
 unsigned checks=0;auto check=[&](bool ok){++checks;if(!ok){std::cerr<<"Failed check "<<checks;std::exit(1);}};
 World world,other;Player player;player.world=&world;player.guid=1;ObjectAccessor::players[1]=&player;
 Creature drazkul;drazkul.entry=NPC_WRATH_LORD;drazkul.guid=2;drazkul.world=&world;
 Creature banner;banner.entry=NPC_FEL_COMMAND_BANNER;banner.guid=3;banner.world=&world;
 world.creatures={{2,&drazkul},{3,&banner}};world.players={{&player}};
 Controller controller{&world,2,3};InstanceScript facade;banner.instance=&facade;
 facade.current=[&]{return controller._commandBanner;};
 facade.resolve=[&](uint32 key,ObjectGuid guid){if(key==DATA_DESTROY_COMMAND_BANNER)controller.DestroyCommandBanner(guid);};
 BannerGossip gossip;BannerAI bannerAI(&banner);bannerAI.Reset();
 auto interact=[&](Player* who,Creature* target) {
  gossip.OnGossipHello(who,target);
  if(!who->castFlags.empty()&&BannerSpell{who,target}.CheckCast()==SPELL_CAST_OK)
   controller.DestroyCommandBanner(who->GetGUID());
 };
 check(banner.react==REACT_PASSIVE && banner.immuneNPC && banner.immunePC && !banner.movement);
 auto reset=[&]{player=Player();player.world=&world;player.guid=1;banner.alive=true;banner.los=true;
  banner.mapId=901;banner.entry=NPC_FEL_COMMAND_BANNER;banner.instance=&facade;banner.despawns=0;
  controller._commandBanner=3;controller._defenseFailed=false;controller.state=IN_PROGRESS;
  controller._commandDefenders={1};controller._events.Reset();controller._events.now=0;
  controller._events.ScheduleEvent(EVENT_COMMAND_EXPIRE,12s);drazkul.ai.actions.clear();drazkul.alive=true;};
 for(unsigned scenario=0;scenario<18;++scenario) {
  reset();
  switch(scenario) {
   case 0:player.gm=true;break;case 1:player.alive=false;break;case 2:player.inWorld=false;break;
   case 3:player.world=&other;break;case 4:player.phase=2;break;case 5:player.flight=true;break;
   case 6:player.teleport=true;break;case 7:player.redemption=true;break;case 8:player.inside=false;break;
   case 9:player.x=5.01f;break;case 10:banner.los=false;break;case 11:banner.alive=false;break;
   case 12:controller._events.now=12000;break;case 13:controller._events.CancelEvent(EVENT_COMMAND_EXPIRE);break;
   case 14:controller._defenseFailed=true;break;case 15:controller.state=0;break;
   case 16:controller._commandBanner=99;break;case 17:drazkul.alive=false;break;
  }
  interact(&player,&banner);
  check(drazkul.ai.actions.empty() && banner.despawns==0);
 }
 for(unsigned scenario=0;scenario<4;++scenario) {
  reset();if(scenario==0)banner.mapId=0;if(scenario==1)banner.entry=0;
  if(scenario==2)banner.instance=nullptr;if(scenario==3)controller._commandBanner=99;
  interact(&player,&banner);check(drazkul.ai.actions.empty());
 }
 reset();player.x=5.0f;interact(&player,&banner);
 check(player.castFlags==std::vector<uint32>{TRIGGERED_NONE});
 check(drazkul.ai.actions==std::vector<int>{ACTION_DISRUPT_COMMAND_ORDERS});
 check(banner.despawns==1 && controller._commandBanner.IsEmpty() && controller._commandDefenders.empty());
 check(!controller._events.Has(EVENT_COMMAND_EXPIRE));
 interact(&player,&banner);check(banner.despawns==1 && drazkul.ai.actions.size()==1);
 Creature commander;commander.world=&world;commander.instance=&facade;
 auto setup=[&](uint32 entry) {
  player=Player();player.world=&world;player.guid=1;world.players={{&player}};
  commander.entry=entry;commander.alive=true;facade.actions.clear();return Boss{&commander};
 };
 for(uint32 entry:{uint32(NPC_INFERNUS),uint32(NPC_PIT_COMMANDER)}) {
  Boss boss=setup(entry);boss.StartPlayerObjective();check(boss._objectiveActive && boss.events.Remaining(EVENT_OBJECTIVE_EXPIRE)==16000);
  boss.Advance(250);check(player.visuals==std::vector<uint32>{MendingActivationVisual});
  boss.Advance(2999);check(boss._objectiveActive && player.visuals.size()==3);
  boss.Advance(1);check(!boss._objectiveActive && boss._exposed && boss._pressure==1);
  check(player.visuals==std::vector<uint32>{435,435,435,2730});
  check(!boss.events.Has(EVENT_OBJECTIVE_CHECK) && !boss.events.Has(EVENT_OBJECTIVE_FEEDBACK) &&
        !boss.events.Has(EVENT_OBJECTIVE_COMPLETE) && !boss.events.Has(EVENT_OBJECTIVE_EXPIRE));
  check(boss.events.Remaining(EVENT_EXPOSURE_END)==10000 && boss.events.Remaining(EVENT_PLAYER_OBJECTIVE)==22000);
  if(entry==NPC_INFERNUS)check(boss._heat==5 && commander.aura.stacks==5);
  else check(boss.events.Remaining(EVENT_REINFORCEMENTS)==35000);
  boss.Advance(5000);check(player.visuals.size()==4 && facade.actions.empty());
  boss=setup(entry);boss.StartPlayerObjective();boss.Advance(250);player.x=5.0f;boss.Advance(250);
  check(boss._objectivePlayer.IsEmpty() && !boss.events.Has(EVENT_OBJECTIVE_COMPLETE) && !boss.events.Has(EVENT_OBJECTIVE_FEEDBACK));
  boss.Advance(1000);check(player.visuals.size()==1);player.x=0;boss.Advance(250);
  check(player.visuals.size()==2 && boss.events.Remaining(EVENT_OBJECTIVE_COMPLETE)==3000);
  boss.Advance(2999);check(boss._objectiveActive);boss.Advance(1);check(!boss._objectiveActive && player.visuals.back()==2730);
  for(unsigned scenario=0;scenario<11;++scenario) {
   boss=setup(entry);boss.StartPlayerObjective();boss.Advance(250);
   switch(scenario) {
    case 0:player.gm=true;break;case 1:player.alive=false;break;case 2:player.inWorld=false;break;
    case 3:player.world=&other;break;case 4:player.phase=2;break;case 5:player.flight=true;break;
    case 6:player.teleport=true;break;case 7:player.redemption=true;break;case 8:player.inside=false;break;
    case 9:player.x=4.51f;break;case 10:player.z=4.01f;break;
   }
   boss.Advance(3500);check(player.visuals.size()==1 && boss._objectivePlayer.IsEmpty());
   check(!boss.events.Has(EVENT_OBJECTIVE_FEEDBACK) && !boss.events.Has(EVENT_OBJECTIVE_COMPLETE));
  }
  boss=setup(entry);boss.StartPlayerObjective();world.players.clear();boss.Advance(16000);
  check(player.visuals.empty() && !boss._objectiveActive && !boss._exposed && boss._pressure==3);
  check(!boss.events.Has(EVENT_OBJECTIVE_FEEDBACK));
  if(entry==NPC_INFERNUS)check(boss._heat==13);else check(facade.actions==std::vector<int>{ACTION_REINFORCEMENTS});
  boss=setup(entry);boss.StartPlayerObjective();boss.Advance(250);boss.ClearMechanics();boss.Advance(10000);
  check(player.visuals.size()==1 && !boss._objectiveActive && boss.events.pending.empty());
  boss=setup(entry);boss.StartPlayerObjective();boss.Advance(250);boss.active=false;boss.Advance(3500);
  check(player.visuals.size()==1 && !boss._exposed);
  boss=setup(entry);player.x=4.5f;player.z=4;boss.StartPlayerObjective();boss.Advance(3250);
  check(!boss._objectiveActive && player.visuals.back()==2730);
 }
 Boss boss=setup(NPC_INFERNUS);boss.active=false;boss.StartPlayerObjective();check(!boss._objectiveActive);
 for(uint32 entry:{uint32(NPC_WARFRAME_60),uint32(NPC_WARFRAME_70)}) {
  reset();Creature frame;frame.entry=entry;frame.world=&world;frame.x=5;
  Vehicle kit;kit.passenger=&player;player.vehicle=&kit;player.body=&frame;player.x=100;player.z=20;
  player.inside=false;
  check(GetSiegePlayerBody(&player)==&frame && IsActiveSiegePlayer(&player,drazkul));
  gossip.OnGossipHello(&player,&banner);
  check(player.castFlags==std::vector<uint32>{TRIGGERED_IGNORE_CASTER_MOUNTED_OR_ON_VEHICLE});
  check(banner.despawns==0 && drazkul.ai.actions.empty());
  check(BannerSpell{&player,&banner}.CheckCast()==SPELL_CAST_OK);
  controller.DestroyCommandBanner(player.guid);
  check(banner.despawns==1 && drazkul.ai.actions==std::vector<int>{ACTION_DISRUPT_COMMAND_ORDERS});
  for(unsigned invalid=0;invalid<8;++invalid) {
   reset();frame=Creature();frame.entry=entry;frame.world=&world;
   kit.passenger=&player;player.vehicle=&kit;player.body=&frame;
   switch(invalid) {
    case 0:frame.x=5.01f;break;case 1:frame.alive=false;break;
    case 2:frame.inWorld=false;break;case 3:kit.passenger=nullptr;break;
    case 4:player.vehicle=nullptr;break;case 5:frame.world=&other;break;
    case 6:frame.phase=2;break;case 7:frame.inside=false;break;
   }
   check(BannerSpell{&player,&banner}.CheckCast()!=SPELL_CAST_OK);
   controller.DestroyCommandBanner(player.guid);
   check(banner.despawns==0 && drazkul.ai.actions.empty());
  }
  for(uint32 bossEntry:{uint32(NPC_INFERNUS),uint32(NPC_PIT_COMMANDER)}) {
   Boss mounted=setup(bossEntry);frame=Creature();frame.entry=entry;frame.world=&world;
   player.body=&frame;player.vehicle=&kit;kit.passenger=&player;player.x=100;player.z=20;
   mounted.StartPlayerObjective();mounted.Advance(250);
   check(mounted._objectivePlayer==player.guid && mounted.events.Remaining(EVENT_OBJECTIVE_COMPLETE)==3000);
   mounted.Advance(2999);check(mounted._objectiveActive);
   mounted.Advance(1);check(!mounted._objectiveActive && mounted._exposed && player.visuals.back()==2730);
   for(unsigned invalid=0;invalid<5;++invalid) {
    mounted=setup(bossEntry);frame=Creature();frame.entry=entry;frame.world=&world;
    player.body=&frame;player.vehicle=&kit;kit.passenger=&player;
    mounted.StartPlayerObjective();mounted.Advance(250);
    switch(invalid) {
     case 0:frame.x=4.51f;break;case 1:frame.z=4.01f;break;
     case 2:kit.passenger=nullptr;break;case 3:frame.alive=false;break;
     case 4:world.players.clear();ObjectAccessor::players.clear();break;
    }
    mounted.Advance(3500);
    check(mounted._objectiveActive && !mounted._exposed && mounted._objectivePlayer.IsEmpty());
    ObjectAccessor::players[1]=&player;
   }
  }
 }
 boss=setup(NPC_INFERNUS);positionAvailable=false;boss.StartPlayerObjective();check(!boss._objectiveActive && boss.events.Remaining(EVENT_PLAYER_OBJECTIVE)==3000);
 positionAvailable=true;EncounterTelegraph::available=false;boss.events.Reset();boss.StartPlayerObjective();
 check(!boss._objectiveActive && boss.events.Remaining(EVENT_PLAYER_OBJECTIVE)==3000);
 std::cout<<"{\"passed\":true,\"checks\":"<<checks<<"}\n";
}
'''
for token, body in sorted(methods.items(), key=lambda item: -len(item[0])):
    code = re.sub(r'\b' + token + r'\b', lambda match: body, code)
folder = ROOT / 'ObjectiveFixture'
folder.mkdir(exist_ok=True)
(folder / 'fixture.cpp').write_text(code)
vs = Path(r'C:\Program Files\Microsoft Visual Studio\18\Insiders')
batch = folder / 'environment.cmd'
batch.write_text(f'@echo off\ncall "{vs / "Common7/Tools/VsDevCmd.bat"}" -arch=x64 -host_arch=x64 >nul\nset\n')
environment = subprocess.check_output(['cmd.exe', '/d', '/c', str(batch)], text=True)
env = os.environ.copy()
for line in environment.splitlines():
    if '=' in line:
        key, value = line.split('=', 1)
        if key:
            env[key.upper()] = value
with (folder / 'compile.log').open('w') as log:
    subprocess.run([shutil.which('cl.exe', path=env['PATH']), '/nologo', '/std:c++20', '/EHsc', '/W4',
                    'fixture.cpp', '/Fe:fixture.exe'], cwd=folder, env=env, stdout=log,
                   stderr=subprocess.STDOUT, check=True)
run = subprocess.run([str(folder / 'fixture.exe')], capture_output=True, text=True)
(folder / 'run.log').write_text(run.stdout + run.stderr)
assert run.returncode == 0, run.stderr
report = json.loads(run.stdout)
report.update(source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              method_sha256={key: hashlib.sha256(body.encode()).hexdigest() for key, body in methods.items()},
              method='Unmodified production methods with entity and event API doubles', gameplay_verified=False)
(ROOT / 'Reports/Warframe_Objectives.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
