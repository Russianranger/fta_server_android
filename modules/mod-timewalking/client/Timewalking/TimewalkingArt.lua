local ADDON_NAME = ...
if not ADDON_NAME or ADDON_NAME == "" then
	ADDON_NAME = "Timewalking"
end

local MEDIA_PATH = "Interface\\AddOns\\" .. ADDON_NAME .. "\\Media\\Timewalking\\"

TW_ART = TW_ART or {}
TimewalkingUI = TimewalkingUI or {}

-- Source art is stored as 32-bit uncompressed TGA on power-of-two canvases for the 3.3.5 client.
-- UVs crop the centered art bounds so transparent power-of-two padding does not shrink the artwork.
TW_ART.BackgroundFrame = {
	texture = MEDIA_PATH .. "Background_Frame",
	width = 1023,
	height = 671,
	canvasWidth = 1024,
	canvasHeight = 1024,
	uv = { 0, 0.9990234375, 0, 0.6552734375 },
	crop = "1023x671+0+0",
}

TW_ART.ButtonNormal = {
	texture = MEDIA_PATH .. "Button_Normal",
	width = 882,
	height = 165,
	canvasWidth = 1024,
	canvasHeight = 256,
	uv = { 0.0693359375, 0.9306640625, 0.17578125, 0.8203125 },
	crop = "882x165+71+45",
}

TW_ART.ButtonHover = {
	texture = MEDIA_PATH .. "Button_Hover",
	width = 886,
	height = 166,
	canvasWidth = 1024,
	canvasHeight = 256,
	uv = { 0.0673828125, 0.9326171875, 0.17578125, 0.82421875 },
	crop = "886x166+69+45",
}

TW_ART.ButtonPressed = {
	texture = MEDIA_PATH .. "Button_Pressed",
	width = 882,
	height = 165,
	canvasWidth = 1024,
	canvasHeight = 256,
	uv = { 0.0693359375, 0.9306640625, 0.17578125, 0.8203125 },
	crop = "882x165+71+45",
}

TW_ART.TitleBar = {
	texture = MEDIA_PATH .. "Title_Bar",
	width = 1023,
	height = 166,
	canvasWidth = 1024,
	canvasHeight = 256,
	uv = { 0, 0.9990234375, 0.17578125, 0.82421875 },
	crop = "1023x166+0+45",
}

TW_ART.CloseNormal = {
	texture = MEDIA_PATH .. "Close_Normal",
	width = 355,
	height = 357,
	canvasWidth = 512,
	canvasHeight = 512,
	uv = { 0.15234375, 0.845703125, 0.150390625, 0.84765625 },
	crop = "355x357+78+77",
}

TW_ART.ClosePressed = {
	texture = MEDIA_PATH .. "Close_Pressed",
	width = 358,
	height = 356,
	canvasWidth = 512,
	canvasHeight = 512,
	uv = { 0.150390625, 0.849609375, 0.15234375, 0.84765625 },
	crop = "358x356+77+78",
}

local function SetObjectSize(object, width, height)
	if object.SetSize then
		object:SetSize(width, height)
	else
		object:SetWidth(width)
		object:SetHeight(height)
	end
end

local function SetTextureFallback(texture)
	texture:SetTexture(1, 0, 1, 1)
	texture:SetTexCoord(0, 1, 0, 1)
	texture:SetAlpha(1)
end

local function ReportMissingArt(artKey)
	if DEFAULT_CHAT_FRAME then
		DEFAULT_CHAT_FRAME:AddMessage("|cff33ccffTimewalking:|r missing art key " .. tostring(artKey))
	end
end

function TimewalkingUI:SetArt(texture, artKey)
	local art = TW_ART[artKey]
	if not texture then
		return nil
	end

	if not art then
		SetTextureFallback(texture)
		ReportMissingArt(artKey)
		return texture
	end

	texture:SetTexture(art.texture)
	if art.uv then
		texture:SetTexCoord(art.uv[1], art.uv[2], art.uv[3], art.uv[4])
	else
		texture:SetTexCoord(0, 1, 0, 1)
	end
	texture:SetVertexColor(1, 1, 1, 1)
	texture:SetAlpha(1)
	SetObjectSize(texture, art.width, art.height)
	texture._twArtKey = artKey
	texture._twArtPath = art.texture
	return texture
end

function TimewalkingUI:CreateArtTexture(parent, artKey, layer)
	local texture = parent:CreateTexture(nil, layer or "ARTWORK")
	return self:SetArt(texture, artKey)
end

function TimewalkingUI:CreateBackgroundFrame(parent, width, height)
	local texture = self:CreateArtTexture(parent, "BackgroundFrame", "BACKGROUND")
	SetObjectSize(texture, width or 760, height or 500)
	return texture
end

function TimewalkingUI:CreateTitleBar(parent, width, height)
	local frame = CreateFrame("Frame", nil, parent)
	SetObjectSize(frame, width or 620, height or 100)

	frame.art = self:CreateArtTexture(frame, "TitleBar", "ARTWORK")
	frame.art:SetAllPoints(frame)

	frame.text = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
	frame.text:SetPoint("CENTER", frame, "CENTER", 0, -14)
	frame.text:SetJustifyH("CENTER")
	frame.text:SetTextColor(1, 0.82, 0.36)
	frame.text:SetShadowColor(0, 0, 0, 0.95)
	frame.text:SetShadowOffset(1, -1)

	return frame
