"""Run the real Wrath addon in Lua 5.1; exercise paging, stale replies and dock integration."""
from pathlib import Path
from lupa.lua51 import LuaRuntime
root=Path(__file__).parents[1]
lua=LuaRuntime(unpack_returned_tuples=True)
lua.execute((Path(__file__).with_name('wow_mock.lua')).read_text(encoding='utf-8'))
lua.execute('''
local m=getmetatable(UIParent).__index
function m:Enable() self.enabled=true end
function m:Disable() self.enabled=false end
function m:SetFont() end
function m:SetAllPoints() end
function m:SetJustifyV() end
function m:SetScale(s) self.scale=s end
function m:SetParent(p) self.parent=p end
function m:SetScrollChild(c) self.child=c end
function m:SetVerticalScroll(v) self.scroll=v end
function m:GetStringHeight() return 400 end
function m:GetWidth() return 1920 end
function m:GetHeight() return 1080 end
function m:SetPoint(...) self.point={...} end
function m:Click() if self.enabled~=false and self.scripts.OnClick then self.scripts.OnClick(self) end end
ITEM_QUALITY_COLORS[2]={r=0.12,g=1,b=0}
function DressUpItemLink(link) preview=link end
function ChatEdit_InsertLink(link) linked=link end
PaperDollFrame=CreateFrame('Frame');CharacterFrame=CreateFrame('Frame')
PaperDollLauncherDock={
 version=20260518,entries={Existing={order=5}},
 Register=function() end,Layout=function() end
}
''')
for name in ['Skin','Dock','QuartermasterLedger']:
    source=(root/'client/QuartermasterLedger'/f'{name}.lua').read_text(encoding='utf-8')
    if name=='QuartermasterLedger': source+='\nfunction QMLTest() return state,window,Receive end'
    lua.execute(source)
