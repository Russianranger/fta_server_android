local PREFIX = "BLINKCHG"
local BLINK_SPELL_ID = 1953
local DEFAULT_RECHARGE = 15
local GCD_CUTOFF = 1.5

local frame = CreateFrame("Frame", "BlinkChargesFrame")
local knownButtons = {}
local blinkName = GetSpellInfo(BLINK_SPELL_ID) or "Blink"
local origGetActionCount = GetActionCount
local origGetActionCooldown = GetActionCooldown
local origIsStackableAction = IsStackableAction
local origIsUsableAction = IsUsableAction
local state = {
    charges = 2,
    blinkEnd = 0,
    chargeEnd = 0,
    suppressCooldownSyncUntil = 0,
    bridgeSeen = false,
}

local stockPrefixes = {
    "ActionButton",
    "MultiBarBottomLeftButton",
    "MultiBarBottomRightButton",
    "MultiBarRightButton",
    "MultiBarLeftButton",
    "BonusActionButton",
}

local function IsOverrideActionContext()
    if UnitHasVehicleUI and UnitHasVehicleUI("player") then
        return true
    end

    if UnitInVehicle and UnitInVehicle("player") then
        return true
    end

    if UnitControllingVehicle and UnitControllingVehicle("player") then
        return true
    end

    if UnitIsPossessed and UnitIsPossessed("player") then
        return true
    end

    if CanExitVehicle and CanExitVehicle() then
        return true
    end

    if GetBonusBarOffset and GetBonusBarOffset() == 5 then
        return true
    end

    return false
end

local function Print(msg)
    DEFAULT_CHAT_FRAME:AddMessage("|cff66ccffBlinkCharges:|r " .. msg)
end

local function EnsureDB()
    if type(BlinkChargesDB) ~= "table" then
        BlinkChargesDB = {}
    end

    if type(BlinkChargesDB.rechargeDuration) ~= "number" or BlinkChargesDB.rechargeDuration <= 0 then
        BlinkChargesDB.rechargeDuration = DEFAULT_RECHARGE
    end
end

local function SecondsFromMs(ms)
    ms = tonumber(ms) or 0
    if ms <= 0 then
        return 0
    end

    return ms / 1000
end

local function GetDisplayedCharges()
    local now = GetTime()
    if state.blinkEnd and state.blinkEnd > now then
        return 0
    end

    if state.chargeEnd and state.chargeEnd > now then
        return 1
    end

    return 2
end

local function GetButtonAction(button)
    if not button then
        return nil
    end

    if type(button.GetAction) == "function" then
        local kind, action = button:GetAction()
        if kind == "action" and type(action) == "number" then
            return action
        end
    end

    if button._state_type == "action" and type(button._state_action) == "number" then
        return button._state_action
    end

    if type(button.action) == "number" then
        return button.action
    end

    local attrAction = button.GetAttribute and button:GetAttribute("action")
    if type(attrAction) == "number" then
        return attrAction
    end

    if ActionButton_GetPagedID then
        local pagedAction = ActionButton_GetPagedID(button)
        if type(pagedAction) == "number" then
            return pagedAction
        end
    end

    return nil
end

local function GetSpellIdFromLink(link)
    if type(link) ~= "string" then
        return nil
    end

    return tonumber(link:match("spell:(%d+)"))
end

local function AddSpellId(ids, spellId)
    if spellId and spellId > 0 then
        ids[spellId] = true
    end
end

local function AddSpellName(names, spellName)
    if spellName and spellName ~= "" then
        names[spellName] = true
    end
end

local function AddSpellInfoFromId(ids, names, spellId)
    if not spellId or spellId <= 0 then
        return
    end

    AddSpellId(ids, spellId)
    AddSpellName(names, GetSpellInfo(spellId))
end

local function AddSpellInfoFromBook(ids, names, bookIndex, bookType)
    if not bookIndex then
        return
    end

    local resolvedBookType = bookType or BOOKTYPE_SPELL
    AddSpellName(names, GetSpellInfo(bookIndex, resolvedBookType))
    AddSpellId(ids, GetSpellIdFromLink(GetSpellLink(bookIndex, resolvedBookType)))
end

local function GetActionSpellKeys(action)
    local ids = {}
    local names = {}
    if not action or not HasAction(action) then
        return ids, names
    end

    local actionType, actionId, actionSubType, actionSpellId = GetActionInfo(action)
    if actionType ~= "spell" then
        return ids, names
    end

    AddSpellInfoFromId(ids, names, actionId)
    AddSpellInfoFromId(ids, names, actionSpellId)
    AddSpellInfoFromBook(ids, names, actionId, actionSubType)

    return ids, names
