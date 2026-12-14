local ADDON_NAME = ...
local PLAYER_NAME = UnitName("player")

--[[--------------------------------------------------------------------
Goblin Gambit Lockpick - native 3.3.5a client UI

FILE MAP
1) USER-EDITABLE CONFIG
   - TEXT: visible labels and tooltip strings
   - MEDIA: texture paths and icons
   - COLORS: common colors used by the frame
   - UI: sizes, padding, and anchor offsets

2) RUNTIME STATE
   - state: lockbox/minigame data coming from the server
   - frame locals: references to the widgets created in CreateMainFrame()

3) HELPERS / SERVER / UI BUILD
   - utility math and formatting helpers
   - bridge commands and protocol parsing
   - frame construction and OnUpdate behavior

When you want to "move stuff around", start with the UI table below.
When you want to reskin it later, start with MEDIA.
The main window now expects a single full-frame backdrop image in Media/MainFrameBackdrop.tga.
----------------------------------------------------------------------]]

local PROTOCOL_PREFIX = "GGLOCK_"
local BASE_MEDIA_PATH = "Interface\\AddOns\\" .. ADDON_NAME .. "\\Media\\"

-- The server minigame normalizes the timing lane to 0..1000.
local TRACK_VALUE_MAX = 1000
local DEFAULT_TARGET_HALF_WIDTH = 96

-- --------------------------------------------------------------------
-- USER-EDITABLE TEXT
-- Change these strings if you want different wording in the frame.
-- --------------------------------------------------------------------
local TEXT = {
    title = "Goblin Gambit",
    subtitle = "Reliable outcomes. Questionable methods.",

    emptyResult = "Load a lock to begin.",
    emptyStatus = "Waiting for a locked item or chest.",
    waitingResult = "Reading tumblers...",
    waitingStatus = "Lock loaded.",

    loadedPanelTitle = "Loaded Lock",
    howToTitle = "How it works",
    howToBody =
        "1. Drop a locked lockbox into the item slot, or use Nearby Chest.\n"
        .. "2. Wait for the target window.\n"
        .. "3. Press Set Tumbler while the needle is inside it.\n"
        .. "4. Land three catches before three strikes.",

    noItemName = "No lock loaded",
    noItemMeta = "Drop a locked item above or\nscan for a nearby chest.",
    unresolvedMeta = "Bag slot unresolved",
    worldChestMeta = "Nearby world chest",

    trackTitle = "Timing Track",
    trackHint = "Press Set Tumbler while it is inside the green window.",
    bottomHint = "Drop a locked item into the slot\nor load a nearby chest.",

    setTumblerButton = "Set Tumbler",
    clearButton = "Clear Lock",
    nearbyChestButton = "Nearby Chest",

    placeholder = "Drop\nItem",

    tooltipTitle = "Goblin Gambit Lockpicking",
    tooltipEmpty = "Drop a locked item here or use Nearby Chest to begin.",
    tooltipLoadedLeft = "Left-click to read this lock again.",
    tooltipLoadedRight = "Right-click to clear the slot.",
    tooltipMinimapLeft = "Left-click: Open or close.",
    tooltipMinimapRight = "Right-click: Clear loaded lock.",
}

-- --------------------------------------------------------------------
-- USER-EDITABLE MEDIA
-- Swap these paths later if you want custom art. For now everything is
-- Blizzard-native so the addon is portable and easy to reskin.
-- --------------------------------------------------------------------
local MEDIA = {
    -- Stock panel backdrops used by the interior inset frames.
    stockBackdropBackground = "Interface\\Tooltips\\UI-Tooltip-Background",
    stockBackdropBorder = "Interface\\Tooltips\\UI-Tooltip-Border",

    -- Main frame art.
    mainFrameArt = BASE_MEDIA_PATH .. "MainFrameBackdrop.tga",
    dialogHeader = "Interface\\DialogFrame\\UI-DialogBox-Header",

    quickslot = "Interface\\Buttons\\UI-Quickslot",
    quickslotBorder = "Interface\\Buttons\\UI-Quickslot2",
    buttonHighlight = "Interface\\Buttons\\ButtonHilight-Square",
    solid = "Interface\\Buttons\\WHITE8X8",

    minimapIcon = "Interface\\Icons\\inv_archaeology_70_blackrookkey",
    minimapBackground = "Interface\\Minimap\\UI-Minimap-Background",
    minimapBorder = "Interface\\Minimap\\MiniMap-TrackingBorder",
    minimapHighlight = "Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight",
    fallbackItemIcon = "Interface\\Icons\\INV_Misc_QuestionMark",
    worldChestIcon = "Interface\\Icons\\INV_Crate_03",

    trackPlate = BASE_MEDIA_PATH .. "TrackPlate.tga",
    trackGroove = BASE_MEDIA_PATH .. "TrackGroove.tga",
    targetWindow = BASE_MEDIA_PATH .. "TargetWindow.tga",
    needleArrow = BASE_MEDIA_PATH .. "NeedleArrow.tga",
    needleGlow = BASE_MEDIA_PATH .. "NeedleGlow.tga",
    lampGreenOn = BASE_MEDIA_PATH .. "LampGreenOn.tga",
    lampGreenOff = BASE_MEDIA_PATH .. "LampGreenOff.tga",
    lampRedOn = BASE_MEDIA_PATH .. "LampRedOn.tga",
    lampRedOff = BASE_MEDIA_PATH .. "LampRedOff.tga",
}

-- --------------------------------------------------------------------
-- USER-EDITABLE COLORS
-- Centralized here so you do not have to hunt for SetVertexColor calls.
-- --------------------------------------------------------------------
local COLORS = {
    accent = { 1.0, 0.82, 0.25 },
    success = { 0.55, 0.95, 0.55 },
    error = { 1.0, 0.35, 0.22 },

    panelBorder = { 0.62, 0.58, 0.42, 1.0 },
    panelBG = { 0.08, 0.08, 0.08, 0.95 },
    insetBG = { 0.04, 0.04, 0.04, 0.92 },

    leftPanelBG = { 0.03, 0.03, 0.03, 0.82 },
    rightPanelBG = { 0.03, 0.03, 0.03, 0.78 },
    bottomPanelBG = { 0.02, 0.02, 0.02, 0.88 },

    trackBG = { 1.0, 1.0, 1.0, 1.0 },
    trackShade = { 1.0, 1.0, 1.0, 0.70 },

    targetActive = { 1.0, 1.0, 1.0, 1.0 },
    targetIdle = { 0.75, 0.75, 0.75, 0.75 },
    targetCenterLine = { 0.96, 0.84, 0.40, 0.70 },

    moverActive = { 1.0, 1.0, 1.0, 1.0 },
    moverIdle = { 0.92, 0.92, 0.92, 0.95 },
    moverGlow = { 0.55, 1.0, 0.60, 0.85 },
}

