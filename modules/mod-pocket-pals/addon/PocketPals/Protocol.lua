local ADDON_NAME, ns = ...

-- PBAT1 is intentionally compact: every complete payload stays below 230 bytes.
-- PROTOCOL.md contains the authoritative v7 wire contract.
local Protocol = {
    PREFIX = "PBAT1",
    VERSION = 7,
    MAX_PAYLOAD = 230,
    state = "checking",
    requestId = 0,
    masterEnabled = false,
    features = { wild = false, trainer = false, pvp = false, evolution = false, learnIdentity = false, branchEvolution = false, team = false, resources = false },
}
ns.Protocol = Protocol

local minimumReplyFields = {
    -- Field 5 is the authoritative active battle id in the matching v7 module.
    -- Keep four-field parsing during staged upgrades; Core falls back to SYNC.
    HELLO = 4,
    PROFILE = 10,
    PET = 12,
    TEAM = 4,
    EVOCHOICE = 6,
    EVOLVED = 6,
    MOVES = 7,
    GEAR = 6,
    GEARITEM = 8,
    GEARITEMS_END = 2,
    LEARN = 5,
    POTION = 8,
    POTIONS_END = 2,
    RECOVERED = 4,
    OK = 3,
    ERR = 4,
    OFFER = 4,
    BEGIN = 4,
    STATE = 27,
    BTEAM = 13,
    FORCESWAP = 4,
    TURN = 4,
    LOCKED = 4,
    EVT = 8,
    END = 14,

    -- Parse-only compatibility with the short-lived pre-v1 grammar.
    WELCOME = 4,
    OWNED = 4,
    INVITE = 4,
    INVITE_STATUS = 3,
    BATTLE = 22,
    EVENT = 14,
    TICK = 9,
    CAPTURE = 9,
}

local function Print(message)
    if DEFAULT_CHAT_FRAME then
        DEFAULT_CHAT_FRAME:AddMessage("|cff8dd7ffPocketPals:|r " .. tostring(message))
    end
end

