local ADDON_NAME = ...
local PREFIX = "DinkleDloot"

AtlasLoot_DynamicMobLootDB = AtlasLoot_DynamicMobLootDB or {}

local DLM = {
	requestId = 0,
	pending = {},
	current = nil,
	revision = 0,
	serverConfig = {},
	rows = {},
	resultRows = {},
	history = {},
	leftOffset = 0,
	lootOffset = 0,
	itemInfoPending = {},
	styledPanels = {},
	styledButtons = {},
}

local function Print(msg)
	DEFAULT_CHAT_FRAME:AddMessage("|cff33ccffDynamic Loot:|r " .. tostring(msg))
end

local function EnsureDB()
    if not AtlasLoot_DynamicMobLootDB.modernUIVersion then
        AtlasLoot_DynamicMobLootDB.previousSkin = AtlasLoot_DynamicMobLootDB.skin
        AtlasLoot_DynamicMobLootDB.skin = "dragonflight"
        AtlasLoot_DynamicMobLootDB.modernUIVersion = 1
    end
	AtlasLoot_DynamicMobLootDB.cache = AtlasLoot_DynamicMobLootDB.cache or {}
	AtlasLoot_DynamicMobLootDB.minimap = AtlasLoot_DynamicMobLootDB.minimap or {}

	if AtlasLoot_DynamicMobLootDB.minimap.angle == nil then
		AtlasLoot_DynamicMobLootDB.minimap.angle = 225
	end

	if AtlasLoot_DynamicMobLootDB.minimap.hide == nil then
		AtlasLoot_DynamicMobLootDB.minimap.hide = false
	end

	if AtlasLoot_DynamicMobLootDB.skin == nil then
		AtlasLoot_DynamicMobLootDB.skin = "dragonflight"
	end

	if AtlasLoot_DynamicMobLootDB.showGMAddButtons == nil then
		AtlasLoot_DynamicMobLootDB.showGMAddButtons = true
	end
end

local function ShowGMAddButtons()
	EnsureDB()
	return AtlasLoot_DynamicMobLootDB.showGMAddButtons ~= false
end

local function RealmKey()
	return GetRealmName() or "unknown"
end

local function RevisionKey()
	return tostring(DLM.revision or 0)
end

local function GetCacheBucket()
	EnsureDB()
	local realm = RealmKey()
	local revision = RevisionKey()
	AtlasLoot_DynamicMobLootDB.cache[realm] = AtlasLoot_DynamicMobLootDB.cache[realm] or {}
	AtlasLoot_DynamicMobLootDB.cache[realm][revision] = AtlasLoot_DynamicMobLootDB.cache[realm][revision] or {}
	return AtlasLoot_DynamicMobLootDB.cache[realm][revision]
end

local function CacheGet(key)
	if not key then
		return nil
	end

	return GetCacheBucket()[key]
end

local function CacheSet(key, value)
	if not key then
		return
	end

	GetCacheBucket()[key] = value
end

local function ClearCache()
	AtlasLoot_DynamicMobLootDB.cache = {}
	Print("Cache cleared.")
end

local function EncodeArg(value)
	value = tostring(value or "")
	value = value:gsub("[|%c]", " ")
	return value
end

local function SendRequestPayload(requestId, command, ...)
	local payload = command .. "|" .. requestId

	for i = 1, select("#", ...) do
		payload = payload .. "|" .. EncodeArg(select(i, ...))
	end

	local playerName = UnitName("player")
	if playerName then
		SendAddonMessage(PREFIX, payload, "WHISPER", playerName)
	end

	return requestId
end

local function SendRequest(command, ...)
	DLM.requestId = DLM.requestId + 1
	local requestId = DLM.requestId
	SendRequestPayload(requestId, command, ...)
	return requestId
end

local function RequestAddItem(itemId, count)
	itemId = tonumber(itemId)
	count = tonumber(count) or 1
	if not itemId or itemId <= 0 then
		Print("Item entry is required.")
		return
	end

	SendRequest("ADD", itemId, count)
end

local function SplitMessage(message)
	local fields = {}
	local start = 1

	while true do
		local pos = string.find(message, "|", start, true)
		if not pos then
			table.insert(fields, string.sub(message, start))
			break
		end

		table.insert(fields, string.sub(message, start, pos - 1))
		start = pos + 1
	end

	return fields
end

local function ItemLink(itemId, name, quality)
	local itemName, link = GetItemInfo(itemId)
	if link then
		return link
	end

	local color = ITEM_QUALITY_COLORS[tonumber(quality) or 1] or ITEM_QUALITY_COLORS[1]
	return string.format("|c%s|Hitem:%d:0:0:0:0:0:0:0|h[%s]|h|r", color.hex or "ffffffff", tonumber(itemId) or 0, name or ("Item " .. tostring(itemId)))
end

local function ItemIcon(itemId)
	local _, _, _, _, _, _, _, _, _, texture = GetItemInfo(itemId)
	return texture or "Interface\\Icons\\INV_Misc_QuestionMark"
end

local DisplayLootRows

local function GetItemCacheTooltip()
	if not DLM.itemCacheTooltip then
		local tooltip = CreateFrame("GameTooltip", "AtlasLoot_DynamicMobLootItemCacheTooltip", UIParent, "GameTooltipTemplate")
		tooltip:SetOwner(UIParent, "ANCHOR_NONE")
		DLM.itemCacheTooltip = tooltip
	end

	return DLM.itemCacheTooltip
end

local function QueueItemInfoRedraw()
	if not DLM.itemInfoFrame then
		DLM.itemInfoFrame = CreateFrame("Frame")
	end

	DLM.itemInfoRefreshUntil = GetTime() + 4
	DLM.itemInfoRefreshElapsed = 0
	DLM.itemInfoFrame:SetScript("OnUpdate", function(self, elapsed)
		DLM.itemInfoRefreshElapsed = (DLM.itemInfoRefreshElapsed or 0) + elapsed
		if DLM.itemInfoRefreshElapsed < 0.25 then
			return
		end

		DLM.itemInfoRefreshElapsed = 0
		if DLM.lootRows then
			DisplayLootRows()
		end

		local hasPending = false
		for _ in pairs(DLM.itemInfoPending or {}) do
			hasPending = true
			break
		end

		if not hasPending or GetTime() >= (DLM.itemInfoRefreshUntil or 0) then
			self:SetScript("OnUpdate", nil)
		end
	end)
end

local function QueryItemInfo(itemId)
	itemId = tonumber(itemId)
	if not itemId or itemId <= 0 then
		return false
	end

	if GetItemInfo(itemId) then
		DLM.itemInfoPending[itemId] = nil
		return false
	end

	if DLM.itemInfoPending[itemId] then
		return false
	end

	DLM.itemInfoPending[itemId] = true
	local tooltip = GetItemCacheTooltip()
	tooltip:SetHyperlink("item:" .. tostring(itemId) .. ":0:0:0:0:0:0:0")
	tooltip:Hide()
	return true
end

local function QueryVisibleLootItemInfo()
	if not DLM.lootRows then
		return
	end

	local rows = DLM.filteredRows or DLM.rows or {}
	local offset = DLM.lootOffset or 0
	local requested = false

	for i = 1, #DLM.lootRows do
		local row = rows[offset + i]
		if row and row.kind == "loot" and row.itemId then
			if QueryItemInfo(row.itemId) then
				requested = true
			end
		end
	end

	if requested then
		QueueItemInfoRedraw()
	end
end

local function FilterLootRows(rows)
    local filtered = {}
    local query = (DLM.lootFilter or ""):lower()
    for _, row in ipairs(rows or {}) do
        local name = row.itemName or row.creatureName or ""
        local matches = query == "" or name:lower():find(query, 1, true)
            or tostring(row.itemId or row.referenceId or ""):find(query, 1, true)
        if matches and (row.kind ~= "ref" or DLM.showDetails) then table.insert(filtered, row) end
    end
    if DLM.sortMode then
        table.sort(filtered, function(a, b)
            local av, bv
            if DLM.sortMode == "name" then
                av, bv = (a.itemName or a.creatureName or ""):lower(), (b.itemName or b.creatureName or ""):lower()
            elseif DLM.sortMode == "quality" then av, bv = a.quality or -1, b.quality or -1
            else av, bv = tonumber(a.chance) or -1, tonumber(b.chance) or -1 end
            if av == bv then return (a.itemId or a.referenceId or 0) < (b.itemId or b.referenceId or 0) end
            if DLM.sortMode == "name" then return av < bv end
            return av > bv
        end)
    end
    return filtered
end

local function SetStatus(text)
	if DLM.statusText then
		DLM.statusText:SetText(text or "")
	end
end

local StyleButton
local ApplyCurrentSkin
local CycleSkin
local SetSkin

local function CreateButton(parent, text, width, height)
	local button = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
	button:SetSize(width or 80, height or 22)
	button:SetText(text)
	if StyleButton then
		StyleButton(button)
	end
	return button
