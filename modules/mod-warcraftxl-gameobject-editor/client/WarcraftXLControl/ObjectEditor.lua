local WXL = WarcraftXLControl
local UI = WXL.UI

local Editor = {}
WXL.ObjectEditor = Editor

Editor.PREFIX = "WXLGO1"
Editor.PROTOCOL_VERSION = 4
Editor.OBJECTS_TAB_INDEX = 8
Editor.PREVIEW_INTERVAL = 0.075
Editor.PREVIEW_ACK_TIMEOUT = 1.50
Editor.PREVIEW_MAX_RETRIES = 3
Editor.PREVIEW_WINDOW = 3
Editor.NEARBY_TIMEOUT = 5.00
Editor.NEARBY_RESULT_LIMIT = 50

Editor.capabilityKnown = false
Editor.authorized = false
Editor.serverProtocol = 0
Editor.templateSizeSupported = false
Editor.sizeRequestPending = false
Editor.maxSelectDistance = 0
Editor.armed = false
Editor.selected = nil
Editor.canUndo = false
Editor.pendingOpen = false
Editor.nativeAvailable = false
Editor.nativeVersion = 0
Editor.nativeTool = "translate"
Editor.nativeSpace = "world"
Editor.nativeAxis = "all"
Editor.nativeAxisAvailable = false
Editor.nativeDragging = false
Editor.pendingPreview = nil
Editor.previewInFlight = nil
Editor.latestNativeSequence = 0
Editor.lastPreviewSentAt = 0
Editor.nextPreviewAt = 0
Editor.applyQueued = false
Editor.awaitingAuthoritativeState = false
Editor.nextNearbyRequestId = 0
Editor.nearbyPending = nil
Editor.nearbyItems = {}
Editor.nearbyResultRequestId = 0
Editor.pendingNearbySelection = nil
Editor.nearbyMessage = "Refresh to find nearby database GameObjects."
Editor.statusText = "Waiting for the WarcraftXL GameObject editor module."
Editor.statusKind = "muted"

local STATUS_COLORS = {
    good = { 0.40, 1.00, 0.60 },
    warn = { 1.00, 0.82, 0.35 },
    error = { 1.00, 0.38, 0.38 },
    muted = { 0.72, 0.76, 0.80 },
}

local function NativeFunction(name)
    local value = _G[name]
    return type(value) == "function" and value or nil
end

local function IsFiniteNumber(value)
    local number = tonumber(value)
    if not number or number ~= number or number == math.huge or number == -math.huge then
        return nil
    end
    return number
end

local function SplitPayload(payload)
    local fields = {}
    local text = tostring(payload or "") .. "|"
    for field in string.gmatch(text, "(.-)|") do
        table.insert(fields, field)
    end
    return fields
end

local function ParseUInt32(value, allowZero)
    local number = tonumber(value)
    if not number or number ~= math.floor(number) or number < (allowZero and 0 or 1) or number > 4294967295 then
        return nil
    end
    return number
end

local function ParseBinaryFlag(value)
    if value == "0" then return false end
    if value == "1" then return true end
    return nil
end

local function ParseRuntimeGuid(value)
    if type(value) ~= "string" or #value ~= 16 or not value:match("^%x+$") or
        value == "0000000000000000" then return nil end
    -- Preserve all 64 bits; a Lua number cannot represent arbitrary runtime GUIDs.
    return string.lower(value)
end

local function ShortPlayerName(name)
    name = tostring(name or "")
    return string.lower(string.match(name, "^([^-]+)") or name)
end

local function FormatPosition(value)
    value = IsFiniteNumber(value)
    return value and string.format("%.3f", value) or "--"
end

local function FormatRotation(value)
    value = IsFiniteNumber(value)
    return value and string.format("%.2f", value) or "--"
end

local function SanitizeObjectName(value)
    local name = tostring(value or "")
    name = string.gsub(name, "[%c]", " ")
    name = string.gsub(name, "|", "||")
    if #name > 96 then name = string.sub(name, 1, 93) .. "..." end
    return name ~= "" and name or "Unnamed GameObject"
end

local function SetButtonEnabled(button, enabled)
    if not button then return end
    if enabled then button:Enable() else button:Disable() end
end

function Editor:SetStatus(message, kind, printToChat)
    self.statusText = tostring(message or "")
    self.statusKind = STATUS_COLORS[kind] and kind or "muted"
    if printToChat then WXL.Print(self.statusText) end
end

function Editor:InitializePreferences()
    WarcraftXLControlDB = WarcraftXLControlDB or {}
    WarcraftXLControlDB.objectEditor = WarcraftXLControlDB.objectEditor or {}
    local db = WarcraftXLControlDB.objectEditor
    if db.nativeTool ~= "translate" and db.nativeTool ~= "rotate" then db.nativeTool = "translate" end
    if db.coordinateSpace ~= "LOCAL" and db.coordinateSpace ~= "WORLD" then db.coordinateSpace = "WORLD" end
    if db.rotationAxis ~= "all" and db.rotationAxis ~= "x" and db.rotationAxis ~= "y" and
        db.rotationAxis ~= "z" then db.rotationAxis = "all" end
    self.db = db
    self.nativeTool = db.nativeTool
    self.nativeSpace = string.lower(db.coordinateSpace)
    self.nativeAxis = db.rotationAxis
    db.positionSnap = math.max(0, math.min(100, IsFiniteNumber(db.positionSnap) or 0))
    db.rotationSnap = math.max(0, math.min(180, IsFiniteNumber(db.rotationSnap) or 0))
end

function Editor:DetectNativeBridge()
    local version = NativeFunction("WarcraftXL_GOEditorVersion")
    local sync = NativeFunction("WarcraftXL_GOEditorSync")
    local clear = NativeFunction("WarcraftXL_GOEditorClear")
    local setTool = NativeFunction("WarcraftXL_GOEditorSetTool")
    local setSpace = NativeFunction("WarcraftXL_GOEditorSetSpace")
    local setAxis = NativeFunction("WarcraftXL_GOEditorSetAxis")
    local poll = NativeFunction("WarcraftXL_GOEditorPoll")
    self.nativeAxisAvailable = setAxis ~= nil
    if not version or not sync or not clear or not setTool or not setSpace or not poll then
        self.nativeAvailable = false
        self.nativeVersion = 0
        return false
    end

    local ok, value = pcall(version)
    value = ok and tonumber(tostring(value or ""):match("^(%d+%.?%d*)")) or nil
    self.nativeAvailable = value ~= nil and value >= 1.4
    self.nativeVersion = self.nativeAvailable and value or 0
    return self.nativeAvailable
end

function Editor:NativeClear()
    local clear = NativeFunction("WarcraftXL_GOEditorClear")
    if clear then pcall(clear) end
    self.nativeDragging = false
end

function Editor:ConfigureNativeControls()
    if not self.nativeAvailable then return false end
    local setTool = NativeFunction("WarcraftXL_GOEditorSetTool")
    local setSpace = NativeFunction("WarcraftXL_GOEditorSetSpace")
    local setAxis = NativeFunction("WarcraftXL_GOEditorSetAxis")
    local okTool = setTool and pcall(setTool, self.nativeTool)
    local okSpace = setSpace and pcall(setSpace, self.nativeSpace)
    if setAxis then
        local okAxis, accepted = pcall(setAxis, self.nativeAxis)
        if not okAxis or accepted == false then return false end
    end
    local setSnap = NativeFunction("WarcraftXL_GOEditorSetSnap")
    if setSnap then pcall(setSnap, self.db.positionSnap or 0, self.db.rotationSnap or 0) end
    return okTool and okSpace and true or false
end

function Editor:SyncNativeSelection()
    local selected = self.selected
    if not selected or not self.authorized then
        self:NativeClear()
        return false
    end
    if not self:DetectNativeBridge() then return false end

    local sync = NativeFunction("WarcraftXL_GOEditorSync")
    local ok, accepted = pcall(sync,
        tostring(selected.spawnId), tostring(selected.nonce),
        selected.x, selected.y, selected.z,
        selected.yaw, selected.pitch, selected.roll, selected.runtimeGuid)
    if not ok or accepted == false then return false end
    self:ConfigureNativeControls()
    return true
end

function Editor:ResetPreviewPipeline(clearNative)
    if clearNative and self.page and self.page.Precision then self.page.Precision:Hide() end
    self.pendingPreview = nil
    self.previewInFlight = nil
    self.previewWindow = {}
    self.previewTimeouts = 0
    self.latestNativeSequence = 0
    self.lastPreviewSentAt = 0
    self.nextPreviewAt = 0
    self.applyQueued = false
    self.awaitingAuthoritativeState = false
    self.nativeDragging = false
    self.sizeRequestPending = false
    if clearNative then self:NativeClear() end
