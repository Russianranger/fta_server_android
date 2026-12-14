local server, client = ...
local registered, logout, handlers = {}, nil, nil
local now, accepted = 100, 0
local sent = {}
AIO = {
    AddHandlers = function(name, value) assert(name == "ZoneSelector"); handlers = value end,
    Handle = function(...) sent[#sent + 1] = {...} end,
}
function GetGameTime() return now end
function RegisterCreatureGossipEvent(entry, event, callback)
    assert(event == 1 and not registered[entry]); registered[entry] = callback
end
function RegisterPlayerEvent(event, callback) assert(event == 4); logout = callback end
assert(loadstring(server))()
local destinations = {
    [0] = {{0, -8944.69}, {0, -6230.69}, {1, 10310.54}, {530, -3962.51}},
    [1] = {{1, -618.49}, {0, 1676.71}, {1, -2919.59}, {530, 10349.60}},
}
local player = {level = 1, team = 0, entry = 750002, busy = false, near = true, teleports = 0}
function player:GetGUIDLow() return 1 end
function player:GetLevel() return self.level end
function player:GetTeam() return self.team end
function player:GetLevelingChallengeState() return {level = self.level, busy = self.busy} end
function player:GetNearestCreature(range, entry)
    assert(range == 8)
    return self.near and entry == self.entry and {} or nil
end
function player:Teleport(...) self.teleports = self.teleports + 1; self.last = {...} end
function player:SendBroadcastMessage(text) self.message = text end
local function open(entry)
    player.entry = entry
    assert(registered[entry])(1, player, {GetEntry = function() return entry end})
    assert(sent[#sent][2] == "ZoneSelector" and sent[#sent][3] == "ShowUI")
    assert(#sent[#sent][4] == 4)
end
local function denied(index)
    local before = player.teleports
    handlers.SelectZone(player, index)
    assert(player.teleports == before, "Unexpected teleport")
end
for entry = 750002, 750009 do
    for team = 0, 1 do
        player.team = team
        for level = 1, 80 do
            player.level = level
            for index, expected in ipairs(destinations[team]) do
                open(entry)
                local before = player.teleports
                handlers.SelectZone(player, index)
                assert(player.teleports == before + 1)
                assert(player.last[1] == expected[1] and player.last[2] == expected[2])
                assert(#player.last == 5)
                accepted = accepted + 1
                denied(index)
            end
        end
    end
end
local count = 0
for _ in pairs(registered) do count = count + 1 end
assert(count == 8 and logout)
denied(1)
open(750009); now = now + 31; denied(1)
open(750009); player.near = false; denied(1); player.near = true
open(750009); player.entry = 750002; denied(1)
open(750002); player.busy = true; denied(1); player.busy = false
for _, index in ipairs({0, 5, -1, 1.5, "1", false, {}, math.huge, -math.huge, 0/0}) do
    open(750002); denied(index)
end
open(750002); denied(nil)
open(750002); logout(4, player); denied(1)
assert(not player.message:find("level 1", 1, true))

-- Exercise the UI methods actually used by the selector, including its existing challenge page.
local function object(name)
    local result = {name = name, scripts = {}, enabled = true, shown = false, lines = {}}
    return setmetatable(result, {__index = function(self, method)
        if method == "CreateTexture" or method == "CreateFontString" then return function() return object() end end
        if method == "SetScript" then return function(_, event, callback) self.scripts[event] = callback end end
        if method == "SetText" then return function(_, text) self.text = text end end
        if method == "Enable" or method == "Disable" then
            return function() self.enabled = method == "Enable" end
        end
        if method == "Show" or method == "Hide" then return function() self.shown = method == "Show" end end
        if method == "GetName" then return function() return self.name end end
        if method == "GetHeight" then return function() return 900 end end
        if method == "GetWidth" then return function() return 1600 end end
        if method == "AddLine" then return function(_, text) self.lines[#self.lines + 1] = text end end
        return function() end
    end})
end
function CreateFrame(kind, name)
    local frame = object(name)
    if name then _G[name] = frame end
    return frame
end
UIParent, GameTooltip = object(), object()
UISpecialFrames, StaticPopupDialogs, SlashCmdList = {}, {}, {}
tinsert = table.insert
AIO.AddAddon = function() return false end
assert(loadstring(client))()
local function state(level, campaign)
    local s = {level = level, campaign = campaign, loaded = true, enabled = true, busy = false,
        revision = 1, active = 0, mastery = 0, fullStackTier = 0, reserve = "0", campaigns = {}}
    for i = 1, 3 do
        s.campaigns[i] = {selected = 0, eligible = 0, failed = 0, forfeited = 0, completed = 0,
            stackTier = 0, hunterDefeats = 0, started = false, closed = false}
    end
    return s
end
local zones = {{name = "Northshire"}, {name = "Coldridge"}, {name = "Shadowglen"}, {name = "Ammen Vale"}}
handlers.ShowUI(nil, zones, state(80, 4))
assert(ZoneSelectorFrame.zoneTab.enabled and #ZoneSelectorFrame.zoneButtons == 4)
for index, button in ipairs(ZoneSelectorFrame.zoneButtons) do
    button.scripts.OnEnter(button)
    assert(GameTooltip.lines[#GameTooltip.lines]:find("any level", 1, true))
    button.scripts.OnClick()
    assert(sent[#sent][1] == "ZoneSelector" and sent[#sent][2] == "SelectZone" and sent[#sent][3] == index)
end
for _, case in ipairs({{1, 1, true}, {50, 1, false}, {60, 2, true}, {65, 2, false},
                       {70, 3, true}, {75, 3, false}, {80, 4, false}}) do
    handlers.ChallengeSnapshot(nil, state(case[1], case[2]), true)
    for _, row in ipairs(ZoneSelectorFrame.rows) do assert(row.toggle.enabled == case[3]) end
    assert(ZoneSelectorFrame.zoneTab.enabled)
end
return accepted