end

local function MacroCastsBlink(macroId)
    if not macroId or not GetMacroInfo then
        return false
    end

    local _, _, body = GetMacroInfo(macroId)
    if type(body) ~= "string" then
        return false
    end

    body = string.lower(body)
    if body:find("1953", 1, true) then
        return true
    end

    for line in body:gmatch("[^\r\n]+") do
        if line:match("^%s*/cast[^%a].*%f[%a]blink%f[%A]")
            or line:match("^%s*/castsequence[^%a].*%f[%a]blink%f[%A]")
            or line:match("^%s*/use[^%a].*%f[%a]blink%f[%A]") then
            return true
        end
    end

    return false
end

local function IsBlinkAction(action)
    if IsOverrideActionContext() then
        return false
    end

    if not action or not HasAction(action) then
        return false
    end

    local actionType, id = GetActionInfo(action)
    if actionType == "spell" then
        local spellIds = GetActionSpellKeys(action)
        return spellIds[BLINK_SPELL_ID] == true
    end

    if actionType == "macro" then
        return MacroCastsBlink(id)
    end

    return false
end

local function IsActiveGlobalCooldown(start, duration, enable)
    return start and duration and enable ~= 0 and start > 0 and duration > 0 and duration <= 2.5 and (start + duration) > GetTime()
end

local function GetBlinkRechargeCooldown()
    EnsureDB()

    local now = GetTime()
    local endTime = 0
    if state.blinkEnd and state.blinkEnd > now then
        endTime = state.blinkEnd
    elseif state.chargeEnd and state.chargeEnd > now then
        endTime = state.chargeEnd
    end

    if endTime <= now then
        return nil
    end

    local duration = BlinkChargesDB.rechargeDuration or DEFAULT_RECHARGE
    return endTime - duration, duration, 1
end

local function InstallActionHooks()
    if frame.BlinkChargesActionHooksInstalled then
        return
    end

    if origGetActionCount then
        GetActionCount = function(action)
            if IsBlinkAction(action) then
                return GetDisplayedCharges()
            end

            return origGetActionCount(action)
        end
    end

    if origIsStackableAction then
        IsStackableAction = function(action)
            if IsBlinkAction(action) then
                return 1
            end

            return origIsStackableAction(action)
        end
    end

    if origGetActionCooldown then
        GetActionCooldown = function(action)
            if IsBlinkAction(action) then
                local start, duration, enable = origGetActionCooldown(action)
                if IsActiveGlobalCooldown(start, duration, enable) then
                    return start, duration, enable
                end

                start, duration, enable = GetBlinkRechargeCooldown()
                if start then
                    return start, duration, enable
                end

                return 0, 0, 1
            end

            return origGetActionCooldown(action)
        end
    end

    if origIsUsableAction then
        IsUsableAction = function(action)
            if IsBlinkAction(action) then
                return GetDisplayedCharges() > 0, false
            end

            return origIsUsableAction(action)
        end
    end

    frame.BlinkChargesActionHooksInstalled = true
end

local function GetButtonName(button)
    if button and button.GetName then
        return button:GetName()
    end

    return nil
end

local function GetButtonIcon(button)
    if not button then
        return nil
    end

    if button.icon then
        return button.icon
    end

    local name = GetButtonName(button)
    if name then
        return _G[name .. "Icon"]
    end

    return nil
end

local function GetNativeCountText(button)
    if not button then
        return nil
    end

    if button.count then
        return button.count
    end

    local name = GetButtonName(button)
    if name then
        return _G[name .. "Count"]
    end

    return nil
end

local function GetButtonCooldown(button)
    if not button then
        return nil
    end

    if button.cooldown then
        return button.cooldown
    end

    local name = GetButtonName(button)
    if name then
        return _G[name .. "Cooldown"]
    end

    return nil
end

local function IsElvUIButton(button)
    if not button or not IsAddOnLoaded or not IsAddOnLoaded("ElvUI") then
        return false
    end

    local name = GetButtonName(button)
    if name and name:match("^ElvUI_") then
        return true
    end

    return button.config and button.icon and button.cooldown
end