end

local PANEL_BACKDROP = {
	bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
	edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
	tile = true,
	tileSize = 16,
	edgeSize = 12,
	insets = { left = 3, right = 3, top = 3, bottom = 3 },
}

local FRAME_BACKDROP = {
	bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background",
	edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border",
	tile = true,
	tileSize = 32,
	edgeSize = 32,
	insets = { left = 8, right = 8, top = 8, bottom = 8 },
}

local BUTTON_BACKDROP = {
	bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
	edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
	tile = true,
	tileSize = 8,
	edgeSize = 10,
	insets = { left = 2, right = 2, top = 2, bottom = 2 },
}

local SKIN_ORDER = { "dragonflight", "classic", "elvui_dark", "elvui_glass", "xperl_blue" }

local SKINS = {
    dragonflight = {
        label = "Dragonflight", short = "Dragonflight", modern = true,
        frameBg = {0.035, 0.043, 0.052, 0.99}, frameBorder = {0.57, 0.46, 0.28, 1},
        panelBg = {0.045, 0.055, 0.065, 0.98}, panelBorder = {0.23, 0.25, 0.28, 1},
        buttonBg = {0.075, 0.085, 0.10, 1}, buttonBorder = {0.28, 0.30, 0.33, 1},
        buttonText = {0.88, 0.88, 0.86}, title = {0.88, 0.75, 0.47},
        subtitle = {0.68, 0.72, 0.77}, muted = {0.62, 0.66, 0.72}, highlight = {0.72, 0.61, 0.36, 0.12},
    },
	classic = {
		label = "Classic",
		short = "Classic",
		frameBg = { 0.02, 0.018, 0.028, 0.98 },
		frameBorder = { 0.35, 0.27, 0.55, 0.9 },
		panelBg = { 0.015, 0.012, 0.02, 0.88 },
		panelBorder = { 0.35, 0.27, 0.55, 0.9 },
		buttonBg = { 0.05, 0.035, 0.08, 0.92 },
		buttonBorder = { 0.46, 0.34, 0.7, 0.95 },
		buttonText = { 1.0, 0.82, 0.18 },
		title = { 1.0, 0.82, 0.18 },
		subtitle = { 0.72, 0.68, 0.82 },
		muted = { 0.7, 0.68, 0.78 },
		highlight = { 0.45, 0.28, 0.75, 0.35 },
	},
	elvui_dark = {
		label = "ElvUI Dark",
		short = "Elv Dark",
		frameBg = { 0.035, 0.035, 0.035, 0.98 },
		frameBorder = { 0.0, 0.0, 0.0, 1.0 },
		panelBg = { 0.075, 0.075, 0.075, 0.94 },
		panelBorder = { 0.18, 0.18, 0.18, 1.0 },
		buttonBg = { 0.08, 0.08, 0.08, 0.98 },
		buttonBorder = { 0.0, 0.78, 0.72, 0.9 },
		buttonText = { 0.9, 0.95, 0.95 },
		title = { 0.0, 0.86, 0.82 },
		subtitle = { 0.72, 0.78, 0.78 },
		muted = { 0.62, 0.66, 0.66 },
		highlight = { 0.0, 0.78, 0.72, 0.25 },
	},
	elvui_glass = {
		label = "ElvUI Glass",
		short = "Elv Glass",
		frameBg = { 0.0, 0.0, 0.0, 0.88 },
		frameBorder = { 0.08, 0.64, 0.95, 0.95 },
		panelBg = { 0.02, 0.025, 0.03, 0.78 },
		panelBorder = { 0.12, 0.42, 0.56, 0.95 },
		buttonBg = { 0.025, 0.03, 0.035, 0.88 },
		buttonBorder = { 0.08, 0.64, 0.95, 0.95 },
		buttonText = { 0.86, 0.94, 1.0 },
		title = { 0.25, 0.78, 1.0 },
		subtitle = { 0.62, 0.78, 0.86 },
		muted = { 0.56, 0.68, 0.74 },
		highlight = { 0.08, 0.64, 0.95, 0.26 },
	},
	xperl_blue = {
		label = "X-Perl Blue",
		short = "X-Perl",
		frameBg = { 0.025, 0.045, 0.12, 0.96 },
		frameBorder = { 0.58, 0.72, 1.0, 0.98 },
		panelBg = { 0.02, 0.035, 0.095, 0.9 },
		panelBorder = { 0.32, 0.48, 0.92, 0.98 },
		buttonBg = { 0.07, 0.12, 0.26, 0.96 },
		buttonBorder = { 0.62, 0.76, 1.0, 0.98 },
		buttonText = { 0.9, 0.95, 1.0 },
		title = { 0.78, 0.88, 1.0 },
		subtitle = { 0.58, 0.72, 1.0 },
		muted = { 0.62, 0.7, 0.86 },
		highlight = { 0.38, 0.58, 1.0, 0.28 },
	},
}

local function SetBackdropColors(frame, bg, border)
	if not frame then
		return
	end

	bg = bg or { 0, 0, 0, 1 }
	border = border or { 1, 1, 1, 1 }
	frame:SetBackdropColor(bg[1] or 0, bg[2] or 0, bg[3] or 0, bg[4] or 1)
	frame:SetBackdropBorderColor(border[1] or 1, border[2] or 1, border[3] or 1, border[4] or 1)
end

local function SetFontColor(fontString, color)
	if fontString and color then
		fontString:SetTextColor(color[1] or 1, color[2] or 1, color[3] or 1, color[4] or 1)
	end
end

local function NormalizeSkinKey(key)
	key = string.lower(tostring(key or ""))
	key = key:gsub("[%s%-]+", "_")

	if key == "elvui" or key == "elv" or key == "elv_dark" or key == "dark" then
		return "elvui_dark"
	elseif key == "glass" or key == "transparent" or key == "elvui_transparent" or key == "elv_glass" then
		return "elvui_glass"
	elseif key == "xperl" or key == "x_perl" or key == "xperl_blue" or key == "x_perl_blue" then
		return "xperl_blue"
	elseif SKINS[key] then
		return key
	end

	return nil
end

local function CurrentSkinKey()
	EnsureDB()
	local key = NormalizeSkinKey(AtlasLoot_DynamicMobLootDB.skin)
	if not key then
		key = "classic"
		AtlasLoot_DynamicMobLootDB.skin = key
	end
	return key
end

local function CurrentSkin()
	return SKINS[CurrentSkinKey()] or SKINS.classic
end

local function SkinListText()
	local names = {}
	for _, key in ipairs(SKIN_ORDER) do
		table.insert(names, key)
	end
	return table.concat(names, ", ")
end

local function UpdateSkinButton()
	if DLM.skinButton then
		DLM.skinButton:SetText("Skin: " .. (CurrentSkin().short or CurrentSkin().label))
	end
end

local function UpdateGMAddToggleButton()
	if DLM.gmAddButton then
		DLM.gmAddButton:SetText("GM Add: " .. (ShowGMAddButtons() and "On" or "Off"))
	end
end

local function ToggleGMAddButtons()
	EnsureDB()
	AtlasLoot_DynamicMobLootDB.showGMAddButtons = not ShowGMAddButtons()
	UpdateGMAddToggleButton()
	if DisplayLootRows then
		DisplayLootRows()
	end
	Print("GM Add buttons " .. (ShowGMAddButtons() and "shown." or "hidden."))
end

local function StylePanel(panel)
	if not panel then
		return
	end

	DLM.styledPanels[panel] = true
	local skin = CurrentSkin()
	if skin.modern then DLMDragonSkin.Surface(panel)
    else DLMDragonSkin.Hide(panel); panel:SetBackdrop(PANEL_BACKDROP) end
	SetBackdropColors(panel, skin.panelBg, skin.panelBorder)
end

StyleButton = function(button)
	if not button then
		return
	end

	DLM.styledButtons[button] = true
	local skin = CurrentSkin()
	if skin.modern then DLMDragonSkin.Surface(button)
    else DLMDragonSkin.Hide(button); button:SetBackdrop(BUTTON_BACKDROP) end
	SetBackdropColors(button, skin.buttonBg, skin.buttonBorder)
	SetFontColor(button:GetFontString(), skin.buttonText)

	if button.SetNormalTexture then
		button:SetNormalTexture("")
		button:SetPushedTexture("")
		button:SetDisabledTexture("")
	end

	if skin.modern then DLMDragonSkin.Highlight(button); return end
	local highlight = button:GetHighlightTexture()
	if highlight then
		highlight:SetTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight")
		highlight:SetBlendMode("ADD")
		highlight:SetVertexColor(skin.highlight[1] or 1, skin.highlight[2] or 1, skin.highlight[3] or 1, skin.highlight[4] or 0.25)
	end
end

