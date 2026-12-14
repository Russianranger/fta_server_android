local ADDON_NAME, ns = ...

local UI = {
    activeTab = "battle",
    selectedSpecies = nil,
    collectionPage = 1,
    collectionPageSize = 5,
    pickerRows = {},
    pickerPage = 1,
    logLines = {},
    captureLogBuffer = {},
    visualHP = { P = 0, E = 0 },
    visualMP = { P = 0, E = 0 },
}
ns.UI = UI

local BACKDROP = {
    bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
    tile = true,
    tileSize = 16,
    edgeSize = 12,
    insets = { left = 3, right = 3, top = 3, bottom = 3 },
}

local BUTTON_BACKDROP = {
    bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
    edgeFile = "Interface\\Buttons\\WHITE8X8",
    tile = true,
    tileSize = 8,
    edgeSize = 1,
    insets = { left = 1, right = 1, top = 1, bottom = 1 },
}

local function SetSize(object, width, height)
    object:SetWidth(width)
    object:SetHeight(height)
end

local function Clamp(value, minimum, maximum)
    value = tonumber(value) or minimum
    if value < minimum then return minimum end
    if value > maximum then return maximum end
    return value
end

local function ReviveSecondsRemaining(owned)
    if not owned or (tonumber(owned.hp) or 0) > 0 or not owned.reviveReadyAt then return 0 end
    return math.max(0, math.ceil(owned.reviveReadyAt - GetTime()))
end

local function FormatReviveTime(seconds)
    seconds = math.max(0, math.ceil(tonumber(seconds) or 0))
    return string.format("%d:%02d", math.floor(seconds / 60), seconds % 60)
end

local function SetBackdropColor(frame, color, alpha)
    frame:SetBackdropColor(color[1], color[2], color[3], alpha or color[4] or 1)
end

local function CreatePanel(parent, width, height, color)
    local frame = CreateFrame("Frame", nil, parent)
    SetSize(frame, width, height)
    frame:SetBackdrop(BACKDROP)
    SetBackdropColor(frame, color or ns.Palette.dark)
    frame:SetBackdropBorderColor(0.42, 0.60, 0.48, 1)
    return frame
end

local function CreateLabel(parent, template, text, point, relative, relativePoint, x, y)
    local label = parent:CreateFontString(nil, "OVERLAY", template or "GameFontNormal")
    label:SetPoint(point, relative or parent, relativePoint or point, x or 0, y or 0)
    label:SetText(text or "")
    return label
end

local function StyleButton(button, enabled)
    if enabled == nil then enabled = button:IsEnabled() == 1 end
    if enabled then
        button:SetBackdropColor(0.16, 0.28, 0.29, 0.98)
        button:SetBackdropBorderColor(0.64, 0.82, 0.67, 1)
        button.label:SetTextColor(0.96, 0.98, 0.82)
    else
        button:SetBackdropColor(0.09, 0.11, 0.12, 0.92)
        button:SetBackdropBorderColor(0.28, 0.31, 0.30, 1)
        button.label:SetTextColor(0.45, 0.48, 0.46)
    end
end

local function CreateButton(parent, width, height, text)
    local button = CreateFrame("Button", nil, parent)
    SetSize(button, width, height)
    button:SetBackdrop(BUTTON_BACKDROP)
    button.label = CreateLabel(button, "GameFontNormal", text or "", "CENTER")
    button.label:SetJustifyH("CENTER")
    button:SetScript("OnEnter", function(self)
        if self:IsEnabled() == 1 then
            self:SetBackdropColor(0.24, 0.40, 0.38, 1)
            self:SetBackdropBorderColor(1.00, 0.82, 0.30, 1)
        end
        if self.tooltipTitle then
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            GameTooltip:SetText(self.tooltipTitle, 1, 0.82, 0)
            if self.tooltipText then
                GameTooltip:AddLine(self.tooltipText, 1, 1, 1, true)
            end
            GameTooltip:Show()
        end
    end)
    button:SetScript("OnLeave", function(self)
        StyleButton(self)
        GameTooltip:Hide()
    end)
    button:SetScript("OnMouseDown", function(self)
        if self:IsEnabled() == 1 then
            self.label:SetPoint("CENTER", 1, -1)
        end
    end)
    button:SetScript("OnMouseUp", function(self)
        self.label:ClearAllPoints()
        self.label:SetPoint("CENTER", 0, 0)
    end)
    button.SetPocketEnabled = function(self, enabled)
        if enabled then self:Enable() else self:Disable() end
        StyleButton(self, enabled)
    end
    StyleButton(button, true)
    return button
end

local function AddPortrait(parent, size)
    local border = CreateFrame("Frame", nil, parent)
    SetSize(border, size + 8, size + 8)



    local portrait = border:CreateTexture(nil, "ARTWORK")
    SetSize(portrait, size, size)
    portrait:SetPoint("CENTER")
    portrait:SetTexCoord(0, 1, 0, 1)
    border.texture = portrait
    return border
end

local function FormatType(typeName)
    if not typeName or typeName == "" then return "Unknown" end
    return string.upper(string.sub(typeName, 1, 1)) .. string.sub(typeName, 2)
end

local EXPANSION_LABELS = { classic = "CLASSIC", tbc = "THE BURNING CRUSADE", wotlk = "WRATH OF THE LICH KING", kalimdor = "KALIMDOR", easternkingdoms = "EASTERN KINGDOMS" }
local EXPANSION_SHORT_LABELS = { classic = "CLASSIC", tbc = "TBC", wotlk = "WOTLK", kalimdor = "KALIMDOR", easternkingdoms = "EASTERN" }
local function FormatExpansion(expansion)
    return EXPANSION_LABELS[expansion] or nil
end

local function FormatExpansionShort(expansion)
    return EXPANSION_SHORT_LABELS[expansion] or nil
end

local function ShortText(value, limit)
    value = tostring(value or "")
    limit = tonumber(limit) or 18
    if string.len(value) <= limit then return value end
    return string.sub(value, 1, math.max(1, limit - 3)) .. "..."
end