local function EnsureFallbackText(button)
    if not button or button.BlinkChargesText then
        return button and button.BlinkChargesText
    end

    if InCombatLockdown and InCombatLockdown() then
        return nil
    end

    local text = button:CreateFontString(nil, "OVERLAY", "NumberFontNormalLarge")
    text:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", -2, 1)
    text:SetJustifyH("RIGHT")
    text:SetTextColor(1, 1, 1)
    text:SetShadowColor(0, 0, 0, 1)
    text:SetShadowOffset(1, -1)
    text:Hide()

    button.BlinkChargesText = text
    return text
end

local function SetChargeText(button, charges)
    local textValue = tostring(charges)
    local nativeText = GetNativeCountText(button)
    if nativeText then
        nativeText:SetText(textValue)
        nativeText:Show()

        if button.BlinkChargesText then
            button.BlinkChargesText:SetText("")
            button.BlinkChargesText:Hide()
        end

        return
    end

    local text = EnsureFallbackText(button)
    if text then
        text:SetText(textValue)
        text:Show()
    end
end

local function ClearChargeText(button)
    if not button then
        return
    end

    if button.BlinkChargesWasBlink then
        local nativeText = GetNativeCountText(button)
        if nativeText then
            nativeText:SetText("")
        end
    end

    if button.BlinkChargesText then
        button.BlinkChargesText:SetText("")
        button.BlinkChargesText:Hide()
    end
end

local function SetButtonBrightness(button, charges)
    if IsElvUIButton(button) then
        return
    end

    local icon = GetButtonIcon(button)
    if not icon then
        return
    end

    if charges >= 2 then
        if icon.SetDesaturated then
            icon:SetDesaturated(false)
        end

        icon:SetVertexColor(1, 1, 1)
        button.saturationLocked = nil
    elseif charges == 1 then
        if icon.SetDesaturated then
            icon:SetDesaturated(false)
        end

        icon:SetVertexColor(0.72, 0.72, 0.72)
        button.saturationLocked = nil
    else
        if icon.SetDesaturated then
            icon:SetDesaturated(true)
        end

        icon:SetVertexColor(0.4, 0.4, 0.4)
        button.saturationLocked = true
    end
end

local function ResetButtonBrightness(button)
    if not button or not button.BlinkChargesWasBlink then
        return
    end

    if IsElvUIButton(button) then
        button.BlinkChargesWasBlink = nil
        return
    end

    local icon = GetButtonIcon(button)
    if icon then
        if icon.SetDesaturated then
            icon:SetDesaturated(false)
        end

        icon:SetVertexColor(1, 1, 1)
    end

    button.saturationLocked = nil
    button.BlinkChargesWasBlink = nil
end

local function UpdateButtonCooldown(button, action)
    if IsElvUIButton(button) then
        return
    end

    local cooldown = GetButtonCooldown(button)
    if not cooldown or not CooldownFrame_SetTimer or not GetActionCooldown then
        return
    end

    local start, duration, enable = GetActionCooldown(action)
    CooldownFrame_SetTimer(cooldown, start or 0, duration or 0, enable or 1)
end

local function RegisterButton(button)
    if not button or knownButtons[button] then
        return
    end

    knownButtons[button] = true
end

local function UpdateButton(button)
    if not button then
        return
    end

    if IsOverrideActionContext() then
        ClearChargeText(button)
        ResetButtonBrightness(button)
        return false
    end

    local action = GetButtonAction(button)
    if IsBlinkAction(action) then
        local charges = GetDisplayedCharges()
        button.BlinkChargesWasBlink = true
        SetChargeText(button, charges)
        SetButtonBrightness(button, charges)
        UpdateButtonCooldown(button, action)
        return true
    end

    ClearChargeText(button)
    ResetButtonBrightness(button)
    return false
end

local function ScanStockButtons()
    for _, prefix in ipairs(stockPrefixes) do
        for i = 1, 12 do
            RegisterButton(_G[prefix .. i])
        end
    end
end

local function ScanElvUIButtons()
    for bar = 1, 10 do
        for i = 1, 12 do
            RegisterButton(_G["ElvUI_Bar" .. bar .. "Button" .. i])
        end
    end
end

local labRegistered
local function RegisterLibActionButton()
    if labRegistered or not LibStub then
        return
    end

    local LAB = LibStub("LibActionButton-1.0-ElvUI", true) or LibStub("LibActionButton-1.0", true)
    if not LAB or not LAB.RegisterCallback then
        return
    end

    LAB.RegisterCallback(frame, "OnButtonCreated", function(_, button)
        RegisterButton(button)
        UpdateButton(button)
    end)

    LAB.RegisterCallback(frame, "OnButtonUpdate", function(_, button)
        RegisterButton(button)
        UpdateButton(button)
    end)

    if LAB.buttonRegistry then
        for button in pairs(LAB.buttonRegistry) do
            RegisterButton(button)
        end
    end

    labRegistered = true
