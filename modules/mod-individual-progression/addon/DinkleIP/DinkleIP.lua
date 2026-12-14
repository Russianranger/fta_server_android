local ADDON_NAME = "DinkleIP"
local PREFIX = "DinkleIP"
local TITAN_DINKLEIP_ID = "DinkleIP"
local PAPERDOLL_LAUNCHER_DOCK_VERSION = 20260518
local DINKLEIP_ICON = "Interface\\AddOns\\DinkleIP\\Media\\LauncherIcon.tga"

local DIP = CreateFrame("Frame")
_G.DinkleIP = DIP

local LAYOUT = {
    width = 486,
    height = 548,
    scaleMin = 0.80,
    scaleMax = 1.25,
    scaleStep = 0.05,

    titleX = 18,
    titleY = -12,
    titleHeight = 34,
    titleIconSize = 28,

    contentX = 22,
    topY = -58,

    messageWidth = 430,
    stageX = 22,
    stageY = -198,
    stageWidth = 442,
    stageHeight = 300,
    visibleRows = 10,
    rowHeight = 25,
    rowGap = 3,

    bottomY = 20,
    buttonWidth = 92,
    buttonHeight = 25,
    smallButtonWidth = 24,
    closeRight = -22,
}

local WINDOW_BACKDROP = {
    bgFile = "Interface\\ChatFrame\\ChatFrameBackground",
    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
    tile = true,
    tileSize = 16,
    edgeSize = 14,
    insets = { left = 4, right = 4, top = 4, bottom = 4 },
}

local PANEL_BACKDROP = {
    bgFile = "Interface\\ChatFrame\\ChatFrameBackground",
    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
    tile = true,
    tileSize = 16,
    edgeSize = 14,
    insets = { left = 4, right = 4, top = 4, bottom = 4 },
}

local BUTTON_BACKDROP = {
    bgFile = "Interface\\ChatFrame\\ChatFrameBackground",
    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
    tile = true,
    tileSize = 16,
    edgeSize = 12,
    insets = { left = 3, right = 3, top = 3, bottom = 3 },
}

local COLORS = {
    windowBg = { 0.025, 0.030, 0.040, 0.96 },
    windowBorder = { 0.42, 0.48, 0.58, 1.00 },
    panelBg = { 0.045, 0.050, 0.065, 0.92 },
    panelBorder = { 0.28, 0.32, 0.40, 1.00 },
    rowBg = { 0.060, 0.065, 0.080, 0.94 },
    rowHover = { 0.100, 0.115, 0.145, 0.96 },
    rowSelected = { 0.110, 0.220, 0.380, 0.96 },
    rowCurrent = { 0.085, 0.230, 0.125, 0.96 },
    rowLocked = { 0.035, 0.035, 0.045, 0.82 },
    accent = { 0.96, 0.76, 0.28, 1.00 },
    blue = { 0.50, 0.76, 1.00, 1.00 },
    green = { 0.45, 1.00, 0.55, 1.00 },
    red = { 1.00, 0.36, 0.28, 1.00 },
    muted = { 0.58, 0.58, 0.64, 1.00 },
}

-- IDs store completed milestones; names describe the content available at each ID.
-- Keep IDs stable: stage 11 is retired and Illidan advances 10 directly to 12.
local STAGES = {
    { id = 0, name = "Molten Core / Onyxia" },
    { id = 1, name = "Blackwing Lair / Onyxia" },
    { id = 2, name = "Blackwing Lair" },
    { id = 3, name = "Pre-AQ" },
    { id = 4, name = "AQ War" },
    { id = 5, name = "Ahn'Qiraj" },
    { id = 6, name = "Naxxramas 40" },
    { id = 7, name = "Pre-TBC" },
    { id = 8, name = "Karazhan / Gruul / Magtheridon" },
    { id = 9, name = "SSC / Tempest Keep" },
    { id = 10, name = "Hyjal / Black Temple" },
    { id = 12, name = "Sunwell Plateau" },
    { id = 13, name = "WotLK Naxx/EoE/OS" },
    { id = 14, name = "Ulduar" },
    { id = 15, name = "Trial of the Crusader" },
    { id = 16, name = "Icecrown Citadel" },
    { id = 17, name = "Ruby Sanctum" },
    { id = 18, name = "Progression Complete" },
}

