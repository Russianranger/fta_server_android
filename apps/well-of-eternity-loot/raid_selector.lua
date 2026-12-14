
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
