-- All eight pieces are token exchanges, including the Sunwell slots.
local AL = LibStub("AceLocale-3.0"):GetLocale("AtlasLoot")
for _, set in ipairs(assert(AtlasLoot_DKTier6, "Missing DK Tier 6 registration")) do
    local page = {
        { 1, 0, set.items[1][3], "=q6="..set.name, "=ec1="..set.spec.." - "..AL["Tier 6"] },
        { 11, 0, "INV_Misc_Book_11", "=q6=Token Exchanges", "=ec1=Level 70 - Eight Set Pieces" },
        { 12, 0, "INV_Misc_Book_11", "=ds=Tydormu", "=q5=Hyjal: helm, shoulders, chest, gloves, legs" },
        { 13, 0, "INV_Misc_Book_11", "=ds=Theremis", "=q5=Quel'Danas: bracers, belt, boots" },
        { 14, 0, "INV_Misc_Book_11", "=ds=Veyra Dawnforged", "=q5=Beside Halduron outside Sunwell: all eight pieces" },
        { 16, 0, "INV_Misc_ArmorKit_24", "=q6=Forgotten Vanquisher", "=ec1=One Matching Token Per Piece" },
        Back = set.menuKey,
    }
    for index, item in ipairs(set.items) do
        table.insert(page, { index + 1, item[1], item[3], "=q4="..item[2], "=ds="..item[4]..", #a4#", "1 #e15#" })
        table.insert(page, { index + 16, item[5], "", "=q4="..item[6], "=ds="..item[4].." Token" })
    end
    table.sort(page, function(a, b) return a[1] < b[1] end)
    AtlasLoot_Data[set.key] = page
    local combined = assert(AtlasLoot_Data[set.menuKey], "Missing DK Tier 4/5 class page")
    for index = #combined, 1, -1 do
        if combined[index].dkTier6 then table.remove(combined, index) end
    end
    local occupied = {}
    for _, row in ipairs(combined) do occupied[row[1]] = true end
    local function add(row)
        assert(not occupied[row[1]], "DK Tier 6 menu position is occupied")
        occupied[row[1]] = true
        row.dkTier6 = true
        table.insert(combined, row)
    end
    add({ 10, 0, set.items[1][3], "=q6="..set.name, "=ec1="..AL["Tier 6"] })
    for index = 1, 5 do
        local item = set.items[index]
        add({ index + 10, item[1], item[3], "=q4="..item[2], "=ds="..item[4]..", #a4#", "1 #e15#" })
    end
    add({ 25, set.key, "INV_Misc_ArmorKit_24", "=ds="..AL["Tier 6"], "=q5=All Eight Pieces and Tokens" })
    table.sort(combined, function(a, b) return a[1] < b[1] end)
end
