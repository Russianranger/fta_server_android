local ADDON_NAME = ...
local PREFIX = "DinkleTW"

if not ADDON_NAME or ADDON_NAME == "" then
	ADDON_NAME = "Timewalking"
end

TimewalkingDB = TimewalkingDB or {}

local TW = {
	requestId = 0,
	state = nil,
	frame = nil,
	finderButton = nil,
	titanButton = nil,
	pendingStart = nil,
}

local TITAN_TIMEWALKING_ID = "Timewalking"
local ShowSelector
local ToggleSelector

-- Tweak these values to move or resize the selector without digging through the frame code.
-- X moves right when positive. Y moves up when positive and down when negative.
local UI_LAYOUT = {
	-- 0.75 makes the whole selector 25% smaller while keeping all child art,
	-- text, buttons, and click areas proportional.
	scale = 0.75,

	-- Button attached to the Dungeon Finder window.
	finderButtonSize = 32,
	finderButtonX = 36,
	finderButtonY = -404,

	frameWidth = 760,
	frameHeight = 500,

	titleWidth = 620,
	titleHeight = 100,
	titleX = 0,
	titleY = 27,
	titleTextX = 0,
	titleTextY = -18,

	closeSize = 34,
	closeX = -26,
	closeY = -42,

	labelX = 104,
	valueX = 220,
	statusY = -152,
	destinationY = -190,
	bracketY = -232,
	groupLabelX = 400,
	groupValueX = 470,

	detailX = 104,
	detailY = -282,
	detailRight = -104,
	detailHeight = 74,

	buttonWidth = 220,
	buttonHeight = 42,
	refreshButtonX = 122,
	refreshButtonY = 54,
	startButtonX = -122,
	startButtonY = 54,

	titleFontSize = 48,
	labelFontSize = 18,
	valueFontSize = 18,
	destinationFontSize = 18,
	detailFontSize = 18,
	buttonFontSize = 18,
}

local function Print(message)
	DEFAULT_CHAT_FRAME:AddMessage("|cff33ccffTimewalking:|r " .. tostring(message))
end

local function SetObjectSize(object, width, height)
	if object.SetSize then
		object:SetSize(width, height)
	else
		object:SetWidth(width)
		object:SetHeight(height)
	end
end

