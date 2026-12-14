local AIO = AIO or require("AIO")
if AIO.AddAddon() then return end

local frame
local snapshot
local startingZones = {}
local BRACKETS = {"Azeroth 1-60", "Outland 60-70", "Northrend 70-80"}
local CHALLENGES = {
    {name = "Oath of the Unfallen", short = "Complete the campaign without dying.",
        details = "Any actual death fails this Oath for the current campaign. Other challenges continue. " ..
            "NPCBots and alt bots are prohibited. Fully dismiss hired bots before activating; unbinding is not enough.",
        reward = "+1% maximum health per campaign; +1% for completing all three brackets."},
    {name = "Oath of the Self-Made", short = "No economic assistance from other characters.",
        details = "No auction house, player trade, incoming mail items/gold or guild bank withdrawals. " ..
            "Your own loot, quest rewards, vendor purchases and crafts are allowed.",
        reward = "+1% primary attributes per campaign; +1% for completing all three brackets."},
    {name = "Oath of Adversity", short = "Deal 40% less damage; take 200% more; receive 50% less healing.",
        details = "Damage taken is tripled. Pets inherit the Oath's combat penalties. NPCBots and alt bots are " ..
            "prohibited. Fully dismiss hired bots before activating; unbinding is not enough.",
        reward = "+1% damage and healing per campaign; +1% for completing all three brackets."},
    {name = "Oath of the Wanderer", short = "Travel without normal mounts.",
        details = "Ground, flying and temporary travel mounts are blocked. World transport, taxis " ..
            "and necessary quest/encounter transportation remain available.",
        reward = "+2% movement speed per campaign; +2% for completing all three brackets."},
    {name = "Oath of the Underdog", short = "Equip only grey or white items.",
        details = "Uncommon or better equipment is prohibited. Remove illegal gear before activating. " ..
            "Prohibited items are retained in your inventory. NPCBots and alt bots are prohibited. " ..
            "Fully dismiss hired bots before activating; unbinding is not enough.",
        reward = "+1% critical strike chance per campaign; +1% for completing all three brackets."},
    {name = "Oath of the Dungeoneer", short = "From level 17, level by personally soloing dungeons.",
        details = "Ordinary class pets are allowed. Other players, NPCBots and borrowed assistance " ..
            "cannot supply dungeon leveling credit. Outdoor and other XP sources are blocked from level 17. " ..
            "At level 17, NPCBot hires are released and their gear is mailed back. Alt bots are dismissed too.",
        reward = "+1% damage against elites and bosses per campaign; +1% for completing all three brackets."},
    {name = "Oath of Privation", short = "Store current gold; keep 25% of new earnings.",
        details = "Activation stores all gold you currently carry. You keep 25% of subsequent earnings, including " ..
            "vendor sales. Mail is blocked. Stored gold remains yours and is returned " ..
            "when you disable the Oath. If your wallet is full, collect the remainder after making room.",
        reward = "+2% earned gold per campaign; +4% for completing all three brackets."},
    {name = "The Hunted", short = "Survive recurring hunters pursuing you across the world.",
        details = "Hunters scale with your level and warn before attacking. Hunter defeats are " ..
            "tracked separately for each campaign. Exhausting your strikes fails only The Hunted.",
        reward = "1% reduced non-player creature damage per campaign; +1% for completing all three brackets."},
    {name = "Oath of Slow and Steady", short = "Gain 33% XP; personal XP rate is locked.",
        details = "Normal server bonuses, heirlooms and rested XP apply before the final 33% reduction. " ..
            "Your personal XP multiplier is temporarily 1x; its saved preference resumes when this Oath ends. " ..
            "Dungeoneer still blocks XP from prohibited sources.",
        reward = "+1% armor and all resistances per bracket. Completing all three also reduces " ..
            "stun, fear, root and snare duration by 1%."},
}

