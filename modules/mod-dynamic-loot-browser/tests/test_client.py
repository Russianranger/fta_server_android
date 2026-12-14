"""Behavioral Lua 5.1 checks for mob clicks and complete, race-safe server pagination."""
from pathlib import Path
from lupa.lua51 import LuaRuntime

runtime = LuaRuntime(unpack_returned_tuples=True)
runtime.execute(r'''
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
function CreateFrame(kind,name,parent,template)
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
''')
source = (Path(__file__).parents[1] / 'client/AtlasLoot_DynamicMobLoot/AtlasLoot_DynamicMobLoot.lua').read_text()
runtime.execute((Path(__file__).parents[1] / 'client/AtlasLoot_DynamicMobLoot/dragon_skin.lua').read_text())
runtime.execute((Path(__file__).parents[1] / 'client/AtlasLoot_DynamicMobLoot/creature_popup.lua').read_text())
runtime.execute(source + '\nTEST_DLM=DLM')
runtime.execute(r'''
event('PLAYER_LOGIN')
guids.mouseover='0xF13000000A000001';ctrl=true
WorldFrame.scripts.OnMouseDown(WorldFrame,'LeftButton')
-- The clicked creature remains authoritative if mouseover vanishes after targeting.
guids.mouseover=nil
WorldFrame.scripts.OnMouseUp(WorldFrame,'LeftButton')
assert(TEST_DLM.frame==nil and DinkleCreatureLootPopup:IsShown())
-- Popup requests never open or replace the main browser.
tick(0.7)
assert(sent[#sent][2]:match('^MOB|%d+|10|1$'))
local popupID=currentID()
reply('BEGIN|'..popupID..'|MOB|1|2|13|10|10|1|Popup mob')
for item=1,12 do row(popupID,item) end
reply('END|'..popupID)
assert(#DinkleCreatureLootPopup.data==12 and TEST_DLM.frame==nil)
tick(1.4)
local nextPopup=currentID()
reply('BEGIN|'..nextPopup..'|MOB|2|2|13|10|10|1|Popup mob')
row(nextPopup,13);reply('END|'..nextPopup)
assert(#DinkleCreatureLootPopup.data==13)
DinkleCreatureLootPopup.scroll:SetValue(2)
assert(DinkleCreatureLootPopup.rows[11].item.id==13)
reply('ROW|'..popupID..'|10|DIRECT|0|0|path|50|1|1|0|1|0|999|STALE|2')
reply('END|'..popupID)
assert(#DinkleCreatureLootPopup.data==13)
SlashCmdList.ATLASLOOTDYNAMICMOBLOOT('mob 10')
assert(TEST_DLM.frame and #DinkleCreatureLootPopup.data==13)

local id=currentID()
reply('BEGIN|'..id..'|MOB|1|2|41|10|10|1|Test creature')
for item=1,40 do row(id,item) end
reply('END|'..id)
assert(TEST_DLM.pageQueue and not TEST_DLM.current)
tick(2.1)
local second=currentID()
assert(second~=id and sent[#sent][2]:match('|10|2$'))
reply('BEGIN|'..second..'|MOB|2|2|41|10|10|1|Test creature')
row(second,41);reply('END|'..second)
assert(#TEST_DLM.rows==41 and TEST_DLM.current.title:find('Test creature',1,true))
-- Later old replies cannot replace the current creature.
reply('BEGIN|'..id..'|MOB|1|1|1|10|10|1|STALE');row(id,99);reply('END|'..id)
assert(#TEST_DLM.rows==41)
TEST_DLM.lootFilterBox:SetText('Loot 41')
assert(#TEST_DLM.filteredRows==1 and TEST_DLM.filteredRows[1].itemId==41)
TEST_DLM.lootFilterBox:SetText('no matching loot')
assert(#TEST_DLM.filteredRows==0 and TEST_DLM.lootOffset==0)
-- A cache hit restores all pages and clears the previous filter.
SlashCmdList.ATLASLOOTDYNAMICMOBLOOT('mob 10')
assert(#TEST_DLM.rows==41 and TEST_DLM.lootFilter=='')
-- Dragging and player GUIDs must not open loot.
local count=#sent;ctrl=true;guids.mouseover='0xF13000000B000001'
WorldFrame.scripts.OnMouseDown(WorldFrame,'LeftButton');cursorX=200
WorldFrame.scripts.OnMouseUp(WorldFrame,'LeftButton');assert(#sent==count)
guids.mouseover='0x0000000000000001'
WorldFrame.scripts.OnMouseDown(WorldFrame,'LeftButton')
WorldFrame.scripts.OnMouseUp(WorldFrame,'LeftButton');assert(#sent==count)
-- A new navigation cancels scheduled continuation of the previous mob.
SlashCmdList.ATLASLOOTDYNAMICMOBLOOT('mob 11');local old=currentID()
reply('BEGIN|'..old..'|MOB|1|3|81|11|11|1|Old');row(old,1);reply('END|'..old)
assert(TEST_DLM.pageQueue)
SlashCmdList.ATLASLOOTDYNAMICMOBLOOT('mob 12');assert(not TEST_DLM.pageQueue)
local newest=currentID();count=#sent;tick(2);assert(#sent==count)
reply('BEGIN|'..newest..'|MOB|1|1|0|12|12|1|Empty');reply('END|'..newest)
assert(#TEST_DLM.rows==0)
-- Ignore spoofed addon messages and time out absent replies.
event('CHAT_MSG_ADDON','DinkleDloot','CFG|0|999|100|200','WHISPER','SomeoneElse')
assert(TEST_DLM.revision~=999)
SlashCmdList.ATLASLOOTDYNAMICMOBLOOT('mob 13');tick(20)
assert(next(TEST_DLM.pending)==nil and TEST_DLM.statusText.text:find('timed out',1,true))
''')
print('PASS: Ctrl-click GUID capture, 41-item paging, stale replies, filtering, cache, drag rejection, cancellation and timeout')

runtime.execute("""
local panel=TEST_DLM.lootPanel
assert(#panel.dragonVellum==4)
for _,tile in ipairs(panel.dragonVellum) do assert(tile.layer=='ARTWORK') end
for _,tile in ipairs(panel.dragonChrome.background) do assert(tile.layer=='BACKGROUND') end
""")
print('PASS: all four vellum tiles render on a distinct layer above the dark chrome fill')