end

function Editor:Send(payload, quiet)
    payload = tostring(payload or "")
    if #payload > 240 then
        self:SetStatus("The editor request was too large to send.", "error", not quiet)
        WXL.RefreshAll()
        return false
    end

    local playerName = UnitName("player")
    if not playerName or type(SendAddonMessage) ~= "function" then
        self:SetStatus("The 3.3.5 addon-message channel is unavailable.", "error", not quiet)
        WXL.RefreshAll()
        return false
    end

    local sent = pcall(SendAddonMessage, self.PREFIX, payload, "WHISPER", playerName)
    if not sent then
        self:SetStatus("The editor request could not be sent.", "error", not quiet)
        WXL.RefreshAll()
        return false
    end
    return true
end

function Editor:SelectionRequest(command, extra)
    local selected = self.selected
    if not selected then return nil end
    local payload = string.format("%s|%s|%u|%u", tostring(command or ""),
        tostring(selected.nonce), selected.spawnId, selected.serverSequence or 0)
    if extra ~= nil and extra ~= "" then payload = payload .. "|" .. tostring(extra) end
    return payload
end

function Editor:ResetNearbyResults(message)
    self.nearbyPending = nil
    self.nearbyItems = {}
    self.nearbyResultRequestId = 0
    self.pendingNearbySelection = nil
    self.nearbyMessage = message or "Refresh to find nearby database GameObjects."
    if self.page and self.page.NearbyScroll then
        self.page.NearbyScroll.offset = 0
        self.page.NearbyScroll:SetVerticalScroll(0)
    end
end

function Editor:RejectNearbyResponse(message)
    self:ResetNearbyResults(message or "The server returned an invalid nearby-object list.")
    self:SetStatus(self.nearbyMessage, "error", true)
end

function Editor:RequestNearby()
    if not self.authorized or self.serverProtocol < self.PROTOCOL_VERSION then
        self:SetStatus("GM authorization and the current editor server module are required.", "error", true)
        WXL.RefreshAll()
        return
    end

    self.nextNearbyRequestId = (self.nextNearbyRequestId % 4294967295) + 1
    local requestId = self.nextNearbyRequestId
    self:ResetNearbyResults("Loading nearby GameObjects...")
    self.nearbyPending = {
        requestId = requestId,
        begun = false,
        expectedCount = nil,
        nextIndex = 1,
        items = {},
        seenSpawns = {},
        lastReceivedAt = GetTime(),
    }

    if not self:Send(string.format("NEARBY|%u", requestId)) then
        self:ResetNearbyResults("Nearby GameObjects could not be requested.")
    end
    WXL.RefreshAll()
end

function Editor:SelectNearby(item)
    if not self.authorized or type(item) ~= "table" or
        item.requestId ~= self.nearbyResultRequestId or not ParseUInt32(item.spawnId) then
        return
    end
    if self.nativeDragging or self.pendingPreview or self.previewInFlight or
        (self.selected and self.selected.dirty) then
        self:SetStatus("Apply or Cancel the current preview before selecting another object.", "warn")
        WXL.RefreshAll()
        return
    end
    if self.selected and self.selected.spawnId == item.spawnId then
        self:SetStatus("That GameObject is already selected.", "muted")
        WXL.RefreshAll()
        return
    end

    local payload = string.format("SELECT_NEARBY|%u|%u", item.requestId, item.spawnId)
    if self:Send(payload) then
        self.pendingNearbySelection = { requestId = item.requestId, spawnId = item.spawnId }
        self:SetStatus(string.format("Selecting %s (spawn %u)...", item.name, item.spawnId), "muted")
        WXL.RefreshAll()
    end
end

function Editor:ResetSession(scheduleHello)
    self:ResetPreviewPipeline(true)
    self:ResetNearbyResults()
    self.capabilityKnown = false
    self.authorized = false
    self.serverProtocol = 0
    self.templateSizeSupported = false
    self.maxSelectDistance = 0
    self.armed = false
    self.selected = nil
    self.canUndo = false
    self.pendingOpen = false
    self:SetStatus("Waiting for the WarcraftXL GameObject editor module.", "muted")
    self:DetectNativeBridge()

    self.nextHelloAt = nil
    self.helloDeadline = nil
    self.helloAttempts = 0
    if scheduleHello then
        local now = GetTime()
        self.nextHelloAt = now + 0.75
        self.helloDeadline = now + 6.00
    end
    WXL.RefreshAll()
end

function Editor:RequestCapability(immediate)
    if immediate then
        self:Send("HELLO", true)
        self.helloAttempts = (self.helloAttempts or 0) + 1
    else
        self.nextHelloAt = GetTime() + 0.25
    end
    self.helloDeadline = GetTime() + 6.00
end

function Editor:ToggleSelectionArm()
    if not self.authorized then
        self:SetStatus("GM authorization is required to select GameObjects.", "error", true)
        WXL.RefreshAll()
        return
    end

    if self.armed then
        if self:Send("DISARM") then self:SetStatus("Leaving GameObject selection mode...", "muted") end
    elseif self:Send("ARM") then
        self:ResetPreviewPipeline(true)
        self:SetStatus("Arming selection mode...", "warn")
    end
    WXL.RefreshAll()
end

function Editor:Deselect()
    if not self.selected then return end
    local payload = self:SelectionRequest("DESELECT")
    self:ResetPreviewPipeline(true)
    if payload and self:Send(payload) then
        self:SetStatus("Deselecting the GameObject...", "muted")
        WXL.RefreshAll()
    end
end

function Editor:MoveToPlayer()
    if not self.selected then return end
    self:PollNative()
    if self.nativeDragging or self.pendingPreview or self.previewInFlight then
        self:SetStatus("Finish or cancel the current mouse drag first.", "warn")
        return
    end
    local payload = self:SelectionRequest("MOVE_TO_PLAYER")
    if payload and self:Send(payload) then
        self:SetStatus("Moving the preview to your position...", "muted")
        WXL.RefreshAll()
    end
end

function Editor:SetTool(tool)
    if tool ~= "translate" and tool ~= "rotate" then return end
    if self.nativeDragging then
        self:SetStatus("Release the gizmo handle before changing tools.", "warn")
        return
    end
    if not self.db then self:InitializePreferences() end
    local setter = NativeFunction("WarcraftXL_GOEditorSetTool")
    if self.nativeAvailable and setter then
        local ok, accepted = pcall(setter, tool)
        if not ok or accepted == false then
            self:SetStatus("Release the gizmo handle before changing tools.", "warn")
            return
        end
    end
    self.nativeTool = tool
    self.db.nativeTool = tool
    self:SetStatus(tool == "translate" and "Move tool active: drag an axis." or "Rotate tool active: drag a ring.", "good")
    WXL.RefreshAll()
end

function Editor:SetRotationAxis(axis)
    if axis ~= "all" and axis ~= "x" and axis ~= "y" and axis ~= "z" then return end
    if self.nativeDragging then
        self:SetStatus("Release the rotation ring before changing axes.", "warn")
        return
    end
    local setter = NativeFunction("WarcraftXL_GOEditorSetAxis")
    if not setter then
        self:SetStatus("Update the WarcraftXL client DLL to select a rotation axis.", "error")
        WXL.RefreshAll()
        return
    end
    local ok, accepted = pcall(setter, axis)
    if not ok or accepted == false then
        self:SetStatus("Release the rotation ring before changing axes.", "warn")
        WXL.RefreshAll()
        return
    end
    if not self.db then self:InitializePreferences() end
    self.nativeAxis = axis
    self.db.rotationAxis = axis
    self:SetStatus(axis == "all" and "All rotation rings active." or
        string.upper(axis) .. " rotation ring isolated: drag anywhere on its full circle.", "good")
    WXL.RefreshAll()
end

function Editor:ToggleCoordinateSpace()
    if self.nativeDragging then
        self:SetStatus("Release the gizmo handle before changing axis space.", "warn")
        return
    end
    local newSpace = self.nativeSpace == "local" and "world" or "local"
    local setter = NativeFunction("WarcraftXL_GOEditorSetSpace")
    if self.nativeAvailable and setter then
        local ok, accepted = pcall(setter, newSpace)
        if not ok or accepted == false then
            self:SetStatus("Release the gizmo handle before changing axis space.", "warn")
            return
        end
    end
    if not self.db then self:InitializePreferences() end
    self.nativeSpace = newSpace
    self.db.coordinateSpace = string.upper(newSpace)
    if self.selected then
        local payload = self:SelectionRequest("SPACE", self.db.coordinateSpace)
        if payload then self:Send(payload, true) end
    end
    self:SetStatus("Gizmo axes now use " .. self.nativeSpace .. " space.", "good")
    WXL.RefreshAll()