local function ApplyFont(fontString, size, flags)
	if not fontString or not size then
		return
	end

	local fontPath, _, currentFlags = fontString:GetFont()
	fontString:SetFont(fontPath or STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF", size, flags or currentFlags)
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

local function SendRequest(command, extra)
	TW.requestId = TW.requestId + 1

	local playerName = UnitName("player")
	if not playerName then
		Print("Cannot send request until your character is loaded.")
		return nil
	end

	local payload = command .. "|" .. TW.requestId
	if extra ~= nil then
		payload = payload .. "|" .. tostring(extra)
	end

	SendAddonMessage(PREFIX, payload, "WHISPER", playerName)
	return TW.requestId
end

local function SetButtonEnabled(button, enabled)
	if not button then
		return
	end

	if button.SetEnabled then
		button:SetEnabled(enabled)
		return
	end

	if enabled then
		button:Enable()
		button:SetAlpha(1)
	else
		button:Disable()
		button:SetAlpha(0.55)
	end
end

local function FormatMemberCount(count)
	count = tonumber(count) or 0
	if count == 1 then
		return "1 active member"
	end

	return tostring(count) .. " active members"
end

local function GetStateDestinationText()
	local state = TW.state
	if not state then
		return "Waiting"
	end

	if not state.enabled then
		return "Disabled"
	end

	if state.mapName and state.mapName ~= "" then
		return state.mapName
	end

	return "-"
end

local function GetStateStatusText()
	local state = TW.state
	if not state then
		return "Waiting for server"
	end

	if not state.enabled then
		return "Disabled"
	end

	if state.eligible then
		return "Ready"
	end

	return "Unavailable"
end

local function GetStateBracketText()
	local state = TW.state
	if state and state.enabled and state.targetLevel and state.targetLevel > 0 then
		return "Level " .. state.targetLevel
	end

	return "-"
end

local function GetStateGroupText()
	local state = TW.state
	if state and state.enabled then
		return FormatMemberCount(state.memberCount)
	end

	return "-"
end

local function IsSelfSender(sender)
	local playerName = UnitName("player")
	if not sender or not playerName then
		return true
	end

	if sender == playerName then
		return true
	end

	local shortName = string.match(sender, "^([^-]+)")
	return shortName == playerName
end

local function EnableStartFromState()
	if TW.frame and TW.frame:IsShown() then
		SetButtonEnabled(TW.frame.startButton, TW.state and TW.state.eligible)
	end
end

StaticPopupDialogs.TIMEWALKING_START_RUN = {
	text = "Start Timewalking: %s?\n\nThis will teleport %s to the instance.",
	button1 = ACCEPT,
	button2 = CANCEL,
	OnAccept = function(_, data)
		if data and data.mapId then
			SendRequest("START", data.mapId)
		end
	end,
	OnCancel = function()
		TW.pendingStart = nil
		EnableStartFromState()
	end,
	timeout = 0,
	whileDead = 1,
	hideOnEscape = 1,
}

local function RequestStartRun()
	TW.pendingStart = nil

	if TW.frame and TW.frame:IsShown() then
		SetButtonEnabled(TW.frame.startButton, false)
		TW.frame.detailText:SetText("Checking Timewalking destination and group...")
	end

	SendRequest("PREPARE")
end

local function UpdateFrame()
	if not TW.frame then
		return
	end

	local frame = TW.frame
	local state = TW.state

	if not state then
		frame.statusValue:SetText("Waiting for server")
		frame.destinationValue:SetText("-")
		frame.bracketValue:SetText("-")
		frame.groupValue:SetText("-")
		frame.detailText:SetText("Open the selector again or refresh if this does not update.")
		SetButtonEnabled(frame.startButton, false)
		return
	end

	if not state.enabled then
		frame.statusValue:SetText("Disabled")
		frame.destinationValue:SetText("-")
		frame.bracketValue:SetText("-")
		frame.groupValue:SetText("-")
		frame.detailText:SetText(state.error ~= "" and state.error or "Timewalking is currently disabled.")
		SetButtonEnabled(frame.startButton, false)
		return
	end

	frame.destinationValue:SetText(state.mapName ~= "" and state.mapName or "-")
	frame.bracketValue:SetText(state.targetLevel > 0 and ("Level " .. state.targetLevel) or "-")
	frame.groupValue:SetText(FormatMemberCount(state.memberCount))

	if state.eligible then
		frame.statusValue:SetText("Ready")
		frame.detailText:SetText("Today's destination is ready.")
		SetButtonEnabled(frame.startButton, true)
	else
		frame.statusValue:SetText("Unavailable")
		frame.detailText:SetText(state.error ~= "" and state.error or "No Timewalking destination is available.")
		SetButtonEnabled(frame.startButton, false)
	end
end

local function CreateLabel(parent, label, x, y)
	local text = parent:CreateFontString(nil, "ARTWORK", "GameFontNormal")
	text:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y)
	text:SetText(label)
	ApplyFont(text, UI_LAYOUT.labelFontSize)
	text:SetShadowColor(0, 0, 0, 0.9)
	text:SetShadowOffset(1, -1)
	return text
end

local function CreateValue(parent, x, y, width, template, fontSize)
	local text = parent:CreateFontString(nil, "ARTWORK", template or "GameFontHighlight")
	text:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y)
	text:SetWidth(width or 420)
	text:SetHeight(20)
	text:SetJustifyH("LEFT")
	ApplyFont(text, fontSize or UI_LAYOUT.valueFontSize)
	text:SetShadowColor(0, 0, 0, 0.9)
	text:SetShadowOffset(1, -1)
	return text
