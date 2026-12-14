local ADDON_NAME = ...

WarcraftXLControl = WarcraftXLControl or {}
local WXL = WarcraftXLControl

WXL.ADDON_NAME = ADDON_NAME or "WarcraftXLControl"
WXL.displayName = "WarcraftXL Control"
WXL.bridgeAvailable = false
WXL.bridgeVersion = 0
WXL.widgets = WXL.widgets or {}

WXL.renderProfiles = {
    { label = "Default native D3D9", value = 0 },
    { label = "FXAA Medium", value = 1 },
    { label = "SSAO Low + FXAA", value = 2 },
    { label = "SSAO Medium + FXAA", value = 3 },
}

WXL.facingModes = {
    { label = "Off", value = 0 },
    { label = "Ground (depth-tested)", value = 1 },
    { label = "Overlay (always visible)", value = 2 },
}

WXL.chevronShapes = {
    { label = "Classic polished V", value = 0 },
    { label = "Wide V", value = 1 },
    { label = "Sharp V", value = 2 },
    { label = "Arrowhead", value = 3 },
}

local function ChatPrefix()
    return "|cff66ccffWarcraftXL:|r "
end

function WXL.Print(message)
    local text = ChatPrefix() .. tostring(message or "")
    if DEFAULT_CHAT_FRAME then
        DEFAULT_CHAT_FRAME:AddMessage(text)
    end
end

local function NativeFunction(name)
    local value = _G[name]
    return type(value) == "function" and value or nil
end

function WXL.DetectBridge()
    WXL.bridgeAvailable = false
    WXL.bridgeVersion = 0

    local available = NativeFunction("WarcraftXL_IsAvailable")
    local version = NativeFunction("WarcraftXL_GetVersion")
    local getter = NativeFunction("WarcraftXL_GetOption")
    local setter = NativeFunction("WarcraftXL_SetOption")
    local saver = NativeFunction("WarcraftXL_SaveOptions")
    if not available or not version or not getter or not setter or not saver then
        return false
    end

    local okAvailable, isAvailable = pcall(available)
    local okVersion, apiVersion = pcall(version)
    if okAvailable and isAvailable and okVersion and tonumber(apiVersion) then
        WXL.bridgeAvailable = true
        WXL.bridgeVersion = tonumber(apiVersion) or 0
    end
    return WXL.bridgeAvailable
end

function WXL.GetOption(key)
    if not WXL.bridgeAvailable then return nil end
    local getter = NativeFunction("WarcraftXL_GetOption")
    if not getter then return nil end
    local ok, value = pcall(getter, key)
    if not ok then return nil end
    return tonumber(value)
end

function WXL.SetOption(key, value, saveNow)
    if not WXL.bridgeAvailable then return false, nil end
    local setter = NativeFunction("WarcraftXL_SetOption")
    if not setter then return false, nil end

    local ok, accepted, normalized = pcall(setter, key, tonumber(value))
    if not ok or not accepted then
        return false, nil
    end

    if saveNow then
        WXL.SaveOptions(false)
    end
    return true, tonumber(normalized)
end

function WXL.SaveOptions(showResult)
    if not WXL.bridgeAvailable then return false end
    local saver = NativeFunction("WarcraftXL_SaveOptions")
    if not saver then return false end
    local ok, saved = pcall(saver)
    saved = ok and saved and true or false
    if showResult then
        WXL.Print(saved and "Settings saved." or "Settings could not be saved; check Logs\\d3d9proxy.log.")
    elseif not saved then
        WXL.Print("Changes are active for this session, but could not be saved; check Logs\\d3d9proxy.log.")
    end
    return saved
end

function WXL.ResetOptions()
    if not WXL.bridgeAvailable then return false end
    local resetter = NativeFunction("WarcraftXL_ResetOptions")
    if not resetter then return false end
    local ok, reset = pcall(resetter)
    if not ok or not reset then return false, false end
    local saved = WXL.SaveOptions(false)
    WXL.RefreshAll()
    return true, saved
end

function WXL.OptionLabel(options, value)
    value = tonumber(value)
    for _, option in ipairs(options or {}) do
        if option.value == value then return option.label end
    end
    return "Unknown"
end

function WXL.RefreshAll()
    if WXL.Panel and WXL.Panel.Refresh then WXL.Panel:Refresh() end
end

function WXL.TogglePanel()
    if not WXL.Panel and WXL.CreatePanel then WXL.CreatePanel() end
    if not WXL.Panel then return end
    if WXL.Panel:IsShown() then
        WXL.Panel:Hide()
    else
        WXL.Panel:Show()
        WXL.Panel:Refresh()
    end
end

function WXL.OpenPanel()
    if not WXL.Panel and WXL.CreatePanel then WXL.CreatePanel() end
    if not WXL.Panel then return end
    WXL.Panel:Show()
    WXL.Panel:Refresh()
end

local function InitializeDatabase()
    WarcraftXLControlDB = WarcraftXLControlDB or {}
end

local function HandleSlash(message)
    local command = string.lower((message or ""):match("^%s*(.-)%s*$") or "")
    if command == "reset" then
        local reset, saved = WXL.ResetOptions()
        if reset and saved then
            WXL.Print("Defaults restored and saved.")
        elseif not reset then
            WXL.Print("Defaults could not be restored; the native WarcraftXL bridge is unavailable.")
        end
        return
    elseif command == "save" then
        WXL.SaveOptions(true)
        return
    elseif command == "objects" or command == "object" or command == "go" then
        if WXL.OpenObjectEditor then
            WXL.OpenObjectEditor()
        else
            WXL.OpenPanel()
        end
        return
    end
    WXL.TogglePanel()
end

SLASH_WARCRAFTXLCONTROL1 = "/wxl"
SLASH_WARCRAFTXLCONTROL2 = "/warcraftxl"
SlashCmdList["WARCRAFTXLCONTROL"] = HandleSlash

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("ADDON_LOADED")
eventFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
eventFrame:SetScript("OnEvent", function(self, event, arg1)
    if event == "ADDON_LOADED" and arg1 == WXL.ADDON_NAME then
        InitializeDatabase()
        WXL.DetectBridge()
        if WXL.CreatePanel then WXL.CreatePanel() end
        WXL.RefreshAll()
    elseif event == "PLAYER_ENTERING_WORLD" then
        WXL.DetectBridge()
        WXL.RefreshAll()
    end
end)
