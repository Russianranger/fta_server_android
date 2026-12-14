local WXL = WarcraftXLControl
local UI = WXL.UI

local PANEL_NAME = "WarcraftXLControlPanel"

local chevronCounts = {
    { label = "Single", value = 1 },
    { label = "Double", value = 2 },
    { label = "Triple", value = 3 },
}

local tabs = {
    { label = "General" },
    { label = "Normal" },
    { label = "Elites" },
    { label = "Bosses" },
    { label = "Dragon Tail" },
    { label = "Objects" },
}

local function AddWidget(page, widget)
    page.widgets = page.widgets or {}
    table.insert(page.widgets, widget)
    return widget
end

local function CreateNote(parent, text, x, y, width)
    local note = parent:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
    note:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y)
    note:SetWidth(width)
    note:SetJustifyH("LEFT")
    note:SetJustifyV("TOP")
    note:SetTextColor(0.72, 0.76, 0.80)
    note:SetText(text)
    return note
end

local function CreatePage(panel)
    local page = CreateFrame("Frame", nil, panel)
    page:SetPoint("TOPLEFT", panel, "TOPLEFT", 18, -126)
    page:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -18, 58)
    page.widgets = {}
    UI.StyleCard(page)
    page:Hide()
    return page
end

local function CreateGeneralPage(panel)
    local page = CreatePage(panel)
    UI.CreateSectionTitle(page, "Live controls", 10, -8)

    page.bridgeText = page:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    page.bridgeText:SetPoint("TOPLEFT", page, "TOPLEFT", 12, -39)
    page.bridgeText:SetWidth(680)
    page.bridgeText:SetJustifyH("LEFT")

    page.profileText = page:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
    page.profileText:SetPoint("TOPLEFT", page, "TOPLEFT", 12, -61)
    page.profileText:SetWidth(680)
    page.profileText:SetJustifyH("LEFT")

    AddWidget(page, UI.CreateCheck(page, "Enable unit outlines", "outline.enabled", 8, -88,
        "Turns WarcraftXL's unit outline pass on or off. This takes effect immediately."))
    AddWidget(page, UI.CreateCheck(page, "Show facing markers for your target", "facing.showTarget", 8, -119,
        "Allows chevrons on the unit you currently have targeted."))
    AddWidget(page, UI.CreateCheck(page, "Show facing markers for mouseover units", "facing.showMouseover", 365, -119,
        "Allows chevrons on the unit beneath your mouse cursor."))

    AddWidget(page, UI.CreateCycle(page, "Facing-marker rendering", "facing.mode", WXL.facingModes, 12, -162, 286,
        "Left-click for the next mode; right-click for the previous mode. Ground markers respect depth, while overlay markers stay visible through units."))
    AddWidget(page, UI.CreateCycle(page, "Saved renderer profile (next launch)", "render.savedProfile", WXL.renderProfiles, 372, -162, 286,
        "Changes the renderer profile stored for the next launch. The active renderer cannot be safely rebuilt while the game is running."))

    CreateNote(page,
        "Outlines and facing markers now run independently. Chevron appearance, count, distance, scale, and model-size response update live. Renderer profile changes apply after a full relaunch.",
        12, -229, 680)

    page.saveButton = UI.CreateButton(page, "Save all settings", 12, -291, 170, function()
        WXL.SaveOptions(true)
        panel:Refresh()
    end)
    page.resetButton = UI.CreateButton(page, "Restore WarcraftXL defaults", 194, -291, 220, function()
        StaticPopup_Show("WARCRAFTXL_RESET_OPTIONS")
    end)

    CreateNote(page,
        "Tip: /wxl toggles this panel. Use /wxl objects to open the GM GameObject editor.",
        12, -334, 680)

    return page
end