end

local fallbackUI
local warnedMissingArt

local function CreateFallbackUI()
	if fallbackUI then
		return fallbackUI
	end

	fallbackUI = {}

	function fallbackUI:CreateBackgroundFrame(parent, width, height)
		parent:SetBackdrop({
			bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background",
			edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border",
			tile = true,
			tileSize = 32,
			edgeSize = 32,
			insets = { left = 11, right = 12, top = 12, bottom = 11 },
		})
		local texture = parent:CreateTexture(nil, "BACKGROUND")
		texture:SetTexture(0, 0, 0, 0)
		SetObjectSize(texture, width or 760, height or 500)
		return texture
	end

	function fallbackUI:CreateTitleBar(parent, width, height)
		local frame = CreateFrame("Frame", nil, parent)
		SetObjectSize(frame, width or 620, height or 100)
		frame.text = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
		frame.text:SetPoint("CENTER", frame, "CENTER", 0, 0)
		ApplyFont(frame.text, UI_LAYOUT.titleFontSize)
		frame.text:SetTextColor(1, 0.82, 0.36)
		frame.text:SetShadowColor(0, 0, 0, 0.95)
		frame.text:SetShadowOffset(1, -1)
		return frame
	end

	function fallbackUI:CreateTimewalkingCloseButton(parent, size)
		local button = CreateFrame("Button", nil, parent, "UIPanelCloseButton")
		SetObjectSize(button, size or 32, size or 32)
		return button
	end

	function fallbackUI:CreateTimewalkingButton(parent, width, height)
		local button = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
		SetObjectSize(button, width or 156, height or 32)
		button.SetEnabled = function(self, enabled)
			if enabled then
				self:Enable()
				self:SetAlpha(1)
			else
				self:Disable()
				self:SetAlpha(0.55)
			end
		end
		return button
	end

	return fallbackUI
end

local function GetUI()
	if TimewalkingUI and TimewalkingUI.CreateBackgroundFrame and TimewalkingUI.CreateTitleBar and TimewalkingUI.CreateTimewalkingButton and TimewalkingUI.CreateTimewalkingCloseButton then
		return TimewalkingUI
	end

	if not warnedMissingArt then
		warnedMissingArt = true
		Print("TimewalkingArt.lua did not load. Check Timewalking.toc and copy the Media\\Timewalking folder with the addon.")
	end

	return CreateFallbackUI()
end