local function StatusText(statuses)
    statuses = statuses or {}
    local parts = {}
    local major = ns.GetMajorStatus and ns.GetMajorStatus(statuses.major)
    if major then parts[#parts + 1] = major.short .. " " .. (tonumber(statuses.majorTurns) or 0) end
    if (tonumber(statuses.shield) or 0) > 0 then parts[#parts + 1] = "SHD " .. statuses.shield end
    if (tonumber(statuses.buff) or 0) > 0 then parts[#parts + 1] = "ATK " .. statuses.buff end
    if (tonumber(statuses.slow) or 0) > 0 then parts[#parts + 1] = "SLW " .. statuses.slow end
    if (tonumber(statuses.resist) or 0) > 0 then parts[#parts + 1] = "RES " .. statuses.resist end
    if (tonumber(statuses.stun) or 0) > 0 then parts[#parts + 1] = "STN " .. statuses.stun end
    if (tonumber(statuses.accuracyDown) or 0) > 0 then parts[#parts + 1] = "ACC- " .. statuses.accuracyDown end
    if (tonumber(statuses.attackDown) or 0) > 0 then parts[#parts + 1] = "ATK- " .. statuses.attackDown end
    if (tonumber(statuses.haste) or 0) > 0 then parts[#parts + 1] = "HST " .. statuses.haste end
    if (tonumber(statuses.emberWard) or 0) > 0 then parts[#parts + 1] = "EWR " .. statuses.emberWard end
    if (tonumber(statuses.thorns) or 0) > 0 then parts[#parts + 1] = "SPI " .. statuses.thorns end
    if (tonumber(statuses.overclock) or 0) > 0 then parts[#parts + 1] = "OVR " .. statuses.overclock end
    if (tonumber(statuses.protected) or 0) > 0 then parts[#parts + 1] = "PRT" end
    if (tonumber(statuses.evading) or 0) > 0 then parts[#parts + 1] = "EVA" end
    return #parts > 0 and table.concat(parts, "  ") or "READY"
end

local function ApplyStatusTint(texture, statuses)
    if not texture then return end
    local major = ns.GetMajorStatus and ns.GetMajorStatus(statuses and statuses.major)
    if major then
        texture:SetVertexColor(0.72 + major.color[1] * 0.28, 0.72 + major.color[2] * 0.28, 0.72 + major.color[3] * 0.28, 1)
    else
        texture:SetVertexColor(1, 1, 1, 1)
    end
end

local function CreateUnitCard(parent, anchor, x, y)
    local card = CreatePanel(parent, 270, 98, ns.Palette.paper)
    card:SetPoint(anchor, parent, anchor, x, y)
    card:SetBackdropBorderColor(0.06, 0.10, 0.10, 1)
    card.name = CreateLabel(card, "GameFontNormalLarge", "--", "TOPLEFT", card, "TOPLEFT", 66, -8)
    card.name:SetTextColor(0.96, 0.80, 0.25)
    card.level = CreateLabel(card, "GameFontNormal", "Lv. --", "TOPRIGHT", card, "TOPRIGHT", -12, -11)
    card.level:SetTextColor(0.80, 0.96, 0.84)
    card.hpBar = CreateFrame("StatusBar", nil, card)
    SetSize(card.hpBar, 190, 13)
    card.hpBar:SetPoint("TOPLEFT", card, "TOPLEFT", 66, -36)
    card.hpBar:SetStatusBarTexture("Interface\\TargetingFrame\\UI-StatusBar")
    card.hpBar:SetStatusBarColor(0.25, 0.74, 0.30)
    card.hpBar:SetMinMaxValues(0, 1)
    card.hpBar:SetValue(0)
    card.hpBar.bg = card.hpBar:CreateTexture(nil, "BACKGROUND")
    card.hpBar.bg:SetAllPoints(card.hpBar)
    card.hpBar.bg:SetTexture("Interface\\Buttons\\WHITE8X8")
    card.hpBar.bg:SetVertexColor(0.08, 0.10, 0.08, 0.85)
    card.hpText = CreateLabel(card.hpBar, "GameFontHighlightSmall", "0 / 0", "CENTER")
    card.mpBar = CreateFrame("StatusBar", nil, card)
    SetSize(card.mpBar, 190, 10)
    card.mpBar:SetPoint("TOPLEFT", card.hpBar, "BOTTOMLEFT", 0, -3)
    card.mpBar:SetStatusBarTexture("Interface\\TargetingFrame\\UI-StatusBar")
    card.mpBar:SetStatusBarColor(0.22, 0.55, 0.98)
    card.mpBar:SetMinMaxValues(0, 1)
    card.mpBar:SetValue(0)
    card.mpBar.bg = card.mpBar:CreateTexture(nil, "BACKGROUND")
    card.mpBar.bg:SetAllPoints(card.mpBar)
    card.mpBar.bg:SetTexture("Interface\\Buttons\\WHITE8X8")
    card.mpBar.bg:SetVertexColor(0.06, 0.09, 0.16, 0.90)
    card.mpText = CreateLabel(card.mpBar, "GameFontHighlightSmall", "MP 0 / 0", "CENTER")
    card.status = CreateLabel(card, "GameFontNormalSmall", "READY", "BOTTOMLEFT", card, "BOTTOMLEFT", 66, 7)
    card.status:SetTextColor(0.32, 0.92, 0.42)
    card.typeIcon = card:CreateTexture(nil, "ARTWORK")
    SetSize(card.typeIcon, 38, 38)
    card.typeIcon:SetPoint("LEFT", card, "LEFT", 14, 5)
    card.typeIcon:SetTexCoord(0, 1, 0, 1)
    card.statusIcon = card:CreateTexture(nil, "OVERLAY")
    SetSize(card.statusIcon, 18, 18)
    card.statusIcon:SetPoint("BOTTOMRIGHT", card, "BOTTOMRIGHT", -10, 5)
    card.statusIcon:Hide()
    return card
end

local function UpdateUnitCard(card, unit, displayHP, displayMP)
    if not unit then
        card:Hide()
        return
    end
    card:Show()
    local species = ns.GetCreature(unit.id)
    local hp = Clamp(displayHP == nil and unit.hp or displayHP, 0, tonumber(unit.maxHP) or 1)
    local maximum = math.max(1, tonumber(unit.maxHP) or 1)
    local manaMaximum = math.max(1, tonumber(unit.maxMP) or 1)
    local mana = Clamp(displayMP == nil and unit.mp or displayMP, 0, manaMaximum)
    card.name:SetText(species and species.name or unit.id or "Unknown")
    card.level:SetText("Lv. " .. tostring(unit.level or 1))
    card.typeIcon:SetTexture(ns.GetTypeIcon(species and species.type or unit.type))
    card.hpBar:SetMinMaxValues(0, maximum)
    card.hpBar:SetValue(hp)
    local ratio = hp / maximum
    if ratio > 0.55 then
        card.hpBar:SetStatusBarColor(0.24, 0.72, 0.29)
    elseif ratio > 0.25 then
        card.hpBar:SetStatusBarColor(0.95, 0.72, 0.16)
    else
        card.hpBar:SetStatusBarColor(0.88, 0.22, 0.18)
    end
    card.hpText:SetText(math.floor(hp + 0.5) .. " / " .. maximum)
    card.mpBar:SetMinMaxValues(0, manaMaximum)
    card.mpBar:SetValue(mana)
    card.mpText:SetText("MP " .. math.floor(mana + 0.5) .. " / " .. manaMaximum)
    local statusText = StatusText(unit.statuses)
    card.status:SetText(statusText)
    if statusText == "READY" then
        card.status:SetTextColor(0.32, 0.92, 0.42)
    else
        local major = ns.GetMajorStatus and ns.GetMajorStatus(unit.statuses and unit.statuses.major)
        if major then
            card.status:SetTextColor(major.color[1], major.color[2], major.color[3])
            card.statusIcon:SetTexture(major.icon)
            card.statusIcon:Show()
        else
            card.status:SetTextColor(1.00, 0.64, 0.22)
            card.statusIcon:Hide()
        end
    end
    if statusText == "READY" then card.statusIcon:Hide() end
end

local function MoveCost(move, unitOrLevel)
    local level = type(unitOrLevel) == "table" and unitOrLevel.level or unitOrLevel
    if ns.GetMoveManaCost then return ns.GetMoveManaCost(move, level) end
    return math.max(0, tonumber(move and move.manaCost) or 0)
end

local function HasAffordableMove(unit)
    if not unit or not unit.moves then return false end
    for _, moveId in ipairs(unit.moves) do
        local move = ns.GetMove(moveId)
        if move and (tonumber(unit.mp) or 0) >= MoveCost(move, unit) then return true end
    end
    return false
end
local function CreateBattlePage(frame)
    local page = CreateFrame("Frame", nil, frame.content)
    page:SetAllPoints(frame.content)
    frame.pages.battle = page

    local scene = CreatePanel(page, 830, 332, ns.Palette.dark)
    scene:SetPoint("TOP", page, "TOP", 0, -5)
    if scene.SetClipsChildren then
        scene:SetClipsChildren(true)
    end
    page.scene = scene

    scene.background = scene:CreateTexture(nil, "BACKGROUND")
    scene.background:SetAllPoints(scene)
    local battlefieldTexture, battlefieldZone, _, battlefieldFallback = ns.GetBattlefieldBackground()
    scene.background:SetTexture(battlefieldTexture)
    scene.background:SetTexCoord(0, 1, 0, 1)
    scene.background:SetVertexColor(1, 1, 1, 1)
    scene.backgroundPath = battlefieldTexture
    scene.backgroundZone = battlefieldZone
    scene.backgroundFallback = battlefieldFallback

    scene.shade = scene:CreateTexture(nil, "BORDER")
    scene.shade:SetAllPoints(scene)
    scene.shade:SetTexture("Interface\\Buttons\\WHITE8X8")
    scene.shade:SetVertexColor(0.02, 0.05, 0.07, 0.22)

    page.playerShadow = scene:CreateTexture(nil, "ARTWORK")
    SetSize(page.playerShadow, 180, 28)
    page.playerShadow:SetPoint("BOTTOMLEFT", scene, "BOTTOMLEFT", 52, 28)
    page.playerShadow:SetTexture("Interface\\Buttons\\WHITE8X8")
    page.playerShadow:SetVertexColor(0, 0, 0, 0.35)

    page.enemyShadow = scene:CreateTexture(nil, "ARTWORK")
    SetSize(page.enemyShadow, 160, 26)
    page.enemyShadow:SetPoint("TOPRIGHT", scene, "TOPRIGHT", -56, -142)
    page.enemyShadow:SetTexture("Interface\\Buttons\\WHITE8X8")
    page.enemyShadow:SetVertexColor(0, 0, 0, 0.32)

    page.playerSprite = scene:CreateTexture(nil, "OVERLAY")
    SetSize(page.playerSprite, 194, 194)
    page.playerSprite:SetPoint("BOTTOMLEFT", scene, "BOTTOMLEFT", 62, 14)
    -- Source portraits stay consistently left-facing in the collection and
    -- trainer. Battle placement is different: mirror only the left-side Pal
    -- so both combatants face inward toward their opponent.
    page.playerSprite:SetTexCoord(1, 0, 0, 1)

    page.enemySprite = scene:CreateTexture(nil, "OVERLAY")
    SetSize(page.enemySprite, 172, 172)
    page.enemySprite:SetPoint("BOTTOMRIGHT", scene, "BOTTOMRIGHT", -62, 14)
    page.enemySprite:SetTexCoord(0, 1, 0, 1)

    page.playerCard = CreateUnitCard(scene, "TOPLEFT", 18, -17)
    page.enemyCard = CreateUnitCard(scene, "TOPRIGHT", -18, -17)

    page.turnTimer = CreatePanel(scene, 132, 45, ns.Palette.ink)
    page.turnTimer:SetPoint("TOP", scene, "TOP", 0, -17)
    page.turnTimer:SetBackdropBorderColor(0.50, 0.78, 0.62, 1)
    page.turnTimer.text = CreateLabel(page.turnTimer, "GameFontNormal", "TURN 15.0s", "TOP", page.turnTimer, "TOP", 0, -6)
    page.turnTimer.bar = CreateFrame("StatusBar", nil, page.turnTimer)
    SetSize(page.turnTimer.bar, 112, 8)
    page.turnTimer.bar:SetPoint("BOTTOM", page.turnTimer, "BOTTOM", 0, 7)
    page.turnTimer.bar:SetStatusBarTexture("Interface\\TargetingFrame\\UI-StatusBar")
    page.turnTimer.bar:SetStatusBarColor(0.28, 0.86, 0.43)
    page.turnTimer.bar:SetMinMaxValues(0, 15)
    page.turnTimer.bar:SetValue(15)
    page.turnTimer.bar.bg = page.turnTimer.bar:CreateTexture(nil, "BACKGROUND")
    page.turnTimer.bar.bg:SetAllPoints(page.turnTimer.bar)
    page.turnTimer.bar.bg:SetTexture("Interface\\Buttons\\WHITE8X8")
    page.turnTimer.bar.bg:SetVertexColor(0.05, 0.08, 0.07, 0.92)
    page.turnTimer:Hide()

    page.scenePrompt = CreateLabel(scene, "GameFontNormalLarge", "Choose a starter, then begin an encounter.", "CENTER", scene, "CENTER", 0, 0)
    page.scenePrompt:SetTextColor(1, 0.90, 0.42)

    page.teamButtons = {}
    for slot = 1, 5 do
        local button = CreateButton(scene, 54, 36, tostring(slot))
        button:SetPoint("BOTTOM", scene, "BOTTOM", -112 + ((slot - 1) * 56), 6)
        button.slot = slot
        button:SetScript("OnClick", function(self)
            if ns.Controller then ns.Controller:SwapPal(self.slot) end
        end)
        page.teamButtons[slot] = button
    end

    page.logPanel = CreatePanel(page, 830, 48, ns.Palette.ink)
    page.logPanel:SetPoint("TOP", page, "TOP", 0, -343)
    page.logText = CreateLabel(page.logPanel, "GameFontHighlightSmall", "PocketPals is ready.", "TOPLEFT", page.logPanel, "TOPLEFT", 11, -7)
    page.logText:SetWidth(808)
    page.logText:SetHeight(34)
    page.logText:SetJustifyH("LEFT")
    page.logText:SetJustifyV("TOP")

    page.moveButtons = {}
    for index = 1, 4 do
        local column = (index - 1) % 2
        local row = math.floor((index - 1) / 2)
        local button = CreateButton(page, 245, 55, "--")
        button:SetPoint("BOTTOMLEFT", page, "BOTTOMLEFT", 9 + column * 253, 50 + (1 - row) * 61)
        button.slot = index
        button:SetScript("OnClick", function(self)
            if ns.Controller then ns.Controller:UseMove(self.slot) end
        end)
        button:SetScript("OnEnter", function(self)
            if self:IsEnabled() == 1 then
                self:SetBackdropColor(0.24, 0.40, 0.38, 1)
                self:SetBackdropBorderColor(1.00, 0.82, 0.30, 1)
            end
            local move = ns.GetMove(self.moveId)
            if move then
                local battle = ns.Controller and ns.Controller:GetBattle()
                local speciesId = battle and battle.player and battle.player.id
                local progression, learnLevel = ns.GetMoveProgression(self.moveId, speciesId)
                GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
                GameTooltip:SetText(move.name, 1, 0.82, 0)
                GameTooltip:AddLine(move.description or "", 1, 1, 1, true)
                GameTooltip:AddLine(progression.name .. " technique  |  Learned at " .. learnLevel, 1.00, 0.76, 0.28)
                GameTooltip:AddLine(FormatType(move.type) .. "  |  " .. string.upper(move.category), 0.65, 0.85, 1)
                if move.power then GameTooltip:AddLine("Effective power: " .. ns.GetEffectiveMovePower(self.moveId, speciesId) .. " (base " .. move.power .. ")", 0.8, 0.8, 0.8) end
                GameTooltip:AddLine("MP Cost: " .. MoveCost(move, battle and battle.player), 0.35, 0.68, 1.0)
                GameTooltip:AddLine("Accuracy: " .. (move.accuracy or 100) .. "%", 0.8, 0.8, 0.8)
                GameTooltip:Show()
            end
        end)
        page.moveButtons[index] = button
    end

    page.wildButton = CreateButton(page, 128, 35, "Wild Pal")
    page.wildButton:SetPoint("TOPLEFT", page, "TOPLEFT", 525, -398)
    page.wildButton:SetScript("OnClick", function() if ns.Controller then ns.Controller:StartWild() end end)
    page.trainerButton = CreateButton(page, 128, 35, "Trainer")
    page.trainerButton:SetPoint("LEFT", page.wildButton, "RIGHT", 6, 0)
    page.trainerButton:SetScript("OnClick", function() if ns.Controller then ns.Controller:StartTrainer() end end)
    page.duelButton = CreateButton(page, 262, 35, "Challenge Target")
    page.duelButton:SetPoint("TOPLEFT", page.wildButton, "BOTTOMLEFT", 0, -6)
    page.duelButton.tooltipTitle = "PvP Challenge"
    page.duelButton.tooltipText = "Select a nearby player and challenge them. PvP requires the PocketPals server module."
    page.duelButton:SetScript("OnClick", function() if ns.Controller then ns.Controller:ChallengeTarget() end end)
    page.healthPotionButton = CreateButton(page, 128, 35, "Health Item")
    page.healthPotionButton:SetPoint("TOPLEFT", page.duelButton, "BOTTOMLEFT", 0, -6)
    page.healthPotionButton.tooltipTitle = "Use Health Potion"
    page.healthPotionButton.tooltipText = "Opens your eligible bag potions so you can choose the exact item consumed for this turn."
    page.healthPotionButton:SetScript("OnClick", function() if ns.Controller then ns.Controller:UsePotion("HEALTH") end end)
    page.manaPotionButton = CreateButton(page, 128, 35, "Mana Item")
    page.manaPotionButton:SetPoint("LEFT", page.healthPotionButton, "RIGHT", 6, 0)
    page.manaPotionButton.tooltipTitle = "Use Mana Potion"
    page.manaPotionButton.tooltipText = "Opens your eligible bag potions so you can choose the exact item consumed for this turn."
    page.manaPotionButton:SetScript("OnClick", function() if ns.Controller then ns.Controller:UsePotion("MANA") end end)
    page.captureButton = CreateButton(page, 128, 35, "Capture")
    page.captureButton:SetPoint("TOPLEFT", page.healthPotionButton, "BOTTOMLEFT", 0, -6)
    page.captureButton.tooltipTitle = "Capture Seal"
    page.captureButton.tooltipText = "Capture a weakened wild pal. Lower health and status effects improve the chance."
    page.captureButton:SetScript("OnClick", function() if ns.Controller then ns.Controller:Capture() end end)
    page.forfeitButton = CreateButton(page, 128, 35, "Forfeit")
    page.forfeitButton:SetPoint("LEFT", page.captureButton, "RIGHT", 6, 0)
    page.forfeitButton:SetScript("OnClick", function() if ns.Controller then ns.Controller:Forfeit() end end)

    page.prompt = CreateLabel(page, "GameFontHighlightSmall", "Choose an encounter or select a move.", "BOTTOMLEFT", page, "BOTTOMLEFT", 12, 20)
    page.prompt:SetWidth(780)
    page.prompt:SetJustifyH("LEFT")

    return page
end

local function CreateCollectionPage(frame)
    local page = CreateFrame("Frame", nil, frame.content)
    page:SetAllPoints(frame.content)
    page:Hide()
    frame.pages.collection = page

    local list = CreatePanel(page, 358, 548, ns.Palette.dark)
    list:SetPoint("TOPLEFT", page, "TOPLEFT", 6, -6)
    page.rows = {}
    for index = 1, UI.collectionPageSize do
        local row = CreateButton(list, 328, 84, "")
        row:SetPoint("TOPLEFT", list, "TOPLEFT", 14, -12 - ((index - 1) * 91))
        row.label:Hide()
        row.portrait = AddPortrait(row, 58)
        row.portrait:SetPoint("LEFT", row, "LEFT", 10, 0)
        row.name = CreateLabel(row, "GameFontNormalLarge", "", "TOPLEFT", row, "TOPLEFT", 82, -13)
        row.name:SetTextColor(0.96, 0.80, 0.25)
        row.typeText = CreateLabel(row, "GameFontHighlightSmall", "", "TOPLEFT", row.name, "BOTTOMLEFT", 0, -5)
        row.level = CreateLabel(row, "GameFontNormal", "LOCKED", "BOTTOMLEFT", row, "BOTTOMLEFT", 82, 12)
        row.activeMark = CreateLabel(row, "GameFontNormal", "ACTIVE", "RIGHT", row, "RIGHT", -12, 0)
        row.activeMark:SetTextColor(1, 0.80, 0.25)
        row:SetScript("OnClick", function(self)
            if self.speciesId then
                UI.selectedSpecies = self.speciesId
                UI:RefreshCollection()
            end
        end)
        page.rows[index] = row
    end
    page.previous = CreateButton(list, 62, 30, "<")
    page.previous:SetPoint("BOTTOMLEFT", list, "BOTTOMLEFT", 14, 10)
    page.previous:SetScript("OnClick", function()
        UI.collectionPage = math.max(1, UI.collectionPage - 1)
        UI:RefreshCollection()
    end)
    page.pageText = CreateLabel(list, "GameFontNormal", "Page 1 / 1", "BOTTOM", list, "BOTTOM", 0, 18)
    page.next = CreateButton(list, 62, 30, ">")
    page.next:SetPoint("BOTTOMRIGHT", list, "BOTTOMRIGHT", -14, 10)
    page.next:SetScript("OnClick", function()
        local pages = math.max(1, math.ceil(#ns.GetCreatureIds() / UI.collectionPageSize))
        UI.collectionPage = math.min(pages, UI.collectionPage + 1)
        UI:RefreshCollection()
    end)

    local details = CreatePanel(page, 458, 548, ns.Palette.dark)
    details:SetPoint("TOPRIGHT", page, "TOPRIGHT", -6, -6)
    details:SetBackdropBorderColor(0.06, 0.10, 0.10, 1)
    page.details = details
    details.portrait = AddPortrait(details, 116)
    details.portrait:SetPoint("TOP", details, "TOP", 0, -18)
    details.healthButton = CreateButton(details, 120, 31, "Health Item")
    details.healthButton:SetPoint("TOPLEFT", details, "TOPLEFT", 18, -54)
    details.healthButton.tooltipTitle = "Restore Pal Health"
    details.healthButton:SetScript("OnClick", function()
        if ns.Controller and UI.selectedSpecies then ns.Controller:UsePotion("HEALTH", UI.selectedSpecies) end
    end)
    details.healthResource = CreateLabel(details, "GameFontHighlightSmall", "HP -- / --", "TOP", details.healthButton, "BOTTOM", 0, -3)
    details.healthResource:SetTextColor(0.42, 1.00, 0.56)
    details.manaButton = CreateButton(details, 120, 31, "Mana Item")
    details.manaButton:SetPoint("TOPRIGHT", details, "TOPRIGHT", -18, -54)
    details.manaButton.tooltipTitle = "Restore Pal Mana"
    details.manaButton:SetScript("OnClick", function()
        if ns.Controller and UI.selectedSpecies then ns.Controller:UsePotion("MANA", UI.selectedSpecies) end
    end)
    details.manaResource = CreateLabel(details, "GameFontHighlightSmall", "MP -- / --", "TOP", details.manaButton, "BOTTOM", 0, -3)
    details.manaResource:SetTextColor(0.44, 0.76, 1.00)
    details.name = CreateLabel(details, "GameFontNormalHuge", "Select a Pal", "TOP", details.portrait, "BOTTOM", 0, -10)
    details.name:SetTextColor(0.96, 0.80, 0.25)
    details.typeText = CreateLabel(details, "GameFontNormal", "", "TOP", details.name, "BOTTOM", 0, -6)
    details.typeText:SetTextColor(0.45, 0.84, 1.00)
    details.description = CreateLabel(details, "GameFontHighlight", "", "TOP", details.typeText, "BOTTOM", 0, -10)
    details.description:SetWidth(394)
    details.description:SetHeight(40)
    details.description:SetJustifyH("CENTER")
    details.description:SetJustifyV("TOP")
    details.description:SetTextColor(0.86, 0.94, 0.88)
    details.stats = CreateLabel(details, "GameFontNormal", "", "TOPLEFT", details, "TOPLEFT", 46, -248)
    details.stats:SetTextColor(0.76, 0.93, 0.82)
    details.moves = CreateLabel(details, "GameFontNormal", "", "TOPRIGHT", details, "TOPRIGHT", -38, -248)
    details.moves:SetWidth(190)
    details.moves:SetJustifyH("LEFT")
    details.moves:SetTextColor(0.72, 0.86, 1.00)
    details.passiveTitle = CreateLabel(details, "GameFontNormal", "PASSIVE", "TOPLEFT", details, "TOPLEFT", 22, -334)
    details.passiveTitle:SetWidth(246)
    details.passiveTitle:SetJustifyH("LEFT")
    details.passiveTitle:SetTextColor(0.85, 0.75, 1.00)
    details.passive = CreateLabel(details, "GameFontHighlightSmall", "", "TOPLEFT", details.passiveTitle, "BOTTOMLEFT", 0, -3)
    details.passive:SetWidth(246)
    details.passive:SetHeight(44)
    details.passive:SetJustifyH("LEFT")
    details.passive:SetJustifyV("TOP")
    details.passive:SetTextColor(0.85, 0.75, 1.00)
    details.evolutionTitle = CreateLabel(details, "GameFontNormal", "EVOLUTIONS", "TOPLEFT", details, "TOPLEFT", 286, -334)
    details.evolutionTitle:SetWidth(150)
    details.evolutionTitle:SetJustifyH("LEFT")
    details.evolutionTitle:SetTextColor(1.00, 0.82, 0.28)
    details.evolutionText = CreateLabel(details, "GameFontHighlightSmall", "", "TOPLEFT", details.evolutionTitle, "BOTTOMLEFT", 0, -3)
    details.evolutionText:SetWidth(150)
    details.evolutionText:SetHeight(44)
    details.evolutionText:SetJustifyH("LEFT")
    details.evolutionText:SetJustifyV("TOP")
    details.evolutionText:SetTextColor(1.00, 0.82, 0.28)
    details.gearTitle = CreateLabel(details, "GameFontNormal", "PET EQUIPMENT", "TOP", details, "TOP", 0, -400)
    details.gearTitle:SetTextColor(0.96, 0.80, 0.25)
    details.gearButtons = {}
    for index, slot in ipairs(ns.GearSlots or {}) do
        local button = CreateButton(details, 132, 34, slot.name .. ": Empty")
        button:SetPoint("TOPLEFT", details, "TOPLEFT", 17 + ((index - 1) * 140), -419)
        button.slotToken = slot.token
        button.tooltipTitle = slot.name .. " slot"
        button.tooltipText = slot.role
        button:SetScript("OnClick", function(self)
            if ns.Controller and UI.selectedSpecies then
                ns.Controller:RequestGearItems(UI.selectedSpecies, self.slotToken)
            end
        end)
        details.gearButtons[index] = button
    end
    details.activeButton = CreateButton(details, 196, 30, "Make Active")
    details.activeButton:SetPoint("BOTTOMLEFT", details, "BOTTOMLEFT", 17, 8)
    details.activeButton:SetScript("OnClick", function()
        if ns.Controller and UI.selectedSpecies then ns.Controller:SetActive(UI.selectedSpecies) end
    end)
    details.teamButtons = {}
    for slot = 1, 5 do
        local button = CreateButton(details, 78, 26, "Team " .. slot)
        button:SetPoint("BOTTOMLEFT", details, "BOTTOMLEFT", 18 + ((slot - 1) * 84), 42)
        button.slot = slot
        button:SetScript("OnClick", function(self)
            if ns.Controller and UI.selectedSpecies then ns.Controller:SetTeamSlot(self.slot, UI.selectedSpecies) end
        end)
        details.teamButtons[slot] = button
    end
    details.evolveButton = CreateButton(details, 196, 30, "Evolution Unavailable")
    details.evolveButton:SetPoint("BOTTOMRIGHT", details, "BOTTOMRIGHT", -17, 8)
    details.evolveButton.tooltipTitle = "Evolution"
    details.evolveButton:SetScript("OnClick", function()
        if not ns.Controller or not UI.selectedSpecies then return end
        local profile = ns.Controller:GetProfile() or { owned = {} }
        local owned = profile.owned and profile.owned[UI.selectedSpecies]
        local currentSpeciesId = ns.GetDisplaySpeciesId and ns.GetDisplaySpeciesId(UI.selectedSpecies, owned) or UI.selectedSpecies
        local choices = ns.GetEvolutions and ns.GetEvolutions(currentSpeciesId) or {}
        if #choices > 1 then
            UI:ShowEvolutionChoices(UI.selectedSpecies)
        elseif choices[1] then
            ns.Controller:Evolve(UI.selectedSpecies, choices[1].to)
        end
    end)
    return page
end

local function CreateCheckButton(parent, labelText, y, onClick)
    local button = CreateFrame("CheckButton", nil, parent, "UICheckButtonTemplate")
    SetSize(button, 26, 26)
    button:SetPoint("TOPLEFT", parent, "TOPLEFT", 28, y)
    button.text = CreateLabel(button, "GameFontHighlight", labelText, "LEFT", button, "RIGHT", 4, 0)
    button:SetScript("OnClick", function(self)
        onClick(self:GetChecked() == 1)
    end)
    return button
end

local function CreateProfilePage(frame)
    local page = CreateFrame("Frame", nil, frame.content)
    page:SetAllPoints(frame.content)
    page:Hide()
    frame.pages.profile = page

    local trainer = CreatePanel(page, 512, 548, ns.Palette.dark)
    trainer:SetPoint("TOPLEFT", page, "TOPLEFT", 6, -6)
    trainer:SetBackdropBorderColor(0.06, 0.10, 0.10, 1)
    page.trainer = trainer
    trainer.title = CreateLabel(trainer, "GameFontNormalHuge", "TRAINER CARD", "TOP", trainer, "TOP", 0, -24)
    trainer.title:SetTextColor(0.96, 0.80, 0.25)
    trainer.portrait = AddPortrait(trainer, 160)
    trainer.portrait:SetPoint("TOP", trainer.title, "BOTTOM", 0, -18)
    trainer.activeName = CreateLabel(trainer, "GameFontNormalLarge", "No active pal", "TOP", trainer.portrait, "BOTTOM", 0, -14)
    trainer.activeName:SetTextColor(0.96, 0.80, 0.25)
    trainer.record = CreateLabel(trainer, "GameFontNormalLarge", "Wins 0     Losses 0", "TOP", trainer.activeName, "BOTTOM", 0, -28)
    trainer.record:SetTextColor(0.84, 0.94, 0.88)
    trainer.captures = CreateLabel(trainer, "GameFontNormal", "Captures: 0", "TOP", trainer.record, "BOTTOM", 0, -18)
    trainer.captures:SetTextColor(0.38, 0.92, 0.54)
    trainer.rank = CreateLabel(trainer, "GameFontNormal", "Rank: 1", "TOP", trainer.captures, "BOTTOM", 0, -12)
    trainer.rank:SetTextColor(0.64, 0.84, 1.00)
    trainer.seals = CreateLabel(trainer, "GameFontNormal", "Capture Seals: 0", "TOP", trainer.rank, "BOTTOM", 0, -12)
    trainer.seals:SetTextColor(0.96, 0.80, 0.25)
    trainer.pending = CreateLabel(trainer, "GameFontNormal", "Pending moves: 0", "TOP", trainer.seals, "BOTTOM", 0, -12)
    trainer.pending:SetTextColor(0.90, 0.72, 1.00)
    trainer.mode = CreateLabel(trainer, "GameFontHighlightSmall", "", "BOTTOM", trainer, "BOTTOM", 0, 20)
    trainer.mode:SetTextColor(0.72, 0.92, 0.78)

    local settings = CreatePanel(page, 304, 548, ns.Palette.dark)
    settings:SetPoint("TOPRIGHT", page, "TOPRIGHT", -6, -6)
    page.settings = settings
    settings.title = CreateLabel(settings, "GameFontNormalLarge", "SETTINGS", "TOP", settings, "TOP", 0, -24)
    settings.title:SetTextColor(0.96, 0.80, 0.25)
    settings.sound = CreateCheckButton(settings, "Play battle sounds", -72, function(value)
        if ns.Controller then ns.Controller:SetSetting("sound", value) end
    end)
    settings.launcher = CreateCheckButton(settings, "Show character launcher", -114, function(value)
        if ns.Controller then ns.Controller:SetSetting("showLauncher", value) end
    end)
    settings.practice = CreateCheckButton(settings, "Use practice fallback", -156, function(value)
        if ns.Controller then ns.Controller:SetSetting("practiceFallback", value) end
    end)
    settings.sound.text:SetTextColor(0.88, 0.96, 0.90)
    settings.launcher.text:SetTextColor(0.88, 0.96, 0.90)
    settings.practice.text:SetTextColor(0.88, 0.96, 0.90)
    settings.scaleLabel = CreateLabel(settings, "GameFontHighlight", "Window scale", "TOPLEFT", settings, "TOPLEFT", 30, -210)
    settings.scaleLabel:SetTextColor(0.72, 0.86, 1.00)
    settings.scaleDown = CreateButton(settings, 48, 32, "-")
    settings.scaleDown:SetPoint("TOPLEFT", settings, "TOPLEFT", 30, -240)
    settings.scaleValue = CreateLabel(settings, "GameFontNormalLarge", "100%", "LEFT", settings.scaleDown, "RIGHT", 30, 0)
    settings.scaleUp = CreateButton(settings, 48, 32, "+")
    settings.scaleUp:SetPoint("LEFT", settings.scaleValue, "RIGHT", 30, 0)
    settings.scaleDown:SetScript("OnClick", function() if ns.Controller then ns.Controller:AdjustScale(-0.05) end end)
    settings.scaleUp:SetScript("OnClick", function() if ns.Controller then ns.Controller:AdjustScale(0.05) end end)
    settings.sync = CreateButton(settings, 240, 38, "Refresh from Server")
    settings.sync:SetPoint("TOP", settings, "TOP", 0, -326)
    settings.sync:SetScript("OnClick", function() if ns.Controller then ns.Controller:RefreshProfile() end end)
    settings.reconnect = CreateButton(settings, 240, 38, "Retry Connection")
    settings.reconnect:SetPoint("TOP", settings.sync, "BOTTOM", 0, -10)
    settings.reconnect:SetScript("OnClick", function() if ns.Protocol then ns.Protocol:Hello() end end)
    settings.note = CreateLabel(settings, "GameFontHighlightSmall", "Only these interface preferences are saved.\nPet progression always comes from the server.", "BOTTOM", settings, "BOTTOM", 0, 24)
    settings.note:SetWidth(250)
    settings.note:SetJustifyH("CENTER")
    return page
end

local function CreateStarterOverlay(frame)
    local overlay = CreateFrame("Frame", nil, frame)
    overlay:SetPoint("TOPLEFT", frame, "TOPLEFT", 12, -84)
    overlay:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -12, 12)
    overlay:SetFrameLevel(frame:GetFrameLevel() + 40)
    overlay:SetBackdrop(BACKDROP)
    overlay:SetBackdropColor(0.025, 0.045, 0.055, 0.98)
    overlay:SetBackdropBorderColor(0.90, 0.78, 0.28, 1)
    overlay:EnableMouse(true)
    overlay.title = CreateLabel(overlay, "GameFontNormalHuge", "CHOOSE YOUR FIRST PAL", "TOP", overlay, "TOP", 0, -32)
    overlay.subtitle = CreateLabel(overlay, "GameFontHighlight", "Choose one of the five league starters. More species can be captured later.", "TOP", overlay.title, "BOTTOM", 0, -10)
    overlay.cards = {}
    for index, speciesId in ipairs(ns.GetStarterIds()) do
        local species = ns.GetCreature(speciesId)
        local card = CreateButton(overlay, 150, 330, "")
        card:SetPoint("TOPLEFT", overlay, "TOPLEFT", 27 + ((index - 1) * 162), -116)
        card.label:Hide()
        card.speciesId = speciesId
        card.portrait = AddPortrait(card, 120)
        card.portrait:SetPoint("TOP", card, "TOP", 0, -16)
        card.portrait.texture:SetTexture(ns.GetAsset(species.portrait))
        card.name = CreateLabel(card, "GameFontNormalLarge", species.name, "TOP", card.portrait, "BOTTOM", 0, -15)
        card.typeText = CreateLabel(card, "GameFontHighlightSmall", FormatType(species.type), "TOP", card.name, "BOTTOM", 0, -6)
        card.description = CreateLabel(card, "GameFontHighlightSmall", species.description, "TOP", card.typeText, "BOTTOM", 0, -13)
        card.description:SetWidth(128)
        card.description:SetHeight(78)
        card.description:SetJustifyH("CENTER")
        card.description:SetJustifyV("TOP")
        card.choose = CreateLabel(card, "GameFontNormal", "CHOOSE", "BOTTOM", card, "BOTTOM", 0, 18)
        card:SetScript("OnClick", function(self)
            if ns.Controller then ns.Controller:ChooseStarter(self.speciesId) end
        end)
        overlay.cards[index] = card
    end
    overlay.help = CreateLabel(overlay, "GameFontHighlightSmall", "Practice starters last until logout. Server starters and progression are persistent.", "BOTTOM", overlay, "BOTTOM", 0, 30)
    frame.starterOverlay = overlay
    return overlay
end

local function CreateInviteOverlay(frame)
    local overlay = CreateFrame("Frame", nil, frame)
    SetSize(overlay, 440, 220)
    overlay:SetPoint("CENTER")
    overlay:SetFrameLevel(frame:GetFrameLevel() + 60)
    overlay:SetBackdrop(BACKDROP)
    overlay:SetBackdropColor(0.04, 0.08, 0.09, 0.99)
    overlay:SetBackdropBorderColor(1, 0.80, 0.26, 1)
    overlay:EnableMouse(true)
    overlay:Hide()
    overlay.title = CreateLabel(overlay, "GameFontNormalHuge", "BATTLE CHALLENGE!", "TOP", overlay, "TOP", 0, -28)
    overlay.text = CreateLabel(overlay, "GameFontHighlight", "", "TOP", overlay.title, "BOTTOM", 0, -22)
    overlay.text:SetWidth(380)
    overlay.accept = CreateButton(overlay, 160, 40, "Accept")
    overlay.accept:SetPoint("BOTTOMLEFT", overlay, "BOTTOMLEFT", 45, 30)
    overlay.accept:SetScript("OnClick", function() if ns.Controller then ns.Controller:AcceptOffer(overlay.offerId) end end)
    overlay.decline = CreateButton(overlay, 160, 40, "Decline")
    overlay.decline:SetPoint("BOTTOMRIGHT", overlay, "BOTTOMRIGHT", -45, 30)
    overlay.decline:SetScript("OnClick", function() if ns.Controller then ns.Controller:DeclineOffer(overlay.offerId) end end)
    frame.inviteOverlay = overlay
end

local function CreateItemPickerOverlay(frame)
    local overlay = CreateFrame("Frame", nil, frame)
    SetSize(overlay, 620, 620)
    overlay:SetPoint("CENTER", frame, "CENTER", 0, -18)
    overlay:SetFrameLevel(frame:GetFrameLevel() + 70)
    overlay:SetBackdrop(BACKDROP)
    overlay:SetBackdropColor(0.025, 0.045, 0.055, 0.995)
    overlay:SetBackdropBorderColor(0.90, 0.78, 0.28, 1)
    overlay:EnableMouse(true)
    overlay:Hide()

    overlay.title = CreateLabel(overlay, "GameFontNormalHuge", "CHOOSE AN ITEM", "TOP", overlay, "TOP", 0, -24)
    overlay.subtitle = CreateLabel(overlay, "GameFontHighlightSmall", "The selected bag item is used exactly as shown.", "TOP", overlay.title, "BOTTOM", 0, -7)
    -- Keep the live deadline clear of both the subtitle and the first item row.
    overlay.turnTimer = CreateLabel(overlay, "GameFontNormal", "TURN 15.0s", "TOP", overlay, "TOP", 0, -65)
    overlay.turnTimer:SetTextColor(0.45, 1.00, 0.60)
    overlay.turnTimer:Hide()
    overlay.close = CreateButton(overlay, 74, 28, "Close")
    overlay.close:SetPoint("TOPRIGHT", overlay, "TOPRIGHT", -16, -16)
    overlay.close:SetScript("OnClick", function() UI:HideItemPicker() end)
    overlay.rows = {}
    for index = 1, 6 do
        local row = CreateButton(overlay, 572, 72, "")
        row:SetPoint("TOP", overlay, "TOP", 0, -92 - ((index - 1) * 76))
        row.label:Hide()
        row.icon = row:CreateTexture(nil, "ARTWORK")
        SetSize(row.icon, 46, 46)
        row.icon:SetPoint("LEFT", row, "LEFT", 9, 0)
        row.name = CreateLabel(row, "GameFontNormalLarge", "", "TOPLEFT", row, "TOPLEFT", 62, -5)
        row.name:SetTextColor(0.96, 0.80, 0.25)
        row.summary = CreateLabel(row, "GameFontHighlightSmall", "", "TOPLEFT", row, "TOPLEFT", 62, -27)
        row.summary:SetWidth(435)
        row.summary:SetJustifyH("LEFT")
        row.count = CreateLabel(row, "GameFontNormal", "", "TOPRIGHT", row, "TOPRIGHT", -12, -7)
        row.count:SetTextColor(0.45, 1.00, 0.55)
        row:SetScript("OnClick", function(self)
            if not self.data or not ns.Controller then return end
            if overlay.mode == "POTION" then
                ns.Controller:UsePotionItem(self.data.itemEntry)
            elseif overlay.mode == "GEAR" then
                UI:ShowGearConfirmation(self.data)
            end
        end)
        overlay.rows[index] = row
    end
    overlay.empty = CreateLabel(overlay, "GameFontHighlight", "No eligible items were found in your bags.", "CENTER", overlay, "CENTER", 0, 0)
    overlay.empty:SetWidth(500)
    overlay.empty:SetJustifyH("CENTER")
    overlay.loading = CreateLabel(overlay, "GameFontHighlight", "Reading eligible items from the server...", "CENTER", overlay, "CENTER", 0, 0)
    overlay.previous = CreateButton(overlay, 72, 28, "<")
    overlay.previous:SetPoint("BOTTOMLEFT", overlay, "BOTTOMLEFT", 24, 18)
    overlay.previous:SetScript("OnClick", function()
        UI.pickerPage = math.max(1, UI.pickerPage - 1)
        UI:RefreshItemPicker()
    end)
    overlay.pageText = CreateLabel(overlay, "GameFontNormal", "Page 1 / 1", "BOTTOM", overlay, "BOTTOM", 0, 25)
    overlay.next = CreateButton(overlay, 72, 28, ">")
    overlay.next:SetPoint("BOTTOMRIGHT", overlay, "BOTTOMRIGHT", -24, 18)
    overlay.next:SetScript("OnClick", function()
        local pages = math.max(1, math.ceil(#UI.pickerRows / 6))
        UI.pickerPage = math.min(pages, UI.pickerPage + 1)
        UI:RefreshItemPicker()
    end)

    local confirm = CreateFrame("Frame", nil, overlay)
    SetSize(confirm, 540, 300)
    confirm:SetPoint("CENTER")
    confirm:SetFrameLevel(overlay:GetFrameLevel() + 5)
    confirm:SetBackdrop(BACKDROP)
    confirm:SetBackdropColor(0.045, 0.035, 0.025, 0.995)
    confirm:SetBackdropBorderColor(1.00, 0.38, 0.18, 1)
    confirm:EnableMouse(true)
    confirm:Hide()
    confirm.title = CreateLabel(confirm, "GameFontNormalHuge", "PERMANENT ITEM CONSUMPTION", "TOP", confirm, "TOP", 0, -24)
    confirm.title:SetTextColor(1.00, 0.46, 0.20)
    confirm.icon = confirm:CreateTexture(nil, "ARTWORK")
    SetSize(confirm.icon, 52, 52)
    confirm.icon:SetPoint("TOP", confirm.title, "BOTTOM", -170, -18)
    confirm.itemName = CreateLabel(confirm, "GameFontNormalLarge", "", "LEFT", confirm.icon, "RIGHT", 12, 0)
    confirm.text = CreateLabel(confirm, "GameFontHighlight", "", "TOP", confirm.icon, "BOTTOM", 170, -20)
    confirm.text:SetWidth(480)
    confirm.text:SetHeight(82)
    confirm.text:SetJustifyH("CENTER")
    confirm.text:SetJustifyV("TOP")
    confirm.accept = CreateButton(confirm, 190, 38, "Consume and Equip")
    confirm.accept:SetPoint("BOTTOMLEFT", confirm, "BOTTOMLEFT", 62, 28)
    confirm.accept:SetScript("OnClick", function()
        local data, context = confirm.data, overlay.context
        if data and context and ns.Controller then
            ns.Controller:EquipGear(context.species, context.slot, data.itemEntry)
        end
    end)
    confirm.cancel = CreateButton(confirm, 190, 38, "Keep Item")
    confirm.cancel:SetPoint("BOTTOMRIGHT", confirm, "BOTTOMRIGHT", -62, 28)
    confirm.cancel:SetScript("OnClick", function() confirm:Hide() end)
    overlay.confirm = confirm
    pcall(overlay.RegisterEvent, overlay, "GET_ITEM_INFO_RECEIVED")
    overlay:SetScript("OnEvent", function()
        if overlay:IsShown() then UI:RefreshItemPicker() end
        if UI.frame and UI.frame:IsShown() then UI:RefreshCollection() end
    end)
    frame.itemPickerOverlay = overlay
end

local function CreateLearningOverlay(frame)
    local overlay = CreateFrame("Frame", nil, frame)
    overlay:SetAllPoints(frame)
    overlay:SetFrameLevel(frame:GetFrameLevel() + 90)
    overlay:SetBackdrop(BACKDROP)
    overlay:SetBackdropColor(0.025, 0.045, 0.055, 0.998)
    overlay:SetBackdropBorderColor(0.72, 0.48, 1.00, 1)
    overlay:EnableMouse(true)
    overlay:Hide()
    overlay.title = CreateLabel(overlay, "GameFontNormalHuge", "NEW MOVE DISCOVERED", "TOP", overlay, "TOP", 0, -24)
    overlay.title:SetTextColor(0.90, 0.72, 1.00)
    overlay.icon = overlay:CreateTexture(nil, "ARTWORK")
    SetSize(overlay.icon, 58, 58)
    overlay.icon:SetPoint("TOP", overlay.title, "BOTTOM", -190, -16)
    overlay.moveName = CreateLabel(overlay, "GameFontNormalHuge", "", "LEFT", overlay.icon, "RIGHT", 14, 7)
    overlay.levelText = CreateLabel(overlay, "GameFontHighlightSmall", "", "TOPLEFT", overlay.moveName, "BOTTOMLEFT", 0, -6)
    overlay.description = CreateLabel(overlay, "GameFontHighlight", "", "TOP", overlay.icon, "BOTTOM", 190, -16)
    overlay.description:SetWidth(570)
    overlay.description:SetHeight(50)
    overlay.description:SetJustifyH("CENTER")
    overlay.description:SetJustifyV("TOP")
    overlay.prompt = CreateLabel(overlay, "GameFontNormal", "Replace one of the four equipped moves:", "TOPLEFT", overlay, "TOPLEFT", 32, -183)
    overlay.moveButtons = {}
    for index = 1, 4 do
        local button = CreateButton(overlay, 586, 58, "")
        button:SetPoint("TOP", overlay, "TOP", 0, -213 - ((index - 1) * 64))
        button.label:Hide()
        button.icon = button:CreateTexture(nil, "ARTWORK")
        SetSize(button.icon, 40, 40)
        button.icon:SetPoint("LEFT", button, "LEFT", 10, 0)
        button.name = CreateLabel(button, "GameFontNormalLarge", "", "TOPLEFT", button, "TOPLEFT", 62, -8)
        button.summary = CreateLabel(button, "GameFontHighlightSmall", "", "BOTTOMLEFT", button, "BOTTOMLEFT", 62, 9)
        button.summary:SetWidth(490)
        button.summary:SetJustifyH("LEFT")
        button.slot = index
        button:SetScript("OnClick", function(self)
            if overlay.entry and ns.Controller then ns.Controller:ResolveLearning(overlay.entry.species, self.slot) end
        end)
        overlay.moveButtons[index] = button
    end
    overlay.decline = CreateButton(overlay, 240, 36, "Decline New Move")
    overlay.decline:SetPoint("TOP", overlay, "TOP", 0, -480)
    overlay.decline.tooltipTitle = "Decline permanently"
    overlay.decline.tooltipText = "The queued move will not be learned. Later queued moves will then be presented."
    overlay.decline:SetScript("OnClick", function()
        if overlay.entry and ns.Controller then ns.Controller:ResolveLearning(overlay.entry.species, 0) end
    end)
    frame.learningOverlay = overlay
end

local function CreateEvolutionChoiceOverlay(frame)
    local overlay = CreateFrame("Frame", nil, frame)
    overlay:SetAllPoints(frame)
    overlay:SetFrameLevel(frame:GetFrameLevel() + 95)
    overlay:SetBackdrop(BACKDROP)
    overlay:SetBackdropColor(0.012, 0.022, 0.040, 0.985)
    overlay:SetBackdropBorderColor(0.25, 0.66, 0.86, 1)
    overlay:EnableMouse(true)
    overlay:Hide()

    local panel = CreatePanel(overlay, 710, 500, ns.Palette.dark)
    panel:SetPoint("CENTER")
    panel:SetBackdropBorderColor(1.00, 0.80, 0.25, 1)
    overlay.panel = panel
    overlay.title = CreateLabel(panel, "GameFontNormalHuge", "CHOOSE AN EVOLUTION", "TOP", panel, "TOP", 0, -22)
    overlay.title:SetTextColor(1.00, 0.82, 0.28)
    overlay.subtitle = CreateLabel(panel, "GameFontHighlight", "This choice is permanent. Level, XP, moves, and equipment are preserved.", "TOP", overlay.title, "BOTTOM", 0, -8)
    overlay.subtitle:SetTextColor(0.75, 0.90, 1.00)

    overlay.cards = {}
    for index = 1, 2 do
        local card = CreatePanel(panel, 322, 350, ns.Palette.panel)
        card:SetPoint("TOPLEFT", panel, "TOPLEFT", 22 + ((index - 1) * 344), -82)
        card.portrait = AddPortrait(card, 108)
        card.portrait:SetPoint("TOP", card, "TOP", 0, -14)
        card.name = CreateLabel(card, "GameFontNormalHuge", "", "TOP", card.portrait, "BOTTOM", 0, -7)
        card.name:SetTextColor(0.96, 0.80, 0.25)
        card.role = CreateLabel(card, "GameFontHighlightSmall", "", "TOP", card.name, "BOTTOM", 0, -5)
        card.role:SetWidth(286)
        card.role:SetHeight(34)
        card.role:SetJustifyH("CENTER")
        card.role:SetJustifyV("TOP")
        card.stats = CreateLabel(card, "GameFontNormal", "", "TOP", card.role, "BOTTOM", 0, -5)
        card.stats:SetTextColor(0.76, 0.93, 0.82)
        card.passive = CreateLabel(card, "GameFontHighlightSmall", "", "TOP", card.stats, "BOTTOM", 0, -7)
        card.passive:SetWidth(284)
        card.passive:SetHeight(43)
        card.passive:SetJustifyH("CENTER")
        card.passive:SetJustifyV("TOP")
        card.button = CreateButton(card, 254, 32, "Select")
        card.button:SetPoint("BOTTOM", card, "BOTTOM", 0, 12)
        card.button:SetScript("OnClick", function(self)
            if self.baseSpecies and self.targetSpecies and ns.Controller then
                overlay:Hide()
                ns.Controller:Evolve(self.baseSpecies, self.targetSpecies)
            end
        end)
        overlay.cards[index] = card
    end

    overlay.close = CreateButton(panel, 120, 30, "Cancel")
    overlay.close:SetPoint("BOTTOM", panel, "BOTTOM", 0, 10)
    overlay.close:SetScript("OnClick", function() overlay:Hide() end)
    frame.evolutionChoiceOverlay = overlay
end

local function CreateEvolutionOverlay(frame)
    local overlay = CreateFrame("Frame", nil, frame)
    overlay:SetAllPoints(frame)
    overlay:SetFrameLevel(frame:GetFrameLevel() + 100)
    overlay:SetBackdrop(BACKDROP)
    overlay:SetBackdropColor(0.018, 0.028, 0.052, 0.998)
    overlay:SetBackdropBorderColor(1.00, 0.80, 0.25, 1)
    overlay:EnableMouse(true)
    overlay:Hide()

    overlay.title = CreateLabel(overlay, "GameFontNormalHuge", "EVOLUTION", "TOP", overlay, "TOP", 0, -34)
    overlay.title:SetTextColor(1.00, 0.82, 0.28)
    overlay.subtitle = CreateLabel(overlay, "GameFontHighlight", "A new form is awakening...", "TOP", overlay.title, "BOTTOM", 0, -10)

    overlay.fromPortrait = AddPortrait(overlay, 224)
    overlay.fromPortrait:SetPoint("CENTER", overlay, "CENTER", 0, 18)
    overlay.toPortrait = AddPortrait(overlay, 224)
    overlay.toPortrait:SetPoint("CENTER", overlay, "CENTER", 0, 18)
    overlay.toPortrait:SetAlpha(0)

    overlay.particles = {}
    for index = 1, 10 do
        local particle = overlay:CreateTexture(nil, "OVERLAY")
        SetSize(particle, 54, 54)
        particle:SetTexture(ns.GetAsset(index % 2 == 0 and "FX_ShockOrb" or "FX_Howl"))
        particle:SetBlendMode("ADD")
        particle:SetPoint("CENTER", overlay, "CENTER", 0, 18)
        particle:Hide()
        overlay.particles[index] = particle
    end

    overlay.flash = overlay:CreateTexture(nil, "OVERLAY")
    overlay.flash:SetAllPoints(overlay)
    overlay.flash:SetTexture("Interface\\Buttons\\WHITE8X8")
    overlay.flash:SetBlendMode("ADD")
    overlay.flash:SetAlpha(0)
    overlay.flash:Hide()

    overlay.result = CreateLabel(overlay, "GameFontNormalHuge", "", "BOTTOM", overlay, "BOTTOM", 0, 92)
    overlay.result:SetTextColor(1.00, 0.86, 0.34)
    overlay.result:SetAlpha(0)
    overlay.note = CreateLabel(overlay, "GameFontHighlight", "Evolution permanently raises base stats and unlocks a signature move.", "BOTTOM", overlay, "BOTTOM", 0, 58)
    overlay.note:SetTextColor(0.72, 0.88, 1.00)
    overlay.note:SetAlpha(0)
    frame.evolutionOverlay = overlay
end

local function CreateAnimationPool(scene)
    local layer = CreateFrame("Frame", nil, scene)
    layer:SetAllPoints(scene)
    layer:SetFrameLevel(scene:GetFrameLevel() + 30)
    -- A hidden parent suppresses OnUpdate in the 3.3.5 client. Keep the visual
    -- objects on the battle scene, but drive their clock from UIParent so a tab
    -- switch or closed window cannot strand the authoritative event queue.
    local driver = CreateFrame("Frame", nil, UIParent)
    SetSize(driver, 1, 1)
    driver:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 0, 0)
    driver:Show()
    local animation = {
        frame = layer,
        driver = driver,
        textures = {},
        texts = {},
        queue = {},
        active = nil,
        elapsed = 0,
        arrival = 0,
    }
    for index = 1, 12 do
        local texture = layer:CreateTexture(nil, "OVERLAY")
        SetSize(texture, 124, 124)
        texture:SetPoint("CENTER")
        texture:SetTexCoord(0, 1, 0, 1)
        texture:SetBlendMode("ADD")
        texture:Hide()
        animation.textures[index] = texture
    end
    for index = 1, 6 do
        local label = layer:CreateFontString(nil, "OVERLAY", "GameFontNormalHuge")
        label:SetPoint("CENTER")
        label:SetText("")
        label:Hide()
        animation.texts[index] = label
    end
    UI.animation = animation
end

local function ResetAnimationObjects(animation)
    for _, texture in ipairs(animation.textures) do
        texture:Hide()
        texture:ClearAllPoints()
        texture:SetPoint("CENTER")
        texture:SetAlpha(1)
        texture:SetVertexColor(1, 1, 1, 1)
        SetSize(texture, 124, 124)
    end
    for _, label in ipairs(animation.texts) do
        label:Hide()
        label:ClearAllPoints()
        label:SetPoint("CENTER")
        label:SetAlpha(1)
        label:SetText("")
        label:SetTextColor(1, 1, 1)
    end
end

local function ActorPosition(actor)
    if actor == "E" then return 260, -60 end
    return -250, -60
end

local function TargetPosition(actor)
    if actor == "E" then return -250, -60 end
    return 260, -60
end

-- Capture is deliberately longer than ordinary attacks, but remains far below
-- the server's turn deadline. The authoritative EVT already contains success;
-- these timings only decide when that result becomes visible to the player.
local CAPTURE_DURATION = 3.60
local CAPTURE_LAUNCH_END = 0.55
local CAPTURE_BIND_END = 1.15
local CAPTURE_REVEAL_AT = 2.75

local function Clamp01(value)
    return math.min(1, math.max(0, value or 0))
end

local function PositionAnimationTexture(animation, texture, x, y)
    texture:ClearAllPoints()
    texture:SetPoint("CENTER", animation.frame, "CENTER", x, y)
end


local function SetSpriteOffset(page, actor, x, y)
    local sprite = actor == "P" and page.playerSprite or page.enemySprite
    if not sprite then return end
    sprite:ClearAllPoints()
    if actor == "P" then
        sprite:SetPoint("BOTTOMLEFT", page.scene, "BOTTOMLEFT", 62 + x, 14 + y)
    else
        sprite:SetPoint("BOTTOMRIGHT", page.scene, "BOTTOMRIGHT", -62 + x, 14 + y)
    end
end

function UI:ResetSpriteMotion()
    if not self.frame or not self.frame.pages or not self.frame.pages.battle then return end
    local page = self.frame.pages.battle
    SetSpriteOffset(page, "P", 0, 0)
    SetSpriteOffset(page, "E", 0, 0)
end

function UI:ApplySpriteMotion(event, t)
    if not self.frame or not event or event.kind ~= "MOVE" then return end
    local page = self.frame.pages.battle
    if not page then return end
    local move = ns.GetMove(event.move)
    local visual = move and move.visual or {}
    local motion = visual.motion or (visual.style == "self" and "self" or "cast")
    local direction = event.actor == "P" and 1 or -1
    local force = event._visualScale or 1
    local target = event.actor == "P" and "E" or "P"
    local playerX, playerY, enemyX, enemyY = 0, 0, 0, 0
    local function OffsetActor(actor, x, y)
        if actor == "P" then playerX, playerY = x, y else enemyX, enemyY = x, y end
    end
    local function OffsetTarget(actor, x, y)
        if actor == "P" then enemyX, enemyY = x, y else playerX, playerY = x, y end
    end
    if motion == "lunge" then
        local phase = math.min(1, t / 0.78)
        OffsetActor(event.actor, direction * math.sin(phase * math.pi) * 70 * force, math.sin(phase * math.pi) * 8 * force)
        if t >= 0.38 then
            local shake = math.sin((t - 0.38) * math.pi * 20) * math.max(0, 1 - (t - 0.38) / 0.34) * 9 * force
            OffsetTarget(target, direction * shake, 0)
        end
    elseif motion == "flail" then
        local phase = math.min(1, t / 0.80)
        OffsetActor(event.actor, direction * math.sin(phase * math.pi) * 48 * force, math.abs(math.sin(t * math.pi * 5)) * 8 * force)
        if t >= 0.32 then
            local shake = math.sin((t - 0.32) * math.pi * 26) * math.max(0, 1 - (t - 0.32) / 0.38) * 11 * force
            OffsetTarget(target, direction * shake, 0)
        end
    elseif motion == "self" then
        OffsetActor(event.actor, 0, math.sin(math.min(1, t / 0.72) * math.pi) * 13 * force)
    else
        local phase = math.min(1, t / 0.42)
        OffsetActor(event.actor, -direction * math.sin(phase * math.pi) * 13, 0)
    end
    SetSpriteOffset(page, "P", playerX, playerY)
    SetSpriteOffset(page, "E", enemyX, enemyY)
end
function UI:RenderCharge(event, progress)
    local move = ns.GetMove(event.move)
    local charge = move and move.visual and move.visual.charge or {}
    local style = charge.style or "ember"
    local colors = { ember={1,0.28,0.08}, magma={1,0.56,0.12}, bubbles={0.25,0.78,1}, ripple={0.30,0.62,1}, sap={0.36,0.92,0.25}, spores={0.72,1,0.45}, stones={0.72,0.52,0.24}, mud={0.48,0.30,0.12}, static={0.86,0.76,1}, prism={0.72,0.45,1}, flail={0.9,0.9,0.9} }
    local color = colors[style] or colors.ember
    local assets = { ember="FX_Fireball", magma="FX_Fireball", bubbles="FX_Foam", ripple="FX_WaterArc", sap="FX_Sap", spores="FX_Spores", stones="FX_Rock", mud="FX_Mud", static="FX_Spark", prism="FX_ShockOrb", flail="Impact_Normal" }
    local x, y = ActorPosition(event.actor)
    local tier = event._tier or 3
    local seed = tonumber(event._visualSeed) or 0
    local count = math.min(9, 2 + tier)
    local direction = seed % 2 == 0 and 1 or -1
    local phase = (seed % 360) * math.pi / 180
    local pattern = math.floor(seed / 7) % 4
    for n = 1, count do
        local i = n + 3
        local angle = phase + direction * progress * math.pi * (3.2 + tier * 0.24) + (n - 1) * (math.pi * 2 / count)
        local radius = 15 + progress * (24 + tier * 3)
        local px, py = x + math.cos(angle) * radius, y + math.sin(angle) * radius
        if pattern == 1 then
            px, py = x + math.sin(angle) * (15 + n * 4), y + math.cos(angle * 2) * (8 + tier * 2)
        elseif pattern == 2 then
            local lobe = 16 + math.abs(math.sin(angle * (2 + (seed % 3)))) * radius
            px, py = x + math.cos(angle) * lobe, y + math.sin(angle) * lobe * 0.62
        elseif pattern == 3 then
            px, py = x - direction * (n * 7 - progress * 52), y + math.sin(angle) * (8 + n * 2)
        end
        if style == "bubbles" then px, py = x + math.sin(angle) * n * 7, y - 38 + progress * 74 - n * 8
        elseif style == "ripple" then py = y + math.sin(angle) * radius * 0.35
        elseif style == "stones" then px, py = x + math.cos(angle) * (22 + n * 5), y + math.sin(angle) * (12 + n * 3)
        elseif style == "mud" then py = y - 30 + math.sin(angle * 2) * 8
        elseif style == "static" or style == "prism" then px, py = x + math.sin(angle * n) * (8 + n * 5), y + math.cos(angle * 1.7) * (8 + n * 5) end
        local particle = self.animation.textures[i]
        particle:ClearAllPoints(); particle:SetPoint("CENTER", self.animation.frame, "CENTER", px, py)
        particle:SetTexture(ns.GetAsset(assets[style] or "FX_ShockOrb")); particle:SetVertexColor(color[1], color[2], color[3], 0.38 + progress * 0.54)
        local size = (style == "stones" and 16 or (style == "static" and 10 or 12 + n * 2)) * (0.78 + tier * 0.06)
        SetSize(particle, size, size); particle:Show()
    end
end

function UI:HideChargeParticles()
    for i = 4, 12 do self.animation.textures[i]:Hide() end
end

function UI:RenderMoveAftershock(event, t, x, y)
    local tier = event._tier or 3
    if tier < 5 or t < (event._hitTime or 0.54) then return end
    local visual = event._visual or {}
    local count = tier >= 7 and 5 or (tier >= 6 and 4 or 3)
    local localT = math.min(1, math.max(0, (t - (event._hitTime or 0.54)) / 0.46))
    local seed = tonumber(event._visualSeed) or 0
    for n = 1, count do
        local texture = self.animation.textures[n + 3]
        local angle = localT * math.pi * (2.2 + n * 0.18) + n * 1.74 + seed * 0.013
        local radius = 18 + localT * (32 + tier * 4)
        texture:ClearAllPoints()
        texture:SetPoint("CENTER", self.animation.frame, "CENTER", x + math.cos(angle) * radius, y + math.sin(angle) * radius * 0.48)
        texture:SetTexture(ns.GetAsset(visual.impact or visual.aura or "Impact_Normal"))
        texture:SetVertexColor(1, 1, 1, math.max(0, (1 - localT) * 0.72))
        local size = (38 + tier * 7) * (0.72 + localT * 0.45)
        SetSize(texture, size, size)
        texture:Show()
    end
end

function UI:RenderCapture(event, elapsed)
    local animation = self.animation
    local page = self.frame and self.frame.pages and self.frame.pages.battle
    if not animation or not page then return end

    local projectile = event._projectile
    local impact = event._impact
    local aura = event._aura
    local label = event._text
    local startX, startY = ActorPosition("P")
    local endX, endY = ActorPosition("E")
    local color = event._captureColor or { 0.42, 0.82, 1.00 }
    local captureImpact = event._captureImpact or "Impact_Normal"
    self:HideChargeParticles()

    label:ClearAllPoints()
    label:SetPoint("CENTER", animation.frame, "CENTER", 0, 44)

    if elapsed < CAPTURE_LAUNCH_END then
        local launchT = Clamp01(elapsed / CAPTURE_LAUNCH_END)
        local eased = 1 - math.pow(1 - launchT, 3)
        local x = startX + ((endX - startX) * eased)
        local y = startY + ((endY - startY) * eased) + math.sin(eased * math.pi) * 92

        page.enemySprite:SetAlpha(1)
        page.enemyShadow:SetAlpha(1)
        SetSpriteOffset(page, "E", 0, 0)
        impact:Hide()
        aura:Hide()
        projectile:SetTexture(ns.GetAsset("FX_ShockOrb"))
        projectile:SetVertexColor(1.00, 0.82, 0.28, 1)
        projectile:SetAlpha(1)
        PositionAnimationTexture(animation, projectile, x, y)
        SetSize(projectile, 42 + launchT * 30, 42 + launchT * 30)
        projectile:Show()

        for n = 1, 6 do
            local trailT = Clamp01(launchT - (n * 0.045))
            local trailEase = 1 - math.pow(1 - trailT, 3)
            local particle = animation.textures[n + 3]
            local px = startX + ((endX - startX) * trailEase)
            local py = startY + ((endY - startY) * trailEase) + math.sin(trailEase * math.pi) * 92
            particle:SetTexture(ns.GetAsset("FX_Spark"))
            particle:SetVertexColor(color[1], color[2], color[3], 1)
            particle:SetAlpha(math.max(0, 0.72 - (launchT - trailT) * 2.8))
            PositionAnimationTexture(animation, particle, px, py)
            SetSize(particle, 11 + n * 2, 11 + n * 2)
            particle:Show()
        end

        label:SetText("CAPTURE SEAL!")
        label:SetTextColor(1.00, 0.88, 0.34)
        label:SetAlpha(launchT < 0.20 and launchT / 0.20 or math.max(0, 1 - (launchT - 0.56) / 0.44))
        label:Show()
        return
    end

    if elapsed < CAPTURE_BIND_END then
        local bindT = Clamp01((elapsed - CAPTURE_LAUNCH_END) / (CAPTURE_BIND_END - CAPTURE_LAUNCH_END))
        local enemyAlpha = math.max(0, 1 - bindT * 1.35)
        page.enemySprite:SetAlpha(enemyAlpha)
        page.enemyShadow:SetAlpha(enemyAlpha)
        SetSpriteOffset(page, "E", 0, bindT * 20)

        projectile:SetTexture(ns.GetAsset("FX_ShockOrb"))
        projectile:SetVertexColor(1.00, 0.84, 0.30, 1)
        projectile:SetAlpha(1)
        PositionAnimationTexture(animation, projectile, endX, endY + bindT * 8)
        SetSize(projectile, 72 - bindT * 22, 72 - bindT * 22)
        projectile:Show()

        impact:SetTexture(ns.GetAsset(captureImpact))
        impact:SetVertexColor(color[1], color[2], color[3], 1)
        impact:SetAlpha(math.max(0, 0.92 - bindT * 0.55))
        PositionAnimationTexture(animation, impact, endX, endY)
        SetSize(impact, 118 + bindT * 106, 118 + bindT * 106)
        impact:Show()

        aura:SetTexture(ns.GetAsset("FX_Shield"))
        aura:SetVertexColor(1.00, 0.82, 0.30, 1)
        aura:SetAlpha(math.max(0.18, 0.82 - bindT * 0.50))
        PositionAnimationTexture(animation, aura, endX, endY)
        SetSize(aura, 196 - bindT * 96, 196 - bindT * 96)
        aura:Show()

        for n = 1, 9 do
            local particle = animation.textures[n + 3]
            local angle = n * (math.pi * 2 / 9) + bindT * math.pi * 1.4
            local radius = 142 * (1 - bindT) + 13
            local px = endX + math.cos(angle) * radius
            local py = endY + math.sin(angle) * radius * 0.62
            particle:SetTexture(ns.GetAsset("FX_Spark"))
            particle:SetVertexColor(color[1], color[2], color[3], 1)
            particle:SetAlpha(0.42 + bindT * 0.48)
            PositionAnimationTexture(animation, particle, px, py)
            SetSize(particle, 13 + bindT * 9, 13 + bindT * 9)
            particle:Show()
        end

        label:SetText("BINDING...")
        label:SetTextColor(color[1], color[2], color[3])
        label:SetAlpha(math.sin(bindT * math.pi))
        label:Show()
        return
    end

    if elapsed < CAPTURE_REVEAL_AT then
        local suspenseT = Clamp01((elapsed - CAPTURE_BIND_END) / (CAPTURE_REVEAL_AT - CAPTURE_BIND_END))
        local beatFloat = math.min(2.999, suspenseT * 3)
        local beatIndex = math.floor(beatFloat)
        local beatT = beatFloat - beatIndex
        local beatPulse = math.pow(math.sin(beatT * math.pi), 2)
        local beatDirection = beatIndex % 2 == 0 and 1 or -1
        local wobble = math.sin(beatT * math.pi * 4) * (1 - beatT) * 13 * beatDirection
        local orbY = endY + 8

        page.enemySprite:SetAlpha(0)
        page.enemyShadow:SetAlpha(0)
        SetSpriteOffset(page, "E", 0, 20)

        projectile:SetTexture(ns.GetAsset("FX_ShockOrb"))
        projectile:SetVertexColor(1.00, 0.84, 0.30, 1)
        projectile:SetAlpha(1)
        PositionAnimationTexture(animation, projectile, endX + wobble, orbY)
        SetSize(projectile, 52 + beatPulse * 9, 52 + beatPulse * 9)
        projectile:Show()

        impact:SetTexture(ns.GetAsset(captureImpact))
        impact:SetVertexColor(color[1], color[2], color[3], 1)
        impact:SetAlpha(0.18 + beatPulse * 0.42)
        PositionAnimationTexture(animation, impact, endX + wobble, orbY)
        SetSize(impact, 82 + beatPulse * 72, 82 + beatPulse * 72)
        impact:Show()

        aura:SetTexture(ns.GetAsset("FX_Shield"))
        aura:SetVertexColor(1.00, 0.84, 0.30, 1)
        aura:SetAlpha(0.22 + beatPulse * 0.36)
        PositionAnimationTexture(animation, aura, endX + wobble, orbY)
        SetSize(aura, 78 + beatPulse * 44, 78 + beatPulse * 44)
        aura:Show()

        for n = 1, 6 do
            local particle = animation.textures[n + 3]
            local angle = suspenseT * math.pi * 3 + n * (math.pi * 2 / 6)
            local radius = 31 + beatPulse * 13
            particle:SetTexture(ns.GetAsset(n % 2 == 0 and "FX_Spark" or "FX_ShockOrb"))
            particle:SetVertexColor(color[1], color[2], color[3], 1)
            particle:SetAlpha(0.28 + beatPulse * 0.38)
            PositionAnimationTexture(animation, particle,
                endX + wobble + math.cos(angle) * radius,
                orbY + math.sin(angle) * radius * 0.48)
            SetSize(particle, n % 2 == 0 and 11 or 15, n % 2 == 0 and 11 or 15)
            particle:Show()
        end

        local dots = math.min(3, math.floor(suspenseT * 3) + 1)
        label:SetText("SEALING" .. string.rep(".", dots))
        label:SetTextColor(1.00, 0.90, 0.48)
        label:SetAlpha(0.54 + beatPulse * 0.46)
        label:Show()
        return
    end

    local revealT = Clamp01((elapsed - CAPTURE_REVEAL_AT) / (CAPTURE_DURATION - CAPTURE_REVEAL_AT))
    if not event._captureRevealed then
        if ns.Controller and ns.Controller.OnCaptureAnimationReveal then
            ns.Controller:OnCaptureAnimationReveal(event)
        else
            event._captureRevealed = true
        end
    end

    if event.success then
        page.enemySprite:SetAlpha(0)
        page.enemyShadow:SetAlpha(0)
        SetSpriteOffset(page, "E", 0, 20)

        projectile:SetTexture(ns.GetAsset("FX_ShockOrb"))
        projectile:SetVertexColor(1.00, 0.88, 0.34, 1)
        projectile:SetAlpha(math.max(0, 1 - revealT * 1.35))
        PositionAnimationTexture(animation, projectile, endX, endY + 8)
        local coreSize = math.max(8, 58 * (1 - revealT * 0.78))
        SetSize(projectile, coreSize, coreSize)
        projectile:Show()

        impact:SetTexture(ns.GetAsset(captureImpact))
        impact:SetVertexColor(0.42, 1.00, 0.35, 1)
        impact:SetAlpha(math.max(0, 0.92 - revealT * 0.82))
        PositionAnimationTexture(animation, impact, endX, endY + 8)
        SetSize(impact, 104 + revealT * 150, 104 + revealT * 150)
        impact:Show()

        aura:SetTexture(ns.GetAsset("FX_Shield"))
        aura:SetVertexColor(1.00, 0.86, 0.30, 1)
        aura:SetAlpha(math.max(0, 0.78 - revealT * 0.72))
        PositionAnimationTexture(animation, aura, endX, endY + 8)
        SetSize(aura, 82 + revealT * 210, 82 + revealT * 210)
        aura:Show()

        for n = 1, 9 do
            local particle = animation.textures[n + 3]
            local angle = n * (math.pi * 2 / 9) + revealT * 0.6
            local radius = 18 + revealT * (74 + n * 3)
            particle:SetTexture(ns.GetAsset(n % 3 == 0 and "FX_ShockOrb" or "FX_Spark"))
            particle:SetVertexColor(n % 2 == 0 and 1.00 or color[1], n % 2 == 0 and 0.88 or color[2], n % 2 == 0 and 0.32 or color[3], 1)
            particle:SetAlpha(math.max(0, (1 - revealT) * 0.90))
            PositionAnimationTexture(animation, particle,
                endX + math.cos(angle) * radius,
                endY + 8 + math.sin(angle) * radius * 0.62)
            SetSize(particle, 12 + n, 12 + n)
            particle:Show()
        end

        label:SetText("CAPTURED!")
        label:SetTextColor(0.40, 1.00, 0.25)
    else
        local returnT = Clamp01(revealT / 0.28)
        local shake = math.sin(revealT * math.pi * 10) * (1 - revealT) * 20
        page.enemySprite:SetAlpha(returnT)
        page.enemyShadow:SetAlpha(returnT)
        SetSpriteOffset(page, "E", shake, math.sin(returnT * math.pi) * 18)

        projectile:SetTexture(ns.GetAsset("FX_ShockOrb"))
        projectile:SetVertexColor(1.00, 0.25, 0.14, 1)
        projectile:SetAlpha(math.max(0, 1 - revealT * 1.55))
        PositionAnimationTexture(animation, projectile, endX - revealT * 58, endY + 8 + revealT * 18)
        SetSize(projectile, 54 - revealT * 24, 54 - revealT * 24)
        projectile:Show()

        impact:SetTexture(ns.GetAsset(captureImpact))
        impact:SetVertexColor(1.00, 0.24, 0.12, 1)
        impact:SetAlpha(math.max(0, 0.96 - revealT * 0.88))
        PositionAnimationTexture(animation, impact, endX, endY + 8)
        SetSize(impact, 116 + revealT * 168, 116 + revealT * 168)
        impact:Show()

        aura:SetTexture(ns.GetAsset("FX_Shield"))
        aura:SetVertexColor(1.00, 0.46, 0.16, 1)
        aura:SetAlpha(math.max(0, 0.84 - revealT * 0.84))
        PositionAnimationTexture(animation, aura, endX, endY + 8)
        SetSize(aura, 92 + revealT * 224, 92 + revealT * 224)
        aura:Show()

        for n = 1, 9 do
            local particle = animation.textures[n + 3]
            local angle = n * (math.pi * 2 / 9) + 0.28
            local radius = 12 + revealT * (92 + n * 4)
            particle:SetTexture(ns.GetAsset(n % 2 == 0 and "FX_Spark" or "FX_ShockOrb"))
            particle:SetVertexColor(1.00, n % 2 == 0 and 0.48 or 0.20, 0.12, 1)
            particle:SetAlpha(math.max(0, (1 - revealT) * 0.92))
            PositionAnimationTexture(animation, particle,
                endX + math.cos(angle) * radius,
                endY + 8 + math.sin(angle) * radius * 0.68)
            SetSize(particle, 12 + n, 12 + n)
            particle:Show()
        end

        label:SetText("BROKE FREE!")
        label:SetTextColor(1.00, 0.40, 0.22)
    end

    label:SetAlpha(revealT < 0.12 and revealT / 0.12 or math.max(0, 1 - (revealT - 0.72) / 0.28))
    label:Show()
end

function UI:PrepareAnimation(event)
    local animation = self.animation
    ResetAnimationObjects(animation)
    animation.active = event
    animation.elapsed = 0
    local projectile = animation.textures[1]
    local impact = animation.textures[2]
    local aura = animation.textures[3]
    local text = animation.texts[1]
    local selfText = animation.texts[2]
    event._projectile = projectile
    event._impact = impact
    event._aura = aura
    event._text = text
    event._selfText = selfText
    self:ResetSpriteMotion()
    if event._presentationDeferred and ns.Controller and ns.Controller.OnBattleEventAnimationStarted then
        ns.Controller:OnBattleEventAnimationStarted(event)
    end

    if event.kind == "ENTRANCE" then
        event._duration = 1.35
        local page = self.frame and self.frame.pages and self.frame.pages.battle
        if page then
            page.playerSprite:SetAlpha(0)
            page.enemySprite:SetAlpha(0)
            page.playerShadow:SetAlpha(0)
            page.enemyShadow:SetAlpha(0)
        end
        projectile:SetTexture(ns.GetAsset("FX_Shield"))
        projectile:SetVertexColor(0.30, 0.76, 1.00, 1)
        projectile:SetPoint("CENTER", animation.frame, "CENTER", ActorPosition("P"))
        SetSize(projectile, 126, 126)
        projectile:Show()
        impact:SetTexture(ns.GetAsset("FX_Shield"))
        impact:SetVertexColor(1.00, 0.54, 0.20, 1)
        impact:SetPoint("CENTER", animation.frame, "CENTER", ActorPosition("E"))
        SetSize(impact, 116, 116)
        impact:Show()
    elseif event.kind == "MOVE" then
        local move = ns.GetMove(event.move)
        local visual = move and move.visual or {}
        local battle = ns.Controller and ns.Controller:GetBattle()
        local actorUnit = battle and (event.actor == "E" and battle.enemy or battle.player)
        local progression, _, tier = ns.GetMoveProgression(event.move, actorUnit and actorUnit.id)
        event._progression = progression
        event._tier = tier or 3
        event._visualScale = 0.76 + event._tier * 0.08
        event._visualSeed = visual.seed or 0
        event._visual = visual
        event._duration = (visual.duration or 0.82) * (0.92 + event._tier * 0.025)
        event._charge = (visual.charge and visual.charge.duration) or 0
        event._style = visual.style or "projectile"
        event._hitTime = event._style == "contact" and 0.42 or 0.54
        event._travel = visual.travel or 0.30
        event._arc = visual.arc or 16
        if event._style == "self" then
            aura:SetTexture(ns.GetAsset(visual.aura or "FX_Shield"))
            SetSize(aura, 150 * event._visualScale, 150 * event._visualScale)
            local x, y = ActorPosition(event.actor)
            aura:SetPoint("CENTER", animation.frame, "CENTER", x, y)
            aura:Show()
        elseif event._style == "projectile" then
            projectile:SetTexture(ns.GetAsset(visual.projectile or "FX_Spark"))
            impact:SetTexture(ns.GetAsset(visual.impact or "Impact_Normal"))
            projectile:Show()
            SetSize(projectile, 96 * event._visualScale, 96 * event._visualScale)
            SetSize(impact, 156 * event._visualScale, 156 * event._visualScale)
        else
            impact:SetTexture(ns.GetAsset(visual.impact or "Impact_Normal"))
            SetSize(impact, 156 * event._visualScale, 156 * event._visualScale)
        end
    elseif event.kind == "SWAP" then
        event._duration = 0.48
        aura:SetTexture(ns.GetAsset("FX_Shield"))
        aura:SetVertexColor(0.42, 0.88, 1.00, 1)
        SetSize(aura, 165, 165)
        local x, y = ActorPosition(event.actor)
        aura:SetPoint("CENTER", animation.frame, "CENTER", x, y)
        aura:Show()
    elseif event.kind == "TICK" then
        event._duration = 0.66
        local statusAssets = {
            burn = "Impact_Fire", poison = "Impact_Nature", paralysis = "Impact_Storm",
            sleep = "FX_Spores", freeze = "Impact_Water",
        }
        local status = ns.GetMajorStatus and ns.GetMajorStatus(event.status)
        impact:SetTexture(ns.GetAsset(statusAssets[event.status] or "Impact_Normal"))
        if status then impact:SetVertexColor(status.color[1], status.color[2], status.color[3], 1) end
        SetSize(impact, 138, 138)
        local x, y
        if event.target == "E" then
            x, y = ActorPosition("E")
        else
            x, y = ActorPosition("P")
        end
        impact:SetPoint("CENTER", animation.frame, "CENTER", x, y)
        impact:Show()
    elseif event.kind == "ITEM" then
        event._duration = 0.72
        aura:SetTexture(ns.GetAsset((tonumber(event.hpRestore) or 0) > 0 and "FX_Heal" or "FX_ShockOrb"))
        if event.success == false then
            aura:SetVertexColor(1.00, 0.22, 0.16, 1)
        elseif (tonumber(event.hpRestore) or 0) == 0 then
            aura:SetVertexColor(0.48, 0.72, 1.00, 1)
        end
        SetSize(aura, 152, 152)
        local x, y = ActorPosition(event.actor)
        aura:SetPoint("CENTER", animation.frame, "CENTER", x, y)
        aura:Show()
    elseif event.kind == "CAPTURE" then
        event._duration = CAPTURE_DURATION
        event._captureRevealAt = CAPTURE_REVEAL_AT
        event._captureRevealed = nil
        local species = ns.GetCreature(event.speciesId)
        local captureType = species and species.type or ""
        local red, green, blue = ns.GetTypeColor(captureType)
        event._captureColor = { red, green, blue }
        local impacts = {
            fire = "Impact_Fire", water = "Impact_Water", nature = "Impact_Nature",
            earth = "Impact_Earth", storm = "Impact_Storm",
        }
        event._captureImpact = impacts[captureType] or "Impact_Normal"
    elseif event.kind == "END" then
        event._duration = 1.20
        event._confirmed = not ns.Controller or not ns.Controller.OnBattleEndAnimationStarted or
            ns.Controller:OnBattleEndAnimationStarted(event)
        if not event._confirmed then event._duration = 0.05 end
    else
        event._duration = 1.20
    end
    animation.driver:SetScript("OnUpdate", function(_, elapsed)
        UI:OnAnimationUpdate(elapsed)
    end)
end

function UI:StartNextAnimation()
    local animation = self.animation
    if animation.active or #animation.queue == 0 then return end
    local event = table.remove(animation.queue, 1)
    self:PrepareAnimation(event)
end

function UI:QueueAnimation(event)
    if not self.animation or not event then return end
    self.animation.arrival = self.animation.arrival + 1
    event._arrival = self.animation.arrival
    self.animation.queue[#self.animation.queue + 1] = event
    table.sort(self.animation.queue, function(a, b)
        local aEnd = a.kind == "END"
        local bEnd = b.kind == "END"
        if aEnd ~= bEnd then return not aEnd end
        local ar = tonumber(a.revision) or 0
        local br = tonumber(b.revision) or 0
        if ar ~= br then return ar < br end
        local as = tonumber(a.sequence) or 0
        local bs = tonumber(b.sequence) or 0
        if as ~= bs then return as < bs end
        return a._arrival < b._arrival
    end)
    self:StartNextAnimation()
end

function UI:IsCaptureAnimationPending(battleId)
    if not self.animation then return false end
    local active = self.animation.active
    if active and active.kind == "CAPTURE" and (not battleId or active.battleId == battleId) then
        return true
    end
    for _, queued in ipairs(self.animation.queue) do
        if queued.kind == "CAPTURE" and (not battleId or queued.battleId == battleId) then
            return true
        end
    end
    return false
end

function UI:OnAnimationUpdate(elapsed)
    local animation = self.animation
    local event = animation and animation.active
    if not event then
        if animation then animation.driver:SetScript("OnUpdate", nil) end
        return
    end
    animation.elapsed = animation.elapsed + elapsed
    local chargeDuration = event.kind == "MOVE" and (event._charge or 0) or 0
    if event.kind == "MOVE" and animation.elapsed < chargeDuration then
        self:RenderCharge(event, animation.elapsed / math.max(chargeDuration, 0.01))
        return
    end
    self:HideChargeParticles()
    local t = math.min(1, math.max(0, (animation.elapsed - chargeDuration) / event._duration))
    local projectile, impact, aura, label = event._projectile, event._impact, event._aura, event._text
    local selfText = event._selfText
    self:ApplySpriteMotion(event, t)

    if event.kind == "ENTRANCE" then
        local page = self.frame and self.frame.pages and self.frame.pages.battle
        local eased = 1 - math.pow(1 - t, 3)
        local lift = math.sin(t * math.pi) * 12
        if page then
            SetSpriteOffset(page, "P", -205 * (1 - eased), lift)
            SetSpriteOffset(page, "E", 205 * (1 - eased), lift * 0.70)
            local alpha = math.min(1, t * 2.8)
            page.playerSprite:SetAlpha(alpha)
            page.enemySprite:SetAlpha(alpha)
            page.playerShadow:SetAlpha(alpha)
            page.enemyShadow:SetAlpha(alpha)
        end
        local portalAlpha = math.max(0, 1 - math.max(0, t - 0.56) / 0.44)
        local pulse = 0.88 + math.sin(t * math.pi * 4) * 0.10
        projectile:SetAlpha(portalAlpha)
        impact:SetAlpha(portalAlpha)
        SetSize(projectile, 126 * pulse, 126 * pulse)
        SetSize(impact, 116 * pulse, 116 * pulse)
        label:SetText("Go, " .. tostring(event.playerName or "PocketPal") .. "!\n" ..
            tostring(event.enemyName or "An opponent") .. " enters the field!")
        label:SetTextColor(1.00, 0.88, 0.36)
        label:ClearAllPoints()
        label:SetPoint("CENTER", animation.frame, "CENTER", 0, 50)
        label:SetAlpha(t < 0.16 and (t / 0.16) or math.max(0, 1 - math.max(0, t - 0.72) / 0.28))
        label:Show()
    elseif event.kind == "MOVE" then
        local startX, startY = ActorPosition(event.actor)
        local endX, endY = TargetPosition(event.actor)
        if event._style == "projectile" then
            local travelT = math.min(1, t / 0.58)
            local x = startX + ((endX - startX) * travelT)
            local y = startY + ((endY - startY) * travelT) + (math.sin(travelT * math.pi) * event._arc)
            projectile:ClearAllPoints()
            projectile:SetPoint("CENTER", animation.frame, "CENTER", x, y)
            projectile:SetAlpha(1 - math.max(0, (travelT - 0.82) / 0.18))
            if t >= 0.50 then
                impact:ClearAllPoints()
                impact:SetPoint("CENTER", animation.frame, "CENTER", endX, endY)
                impact:Show()
                impact:SetAlpha(math.max(0, 1 - ((t - 0.50) / 0.50)))
            end
        elseif event._style == "contact" then
            if t >= 0.38 then
                impact:ClearAllPoints()
                impact:SetPoint("CENTER", animation.frame, "CENTER", endX, endY)
                impact:SetAlpha(math.max(0, 1 - ((t - 0.38) / 0.50)))
                impact:Show()
            end
        elseif aura then
            local pulse = 0.84 + (math.sin(t * math.pi * 3) * 0.15)
            aura:SetAlpha(math.max(0, 1 - t * 0.55))
            SetSize(aura, 150 * pulse * (event._visualScale or 1), 150 * pulse * (event._visualScale or 1))
        end
        local afterX, afterY = endX, endY
        if event._style == "self" then afterX, afterY = startX, startY end
        self:RenderMoveAftershock(event, t, afterX, afterY)
        if t >= (event._hitTime or 0.54) and not event._healthApplied then
            event._healthApplied = true
            self:ApplyEventHealth(event)
        end
        if t >= (event._hitTime or 0.54) + 0.02 then
            local textValue
            local blockedText = {
                stunned = "STUNNED", stun = "STUNNED", sleep = "ASLEEP",
                freeze = "FROZEN", paralysis = "PARALYZED", wake = "WOKE UP",
            }
            if event.hit == false and blockedText[event.effect] then textValue = blockedText[event.effect]
            elseif not event.hit then textValue = "MISS"
            elseif (tonumber(event.damage) or 0) > 0 then textValue = "-" .. event.damage
            elseif (tonumber(event.heal) or 0) > 0 then textValue = "+" .. event.heal
            elseif event.effect and event.effect ~= "none" then textValue = string.upper(event.effect)
            else textValue = "HIT" end
            label:SetText(textValue)
            label:SetTextColor((tonumber(event.heal) or 0) > 0 and 0.35 or 1, (tonumber(event.heal) or 0) > 0 and 1 or 0.86, 0.30)
            label:ClearAllPoints()
            label:SetPoint("CENTER", animation.frame, "CENTER", endX, endY + 70 + ((t - (event._hitTime or 0.54)) * 40))
            label:SetAlpha(math.max(0, 1 - ((t - ((event._hitTime or 0.54) + 0.14)) / 0.30)))
            label:Show()
        end
        if (tonumber(event.recoil) or 0) > 0 and t >= (event._hitTime or 0.54) then
            local selfX, selfY = ActorPosition(event.actor)
            selfText:SetText("-" .. tostring(event.recoil))
            selfText:SetTextColor(1, 0.32, 0.18)
            selfText:ClearAllPoints()
            selfText:SetPoint("CENTER", animation.frame, "CENTER", selfX, selfY + 62 + ((t - (event._hitTime or 0.54)) * 26))
            selfText:SetAlpha(math.max(0, 1 - ((t - (event._hitTime or 0.54)) / 0.42)))
            selfText:Show()
        end
    elseif event.kind == "SWAP" then
        local pulse = 0.75 + (math.sin(t * math.pi) * 0.35)
        aura:SetAlpha(math.max(0, 1 - t * 0.65))
        SetSize(aura, 165 * pulse, 165 * pulse)
    elseif event.kind == "TICK" then
        if t >= 0.22 and not event._healthApplied then
            event._healthApplied = true
            self:ApplyEventHealth(event)
        end
        local x, y
        if event.target == "E" then
            x, y = ActorPosition("E")
        else
            x, y = ActorPosition("P")
        end
        local status = ns.GetMajorStatus and ns.GetMajorStatus(event.status)
        label:SetText((status and status.short or "STATUS") .. "  -" .. tostring(event.damage or 0))
        label:SetTextColor(status and status.color[1] or 1, status and status.color[2] or 0.35, status and status.color[3] or 0.12)
        label:ClearAllPoints()
        label:SetPoint("CENTER", animation.frame, "CENTER", x, y + 70 + (t * 30))
        label:SetAlpha(math.max(0, 1 - t))
        label:Show()
        impact:SetAlpha(math.max(0, 1 - t))
    elseif event.kind == "ITEM" then
        if t >= 0.20 and not event._healthApplied then
            event._healthApplied = true
            self:ApplyEventHealth(event)
        end
        local x, y = ActorPosition(event.actor)
        local restored = {}
        if (tonumber(event.hpRestore) or 0) > 0 then restored[#restored + 1] = "+" .. event.hpRestore .. " HP" end
        if (tonumber(event.mpRestore) or 0) > 0 then restored[#restored + 1] = "+" .. event.mpRestore .. " MP" end
        local failed = event.success == false or (event.success == nil and #restored == 0)
        label:SetText(failed and "ITEM FAILED" or (#restored > 0 and table.concat(restored, "  ") or "ITEM USED"))
        label:SetTextColor(not failed and 0.38 or 1.00, not failed and 1.00 or 0.35, not failed and 0.62 or 0.20)
        label:ClearAllPoints()
        label:SetPoint("CENTER", animation.frame, "CENTER", x, y + 72 + (t * 24))
        label:SetAlpha(math.max(0, 1 - t))
        label:Show()
        local pulse = 0.86 + math.sin(t * math.pi * 4) * 0.12
        SetSize(aura, 152 * pulse, 152 * pulse)
        aura:SetAlpha(math.max(0, 1 - t * 0.8))
    elseif event.kind == "CAPTURE" then
        self:RenderCapture(event, math.min(animation.elapsed, event._duration))
    elseif event.kind == "END" and event._confirmed then
        local messages = {
            WIN = "VICTORY!", LOSS = "DEFEAT", DRAW = "DRAW",
            CAPTURE = "PAL CAPTURED!", FORFEIT = "BATTLE FORFEITED",
        }
        label:SetText(messages[event.result] or tostring(event.result or "BATTLE OVER"))
        local success = event.result == "WIN" or event.result == "CAPTURE"
        label:SetTextColor(success and 0.36 or 1, event.result == "LOSS" and 0.36 or 0.88, 0.25)
        label:SetPoint("CENTER", animation.frame, "CENTER", 0, 18)
        label:SetAlpha(t < 0.20 and (t / 0.20) or math.max(0, 1 - ((t - 0.82) / 0.18)))
        label:Show()
    end

    if t >= 1 then
        local preserveCapturedTarget = false
        if event.kind == "CAPTURE" and event.success then
            for _, queued in ipairs(animation.queue) do
                if queued.kind == "END" and queued.battleId == event.battleId and queued.result == "CAPTURE" then
                    preserveCapturedTarget = true
                    break
                end
            end
        elseif event.kind == "END" and event.result == "CAPTURE" then
            preserveCapturedTarget = true
        end
        self:ResetSpriteMotion()
        local page = self.frame and self.frame.pages and self.frame.pages.battle
        if page then
            page.playerSprite:SetAlpha(1)
            page.enemySprite:SetAlpha(preserveCapturedTarget and 0 or 1)
            page.playerShadow:SetAlpha(1)
            page.enemyShadow:SetAlpha(preserveCapturedTarget and 0 or 1)
        end
        ResetAnimationObjects(animation)
        animation.active = nil
        animation.elapsed = 0
        if event.kind == "CAPTURE" and self.FlushCaptureBattleLogs then
            self:FlushCaptureBattleLogs(event.battleId)
        end
        if #animation.queue > 0 then
            self:StartNextAnimation()
        else
            animation.driver:SetScript("OnUpdate", nil)
            if ns.Controller and ns.Controller.OnAnimationQueueDrained then
                ns.Controller:OnAnimationQueueDrained()
            end
        end
    end
end

function UI:IsAnimating()
    return self.animation and (self.animation.active ~= nil or #self.animation.queue > 0)
end

function UI:IsEvolving()
    return self.frame and self.frame.evolutionOverlay and self.frame.evolutionOverlay:IsShown()
end

function UI:ClearAnimations()
    self.captureLogBuffer = {}
    if not self.animation then return end
    self.animation.queue = {}
    self.animation.active = nil
    self.animation.driver:SetScript("OnUpdate", nil)
    self:ResetSpriteMotion()
    local page = self.frame and self.frame.pages and self.frame.pages.battle
    if page then
        page.playerSprite:SetAlpha(1)
        page.enemySprite:SetAlpha(1)
        page.playerShadow:SetAlpha(1)
        page.enemyShadow:SetAlpha(1)
    end
    ResetAnimationObjects(self.animation)
end

function UI:ApplyEventHealth(event)
    if event.kind == "MOVE" then
        if event.actor == "P" then
            self.visualHP.P = tonumber(event.actorHP) or self.visualHP.P
            self.visualHP.E = tonumber(event.targetHP) or self.visualHP.E
            self.visualMP.P = tonumber(event.actorMP) or self.visualMP.P
            self.visualMP.E = tonumber(event.targetMP) or self.visualMP.E
        else
            self.visualHP.E = tonumber(event.actorHP) or self.visualHP.E
            self.visualHP.P = tonumber(event.targetHP) or self.visualHP.P
            self.visualMP.E = tonumber(event.actorMP) or self.visualMP.E
            self.visualMP.P = tonumber(event.targetMP) or self.visualMP.P
        end
    elseif event.kind == "TICK" then
        self.visualHP[event.target] = tonumber(event.hp) or self.visualHP[event.target]
    elseif event.kind == "ITEM" then
        self.visualHP[event.actor] = tonumber(event.actorHP) or self.visualHP[event.actor]
        self.visualMP[event.actor] = tonumber(event.actorMP) or self.visualMP[event.actor]
    end
    local battle = ns.Controller and ns.Controller:GetBattle()
    if battle and self.frame then
        if not battle.practice then
            battle.player.hp = tonumber(self.visualHP.P) or battle.player.hp
            battle.enemy.hp = tonumber(self.visualHP.E) or battle.enemy.hp
            battle.player.mp = tonumber(self.visualMP.P) or battle.player.mp
            battle.enemy.mp = tonumber(self.visualMP.E) or battle.enemy.mp
        end
        UpdateUnitCard(self.frame.pages.battle.playerCard, battle.player, self.visualHP.P, self.visualMP.P)
        UpdateUnitCard(self.frame.pages.battle.enemyCard, battle.enemy, self.visualHP.E, self.visualMP.E)
    end
end
function UI:AddLog(text)
    if not text or text == "" then return end
    self.logLines[#self.logLines + 1] = tostring(text)
    while #self.logLines > 3 do table.remove(self.logLines, 1) end
    if self.frame then
        self.frame.pages.battle.logText:SetText(table.concat(self.logLines, "\n"))
    end
end

function UI:AddBattleLog(text, battleId)
    if not text or text == "" then return end
    if self:IsCaptureAnimationPending(battleId) then
        self.captureLogBuffer[#self.captureLogBuffer + 1] = {
            battleId = battleId,
            text = tostring(text),
        }
        return
    end
    self:AddLog(text)
end

function UI:FlushCaptureBattleLogs(battleId)
    local remaining = {}
    for _, row in ipairs(self.captureLogBuffer or {}) do
        if not battleId or row.battleId == battleId then
            self:AddLog(row.text)
        else
            remaining[#remaining + 1] = row
        end
    end
    self.captureLogBuffer = remaining
end

function UI:ClearLog(text)
    self.logLines = {}
    self.captureLogBuffer = {}
    if text then self.logLines[1] = text end
    if self.frame then
        self.frame.pages.battle.logText:SetText(table.concat(self.logLines, "\n"))
    end
end

function UI:SetTab(tabName)
    if not self.frame or not self.frame.pages[tabName] then return end
    self.activeTab = tabName
    for name, page in pairs(self.frame.pages) do
        if name == tabName then page:Show() else page:Hide() end
    end
    for name, button in pairs(self.frame.tabs) do
        if name == tabName then
            button:SetBackdropColor(0.34, 0.49, 0.40, 1)
            button:SetBackdropBorderColor(1, 0.82, 0.28, 1)
        else
            StyleButton(button, true)
        end
    end
    self:RefreshAll()
end

function UI:RefreshBattlefieldBackground()
    if not self.frame or not self.frame.pages or not self.frame.pages.battle then return end
    local scene = self.frame.pages.battle.scene
    if not scene or not scene.background then return end

    local texture, zoneName, continent, fallback = ns.GetBattlefieldBackground()
    if texture and texture ~= scene.backgroundPath then
        scene.background:SetTexture(texture)
        scene.backgroundPath = texture
    end
    scene.backgroundZone = zoneName
    scene.backgroundContinent = continent
    scene.backgroundFallback = fallback
end

function UI:RefreshTurnTimer(refreshActions)
    if not self.frame or not ns.Controller then return end
    local page = self.frame.pages and self.frame.pages.battle
    local battle = ns.Controller:GetBattle()
    local remaining, duration, expired = ns.Controller:GetTurnCountdown()
    local timer = page and page.turnTimer
    local picker = self.frame.itemPickerOverlay

    if not timer or not battle or remaining == nil or not duration or duration <= 0 then
        if timer then timer:Hide() end
        if picker and picker.turnTimer then picker.turnTimer:Hide() end
        if battle then battle.timerExpired = false end
        return
    end

    local label = battle.forcedSwap and "SWAP" or (battle.locked and "WAIT" or "TURN")
    if expired then label = "TIME EXPIRED" end
    local display = expired and label or string.format("%s %.1fs", label, remaining)
    timer.text:SetText(display)
    timer.bar:SetMinMaxValues(0, math.max(0.1, duration))
    timer.bar:SetValue(remaining)
    if expired or remaining <= 3 then
        timer.text:SetTextColor(1.00, 0.30, 0.24)
        timer.bar:SetStatusBarColor(0.90, 0.18, 0.12)
        timer:SetBackdropBorderColor(0.95, 0.24, 0.18, 1)
    elseif remaining <= 7 then
        timer.text:SetTextColor(1.00, 0.78, 0.22)
        timer.bar:SetStatusBarColor(0.96, 0.62, 0.12)
        timer:SetBackdropBorderColor(0.90, 0.68, 0.22, 1)
    else
        timer.text:SetTextColor(0.48, 1.00, 0.62)
        timer.bar:SetStatusBarColor(0.28, 0.86, 0.43)
        timer:SetBackdropBorderColor(0.50, 0.78, 0.62, 1)
    end
    timer:Show()

    if picker and picker:IsShown() and picker.mode == "POTION" and
        picker.context and not picker.context.outside then
        picker.turnTimer:SetText(display)
        picker.turnTimer:SetTextColor(timer.text:GetTextColor())
        picker.turnTimer:Show()
    elseif picker and picker.turnTimer then
        picker.turnTimer:Hide()
    end

    local changed = battle.timerExpired ~= expired
    battle.timerExpired = expired
    if expired and picker and picker:IsShown() and picker.mode == "POTION" and
        picker.context and not picker.context.outside then
        self:HideItemPicker()
    end
    if changed and refreshActions then self:RefreshBattle(false) end
end

function UI:RefreshBattle(forceHP)
    if not self.frame or not ns.Controller then return end
    local page = self.frame.pages.battle
    local battle = ns.Controller:GetBattle()
    local profile = ns.Controller:GetProfile()
    local animating = self:IsAnimating()
    local startPending = ns.Controller:IsBattleStartPending()
    local recovering = ns.Controller:IsBattleRecovering()
    local canSubmit = battle and ns.Controller:CanSubmitBattleAction(battle)
    if not battle then
        page.playerCard:Hide()
        page.enemyCard:Hide()
        page.playerSprite:Hide()
        page.enemySprite:Hide()
        page.playerShadow:Hide()
        page.enemyShadow:Hide()
        page.logPanel:Hide()
        page.scenePrompt:Show()
        local active = profile and profile.active and ns.GetCreature(profile.active)
        if recovering then
            page.scenePrompt:SetText("Reconnecting PocketPals with the server...")
        elseif startPending then
            page.scenePrompt:SetText("Waiting for the server to create the encounter...")
        else
            page.scenePrompt:SetText(active and (active.name .. " is ready for an encounter.") or "Choose a starter, then begin an encounter.")
        end
        for _, button in ipairs(page.teamButtons or {}) do button:Hide() end
    else
        local playerSpecies = ns.GetCreature(battle.player.id)
        local enemySpecies = ns.GetCreature(battle.enemy.id)
        page.playerSprite:SetTexture(playerSpecies and ns.GetAsset(playerSpecies.portrait))
        page.enemySprite:SetTexture(enemySpecies and ns.GetAsset(enemySpecies.portrait))
        -- Reassert positional facing after swaps/evolutions replace textures.
        page.playerSprite:SetTexCoord(1, 0, 0, 1)
        page.enemySprite:SetTexCoord(0, 1, 0, 1)
        ApplyStatusTint(page.playerSprite, battle.player.statuses)
        ApplyStatusTint(page.enemySprite, battle.enemy.statuses)
        page.playerSprite:Show()
        page.enemySprite:Show()
        page.playerShadow:Hide()
        page.enemyShadow:Hide()
        page.logPanel:Show()
        page.scenePrompt:Hide()
        for slot, button in ipairs(page.teamButtons or {}) do
            local member = battle.teams and battle.teams.P and battle.teams.P[slot]
            if member then
                local species = ns.GetCreature(member.id)
                local shortName = species and ShortText(species.name, 7) or ("Slot " .. slot)
                button.label:SetText(shortName .. "\n" .. tostring(member.hp or 0) .. " HP")
                button:SetPocketEnabled(not member.active and not member.fainted and canSubmit and not animating)
                if member.active then button:SetBackdropBorderColor(1, 0.82, 0.28, 1) end
                button:Show()
            else
                button:Hide()
            end
        end
        if forceHP or not animating then
            self.visualHP.P = tonumber(battle.player.hp) or 0
            self.visualHP.E = tonumber(battle.enemy.hp) or 0
            self.visualMP.P = tonumber(battle.player.mp) or 0
            self.visualMP.E = tonumber(battle.enemy.mp) or 0
        end
        UpdateUnitCard(page.playerCard, battle.player, self.visualHP.P, self.visualMP.P)
        UpdateUnitCard(page.enemyCard, battle.enemy, self.visualHP.E, self.visualMP.E)
    end

    local anyAffordable = battle and battle.player and HasAffordableMove(battle.player)
    for index, button in ipairs(page.moveButtons) do
        local moveId = battle and battle.player and battle.player.moves[index]
        local move = ns.GetMove(moveId)
        local isFlail = battle and not anyAffordable and index == 4
        button.slot = index
        if isFlail then
            move = ns.GetMove("flail")
            moveId = "flail"
            button.slot = 0
        end
        button.moveId = moveId
        if move then
            local cost = MoveCost(move, battle and battle.player)
            local effectivePower = ns.GetEffectiveMovePower(moveId, battle and battle.player and battle.player.id)
            local suffix = effectivePower and ("  " .. effectivePower .. "P") or "  STATUS"
            button.label:SetText(move.name .. suffix .. "  " .. cost .. " MP")
        else
            button.label:SetText("--")
        end
        local canUse = battle and canSubmit and not battle.forcedSwap and not battle.over and not animating and move ~= nil
        if canUse and not isFlail then
            canUse = (tonumber(battle.player.mp) or 0) >= MoveCost(move, battle.player)
        end
        button:SetPocketEnabled(canUse)
    end
    local active = profile and profile.active ~= nil
    local online = ns.Protocol and ns.Protocol:IsOnline()
    local features = ns.Protocol and ns.Protocol.features or {}
    local canStartBattle = not animating and not startPending and not recovering and not (battle and not battle.over)
    page.wildButton:SetPocketEnabled(active and canStartBattle and (not online or features.wild))
    page.trainerButton:SetPocketEnabled(active and canStartBattle and (not online or features.trainer))
    page.duelButton:SetPocketEnabled(active and canStartBattle and online and features.pvp)
    local canUseItem = battle and canSubmit and not battle.forcedSwap and not battle.practice and not battle.over and not animating
    page.healthPotionButton:SetPocketEnabled(canUseItem and (tonumber(battle.player.hp) or 0) < (tonumber(battle.player.maxHP) or 0))
    page.manaPotionButton:SetPocketEnabled(canUseItem and (tonumber(battle.player.mp) or 0) < (tonumber(battle.player.maxMP) or 0))
    page.captureButton:SetPocketEnabled(battle and canSubmit and not battle.forcedSwap and not battle.over and not animating and battle.mode == "WILD")
    page.forfeitButton:SetPocketEnabled(battle and not battle.over and not animating and not recovering)

    if battle then
        local mode = battle.practice and "Practice " or ""
        if battle.over then
            page.prompt:SetText(battle.practice and "Practice battle complete. Start another encounter when ready." or
                "Battle complete. HP and MP carry over; use Collection items or visit an innkeeper.")
        elseif recovering or battle.recovering then
            page.prompt:SetText("World changed - confirming whether this battle is still active on the server...")
        elseif battle.timerExpired then
            page.prompt:SetText("Time expired - waiting for the server to resolve the automatic action.")
        elseif battle.forcedSwap then
            page.prompt:SetText("Your PocketPal fainted - choose a conscious team member.")
        elseif battle.locked then
            page.prompt:SetText("Action locked - waiting for the round to resolve.")
        else
            local timing = battle.practice and "." or " before the timer expires."
            page.prompt:SetText(mode .. FormatType(string.lower(battle.mode or "wild")) .. " battle - choose an action" .. timing)
        end
    else
        if recovering then
            page.prompt:SetText("Reconnecting to the PocketPals server and checking the previous battle...")
        elseif startPending then
            page.prompt:SetText("Waiting for the server to create the encounter...")
        else
            page.prompt:SetText(active and "Choose Wild Pal, Trainer, or a nearby player." or "Choose your first pal to unlock battles.")
        end
    end
    self:RefreshTurnTimer(false)
end

function UI:RefreshCollection()
    if not self.frame or not ns.Controller then return end
    local page = self.frame.pages.collection
    local profile = ns.Controller:GetProfile() or { owned = {} }
    profile.owned = profile.owned or {}
    local speciesIds = ns.GetCreatureIds()
    local pages = math.max(1, math.ceil(#speciesIds / self.collectionPageSize))
    self.collectionPage = Clamp(self.collectionPage, 1, pages)
    if not self.selectedSpecies then
        self.selectedSpecies = profile.active or speciesIds[1]
        for index, speciesId in ipairs(speciesIds) do
            if speciesId == self.selectedSpecies then
                self.collectionPage = math.ceil(index / self.collectionPageSize)
                break
            end
        end
    end
    page.pageText:SetText("Page " .. self.collectionPage .. " / " .. pages)
    page.previous:SetPocketEnabled(self.collectionPage > 1)
    page.next:SetPocketEnabled(self.collectionPage < pages)
    self.hasActiveReviveCooldown = false

    local first = ((self.collectionPage - 1) * self.collectionPageSize) + 1
    for index, row in ipairs(page.rows) do
        local speciesId = speciesIds[first + index - 1]
        local owned = speciesId and profile.owned[speciesId]
        local rowSpecies = speciesId and ns.GetDisplayCreature(speciesId, owned)
        if rowSpecies then
            row.speciesId = speciesId
            row.portrait.texture:SetTexture(ns.GetAsset(rowSpecies.portrait))
            row.name:SetText(rowSpecies.name)
            local rowOrigin = rowSpecies.zone and ShortText(rowSpecies.zone, 18) or FormatExpansionShort(rowSpecies.expansion)
            row.typeText:SetText(FormatType(rowSpecies.type) .. (rowOrigin and ("  |  " .. rowOrigin) or ""))
            local rowTypeR, rowTypeG, rowTypeB = ns.GetTypeColor(rowSpecies.type)
            row.typeText:SetTextColor(rowTypeR, rowTypeG, rowTypeB)
            local reviveSeconds = ReviveSecondsRemaining(owned)
            if reviveSeconds > 0 then self.hasActiveReviveCooldown = true end
            local resourceState = ""
            if owned and (tonumber(owned.hp) or 0) == 0 then
                resourceState = reviveSeconds > 0 and
                    ("  |  |cffff785eFAINTED " .. FormatReviveTime(reviveSeconds) .. "|r") or
                    "  |  |cff71ff92READY TO REVIVE|r"
            end
            row.level:SetText(owned and ("Level " .. tostring(owned.level or 1) .. "  |  XP " .. tostring(owned.xp or 0) .. resourceState) or "NOT CAPTURED")
            row.level:SetTextColor(owned and 0.72 or 0.62, owned and 0.92 or 0.38, owned and 0.72 or 0.38)
            if profile.active == speciesId then row.activeMark:Show() else row.activeMark:Hide() end
            if self.selectedSpecies == speciesId then row:SetBackdropBorderColor(1, 0.82, 0.28, 1) else StyleButton(row, true) end
            row.portrait.texture:SetDesaturated(not owned)
            row.portrait.texture:SetAlpha(owned and 1 or 0.38)
            row:Show()
        else
            row.speciesId = nil
            row:Hide()
        end
    end

    local baseSpecies = ns.GetCreature(self.selectedSpecies)
    local owned = baseSpecies and profile.owned[self.selectedSpecies]
    local species = baseSpecies and ns.GetDisplayCreature(self.selectedSpecies, owned)
    local details = page.details
    if species then
        details.portrait.texture:SetTexture(ns.GetAsset(species.portrait))
        details.portrait.texture:SetDesaturated(not owned)
        details.portrait.texture:SetAlpha(owned and 1 or 0.38)
        details.name:SetText(species.name)
        local expansionLabel = FormatExpansion(species.expansion)
        local originLabel = expansionLabel and ("  |  " .. expansionLabel) or ""
        if species.zone then originLabel = originLabel .. "  |  " .. species.zone end
        details.typeText:SetText(FormatType(species.type) .. originLabel ..
            (owned and ("  |  Level " .. (owned.level or 1) .. "  |  XP " .. (owned.xp or 0)) or "  |  Not captured"))
        local detailTypeR, detailTypeG, detailTypeB = ns.GetTypeColor(species.type)
        details.typeText:SetTextColor(detailTypeR, detailTypeG, detailTypeB)
        details.description:SetText(species.description)
        local resourceOnline = ns.Protocol and ns.Protocol:IsOnline() and ns.Protocol.features and ns.Protocol.features.resources
        local currentHP = owned and tonumber(owned.hp)
        local maximumHP = owned and tonumber(owned.maxHP)
        local currentMP = owned and tonumber(owned.mp)
        local maximumMP = owned and tonumber(owned.maxMP)
        local reviveSeconds = ReviveSecondsRemaining(owned)
        if reviveSeconds > 0 then self.hasActiveReviveCooldown = true end
        local reviveState = ""
        if currentHP == 0 then
            reviveState = reviveSeconds > 0 and ("  |  Revive in " .. FormatReviveTime(reviveSeconds)) or "  |  Ready to revive"
        end
        details.healthResource:SetText(currentHP and maximumHP and ("HP " .. currentHP .. " / " .. maximumHP .. reviveState) or "HP -- / --")
        details.manaResource:SetText(currentMP and maximumMP and ("MP " .. currentMP .. " / " .. maximumMP) or "MP -- / --")
        details.healthButton.tooltipText = resourceOnline and
            (reviveSeconds > 0 and
                ("This Pal fainted and cannot be revived for " .. FormatReviveTime(reviveSeconds) .. ". The timer also applies at innkeepers.") or
                "Choose the exact eligible potion from your bags. A fainted Pal can be revived after its three-minute cooldown.") or
            "Persistent Pal resources require the matching PocketPals server update."
        details.manaButton.tooltipText = resourceOnline and
            ((currentHP == 0) and "Revive this Pal with a health-restoring potion before restoring mana." or
                "Choose the exact eligible potion from your bags. MP persists between battles.") or
            "Persistent Pal resources require the matching PocketPals server update."
        details.healthButton:SetPocketEnabled(owned ~= nil and resourceOnline and currentHP ~= nil and maximumHP ~= nil and
            currentHP < maximumHP and (currentHP > 0 or reviveSeconds == 0))
        details.manaButton:SetPocketEnabled(owned ~= nil and resourceOnline and currentHP ~= nil and currentHP > 0 and
            currentMP ~= nil and maximumMP ~= nil and currentMP < maximumMP)
        local stats = species.baseStats
        details.stats:SetText((owned and owned.form and "EVOLVED BASE STATS" or "BASE STATS") .. "\n\nHP     " .. stats.maxHP .. "\nATK    " .. stats.attack .. "\nDEF    " .. stats.defense .. "\nSPD    " .. stats.speed)
        local moveNames = { "MOVES", "" }
        local equippedMoves = owned and owned.moves or ns.GetDefaultMoves(self.selectedSpecies)
        for slot = 1, 4 do
            local moveId = equippedMoves and equippedMoves[slot]
            local move = ns.GetMove(moveId)
            moveNames[#moveNames + 1] = tostring(slot) .. ". " .. (move and move.name or moveId or "Empty")
        end
        details.moves:SetText(table.concat(moveNames, "\n"))
        local passive = species.passive or {}
        details.passiveTitle:SetText("PASSIVE - " .. tostring(passive.name or "None"))
        details.passive:SetText(tostring(passive.description or "No passive effect."))
        for index, slot in ipairs(ns.GearSlots or {}) do
            local button = details.gearButtons[index]
            local gear = owned and owned.gear and owned.gear[slot.token]
            local itemName = gear and gear.itemEntry and gear.itemEntry > 0 and (ns.GetItemPresentation(gear.itemEntry)) or "Empty"
            button.label:SetText(slot.name .. ": " .. ShortText(itemName, 15))
            button.tooltipTitle = slot.name .. " - " .. itemName
            button.tooltipText = gear and gear.summary or (slot.role .. ". Click to choose an eligible bag item.")
            button:SetPocketEnabled(owned ~= nil and not profile.practice and ns.Protocol and ns.Protocol:IsOnline())
        end
        details.activeButton.label:SetText(profile.active == self.selectedSpecies and "Currently Active" or "Make Active")
        details.activeButton:SetPocketEnabled(owned ~= nil and profile.active ~= self.selectedSpecies)
        for slot, button in ipairs(details.teamButtons or {}) do
            local teamSpecies = profile.team and profile.team[slot]
            local teamRecord = teamSpecies and profile.owned and profile.owned[teamSpecies]
            local teamDisplay = teamSpecies and ns.GetDisplayCreature(teamSpecies, teamRecord)
            button.label:SetText(tostring(slot) .. ". " .. (teamDisplay and ShortText(teamDisplay.name, 8) or "Empty"))
            button:SetPocketEnabled(owned ~= nil and teamSpecies ~= self.selectedSpecies)
            if teamSpecies == self.selectedSpecies then
                button:SetBackdropBorderColor(1, 0.82, 0.28, 1)
            end
        end

        local currentSpeciesId = owned and ns.GetDisplaySpeciesId and ns.GetDisplaySpeciesId(self.selectedSpecies, owned) or self.selectedSpecies
        local currentSpecies = ns.GetCreature(currentSpeciesId)
        local evolutions = baseSpecies and ns.GetEvolutions and ns.GetEvolutions(currentSpeciesId) or {}
        local evolutionChain = baseSpecies and ns.GetEvolutionChain and ns.GetEvolutionChain(self.selectedSpecies) or evolutions
        local evolutionNames, requiredLevel = {}, 0
        for index, evolution in ipairs(evolutionChain) do
            local target = ns.GetCreature(evolution.to)
            local level = evolution.level or 40
            if target then evolutionNames[#evolutionNames + 1] = "Stage " .. index .. ": " .. target.name .. " (Lv " .. level .. ")" end
        end
        for _, evolution in ipairs(evolutions) do
            local level = evolution.level or 40
            if requiredLevel == 0 or level < requiredLevel then requiredLevel = level end
        end
        details.evolutionTitle:SetText(#evolutionNames > 0 and "EVOLUTION PATH" or "EVOLUTION")
        details.evolutionText:SetText(#evolutionNames > 0 and table.concat(evolutionNames, "\n") or "No known evolution")
        local online = ns.Protocol and ns.Protocol:IsOnline()
        local features = ns.Protocol and ns.Protocol.features or {}
        if #evolutions == 0 then
            if owned and owned.form and #evolutionNames > 0 then
                details.evolveButton.label:SetText("Final Form: " .. tostring(currentSpecies and currentSpecies.name or owned.form))
                details.evolveButton.tooltipText = "This pal has completed its evolution path."
            else
                details.evolveButton.label:SetText("No Evolution")
                details.evolveButton.tooltipText = "This species has no known evolved form."
            end
            details.evolveButton:SetPocketEnabled(false)
        elseif not owned then
            details.evolveButton.label:SetText("Capture to Evolve")
            details.evolveButton.tooltipText = "Capture this pal and raise it to level " .. requiredLevel .. ". Possible forms: " .. table.concat(evolutionNames, ", ") .. "."
            details.evolveButton:SetPocketEnabled(false)
        elseif (owned.level or 1) < requiredLevel then
            details.evolveButton.label:SetText("Evolves at Level " .. requiredLevel)
            details.evolveButton.tooltipText = "Reach level " .. requiredLevel .. ". Possible forms: " .. table.concat(evolutionNames, ", ") .. "."
            details.evolveButton:SetPocketEnabled(false)
        elseif online and not features.evolution then
            details.evolveButton.label:SetText("Server Update Required")
            details.evolveButton.tooltipText = "The connected PocketPals server does not advertise evolution support."
            details.evolveButton:SetPocketEnabled(false)
        elseif #evolutions > 1 and online and not features.branchEvolution then
            details.evolveButton.label:SetText("Server Update Required")
            details.evolveButton.tooltipText = "The connected PocketPals server does not support branching evolution choices."
            details.evolveButton:SetPocketEnabled(false)
        else
            local firstTarget = ns.GetCreature(evolutions[1].to)
            details.evolveButton.label:SetText(#evolutions > 1 and ("Choose Evolution (" .. #evolutions .. ")") or
                ("Evolve into " .. tostring(firstTarget and firstTarget.name or evolutions[1].to)))
            details.evolveButton.tooltipText = (#evolutions > 1 and "Compare the available forms, base stats, passives, and signature moves before choosing." or
                "Advance this pal to the next stage, increase its base stats, and unlock its signature move.")
            details.evolveButton:SetPocketEnabled(owned.canEvolve == true or profile.practice == true or not online)
        end
    end
end

function UI:RefreshProfile()
    if not self.frame or not ns.Controller then return end
    local profile = ns.Controller:GetProfile() or { owned = {} }
    local page = self.frame.pages.profile
    local activeRecord = profile.active and profile.owned and profile.owned[profile.active]
    local active = profile.active and ns.GetDisplayCreature(profile.active, activeRecord)
    if active then
        page.trainer.portrait.texture:SetTexture(ns.GetAsset(active.portrait))
        page.trainer.portrait.texture:SetDesaturated(false)
        page.trainer.activeName:SetText(active.name .. " is your active pal")
    else
        page.trainer.portrait.texture:SetTexture(ns.FallbackLauncher)
        page.trainer.portrait.texture:SetDesaturated(true)
        page.trainer.activeName:SetText("No active pal")
    end
    page.trainer.record:SetText("Wins " .. (profile.wins or 0) .. "     Losses " .. (profile.losses or 0))
    page.trainer.captures:SetText("Captures: " .. (profile.captures or 0))
    page.trainer.rank:SetText("Trainer Rank: " .. (profile.rank or 1))
    page.trainer.seals:SetText("Capture Seals: " .. (profile.seals or 0))
    page.trainer.pending:SetText("Pending move choices: " .. (profile.pendingCount or 0) .. "  |  Level cap: 80")
    page.trainer.mode:SetText(profile.practice and "SESSION-ONLY PRACTICE CARD" or "SERVER-AUTHORITATIVE TRAINER CARD")

    local settings = ns.Controller:GetSettings()
    page.settings.sound:SetChecked(settings.sound and 1 or nil)
    page.settings.launcher:SetChecked(settings.showLauncher and 1 or nil)
    page.settings.practice:SetChecked(settings.practiceFallback and 1 or nil)
    page.settings.scaleValue:SetText(math.floor((settings.scale or 1) * 100 + 0.5) .. "%")
    page.settings.sync:SetPocketEnabled(ns.Protocol and ns.Protocol:IsOnline())
end

function UI:RefreshStatus()
    if not self.frame or not ns.Controller then return end
    local state, reason = ns.Controller:GetServerStatus()
    if state == "online" then
        if ns.Protocol and ns.Protocol.masterEnabled == false then
            self.frame.status:SetText("SERVER: BATTLES OFF")
            self.frame.status:SetTextColor(1, 0.58, 0.20)
        else
            self.frame.status:SetText("SERVER: ONLINE")
            self.frame.status:SetTextColor(0.34, 1, 0.42)
        end
    elseif state == "checking" then
        self.frame.status:SetText("SERVER: CHECKING")
        self.frame.status:SetTextColor(0.78, 0.84, 0.82)
    else
        self.frame.status:SetText("MODE: PRACTICE")
        self.frame.status:SetTextColor(1, 0.78, 0.24)
    end
    self.frame.status.tooltipText = reason
end

function UI:RefreshStarter()
    if not self.frame or not ns.Controller then return end
    local profile = ns.Controller:GetProfile()
    if profile and profile._loading then return end
    local hasOwned = false
    if profile and profile.owned then
        for _ in pairs(profile.owned) do hasOwned = true break end
    end
    if not hasOwned then self.frame.starterOverlay:Show() else self.frame.starterOverlay:Hide() end
end

function UI:RefreshAll()
    if not self.frame then return end
    self:RefreshBattlefieldBackground()
    self:RefreshStatus()
    self:RefreshBattle(false)
    self:RefreshCollection()
    self:RefreshProfile()
    self:RefreshStarter()
end

function UI:ShowItemPickerLoading(mode, title, context)
    if not self.frame then self:Create() end
    local overlay = self.frame.itemPickerOverlay
    overlay.mode = mode
    overlay.context = context
    overlay.title:SetText(title or "Choose an Item")
    overlay.subtitle:SetText("Reading eligible items from the server...")
    overlay.loading:Show()
    overlay.empty:Hide()
    overlay.previous:Hide()
    overlay.next:Hide()
    overlay.pageText:Hide()
    overlay.confirm:Hide()
    for _, row in ipairs(overlay.rows) do row:Hide() end
    overlay:Show()
    self.frame:Show()
end

function UI:ShowItemPicker(mode, context, rows)
    if not self.frame then self:Create() end
    local overlay = self.frame.itemPickerOverlay
    self.pickerRows = rows or {}
    self.pickerPage = 1
    overlay.mode = mode
    overlay.context = context
    if mode == "GEAR" then
        local slot = context and ns.GearSlotByToken[context.slot]
        overlay.title:SetText("Choose a " .. (slot and slot.name or "Pet Item"))
        overlay.subtitle:SetText("The selected real item becomes a permanent pet imprint.")
    else
        overlay.title:SetText("Choose the Exact Potion")
        if context and context.outside then
            local profile = ns.Controller and ns.Controller:GetProfile()
            local record = context.species and profile and profile.owned and profile.owned[context.species]
            local species = context.species and ns.GetDisplayCreature(context.species, record)
            overlay.subtitle:SetText("For " .. tostring(species and species.name or "this Pal") ..
                ": base, received, and wasted amounts are validated before consumption.")
        else
            overlay.subtitle:SetText("Base, received, and wasted amounts are calculated by the server before use.")
        end
    end
    overlay.loading:Hide()
    overlay.confirm:Hide()
    overlay:Show()
    self.frame:Show()
    self:RefreshItemPicker()
end

local function FormatPotionRestore(hp, mp)
    local parts = {}
    hp, mp = tonumber(hp) or 0, tonumber(mp) or 0
    if hp > 0 then parts[#parts + 1] = "+" .. hp .. " HP" end
    if mp > 0 then parts[#parts + 1] = "+" .. mp .. " MP" end
    return #parts > 0 and table.concat(parts, " / ") or "None"
end

function UI:RefreshItemPicker()
    if not self.frame then return end
    local overlay = self.frame.itemPickerOverlay
    local pages = math.max(1, math.ceil(#self.pickerRows / 6))
    self.pickerPage = Clamp(self.pickerPage, 1, pages)
    local first = ((self.pickerPage - 1) * 6) + 1
    for index, row in ipairs(overlay.rows) do
        local data = self.pickerRows[first + index - 1]
        if data then
            row.data = data
            local itemName, icon = ns.GetItemPresentation(data.itemEntry)
            row.icon:SetTexture(icon)
            row.name:SetText(itemName .. "  |cff9a9a9a(#" .. tostring(data.itemEntry) .. ")|r")
            if overlay.mode == "GEAR" then
                row.summary:SetText((data.summary or "No effect summary supplied.") .. "  |cffb8d8ffPet Lv " .. tostring(data.requiredLevel or 1) .. "+|r")
            else
                row.summary:SetText(
                    "|cffffd766Base:|r " .. FormatPotionRestore(data.hp, data.mp) ..
                    "  |cffb8d8ffPet Lv " .. tostring(data.requiredLevel or 1) .. "+|r\n" ..
                    "|cff6dff92Will receive:|r " .. FormatPotionRestore(data.receivedHP, data.receivedMP) .. "\n" ..
                    "|cffff7878Wasted:|r " .. FormatPotionRestore(data.wastedHP, data.wastedMP))
            end
            row.count:SetText("Bag x" .. tostring(data.count or 0))
            row:Show()
        else
            row.data = nil
            row:Hide()
        end
    end
    if #self.pickerRows == 0 then overlay.empty:Show() else overlay.empty:Hide() end
    overlay.pageText:SetText("Page " .. self.pickerPage .. " / " .. pages)
    if #self.pickerRows > 0 then overlay.pageText:Show() else overlay.pageText:Hide() end
    if #self.pickerRows > 6 then
        overlay.previous:Show()
        overlay.next:Show()
    else
        overlay.previous:Hide()
        overlay.next:Hide()
    end
    if #self.pickerRows > 6 then
        overlay.previous:SetPocketEnabled(self.pickerPage > 1)
        overlay.next:SetPocketEnabled(self.pickerPage < pages)
    end
end

function UI:ShowGearConfirmation(data)
    if not self.frame or not data then return end
    local overlay = self.frame.itemPickerOverlay
    local confirm = overlay.confirm
    local itemName, icon = ns.GetItemPresentation(data.itemEntry)
    local slot = overlay.context and ns.GearSlotByToken[overlay.context.slot]
    confirm.data = data
    confirm.icon:SetTexture(icon)
    confirm.itemName:SetText(itemName .. "  (Bag x" .. tostring(data.count or 0) .. ")")
    confirm.text:SetText("This permanently consumes one real item and overwrites the pet's current " ..
        tostring(slot and slot.name or "equipment") .. " imprint. The old imprint is NOT returned.\n\n" ..
        tostring(data.summary or "No effect summary supplied."))
    confirm:Show()
end

function UI:HideItemPicker()
    if self.frame and self.frame.itemPickerOverlay then
        self.frame.itemPickerOverlay.confirm:Hide()
        self.frame.itemPickerOverlay:Hide()
        self.frame.itemPickerOverlay.context = nil
        if self.frame.itemPickerOverlay.turnTimer then self.frame.itemPickerOverlay.turnTimer:Hide() end
    end
    self.pickerRows = {}
    self.pickerPage = 1
end

local function ResizeEvolutionPortrait(portrait, size)
    SetSize(portrait, size + 8, size + 8)
    SetSize(portrait.texture, size, size)
end

function UI:ShowEvolutionChoices(speciesId)
    if not self.frame then self:Create() end
    local overlay = self.frame.evolutionChoiceOverlay
    local baseSpecies = ns.GetCreature(speciesId)
    local profile = ns.Controller and ns.Controller:GetProfile() or { owned = {} }
    local owned = profile.owned and profile.owned[speciesId]
    local currentSpeciesId = owned and ns.GetDisplaySpeciesId and ns.GetDisplaySpeciesId(speciesId, owned) or speciesId
    local currentSpecies = ns.GetCreature(currentSpeciesId)
    local choices = ns.GetEvolutions and ns.GetEvolutions(currentSpeciesId) or {}
    if not overlay or not baseSpecies or #choices < 2 or not owned then return end

    overlay.baseSpecies = speciesId
    overlay.subtitle:SetText((currentSpecies and currentSpecies.name or baseSpecies.name) .. " keeps its level, XP, equipped items, and chosen moves.")
    local online = ns.Protocol and ns.Protocol:IsOnline()
    local supportsBranches = not online or (ns.Protocol.features and ns.Protocol.features.branchEvolution)
    for index, card in ipairs(overlay.cards) do
        local evolution = choices[index]
        local target = evolution and ns.GetCreature(evolution.to)
        if target then
            local level = evolution.level or 40
            local stats = target.baseStats or {}
            local signature = target.learnset and target.learnset[6] and ns.GetMove(target.learnset[6][2])
            local passive = target.passive or {}
            card.portrait.texture:SetTexture(ns.GetAsset(target.portrait))
            card.name:SetText(target.name)
            local expansionLabel = target.zone or FormatExpansion(target.expansion)
            card.role:SetText("Level " .. level .. (expansionLabel and ("  |  " .. expansionLabel) or "") ..
                "  |  Signature: " .. tostring(signature and signature.name or "Unknown"))
            card.stats:SetText("HP " .. tostring(stats.maxHP or 0) .. "   ATK " .. tostring(stats.attack or 0) ..
                "   DEF " .. tostring(stats.defense or 0) .. "   SPD " .. tostring(stats.speed or 0))
            card.passive:SetText("|cffe3b8ff" .. tostring(passive.name or "No passive") .. "|r\n" .. tostring(passive.description or ""))
            card.button.baseSpecies = speciesId
            card.button.targetSpecies = evolution.to
            if (owned.level or 1) < level then
                card.button.label:SetText("Requires Level " .. level)
                card.button:SetPocketEnabled(false)
            elseif not supportsBranches then
                card.button.label:SetText("Server Update Required")
                card.button:SetPocketEnabled(false)
            else
                card.button.label:SetText("Evolve into " .. target.name)
                local serverChoice = owned.evolutionChoices and owned.evolutionChoices[evolution.to]
                card.button:SetPocketEnabled(profile.practice == true or not online or
                    (owned.canEvolve == true and (not serverChoice or serverChoice.eligible == true)))
            end
            card:Show()
        else
            card:Hide()
        end
    end
    overlay:Show()
end

function UI:ShowEvolution(event)
    if not event or not event.from or not event.to then return end
    if not self.frame then self:Create() end
    local fromSpecies = ns.GetCreature(event.from)
    local toSpecies = ns.GetCreature(event.to)
    if not fromSpecies or not toSpecies then return end

    local overlay = self.frame.evolutionOverlay
    overlay.event = event
    overlay.elapsed = 0
    overlay.finished = false
    overlay.fromPortrait.texture:SetTexture(ns.GetAsset(fromSpecies.portrait))
    overlay.toPortrait.texture:SetTexture(ns.GetAsset(toSpecies.portrait))
    ResizeEvolutionPortrait(overlay.fromPortrait, 224)
    ResizeEvolutionPortrait(overlay.toPortrait, 224)
    overlay.fromPortrait:SetAlpha(1)
    overlay.toPortrait:SetAlpha(0)
    overlay.result:SetText(fromSpecies.name .. " evolved into " .. toSpecies.name .. "!")
    overlay.result:SetAlpha(0)
    overlay.note:SetAlpha(0)
    overlay.flash:SetAlpha(0)
    overlay.flash:Hide()

    local red, green, blue = ns.GetTypeColor(toSpecies.type)
    overlay.flash:SetVertexColor(red, green, blue, 1)
    for _, particle in ipairs(overlay.particles) do
        particle:SetVertexColor(red, green, blue, 1)
        particle:SetAlpha(0)
        particle:Show()
    end

    overlay:SetScript("OnUpdate", function(self, elapsed)
        self.elapsed = self.elapsed + math.min(elapsed or 0, 0.08)
        local t = self.elapsed
        local centerY = 18

        for index, particle in ipairs(self.particles) do
            local phase = ((index - 1) / #self.particles) * math.pi * 2
            local radius
            if t < 1.15 then
                radius = 154 - (82 * (t / 1.15))
            else
                radius = 72 + (84 * math.min(1, (t - 1.15) / 1.10))
            end
            local angle = phase + (t * (1.75 + ((index % 2) * 0.32)))
            particle:ClearAllPoints()
            particle:SetPoint("CENTER", overlay, "CENTER", math.cos(angle) * radius, centerY + math.sin(angle) * radius)
            particle:SetAlpha(math.min(0.92, t * 1.6) * math.max(0, 1 - math.max(0, t - 2.35) / 0.65))
            local particleSize = 34 + (12 * math.sin((t * 6) + index))
            SetSize(particle, particleSize, particleSize)
        end

        if t < 1.15 then
            local pulse = 224 + (10 * math.sin(t * 12))
            ResizeEvolutionPortrait(self.fromPortrait, pulse)
            self.fromPortrait:SetAlpha(1)
            self.toPortrait:SetAlpha(0)
        elseif t < 1.42 then
            local flashProgress = (t - 1.15) / 0.27
            self.flash:Show()
            self.flash:SetAlpha(math.sin(flashProgress * math.pi) * 0.92)
            self.fromPortrait:SetAlpha(math.max(0, 1 - flashProgress))
            self.toPortrait:SetAlpha(math.min(1, flashProgress))
            ResizeEvolutionPortrait(self.toPortrait, 168 + (56 * flashProgress))
        else
            self.flash:Hide()
            self.fromPortrait:SetAlpha(0)
            self.toPortrait:SetAlpha(1)
            local settle = math.min(1, (t - 1.42) / 0.70)
            local overshoot = math.sin(settle * math.pi) * 24
            ResizeEvolutionPortrait(self.toPortrait, 224 + overshoot)
            self.result:SetAlpha(math.min(1, (t - 1.42) * 2.4))
            self.note:SetAlpha(math.min(1, math.max(0, t - 1.78) * 2.0))
        end

        if t >= 3.20 and not self.finished then
            self.finished = true
            self:SetScript("OnUpdate", nil)
            self:Hide()
            for _, particle in ipairs(self.particles) do particle:Hide() end
            self.flash:Hide()
            overlay.event = nil
            UI:RefreshAll()
            if ns.Controller and ns.Controller.OnEvolutionFinished then
                ns.Controller:OnEvolutionFinished()
            end
        end
    end)

    overlay:Show()
    self.frame:Show()
end

function UI:ShowLearning(entry)
    if not entry then return end
    if not self.frame then self:Create() end
    local overlay = self.frame.learningOverlay
    local profile = ns.Controller and ns.Controller:GetProfile() or { owned = {} }
    local owned = profile.owned and profile.owned[entry.species]
    local species = ns.GetDisplayCreature(entry.species, owned)
    local move = ns.GetMove(entry.move)
    if not species or not move then return end
    overlay.entry = entry
    overlay.moveName:SetText(move.name)
    overlay.levelText:SetText(species.name .. " reached a level " .. tostring(entry.level or "?") .. " move milestone.")
    local progression = ns.GetMoveProgression(entry.move, ns.GetDisplaySpeciesId(entry.species, owned))
    local learnedLevel = owned and owned.level or entry.level or 1
    overlay.description:SetText(progression.name .. " technique - " .. move.description .. "  Mana " .. tostring(MoveCost(move, learnedLevel)) .. "  |  Accuracy " .. tostring(move.accuracy or 100) .. "%")
    overlay.icon:SetTexture(ns.GetAsset((move.visual and (move.visual.impact or move.visual.projectile or move.visual.aura)) or "Impact_Normal"))
    local moves = owned and owned.moves or ns.GetDefaultMoves(entry.species)
    for slot, button in ipairs(overlay.moveButtons) do
        local oldId = moves and moves[slot]
        local oldMove = oldId and ns.GetMove(oldId)
        button.name:SetText(tostring(slot) .. ". Replace " .. (oldMove and oldMove.name or "Empty Slot"))
        button.summary:SetText(oldMove and oldMove.description or "Learn the new move in this empty slot.")
        button.icon:SetTexture(ns.GetAsset(oldMove and oldMove.visual and (oldMove.visual.impact or oldMove.visual.projectile or oldMove.visual.aura) or "Impact_Normal"))
    end
    self:SetLearningPending(false)
    overlay:Show()
    self.frame:Show()
end

function UI:HideLearning()
    if self.frame and self.frame.learningOverlay then
        self.frame.learningOverlay.entry = nil
        self.frame.learningOverlay:Hide()
    end
end

function UI:SetLearningPending(pending)
    if not self.frame or not self.frame.learningOverlay then return end
    local overlay = self.frame.learningOverlay
    for _, button in ipairs(overlay.moveButtons) do button:SetPocketEnabled(not pending) end
    overlay.decline:SetPocketEnabled(not pending)
    overlay.prompt:SetText(pending and "Saving the move choice..." or "Replace one of the four equipped moves:")
end

function UI:ShowOffer(offerId, challenger, expires)
    if not self.frame then return end
    local overlay = self.frame.inviteOverlay
    overlay.offerId = offerId
    overlay.text:SetText((challenger or "A nearby trainer") .. " challenges you to a PocketPals battle!\nOffer expires in " .. tostring(expires or 20) .. " seconds.")
    overlay:Show()
    self.frame:Show()
end

function UI:HideOffer()
    if self.frame then
        self.frame.inviteOverlay.offerId = nil
        self.frame.inviteOverlay:Hide()
    end
end

function UI:ResetTransientOverlays()
    if not self.frame then return end
    self:HideItemPicker()
    self:HideLearning()
    self:HideOffer()

    local choice = self.frame.evolutionChoiceOverlay
    if choice then
        choice.baseSpecies = nil
        choice:Hide()
    end

    local evolution = self.frame.evolutionOverlay
    if evolution then
        evolution:SetScript("OnUpdate", nil)
        evolution.event = nil
        evolution.finished = false
        if evolution.flash then evolution.flash:Hide() end
        for _, particle in ipairs(evolution.particles or {}) do particle:Hide() end
        evolution:Hide()
    end
end

function UI:Create()
    if self.frame then return self.frame end
    local frame = CreateFrame("Frame", "PocketPalsFrame", UIParent)
    SetSize(frame, 880, 680)
    frame:SetPoint("CENTER")
    frame:SetFrameStrata("DIALOG")
    frame:SetToplevel(true)
    frame:SetClampedToScreen(true)
    frame:SetMovable(true)
    frame:EnableMouse(true)
    frame:RegisterForDrag("LeftButton")
    frame:SetScript("OnDragStart", function(self)
        if ns.Controller then self:StartMoving() end
    end)
    frame:SetScript("OnDragStop", function(self)
        self:StopMovingOrSizing()
        if ns.Controller then ns.Controller:SaveWindowPosition() end
    end)
    frame:SetScript("OnUpdate", function(self, elapsed)
        elapsed = elapsed or 0
        self.turnRefreshElapsed = (self.turnRefreshElapsed or 0) + elapsed
        if self.turnRefreshElapsed >= 0.1 then
            self.turnRefreshElapsed = 0
            UI:RefreshTurnTimer(true)
        end

        if not UI.hasActiveReviveCooldown or not self.pages or not self.pages.collection or
            not self.pages.collection:IsShown() then
            self.reviveRefreshElapsed = 0
        else
            self.reviveRefreshElapsed = (self.reviveRefreshElapsed or 0) + elapsed
            if self.reviveRefreshElapsed >= 1 then
                self.reviveRefreshElapsed = 0
                UI:RefreshCollection()
            end
        end
    end)
    frame:SetBackdrop(BACKDROP)
    frame:SetBackdropColor(0.035, 0.065, 0.075, 0.99)
    frame:SetBackdropBorderColor(0.78, 0.88, 0.65, 1)
    frame:Hide()
    self.frame = frame

    frame.header = CreatePanel(frame, 850, 47, ns.Palette.mid)
    frame.header:SetPoint("TOP", frame, "TOP", 0, -10)
    frame.title = CreateLabel(frame.header, "GameFontNormalHuge", "POCKETPALS", "LEFT", frame.header, "LEFT", 16, 0)
    frame.subtitle = CreateLabel(frame.header, "GameFontHighlightSmall", "AZEROTH CREATURE LEAGUE", "LEFT", frame.title, "RIGHT", 15, -2)
    frame.status = CreateLabel(frame.header, "GameFontNormal", "SERVER: CHECKING", "RIGHT", frame.header, "RIGHT", -47, 0)
    local close = CreateFrame("Button", nil, frame.header, "UIPanelCloseButton")
    close:SetPoint("RIGHT", frame.header, "RIGHT", 3, 0)
    close:SetScript("OnClick", function() frame:Hide() end)

    frame.tabs = {}
    local tabNames = { { "battle", "BATTLE" }, { "collection", "COLLECTION" }, { "profile", "TRAINER" } }
    for index, data in ipairs(tabNames) do
        local button = CreateButton(frame, 270, 31, data[2])
        button:SetPoint("TOPLEFT", frame, "TOPLEFT", 22 + ((index - 1) * 278), -62)
        button:SetScript("OnClick", function() UI:SetTab(data[1]) end)
        frame.tabs[data[1]] = button
    end

    frame.content = CreateFrame("Frame", nil, frame)
    frame.content:SetPoint("TOPLEFT", frame, "TOPLEFT", 16, -100)
    frame.content:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -16, 16)
    frame.pages = {}
    CreateBattlePage(frame)
    CreateCollectionPage(frame)
    CreateProfilePage(frame)
    CreateStarterOverlay(frame)
    CreateInviteOverlay(frame)
    CreateItemPickerOverlay(frame)
    CreateLearningOverlay(frame)
    CreateEvolutionChoiceOverlay(frame)
    CreateEvolutionOverlay(frame)
    CreateAnimationPool(frame.pages.battle.scene)
    self:SetTab("battle")
    return frame
end

function UI:Toggle()
    if not self.frame then self:Create() end
    if self.frame:IsShown() then
        self.frame:Hide()
    else
        self.frame:Show()
        self:RefreshAll()
    end
end

function UI:Show(tabName)
    if not self.frame then self:Create() end
    self.frame:Show()
    if tabName then self:SetTab(tabName) else self:RefreshAll() end
end
