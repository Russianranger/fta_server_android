local ADDON_NAME = ...
local PREFIX = "ATMR1"

if not ADDON_NAME or ADDON_NAME == "" then
	ADDON_NAME = "AuraTimers"
end

AuraTimersDB = AuraTimersDB or {}

local DEFAULTS = {
	x = 0,
	y = 210,
	width = 360,
	height = 24,
	scale = 1,
	locked = false,
	maxBars = 4,
	spacing = 6,
	useServerManifest = true,
	useLocalFallback = true,
}

local LOCAL_DEFINITIONS = {
	{
		id = "local-stratholme-baron",
		spellIds = { 27861 },
		mapIds = { 329 },
		label = "Time until sacrifice: {time}",
		color = { 0.85, 0.12, 0.12 },
		priority = 100,
		showIcon = true,
		minDuration = 1,
		maxDuration = 0,
	},
	{
		id = "local-shattered-halls-execution",
		spellIds = { 39288, 39289, 39290 },
		mapIds = { 540 },
		label = "Time until execution: {time}",
		color = { 0.95, 0.55, 0.10 },
		priority = 90,
		showIcon = true,
		minDuration = 1,
		maxDuration = 0,
	},
}

local AT = {
	frame = nil,
	bars = {},
	active = {},
	testTimer = nil,
	serverSynced = false,
	serverDefinitions = {},
	serverSerial = nil,
	currentManifest = nil,
}

local function ApplyDefaults()
	for key, value in pairs(DEFAULTS) do
		if AuraTimersDB[key] == nil then
			AuraTimersDB[key] = value
		end
	end
end

local function Print(message)
	DEFAULT_CHAT_FRAME:AddMessage("|cff33ccffAuraTimers:|r " .. tostring(message))
end

local function SplitPipe(message)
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

local function SplitNumbers(text)
	local values = {}

	if not text or text == "" or text == "*" then
		return values
	end

	for token in string.gmatch(text, "[^,]+") do
		local value = tonumber(token)
		if value then
			table.insert(values, value)
		end
	end

	return values
end

local function ParseColor(text)
	local fallback = { 0.20, 0.60, 1.00 }
	if not text or text == "" then
		return fallback
	end

	local values = {}
	for token in string.gmatch(text, "[^,]+") do
		local value = tonumber(token)
		if value then
			if value > 1 then
				value = value / 255
			end
			if value < 0 then
				value = 0
			elseif value > 1 then
				value = 1
			end
			table.insert(values, value)
		end
	end

	if #values < 3 then
		return fallback
	end

	return { values[1], values[2], values[3] }
end

local function CopyDefinition(def)
	local copy = {}
	for key, value in pairs(def) do
		if type(value) == "table" then
			copy[key] = {}
			for i, child in ipairs(value) do
				copy[key][i] = child
			end
		else
			copy[key] = value
		end
	end
	return copy
end

local function GetInstanceMapId()
	if GetInstanceInfo then
		local _, _, _, _, _, _, _, mapId = GetInstanceInfo()
		return tonumber(mapId) or 0
	end

	return 0
end

local function MatchesCurrentMap(def)
	if not def.mapIds or #def.mapIds == 0 then
		return true
	end

	local mapId = GetInstanceMapId()
	if mapId == 0 then
		return true
	end

	for _, id in ipairs(def.mapIds) do
		if id == mapId then
			return true
		end
	end

	return false
end

local function GetDefinitions()
	if AuraTimersDB.useServerManifest and AT.serverSynced then
		return AT.serverDefinitions
	end

	if AuraTimersDB.useLocalFallback then
		return LOCAL_DEFINITIONS
	end

	return {}
end

local function BuildSpellLookup()
	local lookup = {}

	for _, def in ipairs(GetDefinitions()) do
		if MatchesCurrentMap(def) and def.spellIds then
			for _, spellId in ipairs(def.spellIds) do
				lookup[spellId] = def
			end
		end
	end

	return lookup
