"""Exercise the real ElvUI Lua 5.1 handlers with a mocked WoW API."""
import sys
from prepare import OUT, FILES

sys.path.insert(0, str(OUT / "runtime"))
from lupa.lua51 import LuaRuntime

HARNESS = r'''
UF = {db = {smartRaidFilter = true, units = {}}, instanceMapIDs = {[402] = 40},
      headerFunctions = {}, headerstoload = {}}
E = {Libs = {LSM = {}}}
function E:GetModule() return UF end
function E:Round(n) return math.floor(n + 0.5) end
function E:StringTitle(s) return s:gsub('^%l', string.upper) end
function E:EnableMover() end
function E:DisableMover() end
local ns = {oUF = {}}
engine = {E, {}, {}, {}, {}}
function GetInstanceInfo() return 'Onyxia', state.kind, 3, '10 Heroic', state.capacity end
function GetCurrentMapAreaID() return state.map end
function GetNumRaidMembers() return state.members end
function GetRaidRosterInfo(i) return 'member'..i, 0, state.subgroup or math.ceil(i / 5) end
function InCombatLockdown() return state.combat end
function RegisterStateDriver(frame, attribute, value)
  assert(not state.combat, 'Protected mutation in combat')
  frame.driver = value
  if frame.groupName == 'raid40' then frame.shown = state.members >= 26
  else frame.shown = state.members >= 6 and state.members <= 25 end
end
function UnregisterStateDriver(frame) assert(not state.combat); frame.driver = nil end
function frame(group)
  return {groupName = group, groups = {}, mover = {GetName = function() return 'mover' end},
    numGroups = 0, events = {},
    Show = function(self) assert(not state.combat); self.shown = true end,
    Hide = function(self) assert(not state.combat); self.shown = false end,
    RegisterEvent = function(self, event) self.events[event] = true end,
    UnregisterEvent = function(self, event) self.events[event] = nil end}
end
function UF:CreateHeader() return frame('child') end
function UF:RegisterEvent(event) self.pending = event end
function setup(kind, capacity, members, subgroup, map)
  state = {kind = kind, capacity = capacity, members = members, subgroup = subgroup, map = map or 0}
  for _, group in ipairs({'raid', 'raid40'}) do
    UF.db.units[group] = {enable = true, numGroups = group == 'raid' and 5 or 8, visibility = group}
    UF[group] = frame(group)
    UF[group].db = UF.db.units[group]
    _G[group == 'raid' and 'ElvUF_Raid' or 'ElvUF_Raid40'] = UF[group]
    UF.headerFunctions[group] = {
      Configure_Groups = function() end, AdjustVisibility = function() end,
      Update = function(_, holder)
        if group == 'raid' then UF.RaidSmartVisibility(holder) else UF.Raid40SmartVisibility(holder) end
      end}
  end
end
function refresh()
  UF.RaidSmartVisibility(UF.raid, 'ZONE_CHANGED_NEW_AREA')
  UF.Raid40SmartVisibility(UF.raid40, 'ZONE_CHANGED_NEW_AREA')
  UF:CreateAndUpdateHeaderGroup('raid', nil, nil, true)
  UF:CreateAndUpdateHeaderGroup('raid40', nil, nil, true)
end
'''


def runtime(folder):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(HARNESS)
    sources = {relative: (OUT / folder / relative).read_text(encoding="utf-8") for relative in FILES}
    # Syntax check entire files, not only extracted functions.
    for relative, source in sources.items():
        lua.eval("function(s) assert(loadstring(s)) end")(source)
    main = sources[FILES[0]]
    if "function UF:GetSmartRaidCapacity()" in main:
        helper = main.split("function UF:GetSmartRaidCapacity()", 1)[1].split("UF.headerGroupBy", 1)[0]
        lua.execute("function UF:GetSmartRaidCapacity()" + helper)
    group = main.split("function UF:CreateAndUpdateHeaderGroup(", 1)[1].split("function UF:PLAYER_REGEN_ENABLED", 1)[0]
    lua.execute("local E = E; local UF = UF; local tinsert = table.insert; local ElvUF = {}; "
                "function UF:CreateAndUpdateHeaderGroup(" + group)
    for relative in FILES[1:]:
        lua.eval("function(s) assert(loadstring(s))('ElvUI', {unpack(engine), oUF = {}}) end")(sources[relative])
    return lua


def verify():
    original = runtime("original")
    original.execute("setup('raid', 40, 25); refresh(); assert(not UF.raid.shown and not UF.raid40.shown)")
    lua = runtime("candidate")
    cases = [
        ("40-slot custom Onyxia, 25 roster", "setup('raid', 40, 25); refresh(); assert(UF.raid40.shown and not UF.raid.shown); assert(UF.raid40.driver == nil)"),
        ("10hc capacity, 25 roster", "setup('raid', 10, 25); refresh(); assert(UF.raid.shown and UF.raid.numGroups == 5 and not UF.raid40.shown)"),
        ("Sparse subgroup 8", "setup('raid', 10, 25, 8); refresh(); assert(UF.raid40.shown and UF.raid40.numGroups == 8)"),
        ("Normal ten", "setup('raid', 10, 10); refresh(); assert(UF.raid.shown and UF.raid.numGroups == 2)"),
        ("Normal twenty-five", "setup('raid', 25, 25); refresh(); assert(UF.raid.shown and UF.raid.numGroups == 5)"),
        ("Classic forty", "setup('raid', 40, 40); refresh(); assert(UF.raid40.shown and UF.raid40.numGroups == 8)"),
        ("Battleground override", "setup('pvp', 10, 25, nil, 402); refresh(); assert(UF.raid40.shown)"),
        ("Missing capacity", "setup('raid', nil, 25); refresh(); assert(UF.raid.shown and UF.raid.numGroups == 5)"),
        ("Exit restores profile", "setup('raid', 40, 25); refresh(); state.kind = 'none'; refresh(); assert(UF.raid.shown and not UF.raid40.shown and UF.raid.driver == 'raid')"),
        ("Combat defers", "setup('raid', 40, 25); state.combat = true; refresh(); assert(UF.raid.events.PLAYER_REGEN_ENABLED); state.combat = false; UF.Raid40SmartVisibility(UF.raid40, 'PLAYER_REGEN_ENABLED'); assert(UF.raid40.shown and not UF.raid40.events.PLAYER_REGEN_ENABLED)"),
        ("Roster growth", "setup('raid', 10, 10); refresh(); state.members = 25; UF.RaidSmartVisibility(UF.raid, 'RAID_ROSTER_UPDATE'); assert(UF.raid.numGroups == 5)"),
        ("Smart filter disabled", "setup('raid', 40, 25); UF.db.smartRaidFilter = false; refresh(); assert(UF.raid.shown and not UF.raid40.shown); UF.db.smartRaidFilter = true"),
        ("Disable previously forced layout", "setup('raid', 40, 25); refresh(); UF.db.smartRaidFilter = false; refresh(); assert(UF.raid.shown and not UF.raid40.shown and UF.raid40.driver == 'raid40'); UF.db.smartRaidFilter = true"),
    ]
    for name, code in cases:
        lua.execute(code)
        print("PASS", name)
    print("PASS original regression reproduced; all three full files parse as Lua 5.1")


if __name__ == "__main__":
    verify()
