-- Dinkle Minimap Dock
-- A compact, movable launcher drawer for WotLK minimap add-on buttons.

local ADDON_NAME = "DinkleMinimapDock"
local DISPLAY_NAME = "Dinkle Minimap Dock"

local WHITE8X8 = "Interface\\Buttons\\WHITE8X8"
local MAX_COLUMNS = 4
local CELL_SIZE = 44
local PADDING = 6
local PANEL_GAP = 6
local SCAN_INTERVAL = 1.5

local DEFAULTS = {
    point = "TOPRIGHT",
    relativePoint = "TOPRIGHT",
    x = -24,
    y = -220,
    open = false,
}

local BLIZZARD_BUTTONS = {
    GameTimeFrame = true,
    TimeManagerClockButton = true,
    MiniMapWorldMapButton = true,
    MiniMapTracking = true,
    MiniMapTrackingButton = true,
    MiniMapTrackingButtonBorder = true,
    MiniMapMailFrame = true,
    MiniMapMailBorder = true,
    MiniMapBattlefieldFrame = true,
    MiniMapBattlefieldBorder = true,
    MiniMapLFGFrame = true,
    MiniMapVoiceChatFrame = true,
    MiniMapMeetingStoneFrame = true,
    MiniMapInstanceDifficulty = true,
    GuildInstanceDifficulty = true,
    MinimapZoomIn = true,
    MinimapZoomOut = true,
    MinimapBackdrop = true,
    MinimapBorder = true,
    MinimapNorthTag = true,
    MinimapZoneTextButton = true,
    MinimapToggleButton = true,
    DinkleMinimapDockFrame = true,
    DinkleMinimapDockToggle = true,
    DinkleMinimapDockPanel = true,
}

local KNOWN_LAUNCHERS = {
    azercore_ops_minimapbutton = true,
    npcbotcreatorminimapbutton = true,
    netherbotminimapbutton = true,
    atlasloot_dynamicmoblootminimapbutton = true,
    atlaslootminimapbuttonframe = true,
}

local WORLD_MARKER_WORDS = {
    "gathermate",
    "handynotes",
    "routes",
    "tomtom",
    "vignette",
    "worldmap",
    "minimapicon",
    "minimappin",
    "mapnote",
    "mapnotes",
    "resource",
    "herb",
    "mining",
    "vein",
    "treasure",
    "fishing",
    "pin",
    "node",
    "blip",
}

local dock
local toggle
local panel
local emptyText
local db
local initialized
local pendingScan
local scanElapsed = SCAN_INTERVAL

local trackedButtons = {}
local trackedLookup = {}
local hookedButtons = setmetatable({}, { __mode = "k" })

local function Print(message)
    DEFAULT_CHAT_FRAME:AddMessage("|cff4db9ff" .. DISPLAY_NAME .. ":|r " .. message)
end

local function CopyDefaults(target, defaults)
    for key, value in pairs(defaults) do
        if target[key] == nil then
            target[key] = value
        end
    end
end

local function SetBackdrop(frame, red, green, blue, alpha)
    frame:SetBackdrop({
        bgFile = WHITE8X8,
        edgeFile = WHITE8X8,
        tile = false,
        edgeSize = 1,
    })
    frame:SetBackdropColor(red, green, blue, alpha)
    frame:SetBackdropBorderColor(0.29, 0.55, 0.78, 0.95)
end

local function ApplySavedPosition()
    dock:ClearAllPoints()
    dock:SetPoint(db.point, UIParent, db.relativePoint, db.x, db.y)
end

local function SavePosition()
    local point, _, relativePoint, x, y = dock:GetPoint(1)
    db.point = point or DEFAULTS.point
    db.relativePoint = relativePoint or DEFAULTS.relativePoint
    db.x = x or DEFAULTS.x
    db.y = y or DEFAULTS.y
end

local function IsWorldMarker(name, isLauncher)
    if isLauncher then
        return false
    end

    for _, word in ipairs(WORLD_MARKER_WORDS) do
        if string.find(name, word, 1, true) then
            return true
        end
    end

    return false
end

local function IsQuestieMapMarker(button, name)
    -- Questie's pooled map pins are clickable buttons, just like addon launchers.
    if string.find(name, "^questieframe%d")
        or button.frameId and (button.BaseOnShow or button.miniMapIcon ~= nil) then
        return true
    end

    local pins = QuestieCompat and QuestieCompat.HBDPins
    return pins and (pins.activeMinimapPins and pins.activeMinimapPins[button]
        or pins.worldmapPins and pins.worldmapPins[button]) and true or false
