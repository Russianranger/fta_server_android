-- Standalone Wrath renderer; art/atlas reference: ghbset/DragonUI_NewEra.
local Skin = {}
DLMDragonSkin = Skin
local path = "Interface\\AddOns\\AtlasLoot_DynamicMobLoot\\DragonArt\\"
local function Texture(frame, id, coords, layer)
    local t = frame:CreateTexture(nil, layer or "BORDER")
    if frame.dragonChrome then table.insert(frame.dragonChrome.pieces, t) end
    t:SetTexture(path .. id .. ".tga")
    if coords then t:SetTexCoord(unpack(coords)) end
    return t
end
local function Border(frame, metal)
    local c = metal and 2406979 or 1723831
    local v = metal and 2406984 or 1723832
    local h = metal and 2406987 or 1723833
    local corners = metal and {
        {1/512,151/512,1/512,151/512}, {153/512,303/512,1/512,151/512},
        {153/512,217/512,153/512,217/512}, {219/512,283/512,153/512,217/512}
    } or {
        {97/128,103/128,71/128,77/128}, {105/128,111/128,71/128,77/128},
        {81/128,87/128,71/128,77/128}, {89/128,95/128,71/128,77/128}
    }
    local top, bottom = metal and 75 or 6, metal and 32 or 6
    local names = {"TOPLEFT", "TOPRIGHT", "BOTTOMLEFT", "BOTTOMRIGHT"}
    local p = {}
    for i = 1, 4 do
        p[i] = Texture(frame, c, corners[i])
        p[i]:SetSize(i < 3 and top or bottom, i < 3 and top or bottom)
        p[i]:SetPoint(names[i], frame, names[i], 0, 0)
    end
    local edges = metal and {
        {v,{1/512,151/512,0,1},75}, {v,{153/512,303/512,0,1},75},
        {h,{0,1,1/256,151/256},75}, {h,{0,0.5,153/256,217/256},32}
    } or {
        {v,{31/64,34/64,0,1},3}, {v,{36/64,39/64,0,1},3},
        {h,{0,1,116/128,119/128},3}, {h,{0,1,111/128,114/128},3}
    }
    local points = {{1,"BOTTOMLEFT",3,"TOPLEFT","TOPLEFT","BOTTOMLEFT"},
        {2,"BOTTOMRIGHT",4,"TOPRIGHT","TOPRIGHT","BOTTOMRIGHT"},
        {1,"TOPRIGHT",2,"TOPLEFT","TOPLEFT","TOPRIGHT"},
        {3,"BOTTOMRIGHT",4,"BOTTOMLEFT","BOTTOMLEFT","BOTTOMRIGHT"}}
    for i, data in ipairs(edges) do
        local t = Texture(frame, data[1], data[2])
        local a = points[i]
        t:SetPoint(a[5], p[a[1]], a[2], 0, 0)
        t:SetPoint(a[6], p[a[3]], a[4], 0, 0)
        if i <= 2 then t:SetWidth(data[3]) else t:SetHeight(data[3]) end
    end
end
function Skin.Hide(frame)
    if frame.dragonChrome then
        for _, t in ipairs(frame.dragonChrome.pieces) do t:Hide() end
    end
end
function Skin.Surface(frame, accent, metal)
    frame:SetBackdrop(nil)
    if not frame.dragonChrome then
        local chrome = {pieces = {}}
        frame.dragonChrome = chrome
        chrome.background = {}
        local corners = {"TOPLEFT", "TOPRIGHT", "BOTTOMLEFT", "BOTTOMRIGHT"}
        local opposite = {"BOTTOMRIGHT", "BOTTOMLEFT", "TOPRIGHT", "TOPLEFT"}
        for i = 1, 4 do
            local bg = Texture(frame, "374155-" .. (i-1), nil, "BACKGROUND")
            bg:SetPoint(corners[i], frame, corners[i], i % 2 == 1 and 3 or -3, i <= 2 and -3 or 3)
            bg:SetPoint(opposite[i], frame, "CENTER", 0, 0)
            chrome.background[i] = bg
        end
        Border(frame, false)
        if metal then
            local header = Texture(frame, 1723833, {0,1,1/128,44/128}, "BORDER")
            header:SetPoint("TOPLEFT",frame,"TOPLEFT",3,-3)
            header:SetPoint("TOPRIGHT",frame,"TOPRIGHT",-3,-3)
            header:SetHeight(28)
        end
    end
    for _, t in ipairs(frame.dragonChrome.pieces) do t:Show() end
    for _, bg in ipairs(frame.dragonChrome.background) do
        bg:SetVertexColor(accent and 0.90 or 0.76, accent and 0.87 or 0.80,
            accent and 0.78 or 0.88, 1)
    end