lua.execute('''
local upgradedDock=QuartermasterLedgerDock()
assert(type(upgradedDock.Unregister)=='function' and upgradedDock.entries.Existing)
event('PLAYER_LOGIN')
local function message(text) event('CHAT_MSG_ADDON','QMLedger',text,'WHISPER','Tester') end
assert(not PaperDollLauncherDock.entries.QuartermasterLedger)
assert(not QuartermasterLedgerPaperDollButton:IsShown())
assert(sent[#sent][2]=='STATUS|0')
SlashCmdList.QUARTERMASTERLEDGER()
local initial,missingWindow=QMLTest()
assert(not missingWindow and not initial.pending)
event('CHAT_MSG_ADDON','QMLedger','STATE|0|1','WHISPER','SomeoneElse')
assert(not initial.serverEnabled)
message('STATE|0|banana');assert(not initial.serverEnabled)
message('STATE|0|1')
assert(PaperDollLauncherDock.entries.QuartermasterLedger.order==70)
local neighbor=CreateFrame('Button')
PaperDollLauncherDock:Register('Transmogrification',neighbor,60)
assert(QuartermasterLedgerPaperDollButton.point[2]==neighbor)
PaperDollLauncherDock:Unregister('Transmogrification')
assert(QuartermasterLedgerPaperDollButton.point[2]==PaperDollFrame)
SlashCmdList.QUARTERMASTERLEDGER()
local state,window,receive=QMLTest()
assert(QuartermasterLedgerDetailScroll==window.detail.scroll)
window.sort.scripts.OnMouseDown(window.sort)
assert(window.sort.text.point[4]==1 and window.sort.text.point[5]==-1)
assert(window.sort.dragonChrome.background[1].vertexColor[1]==0.42)
window.sort.scripts.OnMouseUp(window.sort)
assert(window.sort.text.point[4]==0 and window.sort.text.point[5]==0)
local id=state.id
local payload='123|0|456|Test reward|2|Example Quartermaster|72|Stormwind|72|6|5|80000|2|20|0|0|49426:5:3:Emblem of Frost|0|Reputation too low; Missing currency items|70|0|0|-1|-1|72|1|42'
local function row(req,text)
 local count=math.ceil(#text/160)
 for part=1,count do message('ROW|'..req..'|1|'..part..'|'..count..'|'..text:sub((part-1)*160+1,part*160)) end
end
message('BEGIN|'..id..'|ITEMS|1|2|9');row(id,payload);message('END|'..id)
assert(#state.rows==0 and not state.pending) -- incomplete page is rejected

SlashCmdList.QUARTERMASTERLEDGER();id=state.id
message('BEGIN|'..id..'|ITEMS|1|1|1');row(id,payload);message('END|'..id)
assert(#state.rows==1 and state.rows[1].item==456)
assert(state.rows[1].price==80000 and state.rows[1].bundle==2 and state.rows[1].repRank==6)
window.rows[1]:Click()
assert(window.rows[1].title.textColor[1]==1 and window.rows[1].title.textColor[2]==0.22 and window.rows[1].title.textColor[3]==0.18)
assert(window.detail.body.text:find('5',1,true) and window.detail.body.text:find('honor points',1,true))
assert(window.detail.body.text:find('Emblem of Frost',1,true) and not window.detail.body.text:find('Item 49426',1,true))
assert(window.detail.body.text:find('Reputation too low',1,true))
window.detail.preview:Click();assert(preview:find('item:456',1,true))
-- A search change invalidates the preceding request and ignores its late response.
SlashCmdList.QUARTERMASTERLEDGER();local old=state.id
window.search:SetText('new reward')
message('BEGIN|'..old..'|ITEMS|1|1|1');row(old,payload);message('END|'..old)
assert(#state.rows==0)
tick(1);id=state.id;assert(id>old)
-- A different sender cannot populate the catalogue.
event('CHAT_MSG_ADDON','QMLedger','BEGIN|'..id..'|ITEMS|1|1|1','WHISPER','SomeoneElse')
assert(not state.pending.begun)
message('BEGIN|'..id..'|ITEMS|1|1|0');message('END|'..id)
assert(state.total==0 and window.status.text:find('No matches',1,true))
window.tabs.VENDORS:Click();tick(2);id=state.id
message('BEGIN|'..id..'|VENDORS|1|1|1');row(id,'123|Example Quartermaster|25');message('END|'..id)
window.rows[1]:Click();tick(3)
assert(state.mode=='ITEMS' and state.vendor==123)
assert(sent[#sent][2]:find('|123|',1,true))
tick(12);assert(not state.pending and window.status.text:find('not responding',1,true))

-- Purchases require a server quote and an explicit confirmation.
window.search:SetText('');SlashCmdList.QUARTERMASTERLEDGER();id=state.id
message('BEGIN|'..id..'|ITEMS|1|1|1');row(id,payload..'|2|8|Champion of Stormwind');message('END|'..id)
assert(state.rows[1].expansion==2)
window.rows[1]:Click()
assert(window.detail.body.text:find('Champion of Stormwind',1,true))
assert(window.detail.body.text:find('Buy from anywhere',1,true))
assert(window.detail.vendor.text.text=='Choose vendor (8)')
window.detail.vendor:Click();tick(12.5)
assert(state.itemFilter==456 and state.vendor==0 and sent[#sent][2]:sub(-4)=='|456')
id=state.id
message('BEGIN|'..id..'|ITEMS|1|1|1');row(id,payload..'|2|1|Champion of Stormwind');message('END|'..id)
window.rows[1]:Click();window.detail.buy:Click()
local quoteId=state.trade.id
assert(sent[#sent][2]:find('QUOTE|',1,true)==1)
assert(sent[#sent][2]:find('|123|0|456|42|1',1,true))
message('BEGIN|'..quoteId..'|QUOTE|1|1|1')
row(quoteId,'987|160000|4|40|0|49426:10:Emblem of Frost|42|0|0|72|6|0|-1|-1')
message('END|'..quoteId)
assert(window.confirm:IsShown() and state.quote.token==987 and not state.trade)
assert(window.confirm.body.text:find('16g',1,true) and window.confirm.body.text:find('40 honor',1,true))
assert(window.confirm.body.text:find('Emblem of Frost',1,true) and not window.confirm.body.text:find('Item 49426',1,true))
assert(window.confirm.body.text:find('Delivered to your bags',1,true))
assert(not window.confirm.body.text:find('Stay near',1,true))
window.confirm.accept:Click();local buyId=state.trade.id
assert(sent[#sent][2]=='BUY|'..buyId..'|987')
local sentCount=#sent
window.confirm.accept:Click();assert(#sent==sentCount)
message('BOUGHT|'..buyId..'|456');assert(not state.trade)
assert(window.status.text:find('Purchase complete',1,true))
-- The sort menu exposes Expansion directly, with no cycling through unrelated modes.
state.sort=0;state.page=3;window.sort:Click()
assert(window.sortMenu:IsShown() and window.sortDismiss:IsShown())
assert(window.sortMenu.options[5].text.text=='Expansion')
window.sortMenu.options[5]:Click()
assert(state.sort==4 and state.page==1 and not window.sortMenu:IsShown() and not window.sortDismiss:IsShown())
assert(window.sort.text.text=='Sort by: Expansion')
tick(13);assert(sent[#sent][2]:find('|4|0|',1,true))
window.sort:Click();window.sortDismiss:Click();assert(not window.sortMenu:IsShown())

-- Server disable cancels an open confirmation and a queued search; late replies cannot reopen it.
state.quote={token=876};window.confirm:Show();state.due=14;window.sort:Click()
local oldRequest=state.id
message('STATE|0|0')
assert(state.serverEnabled==false and not state.pending and not state.due and not state.quote and not state.trade)
assert(not window:IsShown() and not window.confirm:IsShown())
assert(not window.sortMenu:IsShown() and not window.sortDismiss:IsShown())
assert(not QuartermasterLedgerPaperDollButton:IsShown() and not PaperDollLauncherDock.entries.QuartermasterLedger)
local before=#sent
window.confirm.accept:Click();window.detail.buy:Click();tick(14)
assert(#sent==before)
message('BEGIN|'..oldRequest..'|ITEMS|1|1|1');row(oldRequest,payload);message('END|'..oldRequest)
assert(#state.rows==0 and not window:IsShown())
SlashCmdList.QUARTERMASTERLEDGER();assert(not window:IsShown() and not state.pending)
message('STATE|0|1')
assert(QuartermasterLedgerPaperDollButton:IsShown() and not window:IsShown())

-- Personal opt-out persists independently of server availability and keeps the shared dock gap closed.
local after=CreateFrame('Button');PaperDollLauncherDock:Register('AfterLedger',after,80)
assert(after.point[2]==QuartermasterLedgerPaperDollButton)
SlashCmdList.QUARTERMASTERLEDGER('disable')
assert(QuartermasterLedgerDB.enabled==false and after.point[2]==PaperDollFrame)
before=#sent
SlashCmdList.QUARTERMASTERLEDGER();tick(40)
assert(#sent==before and not window:IsShown())
message('STATE|0|0');message('STATE|0|1')
assert(not QuartermasterLedgerPaperDollButton:IsShown())
SlashCmdList.QUARTERMASTERLEDGER('enable')
assert(QuartermasterLedgerDB.enabled==true and not QuartermasterLedgerPaperDollButton:IsShown())
message('STATE|0|0')
assert(not QuartermasterLedgerPaperDollButton:IsShown()) -- local enable cannot override the server
message('STATE|0|1');SlashCmdList.QUARTERMASTERLEDGER()
assert(window:IsShown() and state.pending and after.point[2]==QuartermasterLedgerPaperDollButton)
state.trade={id=100,kind='QUOTE',started=40};state.quote={token=123};window.confirm:Show()
message('STATE|0|1') -- even enabled-to-enabled config reload invalidates quotes
assert(not state.trade and not state.quote and not window.confirm:IsShown())

-- A client reload honors the saved personal choice and still negotiates authoritative realm state.
SlashCmdList.QUARTERMASTERLEDGER('disable');event('PLAYER_LOGIN');message('STATE|0|1')
assert(not QuartermasterLedgerPaperDollButton:IsShown() and not PaperDollLauncherDock.entries.QuartermasterLedger)
''')

print('PASS: partial dock upgrade, fail-closed discovery, server disable/re-enable, purchase cancellation, personal opt-out, dock reflow; quote/confirm purchases, duplicate-click prevention, expansion sorting, chunk assembly, costs, preview, stale replies, spoof rejection, filtering and timeout')