end

local function FormatTime(seconds)
	seconds = math.max(0, seconds or 0)

	if seconds >= 3600 then
		local hours = math.floor(seconds / 3600)
		local minutes = math.floor((seconds % 3600) / 60)
		local secs = math.floor(seconds % 60)
		return string.format("%d:%02d:%02d", hours, minutes, secs)
	elseif seconds >= 60 then
		local minutes = math.floor(seconds / 60)
		local secs = math.floor(seconds % 60)
		return string.format("%d:%02d", minutes, secs)
	elseif seconds > 10 then
		return tostring(math.ceil(seconds))
	else
		return string.format("%.1f", seconds)
	end
end

local function FormatLabel(def, timeText)
	local label = def.label or "Aura timer: {time}"
	local replaced = false

	label = string.gsub(label, "{time}", function()
		replaced = true
		return timeText
	end)

	label = string.gsub(label, "%[timer%]", function()
		replaced = true
		return timeText
	end)

	if not replaced then
		label = label .. " " .. timeText
	end

	return label
end

local function SetObjectSize(object, width, height)
	if object.SetSize then
		object:SetSize(width, height)
	else
		object:SetWidth(width)
		object:SetHeight(height)
	end
end

local function EnsureBar(index)
	if AT.bars[index] then
		return AT.bars[index]
	end

	local bar = CreateFrame("StatusBar", nil, AT.frame)
	bar:SetStatusBarTexture("Interface\\TargetingFrame\\UI-StatusBar")
	bar:SetMinMaxValues(0, 1)
	bar:SetValue(0)

	bar.bg = bar:CreateTexture(nil, "BACKGROUND")
	bar.bg:SetAllPoints(bar)
	bar.bg:SetTexture("Interface\\Buttons\\WHITE8X8")
	bar.bg:SetVertexColor(0, 0, 0, 0.65)

	bar.icon = bar:CreateTexture(nil, "ARTWORK")
	bar.icon:SetPoint("RIGHT", bar, "LEFT", -5, 0)
	SetObjectSize(bar.icon, AuraTimersDB.height, AuraTimersDB.height)

	bar.text = bar:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	bar.text:SetPoint("LEFT", bar, "LEFT", 8, 0)
	bar.text:SetPoint("RIGHT", bar, "RIGHT", -8, 0)
	bar.text:SetJustifyH("CENTER")
	bar.text:SetTextColor(1, 1, 1)

	AT.bars[index] = bar
	return bar
end

local function LayoutBars()
	if not AT.frame then
		return
	end

	local width = AuraTimersDB.width
	local height = AuraTimersDB.height
	local spacing = AuraTimersDB.spacing

	SetObjectSize(AT.frame, width, (height + spacing) * AuraTimersDB.maxBars)

	for i = 1, AuraTimersDB.maxBars do
		local bar = EnsureBar(i)
		bar:ClearAllPoints()
		bar:SetPoint("TOP", AT.frame, "TOP", 0, -((i - 1) * (height + spacing)))
		SetObjectSize(bar, width, height)
		SetObjectSize(bar.icon, height, height)
	end
end

local function SavePosition()
	if not AT.frame then
		return
	end

	local point, _, _, x, y = AT.frame:GetPoint()
	AuraTimersDB.point = point or "CENTER"
	AuraTimersDB.x = x or 0
	AuraTimersDB.y = y or 210
end

local function RestorePosition()
	AT.frame:ClearAllPoints()
	AT.frame:SetPoint(AuraTimersDB.point or "CENTER", UIParent, AuraTimersDB.point or "CENTER", AuraTimersDB.x or 0, AuraTimersDB.y or 210)
end