local function CreateChevronPage(panel, category, title, description, categoryKind)
    local page = CreatePage(panel)
    local prefix = category .. "."
    local isBoss = categoryKind == "boss"
    local isElite = categoryKind == "elite"
    local maximumDistance = isBoss and 40.0 or isElite and 30.0 or 20.0
    local maximumScale = isBoss and 8.0 or isElite and 7.0 or 6.0
    local maximumModelFactor = isBoss and 6.0 or isElite and 5.0 or 4.0

    UI.CreateSectionTitle(page, title, 10, -8)
    CreateNote(page, description, 174, -23, 520)

    AddWidget(page, UI.CreateCheck(page, "Enable these chevrons", prefix .. "enabled", 8, -43,
        "Enables or disables this category without changing its saved appearance."))
    AddWidget(page, UI.CreateCycle(page, "Chevron shape", prefix .. "shape", WXL.chevronShapes, 12, -84, 276,
        "Selects the generated chevron silhouette. Left-click advances; right-click goes back."))
    AddWidget(page, UI.CreateCycle(page, "Chevron count", prefix .. "count", chevronCounts, 372, -84, 190,
        "Draw one, two, or three chevrons for this unit category."))

    AddWidget(page, UI.CreateSlider(page, "Forward distance", prefix .. "distance", 16, -158, 246,
        isBoss and 0.50 or 0.25, maximumDistance, 0.25, 2,
        "Base distance from the model's origin to the front chevron tip, before model-size scaling."))
    AddWidget(page, UI.CreateSlider(page, "Spacing", prefix .. "spacing", 16, -214, 246,
        0.10, 5.00, 0.10, 2,
        "Additional distance between each chevron when double or triple markers are selected."))
    AddWidget(page, UI.CreateSlider(page, "Overall scale", prefix .. "scale", 16, -270, 246,
        0.25, maximumScale, 0.05, 2,
        "Scales the complete chevron before the separate width and length adjustments."))
    AddWidget(page, UI.CreateSlider(page, "Width", prefix .. "width", 16, -326, 246,
        0.35, 3.00, 0.05, 2,
        "Widens or narrows the chevron so the frontal direction is easier to read."))
    AddWidget(page, UI.CreateSlider(page, "Length", prefix .. "length", 16, -382, 246,
        0.35, 3.00, 0.05, 2,
        "Makes the chevron arms longer or shorter without changing their width."))

    AddWidget(page, UI.CreateSlider(page, "Opacity", prefix .. "opacity", 376, -158, 246,
        0.05, 1.00, 0.05, 2,
        "Controls marker transparency. Lower values are more transparent."))
    AddWidget(page, UI.CreateSlider(page, "Maximum model factor", prefix .. "maxModelFactor", 376, -214, 246,
        1.00, maximumModelFactor, 0.05, 2,
        "Caps size-aware growth. For example, 1.50 permits up to 50 percent growth and 2.00 permits up to 100 percent."))
    AddWidget(page, UI.CreateSlider(page, "Distance model influence", prefix .. "distanceModelWeight", 376, -270, 246,
        0.00, 2.00, 0.05, 2,
        "Controls how strongly a large model pushes the chevron farther away. Zero disables model-based distance growth."))
    AddWidget(page, UI.CreateSlider(page, "Size model influence", prefix .. "sizeModelWeight", 376, -326, 246,
        0.00, 2.00, 0.05, 2,
        "Controls how strongly a large model enlarges the chevron. Zero keeps its visual size fixed."))

    CreateNote(page,
        "Changes preview live. Slider values are written to disk when you release the mouse or move off the slider.",
        376, -389, 310)

    return page
end

local function CreateTailPage(panel)
    local page = CreatePage(panel)
    UI.CreateSectionTitle(page, "Dragonkin tail-sweep marker", 10, -8)
    CreateNote(page,
        "Optional rear marker for Dragonkin targets and mouseovers. It uses the selected unit category's chevron design, then applies the multipliers below.",
        12, -42, 680)

    AddWidget(page, UI.CreateCheck(page, "Enable Dragonkin rear marker", "tail.enabled", 8, -90,
        "Shows an additional rear-facing marker on Dragonkin. This feature is off by default."))

    AddWidget(page, UI.CreateSlider(page, "Rear distance multiplier", "tail.distanceMultiplier", 16, -151, 246,
        1.00, 4.00, 0.05, 2,
        "Multiplies the front marker's distance to place the tail warning farther behind the unit."))
    AddWidget(page, UI.CreateSlider(page, "Rear scale multiplier", "tail.scaleMultiplier", 16, -215, 246,
        0.25, 4.00, 0.05, 2,
        "Multiplies the front marker's scale for the rear warning."))
    AddWidget(page, UI.CreateSlider(page, "Rear width", "tail.width", 376, -151, 246,
        0.35, 3.00, 0.05, 2,
        "Additional width multiplier applied only to the tail warning."))
    AddWidget(page, UI.CreateSlider(page, "Rear length", "tail.length", 376, -215, 246,
        0.35, 3.00, 0.05, 2,
        "Additional length multiplier applied only to the tail warning."))
    AddWidget(page, UI.CreateSlider(page, "Rear opacity", "tail.opacity", 376, -279, 246,
        0.05, 1.00, 0.05, 2,
        "Controls tail-warning transparency independently of the front marker."))

    CreateNote(page,
        "The tail marker is an orientation aid, not a guarantee of a creature's exact tail-sweep spell radius. Ground mode respects scene depth; overlay mode favors visibility.",
        12, -357, 680)

    return page
