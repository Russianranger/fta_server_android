local AIO = AIO or require("AIO")

local NPC_IDS = {750002, 750003, 750004, 750005, 750006, 750007, 750008, 750009}
local sessions = {}
local requests = {}
local zones = {
    Alliance = {
        {name = "Northshire Valley", map = 0, x = -8944.69, y = -125.51, z = 83.37, o = 5.31,
            image = "Interface/Buttons/Northshire_Valley"},
        {name = "Coldridge Valley", map = 0, x = -6230.69, y = 327.82, z = 382.91, o = 0.71,
            image = "Interface/Buttons/Coldridge_Valley"},
        {name = "Shadowglen", map = 1, x = 10310.54, y = 832.44, z = 1326.42, o = 5.29,
            image = "Interface/Buttons/Shadowglen"},
        {name = "Ammen Vale", map = 530, x = -3962.51, y = -13931.58, z = 100.48, o = 1.86,
            image = "Interface/Buttons/Ammen_Vale"},
    },
    Horde = {
        {name = "Valley of Trials", map = 1, x = -618.49, y = -4253.93, z = 38.66, o = 0.05,
            image = "Interface/Buttons/Valley_of_Trials"},
        {name = "Deathknell", map = 0, x = 1676.71, y = 1678.31, z = 121.67, o = 2.70,
            image = "Interface/Buttons/Deathknell"},
        {name = "Red Cloud Mesa", map = 1, x = -2919.59, y = -257.46, z = 52.94, o = 0,
            image = "Interface/Buttons/Red_Cloud_Mesa"},
        {name = "Sunstrider Isle", map = 530, x = 10349.60, y = -6357.29, z = 33.40, o = 5.46,
            image = "Interface/Buttons/Sunstrider_Isle"},
    }
}

local function Integer(value, minimum, maximum)
    return type(value) == "number" and value == value and value % 1 == 0
        and value >= minimum and value <= maximum
end

local function Snapshot(player, show)
    AIO.Handle(player, "ZoneSelector", "ChallengeSnapshot", player:GetLevelingChallengeState(), show == true)
end

local function Throttle(player)
    local guid = player:GetGUIDLow()
    local now = GetGameTime()
    local request = requests[guid]
    if not request or request.second ~= now then
        request = {second = now, count = 0}
        requests[guid] = request
    end
    if request.count >= 11 then return false end
    request.count = request.count + 1
    return true
end

local handlers = {}
function handlers.SelectZone(player, index)
    if not Integer(index, 1, 4) then return end
    local session = sessions[player:GetGUIDLow()]
    local snapshot = player:GetLevelingChallengeState()
    local npc = session and player:GetNearestCreature(8, session.entry)
    if not session or session.expires < GetGameTime() or not npc or snapshot.busy then
        player:SendBroadcastMessage("Speak to an adventure guide while out of combat to choose a starting zone.")
        return
    end
    local faction = player:GetTeam() == 0 and "Alliance" or "Horde"
    local target = zones[faction][index]
    sessions[player:GetGUIDLow()] = nil
    player:Teleport(target.map, target.x, target.y, target.z, target.o)
end

function handlers.GetChallenges(player)
    if Throttle(player) then Snapshot(player, true) end
end

function handlers.ToggleChallenge(player, id, enabled, revision, confirmed)
    if not Integer(id, 1, 9) or type(enabled) ~= "boolean" or type(confirmed) ~= "boolean"
        or not Integer(revision, 1, 4294967295) then return end
    if not Throttle(player) then return end
    player:SetLevelingChallenge(id, enabled, revision, confirmed)
    Snapshot(player, false)
end

function handlers.StartCampaign(player, revision)
    if not Integer(revision, 1, 4294967295) or not Throttle(player) then return end
    player:StartLevelingChallengeCampaign(revision)
    Snapshot(player, false)
end

function handlers.ClaimReserve(player)
    if not Throttle(player) then return end
    player:ClaimLevelingChallengeReserve()
    Snapshot(player, false)
end

AIO.AddHandlers("ZoneSelector", handlers)

local function OnGossipHello(event, player, creature)
    sessions[player:GetGUIDLow()] = {expires = GetGameTime() + 30, entry = creature:GetEntry()}
    local faction = player:GetTeam() == 0 and "Alliance" or "Horde"
    AIO.Handle(player, "ZoneSelector", "ShowUI", zones[faction], player:GetLevelingChallengeState())
end

local function OnLogout(event, player)
    local guid = player:GetGUIDLow()
    sessions[guid] = nil
    requests[guid] = nil
end

for _, entry in ipairs(NPC_IDS) do
    RegisterCreatureGossipEvent(entry, 1, OnGossipHello)
end
RegisterPlayerEvent(4, OnLogout)
