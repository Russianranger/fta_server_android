"""Exercise actual Questie Lua 5.1 scale and queue code against the reported missing-map case."""
from pathlib import Path
import json
import sys

sys.path.insert(0, r'G:\Codex_Workspace\DeploymentArtifacts\NPCBotPaperdoll_Refresh_20261002-021038\python')
from lupa.lua51 import LuaRuntime, LuaError
import apply_fix as fix

PREFIX = '''
QuestieMap = { utils = { SetDrawOrder = function() end } }
Questie = { db = { profile = { globalScale = 0.7, globalTownsfolkScale = 0.8 } } }
TestMapQueue = {}
TestMinimapQueue = {}
TestMapFrames = {}
local mapDrawQueue, minimapDrawQueue = TestMapQueue, TestMinimapQueue
local tremove, tunpack = table.remove, unpack
mapId = 42
mapInfo = { mapType = 3 }
mapInfoCalls = 0
C_Map = { GetMapInfo = function(id) mapInfoCalls = mapInfoCalls + 1; return mapInfo end }
HBDPins = {
    worldmapProvider = { GetMap = function() return { GetMapID = function() return mapId end } end },
    AddWorldMapIconMap = function() worldDraws = worldDraws + 1 end,
    AddMinimapIconMap = function() minimapDraws = minimapDraws + 1 end,
}
worldDraws, minimapDraws = 0, 0
function TestFill()
    for i = 1, 36 do
        local frame = { data = { IconScale = 1 },
            SetSize = function(self, width, height) self.width, self.height = width, height end }
        TestMapFrames[i] = frame
        TestMapQueue[i] = { 'owner', frame, mapId, 0.5, 0.5 }
        TestMinimapQueue[i] = { 'owner', { data = {} }, mapId, 0.5, 0.5 }
    end
end
'''


def fixture(source):
    scale = source.split('function QuestieMap.GetScaleValue()', 1)[1].split(
        '\nfunction QuestieMap:ProcessShownMinimapIcons()', 1)[0]
    queue = source.split('function QuestieMap.ProcessQueue()', 1)[1].split('\n-- Show NPC on map', 1)[0]
    lua = LuaRuntime(unpack_returned_tuples=True)
    assert lua.eval('_VERSION') == 'Lua 5.1'
    lua.eval('function(source) local f, e = loadstring(source); assert(f, e) end')(source)
    lua.execute(PREFIX + '\nfunction QuestieMap.GetScaleValue()' + scale +
                '\nfunction QuestieMap.ProcessQueue()' + queue)
    return lua


def main():
    plan = json.loads((fix.EVIDENCE / 'Plan.json').read_text(encoding='utf-8'))
    checks = []
    for row in plan['files']:
        before = Path(row['before']).read_bytes()
        after = Path(row['candidate']).read_bytes()
        assert fix.sha(after) == row['sha256'] and fix.patch(before) == after
        assert fix.patch(after) == after
        old = fixture(before.decode('utf-8').replace('\r\n', '\n'))
        old.execute('mapInfo = nil; TestFill()')
        try:
            old.execute('QuestieMap.ProcessQueue()')
            raise AssertionError('Original regression did not reproduce')
        except LuaError as error:
            assert 'mapInfo' in str(error)
        assert old.eval('#TestMapQueue') == old.eval('#TestMinimapQueue') == 36
        checks.append('Reproduced original nil-mapInfo failure with both 36-entry queues blocked')
        source = after.decode('utf-8').replace('\r\n', '\n')
        scenarios = (
            ('mapInfo = nil', 1),
            ('mapInfo = false', 1),
            ('mapInfo = {}', 1),
            ('mapId = nil', 1),
            ('C_Map = nil', 1),
            ('C_Map = {}', 1),
            ('HBDPins = nil', 1),
            ('HBDPins.worldmapProvider = nil', 1),
            ('HBDPins.worldmapProvider.GetMap = nil', 1),
            ('HBDPins.worldmapProvider.GetMap = function() return nil end', 1),
            ('HBDPins.worldmapProvider.GetMap = function() return {} end', 1),
            ('mapInfo = {mapType = 0}', 0.85),
            ('mapInfo = {mapType = 1}', 0.85),
            ('mapInfo = {mapType = 2}', 0.9),
            ('mapInfo = {mapType = 3}', 1),
            ('mapInfo = {mapType = 4}', 1),
            ('mapInfo = {mapType = 5}', 1),
        )
        for setup, expected in scenarios:
            lua = fixture(source)
            lua.execute(setup)
            assert lua.eval('QuestieMap.GetScaleValue()') == expected, setup
        checks.append('17 scale cases preserve known scales and handle missing map/provider/API data')
        for map_type, expected in ((None, 1), (0, 0.85), (1, 0.85), (2, 0.9), (3, 1)):
            lua = fixture(source)
            lua.execute('mapInfo = nil' if map_type is None else f'mapInfo = {{mapType = {map_type}}}')
            lua.execute('TestFill(); QuestieMap.ProcessQueue()')
            assert lua.eval('#TestMapQueue') == lua.eval('#TestMinimapQueue') == 12
            assert lua.eval('worldDraws') == lua.eval('minimapDraws') == 24
            lua.execute('QuestieMap.ProcessQueue()')
            assert lua.eval('#TestMapQueue') == lua.eval('#TestMinimapQueue') == 0
            assert lua.eval('worldDraws') == lua.eval('minimapDraws') == 36
            assert abs(lua.eval('TestMapFrames[1].width') - 16 * 0.7 * expected) < 0.00001
            assert lua.eval('TestMapFrames[1]._loaded') is True
        checks.append('Five actual queue scenarios drain both 36-entry queues in two ticks without errors')
        lua = fixture(source)
        lua.execute('mapInfo = nil')
        assert lua.eval('QuestieMap.GetScaleValue()') == 1
        lua.execute('mapInfo = {mapType = 2}')
        assert lua.eval('QuestieMap.GetScaleValue()') == 0.9
        lua.execute('mapInfoCalls = 0; QuestieMap.ProcessQueue()')
        assert lua.eval('mapInfoCalls') == 0
        checks.append('Temporary fallback recovers normal scaling; empty queues do not query map data')
    result = {'passed': True, 'lua_version': 'Lua 5.1', 'checks': checks,
              'candidate_hashes': [row['sha256'] for row in plan['files']], 'gameplay_verified': False}
    fix.save(fix.EVIDENCE / 'Tests.json', result)
    print('Passed actual Lua 5.1 regression, known-scale, queue-drain and recovery checks for all three candidates.')


if __name__ == '__main__':
    main()