local function EnsureFrame()
	if TW.frame then
		return TW.frame
	end

	local UI = GetUI()

	local frameWidth = UI_LAYOUT.frameWidth
	local frameHeight = UI_LAYOUT.frameHeight
	local frame = CreateFrame("Frame", "TimewalkingSelectorFrame", UIParent)
	frame:SetWidth(frameWidth)
	frame:SetHeight(frameHeight)
	frame:SetScale(UI_LAYOUT.scale or 1)
	frame:SetPoint("CENTER")
	frame:SetFrameStrata("DIALOG")
	frame:SetMovable(true)
	frame:SetClampedToScreen(true)
	frame:EnableMouse(true)
	frame:RegisterForDrag("LeftButton")
	frame:SetScript("OnDragStart", function(self) self:StartMoving() end)
	frame:SetScript("OnDragStop", function(self) self:StopMovingOrSizing() end)
	frame:Hide()

	frame.background = UI:CreateBackgroundFrame(frame, frameWidth, frameHeight)
	frame.background:SetAllPoints(frame)

	frame.titleBar = UI:CreateTitleBar(frame, UI_LAYOUT.titleWidth, UI_LAYOUT.titleHeight)
	frame.titleBar:SetPoint("TOP", frame, "TOP", UI_LAYOUT.titleX, UI_LAYOUT.titleY)
	frame.titleBar.text:ClearAllPoints()
	frame.titleBar.text:SetPoint("CENTER", frame.titleBar, "CENTER", UI_LAYOUT.titleTextX, UI_LAYOUT.titleTextY)
	ApplyFont(frame.titleBar.text, UI_LAYOUT.titleFontSize)
	frame.titleBar.text:SetText("Timewalking")

	local close = UI:CreateTimewalkingCloseButton(frame, UI_LAYOUT.closeSize)
	close:SetPoint("TOPRIGHT", frame, "TOPRIGHT", UI_LAYOUT.closeX, UI_LAYOUT.closeY)
	close:SetScript("OnClick", function(self)
		self:GetParent():Hide()
	end)

	CreateLabel(frame, "Status", UI_LAYOUT.labelX, UI_LAYOUT.statusY)
	frame.statusValue = CreateValue(frame, UI_LAYOUT.valueX, UI_LAYOUT.statusY, 180, "GameFontHighlight")

	CreateLabel(frame, "Destination", UI_LAYOUT.labelX, UI_LAYOUT.destinationY)
	frame.destinationValue = CreateValue(frame, UI_LAYOUT.valueX, UI_LAYOUT.destinationY, 430, "GameFontNormalLarge", UI_LAYOUT.destinationFontSize)

	CreateLabel(frame, "Bracket", UI_LAYOUT.labelX, UI_LAYOUT.bracketY)
	frame.bracketValue = CreateValue(frame, UI_LAYOUT.valueX, UI_LAYOUT.bracketY, 160, "GameFontHighlight")

	CreateLabel(frame, "Group", UI_LAYOUT.groupLabelX, UI_LAYOUT.bracketY)
	frame.groupValue = CreateValue(frame, UI_LAYOUT.groupValueX, UI_LAYOUT.bracketY, 190, "GameFontHighlight")

	frame.detailText = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	frame.detailText:SetPoint("TOPLEFT", frame, "TOPLEFT", UI_LAYOUT.detailX, UI_LAYOUT.detailY)
	frame.detailText:SetPoint("RIGHT", frame, "RIGHT", UI_LAYOUT.detailRight, 0)
	frame.detailText:SetJustifyH("LEFT")
	frame.detailText:SetHeight(UI_LAYOUT.detailHeight)
	ApplyFont(frame.detailText, UI_LAYOUT.detailFontSize)
	frame.detailText:SetShadowColor(0, 0, 0, 0.9)
	frame.detailText:SetShadowOffset(1, -1)

	frame.refreshButton = UI:CreateTimewalkingButton(frame, UI_LAYOUT.buttonWidth, UI_LAYOUT.buttonHeight)
	frame.refreshButton:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", UI_LAYOUT.refreshButtonX, UI_LAYOUT.refreshButtonY)
	ApplyFont(frame.refreshButton.text, UI_LAYOUT.buttonFontSize)
	frame.refreshButton:SetText("Refresh")
	frame.refreshButton:SetScript("OnClick", function()
		SendRequest("STATUS")
	end)

	frame.startButton = UI:CreateTimewalkingButton(frame, UI_LAYOUT.buttonWidth, UI_LAYOUT.buttonHeight)
	frame.startButton:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", UI_LAYOUT.startButtonX, UI_LAYOUT.startButtonY)
	ApplyFont(frame.startButton.text, UI_LAYOUT.buttonFontSize)
	frame.startButton:SetText("Start Run")
	frame.startButton:SetScript("OnClick", function()
		RequestStartRun()
	end)

	TW.frame = frame
	UpdateFrame()
	return frame
end

function ShowSelector()
	local frame = EnsureFrame()
	frame:Show()
	UpdateFrame()
	SendRequest("STATUS")
end

function ToggleSelector()
	local frame = EnsureFrame()
	if frame:IsShown() then
		frame:Hide()
	else
		ShowSelector()
	end
end