end

local function UpdateAllButtons()
    ScanStockButtons()
    ScanElvUIButtons()
    RegisterLibActionButton()

    if IsOverrideActionContext() then
        for button in pairs(knownButtons) do
            ClearChargeText(button)
            ResetButtonBrightness(button)
        end

        state.lastMatched = 0
        return
    end

    local matched = 0
    for button in pairs(knownButtons) do
        if UpdateButton(button) then
            matched = matched + 1
        end
    end
    state.lastMatched = matched
end

local function HasActiveTimer()
    local now = GetTime()
    return (state.blinkEnd and state.blinkEnd > now)
        or (state.chargeEnd and state.chargeEnd > now)
        or (state.suppressCooldownSyncUntil and state.suppressCooldownSyncUntil > now)
end

local updateElapsed = 0
local function OnUpdate(_, elapsed)
    updateElapsed = updateElapsed + elapsed
    if updateElapsed < 0.2 then
        return
    end

    updateElapsed = 0
    UpdateAllButtons()

    if not HasActiveTimer() then
        frame:SetScript("OnUpdate", nil)
    end
end

local function StartUpdates()
    frame:SetScript("OnUpdate", OnUpdate)
end

local function UpdateFromClientCooldown()
    if state.bridgeSeen then
        return
    end

    if GetTime() < (state.suppressCooldownSyncUntil or 0) then
        return
    end

    local start, duration, enabled = GetSpellCooldown(BLINK_SPELL_ID)
    if enabled == 1 and start and duration and duration > GCD_CUTOFF then
        state.blinkEnd = start + duration
        BlinkChargesDB.rechargeDuration = duration
    elseif state.blinkEnd and state.blinkEnd <= GetTime() then
        state.blinkEnd = 0
    end
end

local function HandleLocalBlinkCast()
    EnsureDB()

    local now = GetTime()
    local charges = GetDisplayedCharges()
    if charges >= 2 then
        state.chargeEnd = now + BlinkChargesDB.rechargeDuration
        state.blinkEnd = 0
        state.suppressCooldownSyncUntil = now + 0.35
    elseif charges == 1 then
        state.chargeEnd = 0
        local start, duration, enabled = GetSpellCooldown(BLINK_SPELL_ID)
        if enabled == 1 and start and duration and duration > GCD_CUTOFF then
            state.blinkEnd = start + duration
            BlinkChargesDB.rechargeDuration = duration
        else
            state.blinkEnd = now + BlinkChargesDB.rechargeDuration
        end
    end

    state.charges = GetDisplayedCharges()
    UpdateAllButtons()
    StartUpdates()
end