end

StaticPopupDialogs["WARCRAFTXL_RESET_OPTIONS"] = {
    text = "Restore every WarcraftXL renderer and chevron setting to its default value?",
    button1 = YES,
    button2 = NO,
    OnAccept = function()
        local reset, saved = WXL.ResetOptions()
        if reset and saved then
            WXL.Print("Defaults restored and saved.")
        elseif not reset then
            WXL.Print("Defaults could not be restored; check Logs\\d3d9proxy.log.")
        end
    end,
    timeout = 0,
    whileDead = 1,
    hideOnEscape = 1,
}

function WXL.CreatePanel()
    if WXL.Panel then return WXL.Panel end

    local panel = CreateFrame("Frame", PANEL_NAME, UIParent)
    panel:SetSize(750, 620)
    panel:SetPoint("CENTER", UIParent, "CENTER", 0, 15)
    panel:SetFrameStrata("DIALOG")
    panel:SetToplevel(true)
    panel:SetMovable(true)
    panel:EnableMouse(true)
    panel:SetClampedToScreen(true)
    panel:RegisterForDrag("LeftButton")
    panel:SetScript("OnDragStart", function(self) self:StartMoving() end)
    panel:SetScript("OnDragStop", function(self) self:StopMovingOrSizing() end)
    UI.StylePanel(panel)

    local crest = panel:CreateTexture(nil, "ARTWORK")
    crest:SetTexture(WXL.MEDIA .. "WarcraftXLIcon.tga")
    crest:SetSize(52, 52)
    crest:SetPoint("TOPLEFT", panel, "TOPLEFT", 30, -19)

    local title = panel:CreateFontString(nil, "ARTWORK", "GameFontNormalLarge")
    title:SetPoint("TOP", panel, "TOP", 0, -17)
    title:SetText("WarcraftXL Control")
    title:SetTextColor(0.61, 0.93, 1.00)

    local subtitle = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
    subtitle:SetPoint("TOP", title, "BOTTOM", 0, -5)
    subtitle:SetText("Live renderer, marker, and GM GameObject controls")
    subtitle:SetTextColor(0.72, 0.76, 0.80)

    local close = CreateFrame("Button", nil, panel)
    close:SetSize(26, 26)
    close:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -30, -20)
    close:SetScript("OnClick", function() panel:Hide() end)
    UI.StyleCloseButton(close)

    panel.pages = {
        CreateGeneralPage(panel),
        CreateChevronPage(panel, "normal", "Normal-unit chevrons",
            "Appearance and model-size response for ordinary units.", "normal"),
        CreateChevronPage(panel, "elite", "Elite-unit chevrons",
            "One shared style for elite, rare-elite, and rare creatures.", "elite"),
        CreateChevronPage(panel, "boss", "Boss chevrons",
            "Separate, more prominent settings for world-boss-rank units.", "boss"),
        CreateTailPage(panel),
        WXL.CreateObjectEditorPage(panel, CreatePage, CreateNote),
    }

    panel.tabButtons = {}
    local tabWidth = 108
    local tabGap = 6
    for index, tab in ipairs(tabs) do
        local button = CreateFrame("Button", nil, panel)
        button:SetSize(tabWidth, 27)
        button:SetPoint("TOPLEFT", panel, "TOPLEFT", 31 + (index - 1) * (tabWidth + tabGap), -91)
        button:SetText(tab.label)
        UI.StyleButton(button)
        local selection = button:CreateTexture(nil, "OVERLAY")
        selection:SetTexture(WXL.MEDIA .. "FrameEdgeH.tga")
        selection:SetPoint("BOTTOMLEFT", button, "BOTTOMLEFT", 8, 1)
        selection:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", -8, 1)
        selection:SetHeight(5)
        selection:SetVertexColor(0.60, 0.94, 1.00)
        selection:Hide()
        button.Selection = selection
        button.tabIndex = index
        button:SetScript("OnClick", function(self)
            panel:SelectTab(self.tabIndex)
            panel:Refresh()
        end)
        panel.tabButtons[index] = button
    end

    panel.footer = panel:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
    panel.footer:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 24, 24)
    panel.footer:SetWidth(700)
    panel.footer:SetJustifyH("LEFT")
    panel.footer:SetText("WarcraftXL bridge status is checked whenever this panel opens or the world loads.")
    panel.footer:SetTextColor(0.55, 0.60, 0.66)

    function panel:SelectTab(index)
        index = tonumber(index) or 1
        if not self.pages[index] then index = 1 end
        if index == 6 and (not WXL.ObjectEditor or not WXL.ObjectEditor.authorized) then
            index = 1
        end

        self.selectedTab = index
        for pageIndex, page in ipairs(self.pages) do
            if pageIndex == index then page:Show() else page:Hide() end
        end
        for buttonIndex, button in ipairs(self.tabButtons) do
            if buttonIndex == index then
                button:Disable()
                button.Selection:Show()
            else
                button:Enable()
                button.Selection:Hide()
            end
        end

        local page = self.pages[index]
        if page and page.objectEditorManaged and page.Refresh then page:Refresh() end
    end

    function panel:Refresh()
        local available = WXL.DetectBridge()
        local objectEditor = WXL.ObjectEditor
        local objectAllowed = objectEditor and objectEditor.authorized
        local objectButton = self.tabButtons[6]

        if objectButton then
            if objectAllowed then objectButton:Show() else objectButton:Hide() end
        end
        if not objectAllowed and self.selectedTab == 6 then
            self:SelectTab(1)
        end

        for _, page in ipairs(self.pages) do
            if page.objectEditorManaged then
                if page.Refresh then page:Refresh() end
            else
                for _, widget in ipairs(page.widgets or {}) do
                    if widget.SetBridgeEnabled then widget:SetBridgeEnabled(available) end
                    if available and widget.Refresh then
                        widget:Refresh()
                    elseif not available then
                        if widget.Button then widget.Button:SetText("Unavailable") end
                        if widget.ValueText then widget.ValueText:SetText("--") end
                    end
                end
            end
        end

        local general = self.pages[1]
        if available then
            local active = WXL.GetOption("render.activeProfile")
            local saved = WXL.GetOption("render.savedProfile")
            general.bridgeText:SetText("|cff66ff99Connected|r  -  Native control API " .. tostring(WXL.bridgeVersion))
            general.profileText:SetText("Active renderer: |cffffffff" .. WXL.OptionLabel(WXL.renderProfiles, active)
                .. "|r     Saved for next launch: |cffffffff" .. WXL.OptionLabel(WXL.renderProfiles, saved) .. "|r")
            general.saveButton:Enable()
            general.resetButton:Enable()
            self.footer:SetText("Live changes are active now. Renderer-profile changes take effect on the next full client launch.")
        else
            general.bridgeText:SetText("|cffff6666Native WarcraftXL control bridge is unavailable.|r")
            general.profileText:SetText("Launch with the matching WarcraftXL.dll and d3d9.dll, then fully restart the client.")
            general.saveButton:Disable()
            general.resetButton:Disable()
            self.footer:SetText("Renderer controls are read-only because the native WarcraftXL bridge was not detected.")
        end

        if self.selectedTab == 6 and objectAllowed then
            if objectEditor.nativeAvailable and (objectEditor.serverProtocol or 0) >= 2 then
                self.footer:SetText("GM-only server editor connected. Drag the native 3D handles; Apply saves to the database.")
            else
                self.footer:SetText("GM-only server editor connected, but the matching native WarcraftXL mouse bridge is unavailable.")
            end
        end
    end

    panel:SetScript("OnShow", function(self) self:Refresh() end)
    panel:SelectTab(1)
    panel:Hide()

    WXL.Panel = panel
    table.insert(UISpecialFrames, PANEL_NAME)
    return panel
end