local DUNGEON_FINDER_FRAME_NAMES = {
	"LFDParentFrame",
	"LFDQueueFrame",
	"LookingForDungeonFrame",
	"LFGParentFrame",
}

local function GetDungeonFinderFrame()
	for index = 1, #DUNGEON_FINDER_FRAME_NAMES do
		local frame = _G[DUNGEON_FINDER_FRAME_NAMES[index]]
		if frame then
			return frame
		end
	end

	return nil
end

local function PositionDungeonFinderButton(button, parent)
	button:ClearAllPoints()
	button:SetPoint("TOPRIGHT", parent, "TOPRIGHT", UI_LAYOUT.finderButtonX, UI_LAYOUT.finderButtonY)
	button:SetFrameLevel(parent:GetFrameLevel() + 20)
	button:Show()
end

local function EnsureDungeonFinderButton()
	local parent = GetDungeonFinderFrame()
	if not parent then
		return nil
	end

	if TW.finderButton then
		if TW.finderButton:GetParent() ~= parent then
			TW.finderButton:SetParent(parent)
		end

		PositionDungeonFinderButton(TW.finderButton, parent)
		return TW.finderButton
	end

	local size = UI_LAYOUT.finderButtonSize
	local button = CreateFrame("Button", "TimewalkingDungeonFinderButton", parent)
	button:SetWidth(size)
	button:SetHeight(size)
	button:SetNormalTexture("Interface\\Icons\\INV_Misc_PocketWatch_01")
	button:SetPushedTexture("Interface\\Buttons\\UI-Quickslot-Depress")
	button:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")

	local normal = button:GetNormalTexture()
	if normal then
		normal:SetTexCoord(0.08, 0.92, 0.08, 0.92)
		normal:SetPoint("TOPLEFT", button, "TOPLEFT", 2, -2)
		normal:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", -2, 2)
	end

	local border = button:CreateTexture(nil, "OVERLAY")
	border:SetTexture("Interface\\Buttons\\UI-ActionButton-Border")
	border:SetBlendMode("ADD")
	border:SetAlpha(0.75)
	border:SetWidth(size * 1.75)
	border:SetHeight(size * 1.75)
	border:SetPoint("CENTER", button, "CENTER", 0, 0)
	button.border = border

	button:SetScript("OnClick", function()
		ToggleSelector()
	end)

	button:SetScript("OnEnter", function(self)
		GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
		GameTooltip:AddLine("Timewalking", 1, 0.82, 0)
		GameTooltip:AddLine("Open the Timewalking selector.", 1, 1, 1)
		GameTooltip:Show()
	end)

	button:SetScript("OnLeave", function()
		GameTooltip:Hide()
	end)

	TW.finderButton = button
	PositionDungeonFinderButton(button, parent)
	return button
end

local function IsTitanAvailable()
	return TitanPanelButton_OnLoad and TitanPanelButton_OnShow and TitanPanelPluginHandle_OnUpdate and TitanPanelButton_OnClick and TitanPanelButton_OnEnter and TitanPanelButton_OnLeave
end

local function ColorTitanText(text)
	if not TitanGetVar or not TitanUtils_GetHighlightText then
		return text
	end

	if not TitanGetVar(TITAN_TIMEWALKING_ID, "ShowColoredText") then
		return TitanUtils_GetHighlightText(text)
	end

	local state = TW.state
	if state and state.enabled and state.eligible and TitanUtils_GetGreenText then
		return TitanUtils_GetGreenText(text)
	elseif state and (not state.enabled or not state.eligible) and TitanUtils_GetRedText then
		return TitanUtils_GetRedText(text)
	elseif TitanUtils_GetNormalText then
		return TitanUtils_GetNormalText(text)
	end

	return TitanUtils_GetHighlightText(text)
end

local function HighlightTitanText(text)
	if TitanUtils_GetHighlightText then
		return TitanUtils_GetHighlightText(text)
	end

	return text