local STAGE_NOTES = {
    [0] = {
        title = "Molten Core and Onyxia (Level 60)",
        lines = {
            "The opening Vanilla stage. Molten Core and original Onyxia are available alongside each other.",
            "Ragnaros unlocks Blackwing Lair. Onyxia also advances the opening milestones; raid " ..
                "attunements still apply.",
        },
        final = "Next milestones: Ragnaros or Onyxia.",
    },
    [1] = {
        title = "Blackwing Lair and Onyxia (Level 60)",
        lines = {
            "The Molten Core milestone has been reached. Blackwing Lair is now available.",
            "Onyxia remains available. Her scale cloak helps protect against Shadowflame in Blackwing Lair.",
            "Defeating Onyxia reaches stage 2; defeating Nefarian advances directly to stage 3.",
        },
        final = "Next milestones: Onyxia or Nefarian.",
    },
    [2] = {
        title = "Blackwing Lair (Level 60)",
        lines = {
            "The Onyxia milestone has been reached. Blackwing Lair is available.",
            "Defeat Nefarian to begin the AQ war effort and gate-opening stage.",
        },
        final = "Next milestone: Nefarian.",
    },
    [3] = {
        title = "Pre-AQ: War Effort and Scarab Lord Chain (Level 60)",
        lines = {
            "The Blackwing Lair milestone has been reached. Complete the AQ war effort and gate-opening quest chain.",
            "Ring the Scarab Gong through Bang a Gong! or the alternative Simply Bang a Gong! quest.",
        },
        final = "Next milestone: Bang a Gong! or Simply Bang a Gong!",
    },
    [4] = {
        title = "AQ War (Level 60)",
        lines = {
            "The gong milestone has been reached. The gates are open and AQ20 and AQ40 are available.",
            "The outdoor AQ war is active. AQ equipment quest NPCs become available after the war ends.",
        },
        final = "Next milestone: Chaos and Destruction.",
    },
    [5] = {
        title = "Ahn'Qiraj (Level 60)",
        lines = {
            "The AQ war has ended. AQ20, AQ40, Field Duty quests and Cenarion Hold services are available.",
            "Defeat C'Thun to unlock the Naxxramas 40 stage.",
        },
        final = "Next milestone: C'Thun.",
    },
    [6] = {
        title = "Naxxramas 40 and Scourge Invasion (Level 60)",
        lines = {
            "The Ahn'Qiraj milestone has been reached. Naxxramas 40 attunement and content are available.",
            "The Scourge Invasion is active until Kel'Thuzad is defeated.",
        },
        final = "Next milestone: Kel'Thuzad in Naxxramas 40.",
    },
    [7] = {
        title = "Pre-TBC: Dark Portal Invasion (Level 60)",
        lines = {
            "The Naxxramas 40 milestone has been reached. Help defend the Dark Portal during the invasion.",
            "Complete Into the Breach to open Outland and the level-70 progression stages.",
        },
        final = "Next milestone: Into the Breach.",
    },
    [8] = {
        title = "Karazhan, Gruul's Lair and Magtheridon's Lair (Level 70)",
        lines = {
            "Into the Breach has been completed. Outland is available and players can level to 70.",
            "Karazhan, Gruul's Lair and Magtheridon's Lair are the opening TBC raids. Raid attunements still apply.",
        },
        final = "Next milestone: Prince Malchezaar.",
    },
    [9] = {
        title = "Serpentshrine Cavern and Tempest Keep (Level 70)",
        lines = {
            "The Prince Malchezaar milestone has been reached. SSC and Tempest Keep are available.",
            "SSC requires The Cudgel of Kar'desh. The Eye requires the Tempest Key and Trial of the " ..
                "Naaru: Magtheridon.",
        },
        final = "Next milestone: Kael'thas.",
    },
    [10] = {
        title = "Hyjal Summit and Black Temple (Level 70)",
        lines = {
            "The Kael'thas milestone has been reached. Hyjal Summit and Black Temple are available.",
            "Hyjal requires The Vials of Eternity. Black Temple requires the Medallion of Karabor or its " ..
                "blessed version.",
            "Defeating Illidan advances directly to stage 12 and unlocks Sunwell Plateau. Stage 11 is retired.",
        },
        final = "Next milestone: Illidan Stormrage.",
    },
    [12] = {
        title = "Sunwell Plateau and Isle of Quel'Danas (Level 70)",
        lines = {
            "The Illidan milestone has been reached. Sunwell Plateau, the Isle of Quel'Danas and " ..
                "Magisters' Terrace are available.",
            "More Isle daily quests and areas open as Shattered Sun Offensive reputation increases.",
        },
        final = "Next milestone: Kil'jaeden.",
    },
    [13] = {
        title = "Naxxramas, Eye of Eternity and Obsidian Sanctum (Level 80)",
        lines = {
            "The Kil'jaeden milestone has been reached. Northrend is available and players can level to 80.",
            "The opening Wrath raids are available: Naxxramas, Eye of Eternity and Obsidian Sanctum.",
        },
        final = "Next milestone: Kel'Thuzad in Naxxramas 80.",
    },
    [14] = {
        title = "Ulduar (Level 80)",
        lines = {
            "The Naxxramas 80 milestone has been reached. Ulduar and its associated content are available.",
        },
        final = "Next milestone: Yogg-Saron.",
    },
    [15] = {
        title = "Trial of the Crusader and Argent Tournament (Level 80)",
        lines = {
            "The Ulduar milestone has been reached. Trial of the Crusader and Argent Tournament content are available.",
        },
        final = "Next milestone: Anub'arak.",
    },
    [16] = {
        title = "Icecrown Citadel (Level 80)",
        lines = {
            "The Trial of the Crusader milestone has been reached. Icecrown Citadel and the Frozen Halls " ..
                "dungeons are available.",
        },
        final = "Next milestone: The Lich King.",
    },
    [17] = {
        title = "Ruby Sanctum (Level 80)",
        lines = {
            "The Lich King milestone has been reached. Ruby Sanctum is available.",
        },
        final = "Next milestone: Halion.",
    },
    [18] = {
        title = "Progression Complete",
        lines = {
            "All progression milestones through Ruby Sanctum have been reached.",
        },
        final = "No further progression stage is configured.",
    },
}

local stageNameById = {}
for _, stage in ipairs(STAGES) do
    stageNameById[stage.id] = stage.name
end

DIP.requestId = 0
DIP.selectedStage = nil
DIP.state = {
    enabled = false,
    current = 0,
    maxSelectable = 0,
    allowUnearned = false,
    currencyItem = 0,
    currencyCount = 0,
    currentName = "Molten Core / Onyxia",
    -- Deployment defaults for older servers; current servers send their configured unlocks.
    zulGurubProgression = 2,
    zulAmanProgression = 9,
    currencyName = "currency",
}

local function Print(message)
    DEFAULT_CHAT_FRAME:AddMessage("|cff33ccffIndividual Progression:|r " .. tostring(message))
end

local function Clamp(value, low, high)
    value = tonumber(value) or low
    if value < low then
        return low
    end
    if value > high then
        return high
    end
    return value
end

local function SetObjectSize(object, width, height)
    if object.SetSize then
        object:SetSize(width, height)
    else
        object:SetWidth(width)
        object:SetHeight(height)
    end
end

local function SetBackdropColors(frame, bg, border)
    if frame and frame.SetBackdropColor and bg then
        frame:SetBackdropColor(bg[1], bg[2], bg[3], bg[4] or 1)
    end
    if frame and frame.SetBackdropBorderColor and border then
        frame:SetBackdropBorderColor(border[1], border[2], border[3], border[4] or 1)
    end
end

local function GetDB()
    if not DinkleIPDB then
        DinkleIPDB = {}
    end
    DinkleIPDB.scale = Clamp(DinkleIPDB.scale or 1, LAYOUT.scaleMin, LAYOUT.scaleMax)
    return DinkleIPDB
end

local function Split(message, separator)
    local fields = {}
    local start = 1
    local sep = separator or "|"

    while true do
        local pos = string.find(message, sep, start, true)
        if not pos then
            table.insert(fields, string.sub(message, start))
            break
        end
        table.insert(fields, string.sub(message, start, pos - 1))
        start = pos + string.len(sep)
    end

    return fields
end

local function ToNumber(value, fallback)
    local number = tonumber(value)
    if number == nil then
        return fallback
    end
    return number
end

local function BoolFromField(value)
    return tostring(value or "0") == "1"
end

local function FormatStage(stageId, stageName)
    return string.format("%d - %s", stageId or 0, stageName or stageNameById[stageId or 0] or "Unknown")
end

local function GetCurrentStageName()
    return stageNameById[DIP.state.current] or DIP.state.currentName or "Unknown"
end

local function GetStageName(stageId)
    return stageNameById[stageId] or tostring(stageId or "?")
end

local function HasCurrencyCost()
    return DIP.state.currencyCount and DIP.state.currencyCount > 0
end

local function GetCostText()
    if not HasCurrencyCost() then
        return "No currency cost"
    end
    return string.format("Cost: %d x %s", DIP.state.currencyCount, DIP.state.currencyName or "currency")
end

local function StageIsSelectable(stageId)
    return DIP.state.enabled and stageId <= (DIP.state.maxSelectable or 0)
end

local function GetSelectedStageName()
    if DIP.selectedStage == nil then
        return "None"
    end
    return GetStageName(DIP.selectedStage)
end

