
frames={}; sent={}; now=0; ctrl=false; cursorX=100; cursorY=100; guids={}
local methods={}
function methods:SetScript(k,v) self.scripts[k]=v end
function methods:GetScript(k) return self.scripts[k] end
function methods:HookScript(k,v)
    local old=self.scripts[k]
    self.scripts[k]=function(...) if old then old(...) end;v(...) end
end
function methods:RegisterEvent(e) self.events[e]=true end
function methods:Show() self.shown=true end
function methods:Hide() self.shown=false end
function methods:IsShown() return self.shown end
function methods:SetText(t)
    self.text=t
    if self.scripts.OnTextChanged then self.scripts.OnTextChanged(self) end
end
function methods:GetText() return self.text or '' end
function methods:GetParent() return self.parent end
function methods:CreateFontString() return CreateFrame('FontString') end
function methods:CreateTexture(_,layer) local t=CreateFrame('Texture',nil,self);t.layer=layer;return t end
function methods:GetCenter() return 100,100 end
function methods:GetEffectiveScale() return 1 end
function methods:GetWidth() return 100 end
function methods:GetHeight() return 100 end
function methods:GetName() return self.name end
function methods:GetFontString() self.font=self.font or CreateFrame('FontString');return self.font end
function methods:GetHighlightTexture() self.highlight=self.highlight or CreateFrame('Texture');return self.highlight end
function methods:GetNormalTexture() return CreateFrame('Texture') end
function methods:GetDisabledTexture() return CreateFrame('Texture') end
function methods:GetPushedTexture() return CreateFrame('Texture') end
function methods:GetRegions() return end
function methods:GetObjectType() return self.kind end
function methods:GetFrameLevel() return 1 end
function methods:GetThumbTexture() return CreateFrame('Texture') end
function methods:SetValue(v) self.value=v;if self.scripts.OnValueChanged then self.scripts.OnValueChanged(self,v) end end
function methods:GetUnit() return 'Creature','mouseover' end
local noop=function() end
for _,k in ipairs({'SetSize','SetPoint','SetWidth','SetHeight','SetFrameStrata','SetClampedToScreen',
    'SetMovable','EnableMouse','RegisterForDrag','SetBackdrop','SetBackdropColor','SetBackdropBorderColor',
    'SetAutoFocus','SetMaxLetters','SetTextColor','SetJustifyH','SetHighlightTexture','SetTexture','SetTexCoord',
    'SetNormalTexture','SetPushedTexture','SetDisabledTexture','SetHighlightFontObject','SetFrameLevel','RegisterForClicks',
    'SetOwner','SetHyperlink','AddLine','ClearAllPoints','EnableMouseWheel','StartMoving','StopMovingOrSizing',
    'ClearFocus','SetVertexColor','SetBlendMode','SetFontObject','SetTextInsets','SetOrientation','SetMinMaxValues','SetValueStep','SetThumbTexture'}) do methods[k]=noop end
function methods:SetTextColor(r,g,b,a) self.textColor={r,g,b,a} end
function methods:SetVertexColor(r,g,b,a) self.vertexColor={r,g,b,a} end
function CreateFrame(kind,name,parent,template)
    if template=="UIPanelScrollFrameTemplate" and not name then
        error("UIPanelScrollFrameTemplate requires a global frame name in Wrath")
    end
    local f=setmetatable({scripts={},events={},shown=true,name=name,parent=parent,kind=kind}, {__index=methods})
    frames[#frames+1]=f;if name then _G[name]=f end;return f
end
UIParent=CreateFrame('Frame');WorldFrame=CreateFrame('Frame');TargetFrame=CreateFrame('Frame')
FocusFrame=CreateFrame('Frame');Minimap=CreateFrame('Frame');GameTooltip=CreateFrame('Frame')
DEFAULT_CHAT_FRAME={AddMessage=noop};UISpecialFrames={};tinsert=table.insert;SlashCmdList={}
ITEM_QUALITY_COLORS=setmetatable({}, {__index=function() return {hex='ffffffff'} end})
function GetItemInfo(id) return 'Item '..id,'item:'..id,1,1,1,'Armor',nil,nil,nil,'icon' end
function UnitName() return 'Tester' end
function UnitGUID(unit) return guids[unit] end
function UnitIsPlayer(unit) return unit=='player' end
function GetRealmName() return 'Test' end
function GetTime() return now end
function IsControlKeyDown() return ctrl end
function IsShiftKeyDown() return false end
function GetCursorPosition() return cursorX,cursorY end
function SendAddonMessage(prefix,payload) sent[#sent+1]={prefix,payload} end
function getglobal(name) return _G[name] end
function RegisterAddonMessagePrefix() end
function event(e,...)
    local snapshot={};for _,f in ipairs(frames) do snapshot[#snapshot+1]=f end
    for _,f in ipairs(snapshot) do if f.events[e] then f.scripts.OnEvent(f,e,...) end end
end
function tick(t)
    now=t;local snapshot={};for _,f in ipairs(frames) do snapshot[#snapshot+1]=f end
    for _,f in ipairs(snapshot) do if f.shown and f.scripts.OnUpdate then f.scripts.OnUpdate(f,1) end end
end
function reply(payload) event('CHAT_MSG_ADDON','DinkleDloot',payload,'WHISPER','Tester') end
function currentID() return tonumber(sent[#sent][2]:match('^%w+|(%d+)')) end
function row(id,item)
    reply('ROW|'..id..'|10|DIRECT|0|0|path|50|1|1|0|1|0|'..item..'|Loot '..item..'|2|1|1|4|1|1|1|0|0|0')
end