local function ApplyBridgeMessage(message)
    if type(message) ~= "string" or message == "" or message == "Q" or message == "QUERY" then
        return
    end

    if message:sub(1, #PREFIX + 1) == PREFIX .. "\t" then
        message = message:sub(#PREFIX + 2)
    end

    local charges, blinkMs, chargeMs = message:match("^(%d+)%s+(%d+)%s+(%d+)")
    if not charges then
        return
    end

    EnsureDB()

    local now = GetTime()
    charges = tonumber(charges) or 2
    blinkMs = tonumber(blinkMs) or 0
    chargeMs = tonumber(chargeMs) or 0

    state.bridgeSeen = true
    state.charges = charges
    state.blinkEnd = now + SecondsFromMs(blinkMs)
    state.chargeEnd = now + SecondsFromMs(chargeMs)
    state.suppressCooldownSyncUntil = 0

    UpdateAllButtons()
    StartUpdates()
end

local function RequestBridgeState()
    if RegisterAddonMessagePrefix then
        RegisterAddonMessagePrefix(PREFIX)
    end

    if SendAddonMessage and UnitName("player") then
        SendAddonMessage(PREFIX, "Q", "WHISPER", UnitName("player"))
    end
end

local function SafeHook(name, func)
    if type(_G[name]) == "function" and hooksecurefunc then
        hooksecurefunc(name, func)
    end
end

local function Initialize()
    EnsureDB()
    InstallActionHooks()
    UpdateAllButtons()
    RegisterLibActionButton()
    RequestBridgeState()

    SafeHook("ActionButton_Update", UpdateAllButtons)
    SafeHook("ActionButton_UpdateCount", UpdateAllButtons)
    SafeHook("ActionButton_UpdateCooldown", UpdateAllButtons)
    SafeHook("ActionButton_UpdateUsable", UpdateAllButtons)

    Print("loaded")
end

frame:SetScript("OnEvent", function(_, event, ...)
    if event == "PLAYER_LOGIN" then
        Initialize()
    elseif event == "PLAYER_ENTERING_WORLD" then
        UpdateAllButtons()
        RequestBridgeState()
    elseif event == "CHAT_MSG_ADDON" then
        local prefix, message = ...
        if prefix == PREFIX then
            ApplyBridgeMessage(message)
        elseif type(prefix) == "string" and prefix:sub(1, #PREFIX + 1) == PREFIX .. "\t" then
            ApplyBridgeMessage(prefix)
        end
    elseif event == "UNIT_SPELLCAST_SUCCEEDED" then
        local unit, spellName, _, _, spellID = ...
        if unit == "player" and (spellID == BLINK_SPELL_ID or spellName == blinkName) then
            HandleLocalBlinkCast()
        end
    elseif event == "SPELL_UPDATE_COOLDOWN" or event == "ACTIONBAR_UPDATE_COOLDOWN" then
        UpdateFromClientCooldown()
        UpdateAllButtons()
        StartUpdates()
    elseif event == "ACTIONBAR_SLOT_CHANGED"
        or event == "ACTIONBAR_PAGE_CHANGED"
        or event == "UPDATE_BONUS_ACTIONBAR"
        or event == "UPDATE_SHAPESHIFT_FORM"
        or event == "UNIT_ENTERED_VEHICLE"
        or event == "UNIT_EXITED_VEHICLE"
        or event == "VEHICLE_UPDATE"
        or event == "PLAYER_CONTROL_LOST"
        or event == "PLAYER_CONTROL_GAINED"
        or event == "PET_BAR_UPDATE"
        or event == "UNIT_PET"
        or event == "PLAYER_TALENT_UPDATE"
        or event == "UPDATE_MACROS" then
        UpdateAllButtons()
    end
end)

frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("PLAYER_ENTERING_WORLD")
frame:RegisterEvent("CHAT_MSG_ADDON")
frame:RegisterEvent("UNIT_SPELLCAST_SUCCEEDED")
frame:RegisterEvent("SPELL_UPDATE_COOLDOWN")
frame:RegisterEvent("ACTIONBAR_UPDATE_COOLDOWN")
frame:RegisterEvent("ACTIONBAR_SLOT_CHANGED")
frame:RegisterEvent("ACTIONBAR_PAGE_CHANGED")
frame:RegisterEvent("UPDATE_BONUS_ACTIONBAR")
frame:RegisterEvent("UPDATE_SHAPESHIFT_FORM")
frame:RegisterEvent("UNIT_ENTERED_VEHICLE")
frame:RegisterEvent("UNIT_EXITED_VEHICLE")
frame:RegisterEvent("VEHICLE_UPDATE")
frame:RegisterEvent("PLAYER_CONTROL_LOST")
frame:RegisterEvent("PLAYER_CONTROL_GAINED")
frame:RegisterEvent("PET_BAR_UPDATE")
frame:RegisterEvent("UNIT_PET")
frame:RegisterEvent("PLAYER_TALENT_UPDATE")
frame:RegisterEvent("UPDATE_MACROS")

SLASH_BLINKCHARGES1 = "/blinkcharges"
SLASH_BLINKCHARGES2 = "/bc"
SlashCmdList.BLINKCHARGES = function(msg)
    EnsureDB()
    msg = string.lower(msg or "")

    local recharge = msg:match("^recharge%s+(%d+%.?%d*)")
    if recharge then
        BlinkChargesDB.rechargeDuration = tonumber(recharge) or DEFAULT_RECHARGE
        Print("fallback recharge set to " .. BlinkChargesDB.rechargeDuration .. " seconds")
        return
    end

    if msg == "reset" then
        state.blinkEnd = 0
        state.chargeEnd = 0
        state.charges = 2
        RequestBridgeState()
        UpdateAllButtons()
        Print("state reset and bridge queried")
        return
    end

    RequestBridgeState()
    Print("charges=" .. GetDisplayedCharges() .. ", matched=" .. (state.lastMatched or 0) .. ", fallback recharge=" .. BlinkChargesDB.rechargeDuration .. "s, bridge=" .. (state.bridgeSeen and "yes" or "no"))
end