end

function Editor:SendApplyNow()
    self.applyQueued = false
    local payload = self:SelectionRequest("APPLY")
    if payload and self:Send(payload) then
        self:SetStatus("Saving the GameObject transform...", "muted")
        WXL.RefreshAll()
    end
end

function Editor:Apply()
    if not self.selected then return end
    self:PollNative()
    if self.nativeDragging then
        self:SetStatus("Release the gizmo handle before applying.", "warn")
        return
    end
    if self.pendingPreview or self.previewInFlight then
        self.applyQueued = true
        self:SetStatus("Finishing the last mouse drag before saving...", "muted")
        return
    end
    self:SendApplyNow()
end

function Editor:Cancel()
    if not self.selected then return end
    local payload = self:SelectionRequest("CANCEL")
    self:ResetPreviewPipeline(true)
    self.awaitingAuthoritativeState = true
    if payload and self:Send(payload) then
        self:SetStatus("Restoring the last applied transform...", "muted")
        WXL.RefreshAll()
    end
end

function Editor:Undo()
    if not self.selected then return end
    if self.nativeDragging or self.pendingPreview or self.previewInFlight then
        self:SetStatus("Cancel or finish the current drag before undoing.", "warn")
        return
    end
    local payload = self:SelectionRequest("UNDO")
    if payload and self:Send(payload) then
        self:SetStatus("Restoring the previous saved transform...", "muted")
        WXL.RefreshAll()
    end
end

function Editor:CanChangeTemplateSize()
    local selected = self.selected
    return self.authorized and self.templateSizeSupported and selected and selected.templateSize and
        not selected.dirty and not self.nativeDragging and not self.pendingPreview and not self.previewInFlight and
        not self.awaitingAuthoritativeState and not self.sizeRequestPending
end

function Editor:SetTemplateSize(value, undo)
    if not self:CanChangeTemplateSize() then return false end
    local selected = self.selected
    local size = IsFiniteNumber(value)
    if undo then
        if not selected.canUndoSize then return false end
    elseif not size or size < selected.minSize or size > selected.maxSize then
        self:SetStatus(string.format("Template size must be between %g and %g.",
            selected.minSize, selected.maxSize), "error", true)
        return false
    end
    local payload = self:SelectionRequest(undo and "UNDO_SIZE" or "SET_SIZE",
        not undo and string.format("%.6f", size) or nil)
    if not payload or not self:Send(payload) then return false end
    self:NativeClear()
    self.sizeRequestPending = true
    self.awaitingAuthoritativeState = true
    self:SetStatus("Saving the size for every spawn of this template...", "warn")
    WXL.RefreshAll()
    return true
end

function Editor:QueueNativePreview(phase, sequence, x, y, z, yaw, pitch, roll)
    local selected = self.selected
    if not selected then return end
    local seq = ParseUInt32(sequence)
    x, y, z = IsFiniteNumber(x), IsFiniteNumber(y), IsFiniteNumber(z)
    yaw, pitch, roll = IsFiniteNumber(yaw), IsFiniteNumber(pitch), IsFiniteNumber(roll)
    if not seq or not x or not y or not z or not yaw or not pitch or not roll then return end

    selected.x, selected.y, selected.z = x, y, z
    selected.yaw, selected.pitch, selected.roll = yaw, pitch, roll
    selected.dirty = true
    self.latestNativeSequence = math.max(self.latestNativeSequence or 0, seq)
    self.pendingPreview = {
        seq = seq, x = x, y = y, z = z, yaw = yaw, pitch = pitch, roll = roll,
        final = phase == "end", retries = 0,
    }
    self.nativeDragging = phase ~= "end"
    self:SetStatus(self.nativeDragging
        and "Dragging preview. Release the mouse, then Apply to save."
        or "Mouse drag complete. Apply to save or Cancel to restore.", "warn")
    -- The transform label can refresh at 10 Hz; rebuilding every tab for every mouse sample stalls dragging.
    local now = GetTime()
    if phase == "end" or now >= (self.nextPreviewUiAt or 0) then
        self.nextPreviewUiAt = now + 0.10
        if self.page and self.page.Refresh then self.page:Refresh() end
    end
end

function Editor:PollNative()
    if not self.nativeAvailable or not self.selected then return end
    local poll = NativeFunction("WarcraftXL_GOEditorPoll")
    if not poll then return end

    for _ = 1, 4 do
        local ok, phase, sequence, x, y, z, yaw, pitch, roll, selectionId, nonce = pcall(poll)
        if not ok or phase == nil or phase == "" then return end
        local pollSelectionId = ParseUInt32(selectionId)
        local pollNonce = ParseUInt32(nonce)
        if pollSelectionId == self.selected.spawnId and pollNonce == self.selected.nonce then
            phase = string.lower(tostring(phase))
            if phase == "begin" or phase == "update" or phase == "end" then
                self:QueueNativePreview(phase, sequence, x, y, z, yaw, pitch, roll)
            end
        end
    end
end

function Editor:FlushNativePreview(now)
    if not self.pendingPreview or not self.selected then return end
    -- Native code moves this one model locally while dragging. Only the completed gesture
    -- needs server validation; Apply is the only operation that publishes it to the world.
    if self.nativeDragging or not self.pendingPreview.final then return end
    self.previewWindow = self.previewWindow or {}
    local outstanding = 0
    for _ in pairs(self.previewWindow) do outstanding = outstanding + 1 end
    if outstanding >= self.PREVIEW_WINDOW then return end
    now = now or GetTime()
    if now < (self.nextPreviewAt or 0) then return end

    local preview = self.pendingPreview
    local payload = string.format("PREVIEW2|%s|%u|%u|%.6f|%.6f|%.6f|%.6f|%.6f|%.6f",
        tostring(self.selected.nonce), self.selected.spawnId, preview.seq,
        preview.x, preview.y, preview.z, preview.yaw, preview.pitch, preview.roll)
    if self:Send(payload, true) then
        self.pendingPreview = nil
        self.previewInFlight = preview
        self.previewInFlight.sentAt = now
        self.previewWindow[preview.seq] = preview
        self.lastPreviewSentAt = now
        self.nextPreviewAt = now + self.PREVIEW_INTERVAL
    end
end

function Editor:CheckPreviewTimeout(now)
    local preview = self.previewInFlight
    if not preview or now - (preview.sentAt or self.lastPreviewSentAt or now) < self.PREVIEW_ACK_TIMEOUT then
        return
    end

    self.previewTimeouts = (self.previewTimeouts or 0) + 1
    preview.retries = self.previewTimeouts
    self.previewInFlight = nil
    self.previewWindow = {}
    if preview.retries > self.PREVIEW_MAX_RETRIES then
        self.pendingPreview = nil
        self.applyQueued = false
        self.awaitingAuthoritativeState = true
        self:NativeClear()
        self:SetStatus("The server stopped acknowledging mouse previews. Cancel and select the object again.", "error", true)
        WXL.RefreshAll()
        return
    end

    if not self.pendingPreview or preview.seq > self.pendingPreview.seq then
        self.pendingPreview = preview
    end
    self.nextPreviewAt = now
end

function Editor:HandleNearbyBegin(fields)
    local requestId = ParseUInt32(fields[2])
    local pending = self.nearbyPending
    if not pending or not requestId or requestId ~= pending.requestId then return end
    if #fields ~= 3 or pending.begun then
        self:RejectNearbyResponse("The nearby-object list started with an invalid response.")
        return
    end

    local count = ParseUInt32(fields[3], true)
    if count == nil or count > self.NEARBY_RESULT_LIMIT then
        self:RejectNearbyResponse("The nearby-object list reported an invalid result count.")
        return
    end

    pending.begun = true
    pending.expectedCount = count
    pending.nextIndex = 1
    pending.lastReceivedAt = GetTime()
end

function Editor:HandleNearbyItem(fields)
    local requestId = ParseUInt32(fields[2])
    local pending = self.nearbyPending
    if not pending or not requestId or requestId ~= pending.requestId then return end
    if #fields ~= 7 or not pending.begun or pending.expectedCount == nil then
        self:RejectNearbyResponse("The nearby-object list contained an unexpected item.")
        return
    end

    local index = ParseUInt32(fields[3])
    local spawnId = ParseUInt32(fields[4])
    local entry = ParseUInt32(fields[5])
    local distance = IsFiniteNumber(fields[6])
    local rawName = tostring(fields[7] or "")
    if not index or index ~= pending.nextIndex or index > pending.expectedCount or
        not spawnId or not entry or not distance or distance < 0 or #rawName > 128 or
        pending.seenSpawns[spawnId] then
        self:RejectNearbyResponse("The nearby-object list contained invalid or out-of-order data.")
        return
    end

    pending.items[index] = {
        requestId = requestId,
        index = index,
        spawnId = spawnId,
        entry = entry,
        distance = distance,
        name = SanitizeObjectName(rawName),
    }
    pending.seenSpawns[spawnId] = true
    pending.nextIndex = index + 1
    pending.lastReceivedAt = GetTime()
