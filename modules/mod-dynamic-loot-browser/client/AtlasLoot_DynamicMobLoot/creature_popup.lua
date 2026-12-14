-- Creature-only popup. Independent rows, scroll position and request IDs from /dloot.
local popup, active
local sequence = 1000000
local visibleRows = 11
local Render
local function Split(message)
    local fields = {}
    for field in (message .. "|"):gmatch("(.-)|") do fields[#fields+1] = field end
    return fields
end
local function Label(parent, text, font)
    local label = parent:CreateFontString(nil,"OVERLAY",font or "GameFontHighlightSmall")
    label:SetText(text); return label
end
local function Item(fields)
    return {id=tonumber(fields[14]) or 0, name=fields[15] or "Unknown item", quality=tonumber(fields[16]) or 1,
        chance=tonumber(fields[8]) or 0, minimum=tonumber(fields[9]) or 1, maximum=tonumber(fields[10]) or 1,
        quest=fields[13]=="1"}
end
local function Flush()
    if active and active.chunk then
        active.rows[#active.rows+1] = Item(Split("ROW|"..active.chunk))
        active.chunk = nil
    end
end
local function SendPage()
    sequence = sequence + 1
    active.id, active.sentAt, active.due = sequence, GetTime(), nil
    SendAddonMessage("DinkleDloot", "MOB|"..sequence.."|"..active.entry.."|"..active.page,"WHISPER",UnitName("player"))
end
local function CreatePopup()
    if popup then return end
    popup = CreateFrame("Frame","DinkleCreatureLootPopup",UIParent)
    popup:SetSize(570,418)
    popup:SetPoint("TOPRIGHT",UIParent,"TOPRIGHT",-50,-160)
    popup:SetClampedToScreen(true); popup:SetFrameStrata("DIALOG")
    popup:SetMovable(true); popup:EnableMouse(true); popup:RegisterForDrag("LeftButton")
    popup:SetScript("OnDragStart",popup.StartMoving)
    popup:SetScript("OnDragStop",popup.StopMovingOrSizing)
    popup:SetScript("OnHide",function() active=nil end)
    tinsert(UISpecialFrames,"DinkleCreatureLootPopup")
    DLMDragonSkin.Surface(popup,false,true)
    DLMDragonSkin.Vellum(popup,{left=8,right=8,top=72,bottom=42})
    popup.title=Label(popup,"Creature loot","GameFontNormalLarge")
    popup.title:SetPoint("TOPLEFT",18,-8);popup.title:SetWidth(470);popup.title:SetJustifyH("LEFT")
    local close=CreateFrame("Button",nil,popup)
    close:SetSize(24,24);close:SetPoint("TOPRIGHT",-8,-5);DLMDragonSkin.Close(close)
    close:SetScript("OnClick",function() popup:Hide() end)
    local name=Label(popup,"Item");name:SetPoint("TOPLEFT",20,-52)
    local rate=Label(popup,"Drop rate");rate:SetPoint("TOPRIGHT",-88,-52)
    local count=Label(popup,"Count");count:SetPoint("TOPRIGHT",-30,-52)
    for _,label in ipairs({name,rate,count}) do label:SetTextColor(1,0.84,0.38) end
    popup.rows={};popup.offset=0
    popup.scroll=CreateFrame("Slider",nil,popup)
    local scroll=popup.scroll
    scroll:SetPoint("TOPRIGHT",-10,-75);scroll:SetSize(10,visibleRows*27)
    scroll:SetOrientation("VERTICAL");scroll:SetMinMaxValues(0,0);scroll:SetValueStep(1)
    DLMDragonSkin.Surface(scroll)
    scroll:SetThumbTexture("Interface\\AddOns\\AtlasLoot_DynamicMobLoot\\DragonArt\\1723833.tga")
    local thumb=scroll:GetThumbTexture();thumb:SetTexCoord(0,1,1/128,44/128);thumb:SetSize(10,24)
    scroll:SetScript("OnValueChanged",function(_,value) popup.offset=math.floor(value+0.5);Render() end)
    local function Wheel(_,delta) scroll:SetValue(math.max(0,math.min(math.max(0,#popup.data-visibleRows),popup.offset-delta*3))) end
    popup:EnableMouseWheel(true);popup:SetScript("OnMouseWheel",Wheel)
    for i=1,visibleRows do
        local row=CreateFrame("Button",nil,popup);popup.rows[i]=row
        row:SetPoint("TOPLEFT",16,-72-(i-1)*27);row:SetSize(528,26)
        DLMDragonSkin.Highlight(row);row:EnableMouseWheel(true);row:SetScript("OnMouseWheel",Wheel)
        row.icon=row:CreateTexture(nil,"ARTWORK");row.icon:SetSize(22,22);row.icon:SetPoint("LEFT",2,0)
        row.name=Label(row,"");row.name:SetPoint("LEFT",row.icon,"RIGHT",8,0);row.name:SetWidth(345);row.name:SetJustifyH("LEFT")
        row.rate=Label(row,"");row.rate:SetPoint("RIGHT",-58,0);row.rate:SetWidth(70);row.rate:SetJustifyH("RIGHT")
        row.count=Label(row,"");row.count:SetPoint("RIGHT",-2,0);row.count:SetWidth(48);row.count:SetJustifyH("RIGHT")
        row:SetScript("OnEnter",function(self)
            if not self.item then return end
            GameTooltip:SetOwner(self,"ANCHOR_RIGHT");GameTooltip:SetHyperlink("item:"..self.item.id..":0:0:0:0:0:0:0");GameTooltip:Show()
        end)
        row:SetScript("OnLeave",function() GameTooltip:Hide() end)
        row:SetScript("OnClick",function(self)
            if not self.item then return end
            local _,link=GetItemInfo(self.item.id);link=link or ("item:"..self.item.id..":0:0:0:0:0:0:0")
            if IsControlKeyDown() then DressUpItemLink(link)
            elseif IsShiftKeyDown() then ChatEdit_InsertLink(link) end
        end)
    end
    popup.status=Label(popup,"");popup.status:SetPoint("BOTTOMLEFT",18,26);popup.status:SetWidth(530);popup.status:SetJustifyH("LEFT")
    local hint=Label(popup,"Mouse wheel to scroll  |  Ctrl-click: preview  |  Shift-click: link")
    hint:SetPoint("BOTTOMLEFT",18,10);hint:SetTextColor(0.65,0.68,0.72)
end
Render=function()
    if not popup then return end
    for i,row in ipairs(popup.rows) do
        local item=popup.data[i+popup.offset];row.item=item
        if item then
            local name,_,_,_,_,_,_,_,_,icon=GetItemInfo(item.id)
            row.icon:SetTexture(icon or "Interface\\Icons\\INV_Misc_QuestionMark")
            row.name:SetText(name or item.name)
            local color=ITEM_QUALITY_COLORS[item.quality] or ITEM_QUALITY_COLORS[1]
            if item.quality<=1 then row.name:SetTextColor(1,1,1)
            else row.name:SetTextColor(0.3+0.7*(color.r or 1),0.3+0.7*(color.g or 1),0.3+0.7*(color.b or 1)) end
            row.rate:SetTextColor(1,1,1);row.count:SetTextColor(1,1,1)
            row.rate:SetText(string.format("%.2g%%",item.chance))
            row.count:SetText(item.minimum==item.maximum and tostring(item.minimum) or item.minimum.."-"..item.maximum)
            row:Show()
        else row:Hide() end
    end
end
function DLM_OpenCreaturePopup(entry)
    CreatePopup()
    popup.data={};popup.offset=0;popup.scroll:SetValue(0);popup.scroll:SetMinMaxValues(0,0)
    popup.title:SetText("Creature "..entry);popup.status:SetText("Loading loot...")
    popup:Show();Render()
    active={entry=entry,page=1,rows={},due=GetTime()+0.65}
end
local events=CreateFrame("Frame")
events:RegisterEvent("CHAT_MSG_ADDON")
events:SetScript("OnEvent",function(_,_,prefix,message,channel,sender)
    if prefix~="DinkleDloot" or channel~="WHISPER" or sender~=UnitName("player") or not active then return end
    local f=Split(message)
    if tonumber(f[2])~=active.id then return end
    if f[1]=="ERR" then popup.status:SetText(f[3] or "Unable to load loot.");active=nil;return end
    if f[1]=="BEGIN" then
        if f[3]~="MOB" or tonumber(f[7])~=active.entry then return end
        active.totalPages=tonumber(f[5]) or 1;active.total=tonumber(f[6]) or 0
        popup.title:SetText(f[10] or ("Creature "..active.entry))
    elseif f[1]=="ROW" then Flush();active.rows[#active.rows+1]=Item(f)
    elseif f[1]=="ROWCHUNK" then
        local chunk=message:match("^ROWCHUNK|[^|]*|[^|]*|(.*)$") or ""
        if tonumber(f[3])==0 then Flush();active.chunk=chunk
        else active.chunk=(active.chunk or "")..chunk end
    elseif f[1]=="END" then
        Flush();active.sentAt=nil
        popup.data=active.rows
        table.sort(popup.data,function(a,b) if a.chance==b.chance then return a.id<b.id end;return a.chance>b.chance end)
        popup.scroll:SetMinMaxValues(0,math.max(0,#popup.data-visibleRows));Render()
        if active.page<(active.totalPages or 1) then
            active.page=active.page+1;active.id=nil;active.due=GetTime()+0.65
            popup.status:SetText("Loading page "..active.page.." / "..active.totalPages.."...")
        else
            popup.status:SetText(#popup.data==0 and "No loot returned by the server for this creature." or
                (#popup.data.." drops  |  Reference/group chances may be approximate; server limits apply."))
            active=nil
        end
    end
end)
events:SetScript("OnUpdate",function()
    if not active then return end
    if active.due and GetTime()>=active.due then SendPage()
    elseif active.sentAt and GetTime()-active.sentAt>15 then
        popup.status:SetText("Loot request timed out. Ctrl-click the creature to retry.");active=nil
    end
end)
