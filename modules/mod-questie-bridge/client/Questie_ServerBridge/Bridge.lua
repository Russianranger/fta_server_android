-- All network content is AceSerializer data. Never execute received text as Lua.
if FTAQuestieBridge then return end
local B = { connected = false, available = {}, records = {Q={}, N={}, O={}, I={}}, requests = {}, queue = {} }
FTAQuestieBridge = B
local PREFIX, PROTOCOL = "FTAQuest", 1
local serializer = LibStub("AceSerializer-3.0")
local DB = QuestieLoader:ImportModule("QuestieDB")
local ZoneDB = QuestieLoader:ImportModule("ZoneDB")
local QQ = QuestieLoader:ImportModule("QuestieQuest")
local Player = QuestieLoader:ImportModule("QuestiePlayer")
local Log = QuestieLoader:ImportModule("QuestLogCache")
local Available = QuestieLoader:ImportModule("AvailableQuests")
local frame = CreateFrame("Frame")
local nonce, sequence = math.random(1, 2000000000), 0
local queued, partial, stamps = {}, {}, {}
local originalPointers, queries = {}, {}
local names = { Q="Quest", N="NPC", O="Object", I="Item" }
local now, nextSend, nextHello, dirtyAt, changedAt = 0, 0, 0, nil, nil
local wantCatalog, catalogAt, currentArea, viewArea = true, 0, nil, nil
local nextCatalogRefresh = 0
local catalog = {}
local initialized = false
local pendingCount = 0
local refreshCount = 0
local lastPulse = 0

local function Copy(value)
    if type(value) ~= "table" then return value end
    local result = {}
    for key, child in pairs(value) do result[key] = Copy(child) end
    return result
end

local function Equal(a, b)
    if type(a) ~= type(b) then return false end
    if type(a) ~= "table" then return a == b end
    for key, value in pairs(a) do if not Equal(value, b[key]) then return false end end
    for key in pairs(b) do if a[key] == nil then return false end end
    return true
end

local function Dirty()
    dirtyAt, changedAt = dirtyAt or now, now
end

local function ValidId(value)
    return type(value) == "number" and value > 0 and value < 10000000 and value == math.floor(value)
end

local function Key(kind, id, page)
    return kind .. ":" .. id .. ":" .. (page or 0)
end

function B:Request(kind, id, page, priority)
    id, page = id or 0, page or 0
    if kind ~= "H" and not self.connected then return end
    if kind ~= "H" and kind ~= "M" and kind ~= "C" and not ValidId(id) then return end
    local key = Key(kind, id, page)
    if queued[key] or #self.queue >= 512 then return end
    local request = {kind=kind, id=id, page=page, key=key, tries=0}
    queued[key] = true
    if priority then table.insert(self.queue, 1, request) else table.insert(self.queue, request) end
end

local function EmptyRecord(kind, id)
    if kind == "Q" then
        return {name="Quest " .. id, requiredLevel=0, questLevel=0, requiredRaces=0, requiredClasses=0,
            startedBy={{}, {}, {}}, finishedBy={{}, {}}, objectivesText={}, objectives={}, sourceItemId=0,
            questFlags=0, specialFlags=0, preQuestSingle={}, extraObjectives={}, nextQuestInChain=0,
            parentQuest=0, zoneOrSort=0, requiredSpell=0, requiredSpecialization=0, requiredMaxLevel=0,
            availableUntilCompleted=0, availableStartingWith=0, breadcrumbForQuestId=0}
    end
    return {name=(kind == "I" and "Item " or "Unknown ") .. id, spawns={}, questStarts={}, questEnds={},
        minLevel=0, maxLevel=0, rank=0, zoneID=0, npcFlags=0, friendlyToFaction="AH"}
end

local function QueueDependencies(kind, data)
    local function ids(target, values)
        for _, id in pairs(values or {}) do
            if ValidId(id) and B.records[target][id] == nil then B:Request(target, id) end
        end
    end
    if kind == "Q" then
        for _, field in ipairs({"startedBy", "finishedBy"}) do
            local values = data[field] or {}
            ids("N", values[1]); ids("O", values[2]); ids("I", values[3])
        end
        for index, target in ipairs({"N", "O", "I"}) do
            for _, objective in pairs((data.objectives or {})[index] or {}) do
                ids(target, {objective[1]})
            end
        end
        for _, objective in pairs(data.extraObjectives or {}) do
            for _, ref in pairs(objective[5] or {}) do
                ids(({monster="N", object="O", item="I"})[ref[1]] or "N", {ref[2]})
            end
        end
    elseif kind == "I" then
        ids("N", data.npcDrops); ids("N", data.vendors); ids("O", data.objectDrops); ids("I", data.itemDrops)
    end