end

function Editor:HandleNearbyEnd(fields)
    local requestId = ParseUInt32(fields[2])
    local pending = self.nearbyPending
    if not pending or not requestId or requestId ~= pending.requestId then return end
    if #fields ~= 3 or not pending.begun then
        self:RejectNearbyResponse("The nearby-object list ended before it was complete.")
        return
    end

    local count = ParseUInt32(fields[3], true)
    if count == nil or count ~= pending.expectedCount or pending.nextIndex ~= count + 1 or
        #pending.items ~= count then
        self:RejectNearbyResponse("The nearby-object list ended with missing or mismatched results.")
        return
    end

    self.nearbyItems = pending.items
    self.nearbyResultRequestId = requestId
    self.nearbyPending = nil
    self.nearbyMessage = count == 1 and "1 nearby database GameObject. Click it to select."
        or string.format("%u nearby database GameObjects. Click one to select.", count)
    if count == 0 then self.nearbyMessage = "No selectable database GameObjects were found nearby." end
    if self.page and self.page.NearbyScroll then
        self.page.NearbyScroll.offset = 0
        self.page.NearbyScroll:SetVerticalScroll(0)
    end
end

function Editor:HandleCapability(fields)
    local authorized = ParseBinaryFlag(fields[2])
    if authorized == nil then return end
    if (authorized and #fields ~= 6) or (not authorized and #fields ~= 5) then return end

    local protocol = authorized and ParseUInt32(fields[6], true) or 1
    if authorized and not protocol then return end

    self.capabilityKnown = true
    self.authorized = authorized
    self.maxSelectDistance = IsFiniteNumber(fields[3]) or 0
    self.serverProtocol = protocol
    self.templateSizeSupported = authorized and ParseBinaryFlag(fields[4]) == true
    self.nextHelloAt = nil
    self.helloDeadline = nil
    self:DetectNativeBridge()

    if self.authorized then
        if self.serverProtocol < self.PROTOCOL_VERSION then
            self:SetStatus("The GameObject editor server module must be rebuilt for mouse dragging.", "error", true)
        elseif not self.nativeAvailable then
            self:SetStatus("The WarcraftXL client DLL must be updated and the client restarted for mouse gizmos.", "error", true)
        else
            self:SetStatus("GM editor ready. Select a GameObject, then drag the native gizmo.", "good")
        end
        if self.pendingOpen then
            self.pendingOpen = false
            WXL.OpenPanel()
            if WXL.Panel and WXL.Panel.SelectTab then WXL.Panel:SelectTab(self.OBJECTS_TAB_INDEX) end
        end
    else
        self:ResetPreviewPipeline(true)
        self.armed = false
        self.selected = nil
        self.canUndo = false
        local shouldPrint = self.pendingOpen
        self.pendingOpen = false
        self:SetStatus("GameObject editing is restricted to authorized GM accounts.", "error", shouldPrint)
    end
end

function Editor:HandleSelected(fields)
    if #fields ~= 14 then return end

    local spawnId = ParseUInt32(fields[2])
    local entry = ParseUInt32(fields[3])
    local x, y, z = IsFiniteNumber(fields[5]), IsFiniteNumber(fields[6]), IsFiniteNumber(fields[7])
    local yaw, pitch, roll = IsFiniteNumber(fields[8]), IsFiniteNumber(fields[9]), IsFiniteNumber(fields[10])
    local dirty, canUndo = ParseBinaryFlag(fields[11]), ParseBinaryFlag(fields[12])
    local nonce = ParseUInt32(fields[13])
    local runtimeGuid = ParseRuntimeGuid(fields[14])
    if not spawnId or not entry or not x or not y or not z or not yaw or not pitch or not roll or
        dirty == nil or canUndo == nil or not nonce or not runtimeGuid then
        self:SetStatus("The server returned an incomplete native GameObject selection.", "error", true)
        return
    end

    local selectedFromNearby = self.pendingNearbySelection and
        self.pendingNearbySelection.spawnId == spawnId
    self.pendingNearbySelection = nil
    self:ResetPreviewPipeline(true)
    self.armed = false
    self.selected = {
        spawnId = spawnId, entry = entry,
        name = fields[4] ~= "" and fields[4] or "Unnamed GameObject",
        x = x, y = y, z = z, yaw = yaw, pitch = pitch, roll = roll,
        dirty = dirty, nonce = nonce, runtimeGuid = runtimeGuid, serverSequence = 0,
    }
    self.canUndo = canUndo
    if selectedFromNearby then
        self:ResetNearbyResults("Object selected. Refresh to choose another nearby GameObject.")
    end
    if self:SyncNativeSelection() then
        self:SetStatus("Selected. Drag an axis to move it, or choose Rotate and drag a ring.", "good")
    else
        self:SetStatus("Selected, but the native mouse gizmo is unavailable. Restart with the updated WarcraftXL DLL.", "error", true)
    end
end

function Editor:HandleState(fields)
    if #fields ~= 13 then return end

    local selected = self.selected
    local spawnId = ParseUInt32(fields[2])
    if not selected or not spawnId or selected.spawnId ~= spawnId then return end

    local x, y, z = IsFiniteNumber(fields[3]), IsFiniteNumber(fields[4]), IsFiniteNumber(fields[5])
    local yaw, pitch, roll = IsFiniteNumber(fields[6]), IsFiniteNumber(fields[7]), IsFiniteNumber(fields[8])
    local dirty, canUndo = ParseBinaryFlag(fields[9]), ParseBinaryFlag(fields[10])
    local nonce = ParseUInt32(fields[11])
    local serverSequence = ParseUInt32(fields[12], true)
    local runtimeGuid = ParseRuntimeGuid(fields[13])
    if not x or not y or not z or not yaw or not pitch or not roll or not nonce or
        dirty == nil or canUndo == nil or serverSequence == nil or nonce ~= selected.nonce or
        serverSequence < (selected.serverSequence or 0) then
        return
    end

    if not runtimeGuid then
        if fields[13] == "0000000000000000" then
            self:ResetPreviewPipeline(true)
            self.selected = nil
            self.canUndo = false
            self:SetStatus("The selected GameObject is no longer available. Select another object.", "error")
        end
        return
    end

    selected.serverSequence = serverSequence

    for seq in pairs(self.previewWindow or {}) do
        if seq <= serverSequence then self.previewWindow[seq] = nil end
    end
    self.previewTimeouts = 0

    if self.previewInFlight and serverSequence >= self.previewInFlight.seq then
        self.previewInFlight = nil
    end

    local nativeAhead = self.nativeDragging or self.pendingPreview or self.previewInFlight
    local runtimeChanged = selected.runtimeGuid ~= runtimeGuid
    selected.runtimeGuid = runtimeGuid
    if self.awaitingAuthoritativeState or not nativeAhead then
        selected.dirty = dirty
        self.canUndo = canUndo
        selected.x, selected.y, selected.z = x, y, z
        selected.yaw, selected.pitch, selected.roll = yaw, pitch, roll
        self.awaitingAuthoritativeState = false
        self.sizeRequestPending = false
        self:SyncNativeSelection()
    elseif runtimeChanged then
        -- An Apply reply may arrive after another local gesture has started. Rebind the exact
        -- replacement while retaining that gesture's newer coordinates.
        self:SyncNativeSelection()
    end
end

function Editor:HandleSize(fields)
    if #fields ~= 8 then return end
    local selected = self.selected
    local nonce, spawnId = ParseUInt32(fields[2]), ParseUInt32(fields[3])
    local size, minimum, maximum = IsFiniteNumber(fields[4]), IsFiniteNumber(fields[7]), IsFiniteNumber(fields[8])
    local canUndo, revision = ParseBinaryFlag(fields[5]), ParseUInt32(fields[6], true)
    if not selected or nonce ~= selected.nonce or spawnId ~= selected.spawnId or not size or size <= 0 or
        not minimum or not maximum or minimum <= 0 or maximum < minimum or canUndo == nil or revision == nil or
        revision < (selected.sizeRevision or 0) then return end
    local changed = selected.templateSize ~= size
    selected.templateSize, selected.canUndoSize, selected.sizeRevision = size, canUndo, revision
    selected.minSize, selected.maxSize = minimum, maximum
    local box = self.page and self.page.TemplateSize
    if box and (changed or not box.value:HasFocus()) then
        box.value:SetText(string.format("%.6f", size))
    end
end

function Editor:HandleAcknowledgement(fields)
    local operation = string.upper(tostring(fields[2] or ""))
    if operation == "DISARM" then
        if #fields ~= 5 or ParseBinaryFlag(fields[3]) ~= false or
            ParseUInt32(fields[4], true) ~= 0 or ParseUInt32(fields[5], true) ~= 0 then return end
        self:ResetPreviewPipeline(true)
        self.armed = false
        self.selected = nil
        self.canUndo = false
        self:SetStatus("GameObject selection mode cancelled.", "muted")
        return
    end

    local known = operation == "APPLY" or operation == "CANCEL" or operation == "UNDO" or
        operation == "MOVE_TO_PLAYER" or operation == "PREVIEW2" or operation == "SPACE" or
        operation == "SET_SIZE" or operation == "UNDO_SIZE"
    if not known or #fields ~= 5 then return end

    local selected = self.selected
    local canUndo = ParseBinaryFlag(fields[3])
    local nonce = ParseUInt32(fields[4])
    local serverSequence = ParseUInt32(fields[5], true)
    -- STATE is authoritative for transform, dirty/undo flags, and preview completion. An ACK is
    -- accepted only after the matching STATE has advanced this exact selection to the same sequence.
    if canUndo == nil or not selected or not nonce or nonce ~= selected.nonce or serverSequence == nil or
        serverSequence ~= (selected.serverSequence or 0) then return end

    if operation == "APPLY" then
        self:SetStatus("GameObject transform saved to the world database.", "good", true)
    elseif operation == "CANCEL" then
        self:SetStatus("Preview cancelled; the last applied transform was restored.", "good")
    elseif operation == "UNDO" then
        self:SetStatus("The previous saved transform was restored.", "good", true)
    elseif operation == "MOVE_TO_PLAYER" then
        self:SetStatus("Preview moved to your position. Apply to save it.", "warn")
    elseif operation == "PREVIEW2" then
        if not self.nativeDragging and not self.pendingPreview and not self.previewInFlight then
            self:SetStatus("Mouse drag preview accepted. Apply to save or Cancel to restore.", "warn")
        end
    elseif operation == "SPACE" then
        -- The native client owns the visible world/local gizmo mode.
    elseif operation == "SET_SIZE" then
        self:SetStatus("Template size saved. All spawns using this entry now use the new size.", "good", true)
    elseif operation == "UNDO_SIZE" then
        self:SetStatus("The previous template size was restored for all spawns using this entry.", "good", true)
    end
end

function Editor:HandleError(fields)
    if #fields ~= 6 then return end

    local code = fields[2] ~= "" and fields[2] or "UNKNOWN"
    local message = fields[3] ~= "" and fields[3] or "The server rejected the editor request."
    local errorNonce = ParseUInt32(fields[4], true)
    local errorSequence = ParseUInt32(fields[5], true)
    local errorSpawnId = ParseUInt32(fields[6], true)
    if errorNonce == nil or errorSequence == nil or errorSpawnId == nil then return end

    local nearbyError = code == "BAD_NEARBY_REQUEST" or code == "NEARBY_THROTTLED" or
        code == "STALE_NEARBY" or code == "BAD_NEARBY_SELECTION" or
        code == "NEARBY_TARGET_GONE"
    if nearbyError then
        if errorNonce ~= 0 or errorSequence ~= 0 or errorSpawnId ~= 0 then return end
        self:ResetNearbyResults("Refresh the nearby list and try again.")
        self:SetStatus(message .. " [" .. code .. "]", "error", true)
        return
    end

    local nearbySelectionRejected = self.pendingNearbySelection and
        (code == "LOCKED" or code == "UNSAFE_TARGET")
    if nearbySelectionRejected then
        if errorNonce ~= 0 or errorSequence ~= 0 or errorSpawnId ~= 0 then return end
        self.pendingNearbySelection = nil
        self:SetStatus(message .. " [" .. code .. "]", "error", true)
        return
    end

    local scoped = errorNonce ~= 0 or errorSpawnId ~= 0
    if scoped then
        if errorNonce == 0 or errorSpawnId == 0 or not self.selected or
            errorNonce ~= self.selected.nonce or errorSpawnId ~= self.selected.spawnId or
            errorSequence < (self.selected.serverSequence or 0) then return end
    end
    if scoped and self.sizeRequestPending then
        self.sizeRequestPending = false
    end
    if code == "THROTTLED" and self.previewInFlight then
        if not self.pendingPreview or self.previewInFlight.seq > self.pendingPreview.seq then
            self.pendingPreview = self.previewInFlight
        end
        self.previewInFlight = nil
        self.previewWindow = {}
        self.nextPreviewAt = GetTime() + self.PREVIEW_INTERVAL
    elseif code == "TIMEOUT" or code == "TARGET_GONE" or code == "NO_SELECTION" then
        self:ResetPreviewPipeline(true)
        self.armed = false
        self.selected = nil
        self.canUndo = false
    elseif code == "NOTHING_TO_UNDO" then
        self.canUndo = false
    elseif code == "BAD_TRANSFORM" or code == "BAD_PREVIEW" or code == "STALE_SELECTION" or
        code == "OUT_OF_ORDER" or code == "CACHE_FAILED" or code == "RELOAD_FAILED" then
        self:ResetPreviewPipeline(true)
        self.awaitingAuthoritativeState = true
    end
    self:SetStatus(message .. " [" .. code .. "]", "error", code ~= "THROTTLED")
end

function Editor:HandleServerMessage(payload)
    local fields = SplitPayload(payload)
    local command = string.upper(fields[1] or "")
    if command == "CAP" then
        self:HandleCapability(fields)
    elseif not self.authorized then
        return
    elseif command == "ARMED" and #fields == 1 then
        self:ResetPreviewPipeline(true)
        self.armed = true
        self.selected = nil
        self.canUndo = false
        self:SetStatus("Selection armed: click/use an existing GameObject in the world.", "warn", true)
    elseif command == "SELECTED" then
        self:HandleSelected(fields)
    elseif command == "STATE" then
        self:HandleState(fields)
    elseif command == "SIZE" then
        self:HandleSize(fields)
    elseif command == "NEARBY_BEGIN" then
        self:HandleNearbyBegin(fields)
    elseif command == "NEARBY_ITEM" then
        self:HandleNearbyItem(fields)
    elseif command == "NEARBY_END" then
        self:HandleNearbyEnd(fields)
    elseif command == "ACK" then
        self:HandleAcknowledgement(fields)
    elseif command == "ERROR" then
        self:HandleError(fields)
    elseif command == "DESELECTED" and #fields == 1 then
        self:ResetPreviewPipeline(true)
        self.armed = false
        self.selected = nil
        self.canUndo = false
        self:SetStatus("GameObject deselected and the mouse gizmo was removed.", "muted")
    end
    if command == "STATE" or (command == "ACK" and fields[2] == "PREVIEW2") then
        local now = GetTime()
        if now >= (self.nextPreviewUiAt or 0) then
            self.nextPreviewUiAt = now + 0.10
            if self.page and self.page.Refresh then self.page:Refresh() end
        end
    else WXL.RefreshAll() end
end

function Editor:OnUpdate()
    local now = GetTime()
    if self.nextHelloAt and now >= self.nextHelloAt and not self.capabilityKnown then
        self:Send("HELLO", true)
        self.helloAttempts = (self.helloAttempts or 0) + 1
        if self.helloAttempts < 2 then self.nextHelloAt = now + 2.00 else self.nextHelloAt = nil end
    end
    if self.helloDeadline and now >= self.helloDeadline and not self.capabilityKnown then
        self.helloDeadline = nil
        self.nextHelloAt = nil
        self:SetStatus("The WarcraftXL GameObject editor server module did not respond.", "error", self.pendingOpen)
        self.pendingOpen = false
        WXL.RefreshAll()
    end

    if self.nearbyPending and now - (self.nearbyPending.lastReceivedAt or now) >= self.NEARBY_TIMEOUT then
        self:RejectNearbyResponse("The nearby-object request timed out before the complete list arrived.")
        WXL.RefreshAll()
    end

    self:PollNative()
    self:CheckPreviewTimeout(now)
    self:FlushNativePreview(now)
    if self.applyQueued and not self.nativeDragging and not self.pendingPreview and not self.previewInFlight then
        self:SendApplyNow()
    end
end

local function CreateLabel(parent, text, x, y, width, fontObject)
    local label = parent:CreateFontString(nil, "ARTWORK", fontObject or "GameFontHighlight")
    label:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y)
    label:SetWidth(width or 160)
    label:SetJustifyH("LEFT")
    label:SetText(text or "")
    return label
