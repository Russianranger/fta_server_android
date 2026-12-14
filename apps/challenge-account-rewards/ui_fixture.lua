-- Minimal WoW frame mocks for the actual Challenges UI.

local methods = {}
function methods:SetScript(event, callback) self.scripts[event]=callback end
function methods:SetText(text) self.text=text end
function methods:SetSize(w,h) self.width=w;self.height=h end
function methods:SetHeight(h) self.height=h end
function methods:SetWidth(w) self.width=w end
function methods:GetHeight() return self.height or 1080 end
function methods:GetWidth() return self.width or 1920 end
function methods:GetName() return self.name end
function methods:Enable() self.enabled=true end
function methods:Disable() self.enabled=false end
function methods:Show() self.shown=true end
function methods:Hide() self.shown=false end
function methods:SetAllPoints() end
function methods:SetPoint() end
function methods:SetScale(value) self.scale=value end
function methods:SetBackdrop() end
function methods:SetFrameStrata() end
function methods:SetFrameLevel() end
function methods:SetMovable() end
function methods:EnableMouse() end
function methods:RegisterForDrag() end
function methods:SetJustifyH() end
function methods:SetNormalTexture() end
function methods:SetTexture() end
function methods:StartMoving() end
function methods:StopMovingOrSizing() end
function methods:SetBackdropColor() end
function methods:SetBackdropBorderColor() end
function methods:SetNormalFontObject() end
function methods:SetHighlightFontObject() end
function methods:SetDisabledFontObject() end
function methods:SetHighlightTexture() end
function methods:SetPushedTextOffset() end
local function object(name) return setmetatable({name=name,scripts={}}, {__index=methods}) end
function methods:CreateFontString() return object() end
function methods:CreateTexture() return object() end
function CreateFrame(kind,name,parent,template)
 local frame=object(name)
 if name then _G[name]=frame end
 return frame
end
UIParent=object('UIParent');UIParent.height=1080;UIParent.width=1920
UISpecialFrames={};tinsert=table.insert
StaticPopupDialogs={};SlashCmdList={}
GameTooltip={SetOwner=function()end,ClearLines=function()end,AddLine=function()end,Show=function()end,Hide=function()end}
popup=nil
function StaticPopup_Show(name, text) popup={name=name,text=text}; return popup end
sent={};handlers={}
AIO={AddAddon=function()return false end,
 AddHandlers=function(namespace,table)handlers=table end,
 Handle=function(...)sent[#sent+1]={...}end}
function campaign(active)
 return {selected=active or 0,eligible=active or 0,failed=0,forfeited=0,completed=0,
         hunterDefeats=0,stackTier=0,started=true,closed=false}
end
state={campaign=1,revision=17,active=255,mastery=0,fullStackTier=0,reserve='18446744073709551615',
 level=15,xp=0,pending=false,busy=false,enabled=true,loaded=true,corrupt=false,
 campaigns={campaign(255),campaign(),campaign()},bonuses={health=4,attributes=4,speed=8}}