end

local function Store(kind, id, data)
    if not names[kind] or not ValidId(id) then return end
    local record = data.name and data or false
    -- Retain authored instructions only: server data replaces all gameplay fields and coordinates.
    if kind == "Q" and record then
        record.extraObjectives = record.extraObjectives or
            (originalPointers.Q[id] and Copy(queries.Q.single(id, "extraObjectives"))) or {}
        if record.serverObjectives and next(record.serverObjectives) then
            record.extraObjectives = record.serverObjectives
        end
        record.objectivesText = record.objectivesText or {}
        record.preQuestSingle = record.preQuestSingle or {}
    end
    if not Equal(B.records[kind][id], record) then Dirty() end
    B.records[kind][id] = record
    stamps[kind .. id] = now
    DB[names[kind] .. "Pointers"][id] = record and true or nil
    if record then QueueDependencies(kind, record) end
end

local function ResetData()
    B.records = {Q={}, N={}, O={}, I={}}
    B.available, catalog, partial, stamps = {}, {}, {}, {}
    B.queue, B.requests, queued, pendingCount = {}, {}, {}, 0
    for kind, name in pairs(names) do DB[name .. "Pointers"] = Copy(originalPointers[kind]) end
    if DB.private then DB.private.questCache, DB.private.npcCache = {}, {} end
    wantCatalog = true
    Dirty()
end

local function GetRecord(kind, id)
    local record = B.records[kind][id]
    if record == nil or (now - (stamps[kind .. id] or 0) > 120) then B:Request(kind, id) end
    return record
end

local function Query(kind, id, fields, single)
    local query = queries[kind]
    if not B.connected then
        if single then return query.single(id, fields) end
        return query.multi(id, fields)
    end
    if not ValidId(id) then return nil end
    local record = GetRecord(kind, id)
    if record == false and kind == "Q" then return nil end
    if not record then
        if originalPointers[kind][id] and record ~= false then
            if single then return query.single(id, fields) end
            return query.multi(id, fields)
        end
        record = EmptyRecord(kind, id)
    end
    if single then return record[fields] end
    local result = {}
    for index, field in ipairs(fields) do result[index] = record[field] end
    return result
end

function B:GetAvailableQuestPointers(fallback)
    return self.connected and self.available or fallback
end

local function ActiveQuests()
    for id in pairs(Log.questLog_DO_NOT_MODIFY or {}) do
        if ValidId(id) then
            if B.records.Q[id] == nil then B:Request("Q", id, 0, true) end
        end
    end
    -- Also covers a custom quest before Questie's log adapter has recognized its ID.
    if GetNumQuestLogEntries and GetQuestLogTitle then
        for index = 1, GetNumQuestLogEntries() do
            local title, level, tag, header, collapsed, complete, frequency, id = GetQuestLogTitle(index)
            if not header and ValidId(id) and B.records.Q[id] == nil then B:Request("Q", id, 0, true) end
        end
    end
end

function B:Attach()
    if initialized then return end
    initialized = true
    for kind, name in pairs(names) do
        originalPointers[kind] = DB[name .. "Pointers"]
        DB[name .. "Pointers"] = Copy(originalPointers[kind])
        queries[kind] = {multi=DB["Query" .. name], single=DB["Query" .. name .. "Single"]}
        local capture = kind
        DB["Query" .. name] = function(id, fields) return Query(capture, id, fields, false) end
        DB["Query" .. name .. "Single"] = function(id, field) return Query(capture, id, field, true) end
    end
    local doable = DB.IsDoable
    DB.IsDoable = function(id, ...)
        if B.connected and B.records.Q[id] then return B.records.Q[id].canTake == true end
        return doable(id, ...)
    end
    nextHello = 0
end

local originalInitialize = DB.Initialize
DB.Initialize = function(self, ...)
    originalInitialize(self, ...)
    B:Attach()
end
if type(DB.QueryQuest) == "function" and DB.QuestPointers then B:Attach() end

local function RegisterMaps(data)
    for area, map in pairs(data.maps or {}) do
        if ValidId(area) and type(map) == "table" and QuestieCompat.RegisterServerMap then
            QuestieCompat.RegisterServerMap(area, map)
        end
    end