local function SendRequest(command, extra)
    DIP.requestId = DIP.requestId + 1

    local playerName = UnitName("player")
    if not playerName then
        Print("Cannot contact the server until your character is loaded.")
        return nil
    end

    local payload = command .. "|" .. DIP.requestId
    if extra ~= nil then
        payload = payload .. "|" .. tostring(extra)
    end

    SendAddonMessage(PREFIX, payload, "WHISPER", playerName)
    return DIP.requestId
end

local function SetButtonEnabled(button, enabled)
    if not button then
        return
    end

    button._dipEnabled = enabled and true or false
    if enabled then
        button:Enable()
        button:SetAlpha(1)
    else
        button:Disable()
        button:SetAlpha(0.45)
    end
end

local function SetFontColor(font, color)
    if font and color then
        font:SetTextColor(color[1], color[2], color[3], color[4] or 1)
    end
end

local function CreateButton(parent, label, width, height)
    local button = CreateFrame("Button", nil, parent)
    SetObjectSize(button, width, height)
    button:SetBackdrop(BUTTON_BACKDROP)
    SetBackdropColors(button, COLORS.rowBg, COLORS.panelBorder)

    button.text = button:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    button.text:SetPoint("CENTER", button, "CENTER", 0, 0)
    button.text:SetJustifyH("CENTER")
    button.text:SetText(label or "")
    button.text:SetShadowColor(0, 0, 0, 1)
    button.text:SetShadowOffset(1, -1)

    button:SetScript("OnEnter", function(self)
        if self:IsEnabled() then
            SetBackdropColors(self, COLORS.rowHover, COLORS.accent)
        end
    end)
    button:SetScript("OnLeave", function(self)
        SetBackdropColors(self, COLORS.rowBg, COLORS.panelBorder)
    end)
    button:SetScript("OnMouseDown", function(self)
        if self:IsEnabled() and self.text then
            self.text:ClearAllPoints()
            self.text:SetPoint("CENTER", self, "CENTER", 1, -1)
        end
    end)
    button:SetScript("OnMouseUp", function(self)
        if self.text then
            self.text:ClearAllPoints()
            self.text:SetPoint("CENTER", self, "CENTER", 0, 0)
        end
    end)

    return button
end

local function SavePosition(frame)
    local db = GetDB()
    local point, _, relativePoint, x, y = frame:GetPoint(1)
    db.point = point
    db.relativePoint = relativePoint
    db.x = x
    db.y = y
end

local function RestorePosition(frame)
    local db = GetDB()
    frame:ClearAllPoints()

    if db.point and db.relativePoint and db.x and db.y then
        frame:SetPoint(db.point, UIParent, db.relativePoint, db.x, db.y)
    else
        frame:SetPoint("CENTER", UIParent, "CENTER", 0, 30)
    end
end

local function UpdateScaleText()
    if DIP.frame and DIP.frame.scaleText then
        DIP.frame.scaleText:SetText(string.format("%d%%", math.floor(((DIP.frame:GetScale() or 1) * 100) + 0.5)))
    end
end

local function SetWindowScale(scale)
    local db = GetDB()
    db.scale = Clamp(scale, LAYOUT.scaleMin, LAYOUT.scaleMax)
    if DIP.frame then
        DIP.frame:SetScale(db.scale)
        UpdateScaleText()
        SavePosition(DIP.frame)
    end
end

local function MakeDragHandle(handle)
    if not handle then
        return
    end
    handle:EnableMouse(true)
    handle:RegisterForDrag("LeftButton")
    handle:SetScript("OnDragStart", function()
        if DIP.frame then
            DIP.frame:StartMoving()
        end
    end)
    handle:SetScript("OnDragStop", function()
        if DIP.frame then
            DIP.frame:StopMovingOrSizing()
            SavePosition(DIP.frame)
        end
    end)
end

local function AddStageNoteTooltip(stageId)
    local note = STAGE_NOTES[stageId]
    if not note then
        return
    end

    GameTooltip:AddLine(" ")
    GameTooltip:AddLine(note.title, 0.92, 0.84, 1.00, true)

    if note.lines then
        for _, line in ipairs(note.lines) do
            GameTooltip:AddLine(line, 0.86, 0.86, 0.92, true)
        end
    end

    if note.final then
        GameTooltip:AddLine(note.final, 1.00, 0.82, 0.24, true)
    end
end

local function ShowStageTooltip(row)
    if not row or not row.stage then
        return
    end

    local stage = row.stage
    local stageId = stage.id
    local selectable = StageIsSelectable(stageId)

    GameTooltip:SetOwner(row, "ANCHOR_RIGHT")
    GameTooltip:ClearLines()
    GameTooltip:AddLine(FormatStage(stageId, stage.name), 1, 0.82, 0.24)

    if not DIP.state.enabled then
        GameTooltip:AddLine("Server progression changes are disabled.", 1, 0.36, 0.28, true)
    elseif stageId == DIP.state.current then
        GameTooltip:AddLine("Current progression stage.", 0.45, 1.00, 0.55, true)
    elseif selectable then
        GameTooltip:AddLine("Selectable progression stage.", 0.50, 0.76, 1.00, true)
        if HasCurrencyCost() then
            GameTooltip:AddLine(GetCostText(), 1, 0.82, 0.24, true)
        else
            GameTooltip:AddLine("No currency cost is configured.", 0.78, 0.78, 0.84, true)
        end
    else
        GameTooltip:AddLine("Locked for this character.", 1, 0.36, 0.28, true)
        GameTooltip:AddLine("Highest selectable: " .. FormatStage(DIP.state.maxSelectable or 0, GetStageName(DIP.state.maxSelectable or 0)), 0.78, 0.78, 0.84, true)
    end

    AddStageNoteTooltip(stageId)

    if stageId == DIP.state.zulGurubProgression then
        GameTooltip:AddLine("Zul'Gurub also unlocks here on this server.", 0.50, 0.76, 1.00, true)
    end
    if stageId >= 8 and stageId <= 12 then
        local zaStage = DIP.state.zulAmanProgression
        GameTooltip:AddLine("Zul'Aman is optional and unlocks at " ..
            FormatStage(zaStage, GetStageName(zaStage)) .. " on this server.", 0.50, 0.76, 1.00, true)
    elseif stageId == DIP.state.zulAmanProgression then
        GameTooltip:AddLine("Optional Zul'Aman also unlocks here on this server.", 0.50, 0.76, 1.00, true)
    end

    GameTooltip:AddLine(" ")
    GameTooltip:AddLine("Progression changes fully settle after logging out and back in.", 0.78, 0.78, 0.90, true)
    GameTooltip:Show()
end

local function GetRowStatus(stageId)
    if not DIP.state.enabled then
        return "Disabled", COLORS.red
    end
    if stageId == DIP.state.current then
        return "Current", COLORS.green
    end
    if stageId == DIP.selectedStage then
        return "Selected", COLORS.blue
    end
    if StageIsSelectable(stageId) then
        return "Ready", COLORS.accent
    end
    return "Locked", COLORS.muted