end

function Editor:PreviewNumbers(values)
    if not self.selected or not self.authorized or self.nativeDragging then return false end
    local transform = NativeFunction("WarcraftXL_GOEditorTransform")
    if not transform then
        self:SetStatus("Restart WoW with the updated WarcraftXL DLL to use exact placement.", "error", true)
        return false
    end
    for i = 1, 6 do
        values[i] = IsFiniteNumber(values[i])
        if not values[i] then return false end
    end
    local ok, accepted = pcall(transform, unpack(values))
    if ok and accepted then self:PollNative(); self:FlushNativePreview(GetTime()) end
    return ok and accepted
end

function Editor:ToggleSnap()
    if self.nativeDragging then return end
    if (self.db.positionSnap or 0) > 0 or (self.db.rotationSnap or 0) > 0 then
        self.db.positionSnap, self.db.rotationSnap = 0, 0
    else
        local p, r = IsFiniteNumber(self.db.lastPositionStep), IsFiniteNumber(self.db.lastRotationStep)
        self.db.positionSnap = p and p > 0 and p <= 100 and p or 0.25
        self.db.rotationSnap = r and r > 0 and r <= 180 and r or 15
    end
    self:ConfigureNativeControls()
    if self.page then self.page:Refresh() end
end

function Editor:OpenPrecision()
    if not self.selected or self.nativeDragging then return end
    local page = self.page
    if not page then return end
    if page.TemplateSize then page.TemplateSize:Hide() end
    if not page.Precision then
        local box = CreateFrame("Frame", nil, page)
        box:SetSize(670, 210)
        box:SetPoint("TOPLEFT", page, "TOPLEFT", 10, -155)
        box:SetFrameStrata("FULLSCREEN_DIALOG")
        box:SetFrameLevel(page:GetFrameLevel() + 10)
        box:EnableMouse(true)
        box:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8",
            edgeFile="Interface\\DialogFrame\\UI-DialogBox-Border", tile=true, tileSize=32, edgeSize=24,
            insets={left=6,right=6,top=6,bottom=6}})
        box:SetBackdropColor(0.018, 0.035, 0.05, 1)
        CreateLabel(box, "Exact placement", 18, -14, 400, "GameFontNormalLarge")
        CreateLabel(box, "Preview updates the world. Apply to database saves your changes.", 18, -37, 635,
            "GameFontHighlightSmall")
        box.fields = {}
        local function values()
            local result = {}
            for i, edit in ipairs(box.fields) do result[i] = edit:GetText() end
            return result
        end
        for i, label in ipairs({"X", "Y", "Z", "Yaw", "Pitch", "Roll"}) do
            local column, row = (i-1) % 3, math.floor((i-1)/3)
            local x, y = 18 + column * 216, -68 - row * 40
            CreateLabel(box, label, x, y+2, 45, "GameFontNormalSmall")
            local edit = CreateFrame("EditBox", nil, box, "InputBoxTemplate")
            edit:SetSize(98, 24); edit:SetPoint("TOPLEFT", box, "TOPLEFT", x+43, y+6)
            edit:SetAutoFocus(false); edit:SetMaxLetters(24)
            edit:SetScript("OnEscapePressed", function(self) self:ClearFocus(); box:Hide() end)
            edit:SetScript("OnEnterPressed", function(self) self:ClearFocus(); Editor:PreviewNumbers(values()) end)
            box.fields[i] = edit
            for j, sign in ipairs({-1, 1}) do
                UI.CreateButton(box, sign < 0 and "-" or "+", x+147+(j-1)*29, y+6, 25, function()
                    local all = values()
                    local number = IsFiniteNumber(all[i])
                    local step = IsFiniteNumber(i <= 3 and box.positionStep:GetText() or box.rotationStep:GetText())
                    if not number or not step or step <= 0 or step > (i <= 3 and 100 or 180) then return end
                    all[i] = number + sign * step
                    edit:SetText(string.format("%.3f", all[i]))
                    Editor:PreviewNumbers(all)
                end)
            end
        end
        local function stepField(label, x, default)
            CreateLabel(box, label, x, -151, 100, "GameFontNormalSmall")
            local edit = CreateFrame("EditBox", nil, box, "InputBoxTemplate")
            edit:SetSize(55, 24); edit:SetPoint("TOPLEFT", box, "TOPLEFT", x+102, -145)
            edit:SetAutoFocus(false); edit:SetMaxLetters(8); edit:SetText(tostring(default))
            edit:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
            return edit
        end
        box.positionStep = stepField("Move step (yd)", 18, Editor.db.lastPositionStep or 0.25)
        box.rotationStep = stepField("Turn step (deg)", 202, Editor.db.lastRotationStep or 15)
        UI.CreateButton(box, "Use steps / snap", 396, -145, 146, function()
            local p, r = IsFiniteNumber(box.positionStep:GetText()), IsFiniteNumber(box.rotationStep:GetText())
            if not p or not r or p < 0 or p > 100 or r < 0 or r > 180 then return end
            Editor.db.positionSnap, Editor.db.rotationSnap = p, r
            Editor.db.lastPositionStep, Editor.db.lastRotationStep = p, r
            Editor:ConfigureNativeControls(); page:Refresh()
        end)
        UI.CreateButton(box, "Preview", 396, -178, 106, function() Editor:PreviewNumbers(values()) end)
        UI.CreateButton(box, "Close", 552, -178, 96, function() box:Hide() end)
        page.Precision = box
    end
    local s = self.selected
    for i, key in ipairs({"x","y","z","yaw","pitch","roll"}) do
        page.Precision.fields[i]:SetText(string.format("%.3f", s[key]))
    end
    page.Precision:Show()