end

local function Accept(request, response)
    if type(response) ~= "table" or response.protocol ~= PROTOCOL or type(response.data) ~= "table"
        or response.kind ~= request.kind or response.id ~= request.id or response.page ~= request.page
        or type(response.revision) ~= "string" or #response.revision > 32 then return false end
    if response.kind == "H" then
        local changed = B.revision ~= response.revision or B.phase ~= response.phase or B.map ~= response.map
        B.connected = true
        if changed then ResetData() end
        B.revision, B.phase, B.map = response.revision, response.phase, response.map
        currentArea = response.area
        B.lastReply = now
        B.lastError = nil
        if changed then B:Request("M", 0, 0, true) end
        ActiveQuests()
        return true
    end
    if response.revision ~= B.revision or response.phase ~= B.phase or response.map ~= B.map then
        nextHello = 0
        return true -- Old generation: never mix pages or records across revisions/phases.
    end
    local kind, data = request.kind, response.data
    if kind == "M" then
        RegisterMaps(data)
        if data.next and data.next > 0 then B:Request("M", 0, data.next, true) else Dirty() end
    elseif kind == "C" then
        local area = data.area
        if not ValidId(area) or type(data.quests) ~= "table" then return false end
        catalog[area] = request.page == 0 and {} or (catalog[area] or {})
        for id, record in pairs(data.quests) do
            if ValidId(id) and type(record) == "table" then
                Store("Q", id, record)
                catalog[area][id] = true
            end
        end
        if data.next and data.next > request.page then
            B:Request("C", request.id, data.next, true)
        else
            local available = {}
            for zone, records in pairs(catalog) do
                if zone == currentArea or zone == viewArea then
                    for id in pairs(records) do available[id] = true end
                end
            end
            if not Equal(B.available, available) then Dirty() end
            B.available = available
        end
    elseif names[kind] then
        local key = kind .. request.id
        if kind == "N" or kind == "O" then
            if request.page == 0 then partial[key] = data else
                local target = partial[key]
                if not target then return false end
                for zone, points in pairs(data.spawns or {}) do
                    target.spawns[zone] = target.spawns[zone] or {}
                    for _, point in ipairs(points) do table.insert(target.spawns[zone], point) end
                end
                if target.zoneID == 0 then target.zoneID = data.zoneID end
            end
            if data.next and data.next > request.page then
                B:Request(kind, request.id, data.next, true)
                return true
            end
            data, partial[key] = partial[key], nil
            data.next = nil
        end
        Store(kind, request.id, data)
    end
    B.lastReply = now
    return true
end

function B:Receive(prefix, message, channel, sender)
    if prefix ~= PREFIX or channel ~= "WHISPER" or sender ~= UnitName("player") or type(message) ~= "string"
        or #message > 245 then return end
    local version, receivedNonce, seq, part, count, content = message:match("^(%d+):(%d+):(%d+):(%d+):(%d+):(.*)$")
    version, receivedNonce, seq, part, count = tonumber(version), tonumber(receivedNonce), tonumber(seq), tonumber(part), tonumber(count)
    if version ~= PROTOCOL or receivedNonce ~= nonce then return end
    local request = self.requests[seq]
    if not request or not part or not count or count < 1 or count > 1024 or part < 1 or part > count then return end
    if request.count and request.count ~= count then return end
    request.count, request.parts = count, request.parts or {}
    if not request.parts[part] then
        request.parts[part] = content
        request.received = (request.received or 0) + 1
        request.bytes = (request.bytes or 0) + #content
    end
    if request.bytes > 184320 then return end
    request.touched = now
    if request.received == count then
        local success, response = serializer:Deserialize(table.concat(request.parts))
        if success and Accept(request, response) then
            if self.requests[seq] then pendingCount = pendingCount - 1 end
            self.requests[seq], queued[request.key] = nil, nil
        end
    end
end

local function Refresh()
    if not Questie or not Questie.started or not Questie.db or not Questie.db.char or not QQ.SmoothReset
        or not Player.currentQuestlog or QQ._isResetting or InCombatLockdown() then return end
    if DB.private then DB.private.questCache, DB.private.npcCache = {}, {} end
    if Available.ResetLevelRequirementCache then Available.ResetLevelRequirementCache() end
    -- Rebuild already-created quest objects as well as map frames after asynchronous data arrives.
    Available.RebuildAll(nil, true)
    QQ:SmoothReset()
    dirtyAt, changedAt = nil, nil
    refreshCount = refreshCount + 1