-- --------------------------------------------------------------------
-- USER-EDITABLE LAYOUT
-- This is the main table to tweak when you are being picky.
-- Most visible positions, widths, heights, and padding live here.
-- --------------------------------------------------------------------
local UI = {
    frame = {
        width = 700,
        height = 510,
        point = "CENTER",
        x = 0,
        y = 0,
    },

    header = {
        width = 320,
        height = 64,
        y = -18,
        titleY = -12,
        subtitleY = -54,
    },

    leftPanel = {
        x = 62,
        y = -104,
        width = 212,
        height = 276,
    },

    rightPanel = {
        x = 278,
        y = -104,
        width = 360,
        height = 180,
    },

    bottomPanel = {
        x = 158,
        y = -382,
        width = 506,
        height = 62,
    },

    itemSlot = {
        x = 14,
        y = -48,
        size = 112,
        iconInset = 26,
    },

    lights = {
        x = 18,
        tumblersY = -80,
        strikesY = -124,
        size = 18,
        spacing = 14,
        rowOffsetY = -6,
    },

    trackPanel = {
        x = 0,
        y = -184,
        width = 362,
        height = 92,
        labelX = 10,
        labelY = -10,
        hintX = 4,
        hintY = -6,
    },

    track = {
        x = 10,
        y = -26,
        width = 338,
        height = 44,
        paddingLeft = 16,
        paddingRight = 16,
        endTickHeightOffset = 8,
        centerTickHeightOffset = 12,
        minorTickHeightOffset = 20,
        borderInset = 4,
        targetHeightInset = 8,
        targetMinWidth = 18,
        targetCenterLineTopOffset = -4,
        targetCenterLineBottomOffset = 4,
        arrowWidth = 22,
        arrowHeight = 38,
        arrowGlowWidth = 30,
        arrowGlowHeight = 42,
    },

    text = {
        panelPadding = 14,
        resultTop = -16,
        statusOffsetY = -8,
        itemNameOffsetY = -12,
        itemMetaOffsetY = -6,
        howToOffsetY = -16,
        helpOffsetY = -8,
        helpBottomPadding = 12,
        bottomHintLeft = 14,
        bottomHintRightGap = -14,
    },

    actionButtons = {
        width = 108,
        height = 22,
        spacing = 10,
        rightPadding = 14,
    },

    minimap = {
        width = 32,
        height = 32,
        x = -70,
        y = -50,
        iconSize = 20,
    },
}

-- Derived track math. Edit the UI.track values above, not these.
local TRACK_WIDTH = UI.track.width
local TRACK_HEIGHT = UI.track.height
local TRACK_PLAY_MIN_X = UI.track.paddingLeft
local TRACK_PLAY_MAX_X = TRACK_WIDTH - UI.track.paddingRight
local TRACK_PLAY_WIDTH = TRACK_PLAY_MAX_X - TRACK_PLAY_MIN_X

-- --------------------------------------------------------------------
-- RUNTIME STATE
-- Everything here changes while you play; do not use this section for
-- theme/layout work.
-- --------------------------------------------------------------------
local state = {
    targetType = nil,
    displayText = nil,

    itemLink = nil,
    itemID = nil,
    bag = nil,
    slot = nil,

    loaded = false,
    waiting = false,
    catchesNeeded = 3,
    catchesDone = 0,
    strikes = 0,
    maxStrikes = 3,

    targetCenter = 500,
    targetHalfWidth = DEFAULT_TARGET_HALF_WIDTH,

    sampleX = TRACK_PLAY_MIN_X + 60,
    moverDir = 1,
    moverSpeed = 300,

    lockoutEnd = 0,
    lastCooldownText = nil,

    pendingBag = nil,
    pendingSlot = nil,
}

-- --------------------------------------------------------------------
-- FRAME REFERENCES
-- These locals are filled in once CreateMainFrame() builds the UI.
-- They are kept near the top so it is easy to see what visual pieces
-- exist in the addon.
-- --------------------------------------------------------------------
local frame
local minimapButton
local itemButton
local catchButton
local clearButton
local nearbyChestButton
local resultText
local statusText
local itemNameText
local itemMetaText
local helpText
local progressLights
local strikeLights
local track
local targetFrame
local targetFill
local targetCenterLine
local mover
local moverGlow
local moverArrow

local math_abs = math.abs
local math_ceil = math.ceil
local math_floor = math.floor
local math_max = math.max
local math_min = math.min

-- --------------------------------------------------------------------
-- UTILITY HELPERS
-- Small reusable math/text helpers used throughout the file.
-- --------------------------------------------------------------------
-- Clamp a number into a range.
local function Clamp(value, low, high)
    if value < low then
        return low
    elseif value > high then
        return high
    end
    return value
end

-- Round a number to the nearest integer.
local function Round(n)
    if n >= 0 then
        return math_floor(n + 0.5)
    end
    return math_ceil(n - 0.5)
end

-- Chat helper for addon messages.
local function Print(msg)
    DEFAULT_CHAT_FRAME:AddMessage("|cffd7ba7dGoblin Gambit|r: " .. tostring(msg))
end

-- Safely derive a readable item name from an item link.
local function GetItemDisplayName(itemLink)
    if not itemLink then
        return TEXT.noItemName
    end

    local name = GetItemInfo(itemLink)
    if name and name ~= "" then
        return name
    end

    name = string.match(itemLink, "%[(.+)%]")
    if name and name ~= "" then
        return name
    end

    return itemLink
end

-- Returns true when the display text is a real item hyperlink.
local function IsItemDisplayText(displayText)
    return type(displayText) == "string" and string.find(displayText, "|Hitem:") ~= nil
end

-- Strip WoW color sequences from a display string.
local function StripColorCodes(textValue)
    if type(textValue) ~= "string" then
        return ""
    end

    local stripped = string.gsub(textValue, "|c%x%x%x%x%x%x%x%x", "")
    stripped = string.gsub(stripped, "|r", "")
    return stripped
end

-- Get a readable display name for either an item link or a chest label.
local function GetLoadedDisplayName()
    if not state.displayText then
        return TEXT.noItemName
    end

    if IsItemDisplayText(state.displayText) then
        return GetItemDisplayName(state.displayText)
    end

    local plain = StripColorCodes(state.displayText)
    local bracketed = string.match(plain, "%[(.+)%]")
    if bracketed and bracketed ~= "" then
        return bracketed
    end

    if plain ~= "" then
        return plain
    end

    return TEXT.noItemName
end

-- Pick an icon for the currently loaded target.
local function GetLoadedIconTexture()
    if state.targetType == "ITEM" and state.itemLink then
        return GetItemIcon(state.itemLink) or MEDIA.fallbackItemIcon
    end

    if state.targetType == "CHEST" then
        return MEDIA.worldChestIcon or MEDIA.fallbackItemIcon
    end

    return MEDIA.fallbackItemIcon
end

-- Returns true while the server-enforced jam/cooldown is active.
local function IsLockedOut()
    return (state.lockoutEnd or 0) > GetTime()
end

-- Seconds remaining before the lock can be touched again.
local function GetLockoutRemaining()
    local remaining = math_ceil((state.lockoutEnd or 0) - GetTime())
    if remaining < 0 then
        remaining = 0
    end
    return remaining
end

-- Writes the small status line under the main result text.
local function SetStatus(text, r, g, b)
    local accent = COLORS.accent
    if not statusText then
        return
    end

    statusText:SetText(text or "")
    statusText:SetTextColor(r or accent[1], g or accent[2], b or accent[3])
end

-- Convert a server value (0..1000) into pixels on the timing track.
local function ValueToTrackX(value)
    local pct = Clamp((value or 0) / TRACK_VALUE_MAX, 0, 1)
    return TRACK_PLAY_MIN_X + (pct * TRACK_PLAY_WIDTH)