local STACKS = {[2] = "Twofold Trial", [4] = "Fourfold Crucible", [6] = "Sixfold Burden", [8] = "The Impossible Road"}
local TITLES = {
    {"the Unfallen", "the Deathless", "the Unbroken", "Death's Denial"},
    {"the Self-Made", "the Resourceful", "Master of Means", "the Self-Sufficient"},
    {"the Hardened", "the Tempered", "the Relentless", "the Adversary"},
    {"the Wayfarer", "the Farstrider", "the Worldwalker", "Walker of Worlds"},
    {"the Underdog", "Against the Odds", "the Triumphant", "Clad in Victory"},
    {"the Dungeoneer", "the Delver", "Master of Depths", "the Dungeonbreaker"},
    {"the Penniless", "the Frugal", "the Abstinent", "Master of Fortune"},
    {"the Hunted", "the Elusive", "the Uncatchable", "the Untouchable"},
    {"the Patient", "the Steadfast", "the Tireless", "Master of the Long Road"},
}
local COLORS = {
    active = "|cff66dd88", practice = "|cffffcc55", completed = "|cff66bbff",
    failed = "|cffff6666", forfeited = "|cffff9955", available = "|cffaaaaaa",
}

local function Has(mask, id)
    return math.floor((mask or 0) / 2 ^ (id - 1)) % 2 == 1
end

local function Count(mask)
    local count = 0
    for id = 1, #CHALLENGES do if Has(mask, id) then count = count + 1 end end
    return count
end

local function EligibleActive(state, campaign)
    local count = 0
    for id = 1, #CHALLENGES do
        if Has(state.active, id) and Has(campaign.eligible, id) and not Has(campaign.failed, id)
            and not Has(campaign.forfeited, id) then count = count + 1 end
    end
    return count
end

local function Tier(count)
    if count >= 8 then return 8 elseif count >= 6 then return 6 elseif count >= 4 then return 4
    elseif count >= 2 then return 2 end
    return 0
end

local function StateLabel(id, campaignIndex)
    local campaign = snapshot.campaigns[campaignIndex]
    if Has(campaign.completed, id) then return COLORS.completed .. "Completed|r" end
    if Has(campaign.failed, id) then return COLORS.failed .. "Failed|r" end
    if Has(campaign.forfeited, id) then return COLORS.forfeited .. "Forfeited|r" end
    if Has(campaign.rewardCompleted or 0, id) and
        (campaignIndex ~= snapshot.campaign or not Has(snapshot.active, id)) then
        return COLORS.completed .. "Account earned|r"
    end
    if campaignIndex > snapshot.campaign then return COLORS.available .. "Next campaign|r" end
    if campaignIndex < snapshot.campaign or campaign.closed then return COLORS.available .. "Not completed|r" end
    if Has(snapshot.active, id) then
        if Has(campaign.eligible, id) then return COLORS.active .. "Eligible|r" end
        return COLORS.practice .. "No rewards|r"
    end
    if not campaign.started then return COLORS.available .. "Available|r" end
    return COLORS.available .. "Inactive|r"
end

local function Tooltip(owner, title, text)
    GameTooltip:SetOwner(owner, "ANCHOR_RIGHT")
    GameTooltip:ClearLines()
    GameTooltip:AddLine(title, 1, 0.82, 0)
    GameTooltip:AddLine(text, 0.95, 0.95, 0.95, true)
    GameTooltip:Show()
end

local function Label(parent, x, y, width, font)
    local label = parent:CreateFontString(nil, "OVERLAY", font or "GameFontHighlight")
    label:SetPoint("TOPLEFT", x, y)
    label:SetWidth(width)
    label:SetJustifyH("LEFT")
    return label
end

local function Button(parent, text, x, y, width, action)
    local button = CreateFrame("Button", nil, parent)
    button:SetBackdrop({bgFile = "Interface/Tooltips/UI-Tooltip-Background",
        edgeFile = "Interface/Tooltips/UI-Tooltip-Border", edgeSize = 15,
        insets = {left = 3, right = 3, top = 3, bottom = 3}})
    button:SetBackdropColor(0.055, 0.065, 0.08, 0.95)
    button:SetBackdropBorderColor(0.82, 0.64, 0.18, 0.9)
    button:SetNormalFontObject("GameFontNormalSmall")
    button:SetHighlightFontObject("GameFontHighlightSmall")
    button:SetDisabledFontObject("GameFontDisableSmall")
    local hover = button:CreateTexture(nil, "HIGHLIGHT")
    hover:SetTexture(1, 0.82, 0.25, 0.12)
    hover:SetPoint("TOPLEFT", 5, -5)
    hover:SetPoint("BOTTOMRIGHT", -5, 5)
    button:SetHighlightTexture(hover)
    button:SetPushedTextOffset(0, -1)
    button:SetPoint("TOPLEFT", x, y)
    button:SetSize(width, 25)
    button:SetText(text)
    button:SetScript("OnClick", action)
    return button