end

local function StyleStageRow(row)
    if not row or not row.stage then
        return
    end

    local stageId = row.stage.id
    local selectable = StageIsSelectable(stageId)
    local border = COLORS.panelBorder
    local bg = COLORS.rowBg

    if stageId == DIP.state.current then
        bg = COLORS.rowCurrent
        border = COLORS.green
    elseif stageId == DIP.selectedStage then
        bg = COLORS.rowSelected
        border = COLORS.blue
    elseif not selectable then
        bg = COLORS.rowLocked
        border = COLORS.panelBorder
    end

    SetBackdropColors(row, bg, border)

    local status, color = GetRowStatus(stageId)
    row.status:SetText(status)
    SetFontColor(row.status, color)

    if selectable or stageId == DIP.state.current then
        row.stageText:SetTextColor(0.92, 0.92, 0.96, 1)
        row.idText:SetTextColor(1, 0.82, 0.35, 1)
    else
        row.stageText:SetTextColor(0.52, 0.52, 0.58, 1)
        row.idText:SetTextColor(0.48, 0.48, 0.52, 1)
    end
end

local function SelectStage(stageId)
    if not DIP.state.enabled then
        Print("Player progression changes are disabled on the server.")
        return
    end

    if not StageIsSelectable(stageId) then
        Print("That progression stage is not selectable yet.")
        return
    end

    DIP.selectedStage = stageId
    if DIP.frame and DIP.frame.messageText then
        DIP.frame.messageText:SetText("Selected " .. FormatStage(stageId, GetStageName(stageId)) .. ".")
    end
    if DIP.RefreshStageRows then
        DIP.RefreshStageRows()
    end
end

local function CreateStageRow(parent, index)
    local row = CreateFrame("Button", nil, parent)
    SetObjectSize(row, LAYOUT.stageWidth - 22, LAYOUT.rowHeight)
    row:SetBackdrop(BUTTON_BACKDROP)
    SetBackdropColors(row, COLORS.rowBg, COLORS.panelBorder)

    row.idText = row:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    row.idText:SetPoint("LEFT", row, "LEFT", 8, 0)
    row.idText:SetWidth(34)
    row.idText:SetJustifyH("RIGHT")

    row.stageText = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    row.stageText:SetPoint("LEFT", row.idText, "RIGHT", 10, 0)
    row.stageText:SetWidth(245)
    row.stageText:SetJustifyH("LEFT")

    row.status = row:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    row.status:SetPoint("RIGHT", row, "RIGHT", -10, 0)
    row.status:SetWidth(82)
    row.status:SetJustifyH("RIGHT")

    row:SetPoint("TOPLEFT", parent, "TOPLEFT", 5, -5 - ((index - 1) * (LAYOUT.rowHeight + LAYOUT.rowGap)))
    row:SetScript("OnEnter", function(self)
        if self.stage and StageIsSelectable(self.stage.id) and self.stage.id ~= DIP.state.current and self.stage.id ~= DIP.selectedStage then
            SetBackdropColors(self, COLORS.rowHover, COLORS.accent)
        end
        ShowStageTooltip(self)
    end)
    row:SetScript("OnLeave", function(self)
        GameTooltip:Hide()
        StyleStageRow(self)
    end)
    row:SetScript("OnClick", function(self)
        if self.stage then
            SelectStage(self.stage.id)
        end
    end)

    return row
end