end

local function IsLauncherButton(button)
    if not button or button == toggle or button == panel then
        return false
    end

    local objectType = button:GetObjectType()
    if objectType ~= "Button" and objectType ~= "CheckButton" then
        return false
    end

    if button.IsProtected and button:IsProtected() then
        return false
    end

    local name = button:GetName()
    if name and BLIZZARD_BUTTONS[name] then
        return false
    end

    name = string.lower(name or "")
    if IsQuestieMapMarker(button, name) then
        return false
    end

    local parent = button:GetParent()
    local isDirectMinimapChild = parent == Minimap or parent == MinimapCluster
    local isKnownLauncher = KNOWN_LAUNCHERS[name]
        or string.find(name, "^libdbicon10_") ~= nil
        or string.find(name, "minimap", 1, true) ~= nil
            and (string.find(name, "button", 1, true) ~= nil
                or string.find(name, "icon", 1, true) ~= nil
                or string.find(name, "launcher", 1, true) ~= nil
                or string.find(name, "broker", 1, true) ~= nil)
        or string.find(name, "broker", 1, true) ~= nil

    if IsWorldMarker(name, isKnownLauncher) then
        return false
    end

    if isKnownLauncher then
        return true
    end

    if not isDirectMinimapChild then
        return false
    end

    return button:GetScript("OnClick") ~= nil or button:IsMovable()
end

local function QueueScan()
    pendingScan = 0.25
end

