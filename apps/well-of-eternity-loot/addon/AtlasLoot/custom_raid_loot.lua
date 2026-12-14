-- Explicit raid sizes and levels; safe when reloaded after the original Dark Portal overlay.
local AL = LibStub("AceLocale-3.0"):GetLocale("AtlasLoot")
local function register(key, name, category, bosses)
    AtlasLoot_DewDropDown_SubTables[key] = bosses
    for _, boss in ipairs(bosses) do
        AtlasLoot_TableNames[boss[2]] = { boss[1].." - "..name, "AtlasLootBurningCrusade" }
    end
    if key == "DarkPortalVanguard" then return end
    local title = category == 1 and "Classic Instances" or "BC Instances"
    local menu = assert(AtlasLoot_DewDropDown[category][AL[title]])
    for _, entry in ipairs(menu) do
        if entry[1] and entry[1][2] == key then entry[1][1] = name; return end
    end
    table.insert(menu, 2, { { name, key, "Submenu" } })
end
local classic = AtlasLoot_DewDropDown[1][AL["Classic Instances"]]
for i = #classic, 1, -1 do
    if classic[i][1] and classic[i][1][2] == "DarkPortalVanguard" then table.remove(classic, i) end
end
register("WellOfEternity", "Well of Eternity", 2, {
    { "Peroth'arn", "WOEPerotharn" },
    { "Queen Azshara", "WOEAzshara" },
    { "Mannoroth", "WOEMannoroth" },
})
register("BattleForTheDarkPortal", "Battle for the Dark Portal", 2, {
    { "Wrath-Lord Drazkul", "DPWrathLordDrazkul" },
    { "Infernus the Siege Breaker", "DPInfernus" },
    { "Pit Commander Vorath", "DPPitCommanderVorath" },
})
register("DarkPortalVanguard", "Battle for the Dark Portal", 1, {
    { "Wrath-Lord Drazkul", "DP60Drazkul" },
    { "Infernus the Siege Breaker", "DP60Infernus" },
    { "Pit Commander Vorath", "DP60Vorath" },
})

-- Keep both reward lists under one raid. These modes are separate from heroic raid difficulty.
if not AtlasLoot_DarkPortalSelectorInstalled then
    AtlasLoot_DarkPortalSelectorInstalled = true
    local bosses = {
        { "DP60Drazkul", "DPWrathLordDrazkul" },
        { "DP60Infernus", "DPInfernus" },
        { "DP60Vorath", "DPPitCommanderVorath" },
    }
    local pages = {}
    for _, pair in ipairs(bosses) do
        pages[pair[1]], pages[pair[2]] = pair, pair
    end
    local button
    local showItems = AtlasLoot_ShowItemsFrame
    AtlasLoot_ShowItemsFrame = function(dataID, dataSource, boss, parent)
        local pair = pages[dataID]
        local selected = AtlasLoot.db.profile.DarkPortalRaidSize
        if pair then
            selected = selected or (dataID == pair[1] and 10 or 25)
            dataID = pair[selected == 10 and 1 or 2]
        end
        showItems(dataID, dataSource, boss, parent)
        if button then button:Hide() end
        if not pair then return end
        AtlasLootItemsFrame_Heroic:Hide()
        AtlasLoot10Man25ManSwitch:Hide()
        if not button then
            button = CreateFrame("CheckButton", "AtlasLootDarkPortalMode", AtlasLootItemsFrame,
                "OptionsCheckButtonTemplate")
            button:SetPoint("TOPLEFT", AtlasLootItemsFrame_Heroic, "TOPLEFT", 0, 0)
            AtlasLootDarkPortalModeText:SetFontObject("GameFontNormalSmall")
            button:SetScript("OnClick", function(self)
                local size = self.size == 25 and 10 or 25
                AtlasLoot.db.profile.DarkPortalRaidSize = size
                AtlasLoot_ShowItemsFrame(self.pages[size == 10 and 1 or 2], self.source, "", self.anchor)
            end)
        end
        button.pages, button.source, button.anchor, button.size = pair, dataSource, parent, selected
        AtlasLootDarkPortalModeText:SetText(selected == 10 and "10 player - Level 60" or "25 player - Level 70")
        button:SetChecked(selected == 25)
        button:SetFrameLevel(AtlasLootItemsFrame:GetFrameLevel() + 1)
        button:Show()
    end
end