end

local function UpdateTitanButton()
	if IsTitanAvailable() and TW.titanButton and TitanPlugins and TitanPlugins[TITAN_TIMEWALKING_ID] then
		TitanPanelPluginHandle_OnUpdate({ TITAN_TIMEWALKING_ID, TITAN_PANEL_UPDATE_ALL })
	end
end

function TitanPanelTimewalkingButton_GetButtonText()
	return "Destination: ", ColorTitanText(GetStateDestinationText())
end

function TitanPanelTimewalkingButton_GetTooltipText()
	local state = TW.state
	local text = "Status\t" .. HighlightTitanText(GetStateStatusText()) .. "\n" ..
		"Destination\t" .. HighlightTitanText(GetStateDestinationText()) .. "\n" ..
		"Bracket\t" .. HighlightTitanText(GetStateBracketText()) .. "\n" ..
		"Group\t" .. HighlightTitanText(GetStateGroupText())

	if state and state.error and state.error ~= "" then
		text = text .. "\n\n" .. state.error
	end

	if TitanUtils_GetGreenText then
		text = text .. "\n\n" .. TitanUtils_GetGreenText("Left-click to open Timewalking.")
		text = text .. "\n" .. TitanUtils_GetGreenText("Right-click for Titan options.")
	end

	return text
end

function TimewalkingTitan_Open()
	ToggleSelector()
end

function TimewalkingTitan_Refresh()
	SendRequest("STATUS")
end

function TitanPanelRightClickMenu_PrepareTimewalkingMenu()
	local title = "Timewalking"
	if TitanPlugins and TitanPlugins[TITAN_TIMEWALKING_ID] and TitanPlugins[TITAN_TIMEWALKING_ID].menuText then
		title = TitanPlugins[TITAN_TIMEWALKING_ID].menuText
	end

	TitanPanelRightClickMenu_AddTitle(title)
	TitanPanelRightClickMenu_AddCommand("Open Timewalking", TITAN_TIMEWALKING_ID, "TimewalkingTitan_Open")
	TitanPanelRightClickMenu_AddCommand("Refresh Destination", TITAN_TIMEWALKING_ID, "TimewalkingTitan_Refresh")
	TitanPanelRightClickMenu_AddSpacer()
	TitanPanelRightClickMenu_AddToggleIcon(TITAN_TIMEWALKING_ID)
	TitanPanelRightClickMenu_AddToggleLabelText(TITAN_TIMEWALKING_ID)
	TitanPanelRightClickMenu_AddToggleColoredText(TITAN_TIMEWALKING_ID)
	TitanPanelRightClickMenu_AddSpacer()
	TitanPanelRightClickMenu_AddCommand(TITAN_PANEL_MENU_HIDE or "Hide", TITAN_TIMEWALKING_ID, TITAN_PANEL_MENU_FUNC_HIDE)
end

local function OnTitanButtonClick(self, button)
	if button == "LeftButton" then
		ToggleSelector()
	else
		TitanPanelButton_OnClick(self, button)
	end
end