end

local function ApplyButtonArt(button, artKey)
	if button._twArtTexture then
		TimewalkingUI:SetArt(button._twArtTexture, artKey)
		button._twArtTexture:SetAllPoints(button)
	end
end

function TimewalkingUI:SetTimewalkingButtonEnabled(button, enabled)
	enabled = enabled and true or false
	button._twEnabled = enabled

	if enabled then
		button:Enable()
		button:SetAlpha(1)
		ApplyButtonArt(button, button._twMouseOver and "ButtonHover" or "ButtonNormal")
		if button._twArtTexture then
			button._twArtTexture:SetVertexColor(1, 1, 1, 1)
		end
		if button.text then
			button.text:SetTextColor(1, 0.82, 0.36)
		end
	else
		button:Disable()
		button:SetAlpha(1)
		ApplyButtonArt(button, "ButtonNormal")
		if button._twArtTexture then
			button._twArtTexture:SetVertexColor(0.45, 0.45, 0.45, 1)
		end
		if button.text then
			button.text:SetTextColor(0.55, 0.55, 0.55)
		end
	end
end

function TimewalkingUI:SkinTimewalkingButton(button)
	if not button then
		return nil
	end

	if button.RegisterForClicks then
		button:RegisterForClicks("LeftButtonUp")
	end

	if not button._twArtTexture then
		button._twArtTexture = self:CreateArtTexture(button, "ButtonNormal", "BACKGROUND")
	end
	button._twArtTexture:SetAllPoints(button)

	if not button.text then
		button.text = button:CreateFontString(nil, "OVERLAY", "GameFontNormal")
		button.text:SetPoint("CENTER", button, "CENTER", 0, 1)
		button.text:SetJustifyH("CENTER")
		button.text:SetTextColor(1, 0.82, 0.36)
		button.text:SetShadowColor(0, 0, 0, 0.9)
		button.text:SetShadowOffset(1, -1)
	end

	button.SetText = function(self, text)
		self.text:SetText(text or "")
	end

	button.GetText = function(self)
		return self.text:GetText()
	end

	button.SetIcon = function(self, texturePath, size)
		if not texturePath or texturePath == "" then
			if self.icon then
				self.icon:Hide()
			end
			self.text:ClearAllPoints()
			self.text:SetPoint("CENTER", self, "CENTER", 0, 1)
			return
		end

		size = size or 18
		if not self.icon then
			self.icon = self:CreateTexture(nil, "ARTWORK")
		end

		self.icon:SetTexture(texturePath)
		SetObjectSize(self.icon, size, size)
		self.icon:ClearAllPoints()
		self.icon:SetPoint("LEFT", self, "LEFT", 22, 0)
		self.icon:Show()

		self.text:ClearAllPoints()
		self.text:SetPoint("LEFT", self.icon, "RIGHT", 6, 1)
		self.text:SetPoint("RIGHT", self, "RIGHT", -18, 1)
	end

	button.SetEnabled = function(self, enabled)
		TimewalkingUI:SetTimewalkingButtonEnabled(self, enabled)
	end

	button:SetScript("OnEnter", function(self)
		self._twMouseOver = true
		if self._twEnabled then
			ApplyButtonArt(self, "ButtonHover")
		end
	end)

	button:SetScript("OnLeave", function(self)
		self._twMouseOver = false
		if self._twEnabled then
			ApplyButtonArt(self, "ButtonNormal")
		end
	end)

	button:SetScript("OnMouseDown", function(self)
		if self._twEnabled then
			ApplyButtonArt(self, "ButtonPressed")
		end
	end)

	button:SetScript("OnMouseUp", function(self)
		if self._twEnabled then
			ApplyButtonArt(self, self._twMouseOver and "ButtonHover" or "ButtonNormal")
		end
	end)

	button:SetEnabled(true)
	return button
end

function TimewalkingUI:CreateTimewalkingButton(parent, width, height)
	local button = CreateFrame("Button", nil, parent)
	SetObjectSize(button, width or 156, height or 48)
	return self:SkinTimewalkingButton(button)
end

local function ApplyCloseArt(button, artKey)
	if button._twCloseTexture then
		TimewalkingUI:SetArt(button._twCloseTexture, artKey)
		button._twCloseTexture:SetAllPoints(button)
	end
end

function TimewalkingUI:SkinTimewalkingCloseButton(button)
	if not button then
		return nil
	end

	if button.RegisterForClicks then
		button:RegisterForClicks("LeftButtonUp")
	end

	if not button._twCloseTexture then
		button._twCloseTexture = self:CreateArtTexture(button, "CloseNormal", "ARTWORK")
	end
	button._twCloseTexture:SetAllPoints(button)

	button:SetScript("OnMouseDown", function(self)
		ApplyCloseArt(self, "ClosePressed")
	end)

	button:SetScript("OnMouseUp", function(self)
		ApplyCloseArt(self, "CloseNormal")
	end)

	button:SetScript("OnLeave", function(self)
		ApplyCloseArt(self, "CloseNormal")
	end)

	button:SetScript("OnClick", function(self)
		local parent = self:GetParent()
		if parent then
			parent:Hide()
		end
	end)

	return button
end

function TimewalkingUI:CreateTimewalkingCloseButton(parent, size)
	local button = CreateFrame("Button", nil, parent)
	SetObjectSize(button, size or 36, size or 36)
	return self:SkinTimewalkingCloseButton(button)
end