local function RefreshStageRows()
    if not DIP.frame or not DIP.stageRows then
        return
    end

    local offset = 0
    if DIP.frame.stageScroll and FauxScrollFrame_GetOffset then
        offset = FauxScrollFrame_GetOffset(DIP.frame.stageScroll) or 0
    end

    if FauxScrollFrame_Update and DIP.frame.stageScroll then
        FauxScrollFrame_Update(DIP.frame.stageScroll, #STAGES, LAYOUT.visibleRows, LAYOUT.rowHeight + LAYOUT.rowGap)
    end

    for i = 1, LAYOUT.visibleRows do
        local stage = STAGES[offset + i]
        local row = DIP.stageRows[i]
        if stage then
            row.stage = stage
            row.idText:SetText(string.format("%02d", stage.id))
            row.stageText:SetText(stage.name)
            row:Show()
            StyleStageRow(row)
        else
            row.stage = nil
            row:Hide()
        end
    end

    local canApply = DIP.state.enabled and DIP.selectedStage ~= nil and DIP.selectedStage ~= DIP.state.current and StageIsSelectable(DIP.selectedStage)
    SetButtonEnabled(DIP.frame.applyButton, canApply)
end
DIP.RefreshStageRows = RefreshStageRows

local function UpdateStatusText()
    if not DIP.frame then
        return
    end

    DIP.frame.currentText:SetText("Current: " .. FormatStage(DIP.state.current or 0, GetCurrentStageName()))
    if DIP.selectedStage == nil then
        DIP.frame.selectedText:SetText("Selected: None")
    else
        DIP.frame.selectedText:SetText("Selected: " .. FormatStage(DIP.selectedStage, GetSelectedStageName()))
    end
    DIP.frame.unlockText:SetText("Highest selectable: " .. FormatStage(DIP.state.maxSelectable or 0, GetStageName(DIP.state.maxSelectable or 0)))
    DIP.frame.costText:SetText(GetCostText())

    if DIP.state.enabled then
        DIP.frame.stateText:SetText("Server: enabled")
        SetFontColor(DIP.frame.stateText, COLORS.green)
    else
        DIP.frame.stateText:SetText("Server: disabled")
        SetFontColor(DIP.frame.stateText, COLORS.red)
    end
end

local function UpdateLauncherButton()
    if not DIP.launcherButton then
        return
    end

    if DIP.launcherButton.border then
        if DIP.state.enabled then
            DIP.launcherButton.border:SetVertexColor(0.44, 0.78, 1.00, 1.00)
        else
            DIP.launcherButton.border:SetVertexColor(1.00, 0.34, 0.28, 1.00)
        end
    end
end

local function UpdateUI()
    UpdateStatusText()
    RefreshStageRows()
    UpdateScaleText()
    UpdateLauncherButton()
end

local function ApplySelectedStage()
    if DIP.selectedStage == nil then
        Print("Choose a progression stage first.")
        return
    end
    if DIP.selectedStage == DIP.state.current then
        Print("That progression stage is already active.")
        return
    end
    if not StageIsSelectable(DIP.selectedStage) then
        Print("That progression stage is not selectable yet.")
        return
    end

    SetButtonEnabled(DIP.frame.applyButton, false)
    if DIP.frame and DIP.frame.messageText then
        DIP.frame.messageText:SetText("Requesting " .. FormatStage(DIP.selectedStage, GetSelectedStageName()) .. "...")
    end
    SendRequest("SET", DIP.selectedStage)
end

local function CreateMainFrame()
    if DIP.frame then
        return DIP.frame
    end

    local frame = CreateFrame("Frame", "DinkleIPFrame", UIParent)
    SetObjectSize(frame, LAYOUT.width, LAYOUT.height)
    frame:SetMovable(true)
    frame:EnableMouse(true)
    frame:SetClampedToScreen(true)
    frame:SetFrameStrata("DIALOG")
    frame:SetBackdrop(WINDOW_BACKDROP)
    SetBackdropColors(frame, COLORS.windowBg, COLORS.windowBorder)
    frame:Hide()

    DIP.frame = frame
    frame:SetScale(GetDB().scale or 1)
    RestorePosition(frame)

    frame.titleBar = CreateFrame("Frame", nil, frame)
    frame.titleBar:SetPoint("TOPLEFT", frame, "TOPLEFT", LAYOUT.titleX, LAYOUT.titleY)
    frame.titleBar:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -42, LAYOUT.titleY)
    frame.titleBar:SetHeight(LAYOUT.titleHeight)
    MakeDragHandle(frame.titleBar)

    frame.titleIcon = frame.titleBar:CreateTexture(nil, "ARTWORK")
    frame.titleIcon:SetTexture(DINKLEIP_ICON)
    frame.titleIcon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
    SetObjectSize(frame.titleIcon, LAYOUT.titleIconSize, LAYOUT.titleIconSize)
    frame.titleIcon:SetPoint("LEFT", frame.titleBar, "LEFT", 0, 0)

    frame.title = frame.titleBar:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    frame.title:SetPoint("LEFT", frame.titleIcon, "RIGHT", 9, 0)
    frame.title:SetText("Individual Progression")
    frame.title:SetTextColor(0.96, 0.82, 0.42, 1)

    frame.versionText = frame.titleBar:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    frame.versionText:SetPoint("LEFT", frame.title, "RIGHT", 8, -2)
    frame.versionText:SetText("v0.2")
    frame.versionText:SetTextColor(0.58, 0.58, 0.64, 1)

    local close = CreateFrame("Button", nil, frame, "UIPanelCloseButton")
    close:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -7, -7)
    frame.closeWidget = close

    frame.infoPanel = CreateFrame("Frame", nil, frame)
    frame.infoPanel:SetPoint("TOPLEFT", frame, "TOPLEFT", LAYOUT.contentX, LAYOUT.topY)
    frame.infoPanel:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -LAYOUT.contentX, LAYOUT.topY)
    frame.infoPanel:SetHeight(92)
    frame.infoPanel:SetBackdrop(PANEL_BACKDROP)
    SetBackdropColors(frame.infoPanel, COLORS.panelBg, COLORS.panelBorder)

    frame.stateText = frame.infoPanel:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    frame.stateText:SetPoint("TOPLEFT", frame.infoPanel, "TOPLEFT", 10, -8)

    frame.currentText = frame.infoPanel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    frame.currentText:SetPoint("TOPLEFT", frame.stateText, "BOTTOMLEFT", 0, -6)
    frame.currentText:SetWidth(250)
    frame.currentText:SetJustifyH("LEFT")

    frame.selectedText = frame.infoPanel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    frame.selectedText:SetPoint("TOPLEFT", frame.currentText, "BOTTOMLEFT", 0, -5)
    frame.selectedText:SetWidth(250)
    frame.selectedText:SetJustifyH("LEFT")

    frame.unlockText = frame.infoPanel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    frame.unlockText:SetPoint("TOPRIGHT", frame.infoPanel, "TOPRIGHT", -10, -28)
    frame.unlockText:SetWidth(160)
    frame.unlockText:SetJustifyH("RIGHT")

    frame.costText = frame.infoPanel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    frame.costText:SetPoint("TOPRIGHT", frame.unlockText, "BOTTOMRIGHT", 0, -5)
    frame.costText:SetWidth(160)
    frame.costText:SetJustifyH("RIGHT")

    frame.messageText = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    frame.messageText:SetPoint("TOPLEFT", frame.infoPanel, "BOTTOMLEFT", 2, -10)
    frame.messageText:SetWidth(LAYOUT.messageWidth)
    frame.messageText:SetHeight(18)
    frame.messageText:SetJustifyH("LEFT")
    frame.messageText:SetTextColor(0.82, 0.82, 0.90, 1)

    frame.stageHolder = CreateFrame("Frame", nil, frame)
    frame.stageHolder:SetPoint("TOPLEFT", frame, "TOPLEFT", LAYOUT.stageX, LAYOUT.stageY)
    SetObjectSize(frame.stageHolder, LAYOUT.stageWidth, LAYOUT.stageHeight)
    frame.stageHolder:SetBackdrop(PANEL_BACKDROP)
    SetBackdropColors(frame.stageHolder, { 0.025, 0.028, 0.038, 0.88 }, COLORS.panelBorder)

    frame.stageTitle = frame.stageHolder:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    frame.stageTitle:SetPoint("TOPLEFT", frame.infoPanel, "BOTTOMLEFT", 2, -10)
    frame.stageTitle:SetText("Progression Stages")
    frame.stageTitle:SetTextColor(0.96, 0.82, 0.42, 1)

    frame.messageText:ClearAllPoints()
    frame.messageText:SetPoint("TOPLEFT", frame.stageTitle, "BOTTOMLEFT", 0, -1)

    frame.stageScroll = CreateFrame("ScrollFrame", "DinkleIPStageScrollFrame", frame.stageHolder, "FauxScrollFrameTemplate")
    frame.stageScroll:SetPoint("TOPLEFT", frame.stageHolder, "TOPLEFT", 4, -4)
    frame.stageScroll:SetPoint("BOTTOMRIGHT", frame.stageHolder, "BOTTOMRIGHT", -23, 4)
    frame.stageScroll:SetScript("OnVerticalScroll", function(self, offset)
        FauxScrollFrame_OnVerticalScroll(self, offset, LAYOUT.rowHeight + LAYOUT.rowGap, RefreshStageRows)
    end)

    DIP.stageRows = {}
    for index = 1, LAYOUT.visibleRows do
        DIP.stageRows[index] = CreateStageRow(frame.stageScroll, index)
    end

    frame.refreshButton = CreateButton(frame, "Refresh", LAYOUT.buttonWidth, LAYOUT.buttonHeight)
    frame.refreshButton:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", LAYOUT.contentX, LAYOUT.bottomY)
    frame.refreshButton:SetScript("OnClick", function()
        SendRequest("STATUS")
    end)

    frame.applyButton = CreateButton(frame, "Apply", LAYOUT.buttonWidth, LAYOUT.buttonHeight)
    frame.applyButton:SetPoint("LEFT", frame.refreshButton, "RIGHT", 9, 0)
    frame.applyButton:SetScript("OnClick", ApplySelectedStage)

    frame.scaleMinusButton = CreateButton(frame, "-", LAYOUT.smallButtonWidth, LAYOUT.buttonHeight)
    frame.scaleMinusButton:SetPoint("LEFT", frame.applyButton, "RIGHT", 12, 0)
    frame.scaleMinusButton:SetScript("OnClick", function()
        SetWindowScale((frame:GetScale() or 1) - LAYOUT.scaleStep)
    end)

    frame.scaleText = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    frame.scaleText:SetPoint("LEFT", frame.scaleMinusButton, "RIGHT", 6, 0)
    frame.scaleText:SetWidth(42)
    frame.scaleText:SetJustifyH("CENTER")
    frame.scaleText:SetTextColor(0.78, 0.72, 0.60, 1)

    frame.scalePlusButton = CreateButton(frame, "+", LAYOUT.smallButtonWidth, LAYOUT.buttonHeight)
    frame.scalePlusButton:SetPoint("LEFT", frame.scaleText, "RIGHT", 6, 0)
    frame.scalePlusButton:SetScript("OnClick", function()
        SetWindowScale((frame:GetScale() or 1) + LAYOUT.scaleStep)
    end)

    frame.closeButton = CreateButton(frame, "Close", LAYOUT.buttonWidth, LAYOUT.buttonHeight)
    frame.closeButton:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", LAYOUT.closeRight, LAYOUT.bottomY)
    frame.closeButton:SetScript("OnClick", function()
        frame:Hide()
    end)

    MakeDragHandle(frame)
    UpdateUI()
    return frame
