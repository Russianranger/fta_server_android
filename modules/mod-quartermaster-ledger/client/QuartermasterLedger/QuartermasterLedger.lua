local PREFIX = "QMLedger"
local Skin = QuartermasterSkin
local state = {mode="ITEMS",page=1,pages=1,total=0,vendor=0,faction=0,itemFilter=0,sort=0,ready=0,query="",rows={},id=0}
local window, Refresh, Render, Select, Quote, ReceiveTrade, launcher
local function Available()
    return state.serverEnabled==true and QuartermasterLedgerDB and QuartermasterLedgerDB.enabled~=false
end
local function UpdateAvailability()
    local dock=QuartermasterLedgerDock()
    if Available() then
        if launcher then dock:Register("QuartermasterLedger",launcher,70) end
    else
        dock:Unregister("QuartermasterLedger")
        if launcher then launcher:Hide() end
        state.pending=nil;state.trade=nil;state.quote=nil;state.due=nil;state.selected=nil;state.rows={}
        if window then
            window:Hide();window.detail:Hide();window.confirm:Hide()
            window.sortMenu:Hide();window.sortDismiss:Hide()
        end
    end
end
local function RequestStatus()
    if state.lastStatus and GetTime()-state.lastStatus<1 then return end
    state.lastStatus=GetTime()
    SendAddonMessage(PREFIX,"STATUS|0","WHISPER",UnitName("player"))