ApplyCurrentSkin = function()
	local skin = CurrentSkin()

	if DLM.frame then
		if skin.modern then DLMDragonSkin.Surface(DLM.frame, false, true)
        else DLMDragonSkin.Hide(DLM.frame); DLM.frame:SetBackdrop(FRAME_BACKDROP) end
		SetBackdropColors(DLM.frame, skin.frameBg, skin.frameBorder)
	end

	for panel in pairs(DLM.styledPanels or {}) do
		StylePanel(panel)
	end

	for button in pairs(DLM.styledButtons or {}) do
		StyleButton(button)
	end

    if DLM.lootPanel then
        if skin.modern then DLMDragonSkin.Vellum(DLM.lootPanel)
        else DLMDragonSkin.HideVellum(DLM.lootPanel) end
    end
    if DLM.closeButton then
        if skin.modern then DLMDragonSkin.Close(DLM.closeButton)
        else DLM.closeButton:SetText("X") end
    end
	SetFontColor(DLM.titleText, skin.title)
	SetFontColor(DLM.subtitleText, skin.subtitle)
	SetFontColor(DLM.leftTitle, skin.title)
	SetFontColor(DLM.contentTitle, skin.title)
	SetFontColor(DLM.leftPageText, skin.muted)
	SetFontColor(DLM.lootPageText, skin.muted)
	SetFontColor(DLM.statusText, skin.muted)
	UpdateSkinButton()
	UpdateGMAddToggleButton()
end

SetSkin = function(key, quiet)
	local normalized = NormalizeSkinKey(key)
	if not normalized then
		Print("Unknown skin. Available: " .. SkinListText())
		return
	end

	EnsureDB()
	AtlasLoot_DynamicMobLootDB.skin = normalized
	ApplyCurrentSkin()

	if not quiet then
		Print("Skin set to " .. SKINS[normalized].label .. ".")
	end
end

CycleSkin = function()
	local current = CurrentSkinKey()
	local nextIndex = 1

	for index, key in ipairs(SKIN_ORDER) do
		if key == current then
			nextIndex = index + 1
			break
		end
	end

	if nextIndex > #SKIN_ORDER then
		nextIndex = 1
	end

	SetSkin(SKIN_ORDER[nextIndex])
end

local function CreatePanel(parent)
	local panel = CreateFrame("Frame", nil, parent)
	StylePanel(panel)
	return panel
end

local function CreateLabel(parent, text, template)
	local label = parent:CreateFontString(nil, "OVERLAY", template or "GameFontNormalSmall")
	label:SetText(text or "")
	label:SetJustifyH("LEFT")
	return label
end

local CREATURE_RANK_LABELS = {
	[1] = "Elite",
	[2] = "Rare Elite",
	[3] = "Boss",
	[4] = "Rare",
}

local function CreatureLevelText(row)
	local minLevel = tonumber(row.minLevel) or 0
	local maxLevel = tonumber(row.maxLevel) or 0
	if minLevel <= 0 and maxLevel <= 0 then
		return nil
	end

	if minLevel <= 0 then
		minLevel = maxLevel
	end

	if maxLevel <= 0 then
		maxLevel = minLevel
	end

	if minLevel == maxLevel then
		return "lvl " .. tostring(maxLevel)
	end

	return string.format("lvl %d-%d", minLevel, maxLevel)
end

local function CreatureRarityText(row)
	local rank = tonumber(row.rank) or 0
	local labels = {}
	local rankLabel = CREATURE_RANK_LABELS[rank]

	if rankLabel then
		table.insert(labels, rankLabel)
	end

	if tonumber(row.dungeonBoss) == 1 and rank ~= 3 then
		table.insert(labels, "Boss")
	end

	if #labels == 0 then
		return nil
	end

	return table.concat(labels, " ")
end

local function CreatureMetaText(row)
	local levelText = CreatureLevelText(row)
	local rarityText = CreatureRarityText(row)

	if levelText and rarityText then
		return levelText .. " " .. rarityText
	end

	return levelText or rarityText or ""
end