end
function Skin.Highlight(button)
    button:SetHighlightTexture(path .. "1723833.tga")
    local t = button:GetHighlightTexture()
    t:SetTexCoord(0,1,1/128,44/128)
    t:SetBlendMode("ADD")
    t:SetVertexColor(0.85,0.70,0.40,0.45)
end
function Skin.Close(button)
    Skin.Hide(button)
    button:SetBackdrop(nil)
    button:SetText("")
    local specs = {{"Normal",2/256,39/128},{"Disabled",41/128,79/128},{"Pushed",81/128,119/128}}
    for _, s in ipairs(specs) do
        button["Set" .. s[1] .. "Texture"](button,path .. "4698972.tga")
        button["Get" .. s[1] .. "Texture"](button):SetTexCoord(39/256,75/256,s[2],s[3])
    end
    button:SetHighlightTexture(path .. "4698972.tga")
    button:GetHighlightTexture():SetTexCoord(115/256,151/256,1/128,39/128)
end

-- EditBox text renders differently from FontStrings in Wrath. Keep chrome on a
-- lower sibling frame so it cannot cover the input text or caret.
function Skin.Input(input)
    if input.dragonInput then return end
    input:SetBackdrop(nil)
    for _, region in ipairs({input:GetRegions()}) do
        if region:GetObjectType() == "Texture" then region:Hide() end
    end
    local shell = CreateFrame("Frame", nil, input:GetParent())
    input.dragonInput = shell
    shell:SetPoint("TOPLEFT", input, "TOPLEFT", -4, 2)
    shell:SetPoint("BOTTOMRIGHT", input, "BOTTOMRIGHT", 4, -2)
    shell:SetFrameLevel(input:GetFrameLevel())
    input:SetFrameLevel(shell:GetFrameLevel() + 1)
    Skin.Surface(shell)
    input:SetFontObject("GameFontHighlightSmall")
    input:SetTextInsets(8, 8, 0, 0)
    input:HookScript("OnShow", function() shell:Show() end)
    input:HookScript("OnHide", function() shell:Hide() end)
end

-- Full-detail book artwork includes its own worn leather/gold perimeter.
-- Four lossless 512px quadrants avoid a large client texture allocation.
function Skin.Vellum(frame, inset)
    inset = inset or {left=0,right=0,top=0,bottom=0}
    if not frame.dragonVellum then
        frame.dragonVellum = {}
        local corners={"TOPLEFT","TOPRIGHT","BOTTOMLEFT","BOTTOMRIGHT"}
        local opposite={"BOTTOMRIGHT","BOTTOMLEFT","TOPRIGHT","TOPLEFT"}
        local centerX=(inset.left-inset.right)/2
        local centerY=(inset.bottom-inset.top)/2
        for i=1,4 do
            -- Wrath does not reliably order BACKGROUND textures by sublevel.
            -- Keep parchment above the chrome fill on an explicit draw layer.
            local t=frame:CreateTexture(nil,"ARTWORK")
            t:SetTexture(path.."vellum-"..(i-1)..".tga")
            t:SetPoint(corners[i],frame,corners[i],i%2==1 and inset.left or -inset.right,
                i<=2 and -inset.top or inset.bottom)
            t:SetPoint(opposite[i],frame,"CENTER",centerX,centerY)
            frame.dragonVellum[i]=t
        end
    end
    for _,t in ipairs(frame.dragonVellum) do t:Show() end
end
function Skin.HideVellum(frame)
    if frame.dragonVellum then for _,t in ipairs(frame.dragonVellum) do t:Hide() end end
end