end

local function ViewedArea()
    if WorldMapFrame and WorldMapFrame:IsShown() and QuestieCompat.GetCurrentMapUiMapId then
        local ui = QuestieCompat.GetCurrentMapUiMapId()
        return ui and ZoneDB:GetAreaIdByUiMapId(ui)
    end
    -- Compat translates the native map context, including maps registered by this bridge.
    if WorldMapFrame and WorldMapFrame:IsShown() and C_Map and C_Map.GetMapInfo then
        local native = GetCurrentMapAreaID()
        for ui, map in pairs(QuestieCompat.UiMapData or {}) do
            if map.mapID == native then return ZoneDB:GetAreaIdByUiMapId(ui) end
        end
    end
end

function B:Update(elapsed)
    now = GetTime()
    if now - lastPulse < 0.1 then return end
    lastPulse = now
    if not initialized then return end
    if self.connected and self.lastReply and now - self.lastReply > 60 then
        self.connected = false
        ResetData()
        self.lastError = "Server bridge unavailable; using bundled Questie data."
        nextHello = 0
    end
    if now >= nextHello then
        self:Request("H", 0, 0, true)
        nextHello = now + (self.connected and 20 or 15)
    end
    for seq, request in pairs(self.requests) do
        if now - (request.touched or request.sent) > 15 or now - request.sent > 90 then
            self.requests[seq] = nil
            pendingCount = pendingCount - 1
            request.tries = request.tries + 1
            request.parts, request.received, request.count, request.bytes = nil, nil, nil, nil
            if request.tries < 3 then table.insert(self.queue, 1, request) else
                queued[request.key] = nil
                self.lastError = "Timed out requesting " .. request.key
            end
        end
    end
    if self.connected then
        local area = ViewedArea()
        if area ~= viewArea then viewArea, wantCatalog = area, true end
        if now >= nextCatalogRefresh then wantCatalog = true end
        if wantCatalog and now >= catalogAt then
            wantCatalog = false
            catalogAt = now + 5
            nextCatalogRefresh = now + 60
            self:Request("C", 0, 0)
            if viewArea and viewArea ~= currentArea then self:Request("C", viewArea, 0) end
            ActiveQuests()
        end
    end
    if now >= nextSend and pendingCount < 2 and #self.queue > 0 then
        local request = table.remove(self.queue, 1)
        sequence = sequence + 1
        request.sent, request.touched = now, now
        self.requests[sequence] = request
        pendingCount = pendingCount + 1
        local message = "1:" .. nonce .. ":" .. sequence .. ":" .. request.kind .. ":" .. request.id .. ":" .. request.page
        SendAddonMessage(PREFIX, message, "WHISPER", UnitName("player"))
        nextSend = now + 0.2
    end
    if dirtyAt and now - changedAt >= 2 and (pendingCount == 0 or now - dirtyAt >= 15) then Refresh() end
end

frame:SetScript("OnEvent", function(self, event, ...)
    if event == "CHAT_MSG_ADDON" then B:Receive(...) else
        wantCatalog = true
        if event == "PLAYER_ENTERING_WORLD" or event == "ZONE_CHANGED_NEW_AREA" then nextHello = 0 end
        if B.connected then ActiveQuests() end
    end
end)
frame:SetScript("OnUpdate", function(self, elapsed) B:Update(elapsed) end)
for _, event in ipairs({"CHAT_MSG_ADDON", "PLAYER_ENTERING_WORLD", "ZONE_CHANGED_NEW_AREA", "ZONE_CHANGED",
    "QUEST_LOG_UPDATE", "PLAYER_LEVEL_UP", "UPDATE_FACTION", "SKILL_LINES_CHANGED", "GOSSIP_SHOW"}) do
    frame:RegisterEvent(event)
end

SLASH_FTAQUESTIE1 = "/qbridge"
SlashCmdList.FTAQUESTIE = function(command)
    if command == "refresh" then
        B.revision = nil
        nextHello = 0
        print("Questie bridge: requesting fresh server data.")
    else
        local count = 0
        for _, records in pairs(B.records) do for _ in pairs(records) do count = count + 1 end end
        print("Questie bridge:", B.connected and "connected" or "waiting for server", "revision", B.revision or "-",
            "records", count, "queued", #B.queue, "pending", pendingCount, "refreshes", refreshCount)
        if B.lastError then print(B.lastError) end
    end
end