local function TrackButton(button)
    if trackedLookup[button] or not IsLauncherButton(button) then
        return
    end

    local original = {
        parent = button:GetParent(),
        strata = button:GetFrameStrata(),
        level = button:GetFrameLevel(),
        points = {},
    }
    for index = 1, button:GetNumPoints() do
        original.points[index] = { button:GetPoint(index) }
    end
    trackedLookup[button] = original
    trackedButtons[#trackedButtons + 1] = button

    if not hookedButtons[button] then
        button:HookScript("OnShow", QueueScan)
        button:HookScript("OnHide", QueueScan)
        hookedButtons[button] = true
    end
end

local function SortByName(left, right)
    return string.lower(left:GetName() or "") < string.lower(right:GetName() or "")
end

local function GetVisibleTrackedButtons()
    local visible = {}

    -- Recheck pooled frames in case Questie initialized a pin after our first scan.
    for index = #trackedButtons, 1, -1 do
        local button = trackedButtons[index]
        if IsQuestieMapMarker(button, string.lower(button:GetName() or "")) then
            local original = trackedLookup[button]
            if button:GetParent() == panel then
                button:SetParent(original.parent)
                button:ClearAllPoints()
                for _, point in ipairs(original.points) do
                    button:SetPoint(unpack(point))
                end
                button:SetFrameStrata(original.strata)
                button:SetFrameLevel(original.level)
            end
            trackedLookup[button] = nil
            table.remove(trackedButtons, index)
        end
    end

    for _, button in ipairs(trackedButtons) do
        if button and button:IsShown() then
            visible[#visible + 1] = button
        end
    end

    table.sort(visible, SortByName)
    return visible
end

local function AnchorPanel(width, height)
    panel:SetWidth(width)
    panel:SetHeight(height)

    local screenLeft = UIParent:GetLeft() or 0
    local screenRight = UIParent:GetRight() or UIParent:GetWidth()
    local screenTop = UIParent:GetTop() or UIParent:GetHeight()
    local screenBottom = UIParent:GetBottom() or 0
    local dockLeft = dock:GetLeft()
    local dockRight = dock:GetRight()
    local dockTop = dock:GetTop()
    local dockBottom = dock:GetBottom()

    local openLeft = false
    local openUp = false

    if dockLeft and dockRight and screenRight then
        local roomLeft = dockLeft - screenLeft
        local roomRight = screenRight - dockRight
        openLeft = roomRight < width + PANEL_GAP and roomLeft >= roomRight
    end

    if dockTop and dockBottom and screenTop then
        local roomAbove = screenTop - dockTop
        local roomBelow = dockBottom - screenBottom
        openUp = roomBelow < height + PANEL_GAP and roomAbove >= roomBelow
    end

    panel:ClearAllPoints()
    if openUp and openLeft then
        panel:SetPoint("BOTTOMRIGHT", dock, "TOPRIGHT", 0, PANEL_GAP)
    elseif openUp then
        panel:SetPoint("BOTTOMLEFT", dock, "TOPLEFT", 0, PANEL_GAP)
    elseif openLeft then
        panel:SetPoint("TOPRIGHT", dock, "BOTTOMRIGHT", 0, -PANEL_GAP)
    else
        panel:SetPoint("TOPLEFT", dock, "BOTTOMLEFT", 0, -PANEL_GAP)
    end
end

local function LayoutButtons()
    if not initialized then
        return
    end

    local buttons = GetVisibleTrackedButtons()
    local count = #buttons

    if count == 0 then
        AnchorPanel(164, 32)
        emptyText:Show()
        return
    end

    local columns = math.min(MAX_COLUMNS, count)
    local rows = math.ceil(count / columns)
    local width = PADDING * 2 + columns * CELL_SIZE
    local height = PADDING * 2 + rows * CELL_SIZE

    AnchorPanel(width, height)
    emptyText:Hide()

    for index, button in ipairs(buttons) do
        local column = (index - 1) % columns
        local row = math.floor((index - 1) / columns)

        if button:GetParent() ~= panel then
            button:SetParent(panel)
        end

        button:ClearAllPoints()
        button:SetPoint(
            "CENTER",
            panel,
            "TOPLEFT",
            PADDING + column * CELL_SIZE + CELL_SIZE / 2,
            -(PADDING + row * CELL_SIZE + CELL_SIZE / 2)
        )
        button:SetFrameStrata("DIALOG")
        button:SetFrameLevel(panel:GetFrameLevel() + 2)
    end
end

local function ScanContainer(container)
    if not container then
        return
    end

    local children = { container:GetChildren() }
    for _, child in ipairs(children) do
        TrackButton(child)
    end
end

local function ScanLibDBIcon()
    if not LibStub then
        return
    end

    local libDBIcon = LibStub("LibDBIcon-1.0", true)
    if not libDBIcon or not libDBIcon.objects then
        return
    end

    for _, button in pairs(libDBIcon.objects) do
        TrackButton(button)
    end
end

local function ScanButtons()
    if not initialized then
        return
    end

    ScanContainer(Minimap)
    ScanContainer(MinimapCluster)
    ScanLibDBIcon()
    LayoutButtons()
end

local function SetOpen(isOpen)
    db.open = isOpen and true or false

    if db.open then
        ScanButtons()
        panel:Show()
    else
        panel:Hide()
    end
end

local function ToggleDock()
    SetOpen(not db.open)
end

local function ShowTooltip()
    GameTooltip:SetOwner(toggle, "ANCHOR_LEFT")
    GameTooltip:SetText(DISPLAY_NAME, 0.30, 0.73, 1.00)
    GameTooltip:AddLine("Left-click: open or close", 0.9, 0.9, 0.9)
    GameTooltip:AddLine("Right-click: rescan add-on buttons", 0.9, 0.9, 0.9)
    GameTooltip:AddLine("Shift-drag: move the dock", 0.9, 0.9, 0.9)
    GameTooltip:Show()
end

local function CreateToggleVisual()
    for row = 0, 2 do
        for column = 0, 2 do
            local dot = toggle:CreateTexture(nil, "ARTWORK")
            dot:SetTexture(WHITE8X8)
            dot:SetWidth(3)
            dot:SetHeight(3)
            dot:SetPoint("TOPLEFT", 7 + column * 6, -7 - row * 6)
            dot:SetVertexColor(0.54, 0.80, 1.00, 1.00)
        end
    end
end

local function CreateDock()
    dock = CreateFrame("Frame", "DinkleMinimapDockFrame", UIParent)
    dock:SetWidth(28)
    dock:SetHeight(28)
    dock:SetFrameStrata("DIALOG")
    dock:SetToplevel(true)
    dock:SetClampedToScreen(true)
    dock:SetMovable(true)
    dock:EnableMouse(true)

    toggle = CreateFrame("Button", "DinkleMinimapDockToggle", dock)
    toggle:SetAllPoints(dock)
    toggle:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    toggle:RegisterForDrag("LeftButton")
    SetBackdrop(toggle, 0.035, 0.075, 0.13, 0.96)
    CreateToggleVisual()

    local highlight = toggle:CreateTexture(nil, "HIGHLIGHT")
    highlight:SetTexture(WHITE8X8)
    highlight:SetAllPoints(toggle)
    highlight:SetVertexColor(0.20, 0.55, 0.92, 0.24)

    panel = CreateFrame("Frame", "DinkleMinimapDockPanel", dock)
    panel:SetFrameStrata("DIALOG")
    panel:SetFrameLevel(dock:GetFrameLevel() + 1)
    panel:EnableMouse(true)
    SetBackdrop(panel, 0.025, 0.045, 0.08, 0.96)

    emptyText = panel:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    emptyText:SetPoint("CENTER", panel, "CENTER", 0, 0)
    emptyText:SetText("No add-on launchers found")
    emptyText:SetTextColor(0.68, 0.78, 0.90, 1.00)

    toggle:SetScript("OnEnter", ShowTooltip)
    toggle:SetScript("OnLeave", function()
        GameTooltip:Hide()
    end)
    toggle:SetScript("OnClick", function(self, mouseButton)
        if self.ignoreNextClick then
            self.ignoreNextClick = nil
            return
        end

        if mouseButton == "RightButton" then
            ScanButtons()
            Print("Rescanned minimap launchers.")
        else
            ToggleDock()
        end
    end)
    toggle:SetScript("OnDragStart", function()
        if IsShiftKeyDown() then
            dock.isDragging = true
            dock:StartMoving()
        end
    end)
    toggle:SetScript("OnDragStop", function(self)
        if dock.isDragging then
            dock:StopMovingOrSizing()
            dock.isDragging = nil
            self.ignoreNextClick = true
            SavePosition()
            LayoutButtons()
        end
    end)

    ApplySavedPosition()
    panel:Hide()
end

local function Initialize()
    if initialized then
        return
    end

    if type(DinkleMinimapDockDB) ~= "table" then
        DinkleMinimapDockDB = {}
    end

    db = DinkleMinimapDockDB
    CopyDefaults(db, DEFAULTS)

    if type(db.x) ~= "number" or type(db.y) ~= "number" then
        db.x = DEFAULTS.x
        db.y = DEFAULTS.y
    end

    CreateDock()
    initialized = true
    SetOpen(db.open)
    QueueScan()
end

SLASH_DINKLEMINIMAPDOCK1 = "/dinkledock"
SLASH_DINKLEMINIMAPDOCK2 = "/dmd"
SlashCmdList.DINKLEMINIMAPDOCK = function(message)
    if not initialized then
        return
    end

    local command = string.lower(string.match(message or "", "^(%S*)") or "")

    if command == "scan" then
        ScanButtons()
        Print("Rescanned minimap launchers.")
    elseif command == "reset" then
        db.point = DEFAULTS.point
        db.relativePoint = DEFAULTS.relativePoint
        db.x = DEFAULTS.x
        db.y = DEFAULTS.y
        ApplySavedPosition()
        LayoutButtons()
        Print("Position reset.")
    elseif command == "show" then
        SetOpen(true)
    elseif command == "hide" then
        SetOpen(false)
    elseif command == "help" then
        Print("/dinkledock - toggle the dock")
        Print("/dinkledock scan - find launchers now")
        Print("/dinkledock reset - restore the default position")
        Print("/dinkledock show or hide - control the drawer")
    else
        ToggleDock()
    end
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("ADDON_LOADED")
eventFrame:RegisterEvent("PLAYER_LOGIN")
eventFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
eventFrame:RegisterEvent("PLAYER_REGEN_ENABLED")
eventFrame:SetScript("OnEvent", function(_, event, argument)
    if event == "ADDON_LOADED" then
        if argument == ADDON_NAME then
            Initialize()
        elseif initialized then
            QueueScan()
        end
    elseif initialized then
        QueueScan()
    end
end)

eventFrame:SetScript("OnUpdate", function(_, elapsed)
    if not initialized then
        return
    end

    scanElapsed = scanElapsed + elapsed

    if pendingScan then
        pendingScan = pendingScan - elapsed
        if pendingScan <= 0 then
            pendingScan = nil
            ScanButtons()
            scanElapsed = 0
            return
        end
    end

    if scanElapsed >= SCAN_INTERVAL then
        scanElapsed = 0
        ScanButtons()
    end
end)