end

function Editor:OpenTemplateSize()
    if not self:CanChangeTemplateSize() or not self.page then return end
    local page = self.page
    if not page.TemplateSize then
        local box = CreateFrame("Frame", nil, page)
        box:SetSize(550, 210)
        box:SetPoint("TOPLEFT", page, "TOPLEFT", 65, -155)
        box:SetFrameStrata("FULLSCREEN_DIALOG")
        box:SetFrameLevel(page:GetFrameLevel() + 10)
        box:EnableMouse(true)
        box:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8",
            edgeFile="Interface\\DialogFrame\\UI-DialogBox-Border", tile=true, tileSize=32, edgeSize=24,
            insets={left=6,right=6,top=6,bottom=6}})
        box:SetBackdropColor(0.018, 0.035, 0.05, 1)
        box.title = CreateLabel(box, "Template size", 18, -16, 510, "GameFontNormalLarge")
        CreateLabel(box, "Changes every spawn using this template. Apply size saves to the database.",
            18, -42, 510, "GameFontHighlightSmall")
        box.current = CreateLabel(box, "", 18, -67, 510, "GameFontNormalSmall")
        CreateLabel(box, "New size", 18, -108, 80, "GameFontNormal")
        local edit = CreateFrame("EditBox", nil, box, "InputBoxTemplate")
        edit:SetSize(110, 24)
        edit:SetPoint("TOPLEFT", box, "TOPLEFT", 108, -101)
        edit:SetAutoFocus(false)
        edit:SetMaxLetters(18)
        edit:SetScript("OnEscapePressed", function(self) self:ClearFocus(); box:Hide() end)
        edit:SetScript("OnEnterPressed", function(self)
            self:ClearFocus(); Editor:SetTemplateSize(self:GetText())
        end)
        box.value = edit
        local function adjust(multiplier)
            if not Editor:CanChangeTemplateSize() then return end
            local value = IsFiniteNumber(edit:GetText())
            if value then
                value = math.max(Editor.selected.minSize, math.min(Editor.selected.maxSize, value * multiplier))
                edit:SetText(string.format("%.6f", value))
            end
        end
        box.smaller = UI.CreateButton(box, "-10%", 238, -101, 100, function() adjust(0.9) end)
        box.larger = UI.CreateButton(box, "+10%", 348, -101, 100, function() adjust(1.1) end)
        box.apply = UI.CreateButton(box, "Apply size", 18, -158, 150, function()
            edit:ClearFocus(); Editor:SetTemplateSize(edit:GetText())
        end)
        box.undo = UI.CreateButton(box, "Undo size", 178, -158, 150, function()
            edit:ClearFocus(); Editor:SetTemplateSize(nil, true)
        end)
        UI.CreateButton(box, "Close", 388, -158, 140, function() box:Hide() end)
        page.TemplateSize = box
    end
    if page.Precision then page.Precision:Hide() end
    page.TemplateSize.value:SetText(string.format("%.6f", self.selected.templateSize))
    page.TemplateSize:Show()
    page:Refresh()
end

local NEARBY_VISIBLE_ROWS = 4
local NEARBY_ROW_HEIGHT = 20

