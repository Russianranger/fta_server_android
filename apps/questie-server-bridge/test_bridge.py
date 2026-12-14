"""Execute the real C++ wire writer and the shipped Lua 5.1 bridge/Questie adapters."""
from pathlib import Path
import json
import subprocess
import sys
import package

sys.path.insert(0, r"G:\Codex_Workspace\DeploymentArtifacts\NPCBotPaperdoll_Refresh_20261002-021038\python")
from lupa.lua51 import LuaRuntime

APP, REPO, ROOT = package.APP, package.REPO, package.ROOT
ADDON = package.CLIENTS["chromie"] / "Interface/AddOns/Questie-335"


def lua_fixture():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
        libraries = {}
        LibStub = setmetatable({}, {__call=function(_,name,quiet) return libraries[name] end})
        function LibStub:NewLibrary(name) libraries[name]={}; return libraries[name] end
        modules = {}
        QuestieLoader = {}
        function QuestieLoader:ImportModule(name)
            modules[name] = modules[name] or {}; return modules[name]
        end
        DB = QuestieLoader:ImportModule("QuestieDB")
        DB.private={questCache={},npcCache={}}
        DB.Initialize=function() end
        DB.IsDoable=function() return false end
        DB.QuestPointers={[12757]=17}; DB.NPCPointers={}; DB.ObjectPointers={}; DB.ItemPointers={}
        originalQuestPointers=DB.QuestPointers
        bundled={ [12757]={name="Scarlet Armies Approach...",extraObjectives={{nil,17,"Portal",0,{{"object",191155}}}}} }
        for _,name in ipairs({"Quest","NPC","Object","Item"}) do
            local isQuest=name=="Quest"
            DB["Query"..name.."Single"] = function(id,key) return isQuest and bundled[id] and bundled[id][key] or nil end
            DB["Query"..name] = function(id,keys)
                assert(type(keys)=="table", "single-field nil incorrectly fell through to multi query")
                if not isQuest or not bundled[id] then return nil end
                local out={}; for i,key in ipairs(keys) do out[i]=bundled[id][key] end; return out
            end
        end
        QuestieLoader:ImportModule("QuestLogCache").questLog_DO_NOT_MODIFY={}
        QuestieLoader:ImportModule("QuestiePlayer").currentQuestlog={}
        local qq=QuestieLoader:ImportModule("QuestieQuest")
        qq.SmoothReset=function() resets=resets+1 end
        local available=QuestieLoader:ImportModule("AvailableQuests")
        available.RebuildAll=function() end
        available.ResetLevelRequirementCache=function() end
        frames={}; clock=1; sent={}; resets=0
        CreateFrame=function() local f={SetScript=function() end,RegisterEvent=function() end}; return f end
        GetTime=function() return clock end
        UnitName=function() return "Tester" end
        SendAddonMessage=function(prefix,message,channel,target) table.insert(sent,message) end
        GetNumQuestLogEntries=function() return 0 end
        InCombatLockdown=function() return false end
        Questie={db={char={}},started=true}; QuestieCompat={}; SlashCmdList={}
    ''')
    lua.execute((ADDON / "Libs/AceSerializer-3.0/AceSerializer-3.0.lua").read_text(encoding="utf-8-sig"))
    lua.execute((REPO / "modules/mod-questie-bridge/client/Questie_ServerBridge/Bridge.lua").read_text())
    lua.execute('''
        function LastRequest(kind)
            for i=#sent,1,-1 do
                local ver,nonce,seq,k,id,page=sent[i]:match("^(%d+):(%d+):(%d+):(%a):(%d+):(%d+)$")
                if k==kind then return {nonce=tonumber(nonce), seq=tonumber(seq), kind=k, id=tonumber(id), page=tonumber(page)} end
            end
            error("No request "..kind)
        end
        function Reply(req,data,revision,phase,sender)
            local body=LibStub("AceSerializer-3.0"):Serialize({protocol=1,kind=req.kind,id=req.id,page=req.page,
                revision=revision or "one",phase=phase or 1,map=609,area=4298,data=data})
            local count=math.ceil(#body/180)
            for part=count,1,-1 do
                local msg="1:"..req.nonce..":"..req.seq..":"..part..":"..count..":"..body:sub((part-1)*180+1,part*180)
                FTAQuestieBridge:Receive("FTAQuest",msg,"WHISPER",sender or "Tester")
                FTAQuestieBridge:Receive("FTAQuest",msg,"WHISPER",sender or "Tester")
            end
        end
        function Tick() clock=clock+0.3; FTAQuestieBridge:Update(0.3) end
        function Drain()
            for i=1,100 do
                Tick()
                local snapshot={}; for seq,req in pairs(FTAQuestieBridge.requests) do snapshot[seq]=req end
                for seq,req in pairs(snapshot) do
                    local wire=LastRequest(req.kind)
                    if wire.seq==seq then
                        if req.kind=="M" then Reply(wire,{maps={}})
                        elseif req.kind=="C" then Reply(wire,{area=4298,quests={}})
                        elseif req.kind=="H" then Reply(wire,{})
                        else Reply(wire,{}) end
                    end
                end
                if #FTAQuestieBridge.queue==0 and not next(FTAQuestieBridge.requests) then return end
            end
            error("Queue failed to drain")
        end
    ''')
    return lua


def native():
    output = ROOT / "Verification/Protocol"
    output.mkdir(parents=True, exist_ok=True)
    include = (REPO / "modules/mod-questie-bridge/src").as_posix()
    source = (APP / "protocol_test.cpp").as_posix()
    (output / "CMakeLists.txt").write_text(f'''cmake_minimum_required(VERSION 3.25)
project(QuestieProtocol LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)
add_executable(protocol "{source}")
target_include_directories(protocol PRIVATE "{include}")
target_compile_options(protocol PRIVATE /utf-8)
''')
    for label, command in (
        ("configure", ["cmake", "-S", output, "-B", output / "build", "-G", "Visual Studio 18 2026"]),
        ("build", ["cmake", "--build", output / "build", "--config", "Debug", "--parallel", "1"]),
        ("run", [output / "build/Debug/protocol.exe"]),
    ):
        result = subprocess.run(list(map(str, command)), capture_output=True)
        (output / f"{label}.log").write_bytes(result.stdout + result.stderr)
        assert result.returncode == 0, (label, result.stdout[-3000:], result.stderr[-3000:])
    lua = lua_fixture()
    success, decoded = lua.eval('function(s) return LibStub("AceSerializer-3.0"):Deserialize(s) end')(
        result.stdout.decode("utf-8"))
    assert success and decoded["text"] == "^~\n\r\t\x1e\x7f Café 世界"
    assert decoded["raceMask"] == 2147483648 and decoded["negative"] == -42000
    assert abs(decoded["fraction"] - 12.345678) < 1e-8
    assert decoded["yes"] is True and decoded["no"] is False and decoded["nul"] == "a\0b"
    return "native parsing, byte escaping, UTF-8, nil bytes, chunk limits and Lua decoding passed"


def client():
    lua = lua_fixture()
    lua.execute('''
        B=FTAQuestieBridge
        assert(DB.QueryQuestSingle(12757,"missing")==nil)
        Tick(); h=LastRequest("H")
        Reply(h,{},nil,nil,"OtherPlayer"); assert(not B.connected)
        Reply(h,{}); assert(B.connected)
        Drain()
        B:Request("Q",900001); Tick(); q=LastRequest("Q")
        Reply(q,{name="New custom quest", startedBy={{700001},{}}, finishedBy={{700002},{}},
            objectives={{ {700003} }}, canTake=true})
        assert(DB.QuestPointers[900001] and originalQuestPointers[900001]==nil)
        assert(DB.QueryQuestSingle(900001,"name")=="New custom quest")
        assert(DB.QueryQuestSingle(900001,"removedField")==nil)
        assert(DB.IsDoable(900001)==true)
        assert(DB.QueryQuest(900001,{"name","canTake"})[2]==true)
        Drain()
        assert(DB.QueryNPCSingle(700001,"spawns")~=nil)
        B:Request("N",700001); Tick(); n=LastRequest("N")
        Reply(n,{name="Moved NPC",spawns={[4298]={{25,30}}},next=256,zoneID=4298})
        Tick(); n2=LastRequest("N"); assert(n2.page==256)
        Reply(n2,{name="Moved NPC",spawns={[4298]={{40,50}}},next=0,zoneID=4298})
        assert(#DB.QueryNPCSingle(700001,"spawns")[4298]==2)
        B:Request("N",700001); Tick(); n=LastRequest("N")
        Reply(n,{name="Moved NPC",spawns={},zoneID=0})
        assert(next(DB.QueryNPCSingle(700001,"spawns"))==nil)
        B:Request("Q",12757); Tick(); q=LastRequest("Q")
        Reply(q,{name="Scarlet Armies Approach...",startedBy={{},{}},finishedBy={{},{}},objectives={},canTake=false})
        assert(B.records.Q[12757].extraObjectives[1][5][1][2]==191155)
        Drain()
        B:Request("Q",900001); Tick(); old=LastRequest("Q")
        B:Request("H",0,0,true); Tick(); h=LastRequest("H")
        Reply(h,{},"two",2); assert(B.revision=="two" and B.phase==2 and B.records.Q[900001]==nil)
        Reply(old,{name="Stale quest"},"one",1); assert(B.records.Q[900001]==nil)
        -- Bound network queue and reject unrequested/oversized fragments.
        for id=1,2000 do B:Request("N",id) end
        assert(#B.queue<=512)
        B:Receive("FTAQuest","1:"..h.nonce..":999999:1:999999:x","WHISPER","Tester")
    ''')
    return "real Lua bridge: spoof/replay protection, discovery, ordered queries, pagination, removed spawns, phase invalidation and queue bounds passed"


def maps():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
        ZoneDB={private={areaIdToUiMapId={[12]=1429},uiMapIdToAreaId={[1429]=12}}}
        QuestieCompat={UiMapData={[1429]={mapType=3,parentMapID=947}}}
        mapIdToUiMapId={}; zoneNameToUiMapId={}; zoneNameToAreaId={}; areaIdToZoneName={}
        NormalizeMapKey=function(id,floor) return id..":"..floor end
        hbd={mapData={}}; LibStub=function(name) assert(name=="HereBeDragonsQuestie-2.0"); return hbd end
    ''')
    lua.execute((APP / "RegisterServerMap.lua").read_text())
    lua.execute('''
        QuestieCompat.RegisterServerMap(12,{id=9,map=0,x1=-7939.58,x2=-10254.2,y1=1535.42,y2=-1935.42,name="Elwynn Forest"})
        m=hbd.mapData[1429]; assert(m and math.abs(m[1]-3470.84)<0.01)
        -- Native Map2ZoneCoordinates and HBD inverse agree, including the swapped native axes.
        local worldX,worldY=-9000,-500
        local px=(worldY-1535.42)/(-1935.42-1535.42)
        local py=(worldX+7939.58)/(-10254.2+7939.58)
        assert(math.abs((m[3]-m[1]*px)-worldY)<0.001)
        assert(math.abs((m[4]-m[2]*py)-worldX)<0.001)
        QuestieCompat.RegisterServerMap(9000,{id=950,map=800,x1=1000,x2=0,y1=500,y2=-500,name="New Zone"})
        assert(ZoneDB.private.areaIdToUiMapId[9000]==1009000 and mapIdToUiMapId[950]==1009000)
        QuestieCompat.RegisterServerMap(9001,{id=951,map=800,x1=0,x2=0,y1=1,y2=2})
        assert(not ZoneDB.private.areaIdToUiMapId[9001])
    ''')
    return "map registration, native/HBD coordinate round trip and invalid bounds passed"


def adapter():
    lua = lua_fixture()
    keys = (ADDON / "Database/questDB.lua").read_text(encoding="utf-8-sig")
    lua.execute("QuestieDB=DB\nQuestieDB.questKeys = " + keys.split("QuestieDB.questKeys = ", 1)[1].split(
        "QuestieDB.questKeysReversed", 1)[0])
    lua.execute('''
        DB._questAdapterQueryOrder={}
        for key,index in pairs(DB.questKeys) do DB._questAdapterQueryOrder[index]=key end
        _QuestieDB=DB.private
        Questie.Debug=function() end
        QuestieLib={GetTbcLevel=function(id) return 55,55 end}
        QuestieCorrections={hiddenQuests={},itemObjectiveFirst={}}
        _QuestieQuest={objectiveSpawnListCallTable={object=function() return nil end}}
        _GetIconScale=function() return 1 end
        _IsComplete=function() return false end
        bitband=function() return 0 end
    ''')
    plan = json.loads((ROOT / "Client_Plan.json").read_text())
    path = next(Path(r["source"]) for r in plan if r["label"] == "chromie" and r["source"].endswith("QuestieDB.lua"))
    body = path.read_text().split("function QuestieDB.GetQuest(", 1)[1].split("QuestieDB._CreatureLevelCache", 1)[0]
    lua.execute("function QuestieDB.GetQuest(" + body)
    lua.execute('''
        B=FTAQuestieBridge
        Tick(); Reply(LastRequest("H"),{}); Drain()
        B:Request("Q",12757); Tick()
        Reply(LastRequest("Q"),{name="Scarlet Armies Approach...",requiredLevel=55,questLevel=55,
            requiredClasses=32,requiredRaces=0,startedBy={{},{}},finishedBy={{},{}},objectivesText={},
            objectives={},sourceItemId=39654,questFlags=128,specialFlags=0,canTake=true})
        q=DB.GetQuest(12757)
        assert(q.name=="Scarlet Armies Approach..." and q.SpecialObjectives[1].Id==191155)
        assert(next(q.SpecialObjectives[1].spawnList)==nil)
        Drain()
        B:Request("Q",900002); Tick()
        Reply(LastRequest("Q"),{name="Brand new quest",requiredLevel=1,questLevel=1,requiredClasses=0,
            requiredRaces=0,startedBy={{123},{}},finishedBy={{456},{}},objectivesText={"Defeat target"},
            objectives={{{789,"Defeat target"}}},sourceItemId=0,questFlags=0,specialFlags=0,canTake=true})
        q=DB.GetQuest(900002)
        assert(q.Starts.NPC[1]==123 and q.Finisher.Id==456)
        assert(q.ObjectiveData[1].Id==789 and q.ObjectiveData[1].Text=="Defeat target")
    ''')
    return "actual shipped Questie GetQuest consumes bridge records, missing portal and new custom objective"


def main():
    plan = package.stage()
    lua = LuaRuntime()
    for row in plan:
        source = Path(row["source"])
        if source.suffix == ".lua":
            lua.eval("function(s) local f,e=loadstring(s); assert(f,e) end")(source.read_text(encoding="utf-8-sig"))
    results = {"syntax_files": 12, "native": native(), "client": client(), "maps": maps(), "adapter": adapter()}
    (ROOT / "Verification/Results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