end

local function ToggleFrame()
    local frame = CreateMainFrame()
    if frame:IsShown() then
        frame:Hide()
    else
        frame:Show()
        SendRequest("STATUS")
        UpdateUI()
    end
end

StaticPopupDialogs.DINKLEIP_LOGOUT = {
    text = "Progression changed to %s.\n\nLog out now so the change can take full effect?",
    button1 = ACCEPT,
    button2 = DECLINE or CANCEL,
    OnAccept = function()
        if InCombatLockdown and InCombatLockdown() then
            Print("Cannot log out while in combat.")
            return
        end
        if Logout then
            Logout()
        end
    end,
    timeout = 0,
    whileDead = 1,
    hideOnEscape = 1,
}

local function IsTitanAvailable()
    return TitanPanelButton_OnLoad and TitanPanelButton_OnShow and TitanPanelPluginHandle_OnUpdate and TitanPanelButton_OnClick and TitanPanelButton_OnEnter and TitanPanelButton_OnLeave
end

local function TitanHighlight(text)
    if TitanUtils_GetHighlightText then
        return TitanUtils_GetHighlightText(text)
    end
    return text
end

local function TitanColor(text)
    if not TitanGetVar or not TitanUtils_GetHighlightText then
        return text
    end
    if not TitanGetVar(TITAN_DINKLEIP_ID, "ShowColoredText") then
        return TitanUtils_GetHighlightText(text)
    end
    if DIP.state.enabled and TitanUtils_GetGreenText then
        return TitanUtils_GetGreenText(text)
    elseif (not DIP.state.enabled) and TitanUtils_GetRedText then
        return TitanUtils_GetRedText(text)
    elseif TitanUtils_GetNormalText then
        return TitanUtils_GetNormalText(text)
    end
    return TitanUtils_GetHighlightText(text)
end

local function UpdateTitanButton()
    if IsTitanAvailable() and DIP.titanButton and TitanPlugins and TitanPlugins[TITAN_DINKLEIP_ID] then
        TitanPanelPluginHandle_OnUpdate({ TITAN_DINKLEIP_ID, TITAN_PANEL_UPDATE_ALL })
    end
end

function TitanPanelDinkleIPButton_GetButtonText()
    return "IP: ", TitanColor(GetStageName(DIP.state.current or 0))
end

function TitanPanelDinkleIPButton_GetTooltipText()
    local text = "Status\t" .. TitanHighlight(DIP.state.enabled and "Enabled" or "Disabled") .. "\n" ..
        "Current\t" .. TitanHighlight(FormatStage(DIP.state.current or 0, GetCurrentStageName())) .. "\n" ..
        "Selectable\t" .. TitanHighlight(FormatStage(DIP.state.maxSelectable or 0, GetStageName(DIP.state.maxSelectable or 0))) .. "\n" ..
        "Cost\t" .. TitanHighlight(GetCostText())

    if TitanUtils_GetGreenText then
        text = text .. "\n\n" .. TitanUtils_GetGreenText("Left-click to open Individual Progression.")
        text = text .. "\n" .. TitanUtils_GetGreenText("Right-click for Titan options.")
    end

    return text
end

function DinkleIPTitan_Open()
    ToggleFrame()
end

function DinkleIPTitan_Refresh()
    SendRequest("STATUS")
end

function TitanPanelRightClickMenu_PrepareDinkleIPMenu()
    TitanPanelRightClickMenu_AddTitle("Individual Progression")
    TitanPanelRightClickMenu_AddCommand("Open Individual Progression", TITAN_DINKLEIP_ID, "DinkleIPTitan_Open")
    TitanPanelRightClickMenu_AddCommand("Refresh State", TITAN_DINKLEIP_ID, "DinkleIPTitan_Refresh")
    TitanPanelRightClickMenu_AddSpacer()
    TitanPanelRightClickMenu_AddToggleIcon(TITAN_DINKLEIP_ID)
    TitanPanelRightClickMenu_AddToggleLabelText(TITAN_DINKLEIP_ID)
    TitanPanelRightClickMenu_AddToggleColoredText(TITAN_DINKLEIP_ID)
    TitanPanelRightClickMenu_AddSpacer()
    TitanPanelRightClickMenu_AddCommand(TITAN_PANEL_MENU_HIDE or "Hide", TITAN_DINKLEIP_ID, TITAN_PANEL_MENU_FUNC_HIDE)
end

local function OnTitanButtonClick(self, button)
    if button == "LeftButton" then
        ToggleFrame()
    else
        TitanPanelButton_OnClick(self, button)
    end
end