local function ScrollNearbyList(scrollFrame, delta)
    if not scrollFrame or not scrollFrame.GetName then return end
    local scrollbar = _G[scrollFrame:GetName() .. "ScrollBar"]
    if not scrollbar then return end
    local minimum, maximum = scrollbar:GetMinMaxValues()
    local value = math.max(minimum, math.min(maximum,
        scrollbar:GetValue() - (delta * NEARBY_ROW_HEIGHT)))
    scrollbar:SetValue(value)
end

local function CreateNearbyRow(parent, index)
    local row = CreateFrame("Button", nil, parent)
    row:SetSize(650, NEARBY_ROW_HEIGHT)
    row:SetPoint("TOPLEFT", parent, "TOPLEFT", 14, -347 - ((index - 1) * NEARBY_ROW_HEIGHT))
    row:RegisterForClicks("LeftButtonUp")

    local background = row:CreateTexture(nil, "BACKGROUND")
    background:SetAllPoints(row)
    background:SetTexture("Interface\\Buttons\\WHITE8X8")
    row.Background = background

    row:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")

    local function AddColumn(width, x, justify)
        local label = row:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
        label:SetPoint("LEFT", row, "LEFT", x, 0)
        label:SetWidth(width)
        label:SetJustifyH(justify or "LEFT")
        label:SetWordWrap(false)
        return label
    end

    row.Name = AddColumn(306, 6, "LEFT")
    row.Entry = AddColumn(76, 326, "LEFT")
    row.Spawn = AddColumn(100, 412, "LEFT")
    row.Distance = AddColumn(96, 524, "RIGHT")

    row:SetScript("OnClick", function(self)
        if self.item then Editor:SelectNearby(self.item) end
    end)
    row:SetScript("OnEnter", function(self)
        if not self.item then return end
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:AddLine(self.item.name, 0.58, 0.91, 1.00)
        GameTooltip:AddDoubleLine("Entry", tostring(self.item.entry), 0.72, 0.76, 0.80, 1, 1, 1)
        GameTooltip:AddDoubleLine("Spawn", tostring(self.item.spawnId), 0.72, 0.76, 0.80, 1, 1, 1)
        GameTooltip:AddDoubleLine("Distance", string.format("%.1f yd", self.item.distance), 0.72, 0.76, 0.80, 1, 1, 1)
        GameTooltip:Show()
    end)
    row:SetScript("OnLeave", function() GameTooltip:Hide() end)
    row:EnableMouseWheel(true)
    row:SetScript("OnMouseWheel", function(self, delta)
        ScrollNearbyList(parent.NearbyScroll, delta)
    end)
    row:Hide()
    return row
end