end

-- Convert a track pixel back into the server value space.
local function TrackXToValue(x)
    local pct = (Clamp(x or TRACK_PLAY_MIN_X, TRACK_PLAY_MIN_X, TRACK_PLAY_MAX_X) - TRACK_PLAY_MIN_X) / TRACK_PLAY_WIDTH
    return Round(pct * TRACK_VALUE_MAX)
end

-- Current moving needle position converted into the 0..1000 protocol value.
local function GetCurrentSampleValue()
    return TrackXToValue(state.sampleX or TRACK_PLAY_MIN_X)
end

-- True when the current needle position is inside the target window.
local function IsCurrentSampleInside()
    return math_abs(GetCurrentSampleValue() - (state.targetCenter or 0)) <=
        (state.targetHalfWidth or DEFAULT_TARGET_HALF_WIDTH)
end

-- Shared Wrath-era backdrop helper for panels and framed elements.
local function CreateBackdrop(frameObj, r, g, b, a)
    local border = COLORS.panelBorder
    local panelBG = COLORS.panelBG

    frameObj:SetBackdrop({
        bgFile = MEDIA.stockBackdropBackground,
        edgeFile = MEDIA.stockBackdropBorder,
        tile = true,
        tileSize = 16,
        edgeSize = 12,
        insets = { left = 3, right = 3, top = 3, bottom = 3 },
    })
    frameObj:SetBackdropColor(r or panelBG[1], g or panelBG[2], b or panelBG[3], a or panelBG[4])
    frameObj:SetBackdropBorderColor(border[1], border[2], border[3], border[4])
end

-- Small boxed panel used for the left/right/bottom content areas.
local function CreateInsetPanel(parent, width, height, x, y, bgColor)
    local bg = bgColor or COLORS.insetBG
    local panel = CreateFrame("Frame", nil, parent)
    panel:SetWidth(width)
    panel:SetHeight(height)
    panel:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y)
    CreateBackdrop(panel, bg[1], bg[2], bg[3], bg[4])
    return panel
end

-- --------------------------------------------------------------------
-- SERVER BRIDGE HELPERS
-- Everything here is about sending commands to or receiving messages from
-- the server-side lockpicking script.
-- --------------------------------------------------------------------
-- The server bridge currently expects the player name as the whisper target.
local function GetCommandRecipient()
    return PLAYER_NAME
end

-- Sends a .gglock command to the server-side bridge.
local function SendBridgeCommand(commandText)
    local recipient = GetCommandRecipient()
    if not recipient or recipient == "" or not commandText or commandText == "" then
        return false
    end

    if not string.find(commandText, "^%.gglock%s+") then
        commandText = ".gglock " .. commandText
    end

    SendChatMessage(commandText, "WHISPER", nil, recipient)
    return true
end

-- Resolve a picked-up item back to a bag/slot pair.
local function FindBagSlotForItemLink(itemLink, itemID)
    if not itemLink and not itemID then
        return nil, nil
    end

    local bag
    for bag = 0, 4 do
        local slots = GetContainerNumSlots(bag)
        local slot
        for slot = 1, slots do
            local link = GetContainerItemLink(bag, slot)
            if link then
                local match = false
                if itemLink and link == itemLink then
                    match = true
                elseif itemID then
                    local foundID = tonumber(string.match(link, "item:(%d+)"))
                    if foundID and foundID == itemID then
                        match = true
                    end
                end

                if match then
                    return bag, slot
                end
            end
        end
    end

    return nil, nil
end

-- Reset minigame progress while optionally preserving the loaded target.
local function ResetRoundState(keepTarget)
    state.loaded = false
    state.waiting = false
    state.catchesNeeded = 3
    state.catchesDone = 0
    state.strikes = 0
    state.maxStrikes = 3
    state.targetCenter = 500
    state.targetHalfWidth = DEFAULT_TARGET_HALF_WIDTH
    state.sampleX = TRACK_PLAY_MIN_X + 60
    state.moverDir = 1
    state.moverSpeed = 300
    state.lastCooldownText = nil

    if not keepTarget then
        state.targetType = nil
        state.displayText = nil
        state.itemLink = nil
        state.itemID = nil
        state.bag = nil
        state.slot = nil
    end
end

-- Refresh tumbler/strike indicator lights.
local function UpdateLights()
    local catchesDone = state.catchesDone or 0
    local strikes = state.strikes or 0
    local i

    if progressLights then
        for i = 1, 3 do
            progressLights[i]:SetTexture((i <= catchesDone) and MEDIA.lampGreenOn or MEDIA.lampGreenOff)
        end
    end

    if strikeLights then
        for i = 1, 3 do
            strikeLights[i]:SetTexture((i <= strikes) and MEDIA.lampRedOn or MEDIA.lampRedOff)
        end
    end
end

-- Updates the minimap launcher and its lockout indicator.
local function RefreshMinimapButton()
    if not minimapButton then
        return
    end

    if IsLockedOut() then
        local remaining = GetLockoutRemaining()
        minimapButton.cooldown:SetCooldown(GetTime(), remaining)
        minimapButton.icon:SetVertexColor(1.0, 0.60, 0.60)
    else
        minimapButton.cooldown:SetCooldown(0, 0)
        minimapButton.icon:SetVertexColor(1.0, 1.0, 1.0)
    end
end

-- Reposition the target window and moving needle on the timing lane.
local function UpdateTrackVisuals()
    if not track or not targetFrame or not mover then
        return
    end

    local leftValue = (state.targetCenter or 500) - (state.targetHalfWidth or DEFAULT_TARGET_HALF_WIDTH)
    local rightValue = (state.targetCenter or 500) + (state.targetHalfWidth or DEFAULT_TARGET_HALF_WIDTH)

    local leftX = ValueToTrackX(leftValue)
    local rightX = ValueToTrackX(rightValue)
    local width = math_max(UI.track.targetMinWidth, rightX - leftX)
    local sampleX = state.sampleX or TRACK_PLAY_MIN_X

    targetFrame:ClearAllPoints()
    targetFrame:SetPoint("LEFT", track, "LEFT", leftX, 0)
    targetFrame:SetWidth(width)
    targetFrame:SetHeight(TRACK_HEIGHT - UI.track.targetHeightInset)

    targetFill:SetAllPoints(targetFrame)

    local centerX = ValueToTrackX(state.targetCenter or 500)
    targetCenterLine:ClearAllPoints()
    targetCenterLine:SetPoint("TOP", track, "LEFT", centerX, UI.track.targetCenterLineTopOffset)
    targetCenterLine:SetPoint("BOTTOM", track, "LEFT", centerX, UI.track.targetCenterLineBottomOffset)

    mover:ClearAllPoints()
    mover:SetPoint("CENTER", track, "LEFT", sampleX, 0)
    mover:SetWidth(UI.track.arrowWidth)
    mover:SetHeight(UI.track.arrowHeight)

    if state.loaded and not state.waiting and not IsLockedOut() and IsCurrentSampleInside() then
        targetFill:SetVertexColor(COLORS.targetActive[1], COLORS.targetActive[2],
            COLORS.targetActive[3], COLORS.targetActive[4])
        moverArrow:SetVertexColor(COLORS.moverActive[1], COLORS.moverActive[2], COLORS.moverActive[3],
            COLORS.moverActive[4])
        moverGlow:SetVertexColor(COLORS.moverGlow[1], COLORS.moverGlow[2], COLORS.moverGlow[3], COLORS.moverGlow[4])
        moverGlow:Show()
    else
        targetFill:SetVertexColor(COLORS.targetIdle[1], COLORS.targetIdle[2], COLORS.targetIdle[3],
            COLORS.targetIdle[4])
        moverArrow:SetVertexColor(COLORS.moverIdle[1], COLORS.moverIdle[2], COLORS.moverIdle[3], COLORS.moverIdle[4])
        moverGlow:SetVertexColor(COLORS.moverGlow[1], COLORS.moverGlow[2], COLORS.moverGlow[3], 0.30)
        moverGlow:Show()
    end