local function Split(message)
    local fields = {}
    local textValue = tostring(message or "") .. "|"
    for field in string.gmatch(textValue, "(.-)|") do
        fields[#fields + 1] = field
    end
    return fields
end

local function ShortName(name)
    return string.lower(string.match(tostring(name or ""), "^[^-]+") or "")
end

local function IsSelf(sender)
    local playerName = UnitName("player")
    return playerName and ShortName(sender) == ShortName(playerName)
end

local function SetState(newState, reason)
    if Protocol.state == newState and Protocol.stateReason == reason then return end
    Protocol.state = newState
    Protocol.stateReason = reason
    if ns.OnServerStatusChanged then ns.OnServerStatusChanged(newState, reason) end
end

local function StopHandshakeTimer()
    if Protocol.timerFrame then Protocol.timerFrame:SetScript("OnUpdate", nil) end
    Protocol.handshakeDeadline = nil
end

local function StartHandshakeTimer()
    if not Protocol.timerFrame then Protocol.timerFrame = CreateFrame("Frame") end
    Protocol.handshakeDeadline = GetTime() + 2.5
    Protocol.timerFrame:SetScript("OnUpdate", function(self)
        if not Protocol.handshakeDeadline then
            self:SetScript("OnUpdate", nil)
        elseif GetTime() >= Protocol.handshakeDeadline then
            Protocol.handshakeDeadline = nil
            self:SetScript("OnUpdate", nil)
            if Protocol.state ~= "online" then SetState("practice", "No PBAT1 server reply") end
        end
    end)
end

local function CleanField(value)
    local textValue = tostring(value == nil and "" or value)
    return string.gsub(textValue, "[|\r\n]", " ")
end

local function DispatchMessage(operation, fields, message)
    if not ns.OnProtocolMessage then return end
    local ok, errorText = pcall(ns.OnProtocolMessage, operation, fields, message)
    if not ok then Print("Could not process a server reply: " .. tostring(errorText)) end
end

local function SendPayload(payload)
    if #payload > Protocol.MAX_PAYLOAD then
        Print("Refused an oversized PBAT1 message (" .. #payload .. " bytes).")
        return false
    end
    local playerName = UnitName("player")
    if not playerName or playerName == "" or type(SendAddonMessage) ~= "function" then return false end
    return pcall(SendAddonMessage, Protocol.PREFIX, payload, "WHISPER", playerName)
end

function Protocol:IsOnline()
    return self.state == "online"
end

function Protocol:IsPractice()
    return self.state == "practice"
end

function Protocol:GetState()
    return self.state, self.stateReason
end

function Protocol:Hello()
    self.requestId = 0
    self.masterEnabled = false
    self.features.wild = false
    self.features.trainer = false
    self.features.pvp = false
    self.features.evolution = false
    self.features.learnIdentity = false
    self.features.branchEvolution = false
    self.features.team = false
    self.features.resources = false
    SetState("checking", nil)
    local sent = SendPayload("HELLO|0")
    if sent then
        StartHandshakeTimer()
    else
        StopHandshakeTimer()
        SetState("practice", "Addon messages unavailable")
    end
    return sent and "0" or nil
end

function Protocol:Request(operation, ...)
    operation = string.upper(CleanField(operation))
    if operation == "" or operation == "HELLO" then return nil end
    self.requestId = self.requestId + 1
    local request = tostring(self.requestId)
    local fields = { operation, request }
    for index = 1, select("#", ...) do
        fields[#fields + 1] = CleanField(select(index, ...))
    end
    if not SendPayload(table.concat(fields, "|")) then return nil end
    return request
end

function Protocol:RequestProfile()
    return self:Request("PROFILE")
end

function Protocol:HandleMessage(prefix, message, channel, sender)
    if prefix ~= self.PREFIX or channel ~= "WHISPER" or not IsSelf(sender) then return false end
    if type(message) ~= "string" or #message == 0 or #message > self.MAX_PAYLOAD then return false end

    local fields = Split(message)
    local operation = string.upper(fields[1] or "")
    local minimum = minimumReplyFields[operation]
    if not minimum or #fields < minimum then return false end


    if operation == "HELLO" or operation == "WELCOME" then
        StopHandshakeTimer()
        local version = tonumber(fields[3]) or 0
        if version ~= self.VERSION then
            SetState("practice", "PBAT1 version mismatch")
            Print("Server protocol version " .. version .. " is not supported by this addon.")
            return true
        end
        local flags = fields[4] or "-"
        self.masterEnabled = flags ~= "-"
        self.features.wild = string.find(flags, "W", 1, true) ~= nil
        self.features.trainer = string.find(flags, "T", 1, true) ~= nil
        self.features.pvp = string.find(flags, "P", 1, true) ~= nil
        self.features.evolution = string.find(flags, "V", 1, true) ~= nil
        self.features.learnIdentity = string.find(flags, "Q", 1, true) ~= nil
        self.features.branchEvolution = string.find(flags, "B", 1, true) ~= nil
        self.features.team = string.find(flags, "S", 1, true) ~= nil
        self.features.resources = string.find(flags, "R", 1, true) ~= nil
        if not self.masterEnabled then
            SetState("practice", "PocketPals is disabled on this server")
            -- Core still needs the authoritative idle battle id to discard a
            -- stale pre-disable battle, but must not request a profile.
            DispatchMessage(operation, fields, message)
            return true
        end
    elseif operation == "ERR" and string.upper(fields[3] or "") == "DISABLED" then
        -- Config reloads do not push a new HELLO. Treat the first authoritative
        -- DISABLED error as a sticky server-state transition, while still
        -- forwarding it so Core releases the exact request that triggered it.
        StopHandshakeTimer()
        self.masterEnabled = false
        SetState("practice", "PocketPals is disabled on this server")
        DispatchMessage(operation, fields, message)
        return true
    elseif not self.masterEnabled then
        -- A disabled/version-mismatched HELLO is authoritative for this
        -- session. Ignore delayed battle/profile frames so they cannot flip
        -- the addon back online or resurrect a stale server battle.
        return true
    end

    StopHandshakeTimer()
    SetState("online", nil)

    DispatchMessage(operation, fields, message)
    return true
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("ADDON_LOADED")
eventFrame:RegisterEvent("PLAYER_LOGIN")
eventFrame:RegisterEvent("CHAT_MSG_ADDON")
eventFrame:SetScript("OnEvent", function(_, event, ...)
    if event == "ADDON_LOADED" then
        local loadedName = ...
        if loadedName == ADDON_NAME and type(RegisterAddonMessagePrefix) == "function" then
            pcall(RegisterAddonMessagePrefix, Protocol.PREFIX)
        end
    elseif event == "PLAYER_LOGIN" then
        Protocol:Hello()
    elseif event == "CHAT_MSG_ADDON" then
        Protocol:HandleMessage(...)
    end
end)