local function EnsureTitanButton()
    if DIP.titanButton then
        return DIP.titanButton
    end
    if not IsTitanAvailable() then
        return nil
    end

    local holder = CreateFrame("Frame", nil, UIParent)
    local button = CreateFrame("Button", "TitanPanelDinkleIPButton", holder)
    button:SetWidth(0)
    button:SetHeight(16)
    button:SetMovable(true)
    button:Hide()

    button.icon = button:CreateTexture("TitanPanelDinkleIPButtonIcon", "ARTWORK")
    button.icon:SetWidth(0)
    button.icon:SetHeight(16)
    button.icon:SetPoint("LEFT")

    button.text = button:CreateFontString("TitanPanelDinkleIPButtonText", "ARTWORK", "GameFontNormalSmall")
    button.text:SetJustifyH("LEFT")

    CreateFrame("Frame", "TitanPanelDinkleIPButtonRightClickMenu", button, "UIDropDownMenuTemplate")

    button.registry = {
        id = TITAN_DINKLEIP_ID,
        category = "General",
        version = "0.2.0",
        menuText = "Individual Progression",
        buttonTextFunction = "TitanPanelDinkleIPButton_GetButtonText",
        tooltipTitle = "Individual Progression",
        tooltipTextFunction = "TitanPanelDinkleIPButton_GetTooltipText",
        icon = DINKLEIP_ICON,
        iconWidth = 16,
        controlVariables = {
            ShowIcon = true,
            ShowLabelText = true,
            ShowRegularText = false,
            ShowColoredText = true,
            DisplayOnRightSide = false,
        },
        savedVariables = {
            ShowIcon = 1,
            ShowLabelText = 1,
            ShowColoredText = 1,
            DisplayOnRightSide = false,
        },
    }

    button:SetScript("OnShow", function(self)
        TitanPanelButton_OnShow(self)
    end)
    button:SetScript("OnClick", OnTitanButtonClick)
    button:SetScript("OnEnter", function(self)
        TitanPanelButton_OnEnter(self)
    end)
    button:SetScript("OnLeave", function(self)
        TitanPanelButton_OnLeave(self)
    end)

    TitanPanelButton_OnLoad(button)
    if Titan__InitializedPEW and TitanUtils_RegisterPlugin and TitanPluginToBeRegisteredNum and TitanPluginToBeRegistered then
        TitanUtils_RegisterPlugin(TitanPluginToBeRegistered[TitanPluginToBeRegisteredNum])
    end

    DIP.titanHolder = holder
    DIP.titanButton = button
    return button
end

local function EnsurePaperDollLauncherDock()
    local dock = _G.PaperDollLauncherDock
    if type(dock) ~= "table" then
        dock = {}
        _G.PaperDollLauncherDock = dock
    end

    dock.entries = dock.entries or {}

    if (tonumber(dock.version) or 0) >= PAPERDOLL_LAUNCHER_DOCK_VERSION and dock.Register and dock.Layout then
        return dock
    end

    dock.version = PAPERDOLL_LAUNCHER_DOCK_VERSION
    dock.startPoint = "TOPRIGHT"
    dock.startRelativePoint = "TOPRIGHT"
    dock.startX = -324
    dock.startY = -464
    dock.gap = 2

    function dock:GetParentFrame()
        return _G.PaperDollFrame or _G.CharacterFrame or UIParent
    end

    function dock:InstallHooks()
        self.hookedParents = self.hookedParents or {}
        local candidates = { _G.PaperDollFrame, _G.CharacterFrame }
        for _, parent in ipairs(candidates) do
            if parent and parent.HookScript and not self.hookedParents[parent] then
                parent:HookScript("OnShow", function()
                    if _G.PaperDollLauncherDock and _G.PaperDollLauncherDock.Layout then
                        _G.PaperDollLauncherDock:Layout()
                    end
                end)
                self.hookedParents[parent] = true
            end
        end

        if not self.eventFrame then
            self.eventFrame = CreateFrame("Frame")
            self.eventFrame:RegisterEvent("PLAYER_LOGIN")
            self.eventFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
            self.eventFrame:RegisterEvent("ADDON_LOADED")
            self.eventFrame:SetScript("OnEvent", function()
                if _G.PaperDollLauncherDock and _G.PaperDollLauncherDock.Layout then
                    _G.PaperDollLauncherDock:Layout()
                end
            end)
        end
    end

    function dock:Register(id, button, order)
        if not id or not button then
            return
        end
        self.entries = self.entries or {}
        self.entries[id] = self.entries[id] or {}
        self.entries[id].button = button
        self.entries[id].order = tonumber(order) or 1000
        button.PaperDollLauncherDockID = id
        self:InstallHooks()
        self:Layout()
    end

    function dock:Layout()
        self:InstallHooks()
        local parent = self:GetParentFrame()
        local buttons = {}
        for id, entry in pairs(self.entries or {}) do
            if entry and entry.button then
                table.insert(buttons, { id = id, button = entry.button, order = tonumber(entry.order) or 1000 })
            end
        end
        table.sort(buttons, function(a, b)
            if a.order == b.order then
                return tostring(a.id) < tostring(b.id)
            end
            return a.order < b.order
        end)

        local previousButton = nil
        for _, entry in ipairs(buttons) do
            local button = entry.button
            if button.SetParent and button:GetParent() ~= parent then
                button:SetParent(parent)
            end
            if button.SetMovable then
                button:SetMovable(false)
            end
            if button.SetClampedToScreen then
                button:SetClampedToScreen(false)
            end
            if button.SetFrameLevel and parent and parent.GetFrameLevel then
                button:SetFrameLevel((parent:GetFrameLevel() or 1) + 12)
            end
            button:ClearAllPoints()
            if previousButton then
                button:SetPoint("LEFT", previousButton, "RIGHT", self.gap, 0)
            else
                button:SetPoint(self.startPoint, parent, self.startRelativePoint, self.startX, self.startY)
            end
            button:Show()
            previousButton = button
        end
    end

    return dock
end

local function PositionPaperDollLauncher()
    if not DIP.launcherButton then
        return
    end
    local dock = EnsurePaperDollLauncherDock()
    dock:Register("DinkleIP", DIP.launcherButton, 60)
end