local function DisplayLeftRows()
	if not DLM.leftRows then
		return
	end

	local rows = DLM.resultRows or {}
	local offset = DLM.leftOffset or 0

	for i, button in ipairs(DLM.leftRows) do
		local row = rows[offset + i]
		if row then
			button:Show()
			button.row = row
			if row.kind == "mob" then
				button:EnableMouse(true)
				local meta = CreatureMetaText(row)
				if meta ~= "" then
					meta = " |cff888888" .. meta .. "|r"
				end
				button.text:SetText(string.format("|cff80ff80%d|r  %s%s |cff888888loot %d|r", row.entry, row.name or "Creature", meta, row.lootId or 0))
			elseif row.kind == "item" then
				button:EnableMouse(true)
				button.text:SetText(ItemLink(row.entry, row.name, row.quality) .. string.format(" |cff888888ilvl %s|r", row.itemLevel or 0))
			elseif row.kind == "mapCategory" then
				button:EnableMouse(false)
				button.text:SetText("|cffffcc66" .. tostring(row.name or "Maps") .. "|r")
			elseif row.kind == "map" then
				button:EnableMouse(true)
				button.text:SetText(string.format("|cff80dfff%d|r  %s", row.entry or 0, row.name or "Map"))
			else
				button:EnableMouse(false)
				button.text:SetText("")
			end
		else
			button.row = nil
			button:EnableMouse(false)
			button:Hide()
		end
	end

	DLM.leftPageText:SetText(string.format("%d-%d / %d", math.min(offset + 1, #rows), math.min(offset + #DLM.leftRows, #rows), #rows))
end

local function LootRowText(row)
	if row.kind == "ref" then
		return string.format("|cffffcc66Reference %s|r  Chance: %s%%  Group: %s  Mode: %s  Depth: %s  |cff888888click to open|r",
			row.referenceId or 0, row.chance or "0", row.groupId or 0, row.lootMode or 0, row.depth or 0)
	end

	if row.kind == "drop" then
		return string.format("|cff80ff80%d|r %s  %s%%  Count: %s-%s  Group: %s  Source: %s%s",
			row.creatureEntry or 0,
			row.creatureName or "Creature",
			row.chance or "0",
			row.minCount or 0,
			row.maxCount or 0,
			row.groupId or 0,
			row.source or "DIRECT",
			row.referenceId and tonumber(row.referenceId) and tonumber(row.referenceId) > 0 and (" " .. row.referenceId) or "")
	end

	return string.format("%s  %s%%  Count: %s-%s  Group: %s  Source: %s%s",
		ItemLink(row.itemId, row.itemName, row.quality),
		row.chance or "0",
		row.minCount or 0,
		row.maxCount or 0,
		row.groupId or 0,
		row.source or "DIRECT",
		row.referenceId and tonumber(row.referenceId) and tonumber(row.referenceId) > 0 and (" " .. row.referenceId) or "")
end

function DisplayLootRows()
	if not DLM.lootRows then
		return
	end

	local rows = FilterLootRows(DLM.rows)
	DLM.filteredRows = rows
	DLM.lootOffset = math.min(DLM.lootOffset or 0, math.max(0, #rows - #DLM.lootRows))
	local offset = DLM.lootOffset or 0

	for i, button in ipairs(DLM.lootRows) do
		local row = rows[offset + i]
		if row then
			button:Show()
			button.row = row
			local showAdd = row.kind == "loot" and row.itemId and ShowGMAddButtons()
			if showAdd then
				button.addButton:Show()
			else
				button.addButton:Hide()
			end
			button.icon:ClearAllPoints()
			if showAdd then
				button.icon:SetPoint("LEFT", button.addButton, "RIGHT", 4, 0)
			else
				button.icon:SetPoint("LEFT", button, "LEFT", 0, 0)
			end
            local text = row.kind == "loot" and ItemLink(row.itemId, row.itemName, row.quality) or LootRowText(row)
            if CurrentSkin().modern then
                text = text:gsub("|cff(%x%x)(%x%x)(%x%x)", function(r,g,b)
                    r,g,b=tonumber(r,16),tonumber(g,16),tonumber(b,16)
                    if r==g and g==b then return "|cffffffff" end
                    return string.format("|cff%02x%02x%02x",math.floor(76.5+0.7*r),
                        math.floor(76.5+0.7*g),math.floor(76.5+0.7*b))
                end)
            end
            button.text:SetText(text)
            for _,label in ipairs({button.text,button.chance,button.count}) do
                label:SetTextColor(1,1,1)
            end
            local chance = tonumber(row.chance) or 0
            button.chance:SetText(row.kind == "loot" and (chance > 0 and (row.chance .. "%") or "Group roll") or "")
            button.count:SetText(row.kind == "loot" and ((row.minCount == row.maxCount)
                and ("x" .. row.minCount) or ("x" .. row.minCount .. "-" .. row.maxCount)) or "")
			if row.kind == "loot" then
				button.icon:SetTexture(ItemIcon(row.itemId))
				button.icon:Show()
			else
				button.icon:SetTexture(row.kind == "drop" and "Interface\\Icons\\INV_Misc_Map_01" or "Interface\\Icons\\INV_Misc_Book_09")
				button.icon:Show()
			end
		else
			button.row = nil
			button.addButton:Hide()
			button:Hide()
		end
	end

	DLM.lootPageText:SetText(string.format("%d-%d / %d", math.min(offset + 1, #rows), math.min(offset + #DLM.lootRows, #rows), #rows))
	QueryVisibleLootItemInfo()
end

local function RefreshDisplay()
	DisplayLeftRows()
	DisplayLootRows()
end

local function ClampOffset(offset, rowCount, visibleCount)
	visibleCount = visibleCount or 0
	if visibleCount <= 0 then
		return 0
	end

	return math.min(math.max(0, offset or 0), math.max(0, (rowCount or 0) - visibleCount))
end

local function ApplyResult(result, fromHistory)
	if DLM.current and not fromHistory then
		table.insert(DLM.history, DLM.current)
		if #DLM.history > 25 then
			table.remove(DLM.history, 1)
		end
	end

	DLM.current = result
	if DLM.SetLootOnly then DLM.SetLootOnly(result.refresh and result.refresh.command == "MOB") end
	DLM.rows = result.rows or {}
	DLM.resultRows = result.resultRows or {}
	if result.preserveOffsets then
		DLM.lootOffset = ClampOffset(result.lootOffset, #DLM.rows, DLM.lootRows and #DLM.lootRows or 0)
		DLM.leftOffset = ClampOffset(result.leftOffset, #DLM.resultRows, DLM.leftRows and #DLM.leftRows or 0)
	else
		DLM.lootOffset = 0
		DLM.leftOffset = 0
	end

	if result.title then
		DLM.contentTitle:SetText(result.title)
	end

	if result.status then
		SetStatus(result.status)
	else
		SetStatus("")
	end

	RefreshDisplay()
end

local function Back()
	DLM.pending = {}
	DLM.pageQueue = nil
	local previous = table.remove(DLM.history)
	if not previous then
		Print("No previous dynamic loot view.")
		return
	end

	ApplyResult(previous, true)
end

local function BuildCacheKey(command, ...)
	local key = command
	for i = 1, select("#", ...) do
		key = key .. ":" .. tostring(select(i, ...))
	end
	return key
end

local function SendCachedRequest(command, key, status, rows, resultRows, ...)
    DLM.pending = {}
    DLM.pageQueue = nil
    if DLM.lootFilterBox then DLM.lootFilterBox:SetText("") end
    key = "all-pages-v2:" .. key
	local refresh = { command = command, args = { ... } }
	local cached = CacheGet(key)
	if cached then
		cached.refresh = cached.refresh or refresh
		cached.cacheKey = cached.cacheKey or key
		ApplyResult(cached)
		return
	end

	DLM.requestId = DLM.requestId + 1
	local requestId = DLM.requestId
	DLM.pending[requestId] = {
        sentAt = GetTime(),
		key = key,
		command = command,
		rows = rows or {},
		resultRows = resultRows or {},
		refresh = refresh,
	}
	SendRequestPayload(requestId, command, ...)
	SetStatus(status)
    DLM.rows, DLM.resultRows = {}, {}
    DLM.contentTitle:SetText(status)
    if DLM.SetLootOnly then DLM.SetLootOnly(command == "MOB") end
    RefreshDisplay()
end

local function RefreshCurrent()
	if not DLM.current or not DLM.current.refresh then
		Print("Nothing to refresh yet.")
		return
	end

	DLM.pending = {}
	DLM.pageQueue = nil
	local refresh = DLM.current.refresh
	local args = refresh.args or {}
	DLM.requestId = DLM.requestId + 1
	local requestId = DLM.requestId
	DLM.pending[requestId] = {
        sentAt = GetTime(),
		key = DLM.current.cacheKey,
		command = refresh.command,
		rows = {},
		resultRows = {},
		refresh = refresh,
		noHistory = true,
		preserveOffsets = true,
		lootOffset = DLM.lootOffset or 0,
		leftOffset = DLM.leftOffset or 0,
	}
	QueryVisibleLootItemInfo()
	SendRequestPayload(requestId, refresh.command, unpack(args))
	SetStatus("Refreshing...")
end

local function RequestConfig()
	SendRequest("CFG")
end

local function RequestMob(entry, page)
	entry = tonumber(entry)
	page = tonumber(page) or 1
	if not entry then
		Print("Creature entry is required.")
		return
	end

	SendCachedRequest("MOB", BuildCacheKey("MOB", entry, page), "Loading creature loot...", {}, {}, entry, page)
end

local function RequestItem(itemId, page)
	itemId = tonumber(itemId)
	page = tonumber(page) or 1
	if not itemId then
		Print("Item entry is required.")
		return
	end

	SendCachedRequest("ITEM", BuildCacheKey("ITEM", itemId, page), "Searching creature drops...", {}, {}, itemId, page)
end

local function RequestReference(referenceId, page)
	referenceId = tonumber(referenceId)
	page = tonumber(page) or 1
	if not referenceId then
		Print("Reference loot id is required.")
		return
	end

	SendCachedRequest("REF", BuildCacheKey("REF", referenceId, page), "Loading reference loot...", {}, {}, referenceId, page)
end

local function RequestSearch(text)
	text = tostring(text or ""):gsub("^%s+", ""):gsub("%s+$", "")
	if text == "" then
		Print("Search text is required.")
		return
	end

	SendCachedRequest("SEARCH", BuildCacheKey("SEARCH", string.lower(text)), "Searching creatures and items...", {}, {}, text)
end

local function RequestCreatureName(text)
	text = tostring(text or ""):gsub("^%s+", ""):gsub("%s+$", "")
	if text == "" then
		Print("Creature name is required.")
		return
	end

	SendCachedRequest("MOBNAME", BuildCacheKey("MOBNAME", string.lower(text)), "Searching creatures...", {}, {}, text)
end

local RequestMapBrowse

local function RequestMap(text)
	text = tostring(text or ""):gsub("^%s+", ""):gsub("%s+$", "")
	if text == "" then
		RequestMapBrowse()
		return
	end

	SendCachedRequest("MAP", BuildCacheKey("MAP", string.lower(text)), "Searching map bosses...", {}, {}, text)
end

function RequestMapBrowse()
	SendCachedRequest("MAPS", BuildCacheKey("MAPS"), "Loading map categories...", {}, {})
end

local function ParseLootRow(fields)
	return {
		kind = "loot",
		source = fields[3],
		sourceId = tonumber(fields[4]) or 0,
		referenceId = tonumber(fields[5]) or 0,
		depth = tonumber(fields[6]) or 0,
		path = fields[7],
		chance = fields[8],
		minCount = tonumber(fields[9]) or 0,
		maxCount = tonumber(fields[10]) or 0,
		groupId = tonumber(fields[11]) or 0,
		lootMode = tonumber(fields[12]) or 0,
		quest = tonumber(fields[13]) or 0,
		itemId = tonumber(fields[14]) or 0,
		itemName = fields[15],
		quality = tonumber(fields[16]) or 0,
		itemLevel = tonumber(fields[17]) or 0,
		requiredLevel = tonumber(fields[18]) or 0,
		itemClass = tonumber(fields[19]) or 0,
		itemSubClass = tonumber(fields[20]) or 0,
		inventoryType = tonumber(fields[21]) or 0,
		bonding = tonumber(fields[22]) or 0,
		allowableClass = tonumber(fields[23]) or 0,
		allowableRace = tonumber(fields[24]) or 0,
		itemSet = tonumber(fields[25]) or 0,
	}
end

local function ParseReferenceRow(fields)
	return {
		kind = "ref",
		referenceId = tonumber(fields[4]) or 0,
		chance = fields[5],
		lootMode = tonumber(fields[6]) or 0,
		groupId = tonumber(fields[7]) or 0,
		quest = tonumber(fields[8]) or 0,
		depth = tonumber(fields[9]) or 0,
		path = fields[10],
	}
end

local function ParseDropRow(fields)
	return {
		kind = "drop",
		creatureEntry = tonumber(fields[3]) or 0,
		lootId = tonumber(fields[4]) or 0,
		creatureName = fields[5],
		source = fields[6],
		referenceId = tonumber(fields[7]) or 0,
		depth = tonumber(fields[8]) or 0,
		chance = fields[9],
		minCount = tonumber(fields[10]) or 0,
		maxCount = tonumber(fields[11]) or 0,
		groupId = tonumber(fields[12]) or 0,
		lootMode = tonumber(fields[13]) or 0,
		quest = tonumber(fields[14]) or 0,
	}
end

local function FlushRowChunk(pending)
	if pending and pending.rowChunk and pending.rowChunk ~= "" then
		table.insert(pending.rows, ParseLootRow(SplitMessage("ROW|" .. pending.rowChunk)))
		pending.rowChunk = nil
	end
end

local function FinishRequest(requestId)
	local pending = DLM.pending[requestId]
	if not pending then
		return
	end

    FlushRowChunk(pending)
    if pending.totalPages and pending.page < pending.totalPages
        and (pending.command == "MOB" or pending.command == "REF" or pending.command == "ITEM") then
        DLM.pending[requestId] = nil
        DLM.pageQueue = {pending = pending, due = GetTime() + 0.65}
        SetStatus(string.format("Loading loot page %d of %d...", pending.page + 1, pending.totalPages))
        return
    end
    if pending.command == "MOB" or pending.command == "REF" then
        pending.status = string.format("%d items returned by server. Reference/group chances may be approximate.%s",
            pending.total or 0, (pending.total or 0) >= (DLM.serverConfig.maxItems or 200)
                and " Server item limit reached; more drops may exist." or "")
    end

    local result = {
		rows = pending.rows or {},
		resultRows = pending.resultRows or {},
		title = pending.title or "Mob Loot",
		status = pending.status,
		refresh = pending.refresh,
		cacheKey = pending.key,
		preserveOffsets = pending.preserveOffsets,
		lootOffset = pending.lootOffset,
		leftOffset = pending.leftOffset,
	}

	CacheSet(pending.key, {
		rows = result.rows,
		resultRows = result.resultRows,
		title = result.title,
		status = result.status,
		refresh = result.refresh,
		cacheKey = result.cacheKey,
	})
	DLM.pending[requestId] = nil
	ApplyResult(result, pending.noHistory)
end

local function HandleAddonMessage(message)
	local fields = SplitMessage(message)
	local command = fields[1]
	local requestId = tonumber(fields[2]) or 0

	if command == "CFG" then
		DLM.revision = tonumber(fields[3]) or DLM.revision
		DLM.serverConfig.maxResults = tonumber(fields[4]) or 100
		DLM.serverConfig.maxItems = tonumber(fields[5]) or 200
		SetStatus("Connected to dynamic loot service.")
		return
	end

	if command == "ERR" then
        if requestId >= 1000000 then return end
		SetStatus(fields[3] or "Request failed.")
		Print(fields[3] or "Request failed.")
		DLM.pending[requestId] = nil
		return
	end

	if command == "ADDOK" then
		Print(string.format("Added %sx %s (%s).", fields[4] or "1", fields[5] or "item", fields[3] or "0"))
		DLM.pending[requestId] = nil
		return
	end

	if command == "BEGIN" then
		local pending = DLM.pending[requestId]
		if not pending then return end

		pending.responseType = fields[3]
		pending.page = tonumber(fields[4]) or 1
		pending.totalPages = tonumber(fields[5]) or 1
		pending.total = tonumber(fields[6]) or 0
		pending.primaryId = tonumber(fields[7]) or 0
		pending.secondaryId = tonumber(fields[8]) or 0
		pending.revision = tonumber(fields[9]) or DLM.revision
		pending.name = fields[10] or ""

		if pending.responseType == "MOB" then
			pending.title = string.format("%s (%d)  LootId: %d", pending.name, pending.primaryId, pending.secondaryId)
		elseif pending.responseType == "REF" then
			pending.title = string.format("Reference Loot %d", pending.primaryId)
		elseif pending.responseType == "ITEM" then
			pending.title = string.format("Mobs Dropping %s (%d)", ItemLink(pending.primaryId, pending.name, 1), pending.primaryId)
		elseif pending.responseType == "MAP" then
			pending.title = "Map Bosses: " .. (pending.name or "")
		elseif pending.responseType == "MAPS" then
			pending.title = "Browse Maps"
		elseif pending.responseType == "MOBSEARCH" then
			pending.title = "Creature Name: " .. (pending.name or "")
		elseif pending.responseType == "SEARCH" then
			pending.title = "Search: " .. (pending.name or "")
		end
		return
	end

	local pending = DLM.pending[requestId]
	if not pending then
		return
	end

	if command == "REF" then
		if (pending.page or 1) == 1 then table.insert(pending.rows, ParseReferenceRow(fields)) end
	elseif command == "ROW" then
		FlushRowChunk(pending)
		table.insert(pending.rows, ParseLootRow(fields))
	elseif command == "ROWCHUNK" then
		local chunkIndex = tonumber(fields[3]) or 0
		if chunkIndex == 0 then
			FlushRowChunk(pending)
			pending.rowChunk = fields[4] or ""
		else
			pending.rowChunk = (pending.rowChunk or "") .. (fields[4] or "")
		end
	elseif command == "DROP" then
		FlushRowChunk(pending)
		table.insert(pending.rows, ParseDropRow(fields))
	elseif command == "SROW" then
		FlushRowChunk(pending)
		if fields[3] == "MOB" then
			local hasCreatureMeta = fields[10] ~= nil and tonumber(fields[6]) ~= nil
			table.insert(pending.resultRows, {
				kind = "mob",
				entry = tonumber(fields[4]) or 0,
				lootId = tonumber(fields[5]) or 0,
				minLevel = hasCreatureMeta and (tonumber(fields[6]) or 0) or 0,
				maxLevel = hasCreatureMeta and (tonumber(fields[7]) or 0) or 0,
				rank = hasCreatureMeta and (tonumber(fields[8]) or 0) or 0,
				dungeonBoss = hasCreatureMeta and (tonumber(fields[9]) or 0) or 0,
				name = hasCreatureMeta and (fields[10] or "") or (fields[6] or ""),
			})
		elseif fields[3] == "ITEM" then
			table.insert(pending.resultRows, {
				kind = "item",
				entry = tonumber(fields[4]) or 0,
				quality = tonumber(fields[5]) or 0,
				itemLevel = tonumber(fields[6]) or 0,
				requiredLevel = tonumber(fields[7]) or 0,
				itemClass = tonumber(fields[8]) or 0,
				itemSubClass = tonumber(fields[9]) or 0,
				inventoryType = tonumber(fields[10]) or 0,
				name = fields[11] or "",
			})
		elseif fields[3] == "MAPCAT" then
			table.insert(pending.resultRows, {
				kind = "mapCategory",
				name = fields[4] or "Maps",
			})
		elseif fields[3] == "MAP" then
			table.insert(pending.resultRows, {
				kind = "map",
				entry = tonumber(fields[4]) or 0,
				expansion = tonumber(fields[5]) or 0,
				mapType = tonumber(fields[6]) or 0,
				category = fields[7] or "",
				name = fields[8] or "",
			})
		end
	elseif command == "END" then
		FinishRequest(requestId)
	end
end

local function MakeLeftRow(parent, index)
	local button = CreateFrame("Button", nil, parent)
	button:SetHeight(22)
	button:SetPoint("TOPLEFT", parent, "TOPLEFT", 8, -8 - ((index - 1) * 24))
	button:SetPoint("RIGHT", parent, "RIGHT", -8, 0)
	button.text = button:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
	button.text:SetPoint("LEFT", button, "LEFT", 4, 0)
	button.text:SetPoint("RIGHT", button, "RIGHT", -4, 0)
	button.text:SetJustifyH("LEFT")
	button:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight")
	button:SetScript("OnClick", function(self)
		if not self.row then
			return
		end

		if self.row.kind == "mob" then
			RequestMob(self.row.entry, 1)
		elseif self.row.kind == "item" then
			RequestItem(self.row.entry, 1)
		elseif self.row.kind == "map" then
			RequestMap(self.row.entry)
		end
	end)
	return button
end

local function MakeLootRow(parent, index)
	local button = CreateFrame("Button", nil, parent)
	button:SetHeight(28)
	button:SetPoint("TOPLEFT", parent, "TOPLEFT", 8, -8 - ((index - 1) * 30))
	button:SetPoint("RIGHT", parent, "RIGHT", -8, 0)
	button:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight")

	button.addButton = CreateFrame("Button", nil, button, "UIPanelButtonTemplate")
	button.addButton:SetSize(32, 20)
	button.addButton:SetPoint("LEFT", button, "LEFT", 0, 0)
	button.addButton:SetText("Add")
	StyleButton(button.addButton)
	button.addButton:Hide()
	button.addButton:SetScript("OnClick", function(self)
		local owner = self:GetParent()
		if owner and owner.row and owner.row.itemId then
			RequestAddItem(owner.row.itemId, 1)
		end
	end)
	button.addButton:SetScript("OnEnter", function(self)
		GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
		GameTooltip:AddLine("Add Item", 0.2, 0.8, 1.0)
		GameTooltip:AddLine("Runs the server .additem command for this item.", 1.0, 1.0, 1.0)
		GameTooltip:Show()
	end)
	button.addButton:SetScript("OnLeave", function()
		GameTooltip:Hide()
	end)

	button.icon = button:CreateTexture(nil, "ARTWORK")
	button.icon:SetSize(24, 24)
	button.icon:SetPoint("LEFT", button, "LEFT", 0, 0)

	button.text = button:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
	button.text:SetPoint("LEFT", button.icon, "RIGHT", 6, 0)
	button.text:SetPoint("RIGHT", button, "RIGHT", -152, 0)
    button.text:SetHeight(24)
    button.text:SetJustifyH("LEFT")
    button.chance = button:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    button.chance:SetPoint("RIGHT", button, "RIGHT", -66, 0)
    button.chance:SetWidth(82)
    button.chance:SetJustifyH("RIGHT")
    button.count = button:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    button.count:SetPoint("RIGHT", button, "RIGHT", -4, 0)
    button.count:SetWidth(60)
    button.count:SetJustifyH("RIGHT")

    button:SetScript("OnEnter", function(self)
        if self.row and self.row.kind == "loot" and self.row.itemId then
			GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
			GameTooltip:SetHyperlink("item:" .. tostring(self.row.itemId) .. ":0:0:0:0:0:0:0")
            GameTooltip:AddLine("Source: " .. (self.row.source or "DIRECT") .. "  Group: " .. (self.row.groupId or 0), 0.7, 0.7, 0.7)
            GameTooltip:AddLine("Shift-click: link  |  Ctrl-click: dressing room", 0.7, 0.7, 0.7)
            GameTooltip:Show()
		elseif self.row and self.row.kind == "ref" and self.row.referenceId then
			GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
			GameTooltip:AddLine("Reference " .. tostring(self.row.referenceId), 1.0, 0.82, 0.25)
			GameTooltip:AddLine("Click to view this reference loot table.", 1.0, 1.0, 1.0)
			GameTooltip:Show()
		end
	end)
	button:SetScript("OnLeave", function()
		GameTooltip:Hide()
	end)
    button:SetScript("OnClick", function(self)
        if self.row and self.row.kind == "loot" then
            local link = ItemLink(self.row.itemId, self.row.itemName, self.row.quality)
            if IsControlKeyDown() then DressUpItemLink(link)
            elseif IsShiftKeyDown() then ChatEdit_InsertLink(link) end
        elseif self.row and self.row.kind == "ref" and self.row.referenceId then
			RequestReference(self.row.referenceId, 1)
		end
	end)
	return button
end

local function CreateUI()
	if DLM.frame then
		return
	end

	EnsureDB()

	local frame = CreateFrame("Frame", "AtlasLoot_DynamicMobLootFrame", UIParent)
	DLM.frame = frame
	frame:SetSize(940, 640)
	frame:SetClampedToScreen(true)
	frame:SetFrameStrata("DIALOG")
	tinsert(UISpecialFrames, "AtlasLoot_DynamicMobLootFrame")
	frame:SetPoint("CENTER")
	frame:SetMovable(true)
	frame:EnableMouse(true)
	frame:RegisterForDrag("LeftButton")
	frame:SetScript("OnDragStart", frame.StartMoving)
	frame:SetScript("OnDragStop", frame.StopMovingOrSizing)
	ApplyCurrentSkin()
	frame:Hide()

	local title = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
	DLM.titleText = title
	title:SetPoint("TOPLEFT", frame, "TOPLEFT", 28, -8)
	title:SetText("Dynamic Mob Loot")

	local subtitle = CreateLabel(frame, "Ctrl-left-click a creature to browse its loot. Wheel scrolls the list.", "GameFontHighlightSmall")
	DLM.subtitleText = subtitle
	subtitle:SetPoint("TOPLEFT", frame, "TOPLEFT", 28, -38)

	local close = CreateButton(frame, "X", 28, 24)
    DLM.closeButton = close
	close:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -8, -5)
	close:SetScript("OnClick", function() frame:Hide() end)

	local searchPanel = CreatePanel(frame)
	searchPanel:SetPoint("TOPLEFT", frame, "TOPLEFT", 22, -58)
	searchPanel:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -22, -58)
	searchPanel:SetHeight(62)

	local searchLabel = CreateLabel(searchPanel, "Creature, map, or item lookup", "GameFontNormalSmall")
	searchLabel:SetPoint("TOPLEFT", searchPanel, "TOPLEFT", 12, -8)

	local search = CreateFrame("EditBox", nil, searchPanel, "InputBoxTemplate")
	DLM.searchBox = search
	search:SetSize(292, 24)
	search:SetPoint("TOPLEFT", searchPanel, "TOPLEFT", 14, -28)
	search:SetAutoFocus(false)
	search:SetScript("OnEnterPressed", function(self)
		RequestCreatureName(self:GetText())
		self:ClearFocus()
	end)

	local creatureNameButton = CreateButton(searchPanel, "Creature", 104, 24)
	creatureNameButton:SetPoint("LEFT", search, "RIGHT", 14, 0)
	creatureNameButton:SetScript("OnClick", function() RequestCreatureName(search:GetText()) end)

	local mobButton = CreateButton(searchPanel, "Entry", 88, 24)
	mobButton:SetPoint("LEFT", creatureNameButton, "RIGHT", 8, 0)
	mobButton:SetScript("OnClick", function() RequestMob(search:GetText(), 1) end)

	local itemButton = CreateButton(searchPanel, "Item", 70, 24)
	itemButton:SetPoint("LEFT", mobButton, "RIGHT", 8, 0)
	itemButton:SetScript("OnClick", function() RequestItem(search:GetText(), 1) end)

	local searchButton = CreateButton(searchPanel, "All", 44, 24)
	searchButton:SetPoint("LEFT", itemButton, "RIGHT", 8, 0)
	searchButton:SetScript("OnClick", function() RequestSearch(search:GetText()) end)

	local mapButton = CreateButton(searchPanel, "Map", 54, 24)
	mapButton:SetPoint("LEFT", searchButton, "RIGHT", 8, 0)
	mapButton:SetScript("OnClick", function() RequestMap(search:GetText()) end)

	local browseButton = CreateButton(searchPanel, "Browse", 64, 24)
	browseButton:SetPoint("LEFT", mapButton, "RIGHT", 8, 0)
	browseButton:SetScript("OnClick", function() RequestMapBrowse() end)

	local backButton = CreateButton(frame, "Back", 72, 24)
	backButton:SetPoint("TOPLEFT", frame, "TOPLEFT", 28, -130)
	backButton:SetScript("OnClick", Back)

	local refreshButton = CreateButton(frame, "Refresh", 86, 24)
	refreshButton:SetPoint("LEFT", backButton, "RIGHT", 10, 0)
	refreshButton:SetScript("OnClick", RefreshCurrent)

	local clearButton = CreateButton(frame, "Clear Cache", 96, 24)
	clearButton:SetPoint("LEFT", refreshButton, "RIGHT", 10, 0)
	clearButton:SetScript("OnClick", ClearCache)

	local skinButton = CreateButton(frame, "", 128, 24)
	DLM.skinButton = skinButton
	skinButton:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -184, -5)
	skinButton:SetScript("OnClick", CycleSkin)
	skinButton:SetScript("OnEnter", function(self)
		GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
		GameTooltip:AddLine("Loot Browser Skin", 0.2, 0.8, 1.0)
		GameTooltip:AddLine("Click to cycle styles.", 1.0, 1.0, 1.0)
		GameTooltip:AddLine("/dloot skin " .. CurrentSkinKey(), 0.72, 0.72, 0.72)
		GameTooltip:AddLine("Available: " .. SkinListText(), 0.72, 0.72, 0.72)
		GameTooltip:Show()
	end)
	skinButton:SetScript("OnLeave", function()
		GameTooltip:Hide()
	end)

	local gmAddButton = CreateButton(frame, "", 116, 24)
	DLM.gmAddButton = gmAddButton
	gmAddButton:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -58, -5)
	gmAddButton:SetScript("OnClick", ToggleGMAddButtons)
	gmAddButton:SetScript("OnEnter", function(self)
		GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
		GameTooltip:AddLine("GM Add Buttons", 0.2, 0.8, 1.0)
		GameTooltip:AddLine("Show or hide the Add buttons on Dynamic Mob Loot item rows.", 1.0, 1.0, 1.0)
		GameTooltip:AddLine("/dloot gmadd", 0.72, 0.72, 0.72)
		GameTooltip:Show()
	end)
	gmAddButton:SetScript("OnLeave", function()
		GameTooltip:Hide()
	end)

	local leftPanel = CreatePanel(frame)
	leftPanel:SetPoint("TOPLEFT", frame, "TOPLEFT", 22, -192)
	leftPanel:SetSize(278, 378)

	local leftTitle = CreateLabel(frame, "Results", "GameFontNormal")
	DLM.leftTitle = leftTitle
	leftTitle:SetPoint("BOTTOMLEFT", leftPanel, "TOPLEFT", 4, 8)

	local lootPanel = CreatePanel(frame)
	DLM.lootPanel = lootPanel
	lootPanel:SetPoint("TOPLEFT", leftPanel, "TOPRIGHT", 16, 0)
	lootPanel:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -22, 70)

	DLM.contentTitle = frame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
	DLM.contentTitle:SetPoint("BOTTOMLEFT", lootPanel, "TOPLEFT", 4, 8)
	DLM.contentTitle:SetPoint("RIGHT", lootPanel, "RIGHT", -166, 0)
	DLM.contentTitle:SetHeight(16)
	DLM.contentTitle:SetJustifyH("LEFT")
	DLM.contentTitle:SetText("Search for a creature, item, or entry ID.")

	DLM.leftRows = {}
	for i = 1, 13 do
		DLM.leftRows[i] = MakeLeftRow(leftPanel, i)
	end

	DLM.lootRows = {}
	for i = 1, 12 do
		DLM.lootRows[i] = MakeLootRow(lootPanel, i)
	end

	local leftPrev = CreateButton(frame, "<", 34, 22)
	leftPrev:SetPoint("TOPLEFT", leftPanel, "BOTTOMLEFT", 0, -8)
	leftPrev:SetScript("OnClick", function()
		DLM.leftOffset = math.max(0, (DLM.leftOffset or 0) - #DLM.leftRows)
		DisplayLeftRows()
	end)

	local leftNext = CreateButton(frame, ">", 34, 22)
	leftNext:SetPoint("LEFT", leftPrev, "RIGHT", 8, 0)
	leftNext:SetScript("OnClick", function()
		DLM.leftOffset = math.min(math.max(0, #DLM.resultRows - #DLM.leftRows), (DLM.leftOffset or 0) + #DLM.leftRows)
		DisplayLeftRows()
	end)

	DLM.leftPageText = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
	DLM.leftPageText:SetPoint("LEFT", leftNext, "RIGHT", 10, 0)
	DLM.leftPageText:SetText("0 / 0")

	local lootPrev = CreateButton(frame, "<", 34, 22)
	lootPrev:SetPoint("TOPLEFT", lootPanel, "BOTTOMLEFT", 0, -8)
	lootPrev:SetScript("OnClick", function()
		DLM.lootOffset = math.max(0, (DLM.lootOffset or 0) - #DLM.lootRows)
		DisplayLootRows()
	end)

	local lootNext = CreateButton(frame, ">", 34, 22)
	lootNext:SetPoint("LEFT", lootPrev, "RIGHT", 8, 0)
	lootNext:SetScript("OnClick", function()
		local filtered = FilterLootRows(DLM.rows)
		DLM.lootOffset = math.min(math.max(0, #filtered - #DLM.lootRows), (DLM.lootOffset or 0) + #DLM.lootRows)
		DisplayLootRows()
	end)

	DLM.lootPageText = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
	DLM.lootPageText:SetPoint("LEFT", lootNext, "RIGHT", 10, 0)
	DLM.lootPageText:SetText("0 / 0")

	DLM.statusText = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
	DLM.statusText:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", 26, 24)
	DLM.statusText:SetPoint("RIGHT", frame, "RIGHT", -26, 0)
	DLM.statusText:SetJustifyH("LEFT")
	DLM.statusText:SetText("")

    local filter = CreateFrame("EditBox", nil, frame, "InputBoxTemplate")
    DLM.lootFilterBox = filter
    filter:SetSize(156, 22)
    filter:SetPoint("TOPLEFT", frame, "TOPLEFT", 386, -130)
    filter:SetAutoFocus(false)
    filter:SetMaxLetters(80)
    filter:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
    filter:SetScript("OnTextChanged", function(self)
        DLM.lootFilter = self:GetText()
        DLM.lootOffset = 0
        DisplayLootRows()
    end)
    local sort = CreateButton(frame, "Sort: rate", 96, 22)
    sort:SetPoint("LEFT", filter, "RIGHT", 10, 0)
    DLM.sortMode = "chance"
    sort:SetScript("OnClick", function(self)
        DLM.sortMode = DLM.sortMode == "chance" and "name" or DLM.sortMode == "name" and "quality" or "chance"
        self:SetText("Sort: " .. (DLM.sortMode == "chance" and "rate" or DLM.sortMode))
        DLM.lootOffset = 0
        DisplayLootRows()
    end)
    local details = CreateButton(frame, "Details: off", 96, 22)
    details:SetPoint("LEFT", sort, "RIGHT", 8, 0)
    details:SetScript("OnClick", function(self)
        DLM.showDetails = not DLM.showDetails
        self:SetText(DLM.showDetails and "Details: on" or "Details: off")
        DLM.lootOffset = 0
        DisplayLootRows()
    end)
    local target = CreateButton(frame, "Target loot", 90, 22)
    target:SetPoint("BOTTOMRIGHT",frame,"BOTTOMRIGHT",-24,18)
    target:SetScript("OnClick", function() if DLM.OpenUnit then DLM.OpenUnit("target") end end)
    lootPanel:EnableMouseWheel(true)
    lootPanel:SetScript("OnMouseWheel", function(_, delta)
        DLM.lootOffset = math.max(0, (DLM.lootOffset or 0) - delta * 3)
        DisplayLootRows()
    end)
    for _, row in ipairs(DLM.lootRows) do
        row:EnableMouseWheel(true)
        row:SetScript("OnMouseWheel", lootPanel:GetScript("OnMouseWheel"))
    end
    DLM.SetLootOnly = function(onlyLoot)
        for _, control in ipairs({leftPanel, leftTitle, leftPrev, leftNext, DLM.leftPageText}) do
            if onlyLoot then control:Hide() else control:Show() end
        end
        lootPanel:ClearAllPoints()
        if onlyLoot then lootPanel:SetPoint("TOPLEFT", frame, "TOPLEFT", 22, -192)
        else lootPanel:SetPoint("TOPLEFT", leftPanel, "TOPRIGHT", 16, 0) end
        lootPanel:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -22, 70)
    end
    DLM.SetLootOnly(false)
    local rateLabel = CreateLabel(frame, "Drop rate", "GameFontNormalSmall")
    rateLabel:SetPoint("BOTTOMRIGHT", lootPanel, "TOPRIGHT", -74, 8)
    local countLabel = CreateLabel(frame, "Count", "GameFontNormalSmall")
    countLabel:SetPoint("BOTTOMRIGHT", lootPanel, "TOPRIGHT", -14, 8)
    local filterLabel = CreateLabel(frame, "Filter loot", "GameFontHighlightSmall")
    filterLabel:SetPoint("RIGHT", filter, "LEFT", -10, 0)
    DLMDragonSkin.Input(filter)
    DLMDragonSkin.Input(search)
    ApplyCurrentSkin()
    RefreshDisplay()
end

local function OpenUI()
	CreateUI()
	DLM.frame:Show()
	RequestConfig()
end

local pageDriver = CreateFrame("Frame")
pageDriver:SetScript("OnUpdate", function()
    local queued = DLM.pageQueue
    for id, pending in pairs(DLM.pending) do
        if pending.sentAt and GetTime() - pending.sentAt > 15 then
            DLM.pending[id] = nil
            SetStatus("Loot request timed out. Click the creature again or repeat the search.")
        end
    end
    if not queued or GetTime() < queued.due then return end
    DLM.pageQueue = nil
    local pending = queued.pending
    pending.sentAt = GetTime()
    DLM.requestId = DLM.requestId + 1
    DLM.pending[DLM.requestId] = pending
    SendRequestPayload(DLM.requestId, pending.command, pending.refresh.args[1], pending.page + 1)
end)

local function CreatureEntry(unit)
    if UnitIsPlayer(unit) then return nil end
    local guid = UnitGUID(unit)
    -- Wrath GUID: 0xF130 + six hexadecimal entry digits + six spawn digits.
    if not guid or (guid:sub(1, 6) ~= "0xF130" and guid:sub(1, 6) ~= "0xF150") then return nil end
    local entry = tonumber(guid:sub(7, 12), 16)
    return entry and entry > 0 and entry or nil
end

local function OpenCreature(entry)
    if not entry then return end
    local now = GetTime()
    if DLM.lastClick and now - DLM.lastClick < 0.65 then return end
    DLM.lastClick = now
    DLM_OpenCreaturePopup(entry)
end
DLM.OpenUnit = function(unit)
    local entry = CreatureEntry(unit)
    if entry then OpenCreature(entry) else Print("Select a creature to browse its loot.") end
end

local function InstallCreatureClicks()
    local pressed
    WorldFrame:HookScript("OnMouseDown", function(_, button)
        pressed = nil
        if button == "LeftButton" and IsControlKeyDown() then
            local x, y = GetCursorPosition()
            pressed = {entry = CreatureEntry("mouseover"), x = x, y = y}
        end
    end)
    WorldFrame:HookScript("OnMouseUp", function(_, button)
        local click = pressed
        pressed = nil
        if button ~= "LeftButton" or not IsControlKeyDown() or not click then return end
        local x, y = GetCursorPosition()
        if math.abs(x - click.x) + math.abs(y - click.y) < 10 then OpenCreature(click.entry) end
    end)
    for _, frame in ipairs({TargetFrame, FocusFrame}) do
        frame:HookScript("OnMouseUp", function(self, button)
            if button == "LeftButton" and IsControlKeyDown() then
                OpenCreature(CreatureEntry(self.unit or (self == TargetFrame and "target" or "focus")))
            end
        end)
    end
    GameTooltip:HookScript("OnTooltipSetUnit", function(self)
        local _, unit = self:GetUnit()
        if unit and CreatureEntry(unit) then self:AddLine("Ctrl-left-click: view creature loot", 0.3, 0.85, 1) end
    end)
end

local function ToggleUI()
	if DLM.frame and DLM.frame:IsShown() then
		DLM.frame:Hide()
	else
		OpenUI()
	end
end

local function Atan2(y, x)
	if math.atan2 then
		return math.atan2(y, x)
	end

	if x > 0 then
		return math.atan(y / x)
	elseif x < 0 and y >= 0 then
		return math.atan(y / x) + math.pi
	elseif x < 0 and y < 0 then
		return math.atan(y / x) - math.pi
	elseif x == 0 and y > 0 then
		return math.pi / 2
	elseif x == 0 and y < 0 then
		return -math.pi / 2
	end

	return 0
end

local function UpdateMinimapButtonPosition()
	if not DLM.minimapButton or not Minimap then
		return
	end

	EnsureDB()

	local angle = math.rad(tonumber(AtlasLoot_DynamicMobLootDB.minimap.angle) or 225)
	local radius = 80
	DLM.minimapButton:ClearAllPoints()
	DLM.minimapButton:SetPoint("CENTER", Minimap, "CENTER", math.cos(angle) * radius, math.sin(angle) * radius)
end

local function DragMinimapButton()
	if not DLM.minimapButton or not Minimap then
		return
	end

	local centerX, centerY = Minimap:GetCenter()
	local cursorX, cursorY = GetCursorPosition()
	local scale = Minimap:GetEffectiveScale()

	cursorX = cursorX / scale
	cursorY = cursorY / scale

	AtlasLoot_DynamicMobLootDB.minimap.angle = math.deg(Atan2(cursorY - centerY, cursorX - centerX))
	UpdateMinimapButtonPosition()
end

local function SetMinimapButtonVisible()
	if not DLM.minimapButton then
		return
	end

	EnsureDB()

	if AtlasLoot_DynamicMobLootDB.minimap.hide then
		DLM.minimapButton:Hide()
	else
		DLM.minimapButton:Show()
	end
end

local function CreateMinimapButton()
	if DLM.minimapButton or not Minimap then
		SetMinimapButtonVisible()
		return
	end

	EnsureDB()

	local button = CreateFrame("Button", "AtlasLoot_DynamicMobLootMinimapButton", Minimap)
	DLM.minimapButton = button
	button:SetSize(32, 32)
	button:SetFrameStrata("MEDIUM")
	button:SetMovable(true)
	button:EnableMouse(true)
	button:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	button:RegisterForDrag("LeftButton")
	button:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")

	button.icon = button:CreateTexture(nil, "BACKGROUND")
	button.icon:SetSize(20, 20)
	button.icon:SetPoint("CENTER", button, "CENTER", 0, 1)
	button.icon:SetTexture("Interface\\Icons\\INV_Misc_Map_01")

	button.border = button:CreateTexture(nil, "OVERLAY")
	button.border:SetSize(54, 54)
	button.border:SetPoint("TOPLEFT", button, "TOPLEFT", 0, 0)
	button.border:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")

	button:SetScript("OnClick", function(_, mouseButton)
		if mouseButton == "LeftButton" then
			ToggleUI()
		elseif mouseButton == "RightButton" then
			RequestConfig()
			Print("Loot data revision refreshed.")
		end
	end)

	button:SetScript("OnDragStart", function(self)
		self:SetScript("OnUpdate", DragMinimapButton)
	end)

	button:SetScript("OnDragStop", function(self)
		self:SetScript("OnUpdate", nil)
		UpdateMinimapButtonPosition()
	end)

	button:SetScript("OnEnter", function(self)
		GameTooltip:SetOwner(self, "ANCHOR_LEFT")
		GameTooltip:AddLine("Dynamic Mob Loot", 0.2, 0.8, 1.0)
		GameTooltip:AddLine("Left-click to open or close.", 1.0, 1.0, 1.0)
		GameTooltip:AddLine("Right-click to refresh server config.", 1.0, 1.0, 1.0)
		GameTooltip:AddLine("Drag to move.", 0.75, 0.75, 0.75)
		GameTooltip:Show()
	end)

	button:SetScript("OnLeave", function()
		GameTooltip:Hide()
	end)

	UpdateMinimapButtonPosition()
	SetMinimapButtonVisible()
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("PLAYER_LOGIN")
eventFrame:RegisterEvent("CHAT_MSG_ADDON")
eventFrame:RegisterEvent("GET_ITEM_INFO_RECEIVED")
eventFrame:SetScript("OnEvent", function(self, event, ...)
	if event == "PLAYER_LOGIN" then
		EnsureDB()
		if RegisterAddonMessagePrefix then
			RegisterAddonMessagePrefix(PREFIX)
		end
		CreateMinimapButton()
		InstallCreatureClicks()
		RequestConfig()
		if AtlasLoot then
			Print("AtlasLoot detected. Dynamic Mob Loot is available with /dloot.")
		end
	elseif event == "CHAT_MSG_ADDON" then
		local prefix, message, channel, sender = ...
		if prefix == PREFIX and message and channel == "WHISPER" and sender == UnitName("player") then
			HandleAddonMessage(message)
		end
	elseif event == "GET_ITEM_INFO_RECEIVED" then
		local itemId = tonumber((...))
		if itemId then
			DLM.itemInfoPending[itemId] = nil
		end
		DisplayLootRows()
	end
end)

SLASH_ATLASLOOTDYNAMICMOBLOOT1 = "/dloot"
SlashCmdList.ATLASLOOTDYNAMICMOBLOOT = function(msg)
	msg = tostring(msg or "")
	local command, rest = msg:match("^(%S+)%s*(.*)$")
	command = command and string.lower(command) or ""
	rest = rest or ""

	if command == "" then
		OpenUI()
	elseif command == "mob" then
		OpenUI()
		if tonumber(rest) then
			RequestMob(rest, 1)
		else
			RequestCreatureName(rest)
		end
	elseif command == "mobname" or command == "creature" or command == "npc" then
		OpenUI()
		RequestCreatureName(rest)
	elseif command == "item" then
		OpenUI()
		RequestItem(rest, 1)
	elseif command == "ref" or command == "reference" then
		OpenUI()
		RequestReference(rest, 1)
	elseif command == "map" or command == "bosses" then
		OpenUI()
		RequestMap(rest)
	elseif command == "maps" or command == "browse" then
		OpenUI()
		RequestMapBrowse()
	elseif command == "add" then
		RequestAddItem(rest, 1)
	elseif command == "search" then
		OpenUI()
		RequestSearch(rest)
	elseif command == "clearcache" then
		ClearCache()
	elseif command == "skin" or command == "style" then
		if rest == "" then
			Print("Current skin: " .. CurrentSkin().label .. ". Available: " .. SkinListText() .. ". Use /dloot skin next to cycle.")
		elseif string.lower(rest) == "next" then
			CycleSkin()
		else
			SetSkin(rest)
		end
	elseif command == "gmadd" or command == "addbuttons" then
		local value = string.lower(rest or "")
		EnsureDB()
		if value == "on" or value == "1" or value == "true" or value == "show" then
			AtlasLoot_DynamicMobLootDB.showGMAddButtons = true
			UpdateGMAddToggleButton()
			DisplayLootRows()
			Print("GM Add buttons shown.")
		elseif value == "off" or value == "0" or value == "false" or value == "hide" then
			AtlasLoot_DynamicMobLootDB.showGMAddButtons = false
			UpdateGMAddToggleButton()
			DisplayLootRows()
			Print("GM Add buttons hidden.")
		else
			ToggleGMAddButtons()
		end
	elseif command == "minimap" then
		EnsureDB()
		AtlasLoot_DynamicMobLootDB.minimap.hide = not AtlasLoot_DynamicMobLootDB.minimap.hide
		CreateMinimapButton()
		SetMinimapButtonVisible()
		Print("Minimap button " .. (AtlasLoot_DynamicMobLootDB.minimap.hide and "hidden. Use /dloot minimap to show it again." or "shown."))
	else
		Print("/dloot, /dloot maps, /dloot mob <entry or name>, /dloot map <name or id>, /dloot ref <id>, /dloot item <itemId>, /dloot add <itemId>, /dloot search <name>, /dloot skin <name>, /dloot gmadd on|off, /dloot clearcache, /dloot minimap")
	end
end

function AtlasLoot_DynamicMobLoot_Open()
	OpenUI()
end