local function EnsureFrame()
	if AT.frame then
		return AT.frame
	end

	ApplyDefaults()

	local frame = CreateFrame("Frame", "AuraTimersFrame", UIParent)
	frame:SetMovable(true)
	frame:EnableMouse(true)
	frame:RegisterForDrag("LeftButton")
	frame:SetClampedToScreen(true)
	frame:SetScale(AuraTimersDB.scale or 1)
	frame:Hide()

	frame:SetScript("OnDragStart", function(self)
		if not AuraTimersDB.locked then
			self:StartMoving()
		end
	end)

	frame:SetScript("OnDragStop", function(self)
		self:StopMovingOrSizing()
		SavePosition()
	end)

	frame:SetScript("OnUpdate", function(_, elapsed)
		AT.elapsed = (AT.elapsed or 0) + elapsed
		if AT.elapsed < 0.05 then
			return
		end
		AT.elapsed = 0

		local now = GetTime()
		local shown = 0

		for _, timer in ipairs(AT.active) do
			local remaining = timer.expirationTime - now
			if remaining > 0 then
				shown = shown + 1
				if shown > AuraTimersDB.maxBars then
					break
				end

				local bar = EnsureBar(shown)
				local color = timer.definition.color or { 0.20, 0.60, 1.00 }
				local duration = math.max(timer.duration or remaining, remaining, 1)
				local timeText = FormatTime(remaining)

				bar:SetMinMaxValues(0, duration)
				bar:SetValue(remaining)
				bar:SetStatusBarColor(color[1], color[2], color[3])
				bar.text:SetText(FormatLabel(timer.definition, timeText))

				if timer.definition.showIcon and timer.icon then
					bar.icon:SetTexture(timer.icon)
					bar.icon:Show()
				else
					bar.icon:Hide()
				end

				bar:Show()
			end
		end

		for i = shown + 1, AuraTimersDB.maxBars do
			if AT.bars[i] then
				AT.bars[i]:Hide()
			end
		end

		if shown == 0 then
			AT.frame:Hide()
		end
	end)

	AT.frame = frame
	RestorePosition()
	LayoutBars()
	return frame
end

local function AddActiveTimer(def, auraName, icon, duration, expirationTime, spellId)
	duration = tonumber(duration) or 0
	expirationTime = tonumber(expirationTime) or 0

	if duration <= 0 or expirationTime <= 0 then
		return
	end

	if def.minDuration and def.minDuration > 0 and duration < def.minDuration then
		return
	end

	if def.maxDuration and def.maxDuration > 0 and duration > def.maxDuration then
		return
	end

	table.insert(AT.active, {
		definition = def,
		auraName = auraName,
		icon = icon,
		duration = duration,
		expirationTime = expirationTime,
		spellId = spellId,
	})
end

local function ScanFilter(filter, lookup)
	for i = 1, 40 do
		local name, _, icon, _, _, duration, expirationTime, _, _, _, spellId = UnitAura("player", i, filter)
		if not name then
			break
		end

		local def = lookup[spellId]
		if def then
			AddActiveTimer(def, name, icon, duration, expirationTime, spellId)
		end
	end
end

local function RefreshAuras()
	EnsureFrame()
	AT.active = {}

	local lookup = BuildSpellLookup()
	ScanFilter("HELPFUL", lookup)
	ScanFilter("HARMFUL", lookup)

	if AT.testTimer and AT.testTimer.expirationTime > GetTime() then
		table.insert(AT.active, AT.testTimer)
	elseif AT.testTimer then
		AT.testTimer = nil
	end

	table.sort(AT.active, function(left, right)
		local leftPriority = left.definition.priority or 0
		local rightPriority = right.definition.priority or 0
		if leftPriority ~= rightPriority then
			return leftPriority > rightPriority
		end
		return left.expirationTime < right.expirationTime
	end)

	if #AT.active > 0 then
		AT.frame:Show()
	else
		AT.frame:Hide()
	end
end

local function SendRequest()
	local playerName = UnitName("player")
	if playerName then
		SendAddonMessage(PREFIX, "REQ", "WHISPER", playerName)
	end