end

local function FormatReserve(value)
    -- Decimal strings preserve uint64 reserve totals instead of truncating through Lua doubles.
    value = tostring(value or "0"):gsub("^0+", "")
    if value == "" then value = "0" end
    local padded = string.rep("0", math.max(0, 5 - #value)) .. value
    local gold = padded:sub(1, -5):gsub("^0+", "")
    if gold == "" then gold = "0" end
    return gold .. "g " .. tostring(tonumber(padded:sub(-4, -3))) .. "s " ..
        tostring(tonumber(padded:sub(-2))) .. "c"
end

local function Toggle(id, enabled, revision, confirmed)
    AIO.Handle("ZoneSelector", "ToggleChallenge", id, enabled, revision, confirmed == true)
end

StaticPopupDialogs["FTA_OATH_FORFEIT"] = {
    text = "Disable %s?\n\nYou will forfeit this challenge's current campaign reward and stack eligibility. " ..
        "You can reselect it while still at this campaign's starting level (1, 60 or 70). " ..
        "After leveling up, the forfeit is permanent for this campaign. Previously earned rewards remain permanent.",
    button1 = "Forfeit and disable", button2 = "Keep challenge",
    OnAccept = function(self, data)
        data = data or self.data
        if data then Toggle(data.id, false, data.revision, true) end
    end,
    timeout = 0, whileDead = false, hideOnEscape = true, preferredIndex = 3,
}

local function RenderChallenges()
    if not frame or not snapshot then return end
    local campaignIndex = math.min(3, snapshot.campaign)
    local campaign = snapshot.campaigns[campaignIndex]
    if not campaign then return end
    local active = Count(snapshot.active)
    local eligible = EligibleActive(snapshot, campaign)
    local tier = Tier(eligible)
    local stackName = STACKS[tier] or "No stack tier"
    frame.summary:SetText("Active Challenges: " .. active .. "   |   " .. BRACKETS[campaignIndex] ..
        "   |   Eligible: " .. eligible .. "/" .. active .. "\nOath Stack: " .. stackName ..
        "   |   Failed: " .. Count(campaign.failed) .. "   |   Forfeited: " .. Count(campaign.forfeited) ..
        "   |   Completed: " .. Count(campaign.completed) .. "\nEarned stack tiers: Azeroth " ..
        (snapshot.campaigns[1].rewardStackTier or snapshot.campaigns[1].stackTier) * 2 .. ", Outland " ..
        (snapshot.campaigns[2].rewardStackTier or snapshot.campaigns[2].stackTier) * 2 .. ", Northrend " ..
        (snapshot.campaigns[3].rewardStackTier or snapshot.campaigns[3].stackTier) * 2 ..
        "   |   Full run " .. snapshot.fullStackTier * 2)
    local enabled = snapshot.loaded and not snapshot.corrupt and not snapshot.busy
    frame.start:SetText(snapshot.pending and "Continue leveling" or "Start challenges")
    if snapshot.campaign <= 3 and (snapshot.pending or not campaign.started) then frame.start:Show()
    else frame.start:Hide() end
    if enabled and (not campaign.started or snapshot.pending) and snapshot.level < 80 then
        frame.start:Enable()
    else frame.start:Disable() end
    for id, row in ipairs(frame.rows) do
        for bracket = 1, 3 do row.states[bracket]:SetText(StateLabel(id, bracket)) end
        row.mastery:SetText(Has(snapshot.mastery, id) and COLORS.completed .. "All 3 done|r" or "")
        row.toggle:SetText(Has(snapshot.active, id) and "Disable" or "Enable")
        local enrollmentLevel = snapshot.level == ({1, 60, 70})[snapshot.campaign]
        local enrollable = snapshot.enabled and enrollmentLevel and not Has(campaign.failed, id)
        if enabled and snapshot.campaign <= 3 and (Has(snapshot.active, id) or enrollable) then
            row.toggle:Enable()
        else row.toggle:Disable() end
    end
    frame.reserve:SetText((Has(snapshot.active, 7) and "Stored gold (returned on disable): " or "Stored gold owed: ") ..
        FormatReserve(snapshot.reserve))
    if not Has(snapshot.active, 7) and snapshot.reserve ~= "0" then frame.claim:Show()
    else frame.claim:Hide() end
    if enabled and not Has(snapshot.active, 7) and snapshot.reserve ~= "0" then
        frame.claim:Enable()
    else frame.claim:Disable() end
    local bonus = snapshot.bonuses or {}
    local earned = {}
    local labels = {health = "maximum health", attributes = "primary attributes", damageHealing = "damage/healing",
        speed = "movement speed", critical = "critical chance", eliteDamage = "elite/boss damage",
        gold = "earned gold", npcReduction = "less NPC damage taken", reputation = "reputation",
        armorResistance = "armor and all resistances", controlDuration = "shorter stuns/fears/roots/snares"}
    for _, key in ipairs({"health", "attributes", "damageHealing", "speed", "critical", "eliteDamage", "gold",
        "npcReduction", "reputation", "armorResistance", "controlDuration"}) do
        if (bonus[key] or 0) > 0 then earned[#earned + 1] = bonus[key] .. "% " .. labels[key] end
    end
    frame.rewards:SetText((snapshot.accountWideRewards and "Account rewards: " or "Permanent rewards: ") ..
        (#earned > 0 and table.concat(earned, "  |  ") or "None yet"))
    local note = "Enroll or retry forfeited challenges at level 1, 60 or 70. Failed challenges remain locked. " ..
        "Boosting and altbot service are blocked while any challenge is active."
    if snapshot.corrupt then
        note = "Challenge data could not be verified. Contact a GM; rewards and changes are locked."
    elseif not snapshot.enabled then
        note = "New challenge activation is disabled. Existing restrictions continue until you disable each challenge."
    elseif not snapshot.loaded then note = "Your character's challenge state is loading."
    elseif snapshot.busy then note = "Leave combat and incompatible travel states before changing challenges."
    elseif snapshot.campaign > 3 then note = "All leveling campaigns are complete. Earned rewards remain permanent."
    elseif snapshot.pending then note = "Campaign transition: select your next challenges, then begin the new campaign."
    elseif campaign.started then
        note = "Enroll or retry forfeited challenges throughout level 1, 60 or 70. " ..
            "After leveling up, forfeits are locked for this bracket. Failed challenges remain locked."
    end
    frame.note:SetText(note)
end

local function ShowPage(page)
    frame.page = page
    if page == "challenges" then
        frame.zonePage:Hide()
        frame.challengePage:Show()
        RenderChallenges()
    else
        frame.challengePage:Hide()
        frame.zonePage:Show()
    end
end

local function CreateWindow()
    if frame then return end
    frame = CreateFrame("Frame", "ZoneSelectorFrame", UIParent)
    frame:SetPoint("CENTER")
    frame:SetSize(960, 745)
    frame:SetScale(math.min(1, UIParent:GetHeight() / 795, UIParent:GetWidth() / 1000))
    frame:SetBackdrop({bgFile = "Interface/DialogFrame/UI-DialogBox-Background-Dark",
        edgeFile = "Interface/DialogFrame/UI-DialogBox-Border", tile = true, tileSize = 32, edgeSize = 32,
        insets = {left = 8, right = 8, top = 8, bottom = 8}})
    frame:SetFrameStrata("FULLSCREEN_DIALOG")
    frame:SetFrameLevel(100)
    frame:SetMovable(true)
    frame:EnableMouse(true)
    frame:RegisterForDrag("LeftButton")
    frame:SetScript("OnDragStart", frame.StartMoving)
    frame:SetScript("OnDragStop", frame.StopMovingOrSizing)
    frame:SetScript("OnHide", function() GameTooltip:Hide() end)
    local refresh = 0
    frame:SetScript("OnUpdate", function(self, elapsed)
        if self.page ~= "challenges" then return end
        refresh = refresh + elapsed
        if refresh >= 5 then
            refresh = 0
            AIO.Handle("ZoneSelector", "GetChallenges")
        end
    end)
    tinsert(UISpecialFrames, frame:GetName())
    local close = CreateFrame("Button", nil, frame, "UIPanelCloseButton")
    close:SetPoint("TOPRIGHT", -5, -5)
    local title = Label(frame, 25, -25, 880, "GameFontNormalLarge")
    title:SetText("Embark on your Journey")
    title:SetJustifyH("CENTER")
    frame.zoneTab = Button(frame, "Starting zones", 30, -57, 145, function() ShowPage("zones") end)
    Button(frame, "Challenges", 183, -57, 145, function()
        ShowPage("challenges")
        AIO.Handle("ZoneSelector", "GetChallenges")
    end)
    frame.zonePage = CreateFrame("Frame", nil, frame)
    frame.zonePage:SetAllPoints(frame)
    frame.challengePage = CreateFrame("Frame", nil, frame)
    frame.challengePage:SetAllPoints(frame)
    frame.zoneButtons = {}
    frame.rows = {}
    local stackHint = CreateFrame("Frame", nil, frame.challengePage)
    stackHint:SetPoint("TOPLEFT", 30, -98)
    stackHint:SetSize(710, 52)
    stackHint:EnableMouse(true)
    stackHint:SetScript("OnEnter", function(self)
        Tooltip(self, "Stack rewards", "Only eligible challenges completed together count. " ..
            "Each campaign applies its highest earned tier: 2 = 1% reputation, 4 = 1% speed, " ..
            "6 = 1% attributes, 8 = 1% health and damage/healing. Lower achievements remain collectible.\n\n" ..
            "Full 1-80 tiers require the same challenges in all three campaigns and award cumulative bonuses: " ..
            "2 = 1% attributes, 4 = 1% damage/healing, 6 = 1% less NPC damage, " ..
            "8 = another 1% attributes, health and damage/healing.")
    end)
    stackHint:SetScript("OnLeave", function() GameTooltip:Hide() end)
    frame.summary = Label(stackHint, 0, 0, 710)
    frame.summary:SetHeight(52)
    frame.start = Button(frame.challengePage, "Begin campaign", 780, -98, 150, function()
        if snapshot then AIO.Handle("ZoneSelector", "StartCampaign", snapshot.revision) end
    end)
    frame.start:SetScript("OnEnter", function(self)
        Tooltip(self, "Start or continue leveling", "Starts this bracket or resumes XP after reaching level 60 or 70. " ..
            "Ordinary gameplay also starts the first bracket automatically. Enroll throughout level 1, 60 or 70 " ..
            "to qualify for rewards or retry a forfeited challenge. Failed challenges remain locked.")
    end)
    frame.start:SetScript("OnLeave", function() GameTooltip:Hide() end)
    Label(frame.challengePage, 32, -156, 280, "GameFontNormal"):SetText("Challenge")
    for bracket = 1, 3 do
        Label(frame.challengePage, 350 + (bracket - 1) * 118, -156, 115, "GameFontNormal")
            :SetText(BRACKETS[bracket])
    end
    for id, info in ipairs(CHALLENGES) do
        local row = CreateFrame("Frame", nil, frame.challengePage)
        row:SetPoint("TOPLEFT", 25, -177 - (id - 1) * 45)
        row:SetSize(905, 43)
        local background = row:CreateTexture(nil, "BACKGROUND")
        background:SetAllPoints(row)
        background:SetTexture(1, 1, 1, id % 2 == 0 and 0.055 or 0.025)
        row:EnableMouse(true)
        row:SetScript("OnEnter", function(self)
            local campaign = snapshot and snapshot.campaigns[snapshot.campaign]
            local hunt = id == 8 and campaign and ("\nHunter defeats this campaign: " .. campaign.hunterDefeats ..
                "/" .. (snapshot.hunterMaxDefeats or "?")) or ""
            local titles = "\n\nCampaign titles: " .. table.concat(TITLES[id], ", ", 1, 3) ..
                ".\nComplete all three brackets to earn the additional title: " .. TITLES[id][4] .. "."
            Tooltip(self, info.name, info.details .. "\n\n" .. info.reward .. hunt .. titles)
        end)
        row:SetScript("OnLeave", function() GameTooltip:Hide() end)
        Label(row, 7, -5, 310, "GameFontNormal"):SetText(info.name)
        local description = Label(row, 7, -23, 310, "GameFontHighlightSmall")
        description:SetText(info.short)
        description:SetHeight(15)
        row.states = {}
        for bracket = 1, 3 do row.states[bracket] = Label(row, 325 + (bracket - 1) * 118, -10, 112) end
        row.mastery = Label(row, 680, -10, 85, "GameFontHighlightSmall")
        row.toggle = Button(row, "Enable", 790, -8, 106, function()
            if not snapshot then return end
            local active = Has(snapshot.active, id)
            local campaign = snapshot.campaigns[snapshot.campaign]
            if active and Has(campaign.eligible, id)
                and not Has(campaign.failed, id) and not Has(campaign.forfeited, id) then
                local dialog = StaticPopup_Show("FTA_OATH_FORFEIT", info.name)
                if dialog then dialog.data = {id = id, revision = snapshot.revision} end
            else Toggle(id, not active, snapshot.revision, false) end
        end)
        frame.rows[id] = row
    end
    frame.note = Label(frame.challengePage, 30, -590, 895)
    frame.note:SetHeight(40)
    frame.rewards = Label(frame.challengePage, 30, -635, 895, "GameFontHighlightSmall")
    frame.rewards:SetHeight(37)
    frame.reserve = Label(frame.challengePage, 30, -685, 700)
    frame.claim = Button(frame.challengePage, "Collect owed gold", 780, -680, 150, function()
        AIO.Handle("ZoneSelector", "ClaimReserve")
    end)
    frame.claim:SetScript("OnEnter", function(self)
        Tooltip(self, "Collect remaining stored gold", "Disabling Privation automatically returns your stored gold. " ..
            "This button collects any remainder that could not fit in your wallet. Spend gold first to make room.")
    end)
    frame.claim:SetScript("OnLeave", function() GameTooltip:Hide() end)
end

function ZoneSelector_ShowUI(zones, state)
    CreateWindow()
    startingZones = zones or startingZones
    if state then snapshot = state end
    frame.zoneTab:Enable()
    for _, button in ipairs(frame.zoneButtons) do button:Hide() end
    for index, zone in ipairs(startingZones) do
        local button = frame.zoneButtons[index]
        if not button then
            button = CreateFrame("Button", nil, frame.zonePage)
            button:SetSize(435, 224)
            button:SetPoint("TOPLEFT", 35 + ((index - 1) % 2) * 455, -110 - math.floor((index - 1) / 2) * 330)
            button.label = Label(button, 0, -234, 435, "GameFontNormal")
            button.label:SetJustifyH("CENTER")
            button:SetScript("OnClick", function()
                AIO.Handle("ZoneSelector", "SelectZone", index)
                frame:Hide()
            end)
            button:SetScript("OnEnter", function(self)
                Tooltip(self, "Starting zone", "Choose a starting zone at any level while beside an adventure guide. " ..
                    "Use the Challenges tab to view your Oaths.")
            end)
            button:SetScript("OnLeave", function() GameTooltip:Hide() end)
            frame.zoneButtons[index] = button
        end
        button:SetNormalTexture(zone.image)
        button.label:SetText(zone.name)
        button:Show()
    end
    ShowPage("zones")
    frame:Show()
end

AIO.AddHandlers("ZoneSelector", {
    ShowUI = function(player, zones, state) ZoneSelector_ShowUI(zones, state) end,
    ChallengeSnapshot = function(player, state, show)
        if type(state) ~= "table" or type(state.campaigns) ~= "table" then return end
        CreateWindow()
        snapshot = state
        RenderChallenges()
        if show then ShowPage("challenges"); frame:Show() end
        if #startingZones == 0 then frame.zoneTab:Disable() end
    end,
})

SLASH_FTAOATHS1 = "/oaths"
SLASH_FTAOATHS2 = "/challenges"
SlashCmdList["FTAOATHS"] = function() AIO.Handle("ZoneSelector", "GetChallenges") end