end

-- Main UI refresh. If text or visual state looks wrong, start here.
local function RefreshUI()
    if not frame then
        return
    end

    if state.displayText then
        itemButton.icon:SetTexture(GetLoadedIconTexture())
        itemButton.icon:Show()
        itemButton.placeholder:Hide()
        itemNameText:SetText(GetLoadedDisplayName())

        if state.targetType == "ITEM" then
            if state.bag ~= nil and state.slot ~= nil then
                itemMetaText:SetText(string.format("Bag %d, Slot %d", state.bag, state.slot))
            else
                itemMetaText:SetText(TEXT.unresolvedMeta)
            end
        elseif state.targetType == "CHEST" then
            itemMetaText:SetText(TEXT.worldChestMeta)
        else
            itemMetaText:SetText(TEXT.unresolvedMeta)
        end
    else
        itemButton.icon:SetTexture(nil)
        itemButton.icon:Hide()
        itemButton.placeholder:Show()
        itemNameText:SetText(TEXT.noItemName)
        itemMetaText:SetText(TEXT.noItemMeta)
    end

    if state.waiting then
        helpText:SetText("Waiting for the lock state from the server.")
    elseif IsLockedOut() then
        helpText:SetText(string.format("Mechanism jammed. Reset in %d sec.", GetLockoutRemaining()))
    elseif state.loaded then
        helpText:SetText("Press Set Tumbler while the needle is inside the target window.")
    elseif state.targetType == "ITEM" and state.displayText then
        helpText:SetText("Left-click the slot to read this item again,\nor drop a different locked item.")
    elseif state.targetType == "CHEST" and state.displayText then
        helpText:SetText("Left-click the slot to scan again,\nor use Nearby Chest to refresh the target.")
    else
        helpText:SetText("Drag a locked item into the slot\nor use Nearby Chest to start.")
    end

    if state.loaded and not state.waiting and not IsLockedOut() then
        catchButton:Enable()
    else
        catchButton:Disable()
    end

    if nearbyChestButton then
        if state.waiting or IsLockedOut() then
            nearbyChestButton:Disable()
        else
            nearbyChestButton:Enable()
        end
    end

    if state.displayText or state.loaded or state.waiting then
        clearButton:Enable()
    else
        clearButton:Disable()
    end

    if IsLockedOut() then
        itemButton:SetAlpha(0.75)
    else
        itemButton:SetAlpha(1.0)
    end

    UpdateLights()
    UpdateTrackVisuals()
    RefreshMinimapButton()
end

-- Open/close the main lockpicking window.
local function ToggleMainFrame()
    if not frame then
        return
    end

    if frame:IsShown() then
        frame:Hide()
    else
        frame:Show()
        RefreshUI()
    end
end