local function CreatePaperDollLauncher()
    if DIP.launcherButton then
        PositionPaperDollLauncher()
        return
    end

    local dock = EnsurePaperDollLauncherDock()
    local parent = dock:GetParentFrame()
    local button = CreateFrame("Button", "DinkleIPPaperDollLauncherButton", parent)
    SetObjectSize(button, 32, 32)
    button:SetFrameStrata("HIGH")
    button:EnableMouse(true)
    button:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    button:SetClampedToScreen(false)

    button.bg = button:CreateTexture(nil, "BACKGROUND")
    button.bg:SetTexture("Interface\\AddOns\\DinkleIP\\Media\\LauncherBackground.tga")
    SetObjectSize(button.bg, 32, 32)
    button.bg:SetPoint("CENTER", button, "CENTER", 0, 0)
    button.bg:SetVertexColor(0.15, 0.15, 0.15, 0.95)

    button.icon = button:CreateTexture(nil, "ARTWORK")
    button.icon:SetTexture(DINKLEIP_ICON)
    button.icon:SetTexCoord(0, 1, 0, 1)
    SetObjectSize(button.icon, 26, 26)
    button.icon:SetPoint("CENTER", button, "CENTER", 0, 1)

    button.border = button:CreateTexture(nil, "OVERLAY")
    button.border:SetTexture("Interface\\AddOns\\DinkleIP\\Media\\LauncherBorder.tga")
    SetObjectSize(button.border, 32, 32)
    button.border:SetPoint("TOPLEFT", button, "TOPLEFT", 0, 0)

    button:SetHighlightTexture("Interface\\AddOns\\DinkleIP\\Media\\LauncherHighlight.tga")
    local highlight = button:GetHighlightTexture()
    if highlight then
        highlight:SetBlendMode("ADD")
        SetObjectSize(highlight, 32, 32)
        highlight:ClearAllPoints()
        highlight:SetPoint("CENTER", button, "CENTER", 0, 0)
    end

    button:SetScript("OnMouseDown", function(self)
        if self.bg then
            self.bg:ClearAllPoints()
            self.bg:SetPoint("CENTER", self, "CENTER", 1, -1)
        end
        if self.icon then
            self.icon:ClearAllPoints()
            self.icon:SetPoint("CENTER", self, "CENTER", 1, 0)
        end
    end)
    button:SetScript("OnMouseUp", function(self)
        if self.bg then
            self.bg:ClearAllPoints()
            self.bg:SetPoint("CENTER", self, "CENTER", 0, 0)
        end
        if self.icon then
            self.icon:ClearAllPoints()
            self.icon:SetPoint("CENTER", self, "CENTER", 0, 1)
        end
    end)
    button:SetScript("OnClick", function(_, mouseButton)
        if mouseButton == "RightButton" then
            SendRequest("STATUS")
        else
            ToggleFrame()
        end
    end)
    button:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:ClearLines()
        GameTooltip:AddLine("Individual Progression", 0.92, 0.84, 1.00)
        GameTooltip:AddLine("Current: " .. FormatStage(DIP.state.current or 0, GetCurrentStageName()), 0.90, 0.90, 0.90, true)
        GameTooltip:AddLine("Left-click: open or close selector.", 0.78, 0.88, 1.00, true)
        GameTooltip:AddLine("Right-click: refresh progression state.", 0.78, 0.88, 1.00, true)
        GameTooltip:Show()
    end)
    button:SetScript("OnLeave", function()
        GameTooltip:Hide()
    end)

    DIP.launcherButton = button
    PositionPaperDollLauncher()
    UpdateLauncherButton()

    button.positionAttempts = 0
    button:SetScript("OnUpdate", function(self, elapsed)
        self.positionTimer = (self.positionTimer or 0) + elapsed
        if self.positionTimer < 0.25 then
            return
        end
        self.positionTimer = 0
        self.positionAttempts = self.positionAttempts + 1
        PositionPaperDollLauncher()
        if _G.ReagentBankUIPaperDollButton or self.positionAttempts >= 40 then
            self:SetScript("OnUpdate", nil)
        end
    end)
end

local function HandleState(fields)
    DIP.state.enabled = BoolFromField(fields[3])
    DIP.state.current = ToNumber(fields[4], 0)
    DIP.state.maxSelectable = ToNumber(fields[5], DIP.state.current)
    DIP.state.allowUnearned = BoolFromField(fields[6])
    DIP.state.currencyItem = ToNumber(fields[7], 0)
    DIP.state.currencyCount = ToNumber(fields[8], 0)
    DIP.state.currentName = stageNameById[DIP.state.current] or fields[9] or "Unknown"
    DIP.state.currencyName = fields[10] or "currency"
    DIP.state.zulGurubProgression = ToNumber(fields[11], 2)
    DIP.state.zulAmanProgression = ToNumber(fields[12], 9)

    if DIP.selectedStage == nil or not StageIsSelectable(DIP.selectedStage) then
        DIP.selectedStage = DIP.state.current
    end

    if DIP.frame and DIP.frame.messageText then
        if DIP.state.enabled then
            DIP.frame.messageText:SetText("Choose a stage, then apply. A logout prompt appears after a successful switch.")
        else
            DIP.frame.messageText:SetText("Enable IndividualProgression.PlayerChange.Enable on the server to use this selector.")
        end
    end

    UpdateUI()
    UpdateTitanButton()
end

local function HandleOk(fields)
    local stageId = ToNumber(fields[3], DIP.selectedStage or DIP.state.current)
    local stageName = stageNameById[stageId] or fields[4] or GetStageName(stageId)
    local label = FormatStage(stageId, stageName)

    Print("Progression set to " .. label .. ".")
    DIP.selectedStage = stageId

    if DIP.frame and DIP.frame.messageText then
        DIP.frame.messageText:SetText("Progression set to " .. label .. ". Log out and back in for the cleanest refresh.")
    end

    UpdateUI()
    UpdateTitanButton()
    StaticPopup_Show("DINKLEIP_LOGOUT", label)
end

local function HandleError(fields)
    local message = fields[3] or "The server rejected that progression request."
    Print(message)

    if DIP.frame and DIP.frame.messageText then
        DIP.frame.messageText:SetText(message)
    end

    UpdateUI()
    UpdateTitanButton()
end

local function HandleAddonMessage(prefix, message, channel, sender)
    if prefix ~= PREFIX then
        return
    end

    local playerName = UnitName("player")
    if sender and playerName then
        local senderName = string.match(sender, "^([^%-]+)") or sender
        if senderName ~= playerName then
            return
        end
    end

    local fields = Split(message, "|")
    local command = fields[1]
    if command == "STATE" then
        HandleState(fields)
    elseif command == "OK" then
        HandleOk(fields)
    elseif command == "ERR" then
        HandleError(fields)
    end
end

SLASH_DINKLEIP1 = "/dinkleip"
SLASH_DINKLEIP2 = "/dip"
SlashCmdList.DINKLEIP = function(message)
    message = string.lower(message or "")
    if message == "refresh" or message == "status" then
        CreateMainFrame():Show()
        SendRequest("STATUS")
        return
    elseif message == "reset" then
        local db = GetDB()
        db.point = nil
        db.relativePoint = nil
        db.x = nil
        db.y = nil
        db.scale = 1
        if DIP.frame then
            DIP.frame:ClearAllPoints()
            DIP.frame:SetPoint("CENTER", UIParent, "CENTER", 0, 30)
            DIP.frame:SetScale(1)
            UpdateScaleText()
        end
        return
    end

    ToggleFrame()
end

DIP:RegisterEvent("PLAYER_LOGIN")
DIP:RegisterEvent("ADDON_LOADED")
DIP:RegisterEvent("CHAT_MSG_ADDON")
DIP:SetScript("OnEvent", function(_, event, ...)
    if event == "PLAYER_LOGIN" then
        if RegisterAddonMessagePrefix then
            RegisterAddonMessagePrefix(PREFIX)
        end
        CreateMainFrame()
        CreatePaperDollLauncher()
        EnsureTitanButton()
        SendRequest("STATUS")
        return
    end

    if event == "ADDON_LOADED" then
        local name = ...
        if name == ADDON_NAME then
            GetDB()
        end
        if name == "Titan" or name == ADDON_NAME then
            EnsureTitanButton()
        end
        if name == "Blizzard_CharacterUI" or name == ADDON_NAME then
            CreatePaperDollLauncher()
        end
        return
    end

    if event == "CHAT_MSG_ADDON" then
        HandleAddonMessage(...)
    end
end)