end

local function HandleWatch(parts)
	local def = {
		id = "server-" .. tostring(parts[2] or ""),
		spellIds = SplitNumbers(parts[3]),
		mapIds = SplitNumbers(parts[4]),
		priority = tonumber(parts[5]) or 0,
		showIcon = tostring(parts[6] or "1") ~= "0",
		minDuration = tonumber(parts[7]) or 1,
		maxDuration = tonumber(parts[8]) or 0,
		color = ParseColor(parts[9]),
		label = parts[10] or "Aura timer: {time}",
	}

	if #def.spellIds > 0 then
		table.insert(AT.currentManifest, def)
	end
end

local function HandleAddonMessage(message)
	local parts = SplitPipe(message)
	local opcode = parts[1]

	if opcode == "RESET" then
		AT.serverSerial = parts[2]
		AT.currentManifest = {}
		AT.serverSynced = false
	elseif opcode == "WATCH" and AT.currentManifest then
		HandleWatch(parts)
	elseif opcode == "DONE" and AT.currentManifest then
		AT.serverDefinitions = AT.currentManifest
		AT.currentManifest = nil
		AT.serverSynced = true
		RefreshAuras()
	end
end

local function ResetPosition()
	AuraTimersDB.point = "CENTER"
	AuraTimersDB.x = 0
	AuraTimersDB.y = 210
	if AT.frame then
		RestorePosition()
	end
end

local function StartTestTimer()
	EnsureFrame()
	AT.testTimer = {
		definition = {
			label = "Time until sacrifice: {time}",
			color = { 0.85, 0.12, 0.12 },
			priority = 999,
			showIcon = true,
		},
		icon = "Interface\\Icons\\Spell_Shadow_SacrificialShield",
		duration = 45,
		expirationTime = GetTime() + 45,
		spellId = 0,
	}
	RefreshAuras()
end

SLASH_AURATIMERS1 = "/auratimers"
SLASH_AURATIMERS2 = "/atimers"
SlashCmdList.AURATIMERS = function(input)
	input = string.lower(input or "")

	if input == "lock" then
		AuraTimersDB.locked = true
		Print("Frame locked.")
	elseif input == "unlock" then
		AuraTimersDB.locked = false
		Print("Frame unlocked. Drag the timer area with the left mouse button.")
	elseif input == "reset" then
		ResetPosition()
		Print("Position reset.")
	elseif input == "request" or input == "refresh" then
		SendRequest()
		Print("Requested timer manifest from the server.")
	elseif input == "test" then
		StartTestTimer()
	elseif input == "fallback on" then
		AuraTimersDB.useLocalFallback = true
		RefreshAuras()
		Print("Local fallback timers enabled.")
	elseif input == "fallback off" then
		AuraTimersDB.useLocalFallback = false
		RefreshAuras()
		Print("Local fallback timers disabled.")
	else
		Print("/auratimers lock, unlock, reset, request, test, fallback on, fallback off")
	end
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("PLAYER_LOGIN")
eventFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
eventFrame:RegisterEvent("UNIT_AURA")
eventFrame:RegisterEvent("CHAT_MSG_ADDON")
eventFrame:SetScript("OnEvent", function(_, event, ...)
	if event == "PLAYER_LOGIN" then
		ApplyDefaults()
		if RegisterAddonMessagePrefix then
			RegisterAddonMessagePrefix(PREFIX)
		end
		EnsureFrame()
		SendRequest()
		RefreshAuras()
		return
	end

	if event == "PLAYER_ENTERING_WORLD" then
		SendRequest()
		RefreshAuras()
		return
	end

	if event == "UNIT_AURA" then
		local unit = ...
		if unit == "player" then
			RefreshAuras()
		end
		return
	end

	local prefix, message = ...
	if prefix == PREFIX and type(message) == "string" then
		HandleAddonMessage(message)
	end
end)