-- Clears the current target and cancels the server session if needed.
local function ClearLoadedItem()
    if state.displayText and (state.loaded or state.waiting) then
        SendBridgeCommand("cancel")
    end

    ResetRoundState(false)

    if resultText then
        resultText:SetText(TEXT.emptyResult)
    end

    if IsLockedOut() then
        SetStatus(string.format("Stand clear. Reset in %d sec.", GetLockoutRemaining()),
            COLORS.error[1], COLORS.error[2], COLORS.error[3])
    else
        SetStatus(TEXT.emptyStatus, COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
    end

    RefreshUI()
end

-- Ask the server to inspect/read the currently loaded target.
local function SendInspectForCurrentTarget()
    if IsLockedOut() then
        SetStatus(string.format("Stand clear. Reset in %d sec.", GetLockoutRemaining()),
            COLORS.error[1], COLORS.error[2], COLORS.error[3])
        RefreshUI()
        return
    end

    if state.targetType == "CHEST" then
        ResetRoundState(true)
        state.waiting = true
        resultText:SetText(TEXT.waitingResult)
        SetStatus(TEXT.waitingStatus, COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
        RefreshUI()

        SendBridgeCommand("inspectnearby")
        return
    end

    if state.bag == nil or state.slot == nil then
        SetStatus("Could not resolve that bag slot.", 1.0, 0.30, 0.30)
        return
    end

    ResetRoundState(true)
    state.waiting = true
    resultText:SetText(TEXT.waitingResult)
    SetStatus(TEXT.waitingStatus, COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
    RefreshUI()

    SendBridgeCommand(string.format("inspect %d %d", state.bag, state.slot))
end

-- Start a session for the nearest locked chest in the world.
local function LoadNearbyChest()
    if IsLockedOut() then
        SetStatus(string.format("Stand clear. Reset in %d sec.", GetLockoutRemaining()),
            COLORS.error[1], COLORS.error[2], COLORS.error[3])
        RefreshUI()
        return
    end

    ResetRoundState(false)
    state.targetType = "CHEST"
    state.displayText = "|cffffd100[Nearby Chest]|r"
    state.waiting = true

    resultText:SetText(TEXT.waitingResult)
    SetStatus("Scanning for a nearby locked chest.", COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
    RefreshUI()

    SendBridgeCommand("inspectnearby")
end

-- Called when the user drops a locked item onto the slot.
local function HandleCursorItemDrop()
    if IsLockedOut() then
        SetStatus(string.format("Stand clear. Reset in %d sec.", GetLockoutRemaining()),
            COLORS.error[1], COLORS.error[2], COLORS.error[3])
        ClearCursor()
        RefreshUI()
        return
    end

    local cursorType, itemID, itemLink = GetCursorInfo()
    if cursorType ~= "item" or (not itemLink and not itemID) then
        SetStatus("Pick up a locked item first.", 1.0, 0.30, 0.30)
        return
    end

    local bag, slot = state.pendingBag, state.pendingSlot
    if bag == nil or slot == nil then
        bag, slot = FindBagSlotForItemLink(itemLink, itemID)
    end

    if bag == nil or slot == nil then
        SetStatus("That item was not found in your bags.", 1.0, 0.30, 0.30)
        return
    end

    state.targetType = "ITEM"
    state.displayText = itemLink
    state.itemLink = itemLink
    state.itemID = itemID
    state.bag = bag
    state.slot = slot
    state.pendingBag = nil
    state.pendingSlot = nil

    ClearCursor()
    SendInspectForCurrentTarget()
end

-- Send the player timing input to the server.
local function SendCatchAttempt()
    if IsLockedOut() then
        SetStatus(string.format("Stand clear. Reset in %d sec.", GetLockoutRemaining()),
            COLORS.error[1], COLORS.error[2], COLORS.error[3])
        RefreshUI()
        return
    end

    if not state.loaded or state.waiting then
        return
    end

    state.waiting = true
    resultText:SetText("Setting tumbler...")
    RefreshUI()

    SendBridgeCommand(string.format("catch %d", GetCurrentSampleValue()))
end

-- --------------------------------------------------------------------
-- PROTOCOL PARSERS
-- These decode the messages emitted by the server-side script.
-- --------------------------------------------------------------------
-- Protocol: initial state after reading a lock target.
local function ParseReady(msg)
    local targetType, need, done, strikes, maxStrikes, center, halfWidth, displayText =
        string.match(msg, "^GGLOCK_READY%s+(%S+)%s+(%d+)%s+(%d+)%s+(%d+)%s+(%d+)%s+(%d+)%s+(%d+)%s+(.+)$")
    if not targetType then
        return false
    end

    state.targetType = targetType
    state.displayText = displayText
    state.loaded = true
    state.waiting = false
    state.catchesNeeded = tonumber(need) or 3
    state.catchesDone = tonumber(done) or 0
    state.strikes = tonumber(strikes) or 0
    state.maxStrikes = tonumber(maxStrikes) or 3
    state.targetCenter = tonumber(center) or 500
    state.targetHalfWidth = tonumber(halfWidth) or DEFAULT_TARGET_HALF_WIDTH
    state.moverSpeed = 300

    if state.targetType == "ITEM" then
        state.itemLink = displayText
    else
        state.itemLink = nil
        state.itemID = nil
        state.bag = nil
        state.slot = nil
    end

    resultText:SetText("Line the needle inside the target window.")
    SetStatus("Press Set Tumbler when the gold needle is centered in the green target.",
        COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
    RefreshUI()
    return true
end

-- Protocol: ongoing tumbler results after each timing attempt.
local function ParseUpdate(msg)
    local targetType, need, done, strikes, maxStrikes, center, halfWidth, resultToken, displayText =
        string.match(msg, "^GGLOCK_UPDATE%s+(%S+)%s+(%d+)%s+(%d+)%s+(%d+)%s+(%d+)%s+(%d+)%s+(%d+)%s+(%S+)%s+(.+)$")
    if not targetType then
        return false
    end

    state.targetType = targetType
    state.displayText = displayText
    state.loaded = true
    state.waiting = false
    state.catchesNeeded = tonumber(need) or 3
    state.catchesDone = tonumber(done) or 0
    state.strikes = tonumber(strikes) or 0
    state.maxStrikes = tonumber(maxStrikes) or 3
    state.targetCenter = tonumber(center) or 500
    state.targetHalfWidth = tonumber(halfWidth) or DEFAULT_TARGET_HALF_WIDTH
    state.moverSpeed = math_min(470, 300 + (state.catchesDone * 38) + (state.strikes * 18))

    if state.targetType == "ITEM" then
        state.itemLink = displayText
    else
        state.itemLink = nil
        state.itemID = nil
        state.bag = nil
        state.slot = nil
    end

    if resultToken == "SNAG" then
        resultText:SetText("Tumbler set.")
        SetStatus("Good. Move to the next tumbler.", COLORS.success[1], COLORS.success[2], COLORS.success[3])
    elseif resultToken == "MISS" then
        resultText:SetText("Miss.")
        SetStatus("Outside the target window.", 1.0, 0.45, 0.35)
    elseif resultToken == "GLANCE" then
        resultText:SetText("Glancing miss.")
        SetStatus("Close, but still outside the target window.", 1.0, 0.60, 0.35)
    else
        resultText:SetText("Keep going.")
        SetStatus("Follow the needle.", COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
    end

    RefreshUI()
    return true
end

-- Protocol: lock successfully opened.
local function ParseSuccess(msg)
    local targetType, displayText = string.match(msg, "^GGLOCK_SUCCESS%s+(%S+)%s+(.+)$")
    if not targetType then
        return false
    end

    state.targetType = targetType
    state.displayText = displayText
    ResetRoundState(false)
    state.lockoutEnd = 0
    resultText:SetText("Unlocked.")
    SetStatus("Lock opened.", COLORS.success[1], COLORS.success[2], COLORS.success[3])
    RefreshUI()
    return true
end

-- Protocol: jam/cooldown state.
local function ParseCooldown(msg)
    local seconds = tonumber(string.match(msg, "^GGLOCK_COOLDOWN%s+(%d+)$"))
    if not seconds then
        return false
    end

    ResetRoundState(true)
    state.lockoutEnd = GetTime() + seconds
    resultText:SetText("Mechanism jammed.")
    SetStatus(string.format("Stand clear. Reset in %d sec.", seconds), COLORS.error[1], COLORS.error[2],
        COLORS.error[3])
    RefreshUI()
    return true
end

-- Protocol: server-side error text.
local function ParseError(msg)
    local reason = string.match(msg, "^GGLOCK_ERROR%s+(.+)$")
    if not reason then
        return false
    end

    if reason == "Lock session cleared." then
        return true
    end

    state.loaded = false
    state.waiting = false
    state.catchesDone = 0
    state.strikes = 0

    resultText:SetText(reason)
    SetStatus(reason, 1.0, 0.30, 0.30)
    RefreshUI()
    return true
end

-- Entry point for system/whisper messages that belong to this addon.
local function HandleProtocolMessage(msg)
    if type(msg) ~= "string" then
        return false
    end

    if not string.find(msg, "^" .. PROTOCOL_PREFIX) then
        return false
    end

    if ParseReady(msg) then
        return true
    end
    if ParseUpdate(msg) then
        return true
    end
    if ParseSuccess(msg) then
        return true
    end
    if ParseCooldown(msg) then
        return true
    end
    if ParseError(msg) then
        return true
    end

    return true
end

-- Filters protocol messages out of the visible chat log.
local function ChatFilter(self, event, msg)
    if HandleProtocolMessage(msg) then
        return true
    end
    return false
end

-- --------------------------------------------------------------------
-- UI BUILD HELPERS
-- Small constructors used by CreateMainFrame().
-- --------------------------------------------------------------------
-- --------------------------------------------------------------------
-- UI BUILD HELPERS
-- Small constructors used by CreateMainFrame().
-- --------------------------------------------------------------------
-- Tooltip for the main item slot.
local function ShowTooltipForLoadedItem(self)
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")

    if state.targetType == "ITEM" and state.itemLink then
        GameTooltip:SetHyperlink(state.itemLink)
        GameTooltip:AddLine(" ")
        GameTooltip:AddLine(TEXT.tooltipLoadedLeft, 0.82, 0.92, 0.82, true)
        GameTooltip:AddLine(TEXT.tooltipLoadedRight, 0.82, 0.92, 0.82, true)
        if IsLockedOut() then
            GameTooltip:AddLine(" ")
            GameTooltip:AddLine(string.format("Mechanism reset in %d sec.", GetLockoutRemaining()),
                COLORS.error[1], COLORS.error[2], COLORS.error[3], true)
        end
    elseif state.displayText then
        GameTooltip:AddLine(TEXT.tooltipTitle, COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
        GameTooltip:AddLine(GetLoadedDisplayName(), 1.0, 1.0, 1.0, true)
        GameTooltip:AddLine(" ")
        GameTooltip:AddLine(TEXT.tooltipLoadedLeft, 0.82, 0.92, 0.82, true)
        GameTooltip:AddLine(TEXT.tooltipLoadedRight, 0.82, 0.92, 0.82, true)
        if IsLockedOut() then
            GameTooltip:AddLine(" ")
            GameTooltip:AddLine(string.format("Mechanism reset in %d sec.", GetLockoutRemaining()),
                COLORS.error[1], COLORS.error[2], COLORS.error[3], true)
        end
    else
        GameTooltip:AddLine(TEXT.tooltipTitle, COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
        GameTooltip:AddLine(TEXT.tooltipEmpty, 0.82, 0.92, 0.82, true)
    end

    GameTooltip:Show()
end

-- Native Wrath action button helper.
local function CreateActionButton(parent, width, height, text)
    local button = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
    button:SetWidth(width)
    button:SetHeight(height)
    button:SetText(text or "")
    return button
end

-- Builds a labeled row of indicator lights used for tumblers and strikes.
local function CreateLightRow(parent, titleText, x, y, onTexture, offTexture)
    local label = parent:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    label:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y)
    label:SetText(titleText)

    local holder = CreateFrame("Frame", nil, parent)
    holder:SetWidth((UI.lights.size * 3) + (UI.lights.spacing * 2))
    holder:SetHeight(UI.lights.size)
    holder:SetPoint("TOPLEFT", label, "BOTTOMLEFT", 0, UI.lights.rowOffsetY)

    local lights = {}
    local i

    for i = 1, 3 do
        local light = holder:CreateTexture(nil, "ARTWORK")
        light:SetWidth(UI.lights.size)
        light:SetHeight(UI.lights.size)

        if i == 1 then
            light:SetPoint("LEFT", holder, "LEFT", 0, 0)
        else
            light:SetPoint("LEFT", lights[i - 1], "RIGHT", UI.lights.spacing, 0)
        end

        light:SetTexture(offTexture)
        lights[i] = light
    end

    holder.onTexture = onTexture
    holder.offTexture = offTexture

    return lights
end

-- Round minimap launcher, also discoverable by minimap button docks.
local function CreateMinimapButton()
    if minimapButton then
        return
    end

    local parent = Minimap
    minimapButton = CreateFrame("Button", "GoblinGambitLockpickMinimapButton", parent)
    minimapButton:SetWidth(UI.minimap.width)
    minimapButton:SetHeight(UI.minimap.height)
    minimapButton:SetPoint("CENTER", parent, "CENTER", UI.minimap.x, UI.minimap.y)
    minimapButton:SetFrameStrata("MEDIUM")
    minimapButton:SetFrameLevel(parent:GetFrameLevel() + 8)
    minimapButton:EnableMouse(true)
    minimapButton:RegisterForClicks("LeftButtonUp", "RightButtonUp")

    minimapButton.bg = minimapButton:CreateTexture(nil, "BACKGROUND")
    minimapButton.bg:SetWidth(UI.minimap.iconSize)
    minimapButton.bg:SetHeight(UI.minimap.iconSize)
    minimapButton.bg:SetPoint("TOPLEFT", minimapButton, "TOPLEFT", 7, -5)
    minimapButton.bg:SetTexture(MEDIA.minimapBackground)

    minimapButton.icon = minimapButton:CreateTexture(nil, "ARTWORK")
    minimapButton.icon:SetAllPoints(minimapButton.bg)
    minimapButton.icon:SetTexture(MEDIA.minimapIcon)
    minimapButton.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)

    minimapButton.highlight = minimapButton:CreateTexture(nil, "HIGHLIGHT")
    minimapButton.highlight:SetAllPoints(minimapButton)
    minimapButton.highlight:SetTexture(MEDIA.minimapHighlight)
    minimapButton.highlight:SetBlendMode("ADD")

    minimapButton.border = minimapButton:CreateTexture(nil, "OVERLAY")
    minimapButton.border:SetWidth(54)
    minimapButton.border:SetHeight(54)
    minimapButton.border:SetPoint("TOPLEFT", minimapButton, "TOPLEFT", 0, 0)
    minimapButton.border:SetTexture(MEDIA.minimapBorder)

    minimapButton.cooldown = CreateFrame("Cooldown", nil, minimapButton, "CooldownFrameTemplate")
    minimapButton.cooldown:SetAllPoints(minimapButton.icon)

    minimapButton:SetScript("OnClick", function(self, button)
        if button == "RightButton" then
            ClearLoadedItem()
        else
            ToggleMainFrame()
        end
    end)

    minimapButton:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_LEFT")
        GameTooltip:AddLine(TEXT.tooltipTitle, COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
        GameTooltip:AddLine(TEXT.tooltipMinimapLeft, 0.82, 0.92, 0.82, true)
        GameTooltip:AddLine(TEXT.tooltipMinimapRight, 0.82, 0.92, 0.82, true)
        if IsLockedOut() then
            GameTooltip:AddLine(" ")
            GameTooltip:AddLine(string.format("Mechanism reset in %d sec.", GetLockoutRemaining()),
                COLORS.error[1], COLORS.error[2], COLORS.error[3], true)
        end
        GameTooltip:Show()
    end)

    minimapButton:SetScript("OnLeave", function()
        GameTooltip:Hide()
    end)

    RefreshMinimapButton()
end

-- Build the main addon window and all child widgets.
local function CreateMainFrame()
    if frame then
        return
    end

    -- Main draggable window shell.
    frame = CreateFrame("Frame", "GoblinGambitLockpickFrame", UIParent)
    frame:SetWidth(UI.frame.width)
    frame:SetHeight(UI.frame.height)
    frame:SetPoint(UI.frame.point, UIParent, UI.frame.point, UI.frame.x, UI.frame.y)
    frame:SetFrameStrata("DIALOG")
    frame:SetToplevel(true)
    frame:EnableMouse(true)
    frame:SetMovable(true)
    frame:RegisterForDrag("LeftButton")
    frame:SetClampedToScreen(true)
    frame:SetScript("OnDragStart", function(self) self:StartMoving() end)
    frame:SetScript("OnDragStop", function(self) self:StopMovingOrSizing() end)
    frame:Hide()

    if UISpecialFrames then
        table.insert(UISpecialFrames, "GoblinGambitLockpickFrame")
    end

    -- Full-frame custom backdrop art. The generated image should already
    -- include the decorative outer border, so the main frame no longer uses
    -- the stock tooltip/dialog backdrop helper here.
    frame.bg = frame:CreateTexture(nil, "BACKGROUND")
    frame.bg:SetAllPoints(frame)
    frame.bg:SetTexture(MEDIA.mainFrameArt)
    frame.bg:SetTexCoord(0, 1, 0, 1)
    -- Visible dialog-style header for the title area.
    frame.header = frame:CreateTexture(nil, "ARTWORK")
    frame.header:SetTexture(MEDIA.dialogHeader)
    frame.header:SetWidth(UI.header.width)
    frame.header:SetHeight(UI.header.height)
    frame.header:SetPoint("TOP", frame, "TOP", 0, UI.header.y)

    frame.title = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    frame.title:SetPoint("TOP", frame.header, "TOP", 0, UI.header.titleY)
    frame.title:SetText(TEXT.title)

    frame.subTitle = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    frame.subTitle:SetPoint("TOP", frame.header, "TOP", 0, UI.header.subtitleY)
    frame.subTitle:SetText(TEXT.subtitle)

    local closeButton = CreateFrame("Button", nil, frame, "UIPanelCloseButton")
    closeButton:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -5, -5)

    -- Three main content boxes: loaded item, game state, and actions.
    local leftPanel = CreateInsetPanel(
        frame,
        UI.leftPanel.width,
        UI.leftPanel.height,
        UI.leftPanel.x,
        UI.leftPanel.y,
        COLORS.leftPanelBG
    )
    local rightPanel = CreateInsetPanel(
        frame,
        UI.rightPanel.width,
        UI.rightPanel.height,
        UI.rightPanel.x,
        UI.rightPanel.y,
        COLORS.rightPanelBG
    )
    local bottomPanel = CreateInsetPanel(
        frame,
        UI.bottomPanel.width,
        UI.bottomPanel.height,
        UI.bottomPanel.x,
        UI.bottomPanel.y,
        COLORS.bottomPanelBG
    )

    -- LEFT PANEL: item slot + instructional text.
    local itemPanelLabel = leftPanel:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    itemPanelLabel:SetPoint("TOPLEFT", leftPanel, "TOPLEFT", UI.text.panelPadding, -UI.text.panelPadding)
    itemPanelLabel:SetText(TEXT.loadedPanelTitle)

    itemButton = CreateFrame("Button", nil, leftPanel)
    itemButton:SetWidth(UI.itemSlot.size)
    itemButton:SetHeight(UI.itemSlot.size)
    itemButton:SetPoint("TOPLEFT", leftPanel, "TOPLEFT", UI.itemSlot.x, UI.itemSlot.y)
    itemButton:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    itemButton:RegisterForDrag("LeftButton")
    itemButton:SetScript("OnReceiveDrag", HandleCursorItemDrop)
    itemButton:SetScript("OnMouseUp", function(self, button)
        if CursorHasItem() then
            HandleCursorItemDrop()
        elseif button == "RightButton" then
            ClearLoadedItem()
        elseif button == "LeftButton" and state.displayText and not state.waiting then
            SendInspectForCurrentTarget()
        end
    end)
    itemButton:SetScript("OnEnter", ShowTooltipForLoadedItem)
    itemButton:SetScript("OnLeave", function() GameTooltip:Hide() end)

    itemButton.bg = itemButton:CreateTexture(nil, "BACKGROUND")
    itemButton.bg:SetAllPoints(itemButton)
    itemButton.bg:SetTexture(MEDIA.quickslot)
    itemButton.bg:SetVertexColor(0.90, 0.90, 0.90, 1.0)

    itemButton.icon = itemButton:CreateTexture(nil, "ARTWORK")
    itemButton.icon:SetPoint("TOPLEFT", UI.itemSlot.iconInset, -UI.itemSlot.iconInset)
    itemButton.icon:SetPoint("BOTTOMRIGHT", -UI.itemSlot.iconInset, UI.itemSlot.iconInset)
    itemButton.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)

    itemButton.border = itemButton:CreateTexture(nil, "OVERLAY")
    itemButton.border:SetAllPoints(itemButton)
    itemButton.border:SetTexture(MEDIA.quickslotBorder)

    itemButton.highlight = itemButton:CreateTexture(nil, "HIGHLIGHT")
    itemButton.highlight:SetAllPoints(itemButton)
    itemButton.highlight:SetTexture(MEDIA.buttonHighlight)
    itemButton.highlight:SetBlendMode("ADD")

    itemButton.placeholder = itemButton:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    itemButton.placeholder:SetPoint("CENTER", itemButton, "CENTER", 0, 0)
    itemButton.placeholder:SetText(TEXT.placeholder)

    itemNameText = leftPanel:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    itemNameText:SetPoint("TOPLEFT", itemButton, "BOTTOMLEFT", 0, UI.text.itemNameOffsetY)
    itemNameText:SetPoint("RIGHT", leftPanel, "RIGHT", -UI.text.panelPadding, 0)
    itemNameText:SetJustifyH("LEFT")
    itemNameText:SetJustifyV("TOP")
    itemNameText:SetText(TEXT.noItemName)

    itemMetaText = leftPanel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    itemMetaText:SetPoint("TOPLEFT", itemNameText, "BOTTOMLEFT", 0, UI.text.itemMetaOffsetY)
    itemMetaText:SetPoint("RIGHT", leftPanel, "RIGHT", -UI.text.panelPadding, 0)
    itemMetaText:SetJustifyH("LEFT")
    itemMetaText:SetText(TEXT.noItemMeta)

    local howToLabel = leftPanel:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    howToLabel:SetPoint("TOPLEFT", itemMetaText, "BOTTOMLEFT", 0, UI.text.howToOffsetY)
    howToLabel:SetText(TEXT.howToTitle)

    helpText = leftPanel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    helpText:SetPoint("TOPLEFT", howToLabel, "BOTTOMLEFT", 0, UI.text.helpOffsetY)
    helpText:SetPoint("BOTTOMRIGHT", leftPanel, "BOTTOMRIGHT", -UI.text.panelPadding, UI.text.helpBottomPadding)
    helpText:SetJustifyH("LEFT")
    helpText:SetJustifyV("TOP")
    helpText:SetText(TEXT.howToBody)

    -- RIGHT PANEL: result text, status line, indicator lights, and timing track.
    resultText = rightPanel:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    resultText:SetPoint("TOPLEFT", rightPanel, "TOPLEFT", UI.text.panelPadding, UI.text.resultTop)
    resultText:SetPoint("RIGHT", rightPanel, "RIGHT", -UI.text.panelPadding, 0)
    resultText:SetJustifyH("LEFT")
    resultText:SetText(TEXT.emptyResult)

    statusText = rightPanel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    statusText:SetPoint("TOPLEFT", resultText, "BOTTOMLEFT", 0, UI.text.statusOffsetY)
    statusText:SetPoint("RIGHT", rightPanel, "RIGHT", -UI.text.panelPadding, 0)
    statusText:SetJustifyH("LEFT")
    statusText:SetText(TEXT.emptyStatus)
    statusText:SetTextColor(COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])

    -- Tumblers/strikes use themed lamp rows instead of status bars.
    progressLights = CreateLightRow(rightPanel, "Tumblers", UI.lights.x, UI.lights.tumblersY,
        MEDIA.lampGreenOn, MEDIA.lampGreenOff)
    strikeLights = CreateLightRow(rightPanel, "Strikes", UI.lights.x, UI.lights.strikesY,
        MEDIA.lampRedOn, MEDIA.lampRedOff)

    -- Timing track panel. This is the part you will most likely reskin later.
    local trackPanel = CreateFrame("Frame", nil, rightPanel)
    trackPanel:SetWidth(UI.trackPanel.width)
    trackPanel:SetHeight(UI.trackPanel.height)
    trackPanel:SetPoint("TOPLEFT", rightPanel, "TOPLEFT", UI.trackPanel.x, UI.trackPanel.y)
    CreateBackdrop(trackPanel, 0.025, 0.025, 0.025, 0.96)

    local trackLabel = trackPanel:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    trackLabel:SetPoint("TOPLEFT", trackPanel, "TOPLEFT", UI.trackPanel.labelX, UI.trackPanel.labelY)
    trackLabel:SetText(TEXT.trackTitle)

    track = CreateFrame("Frame", nil, trackPanel)
    track:SetWidth(TRACK_WIDTH)
    track:SetHeight(TRACK_HEIGHT)
    track:SetPoint("TOPLEFT", trackPanel, "TOPLEFT", UI.track.x, UI.track.y)
    CreateBackdrop(track, 0.02, 0.02, 0.02, 0.98)

    track.bg = track:CreateTexture(nil, "BACKGROUND")
    track.bg:SetAllPoints(track)
    track.bg:SetTexture(MEDIA.trackPlate)
    track.bg:SetVertexColor(COLORS.trackBG[1], COLORS.trackBG[2], COLORS.trackBG[3], COLORS.trackBG[4])

    track.shade = track:CreateTexture(nil, "ARTWORK")
    track.shade:SetAllPoints(track)
    track.shade:SetTexture(MEDIA.trackGroove)
    track.shade:SetVertexColor(COLORS.trackShade[1], COLORS.trackShade[2], COLORS.trackShade[3], COLORS.trackShade[4])

    targetFrame = CreateFrame("Frame", nil, track)
    targetFrame:SetWidth(80)
    targetFrame:SetHeight(TRACK_HEIGHT - UI.track.targetHeightInset)

    targetFill = targetFrame:CreateTexture(nil, "ARTWORK")
    targetFill:SetTexture(MEDIA.targetWindow)

    targetCenterLine = track:CreateTexture(nil, "OVERLAY")
    targetCenterLine:SetTexture(MEDIA.solid)
    targetCenterLine:SetWidth(1)
    targetCenterLine:SetVertexColor(COLORS.targetCenterLine[1], COLORS.targetCenterLine[2],
        COLORS.targetCenterLine[3], COLORS.targetCenterLine[4])

    mover = CreateFrame("Frame", nil, track)
    mover:SetWidth(UI.track.arrowWidth)
    mover:SetHeight(UI.track.arrowHeight)

    moverGlow = mover:CreateTexture(nil, "BACKGROUND")
    moverGlow:SetTexture(MEDIA.needleGlow)
    moverGlow:SetWidth(UI.track.arrowGlowWidth)
    moverGlow:SetHeight(UI.track.arrowGlowHeight)
    moverGlow:SetPoint("CENTER", mover, "CENTER", 0, 0)
    moverGlow:SetBlendMode("ADD")

    moverArrow = mover:CreateTexture(nil, "OVERLAY")
    moverArrow:SetTexture(MEDIA.needleArrow)
    moverArrow:SetAllPoints(mover)

    local trackHint = trackPanel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    trackHint:SetPoint("TOPLEFT", track, "BOTTOMLEFT", UI.trackPanel.hintX, UI.trackPanel.hintY)
    trackHint:SetPoint("RIGHT", trackPanel, "RIGHT", -8, 0)
    trackHint:SetJustifyH("LEFT")
    trackHint:SetJustifyV("TOP")
    trackHint:SetText(TEXT.trackHint)


    -- BOTTOM PANEL: primary actions.
    catchButton = CreateActionButton(bottomPanel, UI.actionButtons.width, UI.actionButtons.height,
        TEXT.setTumblerButton)
    catchButton:SetPoint("RIGHT", bottomPanel, "RIGHT", -UI.actionButtons.rightPadding, 0)
    catchButton:SetScript("OnClick", SendCatchAttempt)

    clearButton = CreateActionButton(bottomPanel, UI.actionButtons.width, UI.actionButtons.height, TEXT.clearButton)
    clearButton:SetPoint("RIGHT", catchButton, "LEFT", -UI.actionButtons.spacing, 0)
    clearButton:SetScript("OnClick", ClearLoadedItem)

    nearbyChestButton = CreateActionButton(bottomPanel, UI.actionButtons.width, UI.actionButtons.height,
        TEXT.nearbyChestButton)
    nearbyChestButton:SetPoint("RIGHT", clearButton, "LEFT", -UI.actionButtons.spacing, 0)
    nearbyChestButton:SetScript("OnClick", LoadNearbyChest)

    local bottomHint = bottomPanel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    bottomHint:SetPoint("LEFT", bottomPanel, "LEFT", UI.text.bottomHintLeft, 0)
    bottomHint:SetPoint("RIGHT", nearbyChestButton, "LEFT", UI.text.bottomHintRightGap, 0)
    bottomHint:SetJustifyH("LEFT")
    bottomHint:SetText(TEXT.bottomHint)

    -- The needle motion is intentionally lightweight: a single OnUpdate for the open frame.
    frame:SetScript("OnUpdate", function(self, elapsed)
        if not self:IsShown() then
            return
        end

        local speedScale = 1.0 + ((state.catchesDone or 0) * 0.06)
        state.sampleX = (state.sampleX or TRACK_PLAY_MIN_X) +
            ((state.moverSpeed or 300) * state.moverDir * speedScale * elapsed)

        if state.sampleX >= TRACK_PLAY_MAX_X then
            state.sampleX = TRACK_PLAY_MAX_X
            state.moverDir = -1
        elseif state.sampleX <= TRACK_PLAY_MIN_X then
            state.sampleX = TRACK_PLAY_MIN_X
            state.moverDir = 1
        end

        if IsLockedOut() then
            local text = string.format("Stand clear. Reset in %d sec.", GetLockoutRemaining())
            if state.lastCooldownText ~= text then
                state.lastCooldownText = text
                SetStatus(text, COLORS.error[1], COLORS.error[2], COLORS.error[3])
            end
        else
            if state.lastCooldownText then
                state.lastCooldownText = nil
                SetStatus("", COLORS.accent[1], COLORS.accent[2], COLORS.accent[3])
            end
        end

        RefreshUI()
    end)

    RefreshUI()
end

-- Slash commands for quick access.
SLASH_GOBLINGAMBITLOCKPICK1 = "/gglock"
SLASH_GOBLINGAMBITLOCKPICK2 = "/goblinlock"
SlashCmdList["GOBLINGAMBITLOCKPICK"] = function(msg)
    local normalized = string.lower(strtrim(msg or ""))
    if normalized == "chest" or normalized == "nearby" then
        if not frame or not frame:IsShown() then
            ToggleMainFrame()
        end
        LoadNearbyChest()
        return
    end

    ToggleMainFrame()
end

-- Bootstrap at login and hook the small helpers we need.
local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("PLAYER_LOGIN")
eventFrame:SetScript("OnEvent", function(self, event)
    if event == "PLAYER_LOGIN" then
        CreateMainFrame()
        CreateMinimapButton()

        ChatFrame_AddMessageEventFilter("CHAT_MSG_SYSTEM", ChatFilter)
        ChatFrame_AddMessageEventFilter("CHAT_MSG_WHISPER", ChatFilter)
        ChatFrame_AddMessageEventFilter("CHAT_MSG_WHISPER_INFORM", ChatFilter)

        hooksecurefunc("PickupContainerItem", function(bag, slot)
            state.pendingBag = bag
            state.pendingSlot = slot
        end)

        Print("Loaded. Use /gglock, /gglock chest, or the minimap key button.")
        RefreshUI()
    end
end)