local function EnsureTitanButton()
	if TW.titanButton then
		return TW.titanButton
	end

	if not IsTitanAvailable() then
		return nil
	end

	local holder = CreateFrame("Frame", nil, UIParent)
	local button = CreateFrame("Button", "TitanPanelTimewalkingButton", holder)
	button:SetWidth(0)
	button:SetHeight(16)
	button:SetMovable(true)
	button:Hide()

	button.icon = button:CreateTexture("TitanPanelTimewalkingButtonIcon", "ARTWORK")
	button.icon:SetWidth(0)
	button.icon:SetHeight(16)
	button.icon:SetPoint("LEFT")

	button.text = button:CreateFontString("TitanPanelTimewalkingButtonText", "ARTWORK", "GameFontNormalSmall")
	button.text:SetJustifyH("LEFT")

	CreateFrame("Frame", "TitanPanelTimewalkingButtonRightClickMenu", button, "UIDropDownMenuTemplate")

	button.registry = {
		id = TITAN_TIMEWALKING_ID,
		category = "General",
		version = "1.0.0",
		menuText = "Timewalking",
		buttonTextFunction = "TitanPanelTimewalkingButton_GetButtonText",
		tooltipTitle = "Timewalking",
		tooltipTextFunction = "TitanPanelTimewalkingButton_GetTooltipText",
		icon = "Interface\\Icons\\INV_Misc_PocketWatch_01",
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

	TW.titanHolder = holder
	TW.titanButton = button
	UpdateTitanButton()
	return button
end

local function HandleState(fields)
	TW.state = {
		enabled = tonumber(fields[3]) == 1,
		eligible = tonumber(fields[4]) == 1,
		targetLevel = tonumber(fields[5]) or 0,
		mapId = tonumber(fields[6]) or 0,
		mapName = fields[7] or "",
		memberCount = tonumber(fields[8]) or 0,
		error = fields[9] or "",
	}

	UpdateFrame()
	UpdateTitanButton()
end

local function HandleStarted(fields)
	local mapName = fields[5] or "Timewalking"
	TW.pendingStart = nil
	StaticPopup_Hide("TIMEWALKING_START_RUN")
	Print("Starting " .. mapName .. ".")
	SendRequest("STATUS")
end

local function HandleReady(fields)
	local mapId = tonumber(fields[3]) or 0
	local targetLevel = tonumber(fields[4]) or 0
	local mapName = fields[5] or "Timewalking"
	local memberCount = tonumber(fields[6]) or 0

	if mapId == 0 then
		Print("The server did not provide a Timewalking destination.")
		EnableStartFromState()
		return
	end

	TW.pendingStart = {
		mapId = mapId,
		targetLevel = targetLevel,
		mapName = mapName,
		memberCount = memberCount,
	}

	StaticPopup_Show("TIMEWALKING_START_RUN", mapName, FormatMemberCount(memberCount), TW.pendingStart)
end

local function HandleError(fields)
	local message = fields[3] or "The server rejected that Timewalking request."
	TW.pendingStart = nil
	StaticPopup_Hide("TIMEWALKING_START_RUN")
	Print(message)

	if TW.frame and TW.frame:IsShown() then
		TW.frame.detailText:SetText(message)
		EnableStartFromState()
	end
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("PLAYER_LOGIN")
eventFrame:RegisterEvent("ADDON_LOADED")
eventFrame:RegisterEvent("CHAT_MSG_ADDON")
eventFrame:SetScript("OnEvent", function(_, event, ...)
	if event == "PLAYER_LOGIN" then
		if RegisterAddonMessagePrefix then
			RegisterAddonMessagePrefix(PREFIX)
		end

		EnsureDungeonFinderButton()
		EnsureTitanButton()
		SendRequest("STATUS")
		return
	end

	if event == "ADDON_LOADED" then
		EnsureDungeonFinderButton()
		EnsureTitanButton()
		return
	end

	local prefix, message, channel, sender = ...
	if prefix ~= PREFIX then
		return
	end

	if not IsSelfSender(sender) then
		return
	end

	local fields = SplitMessage(message or "")
	local kind = fields[1]

	if kind == "STATE" then
		HandleState(fields)
	elseif kind == "READY" then
		HandleReady(fields)
	elseif kind == "STARTED" then
		HandleStarted(fields)
	elseif kind == "ERR" then
		HandleError(fields)
	end
end)

SLASH_TIMEWALKING1 = "/tw"
SLASH_TIMEWALKING2 = "/timewalking"
SlashCmdList.TIMEWALKING = function(message)
	message = string.lower(message or "")
	if message == "start" then
		EnsureFrame()
		RequestStartRun()
		return
	end

	ToggleSelector()
end
