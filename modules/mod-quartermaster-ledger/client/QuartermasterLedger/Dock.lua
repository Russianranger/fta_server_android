local PAPERDOLL_LAUNCHER_DOCK_VERSION = 20260518
local function EnsurePaperDollLauncherDock()
	local dock = _G.PaperDollLauncherDock
	if type(dock) ~= "table" then
		dock = {}
		_G.PaperDollLauncherDock = dock
	end

	dock.entries = dock.entries or {}

	local hasRequiredAPI = dock.Register and dock.Unregister and dock.Layout
	if (tonumber(dock.version) or 0) >= PAPERDOLL_LAUNCHER_DOCK_VERSION and hasRequiredAPI then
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

QuartermasterLedgerDock = EnsurePaperDollLauncherDock