function WXL.CreateObjectEditorPage(panel, CreatePage, CreateNote)
    -- Core can build the panel before the editor's ADDON_LOADED handler runs.
    if not Editor.db then Editor:InitializePreferences() end

    -- The nearby-object list already owns a dedicated FauxScrollFrame. Keep the
    -- outer editor page fixed so mouse-wheel input remains scoped to that list.
    local page = CreatePage(panel, 430, false)
    page.objectEditorManaged = true

    UI.CreateSectionTitle(page, "GM GameObject editor", 10, -8)
    page.Status = CreateLabel(page, "", 12, -39, 680, "GameFontHighlightSmall")
    page.Selected = CreateLabel(page, "No GameObject selected.", 12, -63, 680, "GameFontHighlightSmall")
    page.Selected:SetTextColor(0.78, 0.90, 0.98)
    page.Transform = CreateLabel(page, "", 12, -84, 680, "GameFontHighlightSmall")
    page.Transform:SetTextColor(0.66, 0.72, 0.78)

    page.SelectButton = UI.CreateButton(page, "Select GameObject", 12, -116, 148, function() Editor:ToggleSelectionArm() end)
    page.DeselectButton = UI.CreateButton(page, "Deselect", 170, -116, 112, function() Editor:Deselect() end)
    page.MoveToPlayerButton = UI.CreateButton(page, "Move to player", 292, -116, 142, function() Editor:MoveToPlayer() end)
    page.PrecisionButton = UI.CreateButton(page, "Exact placement", 444, -116, 150, function() Editor:OpenPrecision() end)

    local toolTitle = CreateLabel(page, "Mouse gizmo", 12, -166, 240, "GameFontNormalLarge")
    toolTitle:SetTextColor(0.58, 0.91, 1.00)
    CreateNote(page, "Drag an axis or ring; choose X/Y/Z below to isolate a full rotation ring. Apply saves it.",
        150, -170, 535)
    page.MoveToolButton = UI.CreateButton(page, "Move", 16, -198, 150, function() Editor:SetTool("translate") end)
    page.RotateToolButton = UI.CreateButton(page, "Rotate", 176, -198, 150, function() Editor:SetTool("rotate") end)
    page.SpaceButton = UI.CreateButton(page, "Axes: World", 336, -198, 150, function() Editor:ToggleCoordinateSpace() end)
    page.SnapButton = UI.CreateButton(page, "Snap: Off", 496, -198, 188, function() Editor:ToggleSnap() end)

    page.RotationAxisLabel = CreateLabel(page, "Rotation axis", 16, -231, 100, "GameFontNormalSmall")
    page.RotationAllButton = UI.CreateButton(page, "All", 124, -225, 106,
        function() Editor:SetRotationAxis("all") end)
    page.RotationXButton = UI.CreateButton(page, "X", 238, -225, 106,
        function() Editor:SetRotationAxis("x") end)
    page.RotationYButton = UI.CreateButton(page, "Y", 352, -225, 106,
        function() Editor:SetRotationAxis("y") end)
    page.RotationZButton = UI.CreateButton(page, "Z", 466, -225, 106,
        function() Editor:SetRotationAxis("z") end)

    page.ApplyButton = UI.CreateButton(page, "Apply to database", 12, -260, 160, function() Editor:Apply() end)
    page.CancelButton = UI.CreateButton(page, "Cancel preview", 182, -260, 154, function() Editor:Cancel() end)
    page.UndoButton = UI.CreateButton(page, "Undo last apply", 346, -260, 154, function() Editor:Undo() end)
    page.SizeButton = UI.CreateButton(page, "Template size...", 510, -260, 174,
        function() Editor:OpenTemplateSize() end)

    local nearbyTitle = CreateLabel(page, "Nearby database GameObjects", 12, -302, 250, "GameFontNormal")
    nearbyTitle:SetTextColor(0.58, 0.91, 1.00)
    page.NearbySummary = CreateLabel(page, "", 260, -304, 280, "GameFontHighlightSmall")
    page.NearbySummary:SetTextColor(0.66, 0.72, 0.78)
    page.RefreshNearbyButton = UI.CreateButton(page, "Refresh nearby", 550, -292, 138,
        function() Editor:RequestNearby() end)

    page.NearbyNameHeader = CreateLabel(page, "Name", 20, -329, 306, "GameFontNormalSmall")
    page.NearbyEntryHeader = CreateLabel(page, "Entry", 340, -329, 76, "GameFontNormalSmall")
    page.NearbySpawnHeader = CreateLabel(page, "Spawn", 426, -329, 100, "GameFontNormalSmall")
    page.NearbyDistanceHeader = CreateLabel(page, "Distance", 538, -329, 96, "GameFontNormalSmall")
    page.NearbyDistanceHeader:SetJustifyH("RIGHT")

    page.NearbyScroll = CreateFrame("ScrollFrame", "WarcraftXLObjectEditorNearbyScrollFrame", page,
        "FauxScrollFrameTemplate")
    page.NearbyScroll:SetPoint("TOPLEFT", page, "TOPLEFT", 12, -345)
    page.NearbyScroll:SetSize(668, NEARBY_VISIBLE_ROWS * NEARBY_ROW_HEIGHT)
    page.NearbyScroll:SetScript("OnVerticalScroll", function(self, offset)
        FauxScrollFrame_OnVerticalScroll(self, offset, NEARBY_ROW_HEIGHT, function()
            if page.RefreshNearbyRows then page:RefreshNearbyRows() end
        end)
    end)
    page.NearbyScroll:EnableMouseWheel(true)
    page.NearbyScroll:SetScript("OnMouseWheel", function(self, delta)
        ScrollNearbyList(self, delta)
    end)

    page.NearbyRows = {}
    for index = 1, NEARBY_VISIBLE_ROWS do
        page.NearbyRows[index] = CreateNearbyRow(page, index)
    end

    function page:RefreshNearbyRows()
        local items = Editor.nearbyItems or {}
        FauxScrollFrame_Update(self.NearbyScroll, #items, NEARBY_VISIBLE_ROWS, NEARBY_ROW_HEIGHT)
        local offset = FauxScrollFrame_GetOffset(self.NearbyScroll)
        local rowsEnabled = Editor.authorized and Editor.nativeAvailable and
            Editor.serverProtocol >= Editor.PROTOCOL_VERSION

        for rowIndex = 1, NEARBY_VISIBLE_ROWS do
            local row = self.NearbyRows[rowIndex]
            local item = items[offset + rowIndex]
            row.item = item
            if item then
                row.Name:SetText(item.name)
                row.Entry:SetText(tostring(item.entry))
                row.Spawn:SetText(tostring(item.spawnId))
                row.Distance:SetText(string.format("%.1f yd", item.distance))
                local selected = Editor.selected and Editor.selected.spawnId == item.spawnId
                if selected then
                    row.Background:SetVertexColor(0.16, 0.52, 0.34, 0.45)
                elseif rowIndex % 2 == 0 then
                    row.Background:SetVertexColor(0.16, 0.23, 0.29, 0.30)
                else
                    row.Background:SetVertexColor(0.10, 0.15, 0.20, 0.22)
                end
                if rowsEnabled then
                    row:Enable()
                    row.Name:SetTextColor(0.88, 0.92, 0.96)
                else
                    row:Disable()
                    row.Name:SetTextColor(0.50, 0.54, 0.58)
                end
                row:Show()
            else
                row:Hide()
            end
        end
    end

    function page:Refresh()
        local color = STATUS_COLORS[Editor.statusKind] or STATUS_COLORS.muted
        self.Status:SetText(Editor.statusText or "")
        self.Status:SetTextColor(color[1], color[2], color[3])

        local selected = Editor.selected
        if selected then
            local dirtyText = selected.dirty and "  |cffffcc55Preview not saved|r" or "  |cff66ff99Saved|r"
            self.Selected:SetText(string.format("%s  |cff7fbfffEntry %u|r  |cff7fbfffSpawn %u|r%s",
                selected.name, selected.entry, selected.spawnId, dirtyText))
            self.Transform:SetText(string.format("Position  %s, %s, %s    Rotation  %s / %s / %s",
                FormatPosition(selected.x), FormatPosition(selected.y), FormatPosition(selected.z),
                FormatRotation(selected.yaw), FormatRotation(selected.pitch), FormatRotation(selected.roll)))
        else
            self.Selected:SetText(Editor.armed
                and "Selection armed - click/use an existing GameObject in the world."
                or "No GameObject selected.")
            self.Transform:SetText("")
        end

        self.SelectButton:SetText(Editor.armed and "Stop selecting" or (selected and "Select another" or "Select GameObject"))
        self.MoveToolButton:SetText(Editor.nativeTool == "translate" and "Move (active)" or "Move")
        self.RotateToolButton:SetText(Editor.nativeTool == "rotate" and "Rotate (active)" or "Rotate")
        self.SpaceButton:SetText("Axes: " .. (Editor.nativeSpace == "local" and "Local" or "World"))
        self.RotationAllButton:SetText(Editor.nativeAxis == "all" and "All (active)" or "All")
        self.RotationXButton:SetText(Editor.nativeAxis == "x" and "X (active)" or "X")
        self.RotationYButton:SetText(Editor.nativeAxis == "y" and "Y (active)" or "Y")
        self.RotationZButton:SetText(Editor.nativeAxis == "z" and "Z (active)" or "Z")
        self.NearbySummary:SetText(Editor.nearbyMessage or "")
        self.RefreshNearbyButton:SetText(Editor.nearbyPending and "Refreshing..." or "Refresh nearby")

        local authorized = Editor.authorized
        local nativeReady = authorized and Editor.nativeAvailable and Editor.serverProtocol >= Editor.PROTOCOL_VERSION
        local hasSelection = nativeReady and selected ~= nil and not Editor.sizeRequestPending
        if (Editor.db.positionSnap or 0) > 0 or (Editor.db.rotationSnap or 0) > 0 then
            self.SnapButton:SetText(string.format("Snap: %g yd / %g deg", Editor.db.positionSnap, Editor.db.rotationSnap))
        else self.SnapButton:SetText("Snap: Off") end
        SetButtonEnabled(self.PrecisionButton, hasSelection and not Editor.nativeDragging)
        SetButtonEnabled(self.SizeButton, Editor:CanChangeTemplateSize())
        if self.TemplateSize then
            if not selected or not selected.templateSize then
                self.TemplateSize:Hide()
            else
                local box = self.TemplateSize
                box.title:SetText(string.format("Template size - Entry %u", selected.entry))
                box.current:SetText(string.format("Saved: %g   Allowed: %g to %g",
                    selected.templateSize, selected.minSize, selected.maxSize))
                local ready = Editor:CanChangeTemplateSize()
                SetButtonEnabled(box.smaller, ready)
                SetButtonEnabled(box.larger, ready)
                SetButtonEnabled(box.apply, ready)
                SetButtonEnabled(box.undo, ready and selected.canUndoSize)
            end
        end
        SetButtonEnabled(self.SnapButton, hasSelection and not Editor.nativeDragging)
        if self.Precision and not hasSelection then self.Precision:Hide() end
        SetButtonEnabled(self.SelectButton, authorized)
        SetButtonEnabled(self.DeselectButton, selected ~= nil)
        SetButtonEnabled(self.MoveToPlayerButton, selected ~= nil and not Editor.nativeDragging and
            not Editor.pendingPreview and not Editor.previewInFlight and not Editor.sizeRequestPending)
        SetButtonEnabled(self.MoveToolButton, hasSelection and not Editor.nativeDragging)
        SetButtonEnabled(self.RotateToolButton, hasSelection and not Editor.nativeDragging)
        SetButtonEnabled(self.SpaceButton, hasSelection and not Editor.nativeDragging)
        local canChooseAxis = hasSelection and Editor.nativeAxisAvailable and
            Editor.nativeTool == "rotate" and not Editor.nativeDragging
        SetButtonEnabled(self.RotationAllButton, canChooseAxis)
        SetButtonEnabled(self.RotationXButton, canChooseAxis)
        SetButtonEnabled(self.RotationYButton, canChooseAxis)
        SetButtonEnabled(self.RotationZButton, canChooseAxis)
        SetButtonEnabled(self.ApplyButton, hasSelection and selected.dirty and not Editor.nativeDragging)
        SetButtonEnabled(self.CancelButton, hasSelection and selected.dirty)
        SetButtonEnabled(self.UndoButton, hasSelection and Editor.canUndo and not selected.dirty)
        SetButtonEnabled(self.RefreshNearbyButton, authorized and
            Editor.serverProtocol >= Editor.PROTOCOL_VERSION and Editor.nearbyPending == nil)
        self:RefreshNearbyRows()
    end

    Editor.page = page
    page:Refresh()
    return page
end

function WXL.OpenObjectEditor()
    WXL.OpenPanel()
    if Editor.authorized then
        if WXL.Panel and WXL.Panel.SelectTab then
            WXL.Panel:SelectTab(Editor.OBJECTS_TAB_INDEX)
            WXL.Panel:Refresh()
        end
        return
    end
    Editor.pendingOpen = true
    if Editor.capabilityKnown then
        Editor:SetStatus("GameObject editing is restricted to authorized GM accounts.", "error", true)
        Editor.pendingOpen = false
    else
        Editor:SetStatus("Checking GameObject editor GM authorization...", "muted")
        Editor:RequestCapability(true)
    end
    WXL.RefreshAll()
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("ADDON_LOADED")
eventFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
eventFrame:RegisterEvent("PLAYER_LEAVING_WORLD")
eventFrame:RegisterEvent("CHAT_MSG_ADDON")
eventFrame:SetScript("OnEvent", function(self, event, ...)
    if event == "ADDON_LOADED" then
        local addonName = ...
        if addonName ~= WXL.ADDON_NAME then return end
        Editor:InitializePreferences()
        Editor:DetectNativeBridge()
        if type(RegisterAddonMessagePrefix) == "function" then pcall(RegisterAddonMessagePrefix, Editor.PREFIX) end
    elseif event == "PLAYER_ENTERING_WORLD" then
        Editor:ResetSession(true)
    elseif event == "PLAYER_LEAVING_WORLD" then
        Editor:ResetSession(false)
    elseif event == "CHAT_MSG_ADDON" then
        local prefix, payload, distribution, sender = ...
        if prefix ~= Editor.PREFIX then return end
        if distribution and distribution ~= "" and distribution ~= "WHISPER" then return end
        if ShortPlayerName(sender) ~= ShortPlayerName(UnitName("player")) then return end
        Editor:HandleServerMessage(payload)
    end
end)
eventFrame:SetScript("OnUpdate", function() Editor:OnUpdate() end)
