"""Reproduce quest 12757's actual GetQuest failure under Lua 5.1 and verify its guard."""
from pathlib import Path
import hashlib
import json
import sys

sys.path.insert(0, r"G:\Codex_Workspace\DeploymentArtifacts\NPCBotPaperdoll_Refresh_20261002-021038\python")
from lupa.lua51 import LuaRuntime, LuaError

ROOT = Path(r"G:\WoW Stuff\Tools-master\Questie_Server_Bridge_20261009")
CLIENT = Path(r"G:\WoW Stuff\ChromieCraft_3.3.5a\Interface\AddOns\Questie-335")


def fixture(source):
    lua = LuaRuntime(unpack_returned_tuples=True)
    assert lua.eval("_VERSION") == "Lua 5.1"
    lua.eval("function(s) local f,e=loadstring(s); assert(f,e) end")(source)
    lua.execute('''
        QuestieDB = {}
        Questie = { Debug = function() end }
        QuestieLib = { GetTbcLevel = function() return 55,55 end }
        QuestieCorrections = { hiddenQuests = {} }
        _QuestieDB = { questCache = {} }
        _QuestieQuest = { objectiveSpawnListCallTable = { object = function() return nil end } }
        _GetIconScale = function() return 1 end
        _IsComplete = function() return false end
        bitband = function() return 0 end
        rawdata = { [1]="Scarlet Armies Approach...", [2]={{}}, [3]={{}}, [4]=55, [5]=55,
            [6]=0, [7]=32, [8]={}, [10]={}, [11]=39654, [13]={12756}, [17]=-372, [23]=128,
            [24]=0, [29]={{nil,17,"Use the Portal to Acherus",0,{{"object",191155}}}} }
        QuestieDB.QueryQuest = function() return rawdata end
    ''')
    keys = (CLIENT / "Database/questDB.lua").read_text()
    lua.execute("QuestieDB.questKeys = " + keys.split("QuestieDB.questKeys = ", 1)[1].split(
        "QuestieDB.questKeysReversed", 1)[0])
    body = source.split("function QuestieDB.GetQuest(", 1)[1].split("QuestieDB._CreatureLevelCache", 1)[0]
    lua.execute("function QuestieDB.GetQuest(" + body)
    return lua


def main():
    plan = json.loads((ROOT / "Hotfix/Plan.json").read_text())
    cases = 0
    for row in plan:
        original = fixture(Path(row["before"]).read_text())
        try:
            original.execute("QuestieDB.GetQuest(12757)")
            raise AssertionError("Reported pairs(nil) failure did not reproduce")
        except LuaError as error:
            assert "table expected, got nil" in str(error)
        source = Path(row["candidate"]).read_text()
        for mode in ("missing_object", "unknown_provider", "empty_references", "valid_spawn"):
            lua = fixture(source)
            if mode == "unknown_provider":
                lua.execute('rawdata[29][1][5][1][1] = "futureType"')
            elif mode == "empty_references":
                lua.execute("rawdata[29][1][5] = {}")
            elif mode == "valid_spawn":
                lua.execute('''_QuestieQuest.objectiveSpawnListCallTable.object = function()
                    return {portal={Name="Portal", Spawns={[4298]={{20,30}}}, Icon=1}} end''')
            lua.execute("quest = QuestieDB.GetQuest(12757); assert(quest.Id == 12757)")
            if mode == "valid_spawn":
                lua.execute("assert(quest.SpecialObjectives[1].spawnList.portal.Icon == 17)")
            cases += 1
        assert hashlib.sha256(Path(row["candidate"]).read_bytes()).hexdigest() == row["sha256"]
    (ROOT / "Hotfix/Tests.json").write_text(json.dumps(dict(passed=True, lua_version="Lua 5.1",
        original_failures_reproduced=len(plan), fixed_cases=cases, candidate_hashes=[r["sha256"] for r in plan]),
        indent=2) + "\n")
    print(f"PASS: {len(plan)} original crashes reproduced; {cases} guarded/matching-marker cases passed")


if __name__ == "__main__":
    main()