end
local rankNames = {[0]="Hated", "Hostile", "Unfriendly", "Neutral", "Friendly", "Honored", "Revered", "Exalted"}
local sortNames = {"Name", "Vendor", "Reputation", "Gold cost", "Expansion"}
local expansionNames = {[0]="Classic", [1]="The Burning Crusade", [2]="Wrath of the Lich King"}
local ranks = rankNames
local function Split(text, delimiter)
    delimiter=delimiter or "|"
    local result={}
    for part in (text..delimiter):gmatch("(.-)"..delimiter) do result[#result+1]=part end
    return result
end
local function Clean(text) return (tostring(text or ""):gsub("[|%c]"," ")):sub(1,64) end
local function Money(copper)
    copper=tonumber(copper) or 0
    return string.format("%dg %02ds %02dc",math.floor(copper/10000),math.floor(copper/100)%100,copper%100)
end
local function Label(parent,text,size,color)
    local f=parent:CreateFontString(nil,"OVERLAY","GameFontHighlight")
    f:SetFont("Fonts\\FRIZQT__.TTF",size or 12)
    f:SetText(text or "");f:SetJustifyH("LEFT")
    f:SetTextColor(unpack(color or {0.9,0.92,0.94}))
    return f
end
local function Button(parent,text,width,click)
    local b=CreateFrame("Button",nil,parent)
    b:SetSize(width,28);Skin.Surface(b);Skin.Highlight(b)
    b.text=Label(b,text,12);b.text:SetPoint("CENTER");b.text:SetJustifyH("CENTER")
    local function Pressed(down)
        Skin.Press(b,down);b.text:ClearAllPoints()
        b.text:SetPoint("CENTER",b,"CENTER",down and 1 or 0,down and -1 or 0)
    end
    b:SetScript("OnMouseDown",function() Pressed(true) end)
    b:SetScript("OnMouseUp",function() Pressed(false) end)
    b:SetScript("OnHide",function() Pressed(false) end)
    b:SetScript("OnClick",click)
    return b
end
local function Tooltip(frame,text)
    frame:SetScript("OnEnter",function(self)
        GameTooltip:SetOwner(self,"ANCHOR_RIGHT");GameTooltip:AddLine(text,1,0.85,0.5,true);GameTooltip:Show()
    end)
    frame:SetScript("OnLeave",function() GameTooltip:Hide() end)
end
local function ItemName(id)
    return GetItemInfo(id) or ("Item "..id)
end
local function UnpackReward(f)
    local r={}
    local keys={"vendor","slot","item","name","quality","vendorName","faction","factionName","repFaction","repRank",
        "standing","price","bundle","honor","arena","rating","tokens","stock","reason","level","skill","skillRank",
        "classes","races","discountFaction","usable","extendedCost","expansion","vendorCount","gates"}
    local strings={name=true,vendorName=true,factionName=true,tokens=true,reason=true,gates=true}
    for i,key in ipairs(keys) do r[key]=strings[key] and (f[i] or "") or (tonumber(f[i]) or 0) end
    return r
end
local function ReadyLabel(r)
    if r.reason~="" then return r.reason end
    if r.usable==0 then return "Cannot use on this character" end
    return "Listed requirements met"
end
local function Preview(r)
    if r and r.item then DressUpItemLink("item:"..r.item..":0:0:0:0:0:0:0") end
end
Select=function(r)
    if state.selected~=r and window then
        state.trade=nil;state.quote=nil
        if window.confirm then window.confirm:Hide() end
    end
    state.selected=r
    if not window then return end
    local d=window.detail
    if not r then
        d.title:SetText("Choose a reward")
        d.body:SetText("Select an item to inspect its price, reputation and currency requirements.\n\nCtrl-click to preview. Shift-click to link.")
        d.preview:Disable();d.vendor:Disable();d.buy:Disable()
        return
    end
    d.preview:Enable();d.vendor:Enable()
    d.vendor.text:SetText(r.vendorCount>1 and ("Choose vendor ("..r.vendorCount..")") or "Browse vendor")
    d.title:SetText(r.name)
    local lines={r.vendorName,expansionNames[r.expansion] or "Custom expansion","",r.factionName}
    if r.repFaction~=0 then
        lines[#lines+1]="Requires "..(ranks[r.repRank] or r.repRank).."  |  You: "..(ranks[r.standing] or r.standing)
    else lines[#lines+1]="No item-specific reputation requirement" end
    if r.gates~="" then lines[#lines+1]="Merchant unlock: "..r.gates end
    if r.vendorCount>1 then lines[#lines+1]="Available from "..r.vendorCount.." vendors. Choose a vendor to compare offers." end
    lines[#lines+1]=""
    lines[#lines+1]="Price per purchase ("..r.bundle.." item"..(r.bundle==1 and "" or "s")..")"
    lines[#lines+1]=Money(r.price).."  •  reputation discount included"
    if r.honor>0 then lines[#lines+1]=r.honor.." honor points" end
    if r.arena>0 then lines[#lines+1]=r.arena.." arena points" end
    if r.rating>0 then lines[#lines+1]="Arena rating required: "..r.rating end
    for _,token in ipairs(Split(r.tokens,",")) do
        local t=Split(token,":")
        if tonumber(t[1]) then lines[#lines+1]=t[2].." × "..(t[4]~="" and t[4] or ItemName(tonumber(t[1]))).." (bags: "..(t[3] or "0")..")" end
    end
    if r.stock>0 then lines[#lines+1]="Limited stock: vendor maximum "..r.stock end
    lines[#lines+1]="";lines[#lines+1]=ReadyLabel(r)
    if r.level>0 then lines[#lines+1]="Use level: "..r.level end
    if r.skill>0 then lines[#lines+1]="Required profession skill: "..r.skillRank end
    lines[#lines+1]=""
    lines[#lines+1]="Buy from anywhere. Review the final cost before confirming."
    d.body:SetText(table.concat(lines,"\n"))
    d.content:SetHeight(math.max(360,d.body:GetStringHeight()+12))
    d.scroll:SetVerticalScroll(0)
    Render()
end
Refresh=function()
    if not Available() then return end
    state.id=state.id+1
    state.trade=nil;state.quote=nil
    if window and window.confirm then window.confirm:Hide() end
    state.due=nil
    state.pending={id=state.id,chunks={},started=GetTime()}
    state.rows={};state.selected=nil
    if window then Select(nil);window.detail:Hide();window.status:SetText("Finding rewards…") end
    SendAddonMessage(PREFIX,table.concat({state.mode,state.id,state.page,state.vendor,state.faction,state.sort,state.ready,Clean(state.query),state.itemFilter},"|"),"WHISPER",UnitName("player"))
    Render()
end
local function ScheduleRefresh()
    if not Available() then return end
    state.trade=nil;state.quote=nil
    if window and window.confirm then window.confirm:Hide() end
    state.pending=nil -- Discard replies for a superseded search or navigation.
    state.rows={};state.selected=nil
    if window then window.detail:Hide();window.status:SetText("Finding rewards…");Render() end
    state.due=GetTime()+0.35
end
Render=function()
    if not window then return end
    for i,row in ipairs(window.rows) do
        local r=state.rows[i];row.reward=r
        if r then
            row:Show();Skin.Surface(row,state.selected==r)
            if state.mode=="ITEMS" then
                local _,_,_,_,_,_,_,_,_,icon=GetItemInfo(r.item)
                row.icon:SetTexture(icon or "Interface\\Icons\\INV_Misc_QuestionMark")
                local c=ITEM_QUALITY_COLORS[r.quality] or ITEM_QUALITY_COLORS[1]
                local unavailable=r.reason~="" or r.usable==0
                row.title:SetText(r.name)
                if unavailable then row.title:SetTextColor(1,0.22,0.18)
                else row.title:SetTextColor(r.quality<=1 and 1 or 0.3+0.7*c.r,r.quality<=1 and 1 or 0.3+0.7*c.g,r.quality<=1 and 1 or 0.3+0.7*c.b) end
                local sellers=r.vendorName..(r.vendorCount>1 and (" + "..(r.vendorCount-1).." vendors") or "")
                row.subtitle:SetText(sellers.."  |  "..r.factionName.."  |  "..(expansionNames[r.expansion] or "Custom"))
                row.cost:SetText(Money(r.price)..((r.tokens~="" or r.honor>0 or r.arena>0) and " + currency" or ""))
                row.requirement:SetText(r.repFaction~=0 and (ranks[r.repRank] or "") or
                    (r.gates~="" and "Merchant unlock required" or "No extra unlock"))
                row.requirement:SetTextColor(unavailable and 1 or 0.6,unavailable and 0.45 or 0.85,unavailable and 0.4 or 0.6)
            else
                row.icon:SetTexture(state.mode=="VENDORS" and "Interface\\Icons\\INV_Misc_Coin_01" or "Interface\\Icons\\INV_BannerPVP_02")
                row.title:SetText(r.name);row.title:SetTextColor(1,0.85,0.55)
                row.subtitle:SetText(state.mode=="VENDORS" and "Browse this quartermaster's current inventory" or "Browse rewards for this faction")
                row.cost:SetText(r.count.." rewards");row.requirement:SetText("Open collection  ›")
                row.requirement:SetTextColor(0.7,0.8,0.88)
            end
        else row:Hide() end
    end
    window.page:SetText(string.format("%d / %d   •   %d %s",state.page,state.pages,state.total,state.mode=="ITEMS" and "rewards" or "collections"))
    if not state.pending and state.page>1 then window.prev:Enable() else window.prev:Disable() end
    if not state.pending and state.page<state.pages then window.next:Enable() else window.next:Disable() end
    for mode,tab in pairs(window.tabs) do Skin.Surface(tab,state.mode==mode) end
    window.filter:SetText(state.filterName or "All quartermasters")
    window.sort.text:SetText("Sort by: "..sortNames[state.sort+1])
    for i,option in ipairs(window.sortMenu.options) do
        option.text:SetText((state.sort==i-1 and "> " or "")..sortNames[i])
        Skin.Surface(option,state.sort==i-1)
    end
    if state.mode=="ITEMS" then window.sort:Show()
    else window.sort:Hide();window.sortMenu:Hide();window.sortDismiss:Hide() end
    window.available.text:SetText(state.ready==1 and "✓ Requirements met" or "All rewards")
    if window.detail and window.detail.buy then
        if state.selected and not state.trade and not state.pending then window.detail.buy:Enable()
        else window.detail.buy:Disable() end
    end
end
Quote=function()
    if not Available() then return end
    local r=state.selected
    if not r or state.trade or state.pending then return end
    state.due=nil;state.id=state.id+1;state.quote=nil
    state.trade={id=state.id,kind="QUOTE",started=GetTime(),reward=r,parts={}}
    SendAddonMessage(PREFIX,table.concat({"QUOTE",state.id,r.vendor,r.slot,r.item,r.extendedCost,state.quantity or 1},"|"),"WHISPER",UnitName("player"))
    window.status:SetText("Checking this quartermaster's price…");Render()
end
ReceiveTrade=function(command,rest)
    local trade=state.trade
    if not trade then return end
    if command=="ERR" then
        state.trade=nil;state.quote=nil;window.confirm:Hide();window.status:SetText(rest);Render();return
    end
    if command=="BOUGHT" and trade.kind=="BUY" then
        state.trade=nil;window.status:SetText("Purchase complete. Your reward is in your bags.")
        state.due=GetTime()+0.5;Render();return
    end
    if trade.kind~="QUOTE" then return end
    if command=="BEGIN" then
        trade.begun=rest=="QUOTE|1|1|1"
    elseif command=="ROW" and trade.begun then
        local row,part,count,data=rest:match("^(%d+)|(%d+)|(%d+)|(.*)$")
        row,part,count=tonumber(row),tonumber(part),tonumber(count)
        if row~=1 or not part or part<1 or count>12 or part>count then return end
        if trade.count and trade.count~=count then return end
        trade.count=count;trade.parts[part]=data
    elseif command=="END" and trade.begun then
        if not trade.count then return end
        for i=1,trade.count do if not trade.parts[i] then return end end
        local fields=Split(table.concat(trade.parts))
        local token,price,quantity,honor,arena=tonumber(fields[1]),tonumber(fields[2]),tonumber(fields[3]),tonumber(fields[4]),tonumber(fields[5])
        if not token or not price or not quantity or not honor or not arena then return end
        local lines={quantity.." × "..trade.reward.name,trade.reward.vendorName,"","Total: "..Money(price)}
        if honor>0 then lines[#lines+1]=honor.." honor points" end
        if arena>0 then lines[#lines+1]=arena.." arena points" end
        for _,tokenCost in ipairs(Split(fields[6] or "",",")) do
            local cost=Split(tokenCost,":")
            if tonumber(cost[1]) then lines[#lines+1]=cost[2].." × "..(cost[3]~="" and cost[3] or ItemName(tonumber(cost[1]))) end
        end
        lines[#lines+1]="";lines[#lines+1]="Delivered to your bags. Confirm within 30 seconds."
        state.quote={token=token};state.trade=nil
        window.confirm.body:SetText(table.concat(lines,"\n"));window.confirm:Show();Render()
    end
end

local function Navigate(mode)
    state.mode=mode;state.page=1;state.vendor=0;state.faction=0;state.itemFilter=0;state.filterName=nil
    ScheduleRefresh()
end
local function CreateUI()
    if window then return end
    window=CreateFrame("Frame","QuartermasterLedgerFrame",UIParent)
    window:SetSize(1080,720);window:SetPoint("CENTER");window:SetClampedToScreen(true)
    window:SetFrameStrata("DIALOG");window:EnableMouse(true);window:SetMovable(true)
    window:SetScale(math.min(1,(UIParent:GetWidth()-32)/1080,(UIParent:GetHeight()-32)/720))
    Skin.Surface(window,false,true)
    local drag=CreateFrame("Frame",nil,window);drag:SetPoint("TOPLEFT",8,-4);drag:SetPoint("TOPRIGHT",-48,-4);drag:SetHeight(48)
    drag:EnableMouse(true);drag:RegisterForDrag("LeftButton")
    drag:SetScript("OnDragStart",function() window:StartMoving() end)
    drag:SetScript("OnDragStop",function() window:StopMovingOrSizing() end)
    local title=Label(window,"QUARTERMASTER  /  LEDGER",22,{1,0.84,0.5});title:SetPoint("TOPLEFT",24,-21)
    local subtitle=Label(window,"Reputation earned. Rewards discovered.",11,{0.65,0.76,0.83});subtitle:SetPoint("TOPLEFT",25,-51)
    local close=CreateFrame("Button",nil,window);close:SetSize(26,26);close:SetPoint("TOPRIGHT",-12,-12);Skin.Close(close)
    close:SetScript("OnClick",function() window:Hide() end)
    tinsert(UISpecialFrames,"QuartermasterLedgerFrame")
    local rail=CreateFrame("Frame",nil,window);rail:SetPoint("TOPLEFT",20,-86);rail:SetSize(178,582);Skin.Surface(rail)
    local railTitle=Label(rail,"EXPLORE",11,{1,0.8,0.45});railTitle:SetPoint("TOPLEFT",16,-18)
    window.tabs={}
    for i,spec in ipairs({{"ITEMS","All rewards"},{"VENDORS","Quartermasters"},{"FACTIONS","Reputations"}}) do
        local mode=spec[1]
        local b=Button(rail,spec[2],150,function() Navigate(mode) end);b:SetPoint("TOPLEFT",14,-42-(i-1)*38);window.tabs[mode]=b
    end
    local guidance=Label(rail,"Find your next reward\n\nSearch by item, quartermaster or faction.\n\nSelect a reward to see its cost and unlock requirements.\n\nPurchase from anywhere. Compare vendors for more offers.\n\nCtrl-click: preview\nShift-click: link",11,{0.7,0.76,0.82})
    guidance:SetPoint("TOPLEFT",16,-192);guidance:SetWidth(146);guidance:SetJustifyV("TOP")
    local refresh=Button(rail,"Refresh rewards",150,Refresh);refresh:SetPoint("BOTTOM",0,16)
    window.search=CreateFrame("EditBox",nil,window,"InputBoxTemplate");window.search:SetSize(430,28);window.search:SetPoint("TOPLEFT",218,-88)
    window.search:SetAutoFocus(false);window.search:SetMaxLetters(64);Skin.Input(window.search)
    window.search:SetScript("OnTextChanged",function(self) state.query=self:GetText();state.page=1;ScheduleRefresh() end)
    window.search:SetScript("OnEnterPressed",function(self) self:ClearFocus();ScheduleRefresh() end)
    window.search:SetScript("OnEscapePressed",function(self) self:ClearFocus() end)
    local clear=Button(window,"Clear",64,function() window.search:SetText("") end);clear:SetPoint("LEFT",window.search,"RIGHT",12,0)
    local function CloseSortMenu() window.sortMenu:Hide();window.sortDismiss:Hide() end
    window.sort=Button(window,"Sort by: Name",326,function()
        if window.sortMenu:IsShown() then CloseSortMenu()
        else window.sortDismiss:Show();window.sortMenu:Show() end
    end)
    window.sort:SetPoint("LEFT",clear,"RIGHT",10,0)
    Tooltip(window.sort,"Choose Name, Vendor, Reputation, Gold cost or Expansion.")
    window.sortDismiss=CreateFrame("Button",nil,window);window.sortDismiss:SetAllPoints(window)
    window.sortDismiss:SetFrameLevel(window:GetFrameLevel()+39)
    window.sortDismiss:SetScript("OnClick",CloseSortMenu);window.sortDismiss:Hide()
    window.sortMenu=CreateFrame("Frame",nil,window);window.sortMenu:SetSize(326,176)
    window.sortMenu:SetPoint("TOPLEFT",window.sort,"BOTTOMLEFT",0,-4)
    window.sortMenu:SetFrameLevel(window:GetFrameLevel()+40);window.sortMenu:EnableMouse(true);Skin.Surface(window.sortMenu)
    window.sortMenu.options={}
    for i,name in ipairs(sortNames) do
        local sortIndex=i-1
        local option=Button(window.sortMenu,name,310,function()
            CloseSortMenu();state.sort=sortIndex;state.page=1;ScheduleRefresh();Render()
        end)
        option:SetPoint("TOPLEFT",8,-8-sortIndex*32);window.sortMenu.options[i]=option
    end
    window.sortMenu:Hide()
    window.available=Button(window,"All rewards",172,function() state.ready=1-state.ready;state.page=1;ScheduleRefresh();Render() end)
    window.available:SetPoint("TOPRIGHT",-20,-126)
    window.filter=Label(window,"All quartermasters",14,{1,0.85,0.55});window.filter:SetPoint("TOPLEFT",218,-134);window.filter:SetWidth(520)
    window.rows={}
    for i=1,8 do
        local row=CreateFrame("Button",nil,window);window.rows[i]=row
        row:SetPoint("TOPLEFT",214,-166-(i-1)*59);row:SetSize(846,54);Skin.Surface(row);Skin.Highlight(row)
        row.icon=row:CreateTexture(nil,"ARTWORK");row.icon:SetSize(38,38);row.icon:SetPoint("LEFT",9,0)
        row.title=Label(row,"",13);row.title:SetPoint("TOPLEFT",58,-9);row.title:SetWidth(535);row.title:SetHeight(16)
        row.subtitle=Label(row,"",10,{0.68,0.76,0.83});row.subtitle:SetPoint("BOTTOMLEFT",58,8);row.subtitle:SetWidth(535);row.subtitle:SetHeight(12)
        row.cost=Label(row,"",11);row.cost:SetPoint("TOPRIGHT",-12,-9);row.cost:SetWidth(222);row.cost:SetJustifyH("RIGHT")
        row.requirement=Label(row,"",10);row.requirement:SetPoint("BOTTOMRIGHT",-12,8);row.requirement:SetWidth(222);row.requirement:SetJustifyH("RIGHT")
        row:SetScript("OnClick",function(self)
            local r=self.reward;if not r then return end
            if state.mode~="ITEMS" then
                if state.mode=="VENDORS" then state.vendor=r.id else state.faction=r.id end
                state.filterName=r.name;state.mode="ITEMS";state.page=1;ScheduleRefresh()
            elseif IsControlKeyDown() then Preview(r)
            elseif IsShiftKeyDown() then ChatEdit_InsertLink(select(2,GetItemInfo(r.item)) or ("item:"..r.item))
            else Select(r);window.detail:Show() end
        end)
        row:SetScript("OnEnter",function(self)
            if state.mode=="ITEMS" and self.reward then GameTooltip:SetOwner(self,"ANCHOR_RIGHT");GameTooltip:SetHyperlink("item:"..self.reward.item);GameTooltip:Show() end
        end)
        row:SetScript("OnLeave",function() GameTooltip:Hide() end)
        row:EnableMouseWheel(true);row:SetScript("OnMouseWheel",function(_,delta)
            if not state.pending then state.page=math.max(1,math.min(state.pages,state.page-delta));ScheduleRefresh() end
        end)
    end
    window.prev=Button(window,"‹ Previous",100,function() state.page=state.page-1;ScheduleRefresh() end);window.prev:SetPoint("BOTTOMLEFT",214,54)
    window.next=Button(window,"Next ›",100,function() state.page=state.page+1;ScheduleRefresh() end);window.next:SetPoint("BOTTOMRIGHT",-20,54)
    window.page=Label(window,"",11);window.page:SetPoint("BOTTOM",112,62);window.page:SetJustifyH("CENTER")
    window.status=Label(window,"",11,{0.7,0.8,0.86});window.status:SetPoint("BOTTOMLEFT",22,22);window.status:SetWidth(1036)
    local detail=CreateFrame("Frame",nil,window);window.detail=detail
    detail:SetSize(420,540);detail:SetPoint("RIGHT",window,"RIGHT",-20,-8);detail:SetFrameLevel(window:GetFrameLevel()+20)
    detail:EnableMouse(true);Skin.Surface(detail)
    detail.title=Label(detail,"",16,{1,0.85,0.5});detail.title:SetPoint("TOPLEFT",20,-20);detail.title:SetWidth(342);detail.title:SetHeight(44)
    detail.scroll=CreateFrame("ScrollFrame","QuartermasterLedgerDetailScroll",detail,"UIPanelScrollFrameTemplate")
    detail.scroll:SetPoint("TOPLEFT",20,-80);detail.scroll:SetPoint("BOTTOMRIGHT",-36,88)
    detail.content=CreateFrame("Frame",nil,detail.scroll);detail.content:SetSize(354,360)
    detail.scroll:SetScrollChild(detail.content)
    detail.body=Label(detail.content,"",12);detail.body:SetPoint("TOPLEFT");detail.body:SetWidth(354);detail.body:SetJustifyV("TOP")
    local x=Button(detail,"×",26,function() detail:Hide() end);x:SetPoint("TOPRIGHT",-8,-8)
    detail.preview=Button(detail,"Preview",174,function() Preview(state.selected) end);detail.preview:SetPoint("BOTTOMLEFT",20,48)
    detail.vendor=Button(detail,"Browse vendor",174,function()
        local r=state.selected;if not r then return end
        state.faction=0;state.query="";window.search:SetText("")
        if r.vendorCount>1 then
            state.vendor=0;state.itemFilter=r.item;state.filterName="Vendors selling "..r.name
        else state.vendor=r.vendor;state.itemFilter=0;state.filterName=r.vendorName end
        state.page=1;detail:Hide();ScheduleRefresh()
    end);detail.vendor:SetPoint("BOTTOMRIGHT",-20,48)
    detail.buy=Button(detail,"Buy…",190,function() Quote() end);detail.buy:SetPoint("BOTTOMLEFT",20,12)
    local minus=Button(detail,"-",28,function() state.quantity=math.max(1,(state.quantity or 1)-1);detail.quantity:SetText(state.quantity) end)
    minus:SetPoint("BOTTOMLEFT",224,12)
    detail.quantity=Label(detail,"1",12);detail.quantity:SetPoint("BOTTOMLEFT",266,19);detail.quantity:SetWidth(44);detail.quantity:SetJustifyH("CENTER")
    local plus=Button(detail,"+",28,function() state.quantity=math.min(20,(state.quantity or 1)+1);detail.quantity:SetText(state.quantity) end)
    plus:SetPoint("BOTTOMRIGHT",-20,12)
    Tooltip(plus,"Number of purchases (1–20). Each purchase may contain more than one item.")
    local confirm=CreateFrame("Frame",nil,window);window.confirm=confirm
    confirm:SetSize(460,340);confirm:SetPoint("CENTER");confirm:SetFrameLevel(detail:GetFrameLevel()+10);confirm:EnableMouse(true);Skin.Surface(confirm)
    local heading=Label(confirm,"Confirm purchase",18,{1,0.85,0.5});heading:SetPoint("TOPLEFT",20,-18)
    confirm.body=Label(confirm,"",12);confirm.body:SetPoint("TOPLEFT",20,-56);confirm.body:SetWidth(420);confirm.body:SetHeight(222);confirm.body:SetJustifyV("TOP")
    confirm.accept=Button(confirm,"Buy",190,function()
        if not Available() or not state.quote or state.trade then return end
        state.id=state.id+1;state.trade={id=state.id,kind="BUY",started=GetTime()}
        SendAddonMessage(PREFIX,"BUY|"..state.id.."|"..state.quote.token,"WHISPER",UnitName("player"))
        state.quote=nil;confirm:Hide();window.status:SetText("Completing your purchase…");Render()
    end);confirm.accept:SetPoint("BOTTOMLEFT",20,16)
    local cancel=Button(confirm,"Cancel",190,function() state.quote=nil;state.trade=nil;confirm:Hide();Render() end)
    cancel:SetPoint("BOTTOMRIGHT",-20,16);confirm:Hide()
    detail:Hide();Select(nil)
    window:SetScript("OnHide",function()
        window.detail:Hide();window.confirm:Hide();CloseSortMenu();state.quote=nil
    end)
end
local function Open()
    if not Available() then
        if QuartermasterLedgerDB and QuartermasterLedgerDB.enabled==false then
            print("Quartermaster Ledger is hidden. Use /qml enable to show it again.")
        else
            RequestStatus()
            print("Quartermaster Ledger is currently unavailable on this realm.")
        end
        return
    end
    CreateUI();window:Show();Refresh()
end
SLASH_QUARTERMASTERLEDGER1="/quartermasters"
SLASH_QUARTERMASTERLEDGER2="/qml"
SlashCmdList.QUARTERMASTERLEDGER=function(command)
    command=(command or ""):lower():match("^%s*(.-)%s*$")
    if command=="disable" then
        QuartermasterLedgerDB=QuartermasterLedgerDB or {}
        QuartermasterLedgerDB.enabled=false;UpdateAvailability()
        print("Quartermaster Ledger hidden. Use /qml enable to show it again.")
    elseif command=="enable" then
        QuartermasterLedgerDB=QuartermasterLedgerDB or {}
        QuartermasterLedgerDB.enabled=true;state.serverEnabled=nil;UpdateAvailability();RequestStatus()
        print("Quartermaster Ledger enabled for you when available on this realm.")
    else Open() end
end
local events=CreateFrame("Frame")
for _,event in ipairs({"PLAYER_LOGIN","PLAYER_ENTERING_WORLD","CHAT_MSG_ADDON","GET_ITEM_INFO_RECEIVED"}) do events:RegisterEvent(event) end
if RegisterAddonMessagePrefix then RegisterAddonMessagePrefix(PREFIX) end
local function Receive(message)
    local command,id,rest=message:match("^([^|]+)|(%d+)|?(.*)$")
    if command=="STATE" and id=="0" and (rest=="0" or rest=="1") then
        state.serverEnabled=rest=="1"
        -- Config reloads invalidate server purchase confirmations, including enabled-to-enabled reloads.
        state.trade=nil;state.quote=nil
        if window then window.confirm:Hide() end
        UpdateAvailability()
        if Available() then Render() end
        return
    end
    if not Available() then return end
    if state.trade and tonumber(id)==state.trade.id then ReceiveTrade(command,rest);return end
    local pending=state.pending
    if not pending or tonumber(id)~=pending.id then return end
    if command=="ERR" then
        state.pending=nil;window.status:SetText(rest);Render();return
    end
    if command=="BEGIN" then
        local f=Split(rest)
        if f[1]~=state.mode then return end
        local page,pages,total=tonumber(f[2]),tonumber(f[3]),tonumber(f[4])
        if not page or not pages or not total or page<1 or pages<1 or page>pages or total<0 then return end
        pending.begun=true;pending.page=page;pending.pages=pages;pending.total=total
    elseif command=="ROW" and pending.begun then
        local row,part,count,data=rest:match("^(%d+)|(%d+)|(%d+)|(.*)$")
        row,part,count=tonumber(row),tonumber(part),tonumber(count)
        if not row or row<1 or row>8 or not part or part<1 or count>12 or part>count then return end
        local chunk=pending.chunks[row] or {count=count};pending.chunks[row]=chunk
        if chunk.count~=count then return end
        chunk[part]=data
    elseif command=="END" and pending.begun then
        local rows={}
        local expected=math.min(8,pending.total-(pending.page-1)*8)
        for i=1,expected do
            local chunk=pending.chunks[i]
            if not chunk then window.status:SetText("Some rewards did not load. Please refresh.");state.pending=nil;Render();return end
            for j=1,chunk.count do if not chunk[j] then window.status:SetText("Some rewards did not load. Please refresh.");state.pending=nil;Render();return end end
            local fields=Split(table.concat(chunk))
            if state.mode=="ITEMS" then rows[i]=UnpackReward(fields)
            else rows[i]={id=tonumber(fields[1]),name=fields[2],count=tonumber(fields[3])} end
        end
        state.rows=rows;state.page=pending.page;state.pages=pending.pages;state.total=pending.total;state.pending=nil
        window.status:SetText(state.total==0 and "No matches. Try another search or clear the requirements filter." or "Select a reward to preview it, check its requirements or buy it.")
        Render()
    end
end
events:SetScript("OnEvent",function(_,event,prefix,message,channel,sender)
    if event=="PLAYER_LOGIN" then
        QuartermasterLedgerDB=QuartermasterLedgerDB or {}
        local dock=QuartermasterLedgerDock()
        local b=CreateFrame("Button","QuartermasterLedgerPaperDollButton",dock:GetParentFrame());b:SetSize(32,32)
        local media="Interface\\AddOns\\QuartermasterLedger\\Art\\"
        local bg=b:CreateTexture(nil,"BACKGROUND");bg:SetAllPoints(b);bg:SetTexture(media.."LauncherBackground.tga")
        local icon=b:CreateTexture(nil,"ARTWORK");icon:SetSize(26,26);icon:SetPoint("CENTER");icon:SetTexture(media.."LedgerIcon.tga")
        local border=b:CreateTexture(nil,"OVERLAY");border:SetAllPoints(b);border:SetTexture(media.."LauncherBorder.tga")
        b:SetHighlightTexture(media.."LauncherHighlight.tga");b:GetHighlightTexture():SetBlendMode("ADD")
        Tooltip(b,"Quartermaster Ledger\nBrowse reputation rewards, vendors and requirements.")
        launcher=b;b:SetScript("OnClick",Open);UpdateAvailability()
        RequestStatus()
    elseif event=="PLAYER_ENTERING_WORLD" then
        RequestStatus()
    elseif event=="GET_ITEM_INFO_RECEIVED" then
        Render();if state.selected then Select(state.selected) end
    elseif prefix==PREFIX and channel=="WHISPER" and sender==UnitName("player") then Receive(message) end
end)
events:SetScript("OnUpdate",function()
    -- Retry discovery for old/missing bridges or a login message lost before entering the world.
    if state.serverEnabled==nil and QuartermasterLedgerDB and QuartermasterLedgerDB.enabled~=false and
        (not state.lastStatus or GetTime()-state.lastStatus>=15) then RequestStatus() end
    if not Available() then return end
    if state.trade and GetTime()-state.trade.started>8 then
        state.trade=nil;state.quote=nil;window.confirm:Hide()
        window.status:SetText("No purchase response. Check your bags before trying again.");Render()
    end
    if state.due and GetTime()>=state.due and not state.pending then state.due=nil;Refresh() end
    if state.pending and GetTime()-state.pending.started>8 then
        state.pending=nil
        if window then window.status:SetText("The quartermasters are not responding. Please try again shortly.");Render() end
    end
end)
