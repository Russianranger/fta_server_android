local ADDON_NAME = ...
local COMMAND_TEXT = ".ah"
local CHAT_TYPE = "SAY"
local serverEnabled = false
local lastStatusTime = 0

local PAPERDOLL_LAUNCHER_DOCK_VERSION = 20260518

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

    function dock:Unregister(id)
        if self.entries then
            self.entries[id] = nil
        end

        self:Layout()
    end

    function dock:Layout()
        self:InstallHooks()

        local parent = self:GetParentFrame()
        local buttons = {}

        for id, entry in pairs(self.entries or {}) do
            if entry and entry.button then
                table.insert(buttons, {
                    id = id,
                    button = entry.button,
                    order = tonumber(entry.order) or 1000,
                })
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

    dock:InstallHooks()
    return dock
end

local function SendAuctionCommand()
    if serverEnabled then
        SendChatMessage(COMMAND_TEXT, CHAT_TYPE)
    end
end

local function ShowTooltip(self)
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
    GameTooltip:SetText("Auction House", 1, 0.82, 0)
    GameTooltip:AddLine("Access the mobile auction house.", 1, 1, 1)
    GameTooltip:Show()
end

local function HideTooltip()
    GameTooltip:Hide()
end

local function CreateAHButton()
    local dock = EnsurePaperDollLauncherDock()
    local parent = dock:GetParentFrame()

    if _G["PaperDollAHButton"] then
        dock:Register("PaperDollAH", _G["PaperDollAHButton"], 10)
        return
    end

    local button = CreateFrame("Button", "PaperDollAHButton", parent)
    button:SetWidth(32)
    button:SetHeight(32)

    -- Rounded-square launcher background.
    local bg = button:CreateTexture(nil, "BACKGROUND")
    bg:SetTexture("Interface\\AddOns\\PaperDollAH\\Media\\LauncherBackground.tga")
    bg:SetWidth(32)
    bg:SetHeight(32)
    bg:SetPoint("CENTER", button, "CENTER", 0, 0)
    bg:SetVertexColor(0.15, 0.15, 0.15, 0.95)
    button.bg = bg

    -- Custom Auction House icon.
    local icon = button:CreateTexture(nil, "ARTWORK")
    icon:SetTexture("Interface\\AddOns\\PaperDollAH\\Media\\LauncherIcon.tga")
    icon:SetWidth(26)
    icon:SetHeight(26)
    icon:SetPoint("CENTER", button, "CENTER", 0, 0)
    icon:SetTexCoord(0, 1, 0, 1)
    button.icon = icon

    -- Rounded-square border.
    local border = button:CreateTexture(nil, "OVERLAY")
    border:SetTexture("Interface\\AddOns\\PaperDollAH\\Media\\LauncherBorder.tga")
    border:SetWidth(32)
    border:SetHeight(32)
    border:SetPoint("TOPLEFT", button, "TOPLEFT", 0, 0)
    button.border = border

    -- Rounded-square mouseover glow.
    button:SetHighlightTexture("Interface\\AddOns\\PaperDollAH\\Media\\LauncherHighlight.tga")
    local highlight = button:GetHighlightTexture()
    if highlight then
        highlight:SetBlendMode("ADD")
        highlight:SetWidth(32)
        highlight:SetHeight(32)
        highlight:ClearAllPoints()
        highlight:SetPoint("CENTER", button, "CENTER", 0, 0)
    end

    button:SetScript("OnMouseDown", function(self)
        self.bg:ClearAllPoints()
        self.bg:SetPoint("CENTER", self, "CENTER", 1, -1)

        self.icon:ClearAllPoints()
        self.icon:SetPoint("CENTER", self, "CENTER", 1, -1)
    end)

    button:SetScript("OnMouseUp", function(self)
        self.bg:ClearAllPoints()
        self.bg:SetPoint("CENTER", self, "CENTER", 0, 0)

        self.icon:ClearAllPoints()
        self.icon:SetPoint("CENTER", self, "CENTER", 0, 0)
    end)

    button:SetScript("OnClick", function()
        SendAuctionCommand()
    end)

    button:SetScript("OnEnter", ShowTooltip)
    button:SetScript("OnLeave", HideTooltip)

    dock:Register("PaperDollAH", button, 10)
end

local function SetServerEnabled(enabled)
    serverEnabled = enabled
    if enabled then
        CreateAHButton()
    else
        local dock = EnsurePaperDollLauncherDock()
        dock:Unregister("PaperDollAH")
        if _G.PaperDollAHButton then
            if GameTooltip:IsOwned(_G.PaperDollAHButton) then
                GameTooltip:Hide()
            end
            _G.PaperDollAHButton:Hide()
        end
    end
end

local function RequestServerStatus()
    local name = UnitName("player")
    if name then
        SendAddonMessage("PDAH", "STATUS", "WHISPER", name)
    end
end

local loader = CreateFrame("Frame")
loader:RegisterEvent("PLAYER_ENTERING_WORLD")
loader:RegisterEvent("CHAT_MSG_ADDON")
loader:SetScript("OnEvent", function(self, event, prefix, message, channel, sender)
    if event == "PLAYER_ENTERING_WORLD" then
        SetServerEnabled(false)
        RequestServerStatus()
    elseif prefix == "PDAH" and channel == "WHISPER" and sender == UnitName("player") then
        if message == "ENABLED" or message == "DISABLED" then
            lastStatusTime = GetTime()
            SetServerEnabled(message == "ENABLED")
        end
    end
end)

local elapsedSinceRequest = 0
loader:SetScript("OnUpdate", function(self, elapsed)
    elapsedSinceRequest = elapsedSinceRequest + elapsed
    if elapsedSinceRequest >= 10 then
        elapsedSinceRequest = 0
        if GetTime() - lastStatusTime > 30 then
            SetServerEnabled(false)
        end
        RequestServerStatus()
    end
end)

SLASH_PAPERDOLLAH1 = "/paperdollah"
SLASH_PAPERDOLLAH2 = "/pdah"
SlashCmdList["PAPERDOLLAH"] = function()
    SendAuctionCommand()
end
